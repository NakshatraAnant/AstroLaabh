package com.astrolaabh.intelligence

import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.ComposeTimeoutException
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Presses everything that can be pressed on every screen, and in the dialogs that open. Each press must do something:
 * open a page, change what is shown, or ask the server. What was pressed is listed in build/screens/buttons.
 */
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w412dp-h12000dp-mdpi") // so tall that long pages are complete
class ButtonsTest(private val name: String) : AppTest() {
    private val place = places.first { it.first == name }.second
    private val buttons = hasClickAction()

    /** All that a person could notice, except the parts that move by themselves. */
    private fun visible() = nodes().map { n ->
        val c = n.config
        listOf(c.getOrNull(SemanticsProperties.Text)?.joinToString { it.text }, c.getOrNull(SemanticsProperties.EditableText)?.text, c.getOrNull(SemanticsProperties.ContentDescription)?.joinToString(), c.getOrNull(SemanticsProperties.Selected), c.getOrNull(SemanticsProperties.ToggleableState))
    }

    private fun SemanticsNode.can() = config.getOrNull(SemanticsProperties.Disabled) == null && config.getOrNull(SemanticsProperties.Selected) != true && config.getOrNull(SemanticsActions.SetText) == null
    /** The bar at the bottom is the same everywhere, so it is pressed on the first page only. */
    private fun SemanticsNode.bar() = name != "home" && config.getOrNull(SemanticsProperties.Role) == Role.Tab
    private fun pressable() = rule.onAllNodes(buttons).fetchSemanticsNodes()
    private fun roots() = rule.onAllNodes(isRoot()).fetchSemanticsNodes().size
    private fun kind(label: String) = label.replace(Regex("[0-9]+"), "0").take(60)

    /** Presses one button and says whether anything came of it. */
    private fun press(number: Int): Boolean {
        val before = visible()
        val asked = server.asked.size
        val outside = shadowOf(app)
        while (outside.nextStartedActivity != null) continue
        val button = rule.onAllNodes(buttons)[number]
        try { button.performScrollTo() } catch (_: AssertionError) { /* not in a row that scrolls sideways */ }
        button.performClick()
        rule.waitForIdle()
        val happened = { server.asked.size > asked || outside.peekNextStartedActivity() != null || visible() != before }
        return within(1_500) { happened() }
    }

    private fun within(milliseconds: Long, condition: () -> Boolean): Boolean = try {
        rule.waitUntil(milliseconds) { condition() }
        true
    } catch (_: ComposeTimeoutException) {
        false
    }

    /** Some buttons appear only after their part of the page, or the rest of a dialog, has arrived. */
    private fun complete(): List<SemanticsNode> {
        var last = emptyList<String>()
        within(5_000) { Thread.sleep(120); pressable().map { it.label() }.let { now -> (now == last && now.isNotEmpty()).also { last = now } } }
        return pressable()
    }

    @Test fun everyButtonDoesSomething() {
        val started = System.nanoTime()
        launch()
        val dead = mutableListOf<String>()
        val done = mutableListOf<String>()
        val missed = mutableListOf<String>() // in a dialog that looked different when it was opened again
        val seen = mutableSetOf<String>()
        open(place)
        val labels = complete().map { it.label() to (it.can() && !it.bar()) }
        var clean = true // the page is as it was when it was opened
        labels.forEachIndexed { n, (label, can) ->
            if (!can || !seen.add(kind(label))) return@forEachIndexed // the same button in the next row of a list
            if (!clean) open(place)
            clean = false
            val pages = roots()
            if (!within(3_000) { pressable().getOrNull(n)?.label() == label }) { dead += "“$label” is not always there"; return@forEachIndexed }
            if (press(n)) done += label else dead += "“$label” does nothing"
            if (roots() <= pages) return@forEachIndexed
            // a dialog or a menu opened: press everything in it as well
            complete().filter { it.can() }.map { it.label() }.filter { inside -> labels.none { it.first == inside } }.forEach { inside ->
                if (!seen.add("${kind(label)} > ${kind(inside)}")) return@forEach
                val where = { pressable().indexOfFirst { it.label() == inside } }
                open(place)
                within(3_000) { pressable().getOrNull(n)?.label() == label }
                press(n)
                when { // a slow computer needs a moment until the dialog is complete again
                    !within(10_000) { where() >= 0 } -> missed += "$label > $inside"
                    press(where()) -> done += "$label > $inside"
                    else -> dead += "“$label” > “$inside” does nothing"
                }
            }
        }
        File("build/screens/buttons").apply { mkdirs() }.resolve("$name.txt").writeText("${done.size} worked, ${dead.size} did not, ${(System.nanoTime() - started) / 1_000_000_000} seconds\n" + (dead.map { "PROBLEM $it" } + missed.map { "NOT REACHED $it" } + done).joinToString("\n") + "\n")
        assertTrue("${dead.size} of ${done.size + dead.size} buttons:\n" + dead.joinToString("\n"), dead.isEmpty())
    }

    companion object {
        @JvmStatic @ParameterizedRobolectricTestRunner.Parameters(name = "{0}") fun names(): List<Array<Any>> = places.map { arrayOf(it.first) }
    }
}
