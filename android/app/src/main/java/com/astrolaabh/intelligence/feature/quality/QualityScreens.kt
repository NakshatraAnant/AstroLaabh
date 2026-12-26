package com.astrolaabh.intelligence.feature.quality

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.CaseResult
import com.astrolaabh.intelligence.core.net.Feedback
import com.astrolaabh.intelligence.core.net.Run
import com.astrolaabh.intelligence.core.net.TestSet
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.conversations.answerTone
import com.astrolaabh.intelligence.navigation.*
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

private val RUN = mapOf("queued" to ("Waiting" to Tone.Plain), "running" to ("Running" to Tone.Action), "succeeded" to ("Finished" to Tone.Good), "failed" to ("Failed" to Tone.Bad))

/** Any stored value as short text. */
fun plain(value: JsonElement?): String = when (value) {
    null, JsonNull -> "nothing"
    is JsonPrimitive -> value.content.replace('_', ' ')
    is JsonArray -> value.joinToString(", ") { plain(it) }.ifEmpty { "nothing" }
    is JsonObject -> value.entries.filter { it.value !is JsonNull }.joinToString(", ") { "${it.key.replace('_', ' ')} ${plain(it.value)}" }
}

/** Measures the AI against conversations whose right answers are known, and collects reviewers' corrections. */
@Composable
fun QualityScreen() {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val api = LocalParts.current.api
    val act = doing()
    val list = rememberLazyListState()
    var starting by remember { mutableStateOf<TestSet?>(null) }
    var cases by remember { mutableStateOf<TestSet?>(null) }
    val model = one("evaluation", { e -> e.sets.any { it.lastRun?.status in setOf("queued", "running") } }) { it.evaluation() }
    val runs = many("runs", { it.id }, { r -> r.any { it.status in setOf("queued", "running") } }) { a, offset -> a.runs(offset) }
    LoadMore(list, runs)
    Page("AI quality tests", nav.back, list, model.busy && model.value != null, { model.reload(); runs.reload() }) {
        loaded(model, also = listOf(runs)) { e ->
            items(e.sets, key = { it.key }) { set ->
                Strip(title = set.title, note = set.description) {
                    Tags { Tag(count(set.cases, "case")); if (set.synthetic) Tag("Made-up conversations", Tone.Evidence, icon = Icons.Flask) }
                    val last = set.lastRun
                    if (last == null) Note("Not measured yet.") else {
                        Entry("Last run, ${day(last.startedAt)}", detail = listed(RUN[last.status]?.first, last.metrics?.let { "${it.passed} of ${it.total} checks right" }, if (last.config.rulesOnly) "fixed rules only" else "with the language model")) { nav.open(RunPlace(last.id)) }
                        Areas(last)
                    }
                    if (last != null) set.due?.let { Notice("${it.capital()}. Run the tests again to see if the results still hold.", Tone.Warn) }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (me.can("evaluation.run")) Secondary("Run the tests", Modifier) { starting = set }
                        Quiet("Show the cases") { cases = set }
                    }
                }
            }
            item(key = "corrections") {
                Strip(title = "Reviewers' corrections", note = "Approved corrections become new test examples. They never retrain a model by themselves.", spacing = 4.dp) {
                    if (me.can("analysis.review")) Entry("${e.examples.pending} to approve, ${e.examples.approved} approved", icon = Icons.Edit) { nav.open(CorrectionsPlace) }
                }
            }
            item(key = "versions") {
                Strip(title = "In use now", spacing = 2.dp) { listOf("model" to "Language model", "prompts" to "Instructions", "rules" to "Rules", "speech_model" to "Speech recognition").forEach { (key, name) -> Detail(name, e.versions[key]) }; Note("The rule tests start by themselves when one of these changes.") }
            }
        }
        runs.value?.takeIf { it.isNotEmpty() }?.let { rows ->
            item(key = "runs") {
                Strip(title = "All runs", spacing = 0.dp) {
                    rows.forEachIndexed { n, r -> if (n > 0) Line(); Entry(listed(dateTime(r.startedAt).ifEmpty { "Waiting to start" }, r.dataset.replace('_', ' ')), detail = listed(RUN[r.status]?.first, r.metrics?.let { "${it.passed} of ${it.total} right" }, if (r.config.rulesOnly) "rules only" else "with the model", r.trigger.lowercase())) { nav.open(RunPlace(r.id)) } }
                }
            }
        }
    }
    starting?.let { set ->
        var rules by rememberSaveable { mutableStateOf(true) }
        Sheet("Run ${set.title.lowercase()}", { starting = null }) {
            Choice(listOf(true to "Fixed rules only", false to "With the language model"), rules, help = if (rules) "Takes seconds. Checks reading, claims, flags and arithmetic." else "Measures what users get. On a small server this can take an hour or more, and other work waits.") { rules = it }
            Primary("Start", busy = act.busy) { act.run("Tests started") { api.startRun(set.key, rules); starting = null } }
        }
    }
    cases?.let { set -> Sheet(set.title, { cases = null }) { Column { set.caseList.forEachIndexed { n, c -> if (n > 0) Line(); Column(Modifier.padding(vertical = 8.dp)) { Body(c.title); Note(listed(c.id, c.type, c.tests)) } } } } }
}

@Composable
private fun Areas(r: Run) {
    val areas = r.metrics?.areas.orEmpty()
    if (areas.isEmpty()) return
    Column { areas.forEach { (name, a) -> Bar(name.replace('_', ' ').capital(), "${a.passed} of ${a.total}", a.passed.toFloat(), 0f, a.total.toFloat().coerceAtLeast(1f)) } }
}

@Composable
fun RunScreen(id: String) {
    val nav = LocalNavigator.current
    var wrong by rememberSaveable { mutableStateOf(true) }
    var shown by rememberSaveable { mutableStateOf<String?>(null) }
    val model = one("run-$id", { r -> r.status in setOf("queued", "running") }) { it.run(id) }
    Page("Test run", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload) {
        loaded(model) { r ->
            item(key = "head") {
                Strip {
                    Tags { RUN[r.status]?.let { (text, tone) -> Tag(text, tone) }; Tag(if (r.config.rulesOnly) "Fixed rules only" else "With the language model") }
                    r.metrics?.let { m -> Text("${m.passed} of ${m.total} checks right", color = Astro.colors.ink, style = Type.title) }
                    r.error?.let { Notice(it, Tone.Bad) }
                    if (r.status == "running" || r.status == "queued") Progress(null)
                    Areas(r)
                    Column { Detail("Started", dateTime(r.startedAt)); Detail("Started by", r.trigger); Detail("Cases", r.caseCount.toString()); Detail("Took", r.metrics?.seconds?.let { "%.1f seconds".format(java.util.Locale.ENGLISH, it) }); Detail("Language model", r.config.model?.takeIf { !r.config.rulesOnly }); Detail("Instructions", r.config.prompts); Detail("Rules", r.config.rules) }
                }
            }
            r.comparison?.let { c ->
                item(key = "comparison") {
                    Strip(title = "Compared with the run before", note = "${date(c.startedAt)}, ${count(c.compared, "check")} in common.", spacing = 6.dp) {
                        if (c.better.isEmpty() && c.worse.isEmpty()) Body("Nothing changed.")
                        c.worse.forEach { Notice("${it.case}: ${it.area}, ${it.check}", Tone.Bad, title = "Worse") }
                        c.better.forEach { Notice("${it.case}: ${it.area}, ${it.check}", Tone.Good, title = "Better") }
                    }
                }
            }
            if (r.cases.isNotEmpty()) {
                item(key = "filter") { Row(Modifier.padding(horizontal = 20.dp), Arrangement.spacedBy(8.dp)) { Pick("Only with mistakes", wrong) { wrong = true }; Pick("All cases", !wrong) { wrong = false } } }
                val rows = r.cases.filter { c -> !wrong || c.checks.any { !it.ok } }
                if (rows.isEmpty()) item { Empty("No mistakes", icon = Icons.Done) }
                items(rows, key = { it.case }) { c -> CaseBlock(c, shown == c.case) { shown = if (shown == c.case) null else c.case } }
            }
        }
    }
}

@Composable
private fun CaseBlock(c: CaseResult, open: Boolean, toggle: () -> Unit) = Strip(spacing = 8.dp) {
    val bad = c.checks.filter { !it.ok }
    Entry(c.title, detail = listed(c.case, "${c.checks.size - bad.size} of ${c.checks.size} right", c.score?.let { "score ${whole(it)}" }), arrow = false, end = { androidx.compose.material3.Icon(if (open) Icons.Up else Icons.Down, if (open) "Close" else "Open", tint = Astro.colors.muted) }, onClick = toggle)
    if (open) (bad + c.checks.filter { it.ok }).forEach { k ->
        Column {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) { Tag(if (k.ok) "Right" else "Wrong", if (k.ok) Tone.Good else Tone.Bad); Text("${k.area.capital()}, ${k.name.replace('_', ' ')}", Modifier.weight(1f), Astro.colors.ink, style = Type.small) }
            if (!k.ok) Note("Expected ${plain(k.expected)}, got ${plain(k.actual)}")
        }
    }
}

/** What people changed in the AI's results, with their reasons. */
@Composable
fun CorrectionsScreen() {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    val may = LocalMe.current.can("rubrics.manage")
    var status by rememberSaveable { mutableStateOf("pending") }
    val list = rememberLazyListState()
    val model = many("feedback-$status", { it.id }) { a, offset -> a.feedback(status, offset) }
    LoadMore(list, model)
    Page("Corrections", nav.back, list, model.busy && model.value != null, model::reload) {
        item(key = "views") { Views(listOf("pending" to "To approve", "approved" to "Approved", "rejected" to "Not used"), status) { status = it } }
        loaded(model) { rows ->
            if (rows.isEmpty()) item { Empty("No corrections here", "When a reviewer changes a score, a question or a claim, it is listed here with the reason.", Icons.Edit) }
            items(rows, key = { it.id }) { f -> CorrectionBlock(f, may && f.status == "pending", nav.open) { yes -> act.run(if (yes) "Approved as an example" else "Not used") { api.decideFeedback(f.id, yes) } } }
        }
    }
}

internal data class Correction(val about: String, val quote: String?, val before: String, val after: String)

private val SCORED = mapOf(
    "requirement" to "understanding the customer", "communication" to "communication", "knowledge" to "product knowledge", "questions" to "customer questions",
    "recommendation" to "the recommendation", "instructions" to "practical instructions", "next_steps" to "next steps",
)
private val CHECKED = mapOf(
    "verified" to "Verified against approved source", "supported" to "Supported by available evidence", "contradicted" to "Contradicted by available source",
    "requires_expert_review" to "Requires expert review", "not_verifiable" to "Not verifiable", "insufficient_context" to "Insufficient context",
)

/** What a correction is about, what the AI had said and what the reviewer says instead, in the words of the report. */
internal fun correction(f: Feedback): Correction {
    fun read(from: JsonElement?, key: String) = ((from as? JsonObject)?.get(key) as? JsonPrimitive)?.contentOrNull
    fun words(key: String?) = key?.replace('_', ' ')?.capital() ?: "Nothing"
    fun score(points: String?, status: String?) = if (points != null) "$points of 5" else if (status == "insufficient_context") "Too little context" else "Not observable"
    val was = read(f.original, "status")
    val now = read(f.corrected, "status")
    return when (f.target) {
        "score" -> Correction(read(f.original, "parameter")?.let { "Score for ${SCORED[it] ?: words(it).lowercase()}" } ?: "Score", null, score(read(f.original, "ai_score") ?: read(f.original, "score"), was), score(read(f.corrected, "score"), now))
        "question" -> Correction("Customer question", read(f.original, "text"), answerTone(was.orEmpty()).first, answerTone(now.orEmpty()).first)
        "claim" -> Correction("Statement about a product or remedy", read(f.original, "statement"), CHECKED[was] ?: words(was), words(read(f.corrected, "decision")))
        "finding" -> Correction(read(f.original, "title") ?: "Risk", null, "Needs attention", words(now))
        else -> Correction(words(f.target), null, plain(f.original), plain(f.corrected))
    }
}

@Composable
private fun CorrectionBlock(f: Feedback, may: Boolean, open: (Place) -> Unit, decide: (Boolean) -> Unit) = Strip(spacing = 8.dp) {
    val c = correction(f)
    Text(c.about, color = Astro.colors.ink, style = Type.strong)
    c.quote?.let { Body("“$it”") }
    Column { Detail("The AI said", c.before); Detail("Corrected to", c.after); Detail("Reason", f.reason); Detail("By", listed(f.reviewer, dateTime(f.createdAt))) }
    if (f.conversationId != null) Entry(f.conversation ?: "Open the conversation", icon = Icons.Chats) { open(ConversationPlace(f.conversationId)) }
    if (may && f.own) {
        Note("This is your own correction. Someone else has to approve it before it is used as an example.")
        Secondary("Do not use", Modifier.fillMaxWidth()) { decide(false) }
    } else if (may) Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(10.dp)) { Secondary("Do not use", Modifier.weight(1f)) { decide(false) }; Primary("Use as example", Modifier.weight(1f)) { decide(true) } }
}
