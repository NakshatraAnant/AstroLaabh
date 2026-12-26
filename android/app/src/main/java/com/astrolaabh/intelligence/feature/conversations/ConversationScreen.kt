package com.astrolaabh.intelligence.feature.conversations

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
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
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Conversation
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.home.KINDS
import com.astrolaabh.intelligence.navigation.*

/** One conversation: what it is, where it stands, and everything that was made from it. */
@Composable
fun ConversationScreen(id: String) {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val parts = LocalParts.current
    val model = one("conversation-$id", { c -> c.job != null }) { it.conversation(id) }
    var evidence by remember { mutableStateOf<List<String>?>(null) }
    var sheet by rememberSaveable { mutableStateOf<String?>(null) }
    val act = doing()
    val c = model.value
    val analysed = c != null && c.status == "analysed" && c.job == null
    val analysis = if (analysed && me.can("internal_reports.view")) one("analysis-$id-null") { it.analysis(id, null) } else null
    CompositionLocalProvider(LocalEvidence provides { evidence = it }) {
        Page(c?.title ?: "Conversation", nav.back, refreshing = model.busy && c != null, refresh = { model.reload(); analysis?.reload() }, actions = { if (c != null) IconAction(Icons.More, "More actions") { sheet = "menu" } }, bottom = c?.let { bottomFor(it, nav, act, parts.api) }) {
            loaded(model) { conversation ->
                item(key = "head") { Head(conversation) }
                val job = conversation.job
                when {
                    job != null -> item(key = "job") { Working(conversation) { act.run("Stopped") { parts.api.cancelJob(job.id) } } }
                    conversation.status == "failed" -> item(key = "failed") { Failed(conversation, act.busy) { act.run { parts.api.retry(id) } } }
                    conversation.status == "needs_review" -> item(key = "check") { CheckFirst(conversation) }
                }
                if (analysed) {
                    if (conversation.changedSinceAnalysis) item(key = "changed") { Strip { Notice("The text or the speakers were corrected after this analysis. Run it again to update the results.", Tone.Warn, action = if (me.can("conversations.analyse") || me.can("conversations.upload")) "Analyse again" to { act.run("Analysis started") { parts.api.analyse(id, true) } } else null) } }
                    item(key = "made") {
                        Strip(title = "Reports", spacing = 0.dp) {
                            if (me.can("internal_reports.view")) { Entry("Management report", detail = "Scores, evidence, coaching and follow-ups", icon = Icons.Chart) { nav.open(InternalReportPlace(id)) }; Line() }
                            Entry("Customer summary", detail = summaryState(conversation), icon = Icons.Document) { nav.open(SummaryPlace(id)) }
                            Line()
                            Entry(if (conversation.isCall) "Transcript" else "Messages", detail = "Read, search and correct", icon = Icons.Chats) { nav.open(ReviewPlace(id)) }
                        }
                    }
                    if (analysis != null) loaded(analysis, "Opening the report card") { reportCard(it, nav.open, null) } else item(key = "private") { Strip { Note("The scores of this conversation are visible to managers and reviewers.") } }
                }
            }
        }
    }
    evidence?.let { EvidenceSheet(id, it) { evidence = null } }
    when (sheet) {
        "menu" -> Sheet("Actions", { sheet = null }) {
            Column {
                if (me.can("conversations.edit")) Entry("Change details", detail = "Title, type, team member, customer", icon = Icons.Edit, arrow = false) { sheet = "details" }
                if (c?.status == "analysed" && c.job == null && (me.can("conversations.analyse") || me.can("conversations.upload"))) Entry("Analyse again", detail = "Earlier results stay in the history", icon = Icons.Refresh, arrow = false) { sheet = null; act.run("Analysis started") { parts.api.analyse(id, true) } }
                if (me.can("followups.manage")) Entry("Add a follow-up", icon = Icons.Clock, arrow = false) { sheet = "follow-up" }
                if (me.can("conversations.delete")) Entry("Delete conversation", detail = "Also deletes its files, results and reports", icon = Icons.Trash, arrow = false) { sheet = "delete" }
            }
        }
        "details" -> c?.let { DetailsSheet(it, { sheet = null }) }
        "follow-up" -> com.astrolaabh.intelligence.feature.actions.NewFollowUpSheet(id) { sheet = null }
        "delete" -> ReasonSheet("Delete this conversation?", "Delete for good", { sheet = null }, "The conversation, its files, scores and reports are removed from the server. This cannot be undone. The history keeps only the fact that it was deleted.", danger = true) { reason ->
            sheet = null
            act.run("Deleted") { parts.api.deleteConversation(id, reason); nav.back() }
        }
    }
}

private fun summaryState(c: Conversation) = when (c.customerReport?.status) {
    null -> "Write a draft for the customer"
    "draft" -> "Draft, not yet submitted"
    "in_review" -> "Waiting for approval"
    "approved" -> "Approved, ready to share"
    "rejected" -> "Sent back for changes"
    else -> null
}

private fun bottomFor(c: Conversation, nav: Navigator, act: Doing, api: com.astrolaabh.intelligence.core.net.Api): (@Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit)? =
    if (c.status == "needs_review" && c.job == null) ({ Primary("Check the text", icon = Icons.Eye) { nav.open(ReviewPlace(c.id)) } }) else null

@Composable
private fun Head(c: Conversation) = Strip(spacing = 8.dp) {
    Tags {
        Tag(c.typeLabel, Tone.Action)
        Tag(c.channelLabel)
        if (c.demo) Tag("Sample data", Tone.Evidence, icon = Icons.Flask)
    }
    Detail("Team member", c.staff?.name?.let { if (c.staff.attribution == "suggested") "$it (not confirmed)" else it })
    Detail("Customer", c.customer)
    Detail("Date", c.occurredAt?.let { dateTime(it) } ?: "Not known. Added ${date(c.createdAt)}")
    c.audio?.durationMs?.let { Detail("Length", clock(it)) }
    c.quality.notes.filter { it.severity != "info" }.forEach { Notice(it.message, if (it.severity == "high") Tone.Bad else Tone.Warn) }
}

@Composable
private fun Working(c: Conversation, cancel: () -> Unit) {
    val job = c.job ?: return
    Strip(title = when (job.kind) { "analyse" -> "Analysing the conversation"; "transcribe" -> "Writing the transcript"; else -> "Reading the conversation" }) {
        Progress(if (job.status == "queued") null else job.progress / 100f)
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
            Text(if (job.status == "queued") "Waiting for its turn" else job.stage ?: "Working", Modifier.weight(1f), Astro.colors.ink, style = Type.body)
            if (job.status == "running") Text("${job.progress}%", color = Astro.colors.muted, style = Type.strong)
        }
        Note(if (job.kind == "transcribe") "Long recordings take a while. You can leave this page; you get a notification when the transcript is ready." else "You can leave this page. The work goes on, and you get a notification when it is done.")
        if (job.attempts > 1) Note("Attempt ${job.attempts} of ${job.maxAttempts}")
        Quiet("Stop", onClick = cancel)
    }
}

@Composable
private fun Failed(c: Conversation, busy: Boolean, retry: () -> Unit) = Strip {
    Notice(c.lastJob?.error?.message ?: "The conversation could not be processed.", Tone.Bad, title = "This did not work")
    Primary("Try again", busy = busy, icon = Icons.Refresh, onClick = retry)
    Note("Nothing was lost. If it fails again, upload a clearer or complete file.")
}

@Composable
private fun CheckFirst(c: Conversation) = Strip(title = "Ready to check") {
    Body(if (c.isCall) "The transcript is ready. Check unclear passages and who is speaking, then start the analysis." else "The messages were read. Check unclear text and who wrote what, then start the analysis.")
    Note("Scores depend on the right text and the right speakers, so a person confirms both first.")
    c.quality.notes.filter { it.severity == "info" }.forEach { Note(it.message) }
}

@Composable
fun DetailsSheet(c: Conversation, close: () -> Unit) {
    val api = LocalParts.current.api
    val act = doing()
    var title by rememberSaveable { mutableStateOf(c.title) }
    var type by rememberSaveable { mutableStateOf(c.type) }
    var customer by rememberSaveable { mutableStateOf(c.customer.orEmpty()) }
    var staffId by rememberSaveable { mutableStateOf(c.staff?.id) }
    var staffName by rememberSaveable { mutableStateOf(c.staff?.takeIf { it.id != null }?.name) }
    var picking by remember { mutableStateOf(false) }
    val staff = one("details-staff-${c.demo}") { it.staff(null, c.demo) }
    if (picking) return PickSheet("Team member", staff, staff.value?.items.orEmpty(), { it.name }, { picking = false }, { listed(it.kind.capital(), it.team) }, none = "Not known") { staffId = it?.id; staffName = it?.name; picking = false }
    Sheet("Change details", close) {
        Field("Title", title, { title = it.take(200) })
        Choice(KINDS, type, label = "Type of conversation", help = if (type != c.type) "Another type uses another rubric. Analyse again after saving." else null) { type = it }
        Selector("Team member", staffName, placeholder = "Not known") { picking = true }
        Field("Customer", customer, { customer = it.take(120) }, help = "A name or a short label. Leave out phone numbers.")
        Primary("Save", enabled = title.isNotBlank(), busy = act.busy) {
            act.run("Saved") {
                api.changeDetails(c.id, body("title" to title.trim(), "type" to type, "customer_label" to customer.trim(), "staff_id" to staffId, "clear_staff" to (staffId == null).takeIf { it && c.staff?.id != null }))
                close()
            }
        }
    }
}
