package com.astrolaabh.intelligence.core.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Week
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * The score as a graduated ring, like the rim of an astrolabe: fifty marks, one for every two points.
 * The brass arc around it shows how much of the rubric could be judged from the evidence.
 */
@Composable
fun ScoreDial(score: Double?, coverage: Double?, modifier: Modifier = Modifier, size: Dp = 132.dp) {
    val c = Astro.colors
    val turn = remember { Animatable(0f) }
    LaunchedEffect(score, coverage) { turn.animateTo(1f, tween(700, easing = FastOutSlowInEasing)) }
    val words = (if (score == null) "No overall score" else "Score ${whole(score)} of 100") + (coverage?.let { ", evidence for ${whole(it)} percent of the rubric" } ?: "")
    val small = size < 80.dp // in lists: fewer and shorter marks, so that the number stays readable
    Box(modifier.size(size).clearAndSetSemantics { contentDescription = words }, Alignment.Center) {
        Canvas(Modifier.size(size)) {
            val r = this.size.minDimension / 2
            val brass = (if (small) 2.dp else 2.5.dp).toPx()
            if (coverage != null) {
                val inset = brass / 2 + 1.dp.toPx()
                val box = Size(this.size.width - 2 * inset, this.size.height - 2 * inset)
                drawArc(c.line, 0f, 360f, false, Offset(inset, inset), box, style = Stroke(1.dp.toPx()))
                val sweep = 3.6f * coverage.toFloat().coerceIn(0f, 100f) * turn.value
                drawArc(c.brass, -90f, sweep, false, Offset(inset, inset), box, style = Stroke(brass, cap = StrokeCap.Round))
                val end = (sweep - 90) * PI.toFloat() / 180
                drawCircle(c.brass, (if (small) 2.5.dp else 3.5.dp).toPx(), center + Offset(cos(end), sin(end)) * (r - inset))
            }
            val outer = r - (if (small) 6.dp else 9.dp).toPx()
            val reached = (score ?: 0.0) * turn.value
            val marks = if (small) 25 else 50
            repeat(marks) { n ->
                val angle = (n * 360f / marks - 90) * PI.toFloat() / 180
                val length = when { small -> 3.dp; n % 5 == 0 -> 11.dp; else -> 7.dp }
                val way = Offset(cos(angle), sin(angle))
                val on = score != null && n * 100.0 / marks < reached
                drawLine(if (on) c.teal else c.line, center + way * outer, center + way * (outer - length.toPx()), (when { small && on -> 1.8.dp; small -> 1.2.dp; on -> 2.4.dp; else -> 1.4.dp }).toPx(), StrokeCap.Round)
            }
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(whole(score), color = if (score == null) c.muted else c.ink, style = Type.score(size.value * .3f))
            if (size >= 110.dp) Text(if (score == null) "no score" else "of 100", color = c.muted, style = Type.tiny)
        }
    }
}

/** A 1 to 5 score as five marks of the same scale. */
@Composable
fun Marks(score: Int?, modifier: Modifier = Modifier) = Row(modifier.semantics { contentDescription = if (score == null) "Not scored" else "$score of 5" }, Arrangement.spacedBy(4.dp), Alignment.CenterVertically) {
    repeat(5) { n -> Box(Modifier.width(4.dp).height(18.dp).clip(RoundedCornerShape(2.dp)).background(if (score != null && n < score) Astro.colors.teal else Astro.colors.line)) }
}

@Composable
fun Key(vararg entries: Pair<Color, String>, modifier: Modifier = Modifier, open: String? = null) = FlowRow(modifier, Arrangement.spacedBy(16.dp), Arrangement.spacedBy(4.dp)) {
    @Composable fun entry(mark: Modifier, text: String) = Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(10.dp).then(mark))
        Text(text, color = Astro.colors.muted, style = Type.small)
    }
    entries.forEach { (color, text) -> entry(Modifier.clip(CircleShape).background(color), text) }
    if (open != null) entry(Modifier.border(1.5.dp, Astro.colors.muted, CircleShape), open) // hollow, because nobody could judge it
}

/** Average scores by week. Touch the chart to read one week, or show the same numbers as a table. */
@Composable
fun Trend(weeks: List<Week>, modifier: Modifier = Modifier) {
    val c = Astro.colors
    var table by rememberSaveable { mutableStateOf(false) }
    var picked by remember(weeks) { mutableStateOf<Int?>(null) }
    val talks = weeks.any { it.conversationScore != null }
    val consultations = weeks.any { it.consultationScore != null }
    Column(modifier, Arrangement.spacedBy(8.dp)) {
        if (talks && consultations) Key(c.chartA to "Conversations", c.chartB to "Consultations") else Key((if (talks) c.chartA to "Conversations" else c.chartB to "Consultations"))
        if (table) {
            Table(listOf("Week from", "Conversations", "Consultations", "Analysed"), weeks.reversed().map { listOf(date(it.week), whole(it.conversationScore), whole(it.consultationScore), it.conversations.toString()) })
        } else {
            val shown = weeks.getOrNull(picked ?: weeks.lastIndex)
            if (shown != null) Note("Week from ${date(shown.week)}: " + listed(shown.conversationScore?.let { "conversations ${whole(it)}" }, shown.consultationScore?.let { "consultations ${whole(it)}" }, count(shown.conversations, "analysis", "analyses")))
            val text = rememberTextMeasurer()
            val left = 30.dp
            val about = "Average score by week. " + weeks.joinToString(". ") { "${date(it.week)}: ${listed(it.conversationScore?.let { v -> "conversations ${whole(v)}" }, it.consultationScore?.let { v -> "consultations ${whole(v)}" })}" }
            Canvas(
                Modifier.fillMaxWidth().height(178.dp).semantics { contentDescription = about }
                    .pointerInput(weeks) { detectTapGestures { picked = nearest(it.x - left.toPx(), size.width - left.toPx() - 12.dp.toPx(), weeks.size) } }
                    .pointerInput(weeks) { detectHorizontalDragGestures { change, _ -> picked = nearest(change.position.x - left.toPx(), size.width - left.toPx() - 12.dp.toPx(), weeks.size) } },
            ) {
                val bottom = size.height - 24.dp.toPx()
                val top = 8.dp.toPx()
                val width = size.width - left.toPx() - 12.dp.toPx()
                fun x(n: Int) = left.toPx() + if (weeks.size < 2) width / 2 else width * n / (weeks.size - 1)
                fun y(score: Double) = bottom - (bottom - top) * (score / 100).toFloat()
                for (mark in listOf(0, 25, 50, 75, 100)) {
                    drawLine(c.line, Offset(left.toPx(), y(mark.toDouble())), Offset(size.width, y(mark.toDouble())), 1.dp.toPx())
                    val label = text.measure(mark.toString(), Type.tiny.copy(color = c.muted))
                    drawText(label, topLeft = Offset(left.toPx() - label.size.width - 7.dp.toPx(), y(mark.toDouble()) - label.size.height / 2))
                }
                val names = if (weeks.size < 2) weeks.indices.toList() else listOf(0, weeks.lastIndex)
                for (n in names) {
                    val label = text.measure(day(weeks[n].week + "T12:00:00Z").ifEmpty { weeks[n].week }, Type.tiny.copy(color = c.muted))
                    drawText(label, topLeft = Offset((x(n) - label.size.width / 2f).coerceIn(left.toPx(), size.width - label.size.width), bottom + 6.dp.toPx()))
                }
                picked?.let { drawLine(c.muted, Offset(x(it), top), Offset(x(it), bottom), 1.dp.toPx()) }
                series(weeks.map { it.consultationScore }, c.chartB, c.surface, ::x, ::y, picked)
                series(weeks.map { it.conversationScore }, c.chartA, c.surface, ::x, ::y, picked)
            }
        }
        Quiet(if (table) "Show as chart" else "Show as table") { table = !table }
    }
}

private fun nearest(x: Float, width: Float, count: Int): Int = if (count < 2) 0 else (x / width * (count - 1)).roundToInt().coerceIn(0, count - 1)

private fun DrawScope.series(values: List<Double?>, color: Color, surface: Color, x: (Int) -> Float, y: (Double) -> Float, picked: Int?) {
    val path = Path()
    var open = false
    values.forEachIndexed { n, v ->
        if (v == null) open = false else {
            if (open) path.lineTo(x(n), y(v)) else path.moveTo(x(n), y(v))
            open = true
        }
    }
    drawPath(path, color, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
    val last = values.indexOfLast { it != null }
    values.forEachIndexed { n, v ->
        val alone = v != null && values.getOrNull(n - 1) == null && values.getOrNull(n + 1) == null
        if (v != null && (alone || n == last || n == picked)) {
            drawCircle(surface, 6.dp.toPx(), Offset(x(n), y(v)))
            drawCircle(color, 4.dp.toPx(), Offset(x(n), y(v)))
        }
    }
}

/** A labelled bar. [full] is the length of the whole track, [open] a hollow part for what could not be judged, [spoken] the same in words. */
@Composable
fun Bar(label: String, value: String, first: Float, second: Float, full: Float, modifier: Modifier = Modifier, open: Float = 0f, spoken: String? = null, onClick: (() -> Unit)? = null) {
    val c = Astro.colors
    Column((if (onClick == null) modifier else modifier.clickable(role = Role.Button, onClick = onClick)).fillMaxWidth().padding(vertical = 7.dp).semantics(mergeDescendants = true) { if (spoken != null) stateDescription = spoken }, Arrangement.spacedBy(5.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(label, Modifier.weight(1f), c.ink, style = Type.small)
            Text(value, color = c.ink, style = Type.smallStrong)
        }
        Canvas(Modifier.fillMaxWidth().height(10.dp)) {
            val parts = listOf(first to c.chartA, second to c.chartB, open to null).filter { it.first > 0 }
            val gap = 2.dp.toPx()
            val scale = (size.width - gap * (parts.size - 1).coerceAtLeast(0)) / full.coerceAtLeast(1f)
            drawLine(c.line, Offset(0f, size.height / 2), Offset(size.width, size.height / 2), 1.dp.toPx())
            var from = 0f
            parts.forEachIndexed { n, (length, color) ->
                val corner = if (n == parts.lastIndex) CornerRadius(4.dp.toPx()) else CornerRadius.Zero
                val edge = if (color == null) 0.75.dp.toPx() else 0f // an outline is drawn half inside and half outside
                val shape = Path().apply { addRoundRect(RoundRect(Rect(Offset(from + edge, edge), Size((length * scale - 2 * edge).coerceAtLeast(0f), size.height - 2 * edge)), topRight = corner, bottomRight = corner)) }
                if (color != null) drawPath(shape, color) else { drawPath(shape, c.surface); drawPath(shape, c.muted, style = Stroke(2 * edge)) }
                from += length * scale + gap
            }
        }
    }
}

@Composable
fun Table(head: List<String>, rows: List<List<String>>, modifier: Modifier = Modifier) {
    val c = Astro.colors
    @Composable fun row(cells: List<String>, header: Boolean) = Row(Modifier.fillMaxWidth().padding(vertical = 7.dp), Arrangement.spacedBy(8.dp)) {
        cells.forEachIndexed { n, cell -> Text(cell, Modifier.weight(if (n == 0) 1.3f else 1f), if (header) c.muted else c.ink, style = if (header) Type.tiny else Type.small, textAlign = if (n == 0) androidx.compose.ui.text.style.TextAlign.Start else androidx.compose.ui.text.style.TextAlign.End) }
    }
    Column(modifier) {
        row(head, true)
        rows.forEach { Line(); row(it, false) }
    }
}

/** A number with its name, for totals that need no chart. */
@Composable
fun Figure(value: String, name: String, modifier: Modifier = Modifier, onClick: (() -> Unit)? = null) = Column((if (onClick == null) modifier else modifier.clip(RoundedCornerShape(6.dp)).clickable(role = Role.Button, onClick = onClick)).padding(vertical = 4.dp)) {
    Text(value, color = Astro.colors.ink, style = Type.title)
    Text(name, color = Astro.colors.muted, style = Type.small)
}

@Composable fun Gap(height: Dp = 8.dp) = Spacer(Modifier.height(height))
