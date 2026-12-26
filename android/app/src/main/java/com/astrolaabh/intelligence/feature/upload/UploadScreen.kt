package com.astrolaabh.intelligence.feature.upload

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import com.astrolaabh.intelligence.Incoming
import com.astrolaabh.intelligence.core.net.Limits
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.core.work.Pending
import com.astrolaabh.intelligence.core.work.Picked
import com.astrolaabh.intelligence.feature.actions.DateField
import com.astrolaabh.intelligence.navigation.*
import kotlinx.coroutines.flow.MutableStateFlow

val TYPES = listOf("sales" to "Sales", "support" to "Support", "consultation" to "Consultation")
private val PICTURES = setOf("png", "jpg", "jpeg", "webp", "pdf")
private val TEXTS = setOf("txt", "zip")
private val SOUND = setOf("3gp", "aac", "amr", "avi", "flac", "m4a", "mkv", "mov", "mp3", "mp4", "ogg", "opus", "wav", "webm")

/** Keeps the chosen files when the phone is turned. */
private val PICKED = listSaver<List<Picked>, String>({ files -> files.flatMap { listOf(it.uri.toString(), it.name, it.size.toString()) } }, { kept -> kept.chunked(3).map { (uri, name, size) -> Picked(uri.toUri(), name, size.toLong()) } })

private val Picked.ending get() = name.substringAfterLast('.', "").lowercase()

/** What kind of upload a set of shared files is. A chat export wins over the photos that WhatsApp sends along. */
fun kindOf(names: List<String>): String? {
    val endings = names.map { it.substringAfterLast('.', "").lowercase() }
    return when {
        endings.any { it in TEXTS } -> "export"
        endings.isNotEmpty() && endings.all { it in PICTURES } -> "screenshots"
        endings.any { it in SOUND } -> "recording"
        endings.any { it in setOf("vtt", "srt", "docx") } -> "transcript"
        else -> null
    }
}

/** Collects the files and what is known about them. Everything that is not known can be left open. */
@Composable
fun UploadScreen(place: String, shared: MutableStateFlow<Incoming?>) {
    val nav = LocalNavigator.current
    val parts = LocalParts.current
    val act = doing()
    val saved by parts.store.values.collectAsState()
    val limits = one("limits") { it.limits() }.value ?: Limits()
    var kind by rememberSaveable { mutableStateOf(place) }
    var picked by rememberSaveable(stateSaver = PICKED) { mutableStateOf<List<Picked>>(emptyList()) }
    var left by remember { mutableIntStateOf(0) }
    var text by rememberSaveable { mutableStateOf("") }
    var type by rememberSaveable { mutableStateOf(if (place == "recording" || place == "transcript") "consultation" else "sales") }
    var title by rememberSaveable { mutableStateOf("") }
    var staffId by rememberSaveable { mutableStateOf<String?>(null) }
    var staffName by rememberSaveable { mutableStateOf<String?>(null) }
    var customer by rememberSaveable { mutableStateOf("") }
    var on by rememberSaveable { mutableStateOf<String?>(null) }
    var owner by rememberSaveable { mutableStateOf("unknown") }
    var speakers by rememberSaveable { mutableIntStateOf(2) }
    var model by rememberSaveable { mutableStateOf<String?>(null) }
    var meet by rememberSaveable { mutableStateOf(false) }
    var consent by rememberSaveable { mutableStateOf(false) }
    var consentNote by rememberSaveable { mutableStateOf("") }
    var choosing by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        val incoming = shared.value ?: return@LaunchedEffect
        shared.value = null
        if (place != "shared") return@LaunchedEffect
        val files = incoming.files.map(parts.uploads::describe)
        kind = if (files.isEmpty()) "export" else kindOf(files.map { it.name }) ?: "unknown"
        picked = when (kind) { "export" -> files.filter { it.ending in TEXTS }.take(1); "screenshots" -> files.take(limits.whatsapp.maxImages); "recording" -> files.filter { it.ending in SOUND }.take(1); "transcript" -> files.take(1); else -> emptyList() }
        left = files.size - picked.size
        text = incoming.text.orEmpty()
        if (kind == "recording" || kind == "transcript") type = "consultation"
    }

    val pictures = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(limits.whatsapp.maxImages.coerceAtLeast(2))) { found -> if (found.isNotEmpty()) picked = (picked + found.map(parts.uploads::describe)).distinctBy { it.uri }.take(limits.whatsapp.maxImages) }
    val pages = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { found -> if (found.isNotEmpty()) picked = (picked + found.map(parts.uploads::describe)).distinctBy { it.uri }.take(limits.whatsapp.maxImages) }
    val file = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { found -> if (found != null) { picked = listOf(parts.uploads.describe(found)); text = "" } }

    val source = when (kind) { "recording" -> "recording"; "transcript" -> "transcript"; else -> "whatsapp" }
    val formats = when (kind) { "recording" -> limits.recording.formats; "transcript" -> limits.transcript.formats; "export" -> listOf("TXT", "ZIP"); else -> limits.whatsapp.formats.filterNot { it == "TXT" || it == "ZIP" } }
    val largest = when (kind) { "recording" -> limits.recording.maxMb; "transcript" -> limits.transcript.maxMb; "export" -> limits.whatsapp.maxTextMb; else -> limits.whatsapp.maxImageMb }
    val problem = picked.firstNotNullOfOrNull { p ->
        val most = if (kind == "screenshots" && p.ending == "pdf") limits.whatsapp.maxPdfMb else largest
        when {
            formats.isNotEmpty() && p.ending.uppercase() !in formats -> "“${p.name}” has a format that is not supported here."
            most > 0 && p.size > most * 1024L * 1024L -> "“${p.name}” is larger than $most MB."
            else -> null
        }
    }
    val needsConsent = source != "whatsapp"
    val ready = (picked.isNotEmpty() || text.isNotBlank()) && problem == null && (!needsConsent || consent)

    fun send() {
        val name = title.trim().ifEmpty { picked.firstOrNull()?.name ?: "Pasted chat" }
        val request = body(
            "source" to source, "type" to type, "title" to title.trim().ifEmpty { null }, "staff_id" to staffId, "customer_label" to customer.trim().ifEmpty { null }, "occurred_at" to on, "phone_owner" to owner.takeIf { kind == "screenshots" }, "speakers" to speakers.takeIf { source == "recording" && it > 0 },
            "speech_model" to model.takeIf { source == "recording" }, "google_meet" to true.takeIf { meet && needsConsent }, "consent_confirmed" to true.takeIf { consent && needsConsent }, "consent_note" to consentNote.trim().takeIf { needsConsent && it.isNotEmpty() }, "is_demo" to true.takeIf { saved.demo },
        )
        act.run(failed = null) {
            if (picked.isEmpty()) nav.replace(ConversationPlace(parts.api.create(kotlinx.serialization.json.JsonObject(request + body("pasted_text" to text))).conversation.id))
            else nav.replace(SendingPlace(parts.uploads.start(name, Pending.CONVERSATION, request, picked)))
        }
    }

    Page(when (kind) { "screenshots" -> "Add screenshots"; "export" -> "Add an exported chat"; "recording" -> "Add a recording"; "transcript" -> "Add a transcript"; else -> "Add" }, nav.back, bottom = if (kind == "unknown" || kind == "shared") null else ({
        Primary(if (picked.isEmpty() && text.isNotBlank()) "Read this text" else "Upload", enabled = ready, busy = act.busy) { send() }
        if (needsConsent && !consent && picked.isNotEmpty()) Note("Confirm the consent below the details to continue.")
        else if (saved.demo) Note("This will be added to the sample data, not to the real conversations.")
    })) {
        if (kind == "unknown" || kind == "shared") {
            item { if (kind == "shared") Waiting("Opening the shared files") else Empty("These files are not supported", "Share a chat export, screenshots, a recording or a transcript.", Icons.Alert, "Choose what to add" to { nav.replace(AddPlace) }) }
            return@Page
        }
        item(key = "files") {
            Strip(title = when (kind) { "screenshots" -> "Screenshots"; "export" -> "Chat file"; "recording" -> "Recording"; else -> "Transcript file" }, note = listOfNotNull(
                formats.joinToString(", ").ifEmpty { null }, if (largest <= 0) null else if (kind == "recording" && limits.recording.maxMinutes > 0) "up to $largest MB and ${limits.recording.maxMinutes} minutes" else "up to $largest MB",
            ).joinToString(", ").ifEmpty { null }?.let { "$it." }) {
                picked.forEachIndexed { n, p -> Chosen(p, if (kind == "screenshots" && picked.size > 1) n + 1 else null) { picked = picked - p } }
                if (left > 0) Note(if (kind == "export") "Only the text of the chat is used. ${count(left, "other shared file")} will not be uploaded." else "${count(left, "shared file")} will not be uploaded.")
                problem?.let { Notice(it, Tone.Bad) }
                when (kind) {
                    "screenshots" -> {
                        if (picked.size > 1) Note("Oldest messages first. Remove and add a picture again to move it to the end. The order is checked against the visible times.")
                        if (picked.size < limits.whatsapp.maxImages) {
                            Secondary(if (picked.isEmpty()) "Choose from photos" else "Add more photos", icon = Icons.Image) { pictures.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }
                            Quiet("Choose pictures or a PDF from files") { pages.launch(arrayOf("image/png", "image/jpeg", "image/webp", "application/pdf")) }
                        }
                    }
                    "export" -> {
                        if (picked.isEmpty()) Note("In WhatsApp, open the chat, then More, Export chat, Without media. You can also share it straight to this app.")
                        if (picked.isEmpty() && text.isBlank()) Secondary("Choose the file", icon = Icons.Document) { file.launch(arrayOf("text/plain", "application/zip", "application/octet-stream")) }
                        if (picked.isEmpty()) Field("Or paste the chat", text, { text = it.take(400_000) }, lines = 4, placeholder = "12/03/26, 10:15 am - Priya: Namaste")
                    }
                    "recording" -> if (picked.isEmpty()) Secondary("Choose the recording", icon = Icons.Mic) { file.launch(arrayOf("audio/*", "video/*", "application/ogg", "application/octet-stream")) }
                    else -> if (picked.isEmpty()) Secondary("Choose the transcript", icon = Icons.Document) { file.launch(arrayOf("text/*", "application/x-subrip", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/octet-stream")) }
                }
            }
        }
        item(key = "about") {
            Strip(title = "About the conversation") {
                Choice(TYPES, type, label = "Type", help = if (type == "consultation") "Scored with the consultation rubric, with a customer summary." else null) { type = it }
                if (kind == "screenshots") Choice(listOf("team" to "The team's phone", "customer" to "The customer's phone", "unknown" to "Not sure"), owner, label = "Whose phone are the screenshots from?", help = "Messages on the right belong to this person. You can decide it later.") { owner = it }
                if (kind == "recording") Choice(listOf(1 to "1", 2 to "2", 3 to "3", 4 to "4", 0 to "Not sure"), speakers, label = "How many people speak?", help = "The right number makes it easier to tell voices apart.") { speakers = it }
                if (needsConsent) Toggle("This was a Google Meet call", meet) { meet = it }
                Selector("Team member (optional)", staffName, placeholder = "Not known", help = "Leave it open if you are not sure. Nobody is assumed.") { choosing = true }
                Field("Customer (optional)", customer, { customer = it.take(120) }, help = "A first name or an order number is enough.")
                DateField("Date (optional)", on, hour = 12) { on = it }
                Field("Title (optional)", title, { title = it.take(200) })
                if (kind == "recording" && limits.speechModels.size > 1) Choice(listOf<Pair<String?, String>>(null to "Standard") + limits.speechModels.map { it.id to MODEL_NAMES.getOrDefault(it.id, it.label) }, model, label = "Speech recognition", help = MODEL_HELP[model]) { model = it }
            }
        }
        if (needsConsent) item(key = "consent") {
            Strip(title = "Consent") {
                Tick("Everyone in this ${if (kind == "recording") "recording" else "call"} agreed to being recorded and to this analysis", consent, help = "Without this agreement it must not be uploaded.") { consent = it }
                Field("How was consent given? (optional)", consentNote, { consentNote = it.take(300) }, placeholder = "Announced at the start of the call")
            }
        }
    }
    if (choosing) StaffSheet(type, { choosing = false }) { id, name -> staffId = id; staffName = name; choosing = false }
}

private val MODEL_NAMES = mapOf("hinglish-apex" to "Most accurate", "hinglish-swift" to "Fast", "whisper-small" to "Hindi script")
private val MODEL_HELP = mapOf(
    null to "Chosen by the server to suit its memory.", "hinglish-apex" to "Best for Hindi and Hinglish. Takes about three times as long and needs a server with more memory.", "hinglish-swift" to "A small model for Hindi, Hinglish and English.", "whisper-small" to "Writes Hindi in Devanagari. Less accurate for mixed speech.",
)

@Composable
fun StaffSheet(type: String, close: () -> Unit, pick: (String?, String?) -> Unit) {
    val saved by LocalParts.current.store.values.collectAsState()
    val staff = one("upload-staff-${saved.demo}") { it.staff(null, saved.demo) }
    val rows = staff.value?.items.orEmpty().sortedBy { (it.kind == "astrologer") != (type == "consultation") }
    PickSheet("Team member", staff, rows, { it.name }, close, { listed(it.kind.capital(), it.team) }, none = "Not known") { pick(it?.id, it?.name) }
}

@Composable
private fun Chosen(p: Picked, number: Int?, remove: () -> Unit) = Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
    if (number != null) Text("$number", color = Astro.colors.muted, style = Type.strong) else Icon(Icons.Document, null, tint = Astro.colors.teal)
    Column(Modifier.weight(1f)) {
        Text(p.name, color = Astro.colors.ink, style = Type.body, maxLines = titleLines(), overflow = TextOverflow.Ellipsis)
        if (p.size >= 0) Note(size(p.size))
    }
    IconAction(Icons.Close, "Remove ${p.name}", remove)
}
