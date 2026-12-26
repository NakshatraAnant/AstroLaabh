package com.astrolaabh.intelligence.feature.knowledge

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.DocumentDetail
import com.astrolaabh.intelligence.core.net.KnowledgeDocument
import com.astrolaabh.intelligence.core.net.Limits
import com.astrolaabh.intelligence.core.net.Product
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.core.work.Pending
import com.astrolaabh.intelligence.core.work.Picked
import com.astrolaabh.intelligence.navigation.*
import java.util.Locale
import kotlinx.coroutines.delay
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive

val VERSION_STATUS = mapOf(
    "extracting" to ("Being read" to Tone.Plain), "in_review" to ("Waiting for approval" to Tone.Warn), "approved" to ("Approved" to Tone.Good), "rejected" to ("Rejected" to Tone.Bad), "superseded" to ("Replaced by a newer version" to Tone.Plain), "failed" to ("Could not be read" to Tone.Bad),
)

/** Approved references, the product list and the search. Only approved documents are used to check statements. */
@Composable
fun KnowledgeScreen() {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    var view by rememberSaveable { mutableStateOf("documents") }
    var text by rememberSaveable { mutableStateOf("") }
    var asked by rememberSaveable { mutableStateOf("") }
    var archived by rememberSaveable { mutableStateOf(false) }
    val list = rememberLazyListState()
    LaunchedEffect(text) { delay(350); asked = text.trim() }
    val documents = if (view == "documents") one("documents-$archived") { it.documents(archived) } else null
    val products = if (view == "products") many("products-$asked", { it.sku + it.name }) { api, offset -> api.products(asked, offset) } else null
    val found = if (view == "search" && asked.length > 1) one("knowledge-$asked") { it.search(asked) } else null
    if (products != null) LoadMore(list, products)
    Page("Knowledge base", nav.back, list, documents?.busy == true && documents.value != null, documents?.let { it::reload }, bottom = if (me.can("knowledge.upload") && view == "documents") ({ Primary("Add a document", icon = Icons.Plus) { nav.open(AddDocumentPlace()) } }) else null) {
        item(key = "views") { Views(listOf("documents" to "Documents", "products" to "Products", "search" to "Search"), view) { view = it; text = ""; asked = "" } }
        if (view != "documents") item(key = "field") { Field(if (view == "products") "Find a product" else "Search approved references", text, { text = it }, Modifier.padding(horizontal = 20.dp, vertical = 6.dp), placeholder = if (view == "products") "Pukhraj, SKU or name" else "Which finger for neelam") }
        if (documents != null) loaded(documents) { d ->
            if (d.waiting > 0) item(key = "to-approve") { Notice(count(d.waiting, "document") + " waiting for approval. Statements are not checked against them yet.", Tone.Warn, Modifier.padding(horizontal = 12.dp)) }
            if (d.items.isEmpty()) item { Empty(if (archived) "Nothing archived" else "No documents yet", "Add AstroLaabh's catalogue, wearing guide and policies, so that statements can be checked.", Icons.Book) }
            d.categories.forEach { category ->
                val rows = d.items.filter { it.category == category.key }
                if (rows.isNotEmpty()) item(key = category.key) { Strip(title = category.label, spacing = 0.dp) { rows.forEachIndexed { n, r -> if (n > 0) Line(); DocumentLine(r) { (r.latest ?: r.approved)?.let { nav.open(DocumentPlace(it.id)) } } } } }
            }
            item(key = "archived") { Quiet(if (archived) "Hide archived documents" else "Show archived documents", Modifier.padding(horizontal = 12.dp)) { archived = !archived } }
        }
        if (products != null) loaded(products) { rows ->
            if (rows.isEmpty()) item { Empty("No product found", "Only products from approved catalogues are listed.", Icons.Gem) }
            items(rows) { Column(Modifier.background(Astro.colors.surface).padding(horizontal = 20.dp, vertical = 12.dp)) { ProductBlock(it) } }
        }
        if (view == "search") {
            if (found == null) item { Empty("Ask in English, Hinglish or Hindi", "The search finds passages with the same meaning, not only the same words.", Icons.Search) } else loaded(found, "Searching") { d ->
                if (d.items.isEmpty()) item { Empty("No approved reference about this", if (d.searched == 0) "No document has been approved yet." else "${count(d.searched, "approved document")} searched.", Icons.Search) }
                items(d.items) { hit ->
                    Column(Modifier.fillMaxWidth().background(Astro.colors.surface).clickable(role = Role.Button) { nav.open(DocumentPlace(hit.versionId)) }.padding(horizontal = 20.dp, vertical = 14.dp), Arrangement.spacedBy(5.dp)) {
                        Text(hit.heading ?: hit.title, color = Astro.colors.ink, style = Type.strong)
                        Body(hit.text, style = Type.small)
                        Note(listed(hit.title, hit.location, if (hit.sample) "sample data" else null))
                    }
                }
            }
        }
    }
}

@Composable
private fun DocumentLine(d: KnowledgeDocument, open: () -> Unit) = Column(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = open).padding(vertical = 12.dp), Arrangement.spacedBy(5.dp)) {
    Text(d.title, color = Astro.colors.ink, style = Type.strong)
    val latest = d.latest
    Tags {
        if (d.approved != null) Tag("Version ${d.approved.version} approved", Tone.Good)
        if (latest != null && latest.id != d.approved?.id) VERSION_STATUS[latest.status]?.let { (text, tone) -> Tag("Version ${latest.version}: ${text.lowercase()}", tone) }
        if (d.sample) Tag("Sample data", Tone.Evidence, icon = Icons.Flask)
    }
    (d.approved ?: latest)?.stats?.let { s -> Note(listed(s.products.takeIf { it > 0 }?.let { count(it, "product") }, s.facts.takeIf { it > 0 }?.let { count(it, "fact") }, s.passages.takeIf { it > 0 }?.let { count(it, "passage") })) }
}

private fun plain(value: JsonElement): String = if (value is JsonNull) "" else (value as? JsonPrimitive)?.content ?: value.toString()

@Composable
fun ProductBlock(p: Product) = Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
    Text(p.name, color = Astro.colors.ink, style = Type.strong)
    Body(listed(p.price?.let { "₹" + "%,.0f".format(Locale.forLanguageTag("en-IN"), it) + p.unit?.let { u -> " per $u" }.orEmpty() }, p.availability))
    Note(listed(p.sku, p.gemstone, *p.attributes.entries.map { (key, value) -> "${key.replace('_', ' ')} ${plain(value)}" }.toTypedArray()))
    p.source?.let { Note("From: $it" + if (p.sample) " (sample data)" else "") }
}

/** One version of a document: what was read from it, problems, and the decision whether it may be used. */
@Composable
fun DocumentScreen(versionId: String) {
    val nav = LocalNavigator.current
    val me = LocalMe.current
    val api = LocalParts.current.api
    val act = doing()
    var view by rememberSaveable { mutableStateOf<String?>(null) }
    var sheet by rememberSaveable { mutableStateOf<String?>(null) }
    val model = one("document-$versionId", { d -> d.job?.active == true || d.status == "extracting" }) { it.document(versionId) }
    val d = model.value
    Page(d?.title ?: "Document", nav.back, refreshing = model.busy && d != null, refresh = model::reload, bottom = if (d?.canApprove == true) ({
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Secondary("Reject", Modifier.weight(1f), danger = true) { sheet = "reject" }
            Primary("Approve", Modifier.weight(1f), enabled = d.issues.none { it.severity == "error" }, busy = act.busy, icon = Icons.Check) { sheet = "approve" }
        }
    }) else null) {
        loaded(model) { doc ->
            item(key = "head") { About(doc, me.can("knowledge.upload"), nav.open) { sheet = "archive" } }
            if (doc.issues.isNotEmpty()) item(key = "issues") {
                Strip(title = "Points to check", spacing = 8.dp) { doc.issues.take(60).forEach { Notice(listed(it.message, it.location), if (it.severity == "error") Tone.Bad else Tone.Warn) } }
            }
            val views = listOfNotNull(("products" to "Products ${doc.products.size}").takeIf { doc.products.isNotEmpty() }, ("facts" to "Facts ${doc.facts.size}").takeIf { doc.facts.isNotEmpty() }, ("text" to "Text").takeIf { doc.passages.isNotEmpty() })
            val now = view ?: views.firstOrNull()?.first
            if (views.size > 1) item(key = "views") { Views(views, now) { view = it } }
            content(doc, now)
        }
    }
    if (d != null) when (sheet) {
        "approve" -> {
            val warnings = d.issues.count { it.severity == "warning" }
            var accepted by rememberSaveable { mutableStateOf(false) }
            ReasonSheet("Approve this document?", "Approve", { sheet = null }, "From now on, statements in conversations are checked against it. Approve it only if AstroLaabh stands behind every line.", label = "Note", required = false, extra = {
                if (warnings > 0) Tick("I have checked the ${count(warnings, "warning")}", accepted) { accepted = it }
            }, ready = warnings == 0 || accepted) { note -> sheet = null; act.run("Approved") { api.approveDocument(versionId, note.ifEmpty { null }, warnings > 0) } }
        }
        "reject" -> ReasonSheet("Reject this document?", "Reject", { sheet = null }, "It will not be used. A corrected version can be added at any time.", danger = true) { note -> sheet = null; act.run("Rejected") { api.rejectDocument(versionId, note) } }
        "archive" -> ReasonSheet("Archive this document?", "Archive", { sheet = null }, "It is no longer used to check statements. Earlier results keep their source.", danger = true) { note -> sheet = null; act.run("Archived") { api.archiveDocument(d.documentId, note) } }
    }
}

@Composable
private fun About(d: DocumentDetail, may: Boolean, open: (Place) -> Unit, archive: () -> Unit) = Strip {
    Tags {
        VERSION_STATUS[d.status]?.let { (text, tone) -> Tag(text, tone) }
        Tag("Version ${d.version}")
        if (d.sample) Tag("Sample data", Tone.Evidence, icon = Icons.Flask)
    }
    Column { Detail("Category", d.categoryLabel); Detail("File", d.fileName); Detail("Review note", d.reviewNote) }
    d.job?.takeIf { it.active }?.let { Progress(if (it.status == "queued") null else it.progress / 100f); Note(it.stage ?: "Reading the document") }
    if (d.canApprove) Note("Compare the lines below with the original before you approve them.")
    if (may) Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        Quiet("Add a new version", icon = Icons.Plus) { open(AddDocumentPlace(d.documentId, d.title, d.category)) }
        if (d.status == "approved") Quiet("Archive", danger = true, onClick = archive)
    }
    val others = d.history.filter { it.id != d.id }
    if (others.isNotEmpty()) Column { others.forEach { v -> Entry("Version ${v.version}", detail = listed(VERSION_STATUS[v.status]?.first, date(v.createdAt))) { open(DocumentPlace(v.id)) } } }
}

private fun LazyListScope.content(d: DocumentDetail, view: String?) = when (view) {
    "products" -> items(d.products) { Column(Modifier.fillMaxWidth().background(Astro.colors.surface).padding(horizontal = 20.dp, vertical = 12.dp)) { ProductBlock(it) } }
    "facts" -> itemsIndexed(d.facts) { _, f ->
        Column(Modifier.fillMaxWidth().background(Astro.colors.surface).padding(horizontal = 20.dp, vertical = 12.dp), Arrangement.spacedBy(3.dp)) {
            Text(listed(f.subject, f.attribute.replace('_', ' ')).capital(), color = Astro.colors.muted, style = Type.smallStrong)
            Body(f.values.joinToString(", ") { plain(it).replace('_', ' ') })
            Note(listed(f.location, "“${f.sourceText}”".takeIf { f.sourceText.isNotBlank() }))
        }
    }
    else -> items(d.passages) { p ->
        Column(Modifier.fillMaxWidth().background(Astro.colors.surface).padding(horizontal = 20.dp, vertical = 12.dp), Arrangement.spacedBy(4.dp)) {
            p.heading?.let { Text(it, color = Astro.colors.ink, style = Type.strong) }
            Body(p.text)
            p.location?.let { Note(it) }
        }
    }
}

/** Adds a reference document. It waits for an expert's approval before it is used. */
@Composable
fun AddDocumentScreen(place: AddDocumentPlace) {
    val nav = LocalNavigator.current
    val parts = LocalParts.current
    val act = doing()
    val limits = one("limits") { it.limits() }.value ?: Limits()
    val documents = if (place.documentId == null) one("documents-false") { it.documents(false) } else null
    val allowed = listOfNotNull(limits.knowledge.formats.joinToString(", ").ifEmpty { null }, limits.knowledge.maxMb.takeIf { it > 0 }?.let { "up to $it MB" }).joinToString(", ")
    var picked by remember { mutableStateOf<Picked?>(null) }
    var title by rememberSaveable { mutableStateOf(place.title.orEmpty()) }
    var category by rememberSaveable { mutableStateOf(place.category) }
    var sample by rememberSaveable { mutableStateOf(false) }
    val file = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { found -> if (found != null) parts.uploads.describe(found).let { picked = it; if (title.isBlank()) title = it.name.substringBeforeLast('.').replace('_', ' ').capital() } }
    val problem = picked?.let { p -> if (limits.knowledge.formats.isNotEmpty() && p.name.substringAfterLast('.', "").uppercase() !in limits.knowledge.formats) "This format is not supported here." else if (limits.knowledge.maxMb > 0 && p.size > limits.knowledge.maxMb * 1024L * 1024L) "This file is larger than ${limits.knowledge.maxMb} MB." else null }
    Page(if (place.documentId == null) "Add a document" else "Add a new version", nav.back, bottom = {
        Primary("Upload", enabled = picked != null && problem == null && title.isNotBlank() && category != null, busy = act.busy) {
            act.run { nav.replace(SendingPlace(parts.uploads.start(title.trim(), Pending.DOCUMENT, body("title" to title.trim(), "category" to category, "document_id" to place.documentId, "is_sample" to true.takeIf { sample }), listOf(picked!!)))) }
        }
    }) {
        item {
            Strip(title = "File", note = listOf(allowed, "A table needs a first row with column names.").filter { it.isNotEmpty() }.joinToString(". ")) {
                picked?.let { p -> Body(p.name); if (p.size >= 0) Note(size(p.size)) }
                problem?.let { Notice(it, Tone.Bad) }
                Secondary(if (picked == null) "Choose the file" else "Choose another file", icon = Icons.Document) { file.launch(arrayOf("text/*", "application/pdf", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/octet-stream")) }
            }
        }
        item {
            Strip(title = "What it is") {
                Field("Title", title, { title = it.take(200) })
                if (documents != null) WhenLoaded(documents) { d -> Choice(d.categories.map { it.key to it.label }, category, label = "Category") { category = it } }
                if (place.documentId == null) Toggle("This is sample data", sample, help = "Sample references are marked everywhere they are used.") { sample = it }
                Note("The file is read first. An expert then compares the result with the original and approves it.")
            }
        }
    }
}
