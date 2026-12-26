package com.astrolaabh.intelligence

import com.astrolaabh.intelligence.core.data.Reached
import com.astrolaabh.intelligence.core.data.Session
import com.astrolaabh.intelligence.core.data.SignIn
import com.astrolaabh.intelligence.core.net.Api
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Http
import com.astrolaabh.intelligence.core.net.Scope
import com.astrolaabh.intelligence.core.net.UnknownCertificate
import java.io.IOException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.cancel
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull
import mockwebserver3.SocketEffect
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/** Real HTTPS connections to a server on this computer. */
class NetworkTest {
    @get:Rule val folder = TemporaryFolder()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    @After fun stop() = scope.cancel()

    private suspend fun failure(action: suspend () -> Unit): Failure {
        try { action() } catch (e: Failure) { return e }
        throw AssertionError("no failure")
    }

    @Test fun anUnknownCertificateIsRefusedUntilItsFingerprintIsConfirmed() = runBlocking {
        TestServer(::sampleReply).use { server ->
            val store = testStore(folder.root, scope)
            val session = Session(Api(Http(store)), store, scope) {}
            val first = session.reach(server.address) as Reached.NeedsTrust
            assertEquals(server.fingerprint, first.fingerprint); assertFalse(first.changed)
            assertNull("nothing is saved before it is confirmed", store.current.server)
            assertEquals(Reached.Yes, session.reach(server.address, first.fingerprint))
            assertEquals(server.address, store.current.server)
        }
    }

    @Test fun aChangedCertificateStopsTheConnection() = runBlocking {
        TestServer(::sampleReply).use { server ->
            val store = testStore(folder.root, scope, server.saved().copy(fingerprint = "AA:BB"))
            val problem = failure { Api(Http(store)).me() }
            assertEquals("unknown_certificate", problem.code)
            assertTrue((problem.cause as UnknownCertificate).changed)
            assertTrue("no request reached the server", server.asked.isEmpty())
        }
    }

    @Test fun anotherServerIsNotAccepted() = runBlocking {
        TestServer { _, _ -> answer("<html>router</html>") }.use { server ->
            val store = testStore(folder.root, scope)
            assertEquals("not_our_server", failure { Session(Api(Http(store)), store, scope) {}.reach(server.address, server.fingerprint) }.code)
            assertNull(store.current.server)
        }
    }

    @Test fun anExpiredSignInIsRenewedOnceForManyRequests() = runBlocking {
        val renewals = AtomicInteger()
        TestServer { request, path ->
            when {
                path == "auth/refresh" -> { renewals.incrementAndGet(); answer(tokens("fresh", "second")) }
                request.headers["Authorization"] == "Bearer fresh" -> answer(sample("me"))
                else -> problem(401, "token_expired", "Expired")
            }
        }.use { server ->
            val store = testStore(folder.root, scope, server.saved())
            val api = Api(Http(store))
            (1..6).map { scope.async { api.me() } }.awaitAll()
            assertEquals(1, renewals.get())
            assertEquals("second", store.refreshToken())
            assertFalse("the token is not stored as plain text", store.current.refresh!!.contains("second"))
        }
    }

    @Test fun aRefusedRenewalSignsOut() = runBlocking {
        TestServer { _, _ -> problem(401, "session_ended", "Please sign in again.") }.use { server ->
            val store = testStore(folder.root, scope, server.saved())
            val session = Session(Api(Http(store)), store, scope) {}
            assertEquals(Failure.SIGNED_OUT, failure { Api(Http(store).also { it.onSignedOut = {} }).me() }.code)
            assertNull(store.refreshToken())
            session.resume()
            assertTrue(session.value.value is SignIn.Out)
        }
    }

    @Test fun problemsKeepTheServersWords() = runBlocking {
        TestServer { _, path -> if (path.startsWith("auth")) answer(tokens("a", "b")) else problem(409, "changed_meanwhile", "Someone else changed this summary.", """[{"id":"x"}]""") }.use { server ->
            val e = failure { Api(Http(testStore(folder.root, scope, server.saved()))).submitReport("1") }
            assertEquals("changed_meanwhile", e.code); assertEquals(409, e.status); assertFalse(e.temporary); assertTrue(e.details.toString().contains("x"))
        }
    }

    @Test fun anUnreachableServerIsTemporary() = runBlocking {
        val gone = TestServer(::sampleReply).also { it.close() }
        val e = failure { Api(Http(testStore(folder.root, scope, gone.saved()))).me() }
        assertEquals(Failure.OFFLINE, e.code); assertTrue(e.temporary)
    }

    @Test fun aServerThatWasNeverReachedIsNotCalledSlow() {
        val seen = mapOf(
            "failed to connect to /10.0.2.2 (port 8443) from /10.0.2.15 (port 41234) after 12000ms" to Failure.OFFLINE, // Android
            "Connect timed out" to Failure.OFFLINE, // Java
            "timeout" to "timeout", // connected, and then no answer
            "Read timed out" to "timeout",
        )
        seen.forEach { (words, code) -> assertEquals(words, code, Http.explain(SocketTimeoutException(words)).code) }
        assertEquals(Http.explain(UnknownHostException("server.example")).message, Http.explain(NoRouteToHostException("Host unreachable")).message)
    }

    /** With the phone's network gone, the same broken request has another reason, and the person can do something about it. */
    @Test fun withoutANetworkTheReasonIsTheNetwork() = runBlocking {
        val broken = answer(sample("me")).newBuilder().onResponseBody(SocketEffect.CloseStream(2)).build() // ends in the middle of the answer
        TestServer { _, path -> if (path == "auth/refresh") answer(tokens("a", "b")) else broken }.use { server ->
            val store = testStore(folder.root, scope, server.saved())
            assertEquals("The connection was interrupted. Try again.", failure { Api(Http(store)).me() }.message)
            val e = failure { Api(Http(store) { false }).me() }
            assertEquals("The server cannot be reached. Check your internet connection and try again.", e.message)
            assertTrue(e.temporary)
        }
        assertEquals(Failure.OFFLINE, Http.explain(SocketTimeoutException("timeout"), online = false).code)
        assertEquals("a changed certificate is always shown", "unknown_certificate", Http.explain(IOException(UnknownCertificate("AA", true)), online = false).code)
    }

    @Test fun signingOutRemovesTheKeyEvenWhenOffline() = runBlocking {
        val gone = TestServer(::sampleReply).also { it.close() }
        val store = testStore(folder.root, scope, gone.saved())
        var cleared = false
        val session = Session(Api(Http(store)), store, scope) { cleared = true }
        session.signOut()
        assertNull(store.refreshToken()); assertTrue(cleared); assertTrue(session.value.value is SignIn.Out)
    }

    /** After a change of network a request can hang for a minute. Leaving the page and coming back must not wait for it. */
    @Test fun aRequestThatHangsEndsWithThePageThatAsked() = runBlocking {
        val arrived = CountDownLatch(1)
        val release = CountDownLatch(1)
        TestServer { request, path ->
            if (path == "analytics/dashboard") { arrived.countDown(); release.await(20, TimeUnit.SECONDS) }
            sampleReply(request, path)
        }.use { server ->
            val api = Api(Http(testStore(folder.root, scope, server.saved())))
            val page = scope.launch { api.dashboard(Scope()) }
            assertTrue(arrived.await(10, TimeUnit.SECONDS))
            val start = System.nanoTime()
            page.cancelAndJoin()
            api.me()
            assertTrue("waited ${(System.nanoTime() - start) / 1_000_000} ms", System.nanoTime() - start < 5_000_000_000L)
            release.countDown()
        }
    }

    /** A connection does not notice that its network is gone, and the person was told only after a minute. */
    @Test fun aRequestDoesNotWaitOnADeadConnection() = runBlocking {
        val attempts = AtomicInteger()
        val arrived = CountDownLatch(1)
        val release = CountDownLatch(1)
        TestServer { request, path ->
            if (path == "analytics/dashboard" && attempts.incrementAndGet() == 1) { arrived.countDown(); release.await(20, TimeUnit.SECONDS) }
            sampleReply(request, path)
        }.use { server ->
            var online = true
            val http = Http(testStore(folder.root, scope, server.saved())) { online }
            val page = scope.async { runCatching { Api(http).dashboard(Scope()) } }
            assertTrue(arrived.await(10, TimeUnit.SECONDS))
            http.networkGone()
            assertNull("a loss that is over does not disturb anybody", withTimeoutOrNull(700) { page.await() })
            val start = System.nanoTime()
            online = false
            http.networkGone()
            page.await() // here the server can still be reached, so the request may go out again and succeed
            assertTrue("waited ${(System.nanoTime() - start) / 1_000_000} ms", System.nanoTime() - start < 5_000_000_000L)
            Api(http).me() // and the next one does not use the dead connection either
            assertTrue("waited ${(System.nanoTime() - start) / 1_000_000} ms", System.nanoTime() - start < 8_000_000_000L)
            release.countDown()
        }
    }

    @Test fun plainHttpIsNeverUsed() = runBlocking {
        val store = testStore(folder.root, scope)
        try { Session(Api(Http(store)), store, scope) {}.reach("http://127.0.0.1:8080"); fail() } catch (e: Failure) { assertEquals("address", e.code) }
    }
}
