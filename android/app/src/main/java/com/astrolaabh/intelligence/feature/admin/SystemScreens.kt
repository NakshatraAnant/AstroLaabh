package com.astrolaabh.intelligence.feature.admin

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.AuditEntry
import com.astrolaabh.intelligence.core.net.AuditState
import com.astrolaabh.intelligence.core.net.Job
import com.astrolaabh.intelligence.core.net.RiskKind
import com.astrolaabh.intelligence.core.net.Setting
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.quality.plain
import com.astrolaabh.intelligence.navigation.*
import kotlinx.coroutines.delay
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull

private val LEVELS = listOf("low" to "Low", "medium" to "Medium", "high" to "High")

@Composable
fun SystemSettingsScreen() {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    val model = one("settings") { it.settings() }
    val save: (String, Any) -> Unit = { key, value -> act.run("Saved") { api.changeSetting(key, value) } }
    Page("Settings", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload) {
        loaded(model) { d ->
            items(d.items, key = { it.key }) { s ->
                when (s.type) {
                    "integer" -> NumberSetting(s, act.busy) { save(s.key, it) }
                    "boolean" -> Strip { Toggle(s.label, (s.value as? JsonPrimitive)?.booleanOrNull == true, help = s.help, enabled = !act.busy) { save(s.key, it) } }
                    "severity" -> Severity(s, d.riskKinds, act.busy) { save(s.key, it) }
                }
            }
        }
    }
}

@Composable
private fun NumberSetting(s: Setting, busy: Boolean, save: (Int) -> Unit) {
    val now = (s.value as? JsonPrimitive)?.intOrNull
    var text by rememberSaveable(now) { mutableStateOf(now?.toString().orEmpty()) }
    val number = text.trim().toIntOrNull()
    val fits = number != null && number >= (s.min ?: Int.MIN_VALUE) && number <= (s.max ?: Int.MAX_VALUE)
    Strip {
        Field(s.label, text, { text = it.take(6) }, help = s.help, keyboard = KeyboardType.Number, problem = if (fits) null else "Enter a whole number from ${s.min} to ${s.max}.")
        if (number != now) Primary("Save", enabled = fits, busy = busy) { number?.let(save) }
    }
}

@Composable
private fun Severity(s: Setting, kinds: List<RiskKind>, busy: Boolean, save: (Map<String, String>) -> Unit) {
    val chosen = (s.value as? JsonObject).orEmpty().mapValues { (it.value as? JsonPrimitive)?.contentOrNull.orEmpty() }
    Strip(title = s.label, note = s.help, spacing = 14.dp) {
        kinds.forEach { k ->
            Choice(LEVELS, chosen[k.kind] ?: k.default, label = k.label) { level -> if (!busy) save(if (level == k.default) chosen - k.kind else chosen + (k.kind to level)) }
        }
        if (chosen.isNotEmpty()) Quiet("Back to the defaults", enabled = !busy) { save(emptyMap()) }
    }
}

@Composable
fun SystemStateScreen() {
    val nav = LocalNavigator.current
    val model = one("system") { it.system() }
    Page("System state", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload) {
        loaded(model) { s ->
            item(key = "server") {
                Strip(title = "Server", spacing = 8.dp) {
                    if (s.worker.running) Notice("The server is processing uploads.", Tone.Good) else Notice("The processing service is not running, so uploads wait." + s.worker.lastSeen?.let { " It was last seen ${dateTime(it)}." }.orEmpty(), Tone.Bad)
                    Column {
                        Detail("Version", s.version)
                        Detail("Environment", s.environment.capital())
                        Detail("Database", if (s.database == "ok") "Working" else s.database)
                        Detail("Waiting", count(s.queue.waiting, "job"))
                        Detail("Running", count(s.queue.running, "job"))
                        Detail("Failed today", count(s.queue.failedToday, "job"))
                        Detail("Free memory", "%,d of %,d MB".format(java.util.Locale.ENGLISH, s.memory.free, s.memory.total))
                    }
                    Entry("Processing history", icon = Icons.Refresh) { nav.open(JobsPlace) }
                }
            }
            item(key = "models") {
                Strip(title = "AI models", note = "All of them run on AstroLaabh's own server. Conversations are not sent to an outside AI service.", spacing = 8.dp) {
                    s.models.forEach { m -> Row(verticalAlignment = Alignment.CenterVertically) { Column(Modifier.weight(1f)) { Body(m.name); Note(listed(m.id, m.where)) }; Tag(if (m.ready) "Installed" else "Not installed", if (m.ready) Tone.Good else Tone.Warn) } }
                }
            }
            item(key = "optional") {
                Strip(title = "Optional parts", spacing = 8.dp) { s.optional.forEach { o -> Notice(o.note.orEmpty().ifEmpty { "Set up." }, if (o.configured) Tone.Good else Tone.Plain, title = o.name) } }
            }
        }
    }
}

private val JOB_STATUS = mapOf("queued" to ("Waiting" to Tone.Plain), "running" to ("Running" to Tone.Action), "succeeded" to ("Finished" to Tone.Good), "failed" to ("Failed" to Tone.Bad), "cancelled" to ("Cancelled" to Tone.Plain))

@Composable
fun JobsScreen() {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    var status by rememberSaveable { mutableStateOf<String?>(null) }
    val list = rememberLazyListState()
    val model = many("jobs-$status", { it.id }, { rows -> rows.any(Job::active) }) { a, offset -> a.jobs(status, offset) }
    LoadMore(list, model)
    Page("Processing history", nav.back, list, model.busy && model.value != null, model::reload) {
        item(key = "filter") {
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp), Arrangement.spacedBy(8.dp)) {
                Pick("All", status == null) { status = null }
                JOB_STATUS.forEach { (key, value) -> Pick(value.first, status == key) { status = key } }
            }
        }
        loaded(model) { rows ->
            if (rows.isEmpty()) item { Empty("Nothing here", "Uploads and analyses appear here while the server works on them.", Icons.Clock) }
            items(rows, key = { it.id }) { j -> JobBlock(j, act.busy, { act.run("Cancelled") { api.cancelJob(j.id) } }) { j.conversationId?.let { nav.open(ConversationPlace(it)) } } }
        }
    }
}

@Composable
private fun JobBlock(j: Job, busy: Boolean, cancel: () -> Unit, open: () -> Unit) = Strip(spacing = 6.dp) {
    Text(j.label, color = Astro.colors.ink, style = Type.strong)
    j.conversation?.let { Body(it, style = Type.small) }
    Tags { JOB_STATUS[j.status]?.let { (text, tone) -> Tag(text, tone) }; if (j.attempts > 1) Tag("Attempt ${j.attempts} of ${j.maxAttempts}") }
    if (j.active) { Progress(if (j.status == "queued") null else j.progress / 100f); j.stage?.let { Note(it) } }
    j.error?.message?.let { Notice(it, Tone.Bad) }
    Note(listed(dateTime(j.createdAt), took(j)))
    if (j.active || j.conversationId != null) Row { if (j.conversationId != null) Quiet("Open conversation", onClick = open); if (j.active) Quiet("Cancel", enabled = !busy, danger = true, onClick = cancel) }
}

private fun took(j: Job): String? {
    val seconds = java.time.Duration.between(instant(j.startedAt) ?: return null, instant(j.finishedAt) ?: return null).seconds
    return when { seconds < 1 -> "took under a second"; seconds < 60 -> "took ${count(seconds.toInt(), "second")}"; else -> "took ${count((seconds / 60).toInt(), "minute")}" }
}

private val AREAS = listOf(
    null to "All", "auth." to "Sign-in", "conversation." to "Conversations", "media." to "Files opened", "customer_report." to "Customer summaries", "score." to "Scores", "claim." to "Statements", "finding." to "Risks", "knowledge." to "Knowledge", "rubric." to "Rubrics", "user." to "Accounts", "setting." to "Settings",
)

/** What happened, in words. New kinds of entries are shown by their own name until they get one here. */
private val EVENTS = mapOf(
    "auth.login" to "Signed in", "auth.login_failed" to "Sign-in failed", "auth.login_blocked" to "Sign-in blocked after too many attempts", "auth.logout" to "Signed out", "auth.password_changed" to "Password changed", "auth.refresh_reused" to "Old sign-in used again, session ended", "auth.session_ended" to "Signed out on another device",
    "conversation.uploaded" to "Conversation added", "conversation.extracted" to "Text read", "conversation.transcribed" to "Recording transcribed", "conversation.transcript_imported" to "Transcript read", "conversation.updated" to "Conversation details changed", "conversation.analysed" to "Conversation analysed", "conversation.deleted" to "Conversation deleted", "conversation.expired" to "Conversation deleted after its storage time",
    "messages.corrected" to "Text corrected", "speakers.confirmed" to "Speakers confirmed", "analysis.requested" to "Analysis started", "media.opened" to "Original file opened", "score.corrected" to "Score corrected", "question.corrected" to "Question corrected", "claim.decided" to "Statement decided by an expert", "finding.updated" to "Risk decided", "feedback.decided" to "Correction reviewed",
    "follow_up.created" to "Follow-up added", "follow_up.updated" to "Follow-up changed", "internal_report.exported" to "Management report exported", "analytics.exported" to "Analytics exported",
    "customer_report.created" to "Customer summary drafted", "customer_report.edited" to "Customer summary edited", "customer_report.submitted" to "Customer summary sent for approval", "customer_report.approved" to "Customer summary approved", "customer_report.rejected" to "Customer summary sent back", "customer_report.reopened" to "Customer summary opened again", "customer_report.restored" to "Customer summary restored", "customer_report.exported" to "Customer summary exported",
    "knowledge.uploaded" to "Document added", "knowledge.extracted" to "Document read", "knowledge.approved" to "Document approved", "knowledge.rejected" to "Document rejected", "knowledge.archived" to "Document archived", "rubric.created" to "Rubric version made", "rubric.activated" to "Rubric version put to use", "evaluation.started" to "Quality tests started",
    "meet.connect_started" to "Google connection started", "meet.connected" to "Google connected", "meet.disconnected" to "Google disconnected", "meet.import_requested" to "Meeting import started", "meet.imported" to "Meeting imported", "job.cancelled" to "Work cancelled", "job.failed" to "Work failed", "job.retried" to "Work started again",
    "user.created" to "Account added", "user.updated" to "Account changed", "staff.created" to "Team member added", "staff.updated" to "Team member changed", "setting.changed" to "Setting changed",
)

/** Who did what. Every entry is chained to the one before it, so a change or a missing entry can be found. */
@Composable
fun AuditScreen() {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    var area by rememberSaveable { mutableStateOf<String?>(null) }
    var who by rememberSaveable { mutableStateOf("") }
    var asked by rememberSaveable { mutableStateOf("") }
    var checked by remember { mutableStateOf<AuditState?>(null) }
    LaunchedEffect(who) { delay(350); asked = who.trim() }
    val list = rememberLazyListState()
    val query = listOf("action" to area, "actor" to asked.ifEmpty { null })
    val model = many("audit-$query", { it.id }) { a, offset -> a.audit(query, offset) }
    LoadMore(list, model)
    Page("Audit history", nav.back, list, model.busy && model.value != null, model::reload) {
        item(key = "check") {
            Strip {
                checked?.let { c -> Notice(if (c.intact) "${count(c.checked, "entry", "entries")} checked. None was changed or removed." else c.message, if (c.intact) Tone.Good else Tone.Bad) }
                Secondary("Check that nothing was changed", icon = Icons.Shield, enabled = !act.busy) { act.run { checked = api.checkAudit() } }
                Field("Person", who, { who = it.take(100) }, placeholder = "Email address")
            }
        }
        item(key = "filter") { Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp), Arrangement.spacedBy(8.dp)) { AREAS.forEach { (key, name) -> Pick(name, area == key) { area = key } } } }
        loaded(model) { rows ->
            if (rows.isEmpty()) item { Empty("No entries", icon = Icons.History) }
            items(rows, key = { it.id }) { AuditLine(it) }
        }
    }
}

@Composable
private fun AuditLine(a: AuditEntry) = Strip(spacing = 3.dp) {
    val event = EVENTS[a.action] ?: a.action.replace('.', ' ').replace('_', ' ').capital()
    Text(if (a.entityType == "setting" && a.entityId != null) "$event: ${a.entityId.replace('_', ' ')}" else event, color = Astro.colors.ink, style = Type.strong)
    Note(listed(dateTime(a.at), a.actor ?: "the server", a.ip))
    if (a.detail.isNotEmpty()) Note(a.detail.entries.joinToString(", ") { (key, value) -> "${key.replace('_', ' ')}: ${plain(value)}" }.take(400))
}
