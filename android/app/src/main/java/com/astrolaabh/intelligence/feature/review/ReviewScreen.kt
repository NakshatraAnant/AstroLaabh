package com.astrolaabh.intelligence.feature.review

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Conversation
import com.astrolaabh.intelligence.core.net.Message
import com.astrolaabh.intelligence.core.net.Messages
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.conversations.Bubble
import com.astrolaabh.intelligence.feature.conversations.Player
import com.astrolaabh.intelligence.feature.conversations.playback
import com.astrolaabh.intelligence.feature.conversations.roleName
import com.astrolaabh.intelligence.navigation.*

private val FLAGS = linkedMapOf(
    "unclear" to "Unclear", "unclear_text" to "Unclear text", "low_confidence" to "Not read with certainty", "check_numbers" to "Check the numbers", "no_text" to "No text found", "speaker_unknown" to "Speaker not known", "speaker_uncertain" to "Speaker not certain", "overlapping_speech" to "People spoke at once",
    "order_uncertain" to "Order not certain", "out_of_order" to "Out of order", "no_timestamp" to "Time not visible", "timestamp_unreadable" to "Time not readable", "deleted" to "Deleted by the sender", "media_not_included" to "Picture or file, not included",
    "cut_off_top" to "Cut off at the top", "cut_off_bottom" to "Cut off at the bottom", "edited_in_whatsapp" to "Edited in WhatsApp", "emoji_not_read" to "Emoji not read", "empty" to "Empty message",
)
private val ROLES = listOf("team" to "Team", "customer" to "Customer", "unknown" to "Not sure")


/** The text as it was read, next to the original. People correct it here before anything is scored. */
@Composable
fun ReviewScreen(id: String, ref: String?) {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val api = LocalParts.current.api
    val details = one("conversation-$id", { c -> c.job != null }) { it.conversation(id) }
    val model = one("messages-$id") { it.messages(id) }
    val act = doing()
    val list = rememberLazyListState()
    var view by rememberSaveable { mutableStateOf("all") }
    var search by rememberSaveable { mutableStateOf<String?>(null) }
    var editing by rememberSaveable { mutableStateOf<String?>(null) }
    var original by remember { mutableStateOf<Int?>(null) }
    var unknown by remember { mutableStateOf<String?>(null) }
    val c = details.value
    val may = me.can("conversations.edit") && c?.job == null
    val all = model.value?.items.orEmpty()
    val shown = all.filter { m ->
        when (view) { "unclear" -> m.unclear; "speakers" -> m.speakerUnsure && !m.removed; "removed" -> m.removed; else -> true } && (search.isNullOrBlank() || m.text.contains(search!!.trim(), ignoreCase = true) || m.speaker?.contains(search!!.trim(), ignoreCase = true) == true)
    }
    val audio = c?.audio
    val player = if (audio != null) playback(audio) else null
    val ready = c != null || details.problem != null // messages and details are shown together, so that nothing moves when one of them comes later
    val warnings = model.value?.notes.orEmpty().filter { it.severity != "info" }
    val everything = view == "all" && search == null
    val who = everything && may && c != null
    /** The rows above “Who is who”, in the order below: the top of the page, player, problem, search, views, warnings. */
    val above = listOf(true, player != null, model.problem != null, search != null, true, everything && warnings.isNotEmpty()).count { it }
    LaunchedEffect(ref, ready && all.isNotEmpty()) { if (ref != null && ready) all.indexOfFirst { it.ref == ref }.takeIf { it >= 0 }?.let { list.scrollToItem(above + (if (who) 1 else 0) + it) } }

    /** Counts how often the analysis was refused because nobody from AstroLaabh is known. Each time the page moves to the place where a person can say it. */
    var nobody by remember { mutableIntStateOf(0) }
    LaunchedEffect(nobody) { if (nobody > 0) list.animateScrollToItem(above) }

    fun start(accept: Boolean) = act.run("Analysis started", failed = { e ->
        when {
            e.code != "speakers_unconfirmed" -> false
            e.details != null -> { unknown = e.message; true }
            else -> { view = "all"; search = null; nobody++; false }
        }
    }) {
        api.analyse(id, accept)
        nav.back()
    }

    Page(if (c == null) "Messages" else if (c.status == "needs_review") "Check the text" else if (c.isCall) "Transcript" else "Messages", nav.back, list, model.busy && model.value != null, model::reload, actions = {
        if (c?.media?.any { it.mime.startsWith("image/") || it.mime == "application/pdf" } == true) IconAction(Icons.Image, "Show the original") { original = 0 }
        IconAction(Icons.Search, "Search") { search = if (search == null) "" else null }
    }, bottom = if (c != null && c.job == null && all.isNotEmpty() && (c.status == "needs_review" || c.changedSinceAnalysis) && (me.can("conversations.analyse") || me.can("conversations.upload"))) ({
        Primary(if (c.status == "needs_review") "Start the analysis" else "Analyse again", busy = act.busy) { start(false) }
    }) else null) {
        if (!ready) return@Page item(key = "waiting") { Waiting("Opening the messages") }
        if (audio != null && player != null) item(key = "player") { Strip { Player(audio, playback = player) } }
        loaded(model, "Opening the messages") { value ->
            if (search != null) item(key = "search") { Field("Search in this conversation", search!!, { search = it }, Modifier.padding(horizontal = 20.dp), help = if (search!!.isBlank()) null else count(shown.size, "match", "matches")) }
            item(key = "views") {
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp), Arrangement.spacedBy(8.dp)) {
                    val unclear = all.count { it.unclear }
                    val speakers = all.count { it.speakerUnsure && !it.removed }
                    val removed = all.count { it.removed }
                    Pick("All ${all.size}", view == "all") { view = "all" }
                    if (unclear > 0 || view == "unclear") Pick("Unclear $unclear", view == "unclear") { view = "unclear" }
                    if (speakers > 0 || view == "speakers") Pick("Speaker not certain $speakers", view == "speakers") { view = "speakers" }
                    if (removed > 0 || view == "removed") Pick("Removed $removed", view == "removed") { view = "removed" }
                }
            }
            if (everything) {
                if (warnings.isNotEmpty()) item(key = "notes") { Column(Modifier.padding(horizontal = 12.dp), Arrangement.spacedBy(6.dp)) { warnings.forEach { Notice(it.message, if (it.severity == "high") Tone.Bad else Tone.Warn) } } }
                if (who) item(key = "who") { WhoIsWho(c, value) }
            }
            if (shown.isEmpty()) item { Empty(if (view == "unclear") "Nothing unclear" else "Nothing found", icon = Icons.Done) }
            itemsIndexed(shown, key = { _, m -> m.id }) { _, m ->
                Box(Modifier.padding(horizontal = 14.dp)) {
                    Bubble(m, strong = m.ref == ref || (player != null && player.playing && m.startMs != null && player.at in m.startMs..(m.endMs ?: m.startMs)), onClick = { editing = m.id }) {
                        val flags = m.flags.mapNotNull { FLAGS[it] }.distinct()
                        if (flags.isNotEmpty() || m.edited || m.removed || m.flags.contains("added_by_reviewer")) Tags {
                            flags.forEach { Tag(it, Tone.Warn) }
                            if (m.removed) Tag("Left out", Tone.Bad, icon = Icons.Close)
                            if (m.flags.contains("added_by_reviewer")) Tag("Added by a person", icon = Icons.Person) else if (m.edited) Tag("Checked by a person", Tone.Good)
                        }
                    }
                }
            }
            if (value.unplaced.isNotEmpty() && view == "all") item(key = "unplaced") {
                Strip(title = "Text without a place", note = "Read from the pictures, but it could not be matched to a message. Add it by hand if it matters.") { value.unplaced.forEach { Detail("Screenshot ${it.screenshot}", it.text) } }
            }
        }
    }

    val m = all.firstOrNull { it.id == editing }
    if (m != null && c != null) MessageSheet(c, m, all, may, { editing = null }, player?.let { p -> { p.play(((m.startMs ?: 0) - 300).coerceAtLeast(0), m.endMs?.plus(300)) } }, if (m.image != null) ({ original = m.image }) else null)
    original?.let { OriginalViewer(c?.media.orEmpty(), it) { original = null } }
    unknown?.let { message ->
        Sheet("Some speakers are not known", { unknown = null }) {
            Body(message)
            Note("Messages without a speaker are read for context, but never used as evidence for or against anyone.")
            Primary("Analyse without them", busy = act.busy) { unknown = null; start(true) }
            Secondary("Set the speakers first") { unknown = null; view = "speakers" }
        }
    }
}

/** Confirms who belongs to AstroLaabh. The app suggests, a person decides. */
@Composable
private fun WhoIsWho(c: Conversation, value: Messages) {
    val api = LocalParts.current.api
    val act = doing()
    val pictures = c.channel == "whatsapp_screenshot"
    val speakers = value.items.filter { !it.removed && it.role != "system" && !it.speaker.isNullOrBlank() }.groupBy { it.speaker!! }
    val chosen = remember(c.id, speakers.keys) { mutableStateMapOf<String, String>() }
    var right by rememberSaveable { mutableStateOf<String?>(null) }
    var staffId by rememberSaveable { mutableStateOf<String?>(null) }
    var staffName by rememberSaveable { mutableStateOf<String?>(null) }
    var customer by rememberSaveable { mutableStateOf(c.customer.orEmpty()) }
    var picking by remember { mutableStateOf(false) }
    var open by rememberSaveable { mutableStateOf(c.status == "needs_review") }
    val staff = one("details-staff-${c.demo}") { it.staff(null, c.demo) }
    if (!open) return Strip { Entry("Who is who", detail = listed(c.staff?.name, c.customer), icon = Icons.People) { open = true } }
    Strip(title = "Who is who", note = "Nothing is assumed from a name or a voice until you confirm it.") {
        if (pictures) Choice(listOf("team" to "AstroLaabh", "customer" to "The customer"), right, label = "Who wrote the messages on the right?", help = "That is the person whose phone the screenshots come from.") { right = it }
        else speakers.forEach { (name, lines) ->
            val suggestion = value.suggestions[name]
            val now = lines.map { it.role }.distinct().singleOrNull()
            Choice(ROLES, chosen[name] ?: now ?: suggestion?.role, label = "$name, ${count(lines.size, "message")}", help = suggestion?.takeIf { it.role != "unknown" }?.let { "Suggested: ${roleName(it.role)}, ${(it.confidence * 100).toInt()}% sure. ${it.why}" }) { role -> role?.let { chosen[name] = it } }
        }
        Selector("Team member", staffName ?: c.staff?.takeIf { it.id != null }?.name, placeholder = "Not known", help = if (c.staff?.attribution == "suggested" && staffId == null) "Suggested from the name. Choose it to confirm." else null) { picking = true }
        Field("Customer (optional)", customer, { customer = it.take(120) })
        Secondary("Confirm speakers", enabled = !act.busy && (if (pictures) right != null || value.items.any { it.role == "team" } else true)) {
            val roles = if (pictures) null else speakers.map { (name, lines) -> mapOf("speaker" to name, "role" to (chosen[name] ?: lines.map { it.role }.distinct().singleOrNull() ?: value.suggestions[name]?.role ?: "unknown")) }
            act.run("Speakers confirmed") {
                api.speakers(c.id, body("assignments" to roles, "phone_owner" to right, "staff_id" to (staffId ?: c.staff?.id), "customer_label" to customer.trim().ifEmpty { null }))
                open = false
            }
        }
    }
    if (picking) PickSheet("Team member", staff.value?.items.orEmpty(), { it.name }, { picking = false }, { listed(it.kind.capital(), it.team) }) { staffId = it?.id; staffName = it?.name; picking = false }
}

@Composable
private fun MessageSheet(c: Conversation, m: Message, all: List<Message>, may: Boolean, close: () -> Unit, listen: (() -> Unit)?, look: (() -> Unit)?) {
    val api = LocalParts.current.api
    val act = doing()
    var text by rememberSaveable(m.id) { mutableStateOf(m.text) }
    var role by rememberSaveable(m.id) { mutableStateOf(m.role) }
    var adding by rememberSaveable(m.id) { mutableStateOf(false) }
    var new by rememberSaveable(m.id) { mutableStateOf("") }
    var newRole by rememberSaveable(m.id) { mutableStateOf("customer") }
    fun send(done: String, vararg content: Pair<String, Any?>) = act.run(done) { api.correct(c.id, body(*content)); close() }
    val at = all.indexOfFirst { it.id == m.id }
    fun move(by: Int) {
        val ids = all.map { it.id }.toMutableList()
        ids.add((at + by).coerceIn(0, ids.lastIndex), ids.removeAt(at))
        send("Moved", "order" to ids)
    }
    Sheet(if (adding) "Add a message after ${m.ref}" else "Message ${m.ref}", close) {
        if (adding) {
            Field("Text", new, { new = it.take(8000) }, lines = 3)
            Choice(ROLES, newRole, label = "Written or said by") { newRole = it }
            Primary("Add message", enabled = new.isNotBlank(), busy = act.busy) { send("Message added", "add" to listOf(mapOf("after_id" to m.id, "role" to newRole, "text" to new.trim()))) }
            return@Sheet
        }
        val flags = m.flags.mapNotNull { FLAGS[it] }
        if (flags.isNotEmpty()) Notice(flags.joinToString(". ") + ".", Tone.Warn)
        if (listen != null && m.startMs != null) Secondary("Listen to this passage", icon = Icons.Play, onClick = listen)
        if (look != null) Secondary("Compare with the screenshot", icon = Icons.Image, onClick = look)
        if (m.role == "system") { Body(m.text); Note("A notice from WhatsApp. It is not analysed."); return@Sheet }
        Field("Text", text, { text = it.take(8000) }, lines = 3, enabled = may && !m.removed)
        m.originalText?.takeIf { it.isNotBlank() }?.let { Note("First read as: $it") }
        if (may && !m.removed) {
            Choice(ROLES, role, label = "Written or said by") { role = it }
            val changed = text.trim() != m.text || role != m.role
            val doubt = m.unclear
            if (changed) Primary("Save correction", enabled = text.isNotBlank(), busy = act.busy) { send("Correction saved", "change" to listOf(mapOf("id" to m.id, "text" to text.trim(), "role" to role))) }
            else if (doubt) Primary("The text is right", busy = act.busy, icon = Icons.Check) { send("Marked as right", "change" to listOf(mapOf("id" to m.id, "checked" to true))) }
            Column {
                Entry("Add a missing message after this one", icon = Icons.Plus, arrow = false) { adding = true }
                if (at > 0) Entry("Move up", icon = Icons.Up, arrow = false) { move(-1) }
                if (at in 0 until all.lastIndex) Entry("Move down", icon = Icons.Down, arrow = false) { move(1) }
                Entry("Leave out of the analysis", detail = "It stays visible and can be brought back", icon = Icons.Close, arrow = false) { send("Left out", "remove" to listOf(m.id)) }
            }
        }
        if (may && m.removed) Primary("Bring back", busy = act.busy, icon = Icons.Undo) { send("Brought back", "restore" to listOf(m.id)) }
    }
}
