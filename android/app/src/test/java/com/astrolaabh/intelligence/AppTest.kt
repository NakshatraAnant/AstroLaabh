package com.astrolaabh.intelligence

import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Looper
import androidx.compose.runtime.snapshots.ObserverHandle
import androidx.compose.runtime.snapshots.Snapshot
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.ComposeTimeoutException
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.junit4.v2.createEmptyComposeRule
import androidx.test.core.app.ActivityScenario
import com.astrolaabh.intelligence.core.data.Saved
import com.astrolaabh.intelligence.core.data.SignIn
import com.astrolaabh.intelligence.navigation.*
import java.io.File
import java.time.Duration
import java.util.concurrent.CopyOnWriteArrayList
import mockwebserver3.MockResponse
import mockwebserver3.RecordedRequest
import org.junit.After
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf

const val PHONE = "w412dp-h915dp-420dpi"
const val PHONE_AT_NIGHT = "w412dp-h915dp-night-420dpi"

/** The real app on a simulated phone, talking to a server that gives saved answers of the real one. */
abstract class AppTest {
    /** Version 2 brings answers back to the main thread, as a phone does. With version 1 about one page in 2,400 stayed on "Loading" although its answer was there. */
    @get:Rule val rule = createEmptyComposeRule()
    protected lateinit var server: TestServer
    protected var scenario: ActivityScenario<MainActivity>? = null
    protected val app get() = RuntimeEnvironment.getApplication() as TestApp

    /** Answers that differ from the saved ones, by path. */
    protected val special = mutableMapOf<String, (RecordedRequest) -> MockResponse>()

    /** With such a message the server refuses what is only read: everything, or only the function [refused]. */
    @Volatile protected var refusal: String? = null
    @Volatile protected var refused: String? = null

    /** Answers in which everything is empty that can be empty. */
    protected val barest = mutableMapOf<Contract.Address, String>()

    /** Places in the app that changed what a page shows on another thread than the main one. Such a change can get lost, and the page then says "Loading" for ever. */
    private val elsewhere = CopyOnWriteArrayList<String>()
    private lateinit var watching: ObserverHandle

    @Before fun startServer() {
        watching = Snapshot.registerGlobalWriteObserver {
            if (Looper.myLooper() != Looper.getMainLooper()) elsewhere += Thread.currentThread().name.substringBefore("-worker") + ": " + Throwable().stackTrace.filter { it.className.startsWith("com.astrolaabh") }.drop(1).take(3).joinToString()
        }
        server = TestServer { request, path ->
            refusal?.takeIf { request.method == "GET" && (refused == null || refused == path) }?.let { problem(409, "refused", it) } ?: special[path]?.invoke(request) ?: when (path) {
                "auth/me" -> answer(admin())
                "auth/login", "auth/refresh" -> answer("""{"access_token":"a","refresh_token":"b","user":${admin()}}""")
                else -> barest[Contract.find(request.method, path)]?.let { answer(it) } ?: sampleReply(request, path)
            }
        }
    }

    @After fun stopServer() {
        scenario?.close()
        server.close()
        TestApp.start = Saved()
        watching.dispose()
        val refused = server.asked.flatMap(Contract::problems).distinct()
        assertTrue("The real server would refuse:\n" + refused.joinToString("\n"), refused.isEmpty())
        assertTrue("Changed outside the main thread:\n" + elsewhere.distinct().joinToString("\n"), elsewhere.isEmpty())
    }

    /** An administrator sees every page. */
    private fun admin() = sample("me").replace(Regex("\"permissions\": ?\\[[^]]*]"), "\"permissions\": [${ALL.joinToString(",") { "\"$it\"" }}]").replace(Regex("\"role\": ?\"[a-z]+\""), "\"role\": \"admin\"")

    protected fun launch(signedIn: Boolean = true) {
        TestApp.start = if (signedIn) server.saved() else Saved()
        app.parts.store.change { TestApp.start }
        if (signedIn) app.parts.session.resume()
        scenario = ActivityScenario.launch(MainActivity::class.java)
        if (signedIn) untilSignedIn()
        settle()
    }

    /** Lets the phone's clock run as well, so that the app tries again after a failed request as it does for people. */
    private fun untilSignedIn() {
        val seen = mutableListOf<SignIn>()
        val end = System.nanoTime() + 30_000_000_000L
        while (app.parts.session.value.value !is SignIn.In) {
            app.parts.session.value.value.let { if (seen.lastOrNull() != it) seen += it }
            check(System.nanoTime() < end) { "Not signed in after 30 seconds. States: $seen. Requests: ${server.paths()}" }
            shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(100))
            Thread.sleep(5)
        }
        if (seen.any { it is SignIn.Waiting }) println("The first request failed and was repeated: $seen")
    }

    protected fun nodes(): List<SemanticsNode> = rule.onAllNodes(isRoot(), useUnmergedTree = true).fetchSemanticsNodes().flatMap { it.withChildren() }
    protected fun SemanticsNode.withChildren(): List<SemanticsNode> = listOf(this) + children.flatMap { it.withChildren() }
    protected fun texts() = nodes().texts()
    private fun List<SemanticsNode>.texts() = flatMap { n -> n.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text } }

    /** What is on the screen now, without scrolling. */
    protected fun visible() = nodes().filter { it.boundsInRoot.width > 0 && it.boundsInRoot.height > 0 }.texts()

    /** What a person would read on this button, or hear from a screen reader. */
    protected fun SemanticsNode.label() = withChildren().flatMap { c -> c.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text } + c.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() }.filter(String::isNotBlank).joinToString(" / ")

    protected fun settle() {
        try {
            rule.waitUntil(15_000) { texts().let { t -> t.isNotEmpty() && t.none { it == "Loading" || it == "Searching" || it.startsWith("Opening") } } }
        } catch (e: ComposeTimeoutException) {
            throw AssertionError("The page did not finish loading. It shows ${texts().take(20)}. The last requests: ${server.asked.takeLast(6).map { "${it.method} ${it.url.encodedPath}" }}, answered: ${server.answered.takeLast(6)}", e)
        }
        rule.waitForIdle()
    }

    protected fun within(milliseconds: Long, condition: () -> Boolean): Boolean = try {
        rule.waitUntil(milliseconds) { condition() }
        true
    } catch (_: ComposeTimeoutException) {
        false
    }

    protected fun open(place: Place) {
        scenario!!.onActivity { it.open(place) }
        rule.waitForIdle()
        settle()
    }

    protected fun picture(name: String) = scenario!!.onActivity { activity ->
        val view = activity.window.decorView
        val image = Bitmap.createBitmap(view.width, view.height, Bitmap.Config.ARGB_8888)
        view.draw(Canvas(image))
        val file = File("build/screens/$name.png").apply { parentFile!!.mkdirs() }
        file.outputStream().use { image.compress(Bitmap.CompressFormat.PNG, 90, it) }
    }

    companion object {
        private fun id(name: String) = Regex("\"id\": ?\"([0-9a-f-]{36})\"").find(sample(name))!!.groupValues[1]
        private val chat = id("conversation")
        private val session = id("consultation")
        val places: List<Pair<String, Place>> = listOf(
            "home" to HomePlace, "conversations" to ConversationsPlace(), "add" to AddPlace, "actions" to ActionsPlace(), "follow-ups" to ActionsPlace("follow-ups"), "statements" to ActionsPlace("statements"), "opportunities" to ActionsPlace("opportunities"), "more" to MorePlace,
            "upload-screenshots" to UploadPlace("screenshots"), "upload-export" to UploadPlace("export"), "upload-recording" to UploadPlace("recording"), "upload-transcript" to UploadPlace("transcript"), "chat" to ConversationPlace(chat), "consultation" to ConversationPlace(session), "review-chat" to ReviewPlace(chat), "review-transcript" to ReviewPlace(session),
            "report-card" to AnalysisPlace(chat), "report-card-consultation" to AnalysisPlace(session), "parameter" to ParameterPlace(chat, "requirement"), "internal-report" to InternalReportPlace(session), "summary" to SummaryPlace(session), "summary-edit" to SummaryEditPlace(session),
            "notices" to NoticesPlace, "gaps" to AnalyticsPlace(), "customers" to AnalyticsPlace("customers"), "analytics-opportunities" to AnalyticsPlace("opportunities"), "employees" to PeoplePlace("employee"), "astrologers" to PeoplePlace("astrologer"), "person" to PersonPlace("x", "Test astrologer"), "approvals" to ApprovalsPlace,
            "meet" to MeetPlace, "meet-import" to MeetImportPlace("conferenceRecords/1", "2026-12-24T10:00:00Z", true, true), "knowledge" to KnowledgePlace, "document" to DocumentPlace("x"), "document-add" to AddDocumentPlace(), "quality" to QualityPlace, "run" to RunPlace("x"), "corrections" to CorrectionsPlace,
            "rubrics" to RubricsPlace, "rubric" to RubricPlace("x"), "rubric-edit" to RubricEditPlace("x"), "accounts" to UsersPlace, "team" to TeamPlace, "settings" to SystemSettingsPlace, "system" to SystemStatePlace, "jobs" to JobsPlace, "audit" to AuditPlace, "account" to AccountPlace,
        )

        private val ALL = listOf(
            "conversations.view_all", "conversations.view_own", "conversations.upload", "conversations.edit", "conversations.analyse", "conversations.delete", "internal_reports.view", "analysis.review", "customer_reports.edit", "customer_reports.approve", "claims.expert_review", "followups.manage",
            "analytics.view", "knowledge.view", "knowledge.upload", "knowledge.approve", "rubrics.manage", "evaluation.run", "users.manage", "settings.manage", "audit.view",
        )
    }
}
