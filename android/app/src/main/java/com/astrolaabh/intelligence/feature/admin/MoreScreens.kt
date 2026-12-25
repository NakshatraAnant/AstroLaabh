package com.astrolaabh.intelligence.feature.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.BuildConfig
import com.astrolaabh.intelligence.core.net.Notice as Update
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.home.BellAction
import com.astrolaabh.intelligence.feature.signin.NewPasswordForm
import com.astrolaabh.intelligence.navigation.*

private class Link(val name: String, val detail: String, val icon: ImageVector, val place: Place, val shown: Boolean = true)

/** The way to every section that is not a tab. People see only what their role may open. */
@Composable
fun MoreScreen() {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val store = LocalParts.current.store
    val saved by store.values.collectAsState()
    Page("More", actions = { BellAction() }) {
        item(key = "account") {
            Strip(spacing = 0.dp) { Entry(me.name, detail = "${me.roleName}, account and app settings", icon = Icons.Person) { nav.open(AccountPlace) } }
        }
        group("Conversations", nav.open,
            Link("WhatsApp chats", "Screenshots and exported chats", Icons.Chats, ConversationsPlace("whatsapp")),
            Link("Calls and recordings", "Consultations, sales and support", Icons.Phone, ConversationsPlace("calls")),
            Link("Google Meet consultations", "Recordings, transcripts and import", Icons.Video, MeetPlace),
            Link("Customer summaries", "Drafts and approvals", Icons.Document, ApprovalsPlace, me.can("customer_reports.edit") || me.can("customer_reports.approve")),
        )
        group("Insight", nav.open,
            Link("Management analytics", "Gaps, customers and opportunities", Icons.Chart, AnalyticsPlace(), me.can("analytics.view")),
            Link("Employees", "Trends and coaching", Icons.People, PeoplePlace("employee"), me.can("analytics.view")),
            Link("Astrologers", "Consultation quality", Icons.Star, PeoplePlace("astrologer"), me.can("analytics.view")),
            Link("Risks and interventions", "Flags that need a decision", Icons.Alert, ActionsPlace("flags"), me.can("internal_reports.view")),
        )
        group("Standards", nav.open,
            Link("Knowledge base", "Approved references for statements", Icons.Book, KnowledgePlace, me.can("knowledge.view")),
            Link("Scoring rubrics", "What is judged, and with what weight", Icons.Rubric, RubricsPlace, me.can("internal_reports.view")),
            Link("AI quality tests", "Results measured on known cases", Icons.Flask, QualityPlace, me.can("evaluation.run")),
            Link("Corrections", "What reviewers changed", Icons.Edit, CorrectionsPlace, me.can("analysis.review")),
        )
        group("Administration", nav.open,
            Link("Accounts", "Who can sign in, and with which role", Icons.Lock, UsersPlace, me.can("users.manage")),
            Link("Team members", "Employees and astrologers", Icons.People, TeamPlace, me.can("users.manage")),
            Link("Settings", "Storage time, approval and severity", Icons.Settings, SystemSettingsPlace, me.can("settings.manage")),
            Link("System state", "Server, AI models and queue", Icons.Server, SystemStatePlace, me.can("evaluation.run")),
            Link("Processing history", "What the server has worked on", Icons.Refresh, JobsPlace, me.can("conversations.upload")),
            Link("Audit history", "Who did what, and when", Icons.History, AuditPlace, me.can("audit.view")),
        )
        item(key = "sample") { Strip { Toggle("Show sample data", saved.demo, help = "Made-up conversations for training and demonstrations. They never mix with real ones.") { on -> store.change { it.copy(demo = on) } } } }
        item(key = "version") { Note("AstroLaabh Intelligence ${BuildConfig.VERSION_NAME}", Modifier.padding(horizontal = 20.dp, vertical = 6.dp)) }
    }
}

private fun LazyListScope.group(title: String, open: (Place) -> Unit, vararg links: Link) {
    val shown = links.filter { it.shown }
    if (shown.isNotEmpty()) item(key = title) { Strip(title = title, spacing = 0.dp) { shown.forEachIndexed { n, l -> if (n > 0) Line(); Entry(l.name, detail = l.detail, icon = l.icon) { open(l.place) } } } }
}

private val UPDATE_ICONS = mapOf(
    "analysis_ready" to Icons.Done, "approval_needed" to Icons.Document, "assigned" to Icons.Clock, "escalated" to Icons.Flag, "expert_decision" to Icons.Gem, "expert_review" to Icons.Gem, "high_risk" to Icons.Alert, "job_failed" to Icons.Alert,
    "knowledge_rejected" to Icons.Book, "knowledge_review" to Icons.Book, "report_rejected" to Icons.Undo, "review_needed" to Icons.Edit,
)

@Composable
fun NoticesScreen() {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    val list = rememberLazyListState()
    val model = many("notices", { it.id }) { a, offset -> a.notices(offset).let { com.astrolaabh.intelligence.core.net.Page(it.items, it.total, it.hasMore) } }
    LoadMore(list, model)
    val unread = model.value.orEmpty().any { !it.read }
    Page("Notifications", nav.back, list, model.busy && model.value != null, model::reload, actions = { if (unread) Quiet("Mark all as read", enabled = !act.busy) { act.run { api.markRead(null) } } }) {
        loaded(model) { rows ->
            if (rows.isEmpty()) item { Empty("No notifications", "You are told here when a conversation needs you.", Icons.Bell) }
            items(rows, key = { it.id }) { n -> UpdateLine(n) { if (!n.read) act.run { api.markRead(listOf(n.id)) }; nav.open(target(n) ?: return@UpdateLine) } }
        }
    }
}

/** Where a notification leads. */
private fun target(n: Update): Place? = when {
    n.kind == "assigned" -> ActionsPlace("follow-ups")
    n.kind == "approval_needed" || n.kind == "report_rejected" -> n.conversationId?.let(::SummaryPlace)
    n.kind.startsWith("knowledge_") -> KnowledgePlace
    else -> n.conversationId?.let(::ConversationPlace)
}

@Composable
private fun UpdateLine(n: Update, open: () -> Unit) = Row(Modifier.fillMaxWidth().background(Astro.colors.surface).clickable(role = Role.Button, onClick = open).padding(horizontal = 20.dp, vertical = 13.dp), Arrangement.spacedBy(14.dp)) {
    Icon(UPDATE_ICONS[n.kind] ?: Icons.Bell, null, Modifier.size(22.dp), if (n.read) Astro.colors.muted else Astro.colors.teal)
    Column(Modifier.weight(1f), Arrangement.spacedBy(2.dp)) {
        Text(n.title, color = Astro.colors.ink, style = if (n.read) Type.body else Type.strong)
        if (n.body.isNotBlank()) Body(n.body, style = Type.small)
        Note(listed(dateTime(n.createdAt), if (n.read) null else "unread"))
    }
    if (!n.read) Box(Modifier.align(Alignment.CenterVertically).size(9.dp).clip(CircleShape).background(Astro.colors.red))
}

/** The signed-in person and the settings of this phone. */
@Composable
fun AccountScreen() {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val parts = LocalParts.current
    val saved by parts.store.values.collectAsState()
    val say = LocalMessages.current
    val act = doing()
    var password by rememberSaveable { mutableStateOf(false) }
    var leaving by rememberSaveable { mutableStateOf(false) }
    val devices = one("sessions") { it.sessions() }
    Page("Account", nav.back) {
        item {
            Strip(title = me.name) {
                Column { Detail("Email", me.email); Detail("Role", me.roleName); Detail("Server", saved.server?.removePrefix("https://")?.trimEnd('/')) }
                Secondary("Change password", icon = Icons.Lock) { password = true }
            }
        }
        item {
            Strip(title = "This phone") {
                Choice(listOf("system" to "Like the phone", "light" to "Light", "dark" to "Dark"), saved.theme, label = "Appearance") { v -> parts.store.change { it.copy(theme = v) } }
                Toggle("Notifications", saved.notify, help = "Checks for news about every 15 minutes. No customer names appear on the lock screen.") { on -> parts.store.change { it.copy(notify = on) } }
                Toggle("Block screenshots", saved.blockScreenshots, help = "Customer data cannot be captured or recorded from the screen.") { on -> parts.store.change { it.copy(blockScreenshots = on) } }
            }
        }
        item {
            Strip(title = "Signed-in devices", spacing = 0.dp) {
                val rows = devices.value
                if (rows == null) Note(devices.problem?.message ?: "Loading")
                rows?.forEachIndexed { n, d ->
                    if (n > 0) Line()
                    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) { Body(d.device?.ifBlank { null } ?: "Unknown device"); Note(if (d.current) "This phone" else "Last used ${dateTime(d.lastUsed)}") }
                        if (!d.current) Quiet("Sign out", danger = true, enabled = !act.busy) { act.run("Signed out on that device") { parts.api.endSession(d.id) } }
                    }
                }
            }
        }
        item { Strip { Secondary("Sign out", icon = Icons.Leave, danger = true) { leaving = true } } }
    }
    if (password) Sheet("Change password", { password = false }) {
        Body("Other devices are signed out when you save.")
        NewPasswordForm(first = false) { password = false; say("Password saved") }
    }
    if (leaving) Sheet("Sign out?", { leaving = false }) {
        Body("Uploads that have not been sent yet are removed from this phone.")
        Secondary("Sign out", danger = true, enabled = !act.busy) { act.run { parts.session.signOut() } }
    }
}
