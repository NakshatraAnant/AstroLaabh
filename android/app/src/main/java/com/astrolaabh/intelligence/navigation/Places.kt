package com.astrolaabh.intelligence.navigation

import androidx.compose.runtime.staticCompositionLocalOf
import kotlinx.serialization.Serializable

/** Every screen of the app. */
interface Place

@Serializable data object HomePlace : Place
@Serializable data class ConversationsPlace(val source: String? = null, val attention: Boolean = false, val status: String? = null, val staffId: String? = null, val staffName: String? = null) : Place
@Serializable data object AddPlace : Place
@Serializable data class ActionsPlace(val view: String = "flags", val severity: String? = null, val kind: String? = null, val status: String? = null) : Place
@Serializable data object MorePlace : Place

@Serializable data class UploadPlace(val kind: String) : Place
@Serializable data class SendingPlace(val id: String) : Place
@Serializable data class ConversationPlace(val id: String) : Place
@Serializable data class ReviewPlace(val id: String, val ref: String? = null) : Place
@Serializable data class AnalysisPlace(val id: String, val revision: Int? = null) : Place
@Serializable data class ParameterPlace(val id: String, val key: String, val revision: Int? = null) : Place
@Serializable data class InternalReportPlace(val id: String) : Place
@Serializable data class SummaryPlace(val id: String) : Place
@Serializable data class SummaryEditPlace(val id: String) : Place

@Serializable data object NoticesPlace : Place
@Serializable data class AnalyticsPlace(val view: String = "gaps") : Place
@Serializable data class PeoplePlace(val kind: String) : Place
@Serializable data class PersonPlace(val id: String, val name: String) : Place
@Serializable data object ApprovalsPlace : Place
@Serializable data object MeetPlace : Place
@Serializable data class MeetImportPlace(val record: String, val startedAt: String? = null, val recording: Boolean = false, val transcript: Boolean = false) : Place
@Serializable data object KnowledgePlace : Place
@Serializable data class DocumentPlace(val versionId: String) : Place
@Serializable data class AddDocumentPlace(val documentId: String? = null, val title: String? = null, val category: String? = null) : Place
@Serializable data object QualityPlace : Place
@Serializable data class RunPlace(val id: String) : Place
@Serializable data object CorrectionsPlace : Place
@Serializable data object RubricsPlace : Place
@Serializable data class RubricPlace(val id: String) : Place
@Serializable data class RubricEditPlace(val id: String) : Place
@Serializable data object UsersPlace : Place
@Serializable data object TeamPlace : Place
@Serializable data object SystemSettingsPlace : Place
@Serializable data object SystemStatePlace : Place
@Serializable data object JobsPlace : Place
@Serializable data object AuditPlace : Place
@Serializable data object AccountPlace : Place

class Navigator(val open: (Place) -> Unit, val back: () -> Unit, val replace: (Place) -> Unit)

val LocalNavigator = staticCompositionLocalOf { Navigator({}, {}, {}) }
