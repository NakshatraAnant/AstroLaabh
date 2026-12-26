package com.astrolaabh.intelligence.feature.actions

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Claim
import com.astrolaabh.intelligence.core.net.Finding
import com.astrolaabh.intelligence.core.net.FollowUp
import com.astrolaabh.intelligence.core.net.Page as Rows
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.conversations.EvidenceSheet
import com.astrolaabh.intelligence.feature.conversations.LocalEvidence
import com.astrolaabh.intelligence.feature.home.BellAction
import com.astrolaabh.intelligence.navigation.*

/** Everything that waits for a person: risks, follow-ups, statements for an expert and possible opportunities. */
@Composable
fun ActionsScreen(place: ActionsPlace) {
    val me = LocalMe.current
    val views = buildList {
        if (me.can("internal_reports.view")) add("flags" to "Risks")
        if (me.can("followups.manage") || me.can("internal_reports.view")) add("follow-ups" to "Follow-ups")
        if (me.can("internal_reports.view")) { add("statements" to "Statements"); add("opportunities" to "Opportunities") }
    }
    var view by rememberSaveable { mutableStateOf(place.view.takeIf { v -> views.any { it.first == v } } ?: views.firstOrNull()?.first ?: "none") }
    val header: @Composable () -> Unit = { Views(views, view) { view = it } }
    when (view) {
        "flags", "opportunities" -> Findings(if (view == "flags") "risk" else "opportunity", place.takeIf { it.view == view }, header)
        "follow-ups" -> Tasks(header)
        "statements" -> Statements(header)
        else -> Page("Actions") { item { Empty("Nothing to decide here", "Your role has no open actions.", Icons.Done) } }
    }
}

@Composable
private fun Findings(category: String, place: ActionsPlace?, header: @Composable () -> Unit) {
    val saved by LocalParts.current.store.values.collectAsState()
    var status by rememberSaveable(category) { mutableStateOf(place?.status ?: "open") }
    var severity by rememberSaveable(category) { mutableStateOf(place?.severity) }
    var kind by rememberSaveable(category) { mutableStateOf(place?.kind) }
    val query = listOf("category" to category, "status" to status, "severity" to severity, "kind" to kind, "demo" to saved.demo)
    Listed("Actions", "findings-$query", header, { api, offset -> api.findings(query, offset) }, { it.id }, { f: Finding -> f.conversationId }, Icons.Done, if (status == "open") "No open ${if (category == "risk") "risks" else "opportunities"}" else "Nothing here", "New ones appear after conversations are analysed.", filters = {
        listOf("open" to "Open", "escalated" to "Escalated", "resolved" to "Resolved", "dismissed" to "Dismissed").filter { category == "risk" || it.first != "escalated" }.forEach { (key, name) -> Pick(name, status == key) { status = key } }
        if (category == "risk") PRIORITY.forEach { (key, name) -> Pick("$name risk", severity == key) { severity = if (severity == key) null else key } }
        kind?.let { k -> Pick(k.replace('_', ' ').capital(), true) { kind = null } }
    }) { FindingBlock(it) }
}

@Composable
private fun Tasks(header: @Composable () -> Unit) {
    val saved by LocalParts.current.store.values.collectAsState()
    var status by rememberSaveable { mutableStateOf("active") }
    var mine by rememberSaveable { mutableStateOf(false) }
    var overdue by rememberSaveable { mutableStateOf(false) }
    val query = listOf("status" to status, "mine" to true.takeIf { mine }, "overdue" to true.takeIf { overdue }, "demo" to saved.demo)
    Listed("Actions", "follow-ups-$query", header, { api, offset -> api.followUps(query, offset) }, { it.id }, { f: FollowUp -> f.conversationId }, Icons.Done, "No follow-ups here", if (mine) "Nothing is assigned to you." else "The analysis suggests follow-ups, and you can add your own in a conversation.", filters = {
        listOf("active" to "To do", "done" to "Done", "dismissed" to "Not needed").forEach { (key, name) -> Pick(name, status == key) { status = key } }
        Pick("Assigned to me", mine) { mine = !mine }
        Pick("Overdue", overdue) { overdue = !overdue }
    }) { FollowUpBlock(it) }
}

@Composable
private fun Statements(header: @Composable () -> Unit) {
    val saved by LocalParts.current.store.values.collectAsState()
    var state by rememberSaveable { mutableStateOf("to_review") }
    Listed("Actions", "claims-$state-${saved.demo}", header, { api, offset -> api.claims(state, saved.demo, offset) }, { it.id }, { c: Claim -> c.conversationId }, Icons.Done, "No statements here", "Statements that no approved reference covers wait here for an expert.", filters = {
        listOf("to_review" to "To verify", "contradicted" to "Contradicted", "decided" to "Decided", "all" to "All").forEach { (key, name) -> Pick(name, state == key) { state = key } }
    }) { ClaimBlock(it) }
}

@Composable
private fun <T : Any> Listed(
    title: String, key: String, header: @Composable () -> Unit, get: suspend (com.astrolaabh.intelligence.core.net.Api, Int) -> Rows<T>, id: (T) -> String, conversation: (T) -> String, icon: androidx.compose.ui.graphics.vector.ImageVector, empty: String, emptyText: String, filters: @Composable () -> Unit, block: @Composable (T) -> Unit,
) {
    val list = rememberLazyListState()
    val model = many(key, id, get = get)
    var evidence by remember { mutableStateOf<Pair<String, List<String>>?>(null) }
    LoadMore(list, model)
    Page(title, list = list, refreshing = model.busy && model.value != null, refresh = model::reload, actions = { BellAction() }) {
        item(key = "views") { header() }
        item(key = "filters") { Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp), Arrangement.spacedBy(8.dp)) { filters() } }
        loaded(model) { rows ->
            if (rows.isEmpty()) item { Empty(empty, emptyText, icon) }
            items(rows, key = id) { row -> CompositionLocalProvider(LocalEvidence provides { evidence = conversation(row) to it }) { Box(Modifier.background(Astro.colors.surface).padding(horizontal = 20.dp)) { block(row) } } }
            if (rows.isNotEmpty()) item { Note(if (model.more) "Loading more" else count(model.total, "entry", "entries"), Modifier.padding(horizontal = 20.dp, vertical = 8.dp)) }
        }
    }
    evidence?.let { (id, refs) -> EvidenceSheet(id, refs) { evidence = null } }
}
