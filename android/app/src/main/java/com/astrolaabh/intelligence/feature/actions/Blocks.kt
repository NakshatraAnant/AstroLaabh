package com.astrolaabh.intelligence.feature.actions

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Claim
import com.astrolaabh.intelligence.core.net.ConversationRef
import com.astrolaabh.intelligence.core.net.Finding
import com.astrolaabh.intelligence.core.net.FollowUp
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.conversations.Quoted
import com.astrolaabh.intelligence.navigation.*
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZoneOffset

val SEVERITY = mapOf("high" to ("High risk" to Tone.Bad), "medium" to ("Medium risk" to Tone.Warn), "low" to ("Low risk" to Tone.Plain))
private val DECIDED = mapOf("resolved" to ("Resolved" to Tone.Good), "dismissed" to ("Dismissed" to Tone.Plain), "escalated" to ("Escalated" to Tone.Bad))
private val CLAIM_TONE = mapOf("verified" to Tone.Good, "supported" to Tone.Good, "contradicted" to Tone.Bad, "requires_expert_review" to Tone.Warn, "not_verifiable" to Tone.Plain, "insufficient_context" to Tone.Plain)
val CLAIM_DECISIONS = listOf("correct" to "Correct", "incorrect" to "Incorrect", "needs_more_information" to "Needs more information")

@Composable
fun FromConversation(c: ConversationRef?) {
    if (c == null) return
    val open = LocalNavigator.current.open
    Entry(c.title, detail = listed(c.staff, c.customer), icon = Icons.Chats) { open(ConversationPlace(c.id)) }
}

/** A risk or an opportunity, its evidence, and what a person decided about it. */
@Composable
fun FindingBlock(f: Finding, showConversation: Boolean = true) {
    val api = LocalParts.current.api
    val may = LocalMe.current.can("analysis.review")
    val act = doing()
    var deciding by rememberSaveable(f.id) { mutableStateOf<String?>(null) }
    Column(Modifier.padding(vertical = 13.dp), Arrangement.spacedBy(6.dp)) {
        Text(f.title, color = Astro.colors.ink, style = Type.strong)
        Tags {
            if (f.category == "risk") SEVERITY[f.severity]?.let { (text, tone) -> Tag(text, tone) }
            DECIDED[f.status]?.let { (text, tone) -> Tag(text, tone) }
        }
        if (f.explanation.isNotBlank()) Body(f.explanation, style = Type.small)
        f.evidence.take(3).forEach { Quoted(it) }
        if (f.evidence.size > 3) Note("${f.evidence.size - 3} more passages in the management report.")
        f.resolutionReason?.let { Note("Reason: $it") }
        if (showConversation) FromConversation(f.conversation)
        if (may) FlowRow {
            if (f.status == "open" || f.status == "escalated") {
                Quiet(if (f.category == "risk") "Resolve" else "Mark as done") { deciding = "resolved" }
                Quiet("Dismiss") { deciding = "dismissed" }
                if (f.status == "open" && f.category == "risk") Quiet("Escalate") { deciding = "escalated" }
            } else Quiet("Open again") { deciding = "open" }
        }
    }
    deciding?.let { status ->
        val (title, button) = when (status) { "resolved" -> (if (f.category == "risk") "Resolve this flag" else "Mark as done") to "Save"; "dismissed" -> "Dismiss this flag" to "Dismiss"; "escalated" -> "Escalate this flag" to "Escalate"; else -> "Open this flag again" to "Open again" }
        ReasonSheet(title, button, { deciding = null }, when (status) { "dismissed" -> "Dismiss it when the AI was wrong or the point does not matter."; "escalated" -> "Managers get a notification."; else -> null }, label = if (status == "resolved") "What was done" else "Reason") { reason ->
            deciding = null
            act.run(when (status) { "resolved" -> "Resolved"; "dismissed" -> "Dismissed"; "escalated" -> "Escalated"; else -> "Opened again" }) { api.resolveFinding(f.id, status, reason) }
        }
    }
}

private val COMPARED = setOf("verified", "supported", "contradicted")

/** A statement about a product or remedy, compared with approved references. */
@Composable
fun ClaimBlock(claim: Claim, showConversation: Boolean = true) {
    val api = LocalParts.current.api
    val open = LocalNavigator.current.open
    val may = LocalMe.current.can("claims.expert_review")
    val act = doing()
    var deciding by rememberSaveable(claim.id) { mutableStateOf(false) }
    Column(Modifier.padding(vertical = 13.dp), Arrangement.spacedBy(6.dp)) {
        if (claim.evidence.isEmpty()) Body("“${claim.statement}”") else claim.evidence.take(1).forEach { Quoted(it) }
        Tags {
            Tag(claim.statusLabel, CLAIM_TONE[claim.status] ?: Tone.Plain)
            claim.expertDecision?.let { d -> Tag("Expert: ${CLAIM_DECISIONS.firstOrNull { it.first == d }?.second ?: d}", if (d == "correct") Tone.Good else if (d == "incorrect") Tone.Bad else Tone.Warn, icon = Icons.Person) }
        }
        if (claim.explanation.isNotBlank()) Body(claim.explanation, style = Type.small)
        claim.expertReason?.let { Note("Expert's reason: $it") }
        claim.source?.let { s ->
            Column {
                val word = if (claim.status in COMPARED) "Source" else "Closest approved passage"  // shown so that a person can compare; it proves nothing yet
                Note("$word: ${listed(s.title, s.location)}" + if (s.sample) " (sample data)" else "")
                s.excerpt?.takeIf { it.isNotBlank() }?.let { Note("“$it”") }
                if (s.versionId != null && LocalMe.current.can("knowledge.view")) Quiet("Open the reference") { open(DocumentPlace(s.versionId)) }
            }
        }
        if (showConversation) FromConversation(claim.conversation)
        if (may) Quiet(if (claim.expertDecision == null) "Decide as an expert" else "Change the decision") { deciding = true }
    }
    if (deciding) {
        var decision by rememberSaveable { mutableStateOf(claim.expertDecision) }
        ReasonSheet("Is this statement right?", "Save decision", { deciding = false }, "“${claim.statement}”", extra = { Choice(CLAIM_DECISIONS.map { it.first to it.second }, decision) { decision = it } }, ready = decision != null) { reason ->
            deciding = false
            act.run("Decision saved") { api.decideClaim(claim.id, decision!!, reason) }
        }
    }
}

val PRIORITY = listOf("high" to "High", "medium" to "Medium", "low" to "Low")
private val TASK = listOf("open" to "Open", "in_progress" to "In progress", "done" to "Done", "dismissed" to "Not needed")

@Composable
fun FollowUpBlock(f: FollowUp, showConversation: Boolean = true) {
    val api = LocalParts.current.api
    val may = LocalMe.current.can("followups.manage")
    val act = doing()
    var editing by rememberSaveable(f.id) { mutableStateOf(false) }
    val closed = f.status == "done" || f.status == "dismissed"
    Column(Modifier.padding(vertical = 13.dp), Arrangement.spacedBy(6.dp)) {
        Text(f.title, color = Astro.colors.ink, style = Type.strong)
        Tags {
            when {
                closed -> Tag(TASK.first { it.first == f.status }.second, if (f.status == "done") Tone.Good else Tone.Plain)
                f.overdue -> Tag(due(f.dueAt), Tone.Bad)
                f.dueAt != null -> Tag(due(f.dueAt), icon = Icons.Clock)
            }
            if (!closed && f.status == "in_progress") Tag("In progress", Tone.Action)
            if (!closed && f.priority == "high") Tag("High priority", Tone.Warn, icon = Icons.Flag)
            Tag(f.assignedName ?: "Not assigned", icon = Icons.Person)
        }
        if (f.detail.isNotBlank()) Body(f.detail, style = Type.small)
        f.evidence.take(2).forEach { Quoted(it) }
        f.note?.let { Note("Note: $it") }
        if (showConversation) FromConversation(f.conversation)
        if (may) FlowRow {
            if (!closed) Quiet("Mark as done") { act.run("Done") { api.changeFollowUp(f.id, body("status" to "done")) } } else Quiet("Open again") { act.run("Opened again") { api.changeFollowUp(f.id, body("status" to "open")) } }
            Quiet("Edit") { editing = true }
        }
    }
    if (editing) FollowUpSheet(f) { editing = false }
}

@Composable
private fun FollowUpSheet(f: FollowUp, close: () -> Unit) {
    val api = LocalParts.current.api
    val act = doing()
    var status by rememberSaveable { mutableStateOf(f.status) }
    var priority by rememberSaveable { mutableStateOf(f.priority) }
    var personId by rememberSaveable { mutableStateOf(f.assignedTo) }
    var personName by rememberSaveable { mutableStateOf(f.assignedName) }
    var dueAt by rememberSaveable { mutableStateOf(f.dueAt) }
    var note by rememberSaveable { mutableStateOf(f.note.orEmpty()) }
    var picking by remember { mutableStateOf(false) }
    if (picking) return PeopleSheet({ picking = false }) { id, name -> personId = id; personName = name; picking = false }
    Sheet("Follow-up", close) {
        Body(f.title)
        Choice(TASK, status, label = "State") { status = it }
        Choice(PRIORITY, priority, label = "Priority") { priority = it }
        Selector("Assigned to", personName, placeholder = "Nobody") { picking = true }
        DateField("Due", dueAt) { dueAt = it }
        Field("Note", note, { note = it.take(2000) }, lines = 3)
        Primary("Save", busy = act.busy) {
            act.run("Saved") {
                api.changeFollowUp(f.id, body("status" to status, "priority" to priority, "assigned_to" to personId, "unassign" to true.takeIf { personId == null && f.assignedTo != null }, "due_at" to dueAt, "note" to note.trim()))
                close()
            }
        }
    }
}

@Composable
fun PeopleSheet(close: () -> Unit, pick: (String?, String?) -> Unit) {
    val people = one("colleagues") { it.colleagues() }
    PickSheet("Assign to", people, people.value?.items.orEmpty(), { it.name }, close, { it.role }, none = "Nobody") { pick(it?.id, it?.name) }
}

@Composable
fun NewFollowUpSheet(conversationId: String, close: () -> Unit) {
    val api = LocalParts.current.api
    val act = doing()
    var title by rememberSaveable { mutableStateOf("") }
    var detail by rememberSaveable { mutableStateOf("") }
    var priority by rememberSaveable { mutableStateOf("medium") }
    var personId by rememberSaveable { mutableStateOf<String?>(null) }
    var personName by rememberSaveable { mutableStateOf<String?>(null) }
    var dueAt by rememberSaveable { mutableStateOf<String?>(null) }
    var picking by remember { mutableStateOf(false) }
    if (picking) return PeopleSheet({ picking = false }) { id, name -> personId = id; personName = name; picking = false }
    Sheet("Add a follow-up", close) {
        Field("What needs to be done", title, { title = it.take(120) }, placeholder = "Send the certificate to the customer")
        Field("Details (optional)", detail, { detail = it.take(2000) }, lines = 2)
        Choice(PRIORITY, priority, label = "Priority") { priority = it }
        Selector("Assigned to", personName, placeholder = "Nobody") { picking = true }
        DateField("Due", dueAt) { dueAt = it }
        Primary("Add follow-up", enabled = title.isNotBlank(), busy = act.busy) {
            act.run("Follow-up added") {
                api.addFollowUp(body("conversation_id" to conversationId, "title" to title.trim(), "detail" to detail.trim(), "priority" to priority, "assigned_to" to personId, "due_at" to dueAt))
                close()
            }
        }
    }
}

/** A day, stored as the end of the working day on this phone. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DateField(label: String, value: String?, hour: Int = 18, change: (String?) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Selector(label, date(value).ifEmpty { null }, placeholder = "No date", icon = Icons.Calendar) { open = true }
    if (!open) return
    val zone = ZoneId.systemDefault()
    val state = rememberDatePickerState(instant(value)?.atZone(zone)?.toLocalDate()?.atStartOfDay()?.toInstant(ZoneOffset.UTC)?.toEpochMilli())
    DatePickerDialog({ open = false }, {
        Quiet("Choose", enabled = state.selectedDateMillis != null) {
            val day: LocalDate = Instant.ofEpochMilli(state.selectedDateMillis!!).atZone(ZoneOffset.UTC).toLocalDate()
            change(day.atTime(LocalTime.of(hour, 0)).atZone(zone).toOffsetDateTime().toString())
            open = false
        }
    }, dismissButton = { if (value != null) Quiet("No date") { change(null); open = false } }) { DatePicker(state) }
}
