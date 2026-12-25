package com.astrolaabh.intelligence

import android.content.Context
import android.net.Uri
import com.astrolaabh.intelligence.core.net.Api
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Http
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.work.Pending
import com.astrolaabh.intelligence.core.work.Picked
import com.astrolaabh.intelligence.core.work.Sender
import com.astrolaabh.intelligence.core.work.Uploads
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.MockResponse
import mockwebserver3.RecordedRequest
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf

/** Uploads in parts, against a server that keeps what it received. */
@RunWith(RobolectricTestRunner::class)
class UploadTest {
    private val context: Context get() = RuntimeEnvironment.getApplication()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val received = ByteArrayOutputStream()
    private val broken = AtomicBoolean(false)
    private var created: String? = null
    private fun real(address: String) = Contract.answers(Contract.addresses.first { it.name == address }).first()
    private var createAnswer: () -> MockResponse = { answer(real("POST /conversations").toString(), 201) }
    private var total = 0L
    private lateinit var server: TestServer
    private lateinit var uploads: Uploads
    private lateinit var sender: Sender
    private val content = ByteArray(2_500_000) { (it * 31 % 251).toByte() }
    private val uri: Uri = Uri.parse("content://test/chat")

    private fun state() = """{"id":"up1","size":$total,"received":${received.size()},"part_size":1000000,"complete":${received.size().toLong() == total}}"""

    private fun reply(request: RecordedRequest, path: String): MockResponse = when {
        path == "auth/refresh" -> answer(tokens("a", "b"))
        path == "uploads" && request.method == "POST" -> { total = Regex("\"size\":(\\d+)").find(request.body!!.utf8())!!.groupValues[1].toLong(); answer(state(), 201) }
        path == "uploads/up1" && request.method == "GET" -> answer(state())
        path == "uploads/up1" -> {
            if (received.size() >= 1_000_000 && broken.get()) problem(503, "busy", "The server is busy.")
            else { assertEquals(received.size().toString(), request.url.queryParameter("offset")); received.write(request.body!!.toByteArray()); answer(state()) }
        }
        path == "conversations" -> { created = request.body!!.utf8(); createAnswer() }
        path == "knowledge/documents" -> { created = request.body!!.utf8(); answer(real("POST /knowledge/documents").toString(), 201) }
        else -> problem(404, "not_found", path)
    }

    @Before fun start() {
        server = TestServer(::reply)
        uploads = Uploads(context) { _, _ -> }
        sender = Sender(Api(Http(testStore(context.filesDir, scope, server.saved()))), uploads)
        shadowOf(context.contentResolver).registerInputStreamSupplier(uri) { ByteArrayInputStream(content) }
    }

    @After fun stop() { server.close(); scope.cancel() }

    private suspend fun begin() = uploads.start("Chat", Pending.CONVERSATION, body("title" to "Chat", "type" to "sales"), listOf(Picked(uri, "chat.txt", content.size.toLong())))

    @Test fun aFileArrivesCompleteAndTheCopyIsRemoved() = runBlocking {
        val id = begin()
        assertTrue(sender.send(id))
        assertArrayEquals(content, received.toByteArray())
        assertEquals("""{"title":"Chat","type":"sales","upload_ids":["up1"]}""", created)
        val done = uploads.find(id)!!
        assertEquals(Pending.DONE, done.status); assertEquals(1f, done.share); assertFalse(uploads.file(id, 0).exists())
    }

    /** The first phone test showed that the app could not read this answer, so a document that had arrived was reported as failed. */
    @Test fun aKnowledgeDocumentArrivesAndCanBeOpened() = runBlocking {
        val id = uploads.start("Prices", Pending.DOCUMENT, body("title" to "Prices", "category" to "catalogue"), listOf(Picked(uri, "prices.csv", content.size.toLong())))
        assertTrue(sender.send(id))
        assertEquals("""{"title":"Prices","category":"catalogue","upload_id":"up1"}""", created)
        val done = uploads.find(id)!!
        val version = real("POST /knowledge/documents").jsonObject["version"]!!.jsonObject["id"]!!.jsonPrimitive.content
        assertEquals(Pending.DONE, done.status); assertEquals(version, done.result)
    }

    @Test fun anInterruptedUploadContinuesWhereItStopped() = runBlocking {
        val id = begin()
        broken.set(true)
        assertFalse("tried again later", sender.send(id))
        assertEquals(Pending.WAITING, uploads.find(id)!!.status); assertEquals(1_000_000, received.size())
        broken.set(false)
        val again = Uploads(context) { _, _ -> } // the phone was restarted
        assertEquals(1_000_000L, again.find(id)!!.sent)
        assertTrue(Sender(Api(Http(testStore(context.filesDir, scope, server.saved()))), again).send(id))
        assertArrayEquals(content, received.toByteArray())
        assertEquals("the first part was not sent twice", 4, server.paths().count { it == "PUT uploads/up1" })
    }

    @Test fun aDuplicateNamesTheEarlierConversation() = runBlocking {
        createAnswer = { problem(409, "duplicate_upload", "This file was uploaded before.", """{"conversation_id":"c-earlier"}""") }
        val id = begin()
        assertTrue(sender.send(id))
        val p = uploads.find(id)!!
        assertEquals(Pending.FAILED, p.status); assertEquals("duplicate_upload", p.code); assertEquals("c-earlier", p.result)
        createAnswer = { answer(real("POST /conversations").toString(), 201) }
        uploads.retry(id, "allow_duplicate" to true)
        assertTrue(sender.send(id))
        assertTrue(created!!.contains("\"allow_duplicate\":true")); assertEquals(Pending.DONE, uploads.find(id)!!.status)
    }

    /** On Android 8 an upload once stayed at 100% for ever, although the server had everything. */
    @Test fun anUploadThatAndroidStopsWaitsAndThenContinues() = runBlocking {
        val id = begin()
        lateinit var work: Job
        val normal = createAnswer
        createAnswer = { work.cancel(); normal() } // stopped exactly while the server answers
        work = launch(Dispatchers.IO) { sender.send(id) }
        work.join()
        assertEquals(Pending.WAITING, uploads.find(id)!!.status)
        createAnswer = normal
        assertTrue(sender.send(id))
        assertEquals(Pending.DONE, uploads.find(id)!!.status); assertArrayEquals("nothing was sent twice", content, received.toByteArray())
    }

    @Test fun anAnswerThatTheAppCannotReadEndsWithAMessage() = runBlocking {
        createAnswer = { answer("""{"something":"else"}""", 201) }
        val id = begin()
        assertTrue(sender.send(id))
        val p = uploads.find(id)!!
        assertEquals(Pending.FAILED, p.status); assertEquals("unexpected_answer", p.code); assertTrue(p.message!!.contains("different versions"))
    }

    @Test fun aProblemInTheAppEndsWithAMessage() = runBlocking {
        val id = begin()
        uploads.change(id) { it.copy(files = it.files + it.files.first().copy(name = "missing.txt"), request = body("title" to "x")) }
        java.io.File(uploads.file(id, 0).parentFile, "1.part").mkdirs() // a folder instead of a file cannot be read
        assertTrue(sender.send(id))
        assertEquals(Pending.FAILED, uploads.find(id)!!.status); assertTrue(uploads.find(id)!!.message!!.isNotBlank())
    }

    @Test fun whatWasNotFinishedStartsAgainWithTheApp() = runBlocking {
        val id = begin()
        val started = mutableListOf<Pair<String, Boolean>>()
        fun reopened() = Uploads(context) { which, replace -> started += which to replace }
        reopened().resume()
        assertEquals("the work that Android still knows is not replaced", listOf(id to false), started)
        assertTrue(sender.send(id))
        started.clear(); reopened().resume()
        assertTrue(started.isEmpty())
    }

    @Test fun anEmptyFileIsRefusedAtOnce() = runBlocking {
        shadowOf(context.contentResolver).registerInputStreamSupplier(uri) { ByteArrayInputStream(ByteArray(0)) }
        val e = runCatching { begin() }.exceptionOrNull() as Failure
        assertEquals("empty_file", e.code); assertTrue(uploads.all.value.isEmpty())
    }

    @Test fun removingAnUploadDeletesItsCopies() = runBlocking {
        val id = begin()
        assertTrue(uploads.file(id, 0).exists())
        uploads.remove(id)
        assertFalse(uploads.file(id, 0).exists()); assertNull(uploads.find(id))
    }
}
