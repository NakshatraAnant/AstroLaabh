package com.astrolaabh.intelligence

import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import com.astrolaabh.intelligence.core.data.SignIn
import com.astrolaabh.intelligence.navigation.RubricPlace
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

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
        val missing = server.asked.filter { it.method == "GET" }.distinctBy { it.url.encodedPath }.filter { sampleReply(it, it.url.encodedPath.removePrefix("/api/v1/")).code == 404 }.map { it.url.encodedPath }
        assertEquals("addresses the real server does not have", emptyList<String>(), missing)
    }

    @Test fun everyScreenOpens() { launch(); visitAll("") }

    @Test @Config(qualifiers = PHONE_AT_NIGHT) fun everyScreenOpensInTheDark() { launch(); visitAll("-dark") }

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

    private fun type(label: String, value: String) = rule.onNode(hasContentDescription(label) and hasSetTextAction()).performTextInput(value)
}
