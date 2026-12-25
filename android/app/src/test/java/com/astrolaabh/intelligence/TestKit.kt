package com.astrolaabh.intelligence

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.work.testing.WorkManagerTestInitHelper
import com.astrolaabh.intelligence.core.data.Saved
import com.astrolaabh.intelligence.core.data.Secrets
import com.astrolaabh.intelligence.core.data.Store
import com.astrolaabh.intelligence.core.net.fingerprint
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.CoroutineScope
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate

/** Stands in for the phone's secure hardware, which a computer does not have. */
class TestSecrets : Secrets {
    override fun seal(text: String) = "sealed:" + text.reversed()
    override fun open(sealed: String) = sealed.takeIf { it.startsWith("sealed:") }?.removePrefix("sealed:")?.reversed()
}

fun testStore(folder: File, scope: CoroutineScope, saved: Saved = Saved()): Store =
    Store(PreferenceDataStoreFactory.create(scope = scope) { File(folder, "store-${System.nanoTime()}.preferences_pb") }, TestSecrets(), scope).also { it.change { saved } }

/** A real answer of the server, saved by backend/tests/test_app_samples.py. */
fun sample(name: String): String = checkNotNull(TestSecrets::class.java.getResource("/samples/$name.json")) { "no sample $name" }.readText()

fun answer(body: String, code: Int = 200) = MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()
fun problem(code: Int, name: String, message: String, details: String = "null") = answer("""{"error":{"code":"$name","message":"$message","details":$details}}""", code)

/** An HTTPS server on this computer with its own certificate, like a fresh AstroLaabh installation. */
class TestServer(private val reply: (RecordedRequest, String) -> MockResponse) : AutoCloseable {
    private val held = HeldCertificate.Builder().commonName("AstroLaabh test").addSubjectAlternativeName("127.0.0.1").addSubjectAlternativeName("localhost").build()
    private val web = MockWebServer()
    val fingerprint = held.certificate.fingerprint()
    val asked = CopyOnWriteArrayList<RecordedRequest>()
    val answered = CopyOnWriteArrayList<String>()
    val address: String get() = web.url("/").toString()

    init {
        web.useHttps(HandshakeCertificates.Builder().heldCertificate(held).build().sslSocketFactory())
        web.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                asked += request
                return reply(request, request.url.encodedPath.removePrefix("/api/v1/").removePrefix("/")).also { answered += request.url.encodedPath }
            }
        }
        web.start()
    }

    fun paths() = asked.map { "${it.method} ${it.url.encodedPath.removePrefix("/api/v1/")}" }
    fun saved(refresh: String? = "first") = Saved(server = address, fingerprint = fingerprint, refresh = refresh?.let(TestSecrets()::seal))
    override fun close() = web.close()
}

fun tokens(access: String, refresh: String) = """{"access_token":"$access","refresh_token":"$refresh","user":${sample("me")}}"""

/** Answers like the real server, with the saved samples. */
fun sampleReply(request: RecordedRequest, path: String): MockResponse {
    val consultation = Regex("\"id\": ?\"([0-9a-f-]{36})\"").find(sample("consultation"))!!.groupValues[1]
    if (path == "health") return answer("""{"status":"ok","service":"astrolaabh-intelligence","version":"1.0.0"}""")
    if (path == "auth/refresh" || path == "auth/login") return answer(tokens("access", "next"))
    if (request.method != "GET") return Contract.find(request.method, path)?.let { a -> Contract.answers(a).firstOrNull()?.let { answer(it.toString()) } ?: MockResponse.Builder().code(204).build() } ?: problem(404, "not_found", "The server does not know ${request.method} $path")
    val part = path.split('/')
    val session = part.getOrNull(1) == consultation
    val name = when {
        path == "auth/me" -> "me"
        path == "auth/sessions" -> "sessions"
        part[0] == "conversations" && part.size == 1 -> "conversations"
        part[0] == "conversations" && part.size == 2 -> if (session) "consultation" else "conversation"
        part[0] == "conversations" -> when (part[2]) {
            "messages" -> if (session) "consultation_messages" else "messages"
            "analysis" -> if (session) "consultation_analysis" else "analysis"
            "internal-report" -> "internal_report"
            "customer-report" -> "customer_report"
            else -> null
        }
        path == "analytics/staff" -> "staff_analytics"
        part[0] == "analytics" && part.size == 3 -> "person_analytics"
        part[0] == "analytics" -> part[1]
        path == "knowledge/documents" -> "documents"
        part[0] == "knowledge" && part[1] == "versions" -> "document"
        part[0] == "knowledge" -> part[1]
        path == "evaluation/overview" -> "evaluation"
        path == "evaluation/runs" -> "runs"
        part[0] == "evaluation" -> "run"
        path == "meet/status" -> "meet_status"
        path == "meet/sessions" -> "meet_sessions"
        part[0] == "rubrics" && part.size == 2 -> "rubric"
        path == "audit/verify" -> "audit_check"
        path == "system/limits" -> "limits"
        path == "system/status" -> "status"
        path == "follow-ups" -> "follow_ups"
        path == "customer-reports" -> "customer_reports"
        part.size == 1 -> path
        else -> null
    }
    return if (name == null) problem(404, "not_found", "No sample for $path") else answer(sample(name))
}

/** The app itself, with a test key store and a server chosen by the test. */
class TestApp : AstroApp() {
    override fun create(scope: CoroutineScope): Parts {
        WorkManagerTestInitHelper.initializeTestWorkManager(this)
        return Parts(this, scope, testStore(filesDir, scope, start))
    }

    companion object {
        var start = Saved()
    }
}
