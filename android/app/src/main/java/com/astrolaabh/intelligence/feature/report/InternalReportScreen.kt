package com.astrolaabh.intelligence.feature.report

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.InternalReport
import com.astrolaabh.intelligence.core.net.ReportSection
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.actions.ClaimBlock
import com.astrolaabh.intelligence.feature.actions.FindingBlock
import com.astrolaabh.intelligence.feature.actions.FollowUpBlock
import com.astrolaabh.intelligence.feature.conversations.*
import com.astrolaabh.intelligence.navigation.*
import java.io.File

const val PDF = "application/pdf"

/** The full internal assessment. It is never part of what a customer receives. */
@Composable
fun InternalReportScreen(id: String) {
    val nav = LocalNavigator.current
    val context = LocalContext.current
    val parts = LocalParts.current
    val act = doing()
    var evidence by remember { mutableStateOf<List<String>?>(null) }
    val model = one("internal-report-$id") { it.internalReport(id) }
    fun pdf(then: (File) -> Unit) = act.run { then(parts.api.download("conversations/$id/internal-report.pdf", File(parts.shared, fileName("Internal report ${model.value?.title.orEmpty()}", ".pdf")))) }
    CompositionLocalProvider(LocalEvidence provides { evidence = it }) {
        Page("Management report", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload, bottom = if (model.value == null) null else ({
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Secondary("Open PDF", Modifier.weight(1f), enabled = !act.busy, icon = Icons.Document) { pdf { openFile(context, it, PDF) } }
                Primary("Share PDF", Modifier.weight(1f), busy = act.busy, icon = Icons.Share) { pdf { shareFile(context, it, PDF, "Share the internal report") } }
            }
        })) {
            loaded(model, "Opening the report") { r ->
                item(key = "head") { Head(r) }
                items(r.sections, key = { it.key }) { Section(it) }
                item(key = "scores") { Strip(title = "Scores by parameter", spacing = 0.dp) { r.analysis.scores.forEachIndexed { n, s -> if (n > 0) Line(); ParameterLine(s) { nav.open(ParameterPlace(id, s.key)) } } } }
                if (r.analysis.limits.isNotEmpty()) item(key = "limits") { Strip(title = "What this report cannot show") { r.analysis.limits.forEach { l -> Column { Text(l.label, color = Astro.colors.ink, style = Type.strong); Note(l.message); Refs(l.refs) } } } }
            }
        }
    }
    evidence?.let { EvidenceSheet(id, it) { evidence = null } }
}

@Composable
private fun Head(r: InternalReport) = Strip {
    Notice("Internal. Do not share this with customers.", Tone.Plain)
    Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(18.dp), Alignment.CenterVertically) {
        ScoreDial(r.analysis.score, r.analysis.coverage, size = 118.dp)
        Column(Modifier.weight(1f), Arrangement.spacedBy(3.dp)) {
            Text(r.title, color = Astro.colors.ink, style = Type.strong)
            Note(listed(r.typeLabel, r.channelLabel))
            Note(listed(r.staff?.let { if (r.staffConfirmed) it else "$it (not confirmed)" }, r.customer))
            r.occurredAt?.let { Note(dateTime(it)) }
            Text("Evidence for ${whole(r.analysis.coverage)}% of the rubric", color = Astro.colors.brass, style = Type.small)
        }
    }
    r.analysis.scoreNote?.takeIf { it.isNotBlank() }?.let { Note(it) }
    r.summary?.takeIf { it.isNotBlank() }?.let { Body(it) }
}

@Composable
private fun Section(s: ReportSection) = Strip(title = s.title, note = s.note, spacing = 10.dp) {
    val score = s.score
    if (score != null) {
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
            Text(if (score.score == null) score.statusLabel else "${score.scoreLabel}, ${score.score} of 5", Modifier.weight(1f), Astro.colors.ink, style = Type.strong)
            if (score.score != null) Marks(score.score)
        }
        if (score.explanation.isNotBlank()) Body(score.explanation, style = Type.small)
        score.evidence.take(4).forEach { Quoted(it) }
    }
    s.items.forEach { SaidPoint(it) }
    s.remedies.forEachIndexed { n, r -> if (n > 0) Line(); RemedyBlock(r) }
    s.claims.forEachIndexed { n, c -> if (n > 0) Line(); ClaimBlock(c, showConversation = false) }
    s.questions.forEachIndexed { n, q ->
        if (n > 0) Line()
        Body("“${q.text}”")
        Tags { answerTone(q.status).let { (text, tone) -> Tag(text, tone) } }
        q.note?.takeIf { it.isNotBlank() }?.let { Note(it) }
        Refs(listOfNotNull(q.ref, q.answerRef))
    }
    s.findings.forEachIndexed { n, f -> if (n > 0) Line(); FindingBlock(f, showConversation = false) }
    if (s.findings.isNotEmpty() && s.followUps.isNotEmpty()) Line()
    s.followUps.forEachIndexed { n, f -> if (n > 0) Line(); FollowUpBlock(f, showConversation = false) }
    val nothing = score == null && s.items.isEmpty() && s.remedies.isEmpty() && s.claims.isEmpty() && s.questions.isEmpty() && s.findings.isEmpty() && s.followUps.isEmpty()
    if (nothing || (score != null && s.claims.isEmpty() && s.empty != null && s.key == "knowledge")) s.empty?.let { Note(it) }
}
