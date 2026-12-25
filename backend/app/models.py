"""Database schema. One place, grouped by area. Migrations in backend/migrations create it."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import text as sql
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.db import Base

CHANNELS = ("whatsapp_screenshot", "whatsapp_export", "recording", "meet_recording", "meet_transcript")
TYPES = ("sales", "support", "consultation")
CONVERSATION_STATUS = ("extracting", "needs_review", "analysing", "analysed", "failed")
ROLES_IN_CONVERSATION = ("team", "customer", "system", "unknown")
SCORE_STATUS = ("assessed", "insufficient_context", "not_observable", "requires_verification")
CLAIM_STATUS = ("verified", "supported", "contradicted", "requires_expert_review", "not_verifiable", "insufficient_context")
FINDING_STATUS = ("open", "resolved", "dismissed", "escalated")
FOLLOW_UP_STATUS = ("open", "in_progress", "done", "dismissed")
REPORT_STATUS = ("draft", "in_review", "approved", "rejected")
JOB_STATUS = ("queued", "running", "succeeded", "failed", "cancelled")


def one_of(column: str, values: tuple[str, ...], name: str) -> CheckConstraint:
    return CheckConstraint(f"{column} in ({', '.join(repr(v) for v in values)})", name=name)


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=sql("gen_random_uuid()"))


def fk(target: str, *, null: bool = False, ondelete: str = "CASCADE", index: bool = True) -> Mapped[Any]:
    return mapped_column(UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=null, index=index)


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def when(null: bool = True) -> Mapped[Any]:
    return mapped_column(DateTime(timezone=True), nullable=null)


def json_col(default: str = "{}") -> Mapped[Any]:
    return mapped_column(JSONB, nullable=False, server_default=sql(f"'{default}'::jsonb"), default=dict if default == "{}" else list)


# ---------------------------------------------------------------- identity

class Role(Base):
    """A named set of permissions, for example manager or astrologer."""
    __tablename__ = "roles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class Permission(Base):
    """One thing a role may allow, for example approving customer summaries."""
    __tablename__ = "permissions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class RolePermission(Base):
    """Which role includes which permission."""
    __tablename__ = "role_permissions"
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[str] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)


class Staff(Base):
    """Employees and astrologers whose conversations are analysed. Separate from login accounts."""
    __tablename__ = "staff"
    __table_args__ = (one_of("kind", ("employee", "astrologer"), "kind"),)
    id: Mapped[uuid.UUID] = pk()
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    team: Mapped[str | None] = mapped_column(String(80))
    aliases: Mapped[list[str]] = mapped_column(ARRAY(String(120)), nullable=False, server_default=sql("'{}'"), default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("true"), default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("false"), default=False)
    created_at: Mapped[datetime] = created()


class User(Base):
    """Login accounts. A failed sign-in is counted here, and a disabled account loses access at once."""
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), nullable=False)
    staff_id: Mapped[uuid.UUID | None] = fk("staff.id", null=True, ondelete="SET NULL")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("true"), default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("false"), default=False)
    failed_logins: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql("0"), default=0)
    locked_until: Mapped[datetime | None] = when()
    last_login_at: Mapped[datetime | None] = when()
    created_at: Mapped[datetime] = created()
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)


class RefreshToken(Base):
    """Rotating refresh tokens. Reuse of an old token revokes the whole session family."""
    __tablename__ = "refresh_tokens"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id")
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    device: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[datetime] = created()
    expires_at: Mapped[datetime] = when(False)
    used_at: Mapped[datetime | None] = when()
    revoked_at: Mapped[datetime | None] = when()


# ---------------------------------------------------------------- conversations

class Conversation(Base):
    """One WhatsApp chat, call or consultation, with its state, consent and storage time."""
    __tablename__ = "conversations"
    __table_args__ = (
        one_of("channel", CHANNELS, "channel"), one_of("type", TYPES, "type"), one_of("status", CONVERSATION_STATUS, "status"),
        one_of("staff_attribution", ("confirmed", "suggested", "unknown"), "staff_attribution"),
        Index("ix_conversations_status_created", "status", "created_at"),
        Index("ix_conversations_occurred", "occurred_at"),
    )
    id: Mapped[uuid.UUID] = pk()
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'extracting'"), default="extracting")
    staff_id: Mapped[uuid.UUID | None] = fk("staff.id", null=True, ondelete="SET NULL")
    staff_attribution: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'unknown'"), default="unknown")
    staff_label: Mapped[str | None] = mapped_column(String(120))
    customer_label: Mapped[str | None] = mapped_column(String(120))
    occurred_at: Mapped[datetime | None] = when()
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("false"), default=False)
    consent_note: Mapped[str | None] = mapped_column(String(300))
    input_quality: Mapped[dict] = json_col()
    options: Mapped[dict] = json_col()
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("false"), default=False)
    retain_until: Mapped[datetime | None] = when()
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    staff: Mapped[Staff | None] = relationship(lazy="joined")


class Media(Base):
    """The original files. The content is stored encrypted outside the database; this row holds its key and checksum."""
    __tablename__ = "conversation_media"
    __table_args__ = (one_of("kind", ("image", "pdf", "text", "audio", "video", "transcript"), "kind"),)
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    original_name: Mapped[str] = mapped_column(String(200), nullable=False)
    mime: Mapped[str] = mapped_column(String(100), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql("0"), default=0)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    meta: Mapped[dict] = json_col()
    created_at: Mapped[datetime] = created()


class Upload(Base):
    """A file being sent in parts, so a phone can continue after losing its connection. Parts are encrypted like all files."""
    __tablename__ = "uploads"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id")
    file_name: Mapped[str] = mapped_column(String(200), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    received: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=sql("0"), default=0)
    parts: Mapped[list] = json_col("[]")
    conversation_id: Mapped[uuid.UUID | None] = fk("conversations.id", null=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = created()


class Utterance(Base):
    """One WhatsApp message or one transcript passage. References (M1, M2...) never change once given."""
    __tablename__ = "utterances"
    __table_args__ = (
        UniqueConstraint("conversation_id", "ref"), one_of("role", ROLES_IN_CONVERSATION, "role"),
        Index("ix_utterances_conversation_seq", "conversation_id", "seq"),
    )
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id", index=False)
    media_id: Mapped[uuid.UUID | None] = fk("conversation_media.id", null=True, ondelete="SET NULL")
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    ref: Mapped[str] = mapped_column(String(12), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    speaker: Mapped[str | None] = mapped_column(String(120))
    speaker_confidence: Mapped[float | None] = mapped_column(Float)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    sent_at: Mapped[datetime | None] = when()
    time_text: Mapped[str | None] = mapped_column(String(40))
    start_ms: Mapped[int | None] = mapped_column(Integer)
    end_ms: Mapped[int | None] = mapped_column(Integer)
    flags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, server_default=sql("'{}'"), default=list)
    meta: Mapped[dict] = json_col()
    edited_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    edited_at: Mapped[datetime | None] = when()


class Transcript(Base):
    """How a recording was turned into text: models, language, audio quality."""
    __tablename__ = "transcripts"
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    source: Mapped[str] = mapped_column(String(20), nullable=False)  # speech_recognition | provided
    language: Mapped[str | None] = mapped_column(String(20))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    asr_model: Mapped[str | None] = mapped_column(String(80))
    diarization: Mapped[str | None] = mapped_column(String(80))
    audio_quality: Mapped[dict] = json_col()
    timings: Mapped[dict] = json_col()
    created_at: Mapped[datetime] = created()


class Job(Base):
    """Work for the background worker: reading, transcribing, analysing, importing, testing. Survives a restart."""
    __tablename__ = "processing_jobs"
    __table_args__ = (one_of("status", JOB_STATUS, "status"), Index("ix_jobs_queue", "status", "run_after"))
    id: Mapped[uuid.UUID] = pk()
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    conversation_id: Mapped[uuid.UUID | None] = fk("conversations.id", null=True)
    payload: Mapped[dict] = json_col()
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'queued'"), default="queued")
    stage: Mapped[str | None] = mapped_column(String(120))
    progress: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql("0"), default=0)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql("0"), default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql("3"), default=3)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    worker: Mapped[str | None] = mapped_column(String(80))
    heartbeat_at: Mapped[datetime | None] = when()
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict] = json_col()
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = created()
    started_at: Mapped[datetime | None] = when()
    finished_at: Mapped[datetime | None] = when()


# ---------------------------------------------------------------- evaluation

class RubricVersion(Base):
    """Rubrics are never edited in place; each change is a new version, so old scores keep their meaning."""
    __tablename__ = "rubric_versions"
    __table_args__ = (
        UniqueConstraint("rubric_key", "version"), one_of("status", ("draft", "active", "retired"), "status"),
        Index("uq_rubric_versions_active", "rubric_key", unique=True, postgresql_where=sql("status = 'active'")),
    )
    id: Mapped[uuid.UUID] = pk()
    rubric_key: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    definition: Mapped[dict] = json_col()
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    change_note: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()
    activated_at: Mapped[datetime | None] = when()


class ModelVersion(Base):
    """Which AI model and file produced a result."""
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("model_key", "fingerprint"),)
    id: Mapped[uuid.UUID] = pk()
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    model_key: Mapped[str] = mapped_column(String(80), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[dict] = json_col()
    first_used_at: Mapped[datetime] = created()


class Analysis(Base):
    """One run of the analysis. Re-running creates a new revision; earlier ones are kept."""
    __tablename__ = "analyses"
    __table_args__ = (
        UniqueConstraint("conversation_id", "revision"),
        Index("uq_analyses_current", "conversation_id", unique=True, postgresql_where=sql("is_current")),
    )
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("true"), default=True)
    rubric_version_id: Mapped[uuid.UUID] = fk("rubric_versions.id", ondelete="RESTRICT")
    model_version_id: Mapped[uuid.UUID | None] = fk("model_versions.id", null=True, ondelete="RESTRICT", index=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Float)
    evidence_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    needs_attention: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("false"), default=False)
    attention_reasons: Mapped[list] = json_col("[]")
    facts: Mapped[dict] = json_col()
    limits: Mapped[list] = json_col("[]")
    timings: Mapped[dict] = json_col()
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()


class Score(Base):
    """The score of one rubric parameter. The AI's own score stays in ai_score when a person corrects it."""
    __tablename__ = "evaluation_scores"
    __table_args__ = (
        UniqueConstraint("analysis_id", "parameter_key"), one_of("status", SCORE_STATUS, "status"),
        CheckConstraint("score is null or score between 1 and 5", name="score_range"),
        CheckConstraint("(status = 'assessed') = (score is not null)", name="score_only_when_assessed"),
    )
    id: Mapped[uuid.UUID] = pk()
    analysis_id: Mapped[uuid.UUID] = fk("analyses.id")
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    parameter_key: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[int | None] = mapped_column(Integer)
    ai_score: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float | None] = mapped_column(Float)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    improvement: Mapped[str | None] = mapped_column(Text)
    criteria: Mapped[list] = json_col("[]")


class Evidence(Base):
    """Links a finding to the exact message or transcript passage. Quotes are copied from the source, never written by a model."""
    __tablename__ = "evidence_references"
    __table_args__ = (Index("ix_evidence_owner", "owner_type", "owner_id"),)
    id: Mapped[uuid.UUID] = pk()
    analysis_id: Mapped[uuid.UUID] = fk("analyses.id")
    owner_type: Mapped[str] = mapped_column(String(20), nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    utterance_id: Mapped[uuid.UUID | None] = fk("utterances.id", null=True, ondelete="SET NULL")
    ref: Mapped[str] = mapped_column(String(12), nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)


class Question(Base):
    """Questions the customer asked, and whether they were answered."""
    __tablename__ = "customer_questions"
    __table_args__ = (one_of("status", ("answered", "partly", "unanswered", "unclear"), "status"),)
    id: Mapped[uuid.UUID] = pk()
    analysis_id: Mapped[uuid.UUID] = fk("analyses.id")
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    ref: Mapped[str] = mapped_column(String(12), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(String(32), nullable=False, server_default=sql("'other'"), default="other")
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    answer_ref: Mapped[str | None] = mapped_column(String(12))
    note: Mapped[str | None] = mapped_column(Text)


class Claim(Base):
    """Statements about products, remedies and policies, with their verification status and an expert's decision."""
    __tablename__ = "product_claims"
    __table_args__ = (one_of("status", CLAIM_STATUS, "status"),)
    id: Mapped[uuid.UUID] = pk()
    analysis_id: Mapped[uuid.UUID] = fk("analyses.id")
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    ref: Mapped[str] = mapped_column(String(12), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str | None] = mapped_column(String(80))
    topic: Mapped[str] = mapped_column(String(32), nullable=False)
    stated_value: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    expert_decision: Mapped[str | None] = mapped_column(String(32))
    expert_reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    decided_at: Mapped[datetime | None] = when()


class Verification(Base):
    """What each claim was checked against. Kept even after the knowledge document changes."""
    __tablename__ = "verification_results"
    id: Mapped[uuid.UUID] = pk()
    claim_id: Mapped[uuid.UUID] = fk("product_claims.id")
    method: Mapped[str] = mapped_column(String(24), nullable=False)  # structured | text | rule | none
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    knowledge_version_id: Mapped[uuid.UUID | None] = fk("knowledge_versions.id", null=True, ondelete="SET NULL")
    source_title: Mapped[str | None] = mapped_column(String(200))
    source_excerpt: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[dict] = json_col()
    created_at: Mapped[datetime] = created()


class Finding(Base):
    """Risks and missed opportunities raised by an analysis, with a human resolution trail."""
    __tablename__ = "risk_flags"
    __table_args__ = (
        one_of("category", ("risk", "opportunity"), "category"), one_of("severity", ("low", "medium", "high"), "severity"),
        one_of("status", FINDING_STATUS, "status"), Index("ix_risk_flags_open", "status", "severity"),
    )
    id: Mapped[uuid.UUID] = pk()
    analysis_id: Mapped[uuid.UUID] = fk("analyses.id")
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    kind: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'open'"), default="open")
    resolution_reason: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    resolved_at: Mapped[datetime | None] = when()
    created_at: Mapped[datetime] = created()


class FollowUp(Base):
    """Tasks that follow from a conversation, with a person, a priority and a due date."""
    __tablename__ = "follow_up_actions"
    __table_args__ = (one_of("status", FOLLOW_UP_STATUS, "status"), one_of("priority", ("low", "medium", "high"), "priority"))
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    analysis_id: Mapped[uuid.UUID | None] = fk("analyses.id", null=True)
    source: Mapped[str] = mapped_column(String(8), nullable=False, server_default=sql("'ai'"), default="ai")
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'open'"), default="open")
    due_at: Mapped[datetime | None] = when()
    assigned_to: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    note: Mapped[str | None] = mapped_column(Text)
    closed_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    closed_at: Mapped[datetime | None] = when()
    created_at: Mapped[datetime] = created()


class ReviewerFeedback(Base):
    """Human corrections. The original AI value is preserved; approved items become evaluation examples."""
    __tablename__ = "reviewer_feedback"
    __table_args__ = (one_of("dataset_status", ("pending", "approved", "rejected"), "dataset_status"),)
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    analysis_id: Mapped[uuid.UUID | None] = fk("analyses.id", null=True)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    original: Mapped[dict] = json_col()
    corrected: Mapped[dict] = json_col()
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer_id: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    dataset_status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'pending'"), default="pending")
    dataset_decided_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()


# ---------------------------------------------------------------- knowledge

class KnowledgeDocument(Base):
    """A reference document. Its content lives in versions."""
    __tablename__ = "knowledge_documents"
    id: Mapped[uuid.UUID] = pk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql("false"), default=False)
    archived_at: Mapped[datetime | None] = when()
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()


class KnowledgeVersion(Base):
    """One version of a document. Only approved versions are used to check statements."""
    __tablename__ = "knowledge_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version"),
        one_of("status", ("extracting", "in_review", "approved", "rejected", "superseded", "failed"), "status"),
        Index("uq_knowledge_versions_approved", "document_id", unique=True, postgresql_where=sql("status = 'approved'")),
    )
    id: Mapped[uuid.UUID] = pk()
    document_id: Mapped[uuid.UUID] = fk("knowledge_documents.id")
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    file_name: Mapped[str] = mapped_column(String(200), nullable=False)
    mime: Mapped[str] = mapped_column(String(100), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    issues: Mapped[list] = json_col("[]")
    stats: Mapped[dict] = json_col()
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    reviewed_at: Mapped[datetime | None] = when()
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()
    document: Mapped[KnowledgeDocument] = relationship(lazy="joined")


class KnowledgeChunk(Base):
    """Passages of an approved document, with search vectors."""
    __tablename__ = "knowledge_chunks"
    id: Mapped[uuid.UUID] = pk()
    version_id: Mapped[uuid.UUID] = fk("knowledge_versions.id")
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    heading: Mapped[str | None] = mapped_column(String(300))
    location: Mapped[str | None] = mapped_column(String(80))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary)  # float32 vector, normalised


class Product(Base):
    """Products read from an approved catalogue."""
    __tablename__ = "product_catalogue"
    __table_args__ = (UniqueConstraint("version_id", "sku"),)
    id: Mapped[uuid.UUID] = pk()
    version_id: Mapped[uuid.UUID] = fk("knowledge_versions.id")
    sku: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    gemstone: Mapped[str | None] = mapped_column(String(48), index=True)
    price_inr: Mapped[float | None] = mapped_column(Float)
    price_unit: Mapped[str | None] = mapped_column(String(24))
    availability: Mapped[str | None] = mapped_column(String(40))
    url: Mapped[str | None] = mapped_column(String(500))
    attributes: Mapped[dict] = json_col()


class ApprovedFact(Base):
    """A single checkable statement from approved knowledge, for example blue sapphire / finger / middle."""
    __tablename__ = "approved_facts"
    __table_args__ = (Index("ix_approved_facts_lookup", "subject", "attribute"),)
    id: Mapped[uuid.UUID] = pk()
    version_id: Mapped[uuid.UUID] = fk("knowledge_versions.id")
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    attribute: Mapped[str] = mapped_column(String(48), nullable=False)
    values: Mapped[list] = json_col("[]")
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str | None] = mapped_column(String(80))


# ---------------------------------------------------------------- reports

class CustomerReport(Base):
    """The customer's summary of a consultation. It holds no scores or internal comments."""
    __tablename__ = "customer_reports"
    __table_args__ = (UniqueConstraint("conversation_id", "revision"), one_of("status", REPORT_STATUS, "status"))
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = fk("conversations.id")
    analysis_id: Mapped[uuid.UUID | None] = fk("analyses.id", null=True, ondelete="SET NULL")
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=sql("'draft'"), default="draft")
    content: Mapped[dict] = json_col()
    ai_content: Mapped[dict] = json_col()
    checks: Mapped[list] = json_col("[]")
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql("1"), default=1)
    updated_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_at: Mapped[datetime] = created()


class ReportApproval(Base):
    """Every step of a customer summary: submitted, approved, sent back or reopened, by whom and why."""
    __tablename__ = "report_approvals"
    id: Mapped[uuid.UUID] = pk()
    report_id: Mapped[uuid.UUID] = fk("customer_reports.id")
    action: Mapped[str] = mapped_column(String(16), nullable=False)  # submitted | approved | rejected | reopened
    note: Mapped[str | None] = mapped_column(Text)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    acknowledged: Mapped[list] = json_col("[]")
    actor_id: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()


# ---------------------------------------------------------------- quality testing and operations

class EvaluationDataset(Base):
    """A version of a labelled test set."""
    __tablename__ = "evaluation_datasets"
    __table_args__ = (UniqueConstraint("name", "version"),)
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    case_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = created()


class EvaluationRun(Base):
    """One run of a test set, with every check and the versions it ran against."""
    __tablename__ = "evaluation_runs"
    id: Mapped[uuid.UUID] = pk()
    dataset_id: Mapped[uuid.UUID] = fk("evaluation_datasets.id")
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    trigger: Mapped[str] = mapped_column(String(60), nullable=False)
    config: Mapped[dict] = json_col()
    metrics: Mapped[dict] = json_col()
    cases: Mapped[list] = json_col("[]")
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    started_at: Mapped[datetime] = created()
    finished_at: Mapped[datetime | None] = when()


class MeetSession(Base):
    """A Google Meet consultation and how its recording or transcript reached the platform."""
    __tablename__ = "meet_sessions"
    id: Mapped[uuid.UUID] = pk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    meeting_code: Mapped[str | None] = mapped_column(String(40))
    conference_record: Mapped[str | None] = mapped_column(String(120), unique=True)
    route: Mapped[str] = mapped_column(String(32), nullable=False)  # workspace_api | uploaded_recording | uploaded_transcript | desktop_capture
    conversation_id: Mapped[uuid.UUID | None] = fk("conversations.id", null=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    detail: Mapped[dict] = json_col()
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    created_at: Mapped[datetime] = created()


class Integration(Base):
    """Encrypted credentials for optional outside services such as Google Workspace."""
    __tablename__ = "integrations"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    secret: Mapped[bytes | None] = mapped_column(LargeBinary)
    detail: Mapped[dict] = json_col()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class Notification(Base):
    """Notices for one person."""
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_inbox", "user_id", "read_at", "created_at"),)
    __mapper_args__ = {"eager_defaults": False}  # reading the new row back would fail when it is addressed to someone else
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", index=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    conversation_id: Mapped[uuid.UUID | None] = fk("conversations.id", null=True)
    read_at: Mapped[datetime | None] = when()
    created_at: Mapped[datetime] = created()


class AuditLog(Base):
    """Append-only. Each row stores the hash of the row before it, so edits and deletions are detectable."""
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"), Index("ix_audit_at", "at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = when(False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actor: Mapped[str] = mapped_column(String(160), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    ip: Mapped[str | None] = mapped_column(String(64))
    detail: Mapped[dict] = json_col()
    previous_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)


class SystemSetting(Base):
    """Settings an administrator can change in the app."""
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL", index=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
