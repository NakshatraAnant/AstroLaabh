package com.astrolaabh.intelligence.feature.conversations

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Analysis
import com.astrolaabh.intelligence.core.net.Claim
import com.astrolaabh.intelligence.core.net.Finding
import com.astrolaabh.intelligence.core.net.Question
import com.astrolaabh.intelligence.core.net.Quoted as Said
import com.astrolaabh.intelligence.core.net.Remedy
import com.astrolaabh.intelligence.core.net.Score
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.actions.ClaimBlock
import com.astrolaabh.intelligence.feature.actions.FindingBlock
import com.astrolaabh.intelligence.feature.actions.FollowUpBlock
import com.astrolaabh.intelligence.navigation.*

/** The result of one analysis. Every part names the messages it is based on. */
fun LazyListScope.reportCard(a: Analysis, open: (Place) -> Unit, revision: Int?) {
    item(key = "score") {
        Strip {
            Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(18.dp), Alignment.CenterVertically) {
                ScoreDial(a.score, a.coverage, size = 136.dp)
                Column(Modifier.weight(1f), Arrangement.spacedBy(6.dp)) {
                    Text(if (a.scores.any { it.key == "instructions" }) "Consultation quality" else "Conversation quality", color = Astro.colors.ink, style = Type.strong)
                    Text("Evidence for ${whole(a.coverage)}% of the rubric", color = Astro.colors.brass, style = Type.small)
                    if (a.scores.any { it.corrected }) Tag("Corrected by a reviewer", Tone.Action, icon = Icons.Edit)
                }
            }
            a.scoreNote?.takeIf { it.isNotBlank() }?.let { Note(it) }
            if (a.attentionReasons.isNotEmpty()) Notice(a.attentionReasons.joinToString("\n"), Tone.Bad, title = "Needs attention")
            a.facts.summary?.takeIf { it.isNotBlank() }?.let { Body(it) }
        }
    }
    item(key = "parameters") {
        Strip(title = "Scores by parameter", note = "Touch a line for the reasons and the evidence.", spacing = 0.dp) { a.scores.forEachIndexed { n, s -> if (n > 0) Line(); ParameterLine(s) { open(ParameterPlace(a.conversationId, s.key, revision)) } } }
    }
    val risks = a.findings.filter { it.category == "risk" }
    if (risks.isNotEmpty()) item(key = "risks") { FindingsStrip("Risks to look at", risks) }
    if (a.questions.isNotEmpty()) item(key = "questions") { Questions(a.questions) }
    if (a.claims.isNotEmpty()) item(key = "claims") { Claims(a.claims) }
    val chances = a.findings.filter { it.category == "opportunity" }
    if (chances.isNotEmpty()) item(key = "chances") { FindingsStrip("Possible opportunities", chances) }
    if (a.followUps.isNotEmpty()) item(key = "follow-ups") { Strip(title = "Recommended follow-ups", spacing = 0.dp) { a.followUps.forEachIndexed { n, f -> if (n > 0) Line(); FollowUpBlock(f, showConversation = false) } } }
    if (a.strengths.isNotEmpty() || a.weaknesses.isNotEmpty()) item(key = "coaching") {
        Strip(title = "Strengths and coaching") {
            a.strengths.forEach { p -> Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) { Icon(Icons.Check, "Strength", Modifier.size(20.dp), Astro.colors.green); Column { Body(p.text); Refs(p.refs) } } }
            if (a.strengths.isNotEmpty() && a.weaknesses.isNotEmpty()) Line()
            a.weaknesses.forEach { p -> Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) { Icon(Icons.Up, "To improve", Modifier.size(20.dp), Astro.colors.amber); Column(Modifier.weight(1f)) { Body(p.text); p.improve?.let { Note(it) }; Refs(p.refs) } } }
        }
    }
    item(key = "facts") { Discussed(a) }
    if (a.limits.isNotEmpty()) item(key = "limits") { Strip(title = "What this result cannot show") { a.limits.forEach { l -> Column { Text(l.label, color = Astro.colors.ink, style = Type.strong); Note(l.message); Refs(l.refs) } } } }
    item(key = "origin") { Origin(a, open) }
}

@Composable
fun ParameterLine(s: Score, onClick: () -> Unit) = Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).heightIn(min = 60.dp).padding(vertical = 10.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
    Column(Modifier.weight(1f)) {
        Text(s.name, color = Astro.colors.ink, style = Type.body)
        Note(if (s.score == null) "Left out, counts for ${whole(s.weight)}% when it can be seen" else listed("${whole(s.weight)}% of the score", s.scoreLabel, if (s.corrected) "corrected" else null))
    }
    if (s.score == null) Tag(if (s.status == "insufficient_context") "Too little context" else "Not observable") else Marks(s.score)
    Icon(Icons.Next, null, Modifier.size(18.dp), Astro.colors.muted)
}

@Composable
private fun FindingsStrip(title: String, list: List<Finding>) = Strip(title = title, spacing = 0.dp) { list.forEachIndexed { n, f -> if (n > 0) Line(); FindingBlock(f, showConversation = false) } }

fun answerTone(status: String) = when (status) { "answered" -> "Answered" to Tone.Good; "partly" -> "Answered in part" to Tone.Warn; "unanswered" -> "Not answered" to Tone.Bad; else -> "Unclear" to Tone.Plain }

@Composable
private fun Questions(list: List<Question>) {
    val api = LocalParts.current.api
    val may = LocalMe.current.can("analysis.review")
    val act = doing()
    var changing by remember { mutableStateOf<Question?>(null) }
    var status by rememberSaveable { mutableStateOf("answered") }
    Strip(title = "Customer questions", spacing = 0.dp) {
        list.sortedBy { listOf("unanswered", "partly", "unclear", "answered").indexOf(it.status) }.forEachIndexed { n, q ->
            if (n > 0) Line()
            Column(Modifier.padding(vertical = 12.dp), Arrangement.spacedBy(5.dp)) {
                Body("“${q.text}”")
                Tags { answerTone(q.status).let { (text, tone) -> Tag(text, tone) } }
                q.note?.takeIf { it.isNotBlank() }?.let { Note(it) }
                Row(horizontalArrangement = Arrangement.spacedBy(20.dp), verticalAlignment = Alignment.CenterVertically) {
                    Refs(listOfNotNull(q.ref, q.answerRef), Modifier.weight(1f, fill = false))
                    if (may) Quiet("Correct") { status = q.status; changing = q }
                }
            }
        }
    }
    changing?.let { q ->
        ReasonSheet("Was this question answered?", "Save correction", { changing = null }, "“${q.text}”", extra = { Choice(listOf("answered", "partly", "unanswered", "unclear").map { it to answerTone(it).first }, status) { status = it } }, ready = status != q.status) { reason ->
            changing = null
            act.run("Correction saved") { api.changeQuestion(q.id, status, reason) }
        }
    }
}

@Composable
private fun Claims(list: List<Claim>) = Strip(title = "Statements about products and remedies", note = "Compared with approved references only. “Requires review” does not mean false.", spacing = 0.dp) {
    list.sortedBy { listOf("contradicted", "requires_expert_review", "not_verifiable", "insufficient_context", "supported", "verified").indexOf(it.status) }.forEachIndexed { n, claim -> if (n > 0) Line(); ClaimBlock(claim, showConversation = false) }
}

/** What was discussed, in the words that were used. */
@Composable
private fun Discussed(a: Analysis) {
    val f = a.facts
    val groups: List<Pair<String, List<Said>>> = listOf(
        "Main need" to listOfNotNull(f.requirement), "Other needs" to f.otherNeeds, "Budget" to listOfNotNull(f.budget), "Customer's concern" to f.concerns, "Background" to f.background, "Chart observations" to f.observations, "Products named" to f.products, "Signs of buying interest" to f.interest,
        "Recommended" to f.recommendations, "Objections and worries" to f.objections, "Promised by the team" to f.commitments, "Promised by the customer" to f.customerCommitments, "Next steps" to f.nextSteps,
    ).filter { it.second.isNotEmpty() }
    if (groups.isEmpty() && f.remedies.isEmpty() && f.sentiment == null) return
    Strip(title = "What was discussed", spacing = 14.dp) {
        groups.forEach { (name, points) -> Column(verticalArrangement = Arrangement.spacedBy(4.dp)) { Text(name, color = Astro.colors.muted, style = Type.smallStrong); points.forEach { SaidPoint(it) } } }
        if (f.remedies.isNotEmpty()) Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { Text("Gemstones, mantras and remedies", color = Astro.colors.muted, style = Type.smallStrong); f.remedies.forEach { RemedyBlock(it) } }
        f.sentiment?.label?.let { Detail("Mood at the end", "${it.capital()}, estimated by the language model") }
    }
}

@Composable
fun SaidPoint(p: Said) = Column {
    Body(if (p.basis == "quoted" && p.key == null) "“${p.text}”" else p.text)
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
        Refs(p.refs)
        if (p.basis == "inferred") Text("in the AI's words", color = Astro.colors.muted, style = Type.tiny)
    }
}

private val REMEDY = mapOf("recommended" to ("Recommended" to Tone.Action), "only_discussed" to ("Only discussed" to Tone.Plain), "advised_against" to ("Advised against" to Tone.Warn), "unclear" to ("Not clear if recommended" to Tone.Warn))

@Composable
fun RemedyBlock(r: Remedy) = Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(r.name, Modifier.weight(1f, fill = false), Astro.colors.ink, style = Type.strong)
        (REMEDY[r.status] ?: (r.status.replace('_', ' ').capital() to Tone.Plain)).let { (text, tone) -> Tag(text, tone) }
    }
    if (r.reason != null) Body("“${r.reason}”") else if (r.status == "recommended") Note("No reason was given in the conversation.")
    r.instructions.forEach { i -> Detail(i.label, i.value + if (i.conflict) " (said in different ways)" else "") }
    r.notes.forEach { Note(it) }
    Refs((r.refs + r.reasonRefs + r.instructions.flatMap { it.refs }).distinct())
}

@Composable
private fun Origin(a: Analysis, open: (Place) -> Unit) = Strip(title = "How this was made", spacing = 2.dp) {
    val p = a.producedBy
    Detail("Rubric", p.rubric)
    Detail("Language model", p.model ?: "Not used. Fixed rules only")
    Detail("Rules and instructions", p.prompts)
    Detail("References", p.knowledge.joinToString("\n") { "${it.title}, version ${it.version}" + if (it.sample) " (sample)" else "" }.ifEmpty { "No approved references were available" })
    Detail("Analysed", dateTime(a.createdAt))
    a.confidence?.let { Detail("AI certainty", "${whole(it * if (it <= 1.0) 100 else 1)}%") }
    if (p.rubricId != null) Quiet("Open this rubric") { open(RubricPlace(p.rubricId)) }
    val earlier = a.history.filter { it.revision != a.revision }
    if (earlier.isNotEmpty()) {
        Line(Modifier.padding(vertical = 6.dp))
        Text("Other versions", color = Astro.colors.ink, style = Type.strong)
        earlier.forEach { h -> Entry("Version ${h.revision}, score ${whole(h.score)}", detail = listed(dateTime(h.createdAt), h.rubricVersion?.let { "rubric version $it" }, if (h.current) "current" else null)) { open(AnalysisPlace(a.conversationId, h.revision)) } }
    }
}

/** An earlier version of a result, unchanged since it was made. */
@Composable
fun AnalysisScreen(id: String, revision: Int?) {
    val nav = LocalNavigator.current
    var evidence by remember { mutableStateOf<List<String>?>(null) }
    val model = one("analysis-$id-$revision") { it.analysis(id, revision) }
    CompositionLocalProvider(LocalEvidence provides { evidence = it }) {
        Page(if (revision == null) "Report card" else "Version $revision", nav.back) {
            loaded(model) { a ->
                if (!a.current) item { Strip { Notice("This is an earlier version. It stays as it was, so that scores can be compared fairly.", Tone.Plain) } }
                reportCard(a, nav.open, revision)
            }
        }
    }
    evidence?.let { EvidenceSheet(id, it) { evidence = null } }
}

private val VERDICT = mapOf("yes" to ("Shown" to Tone.Good), "partly" to ("Partly shown" to Tone.Warn), "no" to ("Missing" to Tone.Bad), "not_observable" to ("Not observable" to Tone.Plain))

/** Why one parameter got its score, and the way to correct it. */
@Composable
fun ParameterScreen(id: String, key: String, revision: Int?) {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val may = LocalMe.current.can("analysis.review")
    val act = doing()
    var evidence by remember { mutableStateOf<List<String>?>(null) }
    var correcting by rememberSaveable { mutableStateOf(false) }
    val model = one("analysis-$id-$revision") { it.analysis(id, revision) }
    val s = model.value?.scores?.firstOrNull { it.key == key }
    CompositionLocalProvider(LocalEvidence provides { evidence = it }) {
        Page(s?.name ?: "Parameter", nav.back, bottom = if (s != null && may && model.value?.current == true) ({ Secondary("Correct this score", icon = Icons.Edit) { correcting = true } }) else null) {
            loaded(model) {
                if (s == null) return@loaded item { Empty("Not part of this rubric") }
                item {
                    Strip {
                        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
                            Text(s.score?.toString() ?: "–", color = Astro.colors.ink, style = Type.score(46f))
                            Column(Modifier.weight(1f), Arrangement.spacedBy(5.dp)) {
                                if (s.score != null) Marks(s.score)
                                Text(if (s.score == null) s.statusLabel else "${s.scoreLabel}, ${s.score} of 5", color = Astro.colors.ink, style = Type.strong)
                                Note("Counts for ${whole(s.weight)}% of the overall score")
                            }
                        }
                        Body(s.explanation)
                        if (s.score == null) Notice("This parameter was left out and the other weights were scaled up. It does not lower the overall score.", Tone.Plain)
                        if (s.corrected) Notice("A reviewer changed this score. The AI had given ${s.aiScore?.toString() ?: "no score"}." + (s.correctionReason?.let { " Reason: $it" } ?: ""), Tone.Action)
                        s.confidence?.let { Detail("AI certainty", "${whole(it * if (it <= 1.0) 100 else 1)}%") }
                    }
                }
                item {
                    Strip(title = "What was looked for", note = "The score follows from how many of these were shown.", spacing = 0.dp) {
                        s.behaviours.forEachIndexed { n, b ->
                            if (n > 0) Line()
                            Column(Modifier.padding(vertical = 12.dp), Arrangement.spacedBy(5.dp)) {
                                Body(b.text)
                                Tags { (VERDICT[b.verdict] ?: (b.verdictLabel to Tone.Plain)).let { (text, tone) -> Tag(text, tone) } }
                                b.why?.takeIf { it.isNotBlank() }?.let { Note(it) }
                                Refs(b.refs)
                            }
                        }
                    }
                }
                if (s.evidence.isNotEmpty()) item { Strip(title = "Evidence", spacing = 10.dp) { s.evidence.forEach { Quoted(it) } } }
                s.improvement?.takeIf { it.isNotBlank() }?.let { item { Strip(title = "How to improve") { Body(it) } } }
            }
        }
    }
    evidence?.let { EvidenceSheet(id, it) { evidence = null } }
    if (correcting && s != null) {
        var score by rememberSaveable { mutableStateOf(s.score) }
        var status by rememberSaveable { mutableStateOf(if (s.score == null) s.status else "assessed") }
        ReasonSheet("Correct ${s.name.lowercase()}", "Save correction", { correcting = false }, "The AI's own score is kept next to yours.", extra = {
            Choice(listOf(1 to "1 Poor", 2 to "2 Below expectations", 3 to "3 Satisfactory", 4 to "4 Good", 5 to "5 Excellent"), score) { score = it; status = "assessed" }
            Choice(listOf("not_observable" to "Not observable", "insufficient_context" to "Too little context"), status, label = "Or leave it out of the score") { status = it; score = null }
        }, ready = (status == "assessed" && score != null && score != s.score) || (status != "assessed" && status != s.status)) { reason ->
            correcting = false
            act.run("Score corrected") { api.changeScore(s.id, score, status, reason) }
        }
    }
}
