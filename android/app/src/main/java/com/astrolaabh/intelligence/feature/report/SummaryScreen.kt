package com.astrolaabh.intelligence.feature.report

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Check
import com.astrolaabh.intelligence.core.net.CustomerReport
import com.astrolaabh.intelligence.core.net.SummaryContent
import com.astrolaabh.intelligence.core.net.SummaryItem
import com.astrolaabh.intelligence.core.net.SummaryPoint
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.conversations.EvidenceSheet
import com.astrolaabh.intelligence.feature.conversations.LocalEvidence
import com.astrolaabh.intelligence.feature.conversations.Refs
import com.astrolaabh.intelligence.navigation.*
import java.io.File

val REPORT_STATUS = mapOf("draft" to ("Draft" to Tone.Plain), "in_review" to ("Waiting for approval" to Tone.Warn), "approved" to ("Approved" to Tone.Good), "rejected" to ("Sent back for changes" to Tone.Bad))
private val DONE = mapOf("created" to "Draft written", "edited" to "Edited", "submitted" to "Submitted for approval", "approved" to "Approved", "rejected" to "Sent back", "reopened" to "Opened again")

/** The separate summary for the customer: a draft until a person approves it. */
@Composable
fun SummaryScreen(id: String) {
    val nav = LocalNavigator.current
    val context = LocalContext.current
    val parts = LocalParts.current
    val api = parts.api
    val me = LocalMe.current
    val act = doing()
    var evidence by remember { mutableStateOf<List<String>?>(null) }
    var sheet by rememberSaveable { mutableStateOf<String?>(null) }
    val model = one("customer-report-$id") { it.customerReport(id) }
    val r = model.value
    fun pdf(then: (File) -> Unit) = act.run { then(api.download("customer-reports/${r!!.id}/pdf", File(parts.shared, fileName("Consultation summary ${r.content.customerName.orEmpty()}", ".pdf")))) }
    CompositionLocalProvider(LocalEvidence provides { evidence = it }) {
        Page("Customer summary", nav.back, refreshing = model.busy && r != null, refresh = model::reload, bottom = if (r == null) null else when (r.status) {
            "draft", "rejected" -> if (r.canEdit) ({
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Secondary("Edit", Modifier.weight(1f), icon = Icons.Edit) { nav.open(SummaryEditPlace(id)) }
                    Primary("Submit", Modifier.weight(1f), enabled = r.checks.none { it.severity == "block" }, busy = act.busy) { act.run("Submitted for approval") { model.put(api.submitReport(r.id)) } }
                }
            }) else null
            "in_review" -> if (r.canApprove) ({
                Primary("Approve", icon = Icons.Check, enabled = r.checks.none { it.severity == "block" }, busy = act.busy) { sheet = "approve" }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    if (me.can("customer_reports.edit")) Secondary("Take back to edit", Modifier.weight(1f), icon = Icons.Edit) { sheet = "reopen" }
                    Secondary("Send back", Modifier.weight(1f), icon = Icons.Undo) { sheet = "return" }
                }
            }) else if (me.can("customer_reports.edit")) ({ Secondary("Take back to edit", icon = Icons.Edit) { sheet = "reopen" } }) else null
            "approved" -> ({
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Secondary("Copy text", Modifier.weight(1f), enabled = !act.busy, icon = Icons.Copy) { act.run("Text copied") { copyText(context, api.reportText(r.id)) } }
                    Primary("Share PDF", Modifier.weight(1f), busy = act.busy, icon = Icons.Share) { pdf { shareFile(context, it, PDF, "Share the customer summary") } }
                }
            })
            else -> null
        }) {
            if (r == null && model.problem?.status == 404) {
                item {
                    Empty("No summary has been written yet", "The draft uses only what was said in the conversation. You can edit it, and nothing is sent to anyone.", Icons.Document, if (me.can("customer_reports.edit")) "Write the draft" to { act.run { model.put(api.draftCustomerReport(id)) } } else null)
                }
                return@Page
            }
            loaded(model, "Opening the summary") { report ->
                item(key = "state") { State(report) { sheet = it } }
                if (report.status == "approved") item(key = "files") {
                    Strip(spacing = 4.dp) {
                        Entry("Open the PDF", icon = Icons.Document) { pdf { openFile(context, it, PDF) } }
                        Line()
                        Entry("Share as text", detail = "Ready for WhatsApp or email", icon = Icons.Share) { act.run { shareText(context, api.reportText(report.id), "Share the customer summary") } }
                    }
                }
                summary(report.content)
                if (report.history.isNotEmpty()) item(key = "history") {
                    Strip(title = "History", spacing = 8.dp) { report.history.asReversed().forEach { h -> Column { Body(listed(DONE[h.action] ?: h.action.capital(), h.by)); Note(listed(dateTime(h.at), h.note?.let { "“$it”" })) } } }
                }
            }
        }
    }
    evidence?.let { EvidenceSheet(id, it) { evidence = null } }
    if (r != null) when (sheet) {
        "approve" -> ApproveSheet(r, { sheet = null }) { ids, note -> sheet = null; act.run("Approved") { model.put(api.approveReport(r.id, ids, note)) } }
        "return" -> ReasonSheet("Send back for changes", "Send back", { sheet = null }, label = "What should change") { note -> sheet = null; act.run("Sent back") { model.put(api.returnReport(r.id, note)) } }
        "reopen" -> if (r.status == "approved") ReasonSheet("Change an approved summary", "Start a new version", { sheet = null }, "The approved version stays in the history. The new version needs its own approval.") { note -> sheet = null; act.run("New version started") { model.put(api.reopenReport(r.id, note)) } }
        else ReasonSheet("Take back to edit", "Take back", { sheet = null }, "It leaves the approval list and becomes a draft again.") { note -> sheet = null; act.run("Taken back") { model.put(api.reopenReport(r.id, note)) } }
    }
}

@Composable
private fun State(r: CustomerReport, open: (String) -> Unit) = Strip {
    Tags {
        REPORT_STATUS[r.status]?.let { (text, tone) -> Tag(text, tone) }
        if (r.revision > 1) Tag("Version ${r.revision}")
        if (r.edited) Tag("Edited by a person", icon = Icons.Edit)
        if (r.demo) Tag("Sample data", Tone.Evidence, icon = Icons.Flask)
    }
    if (r.status != "approved") {
        r.checks.forEach { CheckLine(it) }
        Note(if (r.checks.isEmpty()) "Every point below comes from the conversation. The marks show where, and only you see them." else "The marks behind each point show where it was said. Only you see them, not the customer.")
    } else {
        Note("The customer receives it only when you share it yourself.")
        if (LocalMe.current.can("customer_reports.edit")) Quiet("Change something", icon = Icons.Edit) { open("reopen") }
    }
}

@Composable
private fun CheckLine(c: Check) = Notice(c.message, when (c.severity) { "block" -> Tone.Bad; "confirm" -> Tone.Warn; else -> Tone.Plain }, title = when (c.severity) { "block" -> "Must be fixed: ${c.place}"; "confirm" -> "Please confirm: ${c.place}"; else -> c.place.ifEmpty { null } })

/** Every open point is ticked by hand, so that nobody approves by accident. */
@Composable
private fun ApproveSheet(r: CustomerReport, close: () -> Unit, approve: (List<String>, String?) -> Unit) {
    val open = r.checks.filter { it.severity == "confirm" }
    val ticked = remember(r.lockVersion) { mutableStateListOf<String>() }
    var note by rememberSaveable { mutableStateOf("") }
    Sheet("Approve this summary?", close) {
        Body("After approval it can be shared as a PDF or text. Nothing is sent by itself.")
        open.forEach { c -> Tick(c.message, c.id in ticked, help = c.place) { on -> if (on) ticked += c.id else ticked -= c.id } }
        Field("Note (optional)", note, { note = it.take(500) })
        Primary("Approve", enabled = open.all { it.id in ticked }) { approve(ticked.toList(), note.trim().ifEmpty { null }) }
        if (open.any { it.id !in ticked }) Note("Tick each point after you have checked it.")
    }
}

/** The summary as the customer will read it. */
fun LazyListScope.summary(c: SummaryContent) {
    item(key = "overview") {
        Strip(title = c.customerName?.takeIf { it.isNotBlank() }?.let { "For $it" } ?: "Overview") {
            c.astrologerName?.takeIf { it.isNotBlank() }?.let { Note("Consultation with $it") }
            if (c.overview.isNullOrBlank()) Note("No overview yet. Add one or two sentences.") else Body(c.overview)
        }
    }
    points("observations", "Observations shared by the astrologer", c.observations, "No observations were shared in the conversation.")
    remedies("gemstones", "Recommended gemstones", c.gemstones, if (c.clarifications.any { it.about == "gemstones" }) "Not clear yet. See the points to confirm below." else "No gemstone was recommended.")
    remedies("mantras", "Mantras and rituals", c.mantrasRituals, "None were suggested.")
    remedies("other", "Other remedies", c.otherRemedies, "None were discussed.")
    points("next", "Next steps", c.nextSteps, "No next steps were agreed.")
    if (c.clarifications.isNotEmpty()) points("clarify", "To confirm with the astrologer", c.clarifications, null)
    c.note?.takeIf { it.isNotBlank() }?.let { item(key = "note") { Strip(title = "Note") { Body(it) } } }
}

private fun LazyListScope.points(key: String, title: String, list: List<SummaryPoint>, empty: String?) = item(key = key) {
    Strip(title = title) { if (list.isEmpty()) empty?.let { Note(it) } else list.forEach { p -> Column { Body(p.text); Refs(p.refs) } } }
}

private fun LazyListScope.remedies(key: String, title: String, list: List<SummaryItem>, empty: String) = item(key = key) {
    Strip(title = title) {
        if (list.isEmpty()) Note(empty)
        list.forEachIndexed { n, i ->
            if (n > 0) Line()
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(i.name, color = Astro.colors.ink, style = Type.strong)
                if (i.reason.isNullOrBlank()) Note("No reason was given.") else Body("“${i.reason}”")
                i.instructions.forEach { d -> Detail(d.label, d.value) }
                i.link?.let { Detail("Product page", it.url) }
                Refs((i.refs + i.reasonRefs + i.instructions.flatMap { it.refs }).distinct())
            }
        }
    }
}
