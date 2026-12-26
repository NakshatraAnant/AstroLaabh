package com.astrolaabh.intelligence.feature.conversations

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Evidence
import com.astrolaabh.intelligence.core.net.Message
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.navigation.*

fun roleName(role: String?): String = when (role) { "team" -> "Team"; "customer" -> "Customer"; "system" -> "WhatsApp notice"; else -> "Speaker not known" }

/** Opens the messages behind a statement. */
val LocalEvidence = compositionLocalOf<(List<String>) -> Unit> { {} }

/** Word for word what was said, with where it was said. Touch it to see it in context. */
@Composable
fun Quoted(e: Evidence, modifier: Modifier = Modifier) {
    val show = LocalEvidence.current
    val c = Astro.colors
    Row(modifier.fillMaxWidth().height(IntrinsicSize.Min).clip(RoundedCornerShape(4.dp)).clickable(role = Role.Button, onClickLabel = "Show in the conversation") { show(listOf(e.ref)) }.padding(vertical = 4.dp), Arrangement.spacedBy(11.dp)) {
        Column(Modifier.width(3.dp).fillMaxHeight().clip(RoundedCornerShape(2.dp)).background(c.brass)) {}
        Column(Modifier.weight(1f), Arrangement.spacedBy(2.dp)) {
            Text("“${e.quote}”", color = c.ink, style = Type.small)
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(e.ref, color = c.brass, style = Type.tiny)
                Text(roleName(e.role), color = c.muted, style = Type.tiny)
                val at = e.time ?: e.startMs?.let(::clock) ?: e.sentAt?.let { dateTime(it) }
                if (!at.isNullOrEmpty()) Text(at, color = c.muted, style = Type.tiny)
            }
            if (e.changedSince) Text("This message was corrected after the analysis.", color = c.amber, style = Type.tiny)
        }
    }
}

/** Small links to the messages a point is based on, such as M4 and M7. */
@Composable
fun Refs(refs: List<String>, modifier: Modifier = Modifier) {
    if (refs.isEmpty()) return
    val show = LocalEvidence.current
    Row(modifier.clip(RoundedCornerShape(4.dp)).clickable(role = Role.Button, onClickLabel = "Show in the conversation") { show(refs) }.padding(vertical = 5.dp, horizontal = 2.dp), Arrangement.spacedBy(7.dp), Alignment.CenterVertically) {
        androidx.compose.material3.Icon(Icons.Quote, null, Modifier.width(15.dp).height(15.dp), Astro.colors.brass)
        Text(refs.take(6).joinToString("  ") + if (refs.size > 6) " and ${refs.size - 6} more" else "", color = Astro.colors.brass, style = Type.tiny)
    }
}

/** The quoted messages with what came just before and after them. */
@Composable
fun EvidenceSheet(conversationId: String, refs: List<String>, close: () -> Unit) {
    val nav = LocalNavigator.current
    val model = one("messages-$conversationId") { it.messages(conversationId) }
    val details = one("conversation-$conversationId") { it.conversation(conversationId) }
    Sheet(if (refs.size == 1) "Message ${refs.first()}" else "Messages ${refs.joinToString(", ")}", close) {
        val all = model.value?.items
        val problem = model.problem
        if (all == null) { if (problem != null && !model.busy) Problem(problem, model::reload) else Waiting() } else {
            val near = refs.map { r -> all.indexOfFirst { it.ref == r } }.filter { it >= 0 }.flatMap { (it - 1..it + 1) }.filter { it in all.indices }.distinct().sorted()
            if (near.isEmpty()) Note("This message is no longer part of the conversation.")
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                near.forEachIndexed { n, index ->
                    if (n > 0 && index > near[n - 1] + 1) Line()
                    Bubble(all[index], strong = all[index].ref in refs)
                }
            }
            val audio = details.value?.audio
            val from = near.map { all[it] }.firstOrNull { it.ref in refs }?.startMs
            if (audio != null && from != null) Player(audio, from)
            details.problem?.let { Notice(it.message, Tone.Warn, action = "Try again" to details::reload) }
            Secondary("Open the whole conversation", icon = Icons.Eye) { close(); nav.open(ReviewPlace(conversationId, refs.firstOrNull())) }
        }
    }
}

/** One message, on the side of the person who sent it. */
@Composable
fun Bubble(m: Message, modifier: Modifier = Modifier, strong: Boolean = false, onClick: (() -> Unit)? = null, below: (@Composable () -> Unit)? = null) {
    val c = Astro.colors
    val mine = m.role == "team"
    Column(modifier.fillMaxWidth().padding(start = if (mine) 36.dp else 0.dp, end = if (mine) 0.dp else 36.dp), horizontalAlignment = if (mine) Alignment.End else Alignment.Start) {
        val shape = RoundedCornerShape(topStart = 12.dp, topEnd = 12.dp, bottomStart = if (mine) 12.dp else 3.dp, bottomEnd = if (mine) 3.dp else 12.dp)
        val base = Modifier.clip(shape).background(if (strong) c.brassWash else if (mine) c.tealWash else c.surface)
        Column((if (onClick != null) base.clickable(role = Role.Button, onClick = onClick) else base).padding(horizontal = 13.dp, vertical = 9.dp), Arrangement.spacedBy(3.dp)) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) { // with large text the number goes to the next line as a whole
                Text(m.speaker?.takeIf { it.isNotBlank() } ?: roleName(m.role), color = if (mine) c.teal else c.muted, style = Type.tiny.copy(fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold))
                val at = m.startMs?.let(::clock) ?: m.timeText ?: m.sentAt?.let { dateTime(it) }
                if (!at.isNullOrEmpty()) Text(at, color = c.muted, style = Type.tiny)
                Text(m.ref, color = c.muted, style = Type.tiny)
            }
            Text(marked(m), color = c.ink, style = Type.body)
            below?.invoke()
        }
    }
}

/** Underlines words the reader was not sure about. */
@Composable
private fun marked(m: Message) = androidx.compose.ui.text.buildAnnotatedString {
    append(m.text)
    m.weakWords.distinct().forEach { word ->
        var at = m.text.indexOf(word)
        while (at >= 0 && word.isNotBlank()) {
            addStyle(androidx.compose.ui.text.SpanStyle(color = Astro.colors.amber, textDecoration = androidx.compose.ui.text.style.TextDecoration.Underline), at, at + word.length)
            at = m.text.indexOf(word, at + word.length)
        }
    }
}
