package com.astrolaabh.intelligence.core.ui

import android.os.Build
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Failure
import kotlinx.coroutines.flow.distinctUntilChanged

// ------------------------------------------------------------ page

/** A screen: title at the top, sections as wide strips of paper below, main action at the bottom. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun Page(
    title: String, back: (() -> Unit)? = null, list: LazyListState = rememberLazyListState(), refreshing: Boolean = false, refresh: (() -> Unit)? = null, actions: @Composable RowScope.() -> Unit = {}, bottom: (@Composable ColumnScope.() -> Unit)? = null, content: LazyListScope.() -> Unit,
) = Frame(title, back, actions, bottom) {
    val column = @Composable {
        LazyColumn(Modifier.fillMaxSize(), list, contentPadding = PaddingValues(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            item(key = "top") {} // A list keeps its first row in view when another one is added above it. This empty one stays first, so nothing arrives out of view
            content()
        }
    }
    if (refresh == null) column() else PullToRefreshBox(refreshing, refresh, Modifier.fillMaxSize()) { column() }
}

/** Android 8 puts the cursor into the first thing of a new page that can take it. Were that a text field, the keyboard would open by itself and the page would jump, so the title takes it. */
private fun Modifier.firstFocus() = if (Build.VERSION.SDK_INT < Build.VERSION_CODES.P) focusable() else this

@Composable
fun Frame(title: String, back: (() -> Unit)? = null, actions: @Composable RowScope.() -> Unit = {}, bottom: (@Composable ColumnScope.() -> Unit)? = null, content: @Composable () -> Unit) {
    val c = Astro.colors
    Column(Modifier.fillMaxSize().background(c.ground).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal)).imePadding()) {
        Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).padding(start = if (back == null) 20.dp else 6.dp, end = 8.dp, top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            if (back != null) IconAction(Icons.Back, "Back", back)
            Text(title, Modifier.weight(1f).firstFocus().semantics { heading() }, c.ink, style = if (back == null) Type.display else Type.title, maxLines = titleLines(), overflow = TextOverflow.Ellipsis)
            actions()
        }
        Box(Modifier.weight(1f).then(if (bottom == null) Modifier.navigationBarsPadding() else Modifier)) { content() }
        if (bottom != null) Column(Modifier.fillMaxWidth().background(c.surface).padding(horizontal = 20.dp, vertical = 12.dp).navigationBarsPadding(), Arrangement.spacedBy(8.dp), content = bottom)
    }
}

/** A strip of the page. */
@Composable
fun Strip(modifier: Modifier = Modifier, title: String? = null, note: String? = null, action: Pair<String, () -> Unit>? = null, spacing: Dp = 12.dp, content: @Composable ColumnScope.() -> Unit = {}) {
    val c = Astro.colors
    Column(modifier.fillMaxWidth().background(c.surface).padding(horizontal = 20.dp, vertical = 18.dp), Arrangement.spacedBy(spacing)) {
        if (title != null) Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(title, Modifier.weight(1f).padding(end = 12.dp).semantics { heading() }, c.ink, style = Type.section)
                if (action != null) Quiet(action.first, onClick = action.second)
            }
            if (note != null) Text(note, color = c.muted, style = Type.small)
        }
        content()
    }
}

/** A long title is shortened after two lines, but never for people who chose large text. */
@Composable fun titleLines() = if (LocalDensity.current.fontScale > 1.2f) 6 else 2

@Composable fun Line(modifier: Modifier = Modifier) = HorizontalDivider(modifier, 1.dp, Astro.colors.line)
@Composable fun Body(text: String, modifier: Modifier = Modifier, color: Color = Astro.colors.ink, style: TextStyle = Type.body) = Text(text, modifier, color, style = style)
@Composable fun Note(text: String, modifier: Modifier = Modifier, color: Color = Astro.colors.muted) = Text(text, modifier, color, style = Type.small)

// ------------------------------------------------------------ actions

@Composable
fun Primary(text: String, modifier: Modifier = Modifier.fillMaxWidth(), enabled: Boolean = true, busy: Boolean = false, icon: ImageVector? = null, onClick: () -> Unit) {
    Button(onClick, modifier.heightIn(min = 50.dp), enabled && !busy, shape = RoundedCornerShape(10.dp), colors = ButtonDefaults.buttonColors(disabledContainerColor = Astro.colors.line, disabledContentColor = Astro.colors.muted)) {
        if (busy) CircularProgressIndicator(Modifier.size(18.dp), Astro.colors.muted, 2.dp) else if (icon != null) Icon(icon, null, Modifier.size(20.dp))
        if (busy || icon != null) Spacer(Modifier.width(10.dp))
        Text(text, style = Type.strong)
    }
}

@Composable
fun Secondary(text: String, modifier: Modifier = Modifier.fillMaxWidth(), enabled: Boolean = true, icon: ImageVector? = null, danger: Boolean = false, onClick: () -> Unit) {
    val color = if (danger) Astro.colors.red else Astro.colors.teal
    OutlinedButton(onClick, modifier.heightIn(min = 48.dp), enabled, RoundedCornerShape(10.dp), ButtonDefaults.outlinedButtonColors(contentColor = color), border = androidx.compose.foundation.BorderStroke(1.dp, if (enabled) color.copy(alpha = .55f) else Astro.colors.line)) {
        if (icon != null) {
            Icon(icon, null, Modifier.size(20.dp))
            Spacer(Modifier.width(10.dp))
        }
        Text(text, style = Type.strong)
    }
}

@Composable
fun Quiet(text: String, modifier: Modifier = Modifier, enabled: Boolean = true, danger: Boolean = false, icon: ImageVector? = null, onClick: () -> Unit) {
    TextButton(onClick, modifier.offset(x = (-8).dp).heightIn(min = 48.dp), enabled, // the words line up with the text above them
        contentPadding = PaddingValues(horizontal = 8.dp), colors = ButtonDefaults.textButtonColors(contentColor = if (danger) Astro.colors.red else Astro.colors.teal)) {
        if (icon != null) {
            Icon(icon, null, Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
        }
        Text(text, style = Type.smallStrong)
    }
}

@Composable
fun IconAction(icon: ImageVector, label: String, onClick: () -> Unit) = IconButton(onClick, Modifier.size(48.dp)) { Icon(icon, label, tint = Astro.colors.ink) }

/** A line that opens something. */
@Composable
fun Entry(title: String, modifier: Modifier = Modifier, detail: String? = null, icon: ImageVector? = null, end: (@Composable () -> Unit)? = null, arrow: Boolean = true, onClick: () -> Unit) {
    val c = Astro.colors
    Row(modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).heightIn(min = 52.dp).padding(vertical = 8.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
        if (icon != null) Icon(icon, null, Modifier.size(22.dp), c.teal)
        Column(Modifier.weight(1f)) {
            Text(title, color = c.ink, style = Type.body)
            if (!detail.isNullOrBlank()) Text(detail, color = c.muted, style = Type.small)
        }
        end?.invoke()
        if (arrow) Icon(Icons.Next, null, Modifier.size(18.dp), c.muted)
    }
}

// ------------------------------------------------------------ state

enum class Tone { Plain, Action, Evidence, Good, Warn, Bad }

/** A state in words, always with a sign, so that it never depends on colour alone. */
@Composable
fun Tag(text: String, tone: Tone = Tone.Plain, modifier: Modifier = Modifier, icon: ImageVector? = when (tone) { Tone.Good -> Icons.Check; Tone.Warn -> Icons.Question; Tone.Bad -> Icons.Alert; Tone.Evidence -> Icons.Quote; else -> null }) {
    val c = Astro.colors
    val (ink, wash) = when (tone) {
        Tone.Plain -> c.muted to c.ground
        Tone.Action -> c.teal to c.tealWash
        Tone.Evidence -> c.brass to c.brassWash
        Tone.Good -> c.green to c.greenWash
        Tone.Warn -> c.amber to c.amberWash
        Tone.Bad -> c.red to c.redWash
    }
    Row(modifier.clip(RoundedCornerShape(4.dp)).background(wash).padding(horizontal = 7.dp, vertical = 3.dp), Arrangement.spacedBy(5.dp), Alignment.CenterVertically) {
        if (icon != null) Icon(icon, null, Modifier.size(14.dp), ink)
        Text(text, color = ink, style = Type.tiny)
    }
}

@Composable
fun Tags(content: @Composable () -> Unit) = FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) { content() }

/** Something to know before going on. */
@Composable
fun Notice(text: String, tone: Tone = Tone.Warn, modifier: Modifier = Modifier, title: String? = null, action: Pair<String, () -> Unit>? = null) {
    val c = Astro.colors
    val (ink, wash) = when (tone) { Tone.Bad -> c.red to c.redWash; Tone.Good -> c.green to c.greenWash; Tone.Action -> c.teal to c.tealWash; Tone.Evidence -> c.brass to c.brassWash; Tone.Plain -> c.muted to c.ground; Tone.Warn -> c.amber to c.amberWash }
    Row(modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).background(wash).padding(start = 12.dp, end = 12.dp, top = 11.dp, bottom = 11.dp), Arrangement.spacedBy(10.dp)) {
        Icon(when (tone) { Tone.Bad -> Icons.Alert; Tone.Good -> Icons.Done; Tone.Warn -> Icons.Question; else -> Icons.Info }, null, Modifier.size(20.dp), ink)
        Column(Modifier.weight(1f), Arrangement.spacedBy(2.dp)) {
            if (title != null) Text(title, color = c.ink, style = Type.smallStrong)
            Text(text, color = c.ink, style = Type.small)
            if (action != null) Quiet(action.first, onClick = action.second)
        }
    }
}

@Composable
fun Waiting(text: String = "Loading") = Column(Modifier.fillMaxWidth().padding(top = 72.dp), Arrangement.spacedBy(14.dp), Alignment.CenterHorizontally) {
    CircularProgressIndicator(Modifier.size(28.dp), Astro.colors.teal, 2.5.dp)
    Note(text)
}

@Composable
fun Problem(failure: Failure, retry: () -> Unit) = Column(Modifier.fillMaxWidth().padding(horizontal = 32.dp, vertical = 56.dp), Arrangement.spacedBy(12.dp), Alignment.CenterHorizontally) {
    Icon(if (failure.status == 403) Icons.Lock else Icons.Alert, null, Modifier.size(30.dp), Astro.colors.muted)
    Text(failure.message, color = Astro.colors.ink, style = Type.body, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
    if (failure.status != 403) Secondary("Try again", Modifier, onClick = retry)
}

@Composable
fun Empty(title: String, text: String? = null, icon: ImageVector? = null, action: Pair<String, () -> Unit>? = null) = Column(Modifier.fillMaxWidth().padding(horizontal = 32.dp, vertical = 48.dp), Arrangement.spacedBy(10.dp), Alignment.CenterHorizontally) {
    if (icon != null) Icon(icon, null, Modifier.size(32.dp), Astro.colors.muted)
    Text(title, color = Astro.colors.ink, style = Type.section, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
    if (text != null) Text(text, color = Astro.colors.muted, style = Type.small, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
    if (action != null) Secondary(action.first, Modifier.padding(top = 6.dp), onClick = action.second)
}

/**
 * Shows the value, or why there is none yet. A failed refresh keeps the last value and says so.
 * [also] is what the page needs besides. It waits for everything, and “Try again” loads everything.
 */
fun <T : Any> LazyListScope.loaded(model: Loading<T>, waiting: String = "Loading", also: List<Loading<*>> = emptyList(), content: LazyListScope.(T) -> Unit) {
    val all = listOf(model) + also
    val value = model.value?.takeIf { all.all { it.value != null } }
    val problem = all.firstNotNullOfOrNull { it.problem }
    val again = { all.forEach { it.reload() } }
    val id = System.identityHashCode(model)
    when {
        value != null -> {
            if (problem != null) item(key = "problem-$id") { Notice(problem.message, Tone.Warn, Modifier.padding(horizontal = 12.dp), action = "Try again" to again) }
            content(value)
        }
        problem != null && all.none { it.busy } -> item(key = "problem-$id") { Problem(problem, again) } // while trying again the page says that it is loading
        else -> item(key = "waiting-$id") { Waiting(waiting) }
    }
}

/** The same for a part of a page and for dialogs. That there is nothing may only be said when the server has said so. */
@Composable
fun <T : Any> WhenLoaded(model: Loading<T>, content: @Composable (T) -> Unit) {
    val value = model.value
    val problem = model.problem
    if (problem != null && (value != null || !model.busy)) Notice(problem.message, Tone.Warn, action = "Try again" to model::reload)
    if (value != null) content(value) else if (problem == null || model.busy) Note("Loading")
}

/** Loads the next page when the end of the list comes near. */
@Composable
fun <T : Any> LoadMore(list: LazyListState, model: Many<T>) = LaunchedEffect(list, model) {
    snapshotFlow { (list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) >= list.layoutInfo.totalItemsCount - 5 && model.value != null }.distinctUntilChanged().collect { if (it) model.next() }
}

@Composable
fun Progress(share: Float?, modifier: Modifier = Modifier) {
    val m = modifier.fillMaxWidth().clip(RoundedCornerShape(3.dp)).heightIn(min = 6.dp)
    if (share == null) LinearProgressIndicator(m, Astro.colors.teal, Astro.colors.line) else LinearProgressIndicator({ share }, m, Astro.colors.teal, Astro.colors.line, gapSize = 0.dp, drawStopIndicator = {})
}

// ------------------------------------------------------------ input

@Composable
fun Field(
    label: String, value: String, change: (String) -> Unit, modifier: Modifier = Modifier, help: String? = null, problem: String? = null, lines: Int = 1, enabled: Boolean = true, keyboard: KeyboardType = KeyboardType.Text, options: KeyboardOptions = KeyboardOptions(keyboardType = keyboard), hidden: VisualTransformation = VisualTransformation.None,
    placeholder: String? = null, end: (@Composable () -> Unit)? = null,
) = Column(modifier.fillMaxWidth(), Arrangement.spacedBy(5.dp)) {
    val c = Astro.colors
    Text(label, color = c.ink, style = Type.smallStrong)
    OutlinedTextField(
        value, change, Modifier.fillMaxWidth().semantics { this[androidx.compose.ui.semantics.SemanticsProperties.ContentDescription] = listOf(label) }, enabled, textStyle = Type.body, placeholder = placeholder?.let { { Text(it, color = c.muted, style = Type.body) } }, trailingIcon = end, isError = problem != null, visualTransformation = hidden, keyboardOptions = options,
        singleLine = lines == 1, minLines = lines, maxLines = if (lines == 1) 1 else 14, shape = RoundedCornerShape(8.dp), colors = OutlinedTextFieldDefaults.colors(unfocusedBorderColor = c.muted.copy(alpha = .55f), focusedBorderColor = c.teal, unfocusedContainerColor = c.surface, focusedContainerColor = c.surface),
    )
    val under = problem ?: help
    if (under != null) Text(under, color = if (problem != null) c.red else c.muted, style = Type.small)
}

/** One of a few choices, all visible. */
@Composable
fun <T> Choice(options: List<Pair<T, String>>, selected: T, modifier: Modifier = Modifier, label: String? = null, help: String? = null, select: (T) -> Unit) = Column(modifier.fillMaxWidth(), Arrangement.spacedBy(6.dp)) {
    if (label != null) Text(label, color = Astro.colors.ink, style = Type.smallStrong)
    FlowRow(Modifier.selectableGroup(), Arrangement.spacedBy(8.dp), Arrangement.spacedBy(8.dp)) { options.forEach { (value, text) -> Pick(text, value == selected) { select(value) } } }
    if (help != null) Note(help)
}

@Composable
fun Pick(text: String, selected: Boolean, modifier: Modifier = Modifier, icon: ImageVector? = null, onClick: () -> Unit) {
    val c = Astro.colors
    Row(
        modifier.clip(RoundedCornerShape(8.dp)).background(if (selected) c.tealWash else Color.Transparent).border(1.dp, if (selected) c.teal else c.line, RoundedCornerShape(8.dp)).selectable(selected, role = Role.RadioButton, onClick = onClick).heightIn(min = 44.dp).padding(horizontal = 13.dp, vertical = 8.dp),
        Arrangement.spacedBy(7.dp), Alignment.CenterVertically,
    ) {
        if (selected) Icon(Icons.Check, null, Modifier.size(16.dp), c.teal) else if (icon != null) Icon(icon, null, Modifier.size(16.dp), c.muted)
        Text(text, color = c.ink, style = if (selected) Type.smallStrong else Type.small)
    }
}

/** Views of the same place, in one row that can be scrolled. */
@Composable
fun <T> Views(options: List<Pair<T, String>>, selected: T, modifier: Modifier = Modifier, select: (T) -> Unit) {
    val c = Astro.colors
    Column(modifier.fillMaxWidth().background(c.ground)) {
        Row(Modifier.horizontalScroll(rememberScrollState()).selectableGroup().padding(horizontal = 12.dp)) {
            options.forEach { (value, text) ->
                val on = value == selected
                Column(Modifier.selectable(on, role = Role.Tab, onClick = { select(value) }).padding(horizontal = 8.dp).width(androidx.compose.foundation.layout.IntrinsicSize.Max), horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.heightIn(min = 45.dp), Alignment.Center) { Text(text, color = if (on) c.ink else c.muted, style = if (on) Type.strong else Type.body, maxLines = 1) }
                    Box(Modifier.fillMaxWidth().heightIn(min = 3.dp).clip(RoundedCornerShape(topStart = 2.dp, topEnd = 2.dp)).background(if (on) c.teal else Color.Transparent))
                }
            }
        }
        Line()
    }
}

@Composable
fun Tick(text: String, on: Boolean, modifier: Modifier = Modifier, help: String? = null, enabled: Boolean = true, change: (Boolean) -> Unit) = Row(modifier.fillMaxWidth().toggleable(on, enabled = enabled, role = Role.Checkbox, onValueChange = change).heightIn(min = 48.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
    Checkbox(on, null, enabled = enabled)
    Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
        Text(text, color = Astro.colors.ink, style = Type.body)
        if (help != null) Note(help)
    }
}

@Composable
fun Toggle(text: String, on: Boolean, modifier: Modifier = Modifier, help: String? = null, enabled: Boolean = true, change: (Boolean) -> Unit) = Row(modifier.fillMaxWidth().toggleable(on, enabled = enabled, role = Role.Switch, onValueChange = change).heightIn(min = 52.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
    Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
        Text(text, color = Astro.colors.ink, style = Type.body)
        if (help != null) Note(help)
    }
    Switch(on, null, enabled = enabled)
}

// ------------------------------------------------------------ sheets

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun Sheet(title: String, close: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    ModalBottomSheet(close, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true), containerColor = Astro.colors.surface) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, bottom = 24.dp).imePadding(), Arrangement.spacedBy(14.dp)) {
            Text(title, Modifier.firstFocus().semantics { heading() }, Astro.colors.ink, style = Type.title)
            content()
        }
    }
}

/** Asks for the reason that is stored with a decision. */
@Composable
fun ReasonSheet(title: String, action: String, close: () -> Unit, explain: String? = null, label: String = "Reason", required: Boolean = true, danger: Boolean = false, extra: @Composable ColumnScope.() -> Unit = {}, ready: Boolean = true, confirm: (String) -> Unit) {
    var reason by rememberSaveable { mutableStateOf("") }
    Sheet(title, close) {
        if (explain != null) Body(explain)
        extra()
        Field(if (required) label else "$label (optional)", reason, { reason = it.take(1000) }, lines = 3)
        val enabled = ready && (!required || reason.trim().length >= 3)
        if (danger) Secondary(action, enabled = enabled, danger = true) { confirm(reason.trim()) } else Primary(action, enabled = enabled) { confirm(reason.trim()) }
        if (required && reason.trim().length < 3) Note("Write a short reason. It is kept in the history.")
    }
}

/** Picks one entry of a longer list, with search. */
@Composable
fun <T> PickSheet(title: String, source: Loading<*>, options: List<T>, name: (T) -> String, close: () -> Unit, detail: (T) -> String? = { null }, none: String? = null, pick: (T?) -> Unit) {
    var text by remember { mutableStateOf("") }
    Sheet(title, close) {
        if (options.size > 7) Field("Search", text, { text = it })
        Column {
            if (none != null) Entry(none, arrow = false) { pick(null) }
            options.filter { name(it).contains(text.trim(), ignoreCase = true) }.forEach { option ->
                Line()
                Entry(name(option), detail = detail(option), arrow = false) { pick(option) }
            }
            WhenLoaded(source) { if (options.isEmpty()) Note("There is nothing to choose from yet.") }
        }
    }
}

/** A field that opens a list. */
@Composable
fun Selector(label: String, value: String?, modifier: Modifier = Modifier, placeholder: String = "Choose", help: String? = null, icon: ImageVector = Icons.Down, onClick: () -> Unit) = Column(modifier.fillMaxWidth(), Arrangement.spacedBy(5.dp)) {
    val c = Astro.colors
    Text(label, color = c.ink, style = Type.smallStrong)
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).border(1.dp, c.muted.copy(alpha = .55f), RoundedCornerShape(8.dp)).clickable(role = Role.DropdownList, onClick = onClick).heightIn(min = 54.dp).padding(horizontal = 15.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
        Text(value ?: placeholder, Modifier.weight(1f), if (value == null) c.muted else c.ink, style = Type.body)
        Icon(icon, null, Modifier.size(18.dp), c.muted)
    }
    if (help != null) Note(help)
}

/** A name and its value, for facts that are read rather than changed. */
@Composable
fun Detail(name: String, value: String?, modifier: Modifier = Modifier) {
    if (value.isNullOrBlank()) return
    Row(modifier.fillMaxWidth().padding(vertical = 3.dp), Arrangement.spacedBy(12.dp)) {
        Text(name, Modifier.widthIn(min = 108.dp, max = 128.dp).width(118.dp), Astro.colors.muted, style = Type.small)
        Text(value, Modifier.weight(1f), Astro.colors.ink, style = Type.small)
    }
}
