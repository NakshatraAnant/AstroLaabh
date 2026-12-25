package com.astrolaabh.intelligence.feature.report

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.SummaryContent
import com.astrolaabh.intelligence.core.net.SummaryDetail
import com.astrolaabh.intelligence.core.net.SummaryEdit
import com.astrolaabh.intelligence.core.net.SummaryItem
import com.astrolaabh.intelligence.core.net.SummaryPoint
import com.astrolaabh.intelligence.core.net.json
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.navigation.*

private val ContentSaver = Saver<SummaryEdit?, String>({ it?.let(json::encodeToString) ?: "" }, { if (it.isEmpty()) null else json.decodeFromString<SummaryEdit>(it) })

private fun <T> List<T>.with(n: Int, value: T) = mapIndexed { i, x -> if (i == n) value else x }
private fun <T> List<T>.without(n: Int) = filterIndexed { i, _ -> i != n }

/** Changes the draft in plain fields. Empty points are left out when saving. */
@Composable
fun SummaryEditScreen(id: String) {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    val model = one("customer-report-$id") { it.customerReport(id) }
    var edit by rememberSaveable(stateSaver = ContentSaver) { mutableStateOf(null) }
    var leaving by rememberSaveable { mutableStateOf(false) }
    var conflict by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(model.value) { model.value?.let { if (edit == null) edit = SummaryEdit(it.content, it.lockVersion) } }
    val changed = edit != null && model.value != null && edit!!.content != model.value!!.content
    fun change(new: (SummaryContent) -> SummaryContent) { edit = edit?.let { it.copy(content = new(it.content)) } }
    val back = { if (changed) leaving = true else nav.back() }
    BackHandler(changed) { leaving = true }
    Page("Edit summary", back, bottom = {
        Primary("Save", enabled = changed, busy = act.busy) {
            val now = edit!!
            act.run("Saved", failed = { e -> (e.code == "changed_meanwhile").also { if (it) { conflict = true; model.reload() } } }) {
                val saved = api.saveCustomerReport(model.value!!.id, now.copy(content = tidy(now.content)))
                edit = SummaryEdit(saved.content, saved.lockVersion)
                model.put(saved)
                nav.back()
            }
        }
    }) {
        val c = edit?.content
        if (c == null) {
            loaded(model) { }
            return@Page
        }
        item(key = "help") { Strip { Note("Write only what was said in the consultation. The server compares gemstones, weights, days, prices and links with the conversation and shows anything it cannot find there.") } }
        item(key = "general") {
            Strip(title = "General") {
                Field("Customer's name", c.customerName.orEmpty(), { v -> change { it.copy(customerName = v.take(120)) } })
                Field("Astrologer's name", c.astrologerName.orEmpty(), { v -> change { it.copy(astrologerName = v.take(120)) } })
                Field("Overview", c.overview.orEmpty(), { v -> change { it.copy(overview = v.take(3000)) } }, lines = 4, help = "One or two sentences about the consultation.")
            }
        }
        points("observations", "Observations", "Add an observation", c.observations) { v -> change { it.copy(observations = v) } }
        things("gemstones", "Recommended gemstones", "Add a gemstone", c.gemstones) { v -> change { it.copy(gemstones = v) } }
        things("mantras", "Mantras and rituals", "Add a mantra or ritual", c.mantrasRituals) { v -> change { it.copy(mantrasRituals = v) } }
        things("other", "Other remedies", "Add a remedy", c.otherRemedies) { v -> change { it.copy(otherRemedies = v) } }
        points("next", "Next steps", "Add a next step", c.nextSteps) { v -> change { it.copy(nextSteps = v) } }
        points("clarify", "To confirm with the astrologer", "Add a point to confirm", c.clarifications) { v -> change { it.copy(clarifications = v) } }
        item(key = "note") { Strip(title = "Closing note") { Field("Note (optional)", c.note.orEmpty(), { v -> change { it.copy(note = v.take(2000)) } }, lines = 2) } }
    }
    if (conflict) Sheet("Someone else changed this summary", { conflict = false }) {
        Body("Your text has not been saved yet. Choose which version to continue with.")
        Primary("Keep my version", enabled = !model.busy) { model.value?.let { edit = edit?.copy(lockVersion = it.lockVersion) }; conflict = false }
        Secondary("Use the other version", enabled = !model.busy, danger = true) { model.value?.let { edit = SummaryEdit(it.content, it.lockVersion) }; conflict = false }
    }
    if (leaving) Sheet("Leave without saving?", { leaving = false }) {
        Body("Your changes to this summary will be lost.")
        Primary("Keep editing") { leaving = false }
        Secondary("Leave without saving", danger = true) { leaving = false; nav.back() }
    }
}

/** Removes empty points, so that no blank lines reach the customer. */
fun tidy(c: SummaryContent): SummaryContent {
    fun points(list: List<SummaryPoint>) = list.map { it.copy(text = it.text.trim()) }.filter { it.text.isNotEmpty() }
    fun things(list: List<SummaryItem>) = list.map { i -> i.copy(name = i.name.trim(), reason = i.reason?.trim()?.ifEmpty { null }, instructions = i.instructions.map { it.copy(label = it.label.trim(), value = it.value.trim()) }.filter { it.label.isNotEmpty() && it.value.isNotEmpty() }) }.filter { it.name.isNotEmpty() }
    return c.copy(customerName = c.customerName?.trim(), astrologerName = c.astrologerName?.trim(), overview = c.overview?.trim(), note = c.note?.trim(), observations = points(c.observations), nextSteps = points(c.nextSteps), clarifications = points(c.clarifications), gemstones = things(c.gemstones), mantrasRituals = things(c.mantrasRituals), otherRemedies = things(c.otherRemedies))
}

private fun LazyListScope.points(key: String, title: String, add: String, list: List<SummaryPoint>, change: (List<SummaryPoint>) -> Unit) = item(key = key) {
    Strip(title = title) {
        list.forEachIndexed { n, p -> Removable("Remove this point", { change(list.without(n)) }) { Field("Point ${n + 1}", p.text, { change(list.with(n, p.copy(text = it.take(1000)))) }, lines = 2) } }
        Quiet(add, icon = Icons.Plus) { change(list + SummaryPoint("")) }
    }
}

private fun LazyListScope.things(key: String, title: String, add: String, list: List<SummaryItem>, change: (List<SummaryItem>) -> Unit) = item(key = key) {
    Strip(title = title) {
        list.forEachIndexed { n, i ->
            if (n > 0) Line()
            fun set(new: SummaryItem) = change(list.with(n, new))
            Removable("Remove ${i.name}", { change(list.without(n)) }) { Field("Name", i.name, { set(i.copy(name = it.take(200))) }) }
            Field("Reason given", i.reason.orEmpty(), { set(i.copy(reason = it.take(1000))) }, lines = 2, help = if (i.reason.isNullOrBlank()) "Leave it empty if no reason was given." else null)
            i.instructions.forEachIndexed { k, d ->
                Removable("Remove ${d.label}", { set(i.copy(instructions = i.instructions.without(k))) }) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Field("Instruction", d.label, { set(i.copy(instructions = i.instructions.with(k, d.copy(label = it.take(60))))) }, Modifier.weight(1f))
                        Field("As said", d.value, { set(i.copy(instructions = i.instructions.with(k, d.copy(value = it.take(200))))) }, Modifier.weight(1.3f))
                    }
                }
            }
            Quiet("Add an instruction", icon = Icons.Plus) { set(i.copy(instructions = i.instructions + SummaryDetail("", ""))) }
        }
        Quiet(add, icon = Icons.Plus) { change(list + SummaryItem("")) }
    }
}

@Composable
private fun Removable(label: String, remove: () -> Unit, content: @Composable () -> Unit) = Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(2.dp)) {
    Column(Modifier.weight(1f)) { content() }
    IconAction(Icons.Close, label, remove)
}
