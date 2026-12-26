package com.astrolaabh.intelligence.feature.home

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Text
import androidx.compose.foundation.background
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Average
import com.astrolaabh.intelligence.core.net.Dashboard
import com.astrolaabh.intelligence.core.net.Page
import com.astrolaabh.intelligence.core.net.Scope
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.conversations.ConversationRow
import com.astrolaabh.intelligence.navigation.*

@Composable
fun HomeScreen() = if (LocalMe.current.can("analytics.view")) Overview() else MyWork()

@Composable
fun BellAction() {
    val open = LocalNavigator.current.open
    val unread = one("unread") { it.unread() }.value?.unread ?: 0
    Box {
        IconAction(Icons.Bell, if (unread == 0) "Notifications" else "Notifications, $unread unread") { open(NoticesPlace) }
        if (unread > 0) Box(Modifier.align(Alignment.TopEnd).offset(x = (-10).dp, y = 10.dp).size(9.dp).clip(CircleShape).background(Astro.colors.red))
    }
}

/** For managers and reviewers: how good the conversations are and what needs a decision. */
@Composable
private fun Overview() {
    val (scope, change) = rememberScope()
    val open = LocalNavigator.current.open
    val model = one("dashboard-$scope") { it.dashboard(scope) }
    Page("Overview", refreshing = model.busy && model.value != null, refresh = model::reload, actions = { BellAction() }) {
        item { FilterRow(scope, change = change) }
        loaded(model) { d ->
            if (d.outside != null) item { NothingInPeriod(scope, d.outside, change) } else if (d.totals.analysed == 0) item { Start(d, scope) } else overview(d, scope, open)
        }
    }
}

private fun LazyListScope.overview(d: Dashboard, scope: Scope, open: (Place) -> Unit) {
    val lately = scope.days?.let { "the last ${PERIODS.named(it)}" }
    item(key = "quality") {
        Strip {
            Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp)) {
                Quality("Conversations", d.quality.conversations, Modifier.weight(1f))
                Quality("Consultations", d.quality.consultations, Modifier.weight(1f))
            }
            d.quality.coverage?.let { Note("The brass ring shows the evidence: on average ${whole(it)}% of the rubric could be judged. What could not be seen does not lower a score.") }
        }
    }
    item(key = "decisions") {
        val note = when {
            scope.narrowed -> "Open work from every day for this selection. The lists behind the numbers show everything."
            lately != null -> "Open work from every day, not only from $lately."
            else -> null
        }
        Strip(title = "Needs attention", note = note, spacing = 6.dp) {
            val a = d.attention
            val rows = listOf(
                Waits(a.conversations, "conversation to look at", "conversations to look at", null, Icons.Chats, ConversationsPlace(attention = true)),
                Waits(a.highRisk, "high-risk conversation", "high-risk conversations", if (a.highRiskFlags > 0) count(a.highRiskFlags, "open flag") else null, Icons.Alert, ActionsPlace("flags", severity = "high", status = if (a.highRiskFlags > 0) null else "escalated")),
                Waits(a.escalated, "escalated risk", "escalated risks", null, Icons.Alert, ActionsPlace("flags", status = "escalated")),
                Waits(a.unanswered + a.partly, "question without a full answer", "questions without a full answer", listed(lately?.let { "in $it" }, if (a.unanswered > 0) "${a.unanswered} not answered at all" else null).ifEmpty { null }, Icons.Question, AnalyticsPlace("customers")),
                Waits(a.statements, "statement to verify", "statements to verify", if (a.contradicted > 0) count(a.contradicted, "contradicts", "contradict") + " an approved reference" else null, Icons.Gem, ActionsPlace("statements")),
                Waits(a.followUps, "follow-up waiting", "follow-ups waiting", if (a.overdue > 0) "${a.overdue} overdue" else null, Icons.Clock, ActionsPlace("follow-ups")),
                Waits(a.approvals, "customer summary to approve", "customer summaries to approve", null, Icons.Document, ApprovalsPlace),
            ).filter { it.number > 0 }
            if (rows.isEmpty()) Note("Nothing is waiting for a decision.")
            rows.forEachIndexed { n, w ->
                if (n > 0) Line()
                Entry(count(w.number, w.one, w.many), detail = w.detail, icon = w.icon) { open(w.place) }
            }
        }
    }
    if (d.trend.isNotEmpty()) item(key = "trend") { Strip(title = "Quality by week") { Trend(d.trend) } }
    if (d.gaps.isNotEmpty()) item(key = "gaps") {
        Strip(title = "What is missed most often", note = "Share of conversations where it could be seen.", action = "See all" to { open(AnalyticsPlace()) }, spacing = 4.dp) {
            Key(Astro.colors.chartA to "Missing", Astro.colors.chartB to "Only partly shown", modifier = Modifier.padding(vertical = 4.dp))
            d.gaps.take(4).forEach { GapBar(it) }
        }
    }
    if (d.topics.isNotEmpty()) item(key = "topics") {
        Strip(title = "What customers ask about", action = "See all" to { open(AnalyticsPlace("customers")) }, spacing = 4.dp) {
            TopicKey(d.topics)
            val most = d.topics.maxOf { it.asked }
            d.topics.take(5).forEach { TopicBar(it, most) }
        }
    }
    item(key = "totals") {
        Strip(title = "Analysed", note = lately?.let { "In $it. The lists show the older ones as well." }) {
            Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp)) {
                Figure(d.totals.whatsapp.toString(), "WhatsApp chats", Modifier.weight(1f)) { open(ConversationsPlace("whatsapp")) }
                Figure(d.totals.calls.toString(), "Calls", Modifier.weight(1f)) { open(ConversationsPlace("calls")) }
                Figure(d.totals.consultations.toString(), "Consultations", Modifier.weight(1f))
            }
            val waiting = listOfNotNull(
                d.totals.toCheck.takeIf { it > 0 }?.let { Triple(count(it, "text to check", "texts to check"), Tone.Action, "needs_review") }, d.totals.processing.takeIf { it > 0 }?.let { Triple("$it being processed", Tone.Plain, "analysing") }, d.totals.failed.takeIf { it > 0 }?.let { Triple("$it failed", Tone.Bad, "failed") },
            )
            waiting.forEach { (text, tone, status) -> Entry(text, icon = if (tone == Tone.Bad) Icons.Alert else Icons.Clock) { open(ConversationsPlace(status = status)) } }
        }
    }
}

private data class Waits(val number: Int, val one: String, val many: String, val detail: String?, val icon: ImageVector, val place: Place)

@Composable
private fun Quality(name: String, a: Average, modifier: Modifier) = Column(modifier, Arrangement.spacedBy(6.dp), Alignment.CenterHorizontally) {
    ScoreDial(a.average, a.coverage, size = 132.dp)
    Text(name, color = Astro.colors.ink, style = Type.strong)
    Text(if (a.scored == 0) "None scored yet" else "${a.scored} scored" + if (a.enough) "" else ", still few", color = Astro.colors.muted, style = Type.small)
}

@Composable
private fun Start(d: Dashboard, scope: Scope) {
    val open = LocalNavigator.current.open
    val store = LocalParts.current.store
    Strip {
        if (d.totals.toCheck + d.totals.processing > 0) {
            Empty("The first results are on their way", "${d.totals.processing} being processed, ${d.totals.toCheck} waiting for you to check the text.", Icons.Clock, "Open conversations" to { open(ConversationsPlace()) })
        } else {
            Empty(if (scope.narrowed || scope.days != null) "Nothing analysed for this selection" else "No conversations yet", "Add a WhatsApp chat or a recording to see scores, open questions and follow-ups here.", Icons.Chats, "Add a conversation" to { open(AddPlace) })
            if (!scope.demo) Quiet("Look at sample data instead", Modifier.align(Alignment.CenterHorizontally)) { store.change { it.copy(demo = true) } }
        }
    }
}

/** For employees and astrologers: what they still have to do. */
@Composable
private fun MyWork() {
    val open = LocalNavigator.current.open
    val me = LocalMe.current
    val saved by LocalParts.current.store.values.collectAsState()
    val check = one("mine-check-${saved.demo}") { it.conversations(listOf("status" to "needs_review", "demo" to saved.demo), 0, 5) }
    val recent = one("mine-recent-${saved.demo}", { p -> p.items.any { it.job != null } }) { it.conversations(listOf("demo" to saved.demo), 0, 6) }
    val tasks = one("mine-tasks-${saved.demo}") { it.followUps(listOf("mine" to true, "status" to "active", "demo" to saved.demo), 0) }
    Page("Hello, ${me.name.substringBefore(' ')}", refreshing = recent.busy && recent.value != null, refresh = { check.reload(); recent.reload(); tasks.reload() }, actions = { BellAction() }) {
        item { Strip { Primary("Add a conversation", icon = Icons.Plus) { open(AddPlace) } } }
        loaded(recent, also = listOf(check, tasks)) { page -> // together, so that nobody reads “Nothing is assigned to you” only because an answer is missing
            val waiting = check.value?.items.orEmpty()
            if (waiting.isNotEmpty()) item {
                Strip(title = "Check before analysis", note = "The app read these. Confirm the text and who said what.", spacing = 0.dp) { waiting.forEachIndexed { n, c -> if (n > 0) Line(); ConversationRow(c) { open(ConversationPlace(c.id)) } } }
            }
            val mine = tasks.value?.items.orEmpty()
            item {
                Strip(title = "Your follow-ups", action = if (mine.isNotEmpty()) "See all" to { open(ActionsPlace("follow-ups")) } else null, spacing = 0.dp) {
                    if (mine.isEmpty()) Note("Nothing is assigned to you.")
                    mine.take(5).forEachIndexed { n, f -> if (n > 0) Line(); Entry(f.title, detail = listed(due(f.dueAt), f.conversation?.customer ?: f.conversation?.title), icon = Icons.Clock) { open(ActionsPlace("follow-ups")) } }
                }
            }
            item {
                Strip(title = "Recent conversations", action = "See all" to { open(ConversationsPlace()) }, spacing = 0.dp) {
                    if (page.items.isEmpty()) Note("Conversations you add or take part in appear here.")
                    page.items.forEachIndexed { n, c -> if (n > 0) Line(); ConversationRow(c) { open(ConversationPlace(c.id)) } }
                }
            }
        }
    }
}
