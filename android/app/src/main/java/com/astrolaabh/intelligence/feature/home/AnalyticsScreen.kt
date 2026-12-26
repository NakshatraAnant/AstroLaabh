package com.astrolaabh.intelligence.feature.home

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Gap
import com.astrolaabh.intelligence.core.net.KindCount
import com.astrolaabh.intelligence.core.net.ParameterAverage
import com.astrolaabh.intelligence.core.net.Scope
import com.astrolaabh.intelligence.core.net.Topic
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.report.shareFile
import com.astrolaabh.intelligence.navigation.*
import java.io.File

@Composable
fun GapBar(g: Gap, onClick: (() -> Unit)? = null) {
    val whole = g.observed.coerceAtLeast(1).toFloat()
    Bar(g.behaviour, "${g.share.toInt()}%", 100 * g.missing / whole, 100 * g.partly / whole, 100f, onClick = onClick)
}

@Composable
fun TopicBar(t: Topic, most: Int, onClick: (() -> Unit)? = null) {
    val lacking = t.unanswered + t.partly
    val spoken = listOf(t.answered to "answered", lacking to "without a full answer", t.unclear to "not clear").filter { it.first > 0 }.joinToString { "${it.first} ${it.second}" }
    Bar(t.label, "${t.asked}", t.answered.toFloat(), lacking.toFloat(), most.toFloat(), open = t.unclear.toFloat(), spoken = spoken, onClick = onClick)
}

/** The meaning of the bars above. What nobody could judge, for example because a screenshot ends there, is never shown as answered. */
@Composable
fun TopicKey(topics: List<Topic>) = Key(Astro.colors.chartA to "Answered", Astro.colors.chartB to "No full answer", modifier = Modifier.padding(vertical = 4.dp), open = "Not clear".takeIf { topics.any { it.unclear > 0 } })

/** Average of each rubric parameter on its 1 to 5 scale. */
@Composable
fun ParameterRows(parameters: List<ParameterAverage>) = parameters.forEachIndexed { n, p ->
    if (n > 0) Line()
    Row(Modifier.fillMaxWidth().padding(vertical = 9.dp), Arrangement.spacedBy(12.dp)) {
        Column(Modifier.weight(1f)) {
            Text(p.name, color = Astro.colors.ink, style = Type.body)
            Note(listed(if (p.scored == 0) "Never observable" else "${p.scored} scored", p.notObservable.takeIf { it > 0 && p.scored > 0 }?.let { "$it not observable" }, p.low.takeIf { it > 0 }?.let { "$it low" }))
        }
        Text(p.average?.let { "%.1f of 5".format(java.util.Locale.ENGLISH, it) } ?: "–", color = Astro.colors.ink, style = Type.strong)
    }
}

/** Patterns across conversations: gaps, customer questions and concerns, and possible opportunities. */
@Composable
fun AnalyticsScreen(start: String) {
    val nav = LocalNavigator.current
    val context = LocalContext.current
    val parts = LocalParts.current
    val (scope, change) = rememberScope()
    var view by rememberSaveable { mutableStateOf(start) }
    var gap by remember { mutableStateOf<Gap?>(null) }
    var topic by remember { mutableStateOf<Topic?>(null) }
    val act = doing()
    Page("Management analytics", nav.back, actions = {
        IconAction(Icons.Save, "Export as a table") { act.run { shareFile(context, parts.api.download("analytics/export.csv", File(parts.shared, "AstroLaabh analytics.csv"), scope.query()), "text/csv", "Export analytics") } }
    }) {
        item { FilterRow(scope, change = change) }
        item { Views(listOf("gaps" to "Communication gaps", "customers" to "Customers", "opportunities" to "Opportunities"), view) { view = it } }
        when (view) {
            "gaps" -> item { GapsView(scope, change) { gap = it } }
            "customers" -> item { CustomersView(scope, change) { topic = it } }
            else -> item { OpportunitiesView(scope, change) }
        }
    }
    gap?.let { g ->
        Sheet(g.behaviour, { gap = null }) {
            Note(g.parameter)
            Body("Missing in ${g.missing} and only partly shown in ${g.partly} of ${count(g.observed, "conversation")} where it could be seen.")
            g.improve?.let { Notice(it, Tone.Action, title = "What helps") }
            Text("Conversations", color = Astro.colors.ink, style = Type.strong)
            ConversationLinks(g.conversationIds) { gap = null; nav.open(it) }
        }
    }
    topic?.let { t ->
        Sheet(t.label, { topic = null }) {
            Body("Asked ${count(t.asked, "time")}. ${t.unanswered} not answered, ${t.partly} answered in part" + if (t.unclear > 0) ", ${t.unclear} not clear." else ".")
            if (t.examples.isNotEmpty()) Text("Without a full answer", color = Astro.colors.ink, style = Type.strong)
            Column { t.examples.forEachIndexed { n, e -> if (n > 0) Line(); Entry("“${e.text}”", detail = e.title) { topic = null; nav.open(ConversationPlace(e.conversationId)) } } }
        }
    }
}

@Composable
fun ConversationLinks(ids: List<String>, open: (Place) -> Unit) {
    val all = ids.distinct()
    val found = one("titles-${all.joinToString().hashCode()}") { api ->
        all.take(8).mapNotNull { id ->
            try {
                api.conversation(id)
            } catch (e: Failure) {
                if (e.status == 404) null else throw e // deleted since the figures were made
            }
        }
    }
    WhenLoaded(found) { list ->
        Column { list.forEachIndexed { n, c -> if (n > 0) Line(); Entry(c.title, detail = listed(c.staff?.name, day(c.occurredAt ?: c.createdAt))) { open(ConversationPlace(c.id)) } } }
        if (all.size > 8) Note("Only the first 8 are shown.") else if (list.size < all.size) Note("${count(all.size - list.size, "conversation")} deleted since.")
    }
}

@Composable
private fun GapsView(scope: Scope, change: (Scope) -> Unit, open: (Gap) -> Unit) = Shown(one("gaps-$scope") { it.gaps(scope) }) { g ->
    if (g.outside != null) return@Shown NothingInPeriod(scope, g.outside, change)
    Strip(title = "What is missed most often", note = "Share of the conversations where it could be seen. Touch a line for the conversations behind it.", spacing = 4.dp) {
        if (g.items.isEmpty()) Note("No gaps were found for this selection.") else Key(Astro.colors.chartA to "Missing", Astro.colors.chartB to "Only partly shown", modifier = Modifier.padding(vertical = 4.dp))
        g.items.take(15).forEach { GapBar(it) { open(it) } }
    }
    if (g.parameters.isNotEmpty()) Strip(title = "Average by parameter", spacing = 0.dp) { ParameterRows(g.parameters) }
}

@Composable
private fun CustomersView(scope: Scope, change: (Scope) -> Unit, open: (Topic) -> Unit) = Shown(one("customers-$scope") { it.customers(scope) }) { d ->
    if (d.outside != null) return@Shown NothingInPeriod(scope, d.outside, change)
    val nav = LocalNavigator.current
    Strip(title = "What customers ask about", note = "Touch a line for questions that got no full answer.", spacing = 4.dp) {
        if (d.topics.isEmpty()) Note("No customer questions for this selection.") else {
            TopicKey(d.topics)
            val most = d.topics.maxOf { it.asked }
            d.topics.forEach { TopicBar(it, most) { open(it) } }
        }
    }
    Strip(title = "Concerns and objections", note = "In the customers' own words.", spacing = 0.dp) {
        if (d.concerns.isEmpty()) Note("None were found.")
        d.concerns.take(12).forEachIndexed { n, c -> if (n > 0) Line(); Entry("“${c.text}”", detail = c.title) { nav.open(ConversationPlace(c.conversationId)) } }
        if (d.concernCount > 12) Note("${d.concernCount - 12} more in the conversations.")
    }
    if (d.complaints.isNotEmpty()) Strip(title = "Complaints", spacing = 0.dp) { Kinds(d.complaints, "flags") }
    val moods = d.sentiment.filterKeys { it != "unclear" }
    Strip(title = "How customers sounded at the end", note = "Estimated by the language model. Read it as a hint, not as a measurement.", spacing = 4.dp) {
        if (moods.isEmpty()) Note("Not estimated for this selection.")
        val most = (moods.values.maxOrNull() ?: 1).toFloat()
        listOf("positive", "neutral", "mixed", "negative").forEach { m -> moods[m]?.let { Bar(m.capital(), it.toString(), it.toFloat(), 0f, most) } }
    }
}

@Composable
private fun OpportunitiesView(scope: Scope, change: (Scope) -> Unit) = Shown(one("opportunities-$scope") { it.opportunities(scope) }) { d ->
    if (d.outside != null) return@Shown NothingInPeriod(scope, d.outside, change)
    Strip(title = "Possible missed opportunities", spacing = 0.dp) {
        if (d.kinds.isEmpty()) Note("None were found for this selection.")
        Kinds(d.kinds, "opportunities")
    }
    if (d.note.isNotBlank()) Strip { Notice(d.note, Tone.Plain) }
}

@Composable
private fun Kinds(kinds: List<KindCount>, view: String) {
    val open = LocalNavigator.current.open
    kinds.forEachIndexed { n, k ->
        if (n > 0) Line()
        Entry(k.title, detail = "${count(k.count, "time")}, ${k.open} still open") { open(ActionsPlace(view, kind = k.kind)) }
    }
}

@Composable
private fun <T : Any> Shown(model: Loading<T>, content: @Composable (T) -> Unit) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
    val value = model.value
    val problem = model.problem
    if (problem != null && value != null) Notice(problem.message, Tone.Warn, Modifier.padding(horizontal = 12.dp), action = "Try again" to model::reload)
    if (value != null) content(value) else if (problem != null && !model.busy) Problem(problem, model::reload) else Waiting()
}
