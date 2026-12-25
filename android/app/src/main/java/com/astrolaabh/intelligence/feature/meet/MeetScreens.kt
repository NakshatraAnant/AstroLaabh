package com.astrolaabh.intelligence.feature.meet

import android.content.Intent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import com.astrolaabh.intelligence.core.net.Conference
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.upload.StaffSheet
import com.astrolaabh.intelligence.feature.upload.TYPES
import com.astrolaabh.intelligence.navigation.*

/** The ways a Google Meet consultation can reach the app, with an honest state for each. */
@Composable
fun MeetScreen() {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val context = LocalContext.current
    val api = LocalParts.current.api
    val saved by LocalParts.current.store.values.collectAsState()
    val act = doing()
    val list = rememberLazyListState()
    var leaving by rememberSaveable { mutableStateOf(false) }
    val model = one("meet") { it.meet() }
    val sessions = many("meet-sessions-${saved.demo}", { it.id }) { a, offset -> a.meetSessions(saved.demo, offset) }
    val connected = model.value?.connected == true
    val meetings = if (connected) one("conferences") { it.conferences() } else null
    LoadMore(list, sessions)
    Page("Google Meet consultations", nav.back, list, model.busy && model.value != null, { model.reload(); sessions.reload(); meetings?.reload() }) {
        loaded(model) { m ->
            item(key = "add") {
                Strip(title = "Add a meeting") {
                    Body("Record the meeting in Google Meet, then add the recording or its transcript here.")
                    if (me.can("conversations.upload")) { Secondary("Add a recording", icon = Icons.Video) { nav.open(UploadPlace("recording")) }; Secondary("Add a transcript", icon = Icons.Document) { nav.open(UploadPlace("transcript")) } }
                }
            }
            if (m.configured) item(key = "account") {
                Strip(title = "AstroLaabh's Google account") {
                    if (m.connected) { Notice("Connected since ${date(m.connectedAt)}. The app may only read finished meetings and their recordings.", Tone.Good); if (m.canConnect) Quiet("Disconnect", danger = true) { leaving = true } }
                    else {
                        Body("Not connected. Finished meetings can be imported after someone with access signs in to Google.")
                        if (m.canConnect) Primary("Connect Google account", busy = act.busy) {
                            act.run {
                                val address = api.connectMeet().url.toUri()
                                if (address.scheme != "https" || address.host != "accounts.google.com") throw Failure("unexpected_address", "The server sent an unexpected sign-in address, so it was not opened.")
                                context.startActivity(Intent(Intent.ACTION_VIEW, address).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                            }
                        }
                    }
                }
            }
            if (meetings != null) meetings.value?.let { found ->
                item(key = "meetings") {
                    Strip(title = "Finished meetings, last 30 days", spacing = 0.dp) {
                        if (found.items.isEmpty()) Note("Google lists no finished meetings for this account.")
                        found.items.forEachIndexed { n, c -> if (n > 0) Line(); MeetingLine(c, nav.open) }
                    }
                }
            } ?: meetings.problem?.let { p -> item(key = "meetings-problem") { Strip { Notice(p.message, Tone.Warn, action = "Try again" to meetings::reload) } } }
            item(key = "routes") {
                Strip(title = "What works", spacing = 10.dp) {
                    m.routes.forEach { r -> Notice(r.note, if (r.available) Tone.Good else Tone.Plain, title = r.title) }
                }
            }
        }
        loaded(sessions) { rows ->
            item(key = "sessions-title") { Strip(title = "Meetings in the app") { if (rows.isEmpty()) Note("None yet.") } }
            items(rows, key = { it.id }) { s ->
                s.conversation?.let { c -> Strip(spacing = 0.dp) { Entry(c.title, detail = listed(s.routeLabel, c.staff?.name, day(c.occurredAt ?: s.createdAt)), icon = Icons.Video) { nav.open(ConversationPlace(c.id)) } } }
            }
        }
    }
    if (leaving) Sheet("Disconnect the Google account?", { leaving = false }) {
        Body("New meetings can no longer be imported. Meetings that are already in the app stay.")
        Secondary("Disconnect", danger = true) { leaving = false; act.run("Disconnected") { api.disconnectMeet() } }
    }
}

@Composable
private fun MeetingLine(c: Conference, open: (Place) -> Unit) = Column(Modifier.padding(vertical = 6.dp), Arrangement.spacedBy(4.dp)) {
    val can = c.hasRecording || c.hasTranscript
    Entry(dateTime(c.startedAt).ifEmpty { "Meeting" }, detail = when { c.imported -> "Already in the app"; !can -> "No recording or transcript was made"; else -> listed("Recording".takeIf { c.hasRecording }, "transcript".takeIf { c.hasTranscript }).capital() }, icon = Icons.Video, arrow = c.imported || can) {
        val earlier = c.conversationId
        if (earlier != null) open(ConversationPlace(earlier)) else if (can) open(MeetImportPlace(c.record, c.startedAt, c.hasRecording, c.hasTranscript))
    }
}

@Composable
fun MeetImportScreen(place: MeetImportPlace) {
    val nav = LocalNavigator.current
    val api = LocalParts.current.api
    val act = doing()
    var use by rememberSaveable { mutableStateOf(if (place.recording) "recording" else "transcript") }
    var type by rememberSaveable { mutableStateOf("consultation") }
    var title by rememberSaveable { mutableStateOf("") }
    var customer by rememberSaveable { mutableStateOf("") }
    var staffId by rememberSaveable { mutableStateOf<String?>(null) }
    var staffName by rememberSaveable { mutableStateOf<String?>(null) }
    var consent by rememberSaveable { mutableStateOf(false) }
    var note by rememberSaveable { mutableStateOf("") }
    var choosing by remember { mutableStateOf(false) }
    Page("Import meeting", nav.back, bottom = {
        Primary("Import", enabled = consent, busy = act.busy) {
            act.run("Import started") {
                val made = api.importMeeting(body("conference_record" to place.record, "use" to use, "type" to type, "title" to title.trim().ifEmpty { null }, "staff_id" to staffId, "customer_label" to customer.trim().ifEmpty { null }, "speakers" to 2, "consent_confirmed" to consent, "consent_note" to note.trim().ifEmpty { null }))
                nav.replace(ConversationPlace(made.conversation.id))
            }
        }
    }) {
        item {
            Strip(title = dateTime(place.startedAt).ifEmpty { "Google Meet" }) {
                if (place.recording && place.transcript) Choice(listOf("recording" to "The recording", "transcript" to "Google's transcript"), use, label = "Use", help = if (use == "transcript") "Faster, with the names of the speakers. There is no sound to check against." else "The server writes its own transcript, and you can listen to every passage.") { use = it }
                Choice(TYPES, type, label = "Type") { type = it }
                Selector("Astrologer or team member (optional)", staffName, placeholder = "Not known") { choosing = true }
                Field("Customer (optional)", customer, { customer = it.take(120) })
                Field("Title (optional)", title, { title = it.take(200) })
            }
        }
        item { Strip(title = "Consent") { Tick("Everyone in this meeting agreed to being recorded and to this analysis", consent) { consent = it }; Field("How was consent given? (optional)", note, { note = it.take(300) }) } }
    }
    if (choosing) StaffSheet(type, { choosing = false }) { id, name -> staffId = id; staffName = name; choosing = false }
}
