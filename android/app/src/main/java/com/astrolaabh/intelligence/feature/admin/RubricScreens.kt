package com.astrolaabh.intelligence.feature.admin

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Criterion
import com.astrolaabh.intelligence.core.net.RubricDefinition
import com.astrolaabh.intelligence.core.net.RubricParameter
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.net.json
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.navigation.*
import java.util.Locale
import kotlinx.serialization.json.JsonObject

val RUBRIC_STATUS = mapOf("active" to ("In use" to Tone.Good), "draft" to ("Draft" to Tone.Warn), "retired" to ("No longer used" to Tone.Plain))

/** 20.0 is shown as "20" and 12.5 as "12.5". */
fun weight(value: Double): String = if (value == Math.floor(value)) value.toLong().toString() else "%.1f".format(Locale.ENGLISH, value)

@Composable
fun RubricsScreen() {
    val nav = LocalNavigator.current
    val model = one("rubrics") { it.rubrics() }
    Page("Scoring rubrics", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload) {
        item { Note("A rubric says what is judged and how much it counts. Earlier results keep the version they were scored with.", Modifier.padding(horizontal = 20.dp, vertical = 4.dp)) }
        loaded(model) { d ->
            d.items.groupBy { it.key }.forEach { (key, versions) ->
                val active = versions.firstOrNull { it.status == "active" }
                item(key = key) {
                    Strip(title = versions.first().name, spacing = 6.dp) {
                        active?.parameters?.forEach { p -> Bar(p.name, "${weight(p.weight)}%", p.weight.toFloat(), 0f, 100f) }
                        Column { versions.forEachIndexed { n, r -> if (n > 0) Line(); Entry("Version ${r.version}", detail = listOfNotNull(RUBRIC_STATUS[r.status]?.first, r.changeNote).joinToString(". ")) { nav.open(RubricPlace(r.id)) } } }
                    }
                }
            }
        }
    }
}

@Composable
fun RubricScreen(id: String) {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val may = LocalMe.current.can("rubrics.manage")
    val act = doing()
    var use by rememberSaveable { mutableStateOf(false) }
    val model = one("rubric-$id") { it.rubric(id) }
    val r = model.value
    Page(r?.name ?: "Rubric", nav.back, refreshing = model.busy && r != null, refresh = model::reload, bottom = if (r != null && may) ({
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Secondary("Change", Modifier.weight(1f), icon = Icons.Edit) { nav.open(RubricEditPlace(id)) }
            if (r.status != "active") Primary("Use this version", Modifier.weight(1f), busy = act.busy) { use = true }
        }
    }) else null) {
        loaded(model) { rubric ->
            val d = rubric.definition ?: RubricDefinition(parameters = rubric.parameters)
            item(key = "head") {
                Strip {
                    Tags { Tag("Version ${rubric.version}"); RUBRIC_STATUS[rubric.status]?.let { (text, tone) -> Tag(text, tone) } }
                    rubric.changeNote?.let { Body(it) }
                    Note(listed(count(rubric.analyses, "result") + " scored with it", rubric.activatedAt?.let { "in use since ${date(it)}" }))
                    Note("Score = sum of (points × weight) ÷ 5. What could not be observed is left out and the rest is scaled up. Below ${weight(d.minimumCoverage)}% of the weight, no overall score is given.")
                }
            }
            if (d.anchors.isNotEmpty() || d.scale.isNotEmpty()) item(key = "scale") {
                Strip(title = "Points", spacing = 2.dp) { (d.scale.keys + d.anchors.keys).sortedDescending().forEach { k -> Detail(listed(k, d.scale[k]), d.anchors[k] ?: d.scale[k]) } }
            }
            items(d.parameters, key = { it.key }) { ParameterBlock(it) }
        }
    }
    if (use && r != null) Sheet("Use version ${r.version} from now on?", { use = false }) {
        Body("New analyses are scored with it. Results that already exist do not change.")
        Primary("Use this version", busy = act.busy) { use = false; act.run("Version ${r.version} is in use") { api.activateRubric(id) } }
    }
}

@Composable
private fun ParameterBlock(p: RubricParameter) {
    var open by rememberSaveable(p.key) { mutableStateOf(false) }
    Strip(spacing = 10.dp) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) { Text(p.name, Modifier.weight(1f), Astro.colors.ink, style = Type.section); Text("${weight(p.weight)}%", color = Astro.colors.ink, style = Type.section) }
        p.why?.let { Body(it) }
        Column { Detail("Strong", p.strong); Detail("Weak", p.weak) }
        if (p.criteria.isNotEmpty()) Quiet(if (open) "Hide the behaviours" else if (p.criteria.size == 1) "Show the behaviour that is looked for" else "Show the ${p.criteria.size} behaviours that are looked for") { open = !open }
        if (open) p.criteria.forEach { c ->
            Line()
            Text(c.text, color = Astro.colors.ink, style = Type.strong)
            Column { Detail("Shown when", c.yes); Detail("Missing when", c.no); Detail("Advice", c.improve); Detail("Counts", c.weight?.takeIf { it != 1.0 }?.let { "${weight(it)} times" }) }
        }
    }
}

private val DEFINITION = Saver<RubricDefinition?, String>({ d -> d?.let { json.encodeToString(RubricDefinition.serializer(), it) } }, { json.decodeFromString(RubricDefinition.serializer(), it) })

/** What differs from the original, in the form the server expects. Null when nothing changed. */
fun changes(before: RubricDefinition, after: RubricDefinition): List<JsonObject> = after.parameters.mapNotNull { p ->
    val old = before.parameters.first { it.key == p.key }
    val behaviours = p.criteria.mapNotNull { c ->
        val o = old.criteria.first { it.key == c.key }
        if (o == c) null else body("key" to c.key, "text" to c.text.takeIf { it != o.text }, "yes" to c.yes.takeIf { it != o.yes }, "no" to c.no.takeIf { it != o.no }, "improve" to c.improve.takeIf { it != o.improve }, "weight" to c.weight.takeIf { it != o.weight })
    }
    if (old == p) null else body("key" to p.key, "weight" to p.weight.takeIf { it != old.weight }, "strong" to p.strong.takeIf { it != old.strong }, "weak" to p.weak.takeIf { it != old.weak }, "criteria" to behaviours.takeIf { it.isNotEmpty() })
}

/** Makes a new version. The version it starts from is never changed. */
@Composable
fun RubricEditScreen(id: String) {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    val model = one("rubric-$id") { it.rubric(id) }
    val before = model.value?.definition
    var edit by rememberSaveable(stateSaver = DEFINITION) { mutableStateOf<RubricDefinition?>(null) }
    var saving by rememberSaveable { mutableStateOf(false) }
    var leaving by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(before) { if (edit == null) edit = before }
    val now = edit
    val total = now?.parameters?.sumOf { it.weight } ?: 0.0
    val right = Math.abs(total - 100) < 0.01
    val changed = before != null && now != null && (changes(before, now).isNotEmpty() || before.minimumCoverage != now.minimumCoverage)
    val leave = { if (changed) leaving = true else nav.back() }
    BackHandler(changed) { leaving = true }
    Page("Change rubric", leave, bottom = {
        Row(verticalAlignment = Alignment.CenterVertically) { Note("Weights add up to ${weight(total)}%" + if (right) "" else ", they must add up to 100%", Modifier.weight(1f), if (right) Astro.colors.muted else Astro.colors.red) }
        Primary("Save as a new version", enabled = changed && right, busy = act.busy) { saving = true }
    }) {
        loaded(model) {
            if (now == null) return@loaded
            fun put(p: RubricParameter) { edit = now.copy(parameters = now.parameters.map { if (it.key == p.key) p else it }) }
            items(now.parameters, key = { it.key }) { p -> ParameterEdit(p, ::put) }
            item(key = "coverage") {
                Strip(title = "Overall score") { Number("Smallest share of the weight that must be observable (%)", now.minimumCoverage, "Below this, the report shows no overall score.") { v -> edit = now.copy(minimumCoverage = v.coerceIn(0.0, 100.0)) } }
            }
        }
    }
    if (saving && before != null && now != null) ReasonSheet("Save as a new version", "Save", { saving = false }, "It is saved as a draft. Results change only for new analyses, and only after someone puts it into use.", label = "What changed, and why") { note ->
        saving = false
        act.run("Draft saved") {
            val parameters = changes(before, now).ifEmpty { listOf(body("key" to now.parameters.first().key)) }
            nav.replace(RubricPlace(api.addRubric(body("based_on" to id, "change_note" to note, "parameters" to parameters, "min_coverage_for_overall" to now.minimumCoverage.takeIf { it != before.minimumCoverage })).id))
        }
    }
    if (leaving) Sheet("Leave without saving?", { leaving = false }) { Body("Your changes will be lost."); Secondary("Leave", danger = true) { leaving = false; nav.back() } }
}

@Composable
private fun Number(label: String, value: Double, help: String? = null, change: (Double) -> Unit) {
    var text by rememberSaveable { mutableStateOf(weight(value)) }
    val read = text.trim().replace(',', '.').toDoubleOrNull()
    Field(label, text, { text = it.take(6); text.trim().replace(',', '.').toDoubleOrNull()?.takeIf { v -> v >= 0 && v <= 100 }?.let(change) }, help = help, keyboard = KeyboardType.Decimal, problem = if (read == null || read < 0 || read > 100) "Enter a number from 0 to 100." else null)
}

@Composable
private fun ParameterEdit(p: RubricParameter, put: (RubricParameter) -> Unit) {
    var open by rememberSaveable(p.key) { mutableStateOf(false) }
    Strip(title = p.name) {
        Number("Weight (%)", p.weight) { put(p.copy(weight = it)) }
        Quiet(if (open) "Hide the wording" else "Change the wording") { open = !open }
        if (open) {
            Field("Strong", p.strong.orEmpty(), { put(p.copy(strong = it.take(400))) }, lines = 2)
            Field("Weak", p.weak.orEmpty(), { put(p.copy(weak = it.take(400))) }, lines = 2)
            p.criteria.forEach { c -> CriterionEdit(c) { new -> put(p.copy(criteria = p.criteria.map { if (it.key == new.key) new else it })) } }
        }
    }
}

@Composable
private fun CriterionEdit(c: Criterion, put: (Criterion) -> Unit) = Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(10.dp)) {
    Line()
    Field("Behaviour", c.text, { put(c.copy(text = it.take(300))) }, lines = 2)
    Field("Shown when", c.yes.orEmpty(), { put(c.copy(yes = it.take(300))) }, lines = 2)
    Field("Missing when", c.no.orEmpty(), { put(c.copy(no = it.take(300))) }, lines = 2)
    Field("Advice when it is missing", c.improve.orEmpty(), { put(c.copy(improve = it.take(300))) }, lines = 2)
}
