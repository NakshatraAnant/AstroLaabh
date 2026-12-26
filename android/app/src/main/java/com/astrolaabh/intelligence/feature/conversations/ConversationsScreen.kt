package com.astrolaabh.intelligence.feature.conversations

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Conversation
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.core.work.Pending
import com.astrolaabh.intelligence.feature.home.KINDS
import com.astrolaabh.intelligence.feature.home.named
import com.astrolaabh.intelligence.feature.home.orAny
import com.astrolaabh.intelligence.navigation.*
import kotlinx.coroutines.delay

private val STATES = listOf("needs_review" to "Text to check", "analysing" to "Being analysed", "extracting" to "Being read", "analysed" to "Analysed", "failed" to "Failed")

@Composable
fun ConversationsScreen(place: ConversationsPlace) {
    val nav = LocalNavigator.current
    val parts = LocalParts.current
    val saved by parts.store.values.collectAsState()
    val scores = LocalMe.current.can("internal_reports.view")
    var source by rememberSaveable { mutableStateOf(place.source) }
    var attention by rememberSaveable { mutableStateOf(place.attention) }
    var status by rememberSaveable { mutableStateOf(place.status) }
    var type by rememberSaveable { mutableStateOf<String?>(null) }
    var staffId by rememberSaveable { mutableStateOf(place.staffId) }
    var staffName by rememberSaveable { mutableStateOf(place.staffName) }
    var typed by rememberSaveable { mutableStateOf("") }
    var text by rememberSaveable { mutableStateOf("") }
    var filtering by remember { mutableStateOf(false) }
    LaunchedEffect(typed) { if (typed != text) { delay(400); text = typed.trim() } }
    val query = listOf("source" to source, "attention" to true.takeIf { attention }, "status" to status, "type" to type, "staff_id" to staffId, "q" to text, "demo" to saved.demo)
    val list = rememberLazyListState()
    val model = many("conversations-$query", { it.id }, { rows -> rows.any { it.job != null } }) { api, offset -> api.conversations(query, offset) }
    LoadMore(list, model)
    val sending by parts.uploads.all.collectAsState()
    Page("Conversations", list = list, refreshing = model.busy && model.value != null, refresh = model::reload, actions = { BellSpace() }) {
        item { Views(listOf(null to "All", "whatsapp" to "WhatsApp", "calls" to "Calls", "meet" to "Google Meet"), source) { source = it } }
        item {
            Column(Modifier.padding(horizontal = 20.dp), Arrangement.spacedBy(8.dp)) {
                Field("Search", typed, { typed = it.take(100) }, placeholder = "Name, title or a word from the chat", end = if (typed.isEmpty()) null else ({ IconAction(Icons.Close, "Clear search") { typed = ""; text = "" } }))
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), Arrangement.spacedBy(8.dp)) {
                    if (scores) Pick("Needs attention", attention) { attention = !attention }
                    Pick(listed(type?.let { KINDS.named(it) }, status?.let { STATES.named(it) }, staffName).ifEmpty { "Filter" }, type != null || status != null || staffId != null, icon = Icons.Filter) { filtering = true }
                }
            }
        }
        val open = sending.filter { it.target == Pending.CONVERSATION && it.status != Pending.DONE }
        if (open.isNotEmpty()) item(key = "sending") {
            Strip(title = "On this phone", spacing = 0.dp) {
                open.forEachIndexed { n, u ->
                    if (n > 0) Line()
                    Entry(u.title, detail = when (u.status) { Pending.FAILED -> u.message; Pending.WAITING -> u.message ?: "Waiting for a connection"; else -> "Uploading, ${(u.share * 100).toInt()}%" }, icon = if (u.status == Pending.FAILED) Icons.Alert else Icons.Up) { nav.open(SendingPlace(u.id)) }
                }
            }
        }
        loaded(model) { rows ->
            if (rows.isEmpty()) item {
                if (text.isNotEmpty() || attention || status != null || type != null || staffId != null) Empty("Nothing matches", "Try fewer filters or another word.", Icons.Search, "Clear all" to { typed = ""; text = ""; attention = false; status = null; type = null; staffId = null; staffName = null })
                else Empty("No conversations yet", "Add a WhatsApp chat, a recording or a Google Meet transcript.", Icons.Chats, "Add a conversation" to { nav.open(AddPlace) })
            }
            itemsIndexed(rows, key = { _, c -> c.id }) { _, c -> Box(Modifier.background(Astro.colors.surface).padding(horizontal = 20.dp)) { ConversationRow(c) { nav.open(ConversationPlace(c.id)) } } }
            if (rows.isNotEmpty()) item { Note(if (model.more) "Loading more" else count(model.total, "conversation"), Modifier.padding(horizontal = 20.dp, vertical = 8.dp)) }
        }
    }
    if (filtering) Sheet("Filter", { filtering = false }) {
        val people = one("filter-people-${saved.demo}") { it.staff(null, saved.demo) }
        var picking by remember { mutableStateOf(false) }
        Choice(KINDS.orAny("Every type"), type, label = "Type of conversation") { type = it }
        Choice(STATES.orAny("Any"), status, label = "State") { status = it }
        Selector("Team member", staffName, placeholder = "Everyone") { picking = true }
        Primary("Show results") { filtering = false }
        if (picking) PickSheet("Team member", people, people.value?.items.orEmpty(), { it.name }, { picking = false }, { it.team }, none = "Everyone") { staffId = it?.id; staffName = it?.name; picking = false }
    }
}

@Composable private fun BellSpace() = com.astrolaabh.intelligence.feature.home.BellAction()

@Composable
fun ConversationRow(c: Conversation, onClick: () -> Unit) {
    val colors = Astro.colors
    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).heightIn(min = 68.dp).padding(vertical = 11.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
        Icon(when { c.channel.startsWith("meet") -> Icons.Video; c.isCall -> Icons.Mic; else -> Icons.Chats }, c.channelLabel, Modifier.size(22.dp), colors.muted)
        Column(Modifier.weight(1f), Arrangement.spacedBy(3.dp)) {
            Text(c.title, color = colors.ink, style = Type.strong, maxLines = titleLines(), overflow = TextOverflow.Ellipsis)
            Text(listed(c.typeLabel, c.staff?.takeIf { it.id != null }?.name, day(c.occurredAt ?: c.createdAt)), color = colors.muted, style = Type.small)
            val job = c.job
            val tags = when {
                job != null -> listOf((job.stage ?: "Waiting to start") + (if (job.progress > 0) ", ${job.progress}%" else "") to Tone.Action)
                c.status == "failed" -> listOf("Could not be processed" to Tone.Bad)
                c.status == "needs_review" -> listOf("Check the text" to Tone.Action)
                c.changedSinceAnalysis -> listOf("Changed since the analysis" to Tone.Warn)
                else -> emptyList()
            } + (if (c.needsAttention) listOf((if ((c.openHighRisks ?: 0) > 0) count(c.openHighRisks ?: 0, "high risk") else "Needs attention") to Tone.Bad) else emptyList())
            if (tags.isNotEmpty()) Tags { tags.forEach { (text, tone) -> Tag(text, tone) } }
        }
        if (c.score != null) ScoreDial(c.score, c.coverage, size = 54.dp) else Icon(Icons.Next, null, Modifier.size(18.dp), colors.muted)
    }
}
