package com.astrolaabh.intelligence.core.net

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

// The shapes the server sends. Only what identifies something is required: an answer of the wrong kind is noticed, and a
// single empty text never makes a whole page unreadable. Checked against real answers in src/test/resources.

@Serializable data class Health(val status: String = "", val service: String = "", val version: String = "")
@Serializable data class Tokens(@SerialName("access_token") val accessToken: String, @SerialName("refresh_token") val refreshToken: String, val user: Me)
@Serializable data class RefreshBody(@SerialName("refresh_token") val token: String)
@Serializable data class LoginBody(val email: String, val password: String, val device: String?)
@Serializable data class PasswordBody(@SerialName("current_password") val current: String, @SerialName("new_password") val new: String)

@Serializable data class Me(
    val id: String, val email: String, val name: String, val role: String, @SerialName("role_name") val roleName: String = role, @SerialName("staff_id") val staffId: String? = null,
    val permissions: List<String> = emptyList(), @SerialName("must_change_password") val mustChangePassword: Boolean = false,
) {
    fun can(permission: String) = permission in permissions
}

@Serializable data class SessionRow(@SerialName("session_id") val id: String, val device: String? = null, @SerialName("last_used_at") val lastUsed: String? = null, val current: Boolean = false)
@Serializable data class Page<T>(val items: List<T> = emptyList(), val total: Int = items.size, @SerialName("has_more") val hasMore: Boolean = false)
@Serializable data class Items<T>(val items: List<T> = emptyList())

// ------------------------------------------------------------ conversations

@Serializable data class StaffRef(val id: String? = null, val name: String? = null, val kind: String? = null, val attribution: String = "unknown")
@Serializable data class JobError(val code: String? = null, val message: String? = null)
@Serializable data class Job(
    val id: String, val kind: String = "", val label: String = "", val status: String = "", val stage: String? = null, val progress: Int = 0, val attempts: Int = 0, @SerialName("max_attempts") val maxAttempts: Int = 0,
    @SerialName("conversation_id") val conversationId: String? = null, val conversation: String? = null, val error: JobError? = null,
    @SerialName("created_at") val createdAt: String? = null, @SerialName("started_at") val startedAt: String? = null, @SerialName("finished_at") val finishedAt: String? = null,
) {
    val active get() = status == "queued" || status == "running"
}

@Serializable data class Note(val code: String = "", val message: String = "", val severity: String = "info")
@Serializable data class Suggestion(val role: String = "unknown", val confidence: Float = 0f, val why: String = "")
@Serializable data class Media(val id: String, val kind: String, val name: String = "", val mime: String = "", val size: Long = 0, @SerialName("duration_ms") val durationMs: Long? = null, val position: Int = 0)
@Serializable data class TranscriptInfo(val source: String = "", val language: String? = null, @SerialName("duration_ms") val durationMs: Long? = null, @SerialName("speech_model") val speechModel: String? = null, @SerialName("speaker_method") val speakerMethod: String? = null)
@Serializable data class Consent(val confirmed: Boolean = false, val note: String? = null)
@Serializable data class Quality(val notes: List<Note> = emptyList())
@Serializable data class ReportRef(val id: String, val status: String = "", val revision: Int = 1)

@Serializable data class Conversation(
    val id: String, val title: String = "", val channel: String = "", @SerialName("channel_label") val channelLabel: String = "", val type: String = "sales", @SerialName("type_label") val typeLabel: String = "", val status: String = "", @SerialName("is_demo") val demo: Boolean = false,
    val staff: StaffRef? = null, val customer: String? = null, @SerialName("occurred_at") val occurredAt: String? = null, @SerialName("created_at") val createdAt: String? = null, val score: Double? = null, val coverage: Double? = null,
    @SerialName("needs_attention") val needsAttention: Boolean = false, @SerialName("attention_reasons") val attentionReasons: List<String> = emptyList(), @SerialName("open_high_risks") val openHighRisks: Int? = null,
    @SerialName("changed_since_analysis") val changedSinceAnalysis: Boolean = false, val job: Job? = null, @SerialName("last_job") val lastJob: Job? = null, val quality: Quality = Quality(), val consent: Consent? = null, @SerialName("retain_until") val retainUntil: String? = null,
    val media: List<Media> = emptyList(), val transcript: TranscriptInfo? = null, @SerialName("customer_report") val customerReport: ReportRef? = null,
) {
    val isCall get() = channel in setOf("recording", "meet_recording", "meet_transcript", "call_transcript")
    val isWhatsApp get() = channel.startsWith("whatsapp")
    val audio get() = media.firstOrNull { it.kind == "audio" || it.kind == "video" }
}

@Serializable data class Message(
    val id: String, val ref: String, val role: String = "unknown", val speaker: String? = null, @SerialName("speaker_confidence") val speakerConfidence: Float? = null, val text: String = "", @SerialName("original_text") val originalText: String? = null, val confidence: Float? = null,
    @SerialName("sent_at") val sentAt: String? = null, @SerialName("time_text") val timeText: String? = null, @SerialName("start_ms") val startMs: Long? = null, @SerialName("end_ms") val endMs: Long? = null, val flags: List<String> = emptyList(), @SerialName("weak_words") val weakWords: List<String> = emptyList(),
    val image: Int? = null, val edited: Boolean = false,
) {
    val removed get() = "removed" in flags
    val unclear get() = !removed && flags.any { it in setOf("unclear", "unclear_text", "low_confidence", "check_numbers", "no_text") }
    val speakerUnsure get() = "speaker_unknown" in flags || "speaker_uncertain" in flags
}

@Serializable data class Unplaced(val screenshot: Int = 1, val text: String = "")
@Serializable data class Messages(val items: List<Message> = emptyList(), val suggestions: Map<String, Suggestion> = emptyMap(), val notes: List<Note> = emptyList(), @SerialName("unplaced_text") val unplaced: List<Unplaced> = emptyList())
@Serializable data class Created(val conversation: Conversation, val job: Job? = null)
@Serializable data class DocumentAdded(val version: DocumentVersion, val job: Job? = null)
@Serializable data class PlainText(val text: String)

// ------------------------------------------------------------ analysis

@Serializable data class Evidence(val ref: String, val quote: String = "", val role: String? = null, val time: String? = null, @SerialName("start_ms") val startMs: Long? = null, @SerialName("sent_at") val sentAt: String? = null, @SerialName("changed_since") val changedSince: Boolean = false)
@Serializable data class Behaviour(val key: String = "", val text: String = "", val verdict: String = "", @SerialName("verdict_label") val verdictLabel: String = "", val why: String? = null, val refs: List<String> = emptyList(), val improve: String? = null, val source: String = "")
@Serializable data class Score(
    val id: String, val key: String, val name: String = "", val weight: Double = 0.0, val status: String = "", @SerialName("status_label") val statusLabel: String = "", val score: Int? = null, @SerialName("score_label") val scoreLabel: String? = null, @SerialName("ai_score") val aiScore: Int? = null,
    val corrected: Boolean = false, @SerialName("correction_reason") val correctionReason: String? = null, val confidence: Double? = null, val explanation: String = "", val improvement: String? = null, val behaviours: List<Behaviour> = emptyList(), val evidence: List<Evidence> = emptyList(),
)
@Serializable data class Question(val id: String, val ref: String, val text: String = "", val topic: String = "", val status: String = "", @SerialName("answer_ref") val answerRef: String? = null, val note: String? = null, val time: String? = null)
@Serializable data class Source(val title: String = "", val excerpt: String? = null, val location: String? = null, @SerialName("is_sample") val sample: Boolean = false, @SerialName("version_id") val versionId: String? = null)
@Serializable data class ConversationRef(val id: String, val title: String = "", val type: String = "", val staff: String? = null, val customer: String? = null)
@Serializable data class Claim(
    val id: String, @SerialName("conversation_id") val conversationId: String, val ref: String, val statement: String = "", val subject: String? = null, val topic: String = "", @SerialName("stated_value") val statedValue: String? = null, val status: String = "", @SerialName("status_label") val statusLabel: String = "",
    val explanation: String = "", @SerialName("expert_decision") val expertDecision: String? = null, @SerialName("expert_reason") val expertReason: String? = null, val evidence: List<Evidence> = emptyList(), val source: Source? = null, val conversation: ConversationRef? = null,
)
@Serializable data class Finding(
    val id: String, @SerialName("conversation_id") val conversationId: String, val category: String = "risk", val kind: String = "", val severity: String = "low", val title: String = "", val explanation: String = "", val status: String = "open", @SerialName("resolution_reason") val resolutionReason: String? = null,
    @SerialName("created_at") val createdAt: String? = null, val evidence: List<Evidence> = emptyList(), val conversation: ConversationRef? = null,
)
@Serializable data class FollowUp(
    val id: String, @SerialName("conversation_id") val conversationId: String, val source: String = "ai", val kind: String = "", val title: String = "", val detail: String = "", val priority: String = "medium", val status: String = "open", @SerialName("due_at") val dueAt: String? = null,
    @SerialName("assigned_to") val assignedTo: String? = null, @SerialName("assigned_name") val assignedName: String? = null, val note: String? = null, val overdue: Boolean = false, val evidence: List<Evidence> = emptyList(), val conversation: ConversationRef? = null,
)
@Serializable data class Quoted(val text: String = "", val refs: List<String> = emptyList(), val basis: String = "quoted", val times: List<String> = emptyList(), val key: String? = null)
@Serializable data class Instruction(val label: String = "", val value: String = "", val refs: List<String> = emptyList(), val conflict: Boolean = false)
@Serializable data class Remedy(val name: String = "", val type: String = "", val gem: String? = null, val status: String = "", val reason: String? = null, val refs: List<String> = emptyList(), @SerialName("reason_refs") val reasonRefs: List<String> = emptyList(), val instructions: List<Instruction> = emptyList(), val notes: List<String> = emptyList(), val heard: String? = null)
@Serializable data class Mood(val label: String? = null, val confidence: Double? = null, val basis: String? = null)
@Serializable data class Limit(val code: String = "", val label: String = "", val message: String = "", val refs: List<String> = emptyList())
@Serializable data class Point(val text: String = "", val parameter: String = "", val refs: List<String> = emptyList(), val improve: String? = null)
@Serializable data class RevisionRef(val revision: Int, @SerialName("created_at") val createdAt: String? = null, val score: Double? = null, val coverage: Double? = null, @SerialName("is_current") val current: Boolean = false, @SerialName("rubric_version") val rubricVersion: Int? = null)
@Serializable data class KnowledgeUsed(val id: String = "", val title: String = "", val version: Int = 1, val sample: Boolean = false)
@Serializable data class ProducedBy(val rubric: String = "", @SerialName("rubric_id") val rubricId: String? = null, val model: String? = null, @SerialName("prompt_version") val prompts: String? = null, val knowledge: List<KnowledgeUsed> = emptyList(), val seconds: Double? = null)

/** What was said, each point with the messages it comes from. "Quoted" is word for word, "inferred" is the model's wording. */
@Serializable data class Facts(
    val summary: String? = null, val requirement: Quoted? = null, @SerialName("other_needs") val otherNeeds: List<Quoted> = emptyList(), val budget: Quoted? = null, val concerns: List<Quoted> = emptyList(), val background: List<Quoted> = emptyList(), val observations: List<Quoted> = emptyList(),
    val interest: List<Quoted> = emptyList(), val recommendations: List<Quoted> = emptyList(), val objections: List<Quoted> = emptyList(), val commitments: List<Quoted> = emptyList(), @SerialName("customer_commitments") val customerCommitments: List<Quoted> = emptyList(),
    @SerialName("next_steps") val nextSteps: List<Quoted> = emptyList(), val products: List<Quoted> = emptyList(), val remedies: List<Remedy> = emptyList(), val sentiment: Mood? = null,
)

@Serializable data class Analysis(
    val id: String, @SerialName("conversation_id") val conversationId: String, val revision: Int = 1, @SerialName("is_current") val current: Boolean = true, @SerialName("created_at") val createdAt: String? = null, @SerialName("overall_score") val score: Double? = null, @SerialName("evidence_coverage") val coverage: Double = 0.0,
    val confidence: Double? = null, @SerialName("score_note") val scoreNote: String? = null, @SerialName("needs_attention") val needsAttention: Boolean = false, @SerialName("attention_reasons") val attentionReasons: List<String> = emptyList(), val facts: Facts = Facts(), val limits: List<Limit> = emptyList(),
    val scores: List<Score> = emptyList(), val questions: List<Question> = emptyList(), val claims: List<Claim> = emptyList(), val findings: List<Finding> = emptyList(), @SerialName("follow_ups") val followUps: List<FollowUp> = emptyList(), val strengths: List<Point> = emptyList(), val weaknesses: List<Point> = emptyList(),
    @SerialName("produced_by") val producedBy: ProducedBy = ProducedBy(), val history: List<RevisionRef> = emptyList(),
)

// ------------------------------------------------------------ reports

@Serializable data class ReportSection(
    val key: String, val title: String = "", val items: List<Quoted> = emptyList(), val empty: String? = null, val note: String? = null, val score: Score? = null, val remedies: List<Remedy> = emptyList(), val claims: List<Claim> = emptyList(), val questions: List<Question> = emptyList(),
    val findings: List<Finding> = emptyList(), @SerialName("follow_ups") val followUps: List<FollowUp> = emptyList(),
)
@Serializable data class InternalReport(
    val title: String = "", val type: String = "", @SerialName("type_label") val typeLabel: String = "", @SerialName("channel_label") val channelLabel: String = "", val staff: String? = null, @SerialName("staff_confirmed") val staffConfirmed: Boolean = false, val customer: String? = null,
    @SerialName("occurred_at") val occurredAt: String? = null, @SerialName("is_demo") val demo: Boolean = false, val summary: String? = null, val sections: List<ReportSection> = emptyList(), val analysis: Analysis,
)

@Serializable data class SummaryPoint(val text: String = "", val refs: List<String> = emptyList(), val about: String? = null)
@Serializable data class SummaryDetail(val label: String = "", val value: String = "", val refs: List<String> = emptyList())
@Serializable data class SummaryLink(val name: String = "", val url: String)
@Serializable data class SummaryItem(val name: String = "", val reason: String? = null, @SerialName("reason_refs") val reasonRefs: List<String> = emptyList(), val instructions: List<SummaryDetail> = emptyList(), val refs: List<String> = emptyList(), val link: SummaryLink? = null)
@Serializable data class SummaryContent(
    @SerialName("customer_name") val customerName: String? = "", @SerialName("astrologer_name") val astrologerName: String? = "", val overview: String? = "", val observations: List<SummaryPoint> = emptyList(), val gemstones: List<SummaryItem> = emptyList(), @SerialName("mantras_rituals") val mantrasRituals: List<SummaryItem> = emptyList(),
    @SerialName("other_remedies") val otherRemedies: List<SummaryItem> = emptyList(), @SerialName("next_steps") val nextSteps: List<SummaryPoint> = emptyList(), val clarifications: List<SummaryPoint> = emptyList(), val note: String? = "",
)
@Serializable data class Check(val id: String = "", val severity: String = "info", val code: String = "", val place: String = "", val message: String = "")
@Serializable data class HistoryEntry(val action: String = "", val by: String? = null, val note: String? = null, val at: String? = null)
@Serializable data class CustomerReport(
    val id: String, @SerialName("conversation_id") val conversationId: String, @SerialName("conversation_title") val title: String = "", val revision: Int = 1, val status: String = "draft", val content: SummaryContent = SummaryContent(), val edited: Boolean = false, val checks: List<Check> = emptyList(),
    @SerialName("lock_version") val lockVersion: Int = 0, @SerialName("updated_at") val updatedAt: String? = null, val history: List<HistoryEntry> = emptyList(), @SerialName("can_edit") val canEdit: Boolean = false, @SerialName("can_approve") val canApprove: Boolean = false, val text: String = "", @SerialName("is_demo") val demo: Boolean = false,
)
@Serializable data class CustomerReportRow(val id: String, @SerialName("conversation_id") val conversationId: String, val title: String = "", val customer: String? = null, val staff: String? = null, val status: String = "draft", val revision: Int = 1, @SerialName("open_checks") val openChecks: Int = 0, @SerialName("updated_at") val updatedAt: String? = null)
@Serializable data class SummaryEdit(val content: SummaryContent, @SerialName("lock_version") val lockVersion: Int)

// ------------------------------------------------------------ analytics

@Serializable data class Totals(val analysed: Int = 0, val whatsapp: Int = 0, val calls: Int = 0, val consultations: Int = 0, @SerialName("to_check") val toCheck: Int = 0, val processing: Int = 0, val failed: Int = 0)
@Serializable data class Average(val average: Double? = null, val coverage: Double? = null, val scored: Int = 0, val analysed: Int = 0, @SerialName("enough_data") val enough: Boolean = false)
@Serializable data class Averages(val conversations: Average = Average(), val consultations: Average = Average(), val coverage: Double? = null)
@Serializable data class Attention(
    val conversations: Int = 0, @SerialName("high_risk") val highRisk: Int = 0, @SerialName("high_risk_flags") val highRiskFlags: Int = 0, @SerialName("escalated_flags") val escalated: Int = 0, @SerialName("unanswered_questions") val unanswered: Int = 0, @SerialName("partly_answered") val partly: Int = 0, @SerialName("pending_follow_ups") val followUps: Int = 0, @SerialName("overdue_follow_ups") val overdue: Int = 0,
    @SerialName("statements_to_review") val statements: Int = 0, @SerialName("contradicted_statements") val contradicted: Int = 0, @SerialName("reports_to_approve") val approvals: Int = 0,
)
@Serializable data class Week(val week: String = "", val conversations: Int = 0, @SerialName("conversation_score") val conversationScore: Double? = null, @SerialName("consultation_score") val consultationScore: Double? = null)
@Serializable data class Gap(val key: String = "", val behaviour: String = "", val parameter: String = "", val improve: String? = null, val observed: Int = 0, val missing: Int = 0, val partly: Int = 0, val share: Double = 0.0, @SerialName("conversation_ids") val conversationIds: List<String> = emptyList())
@Serializable data class ParameterAverage(val key: String = "", val name: String = "", val scored: Int = 0, @SerialName("not_observable") val notObservable: Int = 0, val average: Double? = null, val low: Int = 0)
@Serializable data class AskedExample(val text: String = "", val ref: String = "", val status: String = "", val title: String = "", @SerialName("conversation_id") val conversationId: String = "")
@Serializable data class Topic(val topic: String = "", val label: String = "", val asked: Int = 0, val unanswered: Int = 0, val partly: Int = 0, val unclear: Int = 0, val examples: List<AskedExample> = emptyList()) {
    val answered get() = (asked - unanswered - partly - unclear).coerceAtLeast(0)
}
/** Set when the chosen period holds no analysed conversation, but other days do. */
@Serializable data class Outside(val conversations: Int = 0, val newest: String? = null)
@Serializable data class Dashboard(@SerialName("generated_at") val generatedAt: String? = null, val demo: Boolean = false, val totals: Totals = Totals(), val quality: Averages = Averages(), val attention: Attention = Attention(), val trend: List<Week> = emptyList(), val gaps: List<Gap> = emptyList(), val parameters: List<ParameterAverage> = emptyList(), val topics: List<Topic> = emptyList(), @SerialName("outside_period") val outside: Outside? = null)
@Serializable data class Person(
    val id: String, val name: String = "", val kind: String = "employee", val team: String? = null, val conversations: Int = 0, val scored: Int = 0, val average: Double? = null, val coverage: Double? = null, @SerialName("with_high_risk") val highRisk: Int = 0, @SerialName("enough_data") val enough: Boolean = false, val note: String? = null,
)
@Serializable data class People(val items: List<Person> = emptyList(), @SerialName("minimum_for_average") val minimum: Int = 3, val teams: List<String> = emptyList(), @SerialName("outside_period") val outside: Outside? = null)
@Serializable data class KindCount(val kind: String = "", val title: String = "", val severity: String = "", val count: Int = 0, val open: Int = 0)
@Serializable data class Coaching(val title: String = "", val advice: String = "", val because: String = "", @SerialName("conversation_ids") val conversationIds: List<String> = emptyList())
@Serializable data class StrengthCount(val behaviour: String = "", val parameter: String = "", val times: Int = 0)
@Serializable data class Asked(val asked: Int = 0, val unanswered: Int = 0)
@Serializable data class PersonPage(
    val staff: StaffRow, val summary: Person? = null, val parameters: List<ParameterAverage> = emptyList(), val trend: List<Week> = emptyList(), @SerialName("recurring_gaps") val recurring: List<Gap> = emptyList(), @SerialName("single_gaps") val single: List<Gap> = emptyList(), val coaching: List<Coaching> = emptyList(),
    val strengths: List<StrengthCount> = emptyList(), val questions: Asked = Asked(), val risks: List<KindCount> = emptyList(), val note: String? = null, @SerialName("outside_period") val outside: Outside? = null,
)
@Serializable data class ConcernRow(val text: String = "", @SerialName("conversation_id") val conversationId: String = "", val title: String = "")
@Serializable data class Customers(val topics: List<Topic> = emptyList(), val sentiment: Map<String, Int> = emptyMap(), val concerns: List<ConcernRow> = emptyList(), @SerialName("concern_count") val concernCount: Int = 0, val complaints: List<KindCount> = emptyList(), @SerialName("outside_period") val outside: Outside? = null)
@Serializable data class Opportunities(val kinds: List<KindCount> = emptyList(), val note: String = "", @SerialName("outside_period") val outside: Outside? = null)
@Serializable data class Gaps(val items: List<Gap> = emptyList(), val parameters: List<ParameterAverage> = emptyList(), @SerialName("outside_period") val outside: Outside? = null)

// ------------------------------------------------------------ knowledge

@Serializable data class VersionStats(val facts: Int = 0, val errors: Int = 0, val passages: Int = 0, val products: Int = 0, val warnings: Int = 0)
@Serializable data class DocumentVersion(val id: String, @SerialName("document_id") val documentId: String, val version: Int = 1, val status: String = "", @SerialName("file_name") val fileName: String = "", val size: Long = 0, val stats: VersionStats? = null, @SerialName("review_note") val reviewNote: String? = null, @SerialName("created_at") val createdAt: String? = null)
@Serializable data class KnowledgeDocument(val id: String, val title: String = "", val category: String = "", @SerialName("category_label") val categoryLabel: String = "", @SerialName("is_sample") val sample: Boolean = false, val approved: DocumentVersion? = null, val latest: DocumentVersion? = null, val versions: Int = 1)
@Serializable data class Category(val key: String, val label: String = "")
@Serializable data class Documents(val items: List<KnowledgeDocument> = emptyList(), val categories: List<Category> = emptyList(), @SerialName("waiting_for_review") val waiting: Int = 0)
@Serializable data class Issue(val severity: String = "warning", val message: String = "", val location: String? = null)
@Serializable data class Fact(val subject: String = "", val attribute: String = "", val values: List<JsonElement> = emptyList(), @SerialName("source_text") val sourceText: String = "", val location: String? = null)
@Serializable data class Passage(val heading: String? = null, val location: String? = null, val text: String = "")
@Serializable data class Product(val sku: String = "", val name: String = "", val gemstone: String? = null, @SerialName("price_inr") val price: Double? = null, @SerialName("price_unit") val unit: String? = null, val availability: String? = null, val url: String? = null, val attributes: Map<String, JsonElement> = emptyMap(), val source: String? = null, @SerialName("is_sample") val sample: Boolean = false)
@Serializable data class DocumentDetail(
    val id: String, @SerialName("document_id") val documentId: String, val version: Int = 1, val status: String = "", @SerialName("file_name") val fileName: String = "", val stats: VersionStats? = null, @SerialName("review_note") val reviewNote: String? = null, val title: String = "", val category: String = "", @SerialName("category_label") val categoryLabel: String = "",
    @SerialName("is_sample") val sample: Boolean = false, val issues: List<Issue> = emptyList(), val job: Job? = null, @SerialName("can_approve") val canApprove: Boolean = false, val products: List<Product> = emptyList(), val facts: List<Fact> = emptyList(), val passages: List<Passage> = emptyList(), val history: List<DocumentVersion> = emptyList(),
)
@Serializable data class SearchHit(val title: String = "", val category: String = "", val heading: String? = null, val location: String? = null, val text: String = "", @SerialName("is_sample") val sample: Boolean = false, @SerialName("version_id") val versionId: String = "")
@Serializable data class SearchResult(val query: String = "", val items: List<SearchHit> = emptyList(), @SerialName("searched_documents") val searched: Int = 0)

// ------------------------------------------------------------ quality tests

@Serializable data class Area(val passed: Int = 0, val total: Int = 0, val share: Double = 0.0)
@Serializable data class RunMetrics(val areas: Map<String, Area> = emptyMap(), val total: Int = 0, val passed: Int = 0, val seconds: Double? = null)
@Serializable data class RunConfig(val model: String? = null, val rules: String? = null, val prompts: String? = null, @SerialName("rules_only") val rulesOnly: Boolean = false, @SerialName("speech_model") val speechModel: String? = null)
@Serializable data class CaseCheck(val ok: Boolean = false, val area: String = "", val name: String = "", val expected: JsonElement? = null, val actual: JsonElement? = null)
@Serializable data class CaseResult(val case: String = "", val title: String = "", val type: String = "", val score: Double? = null, val seconds: Double? = null, val checks: List<CaseCheck> = emptyList())
@Serializable data class Change(val case: String = "", val area: String = "", val check: String = "")
@Serializable data class Comparison(@SerialName("started_at") val startedAt: String? = null, val better: List<Change> = emptyList(), val worse: List<Change> = emptyList(), val compared: Int = 0)
@Serializable data class Run(
    val id: String, val status: String = "", val trigger: String = "", val config: RunConfig = RunConfig(), @SerialName("case_count") val caseCount: Int = 0, val metrics: RunMetrics? = null, @SerialName("started_at") val startedAt: String? = null, @SerialName("finished_at") val finishedAt: String? = null, val dataset: String = "",
    val cases: List<CaseResult> = emptyList(), val comparison: Comparison? = null, val error: String? = null,
)
@Serializable data class CaseInfo(val id: String, val title: String = "", val type: String = "", val tests: String? = null)
@Serializable data class TestSet(val key: String, val title: String = "", val description: String = "", val cases: Int = 0, val synthetic: Boolean = false, @SerialName("last_run") val lastRun: Run? = null, val due: String? = null, @SerialName("case_list") val caseList: List<CaseInfo> = emptyList())
@Serializable data class Examples(val approved: Int = 0, val pending: Int = 0)
@Serializable data class Evaluation(val sets: List<TestSet> = emptyList(), val versions: Map<String, String?> = emptyMap(), @SerialName("reviewer_examples") val examples: Examples = Examples())
@Serializable data class Feedback(val id: String, @SerialName("conversation_id") val conversationId: String? = null, val conversation: String? = null, val target: String = "", val original: JsonElement? = null, val corrected: JsonElement? = null, val reason: String = "", val reviewer: String? = null, val own: Boolean = false, val status: String = "pending", @SerialName("created_at") val createdAt: String? = null)

// ------------------------------------------------------------ administration

@Serializable data class MeetRoute(val key: String = "", val title: String = "", val available: Boolean = false, val note: String = "")
@Serializable data class MeetStatus(val configured: Boolean = false, val connected: Boolean = false, @SerialName("connected_at") val connectedAt: String? = null, @SerialName("can_connect") val canConnect: Boolean = false, val routes: List<MeetRoute> = emptyList())
@Serializable data class Conference(@SerialName("conference_record") val record: String, @SerialName("started_at") val startedAt: String? = null, @SerialName("ended_at") val endedAt: String? = null, @SerialName("expires_at") val expiresAt: String? = null, @SerialName("has_recording") val hasRecording: Boolean = false, @SerialName("has_transcript") val hasTranscript: Boolean = false, val imported: Boolean = false, @SerialName("conversation_id") val conversationId: String? = null)
@Serializable data class MeetSession(val id: String, val route: String = "", @SerialName("route_label") val routeLabel: String = "", @SerialName("created_at") val createdAt: String? = null, val conversation: Conversation? = null)
@Serializable data class ConnectUrl(val url: String)
@Serializable data class UserRow(
    val id: String, val email: String = "", val name: String = "", val role: String = "", @SerialName("staff_id") val staffId: String? = null, @SerialName("staff_name") val staffName: String? = null, @SerialName("is_active") val active: Boolean = true, @SerialName("must_change_password") val mustChange: Boolean = false, val locked: Boolean = false,
    @SerialName("last_login_at") val lastLogin: String? = null,
)
@Serializable data class Role(val id: String, val name: String = "", val description: String = "", val permissions: List<String> = emptyList())
@Serializable data class Users(val items: List<UserRow> = emptyList(), val roles: List<Role> = emptyList())
@Serializable data class PersonRef(val id: String, val name: String = "", val role: String = "")
@Serializable data class StaffRow(val id: String, val kind: String = "employee", val name: String = "", val team: String? = null, @SerialName("is_active") val active: Boolean = true, val aliases: List<String>? = null)
@Serializable data class Criterion(val key: String, val text: String = "", val yes: String? = null, val no: String? = null, val improve: String? = null, val weight: Double? = null)
@Serializable data class RubricParameter(val key: String, val name: String = "", val weight: Double = 0.0, val strong: String? = null, val weak: String? = null, val why: String? = null, val criteria: List<Criterion> = emptyList())
@Serializable data class RubricDefinition(val name: String = "", val scale: Map<String, String> = emptyMap(), val anchors: Map<String, String> = emptyMap(), @SerialName("min_coverage_for_overall") val minimumCoverage: Double = 40.0, val parameters: List<RubricParameter> = emptyList())
@Serializable data class Rubric(
    val id: String, val key: String, val version: Int = 1, val name: String = "", val status: String = "", @SerialName("change_note") val changeNote: String? = null, @SerialName("created_at") val createdAt: String? = null, @SerialName("activated_at") val activatedAt: String? = null, val parameters: List<RubricParameter> = emptyList(),
    val definition: RubricDefinition? = null, val analyses: Int = 0,
)
@Serializable data class Setting(val key: String, val label: String = "", val help: String = "", val type: String = "", val min: Int? = null, val max: Int? = null, val value: JsonElement? = null)
@Serializable data class RiskKind(val kind: String, val label: String = "", val default: String = "medium")
@Serializable data class Settings(val items: List<Setting> = emptyList(), @SerialName("risk_kinds") val riskKinds: List<RiskKind> = emptyList())
@Serializable data class AuditEntry(val id: Long = 0, val at: String = "", val actor: String? = null, val action: String = "", @SerialName("entity_type") val entityType: String? = null, @SerialName("entity_id") val entityId: String? = null, val ip: String? = null, val detail: Map<String, JsonElement> = emptyMap())
@Serializable data class AuditState(val intact: Boolean = false, @SerialName("entries_checked") val checked: Int = 0, @SerialName("first_problem_id") val firstProblem: Long? = null, val message: String = "")
@Serializable data class Notice(val id: String, val kind: String = "", val title: String = "", val body: String = "", @SerialName("conversation_id") val conversationId: String? = null, val read: Boolean = false, @SerialName("created_at") val createdAt: String? = null)
@Serializable data class Notices(val items: List<Notice> = emptyList(), val total: Int = 0, @SerialName("has_more") val hasMore: Boolean = false, val unread: Int = 0)
@Serializable data class WhatsAppLimits(val formats: List<String> = emptyList(), @SerialName("max_images") val maxImages: Int = 12, @SerialName("max_image_mb") val maxImageMb: Int = 0, @SerialName("max_text_mb") val maxTextMb: Int = 0, @SerialName("max_pdf_mb") val maxPdfMb: Int = 0, @SerialName("max_messages") val maxMessages: Int = 0)
@Serializable data class RecordingLimits(val formats: List<String> = emptyList(), @SerialName("max_mb") val maxMb: Int = 0, @SerialName("max_minutes") val maxMinutes: Int = 0)
@Serializable data class FileLimits(val formats: List<String> = emptyList(), @SerialName("max_mb") val maxMb: Int = 0)
@Serializable data class SpeechModel(val id: String, val label: String = "")
@Serializable data class Limits(val whatsapp: WhatsAppLimits = WhatsAppLimits(), val recording: RecordingLimits = RecordingLimits(), val transcript: FileLimits = FileLimits(), val knowledge: FileLimits = FileLimits(), @SerialName("speech_models") val speechModels: List<SpeechModel> = emptyList())
@Serializable data class WorkerState(val running: Boolean = false, @SerialName("last_seen") val lastSeen: String? = null)
@Serializable data class QueueState(val waiting: Int = 0, val running: Int = 0, @SerialName("failed_today") val failedToday: Int = 0)
@Serializable data class ModelState(val name: String = "", val id: String = "", val ready: Boolean = false, val where: String? = null)
@Serializable data class OptionalPart(val name: String = "", val configured: Boolean = false, val note: String = "")
@Serializable data class Memory(val free: Int = 0, val total: Int = 0)
@Serializable data class SystemState(val version: String = "", val environment: String = "", val database: String = "", val worker: WorkerState = WorkerState(), val queue: QueueState = QueueState(), val models: List<ModelState> = emptyList(), val optional: List<OptionalPart> = emptyList(), @SerialName("memory_mb") val memory: Memory = Memory())
@Serializable data class UploadState(val id: String, val size: Long = 0, val received: Long = 0, @SerialName("part_size") val partSize: Int = 4 * 1024 * 1024, val complete: Boolean = false)
