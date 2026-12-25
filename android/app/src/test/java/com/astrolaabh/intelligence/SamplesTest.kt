package com.astrolaabh.intelligence

import com.astrolaabh.intelligence.core.net.*
import java.io.File
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.KSerializer
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.descriptors.StructureKind
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The app must understand every answer of the real server. */
@OptIn(ExperimentalSerializationApi::class)
class SamplesTest {
    private val types: Map<String, KSerializer<*>> = mapOf(
        "me" to Me.serializer(), "sessions" to ListSerializer(SessionRow.serializer()), "conversations" to Page.serializer(Conversation.serializer()), "conversation" to Conversation.serializer(), "messages" to Messages.serializer(), "analysis" to Analysis.serializer(),
        "consultation" to Conversation.serializer(), "consultation_messages" to Messages.serializer(), "consultation_analysis" to Analysis.serializer(), "internal_report" to InternalReport.serializer(), "customer_report" to CustomerReport.serializer(), "customer_reports" to Page.serializer(CustomerReportRow.serializer()),
        "findings" to Page.serializer(Finding.serializer()), "claims" to Page.serializer(Claim.serializer()), "follow_ups" to Page.serializer(FollowUp.serializer()), "feedback" to Page.serializer(Feedback.serializer()), "documents" to Documents.serializer(), "document" to DocumentDetail.serializer(),
        "products" to Page.serializer(Product.serializer()), "search" to SearchResult.serializer(), "dashboard" to Dashboard.serializer(), "staff_analytics" to People.serializer(), "person_analytics" to PersonPage.serializer(), "customers" to Customers.serializer(), "opportunities" to Opportunities.serializer(), "gaps" to Gaps.serializer(),
        "evaluation" to Evaluation.serializer(), "runs" to Page.serializer(Run.serializer()), "run" to Run.serializer(), "meet_status" to MeetStatus.serializer(), "meet_sessions" to Page.serializer(MeetSession.serializer()), "users" to Users.serializer(), "people" to Items.serializer(PersonRef.serializer()), "staff" to Items.serializer(StaffRow.serializer()),
        "rubrics" to Items.serializer(Rubric.serializer()), "rubric" to Rubric.serializer(), "settings" to Settings.serializer(), "jobs" to Page.serializer(Job.serializer()), "notifications" to Notices.serializer(), "audit" to Page.serializer(AuditEntry.serializer()), "audit_check" to AuditState.serializer(), "limits" to Limits.serializer(), "status" to SystemState.serializer(),
    )

    @Test fun everySampleIsUnderstood() {
        val files = File(TestSecrets::class.java.getResource("/samples")!!.toURI()).listFiles()!!.map { it.nameWithoutExtension }.toSet()
        assertEquals("samples without a type, or types without a sample", types.keys, files)
        types.forEach { (name, type) -> json.decodeFromString(type, sample(name)) }
    }

    /** Fields the app reads must exist on the server. A field that is spelled differently would silently stay empty. */
    @Test fun fieldsHaveTheSameNames() {
        val missing = types.flatMap { (name, type) -> absent(type.descriptor, json.parseToJsonElement(sample(name)), name) }.toSortedSet()
        val allowed = setOf("error", "lastJob") // only present in some states, checked by the server tests
        val real = missing.filterNot { path ->
            val place = path.substringBeforeLast('.')
            val name = path.substringAfterLast('.')
            name in allowed || OPTIONAL.any { (end, names) -> place.endsWith(end) && name in names.split(' ') }
        }
        assertTrue("never sent by the server: $real", real.isEmpty())
        // The answers recorded for ContractTest hold every state. A name that is optional here must appear there. Only a language model finds the background of a customer.
        val unknown = OPTIONAL.values.flatMap { it.split(' ') }.toSortedSet() - Contract.names - "background"
        assertTrue("in no recorded answer: $unknown", unknown.isEmpty())
    }

    /** Names in the type that no object at this place contains. */
    private fun absent(type: SerialDescriptor, value: JsonElement, path: String): List<String> = when {
        value is JsonArray && type.kind == StructureKind.LIST -> {
            val inner = type.getElementDescriptor(0)
            if (inner.kind == StructureKind.CLASS) merged(inner, value.filterIsInstance<JsonObject>(), "$path[]") else emptyList()
        }
        value is JsonObject && type.kind == StructureKind.CLASS -> merged(type, listOf(value), path)
        value is JsonObject && type.kind == StructureKind.MAP && type.getElementDescriptor(1).kind == StructureKind.CLASS -> merged(type.getElementDescriptor(1), value.values.filterIsInstance<JsonObject>(), "$path{}")
        else -> emptyList()
    }

    private fun merged(type: SerialDescriptor, objects: List<JsonObject>, path: String): List<String> {
        if (objects.isEmpty()) return emptyList()
        return (0 until type.elementsCount).flatMap { n ->
            val name = type.getElementName(n)
            val found = objects.mapNotNull { it[name] }
            val inner = type.getElementDescriptor(n)
            if (found.isEmpty()) listOf("$path.$name")
            else if (inner.kind == StructureKind.LIST) absent(inner, JsonArray(found.filterIsInstance<JsonArray>().flatten()), "$path.$name")
            else if (inner.kind == StructureKind.CLASS) merged(inner, found.filterIsInstance<JsonObject>(), "$path.$name")
            else found.flatMap { absent(inner, it, "$path.$name") }
        }
    }

    private companion object {
        private const val DETAILS = "consent customer_report last_job media quality retain_until transcript"
        private const val TEXTS = "criteria strong weak why"

        /** Sent only when they apply. Each one was looked up in the server code. End of the path, then the names that may be missing there. */
        val OPTIONAL = mapOf(
            // Lists are short; the page of one item has the rest.
            "conversations.items[]" to DETAILS, "meet_sessions.items[].conversation" to DETAILS, "runs.items[]" to "cases comparison", "sets[].last_run" to "cases comparison dataset", "rubrics.items[]" to "analyses definition",
            "rubrics.items[].parameters[]" to TEXTS, "rubric.parameters[]" to TEXTS, "dashboard.topics[]" to "examples", "document.products[]" to "source is_sample", "person_analytics.staff" to "aliases is_active", "last_job" to "conversation",
            "internal_report.analysis" to "history", "strengths[]" to "improve", "mantras_rituals[]" to "link",
            // The conversation is the one on screen.
            "analysis.claims[]" to "conversation", "analysis.findings[]" to "conversation", "analysis.follow_ups[]" to "conversation", "sections[].claims[]" to "conversation", "sections[].findings[]" to "conversation", "sections[].follow_ups[]" to "conversation",
            // Only when the stone of an instruction was not understood.
            "clarifications[]" to "about", "next_steps[]" to "about",
            // Consultations and other conversations collect different facts. Concerns, background and mood come from the language model, which these samples do not use.
            "facts" to "background budget concerns observations other_needs recommendations remedies requirement sentiment",
            // Only products have a key, only the internal report adds times.
            "facts.products[]" to "basis times", "facts.interest[]" to "key times", "facts.commitments[]" to "key times", "facts.customer_commitments[]" to "key times", "facts.next_steps[]" to "key times", "facts.observations[]" to "key times",
            "facts.recommendations[]" to "key times", "facts.objections[]" to "key times", "facts.requirement" to "key times", "facts.budget" to "key times", "sections[].items[]" to "key",
        )
    }
}
