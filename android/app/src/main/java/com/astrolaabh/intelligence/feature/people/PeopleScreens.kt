package com.astrolaabh.intelligence.feature.people

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Gap as Missed
import com.astrolaabh.intelligence.core.net.Person
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.home.ConversationLinks
import com.astrolaabh.intelligence.feature.home.FilterRow
import com.astrolaabh.intelligence.feature.home.GapBar
import com.astrolaabh.intelligence.feature.home.NothingInPeriod
import com.astrolaabh.intelligence.feature.home.ParameterRows
import com.astrolaabh.intelligence.feature.home.rememberScope
import com.astrolaabh.intelligence.navigation.*

/** Employees or astrologers in alphabetical order. It is not a ranking: their conversations are too different to compare. */
@Composable
fun PeopleScreen(kind: String) {
    val nav = LocalNavigator.current
    val (scope, change) = rememberScope()
    val model = one("people-$kind-$scope") { it.people(kind, scope) }
    Page(if (kind == "astrologer") "Astrologers" else "Employees", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload) {
        item(key = "filter") { FilterRow(scope, people = false, change = change) }
        loaded(model) { d ->
            if (d.outside != null) item(key = "period") { NothingInPeriod(scope, d.outside, change) }
            else if (d.items.isEmpty()) item { Empty("No results for this selection", "People appear here once a conversation is assigned to them and analysed.", Icons.People) }
            else item(key = "note") { Note("In alphabetical order, not ranked. An average needs at least ${d.minimum} scored conversations.", Modifier.padding(horizontal = 20.dp, vertical = 4.dp)) }
            items(d.items, key = { it.id }) { PersonLine(it) { nav.open(PersonPlace(it.id, it.name)) } }
        }
    }
}

@Composable
private fun PersonLine(p: Person, open: () -> Unit) = Row(Modifier.fillMaxWidth().background(Astro.colors.surface).clickable(role = Role.Button, onClick = open).padding(horizontal = 20.dp, vertical = 14.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
    Column(Modifier.weight(1f), Arrangement.spacedBy(4.dp)) {
        Text(p.name, color = Astro.colors.ink, style = Type.strong)
        Note(listed(p.team, count(p.conversations, "conversation")))
        if (p.highRisk > 0) Tags { Tag("${p.highRisk} with a high risk", Tone.Bad) }
    }
    Column(horizontalAlignment = Alignment.End) {
        Text(if (p.enough) whole(p.average) else "–", color = Astro.colors.ink, style = Type.title)
        Note(if (p.enough) "average" else "${p.scored} scored")
    }
}

@Composable
fun PersonScreen(id: String, name: String) {
    val nav = LocalNavigator.current
    val (scope, change) = rememberScope()
    var gap by remember { mutableStateOf<Missed?>(null) }
    val model = one("person-$id-$scope") { it.person(id, scope) }
    Page(name, nav.back, refreshing = model.busy && model.value != null, refresh = model::reload) {
        item(key = "filter") { FilterRow(scope, people = false, change = change) }
        loaded(model) { d ->
            val s = d.summary
            if (s == null || s.conversations == 0) {
                item { if (d.outside != null) NothingInPeriod(scope, d.outside, change) else Empty("Nothing analysed yet", "Results appear here once a conversation with ${d.staff.name} has been analysed.", Icons.Chart) }
                return@loaded
            }
            item(key = "summary") {
                Strip {
                    Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(18.dp), Alignment.CenterVertically) {
                        ScoreDial(if (s.enough) s.average else null, s.coverage, size = 116.dp)
                        Column(Modifier.weight(1f), Arrangement.spacedBy(4.dp)) {
                            Text(listed(d.staff.kind.capital(), d.staff.team), color = Astro.colors.ink, style = Type.strong)
                            Note("${count(s.conversations, "conversation")}, ${s.scored} scored")
                            if (d.questions.asked > 0) Note("${d.questions.unanswered} of ${count(d.questions.asked, "customer question")} not answered")
                            Quiet("Show the conversations") { nav.open(ConversationsPlace(staffId = id, staffName = name)) }
                        }
                    }
                    if (!s.enough) Notice(s.note ?: "There are too few conversations for a fair average.", Tone.Plain)
                    d.note?.takeIf { it.isNotBlank() }?.let { Note(it) }
                }
            }
            if (d.trend.count { it.conversations > 0 } > 1) item(key = "trend") { Strip(title = "Over time") { Trend(d.trend) } }
            if (d.coaching.isNotEmpty()) item(key = "coaching") {
                Strip(title = "Coaching suggestions", spacing = 14.dp) {
                    d.coaching.forEachIndexed { n, c ->
                        if (n > 0) Line()
                        Column(verticalArrangement = Arrangement.spacedBy(3.dp)) { Text(c.title, color = Astro.colors.ink, style = Type.strong); Body(c.advice); Note(c.because) }
                    }
                }
            }
            if (d.recurring.isNotEmpty()) item(key = "gaps") { Gaps("Recurring gaps", "Seen in more than one conversation.", d.recurring) { gap = it } }
            if (d.single.isNotEmpty()) item(key = "single") { Gaps("Seen once", "One conversation is not a pattern yet.", d.single) { gap = it } }
            if (d.strengths.isNotEmpty()) item(key = "strengths") { Strip(title = "Strengths") { d.strengths.forEach { Column { Body(it.behaviour); Note("${count(it.times, "time")}, ${it.parameter}") } } } }
            if (d.parameters.isNotEmpty()) item(key = "parameters") { Strip(title = "Average by parameter", spacing = 0.dp) { ParameterRows(d.parameters) } }
            if (d.risks.isNotEmpty()) item(key = "risks") { Strip(title = "Risks found", spacing = 0.dp) { d.risks.forEachIndexed { n, k -> if (n > 0) Line(); Column(Modifier.padding(vertical = 9.dp)) { Body(k.title); Note("${count(k.count, "time")}, ${k.open} still open") } } } }
        }
    }
    gap?.let { g ->
        Sheet(g.behaviour, { gap = null }) {
            Note(g.parameter)
            g.improve?.let { Notice(it, Tone.Action, title = "What helps") }
            ConversationLinks(g.conversationIds) { gap = null; nav.open(it) }
        }
    }
}

@Composable
private fun Gaps(title: String, note: String, list: List<Missed>, open: (Missed) -> Unit) = Strip(title = title, note = note, spacing = 4.dp) {
    Key(Astro.colors.chartA to "Missing", Astro.colors.chartB to "Only partly shown", modifier = Modifier.padding(vertical = 4.dp))
    list.forEach { GapBar(it) { open(it) } }
}
