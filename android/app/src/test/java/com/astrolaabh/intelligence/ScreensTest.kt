package com.astrolaabh.intelligence

import android.graphics.Bitmap
import android.net.ConnectivityManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollToIndexAction
import androidx.compose.ui.test.hasScrollToKeyAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.test.performScrollToKey
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.text.TextLayoutResult
import com.astrolaabh.intelligence.core.data.SignIn
import com.astrolaabh.intelligence.core.net.Topic
import com.astrolaabh.intelligence.navigation.AnalysisPlace
import com.astrolaabh.intelligence.navigation.AnalyticsPlace
import com.astrolaabh.intelligence.navigation.CorrectionsPlace
import com.astrolaabh.intelligence.navigation.HomePlace
import com.astrolaabh.intelligence.navigation.KnowledgePlace
import com.astrolaabh.intelligence.navigation.PeoplePlace
import com.astrolaabh.intelligence.navigation.PersonPlace
import com.astrolaabh.intelligence.navigation.Place
import com.astrolaabh.intelligence.navigation.ReviewPlace
import com.astrolaabh.intelligence.navigation.RubricPlace
import com.astrolaabh.intelligence.navigation.UploadPlace
import java.io.ByteArrayOutputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import mockwebserver3.MockResponse
import okio.Buffer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowNetwork

/** Opens every screen of the real app with saved answers of the real server, and saves a picture of each. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = PHONE)
class ScreensTest : AppTest() {
    private fun visitAll(ending: String) {
        val problems = mutableListOf<String>()
        places.forEach { (name, place) ->
            open(place)
            picture("$name$ending")
            val shown = texts()
            if (shown.any { it == "Try again" || it.startsWith("The server answered with an error") }) problems += "$name: ${shown.take(8)}"
            nodes().filter { it.config.getOrNull(SemanticsActions.OnClick) != null && it.label().isBlank() }.forEach { problems += "$name: a button without a name at ${it.boundsInRoot}" }
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
        val missing = server.asked.filter { it.method == "GET" }.distinctBy { it.url.encodedPath }.filter { it.url.encodedPath.removePrefix("/api/v1/").let { path -> Contract.find("GET", path) !in barest && sampleReply(it, path).code == 404 } }.map { it.url.encodedPath }
        assertEquals("addresses the real server does not have", emptyList<String>(), missing)
    }

    @Test fun everyScreenOpens() { launch(); visitAll("") }

    /** Nobody chosen, no score, no customer, empty lists: every field that the server ever left empty is empty at once. */
    @Test fun everyScreenOpensWithAlmostNothing() {
        Contract.addresses.filter { it.name.startsWith("GET ") }.forEach { a -> Contract.least(a)?.let { barest[a] = it.toString() } }
        launch()
        visitAll("-bare")
        val shown = mutableListOf<String>()
        places.forEach { (name, place) -> open(place); shown += texts().filter { t -> Regex("\\bnull\\b|\\{\\}|\\[\\]").containsMatchIn(t) }.map { "$name: $it" } }
        assertTrue("technical words on the page: $shown", shown.isEmpty())
    }

    /** The page for adding files opens at once. Until the server has said what it accepts, it once showed "null.". */
    @Test fun addingFilesOpensBeforeTheLimitsAreKnown() {
        special["system/limits"] = { problem(503, "unavailable", "The server is starting.") }
        launch()
        listOf("screenshots", "export", "recording", "transcript").forEach { kind ->
            open(UploadPlace(kind))
            assertTrue("$kind: ${texts()}", "About the conversation" in texts() && texts().none { "null" in it || it == "." })
        }
        picture("upload-without-limits")
    }

    @Test @Config(qualifiers = PHONE_AT_NIGHT) fun everyScreenOpensInTheDark() { launch(); visitAll("-dark") }

    /** People who need larger letters get the whole words, also in the bar at the bottom. */
    @Test fun largeTextIsNotCutOff() {
        RuntimeEnvironment.setFontScale(1.5f)
        launch()
        val cut = mutableListOf<String>()
        places.forEach { (name, place) ->
            open(place)
            picture("$name-large")
            nodes().forEach { node ->
                val layouts = mutableListOf<TextLayoutResult>()
                if (node.config.getOrNull(SemanticsActions.GetTextLayoutResult)?.action?.invoke(layouts) == true) layouts.filter { text -> (0 until text.lineCount).any { text.getLineRight(it) - text.getLineLeft(it) > text.size.width + 1 || text.isLineEllipsized(it) } }.forEach { cut += "$name: ${it.layoutInput.text}" }
            }
        }
        assertEquals("words that are cut off", emptyList<String>(), cut.distinct())
    }

    /** A question whose answer was cut off was once drawn in the colour of "Answered". */
    @Test fun questionsThatNobodyCouldJudgeAreNotShownAsAnswered() {
        assertEquals(1, Topic(asked = 5, unanswered = 1, partly = 1, unclear = 2).answered)
        fun customers(unclear: Int) = """{"topics": [{"topic": "delivery", "label": "Delivery and order status", "asked": 3, "unanswered": 1, "partly": 0, "unclear": $unclear, "examples": []}], "sentiment": {}, "concerns": [], "concern_count": 0, "complaints": []}"""
        special["analytics/customers"] = { answer(customers(2)) }
        launch()
        open(AnalyticsPlace("customers"))
        picture("customers-not-clear")
        assertTrue("1 without a full answer, 2 not clear" in nodes().mapNotNull { it.config.getOrNull(SemanticsProperties.StateDescription) })
        assertTrue("Not clear" in texts())
        special["analytics/customers"] = { answer(customers(0)) }
        open(HomePlace); open(AnalyticsPlace("customers"))
        assertTrue("the mark is explained only where it is used", "Not clear" !in texts())
    }

    /** The percent sign was once measured as almost nothing, so that numbers stuck out of the page. */
    @Test fun percentSignsAreMeasuredInFull() {
        launch()
        open(RubricPlace("x"))
        val found = nodes().filter { n -> n.config.getOrNull(SemanticsProperties.Text)?.any { it.text.matches(Regex("[0-9]+%")) } == true }
        assertTrue(found.isNotEmpty())
        found.forEach { assertTrue("${it.label()} is only ${it.size.width} pixels wide", it.size.width > 80) }
    }

    @Test fun signingInWithAnOwnCertificate() {
        launch(signedIn = false)
        picture("signin-server")
        type("Server address", server.address)
        rule.onNodeWithText("Connect").performClick()
        rule.waitUntil(15_000) { texts().any { it.contains(server.fingerprint.take(5).replace(":", " ")) } }
        picture("signin-certificate")
        rule.onNodeWithText("The codes match").performClick()
        rule.waitUntil(15_000) { rule.onAllNodes(hasText("Email")).fetchSemanticsNodes().isNotEmpty() }
        picture("signin-account")
        type("Email", "admin@test.example"); type("Password", "secret-password-1")
        rule.onNode(hasText("Sign in") and hasClickAction()).performClick()
        rule.waitUntil(15_000) { app.parts.session.value.value is SignIn.In }
        settle()
        assertTrue(texts().contains("Overview"))
        assertTrue(server.asked.any { it.url.encodedPath.endsWith("auth/login") && it.body!!.utf8().contains("admin@test.example") })
    }

    /** The figures count the day of a conversation. Old chats that were just added would otherwise seem to be lost. */
    @Test fun anEmptyPeriodLeadsToOlderConversations() {
        val outside = """"outside_period":{"conversations":3,"newest":"2026-11-18T10:00:00+00:00"}"""
        val empty = mapOf("dashboard" to "dashboard", "gaps" to "gaps", "customers" to "customers", "opportunities" to "opportunities", "staff" to "staff_analytics", "staff/x" to "person_analytics")
        empty.forEach { (path, sample) ->
            special["analytics/$path"] = { answer(if (it.url.queryParameter("since") == null) sample(sample) else """{"staff":{"id":"x","name":"Riya Sharma"},$outside}""") }
        }
        fun says(start: String) = texts().any { it.startsWith(start) }
        launch()
        listOf(HomePlace, AnalyticsPlace(), AnalyticsPlace("customers"), AnalyticsPlace("opportunities"), PeoplePlace("employee"), PersonPlace("x", "Riya Sharma")).forEachIndexed { n, place ->
            app.parts.period.value = 30
            open(place)
            rule.waitUntil(15_000) { says("Nothing in the last 30 days") }
            assertTrue(texts().toString(), texts().any { it.startsWith("3 analysed conversations are older") && "18 Nov 2026" in it })
            picture("empty-period-$n")
            rule.onNodeWithText("Show all time").performClick()
            rule.waitUntil(15_000) { !says("Nothing in the last") && "All time" in texts() && "Loading" !in texts() }
        }
        open(AnalyticsPlace())
        assertTrue("the next page keeps the period", "All time" in texts() && !says("Nothing in the last"))
    }

    /** Nobody has said yet who is from AstroLaabh. The message alone left people at the end of a long text without the place where they can say it. */
    @Test @Config(qualifiers = "w360dp-h560dp-320dpi") fun withoutKnownSpeakersThePageLeadsToWhoIsWho() {
        val chat = (places.first { it.first == "report-card" }.second as AnalysisPlace).id
        val refusal = "Say who is from AstroLaabh before starting the analysis."
        special["conversations/$chat"] = { answer(sample("conversation").replace(Regex("\"status\": ?\"analysed\""), "\"status\": \"needs_review\"")) }
        special["conversations/$chat/analyse"] = { problem(409, "speakers_unconfirmed", refusal) }
        launch()
        open(ReviewPlace(chat))
        rule.waitUntil(15_000) { "Start the analysis" in texts() } // comes with the last part of the page
        rule.onNode(hasScrollToKeyAction()).performScrollToKey(Regex("\"id\": ?\"([0-9a-f-]{36})\"").findAll(sample("messages")).last().groupValues[1])
        assertFalse("Who is who" in texts())
        rule.onNodeWithText("Start the analysis").performClick()
        rule.waitUntil(15_000) { "Who is who" in texts() && refusal in texts() }
        rule.waitForIdle()
        picture("review-nobody-known")
        assertTrue("still on the page", "Start the analysis" in texts())
    }

    /** Pressing Home used to bring back the list that had been opened from the overview, so the button seemed to do nothing. */
    @Test fun everyTabLeadsToItsOwnPage() {
        fun press(name: String) { rule.onNode(hasText(name) and SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)).performClick(); rule.waitForIdle(); settle() }
        launch()
        val rows = listOf("high-risk conversations" to "Actions", "conversations to look at" to "Conversations", "statements to verify" to "Actions", "WhatsApp chats" to "Conversations")
        rows.forEach { (row, title) ->
            rule.onNode(hasScrollToKeyAction()).performScrollToKey(if (row == "WhatsApp chats") "totals" else "decisions")
            rule.onNode(hasText(row, substring = true) and hasClickAction()).performScrollTo().performClick()
            rule.waitForIdle(); settle()
            assertTrue("$row opens $title", title in texts() && "Overview" !in texts())
            press("Home")
            assertTrue("Home after $row shows ${texts().take(5)}", "Overview" in texts())
        }
        listOf("Conversations" to "Conversations", "Actions" to "Actions", "More" to "Manager, account and app settings", "Home" to "Overview").forEach { (tab, shows) -> press(tab); assertTrue("$tab shows ${texts().take(5)}", shows in texts()) }
    }

    /** "8 high-risk flags" once led to a list of 15. The number and the list behind it now always count the same. */
    @Test fun numbersOnTheOverviewLeadToListsOfTheSameKind() {
        fun shows(vararg fields: Pair<String, Int>) { special["analytics/dashboard"] = { answer(fields.fold(sample("dashboard")) { all, (name, n) -> all.replace(Regex("\"$name\": ?\\d+"), "\"$name\": $n") }) } }
        fun openRow(row: String) { rule.onNode(hasScrollToKeyAction()).performScrollToKey("decisions"); rule.onNode(hasText(row, substring = true) and hasClickAction()).performScrollTo().performClick(); rule.waitForIdle(); settle() }
        fun asked() = server.asked.last { it.url.encodedPath.endsWith("/findings") }.url.let { u -> listOf("category", "status", "severity").associateWith(u::queryParameter) }
        shows("high_risk" to 8, "high_risk_flags" to 15, "escalated_flags" to 1, "unanswered_questions" to 7)
        launch()
        picture("home-open-work")
        assertTrue(texts().toString(), listOf("8 high-risk conversations", "15 open flags", "1 escalated risk", "Open work from every day, not only from the last 30 days.", "in the last 30 days, 7 not answered at all").all { it in texts() })
        openRow("high-risk conversations")
        assertEquals(mapOf("category" to "risk", "status" to "open", "severity" to "high"), asked())
        shows("high_risk" to 1, "high_risk_flags" to 0, "escalated_flags" to 1)
        app.parts.period.value = null
        app.parts.api.changed()
        open(HomePlace)
        rule.waitUntil(15_000) { "1 high-risk conversation" in texts() }
        assertFalse("nothing to explain for all time", texts().any { it.startsWith("Open work") || it.endsWith("open flags") })
        openRow("1 high-risk conversation")
        assertEquals("nothing is open, so the escalated ones", mapOf("category" to "risk", "status" to "escalated", "severity" to "high"), asked())
        open(HomePlace)
        openRow("escalated risk")
        assertEquals(mapOf("category" to "risk", "status" to "escalated", "severity" to null), asked())
    }

    /** The row of teams once came after the list of employees, and “Reset filters” with the first choice. Both moved the other buttons away from the finger. */
    @Test fun theFilterDoesNotMoveWhileSomebodyUsesIt() {
        val arrives = CountDownLatch(1)
        special["staff"] = { arrives.await(20, TimeUnit.SECONDS); sampleReply(it, "staff") }
        launch()
        val early = "GET staff" in server.paths()
        rule.onNode(hasText("30 days") and hasClickAction()).performClick()
        rule.waitForIdle()
        fun heights() = rule.onAllNodes(isRoot()).fetchSemanticsNodes().last().withChildren().filter { it.config.getOrNull(SemanticsActions.OnClick) != null }.associate { it.label() to it.positionInRoot.y }
        val before = heights()
        fun nothingMoved(moment: String) = assertEquals("The buttons moved $moment", before, heights().filterKeys { it in before })
        assertTrue(before.toString(), "90 days" in before && "Medium" in before && "Test team" !in before)
        arrives.countDown()
        rule.waitUntil(15_000) { "Test team" in texts() }
        rule.waitForIdle()
        nothingMoved("when the teams arrived")
        rule.onNode(hasText("90 days") and hasClickAction()).performClick()
        rule.waitForIdle()
        nothingMoved("after the first choice")
        assertTrue("The teams are asked for together with the page", early)
    }

    /** A page that has loaded before keeps its content when loading again fails, and says so where a person sees it. */
    @Test fun aFailedRefreshIsSeenOnEveryPage() {
        val unchanged = setOf("upload-screenshots", "upload-export", "upload-recording", "upload-transcript", "summary-edit") // they keep what the person has entered, and the server checks it again
        launch()
        val silent = mutableListOf<String>()
        var pages = 0
        places.filter { it.first !in unchanged }.forEach { (name, place) ->
            refusal = null
            if (needs(place).isEmpty()) return@forEach
            pages++
            refusal = "Nobody is at home."
            app.parts.api.changed()
            if (!findable(refusal!!)) silent += name
        }
        assertEquals("pages that hide the message", emptyList<String>(), silent)
        assertTrue("$pages pages ask the server", pages > 30)
    }

    /** Whatever a page asks for: when it does not come, the page says so, and never looks as if there were nothing. */
    @Test fun aPageSaysWhatDidNotCome() {
        launch()
        val silent = mutableListOf<String>()
        var requests = 0
        places.forEach { (name, place) ->
            refusal = null
            needs(place).forEach { path ->
                requests++
                refused = path
                refusal = "Nobody is at home."
                open(place)
                if (!findable(refusal!!)) silent += "$name without $path"
                refusal = null
            }
        }
        assertEquals("pages that say nothing", emptyList<String>(), silent)
        assertTrue("$requests requests", requests > 40)
    }

    /** What a page asks the server for. Left out is what it can do without: the dot at the bell, the limits for files, and the people in the filter, whose dialog says it. */
    private fun needs(place: Place): Set<String> {
        val before = server.asked.size
        open(place)
        return server.paths().drop(before).filter { it.startsWith("GET ") }.map { it.removePrefix("GET ") }.toSet() - setOf("notifications", "system/limits", "staff")
    }

    /** Looks as a person does: on the screen first, then further down. What was added above the first row is not found. */
    private fun findable(text: String): Boolean {
        if (within(3_000) { text in visible() }) return true
        val list = rule.onAllNodes(hasScrollToIndexAction()).onFirst()
        return (1..20).any { row -> runCatching { list.performScrollToIndex(row) }.isSuccess && text in visible() }
    }

    /** Without a network, the lists in dialogs said that there was nothing to choose from. */
    @Test fun aListThatDidNotComeIsNotCalledEmpty() {
        val message = "The people did not come."
        special["staff"] = { problem(503, "unavailable", message) }
        launch()
        open(UploadPlace("screenshots"))
        rule.onNodeWithText("Not known").performScrollTo().performClick()
        assertTrue(texts().toString(), within(15_000) { message in visible() })
        assertFalse(texts().toString(), texts().any { it.startsWith("There is nothing") })
        special.remove("staff")
        rule.onNodeWithText("Try again").performClick()
        assertTrue(texts().toString(), within(15_000) { "Test employee" in texts() && message !in texts() })
    }

    /** The start page of employees and astrologers said “Nothing is assigned to you” when the answer was only missing. */
    @Test fun employeesAreNotToldThatThereIsNothingToDo() {
        val message = "The follow-ups did not come."
        val employee = sample("me").replace(Regex("\"permissions\": ?\\[[^]]*]"), "\"permissions\": [\"conversations.view_own\", \"conversations.upload\"]").replace(Regex("\"role\": ?\"[a-z]+\""), "\"role\": \"employee\"")
        special["auth/refresh"] = { answer("""{"access_token":"a","refresh_token":"b","user":$employee}""") }
        special["auth/me"] = { answer(employee) }
        special["follow-ups"] = { problem(503, "unavailable", message) }
        launch()
        assertTrue(texts().toString(), message in visible() && texts().any { it.startsWith("Hello, ") })
        assertFalse(texts().toString(), "Nothing is assigned to you." in texts())
        picture("home-employee-problem")
        special.remove("follow-ups")
        rule.onNodeWithText("Try again").performClick()
        rule.waitUntil(15_000) { "Your follow-ups" in texts() && message !in texts() }
        rule.waitForIdle()
        picture("home-employee")
    }

    /** The check of a text needs the messages and the details. “Try again” once loaded only the messages, and nobody could start the analysis. */
    @Test fun tryingAgainCompletesTheCheckOfAText() {
        launch()
        refusal = "Nobody is at home."
        open(places.first { it.first == "review-chat" }.second)
        assertTrue(texts().toString(), refusal!! in visible())
        refusal = null
        rule.onNodeWithText("Try again").performClick()
        assertTrue(texts().toString(), within(15_000) { "Who is who" in texts() })
    }

    /** An original that did not come said only that it cannot be shown. */
    @Test fun anOriginalThatDidNotComeCanBeTriedAgain() {
        val chat = (places.first { it.first == "review-chat" }.second as ReviewPlace).id
        val message = "The picture did not come."
        val attempts = AtomicInteger()
        val picture = ByteArrayOutputStream().also { Bitmap.createBitmap(20, 40, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
        special["conversations/$chat"] = { answer(sample("conversation").replace("\"mime\": \"text/plain\"", "\"mime\": \"image/png\"")) }
        special["media/${Regex("\"media\": ?\\[\\s*\\{\\s*\"id\": ?\"([0-9a-f-]+)\"").find(sample("conversation"))!!.groupValues[1]}"] = {
            if (attempts.incrementAndGet() == 1) problem(503, "unavailable", message) else MockResponse.Builder().addHeader("Content-Type", "image/png").body(Buffer().write(picture)).build()
        }
        launch()
        open(ReviewPlace(chat))
        rule.onNode(hasContentDescription("Show the original")).performClick()
        assertTrue(texts().toString(), within(15_000) { message in texts() })
        rule.onNodeWithText("Try again").performClick()
        assertTrue(texts().toString(), within(15_000) { rule.onAllNodes(hasContentDescription("Original page")).fetchSemanticsNodes().isNotEmpty() })
    }

    /** The details of a conversation can arrive after its messages. The player belongs above them, and was out of view then. */
    @Test fun thePlayerIsSeenWhenTheDetailsArriveLast() {
        val talk = (places.first { it.first == "review-transcript" }.second as ReviewPlace).id
        val arrive = CountDownLatch(1)
        special["conversations/$talk"] = { arrive.await(20, TimeUnit.SECONDS); answer(sample("consultation").replace("\"kind\": \"transcript\"", "\"kind\": \"audio\"")) }
        launch()
        scenario!!.onActivity { it.open(ReviewPlace(talk)) }
        rule.waitUntil(15_000) { server.answered.any { it.endsWith("$talk/messages") } }
        rule.waitForIdle()
        Thread.sleep(300)
        rule.waitForIdle()
        arrive.countDown()
        assertTrue(texts().toString(), within(15_000) { rule.onAllNodes(hasContentDescription("Play recording")).fetchSemanticsNodes().any { it.boundsInRoot.height > 0 } })
    }

    /** Android reports that the network is gone. The page that is waiting says so now, and not after a minute. */
    @Test fun aLostNetworkIsSaidAtOnce() {
        val answer = CountDownLatch(1)
        val attempts = AtomicInteger()
        special["knowledge/documents"] = {
            if (attempts.incrementAndGet() == 1) answer.await(30, TimeUnit.SECONDS)
            problem(409, "refused", "Nobody is at home.")
        }
        launch()
        scenario!!.onActivity { it.open(KnowledgePlace) }
        rule.waitUntil(15_000) { attempts.get() == 1 }
        shadowOf(app.getSystemService(ConnectivityManager::class.java)).networkCallbacks.toList().forEach { it.onLost(ShadowNetwork.newInstance(1)) }
        assertTrue(texts().toString(), within(10_000) { "Try again" in texts() })
        answer.countDown()
    }

    /** Somebody who tries again sees that the app is working on it. */
    @Test fun tryingAgainCanBeSeen() {
        val arrive = CountDownLatch(1)
        val attempts = AtomicInteger()
        special["knowledge/documents"] = {
            if (attempts.incrementAndGet() == 1) problem(409, "refused", "This attempt failed.") else { arrive.await(20, TimeUnit.SECONDS); sampleReply(it, "knowledge/documents") }
        }
        launch()
        open(KnowledgePlace)
        rule.onNodeWithText("Try again").performClick()
        assertTrue(texts().toString(), within(5_000) { "Loading" in texts() && "Try again" !in texts() })
        arrive.countDown()
        settle()
        assertFalse(texts().toString(), "Try again" in texts())
    }

    /** Two attempts can overlap. What the later one brought stays, even when the earlier one fails after it. */
    @Test fun anEarlierAttemptDoesNotSpoilALaterOne() {
        val message = "This attempt failed."
        val arrive = CountDownLatch(1)
        val attempts = AtomicInteger()
        special["knowledge/documents"] = {
            when (attempts.incrementAndGet()) {
                2 -> problem(409, "refused", message)
                3 -> { arrive.await(20, TimeUnit.SECONDS); problem(409, "refused", message) }
                else -> sampleReply(it, "knowledge/documents")
            }
        }
        launch()
        open(KnowledgePlace)
        app.parts.api.changed()
        rule.waitUntil(15_000) { message in texts() }
        repeat(2) { n ->
            rule.onNodeWithText("Try again").performClick()
            rule.waitUntil(15_000) { attempts.get() == n + 3 }
        }
        rule.waitUntil(15_000) { "Try again" !in texts() }
        val answered = server.answered.size
        arrive.countDown()
        rule.waitUntil(15_000) { server.answered.size > answered }
        assertFalse(texts().toString(), within(1_000) { message in texts() })
    }

    @Test fun nobodyApprovesTheirOwnCorrection() {
        fun row(id: String, own: Boolean) = """{"id":"$id","target":"score","original":{"score":5},"corrected":{"score":4},"reason":"Reason $id","reviewer":"Demo","own":$own}"""
        special["feedback"] = { answer("""{"items":[${row("a", true)}]}""") }
        launch()
        open(CorrectionsPlace)
        assertTrue(texts().any { it.startsWith("This is your own correction") }); assertFalse("Use as example" in texts()); assertTrue("Do not use" in texts())
        picture("corrections-own")
        special["feedback"] = { answer("""{"items":[${row("b", false)}]}""") }
        app.parts.api.changed()
        rule.waitUntil(15_000) { "Use as example" in texts() }
        assertFalse(texts().any { it.startsWith("This is your own correction") })
    }

    private fun type(label: String, value: String) = rule.onNode(hasContentDescription(label) and hasSetTextAction()).performTextInput(value)
}
