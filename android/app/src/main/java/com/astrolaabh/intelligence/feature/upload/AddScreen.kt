package com.astrolaabh.intelligence.feature.upload

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.core.work.Pending
import com.astrolaabh.intelligence.navigation.*

/** What can be added, and what is still being sent. */
@Composable
fun AddScreen() {
    val open = LocalNavigator.current.open
    val me = LocalMe.current
    val pending by LocalParts.current.uploads.all.collectAsState()
    Page("Add") {
        if (!me.can("conversations.upload")) {
            item { Empty("Your role cannot add conversations", "Ask an administrator if you need this.", Icons.Lock) }
            return@Page
        }
        val waiting = pending.filter { it.status != Pending.DONE }
        if (waiting.isNotEmpty()) item(key = "pending") { Strip(title = "Being sent") { waiting.forEach { SendingLine(it) } } }
        item(key = "whatsapp") {
            Strip(title = "WhatsApp conversation", spacing = 4.dp) {
                Entry("Screenshots", detail = "Pictures or a PDF of the chat", icon = Icons.Image) { open(UploadPlace("screenshots")) }
                Line()
                Entry("Exported chat", detail = "The file WhatsApp creates with “Export chat”, or pasted text", icon = Icons.Chats) { open(UploadPlace("export")) }
            }
        }
        item(key = "calls") {
            Strip(title = "Call or consultation", spacing = 4.dp) {
                Entry("Recording", detail = "Audio or video of a sales call, support call or consultation", icon = Icons.Mic) { open(UploadPlace("recording")) }
                Line()
                Entry("Transcript", detail = "The written text of a call", icon = Icons.Document) { open(UploadPlace("transcript")) }
                Line()
                Entry("Google Meet", detail = "Meetings recorded by AstroLaabh's Google account", icon = Icons.Video) { open(MeetPlace) }
            }
        }
        if (me.can("knowledge.upload")) item(key = "knowledge") {
            Strip(title = "Product knowledge", spacing = 4.dp) { Entry("Catalogue, guide or policy", detail = "Used as a reference after it is approved", icon = Icons.Book) { open(AddDocumentPlace()) } }
        }
        val done = pending.filter { it.status == Pending.DONE }.take(5)
        if (done.isNotEmpty()) item(key = "done") { Strip(title = "Sent from this phone", spacing = 4.dp) { done.forEach { SendingLine(it) } } }
    }
}

@Composable
private fun SendingLine(p: Pending) {
    val open = LocalNavigator.current.open
    Entry(p.title, detail = when (p.status) { Pending.DONE -> "Sent"; Pending.FAILED -> p.message; Pending.SENDING -> "Sending, ${(p.share * 100).toInt()}%"; else -> p.message ?: "Waiting for a connection" }, icon = when (p.status) { Pending.DONE -> Icons.Done; Pending.FAILED -> Icons.Alert; else -> Icons.Up }) {
        val place = p.result?.takeIf { p.status == Pending.DONE }?.let { if (p.target == Pending.DOCUMENT) DocumentPlace(it) else ConversationPlace(it) }
        open(place ?: SendingPlace(p.id))
    }
    if (p.open) Progress(p.share)
}

/** Follows one upload. Leaving this screen or the app does not stop it. */
@Composable
fun SendingScreen(id: String) {
    val nav = LocalNavigator.current
    val uploads = LocalParts.current.uploads
    val all by uploads.all.collectAsState()
    val p = all.firstOrNull { it.id == id }
    val document = p?.target == Pending.DOCUMENT
    fun place(result: String): Place = if (document) DocumentPlace(result) else ConversationPlace(result)
    Page("Sending", nav.back) {
        if (p == null) {
            item { Empty("This upload is no longer here", "It was finished or removed.", Icons.Done) }
            return@Page
        }
        item(key = "state") {
            Strip(title = p.title) {
                when (p.status) {
                    Pending.DONE -> {
                        Notice(if (document) "The document has arrived. The server reads it now, then it waits for approval." else "Everything has arrived. The server reads it now and you get a notification when it is ready to check.", Tone.Good)
                        p.result?.let { Primary(if (document) "Open the document" else "Open the conversation") { nav.replace(place(it)) } }
                    }
                    Pending.FAILED -> {
                        Notice(p.message ?: "The upload failed.", Tone.Bad)
                        val earlier = p.result
                        if (p.code == "duplicate_upload") {
                            if (earlier != null) Primary("Open the earlier one") { uploads.remove(id); nav.replace(place(earlier)) }
                            Secondary("Upload it again anyway") { uploads.retry(id, "allow_duplicate" to true) }
                        } else Primary("Try again", icon = Icons.Refresh) { uploads.retry(id) }
                        Quiet("Remove", danger = true, icon = Icons.Trash) { uploads.remove(id); nav.back() }
                    }
                    else -> {
                        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
                            Text("${(p.share * 100).toInt()}%", color = Astro.colors.ink, style = Type.title)
                            Note("${size(p.sent)} of ${size(p.total)}", Modifier.weight(1f))
                        }
                        Progress(p.share)
                        Note(if (p.status == Pending.WAITING) p.message ?: "Waiting for a connection. It goes on by itself." else "You can leave this screen or lock the phone. Sending goes on, and continues where it stopped if the connection breaks.")
                        Quiet("Cancel the upload", danger = true, icon = Icons.Close) { uploads.remove(id); nav.back() }
                    }
                }
            }
        }
        if (p.files.size > 1 || p.files.firstOrNull()?.name != p.title) item(key = "files") {
            Strip(title = count(p.files.size, "file")) { Column(verticalArrangement = Arrangement.spacedBy(6.dp)) { p.files.forEach { Detail(size(it.size), it.name, Modifier.padding(vertical = 0.dp)) } } }
        }
    }
}
