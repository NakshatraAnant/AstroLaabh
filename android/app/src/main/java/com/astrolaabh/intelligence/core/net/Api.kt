package com.astrolaabh.intelligence.core.net

import java.io.File
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody

/** Builds a request. Values that are null are left out. */
fun body(vararg values: Pair<String, Any?>): JsonObject = JsonObject(values.filter { it.second != null }.associate { (key, value) -> key to value.asJson() })

private fun Any?.asJson(): JsonElement = when (this) {
    null -> JsonNull
    is JsonElement -> this
    is String -> JsonPrimitive(this)
    is Number -> JsonPrimitive(this)
    is Boolean -> JsonPrimitive(this)
    is Iterable<*> -> JsonArray(map { it.asJson() })
    is Map<*, *> -> JsonObject(entries.associate { it.key.toString() to it.value.asJson() })
    else -> error("cannot send ${this::class.simpleName}")
}

/** Which conversations a list or a figure covers. */
data class Scope(val days: Int? = 30, val team: String? = null, val staffId: String? = null, val staffName: String? = null, val type: String? = null, val source: String? = null, val risk: String? = null, val demo: Boolean = false) {
    val narrowed get() = team != null || staffId != null || type != null || source != null || risk != null

    fun query(now: java.time.Instant = java.time.Instant.now()): List<Pair<String, Any?>> = listOf(
        "since" to days?.let { now.minus(it.toLong(), java.time.temporal.ChronoUnit.DAYS).truncatedTo(java.time.temporal.ChronoUnit.HOURS).toString() },
        "team" to team, "staff_id" to staffId, "type" to type, "source" to source, "risk" to risk, "demo" to demo,
    )
}

/** Every server function the app uses. */
class Api(val http: Http) {
    private val writes = MutableStateFlow(0)

    /** Grows after every change, so that open lists know when to load again. */
    val changes: StateFlow<Int> = writes.asStateFlow()

    fun changed() = writes.update { it + 1 }

    private suspend inline fun <reified T> get(path: String, query: List<Pair<String, Any?>> = emptyList()): T = http.call("GET", path, query) { json.decodeFromString<T>(it.body.string()) }

    private suspend inline fun <reified T> send(method: String, path: String, content: JsonElement? = null): T =
        http.call(method, path, body = content?.let(::encoded)) { json.decodeFromString<T>(it.body.string()) }.also { changed() }

    private suspend fun act(method: String, path: String, content: JsonElement? = null) {
        http.call(method, path, body = content?.let(::encoded)) { }
        changed()
    }

    private fun encoded(content: JsonElement): RequestBody = content.toString().toRequestBody(JSON_TYPE)

    private fun page(offset: Int, limit: Int = 25) = listOf("offset" to offset, "limit" to limit)

    // Sign-in
    suspend fun login(email: String, password: String, device: String): Tokens =
        http.call("POST", "auth/login", body = json.encodeToString(LoginBody(email, password, device)).toRequestBody(JSON_TYPE), signedIn = false) { json.decodeFromString<Tokens>(it.body.string()) }

    suspend fun logout() = http.call("POST", "auth/logout") { }
    suspend fun me(): Me = get("auth/me")
    suspend fun changePassword(current: String, new: String) = act("POST", "auth/password", body("current_password" to current, "new_password" to new))
    suspend fun sessions(): List<SessionRow> = get("auth/sessions")
    suspend fun endSession(id: String) = act("DELETE", "auth/sessions/$id")

    // Conversations
    suspend fun conversations(query: List<Pair<String, Any?>>, offset: Int, limit: Int = 25): Page<Conversation> = get("conversations", query + page(offset, limit))
    suspend fun conversation(id: String): Conversation = get("conversations/$id")
    suspend fun messages(id: String): Messages = get("conversations/$id/messages")
    suspend fun create(content: JsonObject): Created = send("POST", "conversations", content)
    suspend fun changeDetails(id: String, content: JsonObject): Conversation = send("PATCH", "conversations/$id", content)
    suspend fun correct(id: String, content: JsonObject): Messages = send("PATCH", "conversations/$id/messages", content)
    suspend fun speakers(id: String, content: JsonObject) = act("PUT", "conversations/$id/speakers", content)
    suspend fun analyse(id: String, acceptUnknown: Boolean) = act("POST", "conversations/$id/analyse", body("accept_unknown_speakers" to acceptUnknown))
    suspend fun retry(id: String) = act("POST", "conversations/$id/retry")
    suspend fun deleteConversation(id: String, reason: String) = act("POST", "conversations/$id/delete", body("reason" to reason))
    suspend fun cancelJob(id: String) = act("POST", "jobs/$id/cancel")

    // Analysis and review
    suspend fun analysis(id: String, revision: Int?): Analysis = get("conversations/$id/analysis", listOf("revision" to revision))
    suspend fun changeScore(id: String, score: Int?, status: String?, reason: String) = act("PUT", "scores/$id", body("score" to score, "status" to status, "reason" to reason))
    suspend fun changeQuestion(id: String, status: String, reason: String) = act("PUT", "questions/$id", body("status" to status, "reason" to reason))
    suspend fun claims(state: String, demo: Boolean, offset: Int): Page<Claim> = get("claims", listOf("state" to state, "demo" to demo) + page(offset))
    suspend fun decideClaim(id: String, decision: String, reason: String) = act("PUT", "claims/$id/decision", body("decision" to decision, "reason" to reason))
    suspend fun findings(query: List<Pair<String, Any?>>, offset: Int): Page<Finding> = get("findings", query + page(offset))
    suspend fun resolveFinding(id: String, status: String, reason: String) = act("PATCH", "findings/$id", body("status" to status, "reason" to reason))
    suspend fun followUps(query: List<Pair<String, Any?>>, offset: Int): Page<FollowUp> = get("follow-ups", query + page(offset))
    suspend fun addFollowUp(content: JsonObject) = act("POST", "follow-ups", content)
    suspend fun changeFollowUp(id: String, content: JsonObject) = act("PATCH", "follow-ups/$id", content)
    suspend fun feedback(status: String, offset: Int): Page<Feedback> = get("feedback", listOf("status" to status) + page(offset))
    suspend fun decideFeedback(id: String, approve: Boolean) = act("PUT", "feedback/$id", body("status" to if (approve) "approved" else "rejected"))

    // Reports
    suspend fun internalReport(id: String): InternalReport = get("conversations/$id/internal-report")
    suspend fun customerReports(status: String, demo: Boolean, offset: Int): Page<CustomerReportRow> = get("customer-reports", listOf("status" to status, "demo" to demo) + page(offset))
    suspend fun customerReport(conversationId: String): CustomerReport = get("conversations/$conversationId/customer-report")
    suspend fun draftCustomerReport(conversationId: String): CustomerReport = send("POST", "conversations/$conversationId/customer-report", body())
    suspend fun saveCustomerReport(id: String, edit: SummaryEdit): CustomerReport = send("PUT", "customer-reports/$id", json.encodeToJsonElement(SummaryEdit.serializer(), edit))
    suspend fun submitReport(id: String): CustomerReport = send("POST", "customer-reports/$id/submit")
    suspend fun approveReport(id: String, acknowledged: List<String>, note: String?): CustomerReport = send("POST", "customer-reports/$id/approve", body("acknowledged" to acknowledged, "note" to note))
    suspend fun returnReport(id: String, note: String): CustomerReport = send("POST", "customer-reports/$id/reject", body("note" to note))
    suspend fun reopenReport(id: String, note: String): CustomerReport = send("POST", "customer-reports/$id/reopen", body("note" to note))
    suspend fun reportText(id: String): String = http.call("GET", "customer-reports/$id/text") { it.body.string() }

    /** Saves a file from the server and returns it. */
    suspend fun download(path: String, target: File, query: List<Pair<String, Any?>> = emptyList()): File = http.call("GET", path, query) { answer ->
        target.parentFile?.mkdirs()
        target.outputStream().use { answer.body.byteStream().copyTo(it) }
        target
    }

    // Analytics
    suspend fun dashboard(scope: Scope): Dashboard = get("analytics/dashboard", scope.query())
    suspend fun people(kind: String?, scope: Scope): People = get("analytics/staff", listOf("kind" to kind) + scope.query())
    suspend fun person(id: String, scope: Scope): PersonPage = get("analytics/staff/$id", scope.copy(staffId = null, team = null).query())
    suspend fun customers(scope: Scope): Customers = get("analytics/customers", scope.query())
    suspend fun opportunities(scope: Scope): Opportunities = get("analytics/opportunities", scope.query())
    suspend fun gaps(scope: Scope): Gaps = get("analytics/gaps", scope.query())

    // Knowledge
    suspend fun documents(archived: Boolean): Documents = get("knowledge/documents", listOf("archived" to archived))
    suspend fun document(versionId: String): DocumentDetail = get("knowledge/versions/$versionId")
    suspend fun addDocument(content: JsonObject): DocumentVersion = send("POST", "knowledge/documents", content)
    suspend fun approveDocument(versionId: String, note: String?, acceptWarnings: Boolean) = act("POST", "knowledge/versions/$versionId/approve", body("note" to note, "accept_warnings" to acceptWarnings))
    suspend fun rejectDocument(versionId: String, note: String) = act("POST", "knowledge/versions/$versionId/reject", body("note" to note))
    suspend fun archiveDocument(documentId: String, note: String) = act("POST", "knowledge/documents/$documentId/archive", body("note" to note))
    suspend fun search(text: String): SearchResult = get("knowledge/search", listOf("q" to text, "limit" to 20))
    suspend fun products(text: String, offset: Int): Page<Product> = get("knowledge/products", listOf("q" to text) + page(offset))

    // Quality tests
    suspend fun evaluation(): Evaluation = get("evaluation/overview")
    suspend fun startRun(dataset: String, rulesOnly: Boolean) = act("POST", "evaluation/runs", body("dataset" to dataset, "rules_only" to rulesOnly))
    suspend fun runs(offset: Int): Page<Run> = get("evaluation/runs", page(offset))
    suspend fun run(id: String): Run = get("evaluation/runs/$id")

    // Google Meet
    suspend fun meet(): MeetStatus = get("meet/status")
    suspend fun connectMeet(): ConnectUrl = send("POST", "meet/connect")
    suspend fun disconnectMeet() = act("POST", "meet/disconnect")
    suspend fun conferences(): Items<Conference> = get("meet/conferences", listOf("days" to 30))
    suspend fun importMeeting(content: JsonObject): Created = send("POST", "meet/import", content)
    suspend fun meetSessions(demo: Boolean, offset: Int): Page<MeetSession> = get("meet/sessions", listOf("demo" to demo) + page(offset))

    // Administration
    suspend fun users(): Users = get("users")
    suspend fun addUser(content: JsonObject) = act("POST", "users", content)
    suspend fun changeUser(id: String, content: JsonObject) = act("PATCH", "users/$id", content)
    suspend fun colleagues(): Items<PersonRef> = get("people")
    suspend fun staff(kind: String?, demo: Boolean): Items<StaffRow> = get("staff", listOf("kind" to kind, "demo" to demo))
    suspend fun addStaff(content: JsonObject) = act("POST", "staff", content)
    suspend fun changeStaff(id: String, content: JsonObject) = act("PATCH", "staff/$id", content)
    suspend fun rubrics(): Items<Rubric> = get("rubrics")
    suspend fun rubric(id: String): Rubric = get("rubrics/$id")
    suspend fun addRubric(content: JsonObject): Rubric = send("POST", "rubrics", content)
    suspend fun activateRubric(id: String) = act("POST", "rubrics/$id/activate")
    suspend fun settings(): Settings = get("settings")
    suspend fun changeSetting(key: String, value: Any) = act("PUT", "settings/$key", body("value" to value))
    suspend fun jobs(status: String?, offset: Int): Page<Job> = get("jobs", listOf("status" to status) + page(offset))
    suspend fun notices(offset: Int): Notices = get("notifications", page(offset))
    suspend fun unread(): Notices = get("notifications", listOf("unread" to true, "limit" to 5))
    suspend fun markRead(ids: List<String>?) = act("POST", "notifications/read", body("ids" to ids))
    suspend fun audit(query: List<Pair<String, Any?>>, offset: Int): Page<AuditEntry> = get("audit", query + page(offset, 40))
    suspend fun checkAudit(): AuditState = get("audit/verify")
    suspend fun limits(): Limits = get("system/limits")
    suspend fun system(): SystemState = get("system/status")

    // Uploads in parts
    suspend fun startUpload(name: String, size: Long): UploadState = http.call("POST", "uploads", body = encoded(body("file_name" to name, "size" to size))) { json.decodeFromString<UploadState>(it.body.string()) }
    suspend fun uploadState(id: String): UploadState = get("uploads/$id")
    suspend fun sendPart(id: String, offset: Long, part: ByteArray, count: Int): UploadState =
        http.call("PUT", "uploads/$id", listOf("offset" to offset), part.toRequestBody(BYTES, 0, count)) { json.decodeFromString<UploadState>(it.body.string()) }

    private companion object {
        val BYTES = "application/octet-stream".toMediaType()
    }
}
