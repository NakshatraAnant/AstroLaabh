package com.astrolaabh.intelligence

import com.astrolaabh.intelligence.core.net.*
import java.io.File
import java.lang.reflect.Modifier
import kotlin.coroutines.Continuation
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.MockResponse
import mockwebserver3.RecordedRequest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment

/**
 * What the real server accepts and answers. Written by its own tests, see backend/tests/contract.py.
 * The answers of one address together show every field in every state it had there: filled, empty or missing.
 */
object Contract {
    private val all = json.parseToJsonElement(Contract::class.java.getResource("/contract.json")!!.readText()).jsonObject
    private val answers = all["answers"]!!.jsonObject

    class Address(val name: String, val query: Set<String>, val fields: Set<String>, val required: Set<String>) {
        private val pattern = Regex(name.substringAfter(' ').removePrefix("/").replace(Regex("\\{\\w+\\}"), "[^/]+"))
        fun fits(method: String, path: String) = name.startsWith("$method ") && pattern.matches(path)
        val fixed get() = '{' !in name
    }

    val addresses = all["accepted"]!!.jsonObject.map { (name, x) ->
        fun names(key: String) = x.jsonObject[key]!!.jsonArray.map { it.jsonPrimitive.content }.toSet()
        Address(name, names("query"), names("fields"), names("required"))
    }

    fun find(method: String, path: String): Address? = addresses.filter { it.fits(method, path) }.maxByOrNull { it.fixed }

    /** What the real server would refuse or not understand in this request. */
    fun problems(request: RecordedRequest): List<String> {
        val path = request.url.encodedPath.removePrefix("/api/v1/").removePrefix("/")
        val address = find(request.method, path) ?: return listOf("${request.method} $path does not exist on the server")
        val sent = request.body?.utf8()?.takeIf { it.startsWith("{") }?.let { json.parseToJsonElement(it).jsonObject.keys }.orEmpty()
        return (request.url.queryParameterNames - address.query).map { "${address.name} does not know “$it” in the address" } + (sent - address.fields).map { "${address.name} does not accept “$it”" } + (address.required - sent).map { "${address.name} needs “$it”" }
    }
    fun answers(address: Address): List<JsonElement> = answers[address.name]?.jsonArray.orEmpty()

    /** Every name that occurs in any answer. */
    val names: Set<String> by lazy { mutableSetOf<String>().also { found -> answers.values.forEach { collect(it, found) } } }

    private fun collect(value: JsonElement, found: MutableSet<String>) {
        when (value) {
            is JsonObject -> value.forEach { (key, inner) -> found += key; collect(inner, found) }
            is JsonArray -> value.forEach { collect(it, found) }
            else -> Unit
        }
    }

    /** The longest answer with everything taken out that was ever empty or missing at this address. A page has to cope with it. */
    fun least(address: Address): JsonElement? = answers(address).let { all -> all.maxByOrNull { it.toString().length }?.let { least(it, all) } }

    private fun least(value: JsonElement, seen: List<JsonElement>): JsonElement = when {
        seen.any { it is JsonNull } -> JsonNull
        value is JsonObject -> seen.filterIsInstance<JsonObject>().let { others -> JsonObject(value.filter { (key, _) -> others.all { key in it } }.mapValues { (key, inner) -> least(inner, others.map { it.getValue(key) }) }) }
        value is JsonArray -> seen.filterIsInstance<JsonArray>().let { others -> if (others.any { it.isEmpty() }) JsonArray(emptyList()) else JsonArray(value.map { least(it, others.flatten()) }) }
        else -> value
    }
}

/** Calls every function of [Api] and compares it with the server: the address, the names in the question, and each kind of answer. */
@RunWith(RobolectricTestRunner::class)
class ContractTest {
    private val summary = SummaryEdit(SummaryContent(gemstones = listOf(SummaryItem("Ruby", instructions = listOf(SummaryDetail("Metal", "Gold")), link = SummaryLink("Ruby", "https://shop.example/ruby"))), clarifications = listOf(SummaryPoint("Which stone?", about = "gemstones"))), 1)

    /** With every optional value filled in, so that no name goes unchecked. Names that the pages put together are listed as the pages send them. */
    private val calls: Map<String, suspend (Api) -> Any?> = mapOf(
        "login" to { it.login("a@b.example", "secret", "Phone") }, "logout" to { it.logout() }, "me" to { it.me() }, "changePassword" to { it.changePassword("a", "b") }, "sessions" to { it.sessions() }, "endSession" to { it.endSession("x") },
        "conversations" to { it.conversations(listOf("source" to "whatsapp", "attention" to true, "status" to "ready", "type" to "sales", "staff_id" to "s", "q" to "ruby", "demo" to true), 25) }, "conversation" to { it.conversation("x") }, "messages" to { it.messages("x") },
        "create" to { 
            it.create(body("source" to "whatsapp", "type" to "sales", "title" to "x", "staff_id" to "s", "customer_label" to "Aarav", "occurred_at" to "2026-12-01T10:00:00Z", "phone_owner" to "team", "speakers" to 2, "speech_model" to "hinglish-swift", "google_meet" to true, "consent_confirmed" to true, "consent_note" to "x", "is_demo" to true, "upload_ids" to listOf("u"), "allow_duplicate" to true))
            it.create(body("source" to "whatsapp", "type" to "sales", "pasted_text" to "Hello"))
         }, "changeDetails" to { it.changeDetails("x", body("title" to "x", "type" to "sales", "customer_label" to "Aarav", "staff_id" to "s", "clear_staff" to true)) }, "correct" to { it.correct("x", body("change" to listOf(body("id" to "m", "text" to "x")), "add" to listOf(body("after_id" to "m", "role" to "team", "text" to "x")), "order" to listOf("m"), "remove" to listOf("m"), "restore" to listOf("m"))) },
        "speakers" to { it.speakers("x", body("assignments" to listOf(body("speaker" to "Riya", "role" to "team")), "phone_owner" to "team", "staff_id" to "s", "customer_label" to "Aarav")) }, "analyse" to { it.analyse("x", true) }, "retry" to { it.retry("x") }, "deleteConversation" to { it.deleteConversation("x", "why") }, "cancelJob" to { it.cancelJob("x") },
        "analysis" to { it.analysis("x", 1) }, "changeScore" to { it.changeScore("x", 3, "assessed", "why") }, "changeQuestion" to { it.changeQuestion("x", "answered", "why") }, "claims" to { it.claims("open", true, 25) }, "decideClaim" to { it.decideClaim("x", "verified", "why") },
        "findings" to { it.findings(listOf("category" to "risk", "status" to "open", "severity" to "high", "kind" to "pressure", "demo" to true), 25) }, "resolveFinding" to { it.resolveFinding("x", "resolved", "why") },
        "followUps" to { it.followUps(listOf("status" to "active", "mine" to true, "overdue" to true, "demo" to true), 25) }, "addFollowUp" to { it.addFollowUp(body("conversation_id" to "x", "title" to "Call", "detail" to "x", "priority" to "high", "due_at" to "2026-12-28T10:00:00Z", "assigned_to" to "u")) },
        "changeFollowUp" to { it.changeFollowUp("x", body("status" to "done", "assigned_to" to "u", "unassign" to true, "due_at" to "2026-12-28T10:00:00Z", "priority" to "low", "note" to "x")) }, "feedback" to { it.feedback("pending", 25) }, "decideFeedback" to { it.decideFeedback("x", true) },
        "internalReport" to { it.internalReport("x") }, "customerReports" to { it.customerReports("draft", true, 25) }, "customerReport" to { it.customerReport("x") }, "draftCustomerReport" to { it.draftCustomerReport("x") }, "saveCustomerReport" to { it.saveCustomerReport("x", summary) },
        "submitReport" to { it.submitReport("x") }, "approveReport" to { it.approveReport("x", listOf("a"), "x") }, "returnReport" to { it.returnReport("x", "why") }, "reopenReport" to { it.reopenReport("x", "why") }, "reportText" to { it.reportText("x") },
        "download" to { api -> listOf("customer-reports/x/pdf", "conversations/x/internal-report.pdf").forEach { path -> api.download(path, File(RuntimeEnvironment.getApplication().cacheDir, "x")) }; api.download("analytics/export.csv", File(RuntimeEnvironment.getApplication().cacheDir, "x"), everything.query()) },
        "dashboard" to { it.dashboard(everything) }, "people" to { it.people("employee", everything) }, "person" to { it.person("x", everything) }, "customers" to { it.customers(everything) }, "opportunities" to { it.opportunities(everything) }, "gaps" to { it.gaps(everything) },
        "documents" to { it.documents(true) }, "document" to { it.document("x") }, "addDocument" to { it.addDocument(body("upload_id" to "u", "title" to "Prices", "category" to "catalogue", "is_sample" to true, "document_id" to "d")); it.addDocument(body("upload_id" to "u", "title" to "Prices", "category" to "catalogue")) }, "approveDocument" to { it.approveDocument("x", "x", true) },
        "rejectDocument" to { it.rejectDocument("x", "why") }, "archiveDocument" to { it.archiveDocument("x", "why") }, "search" to { it.search("ruby") }, "products" to { it.products("ruby", 25) },
        "evaluation" to { it.evaluation() }, "startRun" to { it.startRun("development", true) }, "runs" to { it.runs(25) }, "run" to { it.run("x") },
        "meet" to { it.meet() }, "connectMeet" to { it.connectMeet() }, "disconnectMeet" to { it.disconnectMeet() }, "conferences" to { it.conferences() }, "importMeeting" to { 
            it.importMeeting(body("conference_record" to "conferenceRecords/1", "use" to "transcript", "type" to "consultation", "title" to "x", "staff_id" to "s", "customer_label" to "Aarav", "speakers" to 2, "consent_confirmed" to true, "consent_note" to "x"))
            it.importMeeting(body("conference_record" to "conferenceRecords/1", "use" to "transcript", "type" to "consultation", "speakers" to 2, "consent_confirmed" to true)) // nothing optional filled in
         }, "meetSessions" to { it.meetSessions(true, 25) },
        "users" to { it.users() }, "addUser" to { it.addUser(body("email" to "a@b.example", "name" to "A", "role" to "employee", "password" to "x", "staff_id" to "s")) }, "changeUser" to { it.changeUser("x", body("name" to "A", "role" to "employee", "staff_id" to "s", "clear_staff" to true, "unlock" to true, "new_password" to "x", "is_active" to false)) }, "colleagues" to { it.colleagues() },
        "staff" to { it.staff("employee", true) }, "addStaff" to { it.addStaff(body("kind" to "employee", "name" to "A", "team" to "B", "aliases" to listOf("C"))) }, "changeStaff" to { it.changeStaff("x", body("is_active" to false, "name" to "A", "team" to "B", "aliases" to listOf("C"))) },
        "rubrics" to { it.rubrics() }, "rubric" to { it.rubric("x") }, "addRubric" to { it.addRubric(body("based_on" to "x", "change_note" to "x", "parameters" to listOf(body("key" to "requirement", "weight" to 20)), "min_coverage_for_overall" to 40)) }, "activateRubric" to { it.activateRubric("x") },
        "settings" to { it.settings() }, "changeSetting" to { it.changeSetting("retention_days", 365) }, "jobs" to { it.jobs("failed", 25) }, "notices" to { it.notices(25) }, "unread" to { it.unread() }, "markRead" to { it.markRead(listOf("n")) },
        "audit" to { it.audit(listOf("action" to "auth", "actor" to "riya"), 40) }, "checkAudit" to { it.checkAudit() }, "limits" to { it.limits() }, "system" to { it.system() },
        "startUpload" to { it.startUpload("chat.txt", 5) }, "uploadState" to { it.uploadState("x") }, "sendPart" to { it.sendPart("x", 0, ByteArray(5), 5) },
    )

    @Test fun noFunctionIsLeftOut() {
        val real = Api::class.java.declaredMethods.filter { Modifier.isPublic(it.modifiers) && !it.isSynthetic && '$' !in it.name && it.parameterTypes.lastOrNull() == Continuation::class.java }.map { it.name }.toSortedSet()
        assertEquals(real, calls.keys.toSortedSet())
    }

    @Test fun theServerUnderstandsTheAppAndTheAppUnderstandsTheServer() {
        val problems = mutableListOf<String>()
        var asked = mutableListOf<Contract.Address>()
        var number = 0
        fun reply(request: RecordedRequest, path: String): MockResponse {
            if (path == "auth/refresh") return answer(tokens("a", "b"))
            problems += Contract.problems(request)
            val address = Contract.find(request.method, path) ?: return answer("{}")
            asked += address
            val answers = Contract.answers(address)
            return if (answers.isEmpty()) MockResponse.Builder().code(204).build() else answer(answers[number.coerceAtMost(answers.lastIndex)].toString())
        }
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
        var checked = 0
        TestServer(::reply).use { server ->
            val api = Api(Http(testStore(RuntimeEnvironment.getApplication().filesDir, scope, server.saved())))
            for ((name, call) in calls) {
                number = 0
                do {
                    asked = mutableListOf()
                    try {
                        runBlocking { call(api) }
                        checked++
                    } catch (e: Exception) {
                        problems += "$name, answer ${number + 1}: ${generateSequence<Throwable>(e) { it.cause }.last().message?.lineSequence()?.first()}"
                    }
                    if (asked.isEmpty()) problems += "$name asked nothing"
                    number++
                } while (asked.any { number < Contract.answers(it).size })
            }
        }
        scope.cancel()
        assertTrue(problems.distinct().joinToString("\n"), problems.isEmpty())
        println("$checked answers of ${calls.size} functions understood")
        assertTrue("only $checked answers were compared", checked > 140)
    }

    private companion object {
        val everything = Scope(30, "Sales", "s", "Riya", "sales", "whatsapp", "high", true)
    }
}
