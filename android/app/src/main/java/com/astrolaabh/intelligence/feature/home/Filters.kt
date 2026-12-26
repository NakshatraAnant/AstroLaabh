package com.astrolaabh.intelligence.feature.home

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Items
import com.astrolaabh.intelligence.core.net.Outside
import com.astrolaabh.intelligence.core.net.Scope
import com.astrolaabh.intelligence.core.net.StaffRow
import com.astrolaabh.intelligence.core.ui.Choice
import com.astrolaabh.intelligence.core.ui.Empty
import com.astrolaabh.intelligence.core.ui.Icons
import com.astrolaabh.intelligence.core.ui.Loading
import com.astrolaabh.intelligence.core.ui.LocalParts
import com.astrolaabh.intelligence.core.ui.Pick
import com.astrolaabh.intelligence.core.ui.PickSheet
import com.astrolaabh.intelligence.core.ui.Primary
import com.astrolaabh.intelligence.core.ui.Quiet
import com.astrolaabh.intelligence.core.ui.Selector
import com.astrolaabh.intelligence.core.ui.Sheet
import com.astrolaabh.intelligence.core.ui.date
import com.astrolaabh.intelligence.core.ui.one

val PERIODS = listOf(7 to "7 days", 30 to "30 days", 90 to "90 days", 365 to "12 months", null to "All time")
val KINDS = listOf("sales" to "Sales", "support" to "Support", "consultation" to "Consultation")
val SOURCES = listOf("whatsapp" to "WhatsApp", "calls" to "Calls", "meet" to "Google Meet")
val LEVELS = listOf("high" to "High", "medium" to "Medium", "low" to "Low")

fun <T> List<Pair<T, String>>.named(key: T): String = firstOrNull { it.first == key }?.second ?: key.toString()
fun <T> List<Pair<T, String>>.orAny(any: String): List<Pair<T?, String>> = listOf<Pair<T?, String>>(null to any) + this

private val ScopeSaver = listSaver<Scope, Any?>({ listOf(it.days, it.team, it.staffId, it.staffName, it.type, it.source, it.risk) }, { Scope(it[0] as Int?, it[1] as String?, it[2] as String?, it[3] as String?, it[4] as String?, it[5] as String?, it[6] as String?) })

/** The filter of a page. The period stays the same from page to page, and whether sample data is shown is a setting of the whole app. */
@Composable
fun rememberScope(): Pair<Scope, (Scope) -> Unit> {
    val parts = LocalParts.current
    val saved by parts.store.values.collectAsState()
    val days by parts.period.collectAsState()
    var scope by rememberSaveable(stateSaver = ScopeSaver) { mutableStateOf(Scope()) }
    return scope.copy(days = days, demo = saved.demo) to { scope = it; parts.period.value = it.days }
}

@Composable
fun FilterRow(scope: Scope, modifier: Modifier = Modifier, people: Boolean = true, change: (Scope) -> Unit) {
    var open by remember { mutableStateOf(false) }
    // Asked for together with the page. If the teams came only after the filter had opened, their row would push the others away from the finger.
    val staff = if (people) one("filter-staff-${scope.demo}") { it.staff(null, scope.demo) } else null
    val chosen = listOfNotNull(scope.team, scope.staffName, scope.type?.let { KINDS.named(it) }, scope.source?.let { SOURCES.named(it) }, scope.risk?.let { "${LEVELS.named(it)} risk" })
    Row(modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 2.dp), Arrangement.spacedBy(8.dp)) {
        Pick(PERIODS.named(scope.days), false, icon = Icons.Calendar) { open = true }
        Pick(if (chosen.isEmpty()) "Everyone, every type" else chosen.joinToString(", "), chosen.isNotEmpty(), icon = Icons.Filter) { open = true }
    }
    if (open) FilterSheet(scope, staff, { open = false }) { change(it); open = false }
}

/** The figures count the day of a conversation, not the day it was added. So an older chat can be analysed and still be missing here. */
@Composable
fun NothingInPeriod(scope: Scope, outside: Outside, change: (Scope) -> Unit) = Empty(
    "Nothing in the last ${PERIODS.named(scope.days)}",
    if (outside.conversations == 1) "One analysed conversation took place on ${date(outside.newest)}." else "${outside.conversations} analysed conversations are older. The newest took place on ${date(outside.newest)}.",
    Icons.Calendar, "Show all time" to { change(scope.copy(days = null)) },
)

@Composable
private fun FilterSheet(start: Scope, staff: Loading<Items<StaffRow>>?, close: () -> Unit, apply: (Scope) -> Unit) {
    var scope by remember { mutableStateOf(start) }
    var picking by remember { mutableStateOf(false) }
    val everyone = staff?.value?.items.orEmpty()
    if (picking && staff != null) return PickSheet("Team member", staff, everyone.filter { scope.team == null || it.team == scope.team }, { it.name }, { picking = false }, { it.team }, none = "Everyone") { scope = scope.copy(staffId = it?.id, staffName = it?.name); picking = false }
    Sheet("What to show", close) {
        Choice(PERIODS, scope.days, label = "Period") { scope = scope.copy(days = it) }
        if (staff != null) {
            val teams = everyone.mapNotNull { it.team }.distinct().sorted()
            if (teams.isNotEmpty() || staff.value == null) Choice(teams.map { it to it }.orAny("All teams"), scope.team, label = "Team") { scope = scope.copy(team = it, staffId = null, staffName = null) }
            Selector("Team member", scope.staffName, placeholder = "Everyone") { picking = true }
        }
        Choice(KINDS.orAny("Every type"), scope.type, label = "Type of conversation") { scope = scope.copy(type = it) }
        Choice(SOURCES.orAny("Every source"), scope.source, label = "Source") { scope = scope.copy(source = it) }
        Choice(LEVELS.orAny("Any"), scope.risk, label = "With an open risk of this level") { scope = scope.copy(risk = it) }
        Primary("Show results") { apply(scope) }
        Quiet("Reset filters", enabled = scope.narrowed || scope.days != 30) { scope = Scope(demo = scope.demo) } // always there, so that the first choice moves nothing
    }
}
