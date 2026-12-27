# Database

PostgreSQL 16 holds everything except the uploaded files. Those are stored encrypted in a folder, and the database keeps their keys and checksums. The schema is created by numbered migrations in `backend/migrations/versions`, never by hand.

## How the areas fit together

```mermaid
erDiagram
    direction LR
    roles ||--o{ users : "has"
    roles }o--o{ permissions : "role_permissions"
    staff |o--o{ users : "signs in as"
    users ||--o{ conversations : "uploaded"
    staff |o--o{ conversations : "took part in"
    conversations ||--o{ conversation_media : "original files"
    conversations ||--o{ utterances : "messages"
    conversations ||--o| transcripts : "made by"
    conversations ||--o{ processing_jobs : "work"
    conversations ||--o{ analyses : "revisions"
```

One analysis and what hangs on it:

```mermaid
erDiagram
    direction LR
    rubric_versions ||--o{ analyses : "scored with"
    model_versions |o--o{ analyses : "made with"
    analyses ||--o{ evaluation_scores : "one per parameter"
    analyses ||--o{ customer_questions : "asked"
    analyses ||--o{ product_claims : "stated"
    analyses ||--o{ risk_flags : "raised"
    analyses ||--o{ evidence_references : "points to messages"
    utterances ||--o{ evidence_references : "is quoted by"
    conversations ||--o{ follow_up_actions : "leads to"
    conversations ||--o{ customer_reports : "summary for the customer"
    customer_reports ||--o{ report_approvals : "steps"
```

Approved knowledge and quality tests:

```mermaid
erDiagram
    direction LR
    knowledge_documents ||--o{ knowledge_versions : "versions"
    knowledge_versions ||--o{ knowledge_chunks : "searchable passages"
    knowledge_versions ||--o{ product_catalogue : "products"
    knowledge_versions ||--o{ approved_facts : "checkable statements"
    knowledge_versions |o--o{ verification_results : "reference"
    product_claims ||--o{ verification_results : "checked against"
    evaluation_datasets ||--o{ evaluation_runs : "test runs"
```

## Decisions

| Decision | Reason |
|---|---|
| Rubrics are never edited in place | Every change is a new version. A score always points to the version it was given with, so old scores keep their meaning. |
| An analysis is never overwritten | Running it again creates a new revision. Decisions people already made are carried over. |
| The AI's score stays next to the corrected one | `ai_score` keeps the original when a reviewer changes `score`, with the reason. |
| Evidence is a link to a message, not a copy written by a model | A message reference such as M12 never changes once given, also when text is corrected or a message is removed. |
| Knowledge has versions with a status | Only `approved` versions are used for checking. Older versions stay, so an old verification can still be explained. |
| No customer table | A conversation keeps only a short label, such as a first name or an order number. Phone numbers that WhatsApp shows instead of a name are masked. |
| The job queue lives in the database | Nothing is lost when a process stops, and no extra service is needed. |

## Access rules inside the database

The server connects as `astro_app`, a role that owns nothing. It cannot change tables, access rules or the audit history. At the start of every transaction it states who is asking, and PostgreSQL applies that to every query:

- `all`: managers, reviewers and administrators, and the background worker.
- `own`: people who see only conversations they uploaded or took part in.
- `none`: the default. Without a stated person nothing is visible.

Row-level security covers conversations and everything that belongs to one: files, messages, transcripts, analyses, scores, questions, claims, risks, follow-ups, corrections and customer summaries. It also covers notices and unfinished uploads. A forgotten filter in the server code therefore cannot reveal somebody else's conversation.

`audit_logs` can only be added to. A trigger refuses changes and deletions, also for the owner of the tables. Each entry contains the hash of the one before it, so a gap or a change can be found with “Check the history” in the app or `GET /audit/verify`.

## States

| What | States | Who moves it on |
|---|---|---|
| Conversation | `extracting` → `needs_review` → `analysing` → `analysed`, or `failed` | Worker. From `needs_review` only a person |
| Job | `queued` → `running` → `succeeded`, `failed` or `cancelled` | Worker. A person can cancel or repeat |
| Parameter | `assessed`, `insufficient_context`, `not_observable`, `requires_verification` | Analysis, reviewer |
| Statement | `verified`, `supported`, `contradicted`, `requires_expert_review`, `not_verifiable`, `insufficient_context` | Analysis, expert |
| Risk | `open`, `resolved`, `dismissed`, `escalated`, always with a reason | Manager, reviewer |
| Follow-up | `open`, `in_progress`, `done`, `dismissed` | The person it was given to |
| Customer summary | `draft` → `in_review` → `approved`, or `rejected` and back | Editor submits, manager or expert approves |
| Document version | waits for approval → `approved`, or rejected, replaced, archived | Manager or expert |

```mermaid
stateDiagram-v2
    [*] --> draft: analysis of a consultation
    draft --> in_review: submit, blocked by internal words
    in_review --> approved: every open point confirmed
    in_review --> rejected: with a reason
    rejected --> in_review: after editing
    approved --> draft: reopened as a new version
    approved --> [*]: PDF and text can be shared
```

An approval stores who approved, when, which points were confirmed, and the SHA-256 of exactly this text.

## Life of the data

| Moment | What happens |
|---|---|
| Upload | The file is checked, encrypted and stored. The database keeps its key, size and checksum. A second upload of the same file is noticed |
| Reading | Messages get a number that never changes. The first reading stays beside every correction |
| Analysis | A new revision. Earlier ones stay |
| Decisions | Stored with person, time and reason, and written into the audit history |
| Use | Quality tests keep message numbers and results, never wording |
| End of the storage time (365 days unless changed, 7 to 3,650 possible) | The worker deletes files, messages, results, summaries and tasks |
| Deletion by a person | The same at once, with a reason |
| Afterwards | The audit history keeps that a conversation was deleted, by whom and why, without its content. Copies in backups disappear when these backups are removed, after 14 days with the standard setting |

Deletion was tested automatically (`test_delete_removes_everything_but_the_audit_entry`, `test_expired_conversations_are_deleted_with_their_files`) and seen in the [live walk](results/server-walk.json): afterwards the stored file was gone and the conversation answered 404.

## Migrations

| Number | Content |
|---|---|
| 0001 | All tables, checks and indexes |
| 0002 | Row-level security, the append-only audit history and the rights of `astro_app` |
| 0003 | File uploads in parts |
| 0004 | Removes a customer table that was never used |

Apply them from `backend` with `python -m alembic upgrade head`. The start scripts do this by themselves.

## Tables

<!-- begin: tables (written by python -m app.reference) -->

37 tables.

### audit_logs

Append-only. Each row stores the hash of the row before it, so edits and deletions are detectable.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | bigint | yes | primary key |
| `at` | datetime | yes |  |
| `actor_id` | uuid |  |  |
| `actor` | varchar(160) | yes |  |
| `action` | varchar(64) | yes |  |
| `entity_type` | varchar(40) |  |  |
| `entity_id` | varchar(64) |  |  |
| `ip` | varchar(64) |  |  |
| `detail` | jsonb | yes |  |
| `previous_hash` | varchar(64) | yes |  |
| `hash` | varchar(64) | yes |  |

### evaluation_datasets

A version of a labelled test set.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `name` | varchar(80) | yes |  |
| `version` | varchar(40) | yes |  |
| `description` | text | yes |  |
| `is_synthetic` | boolean | yes |  |
| `case_count` | integer | yes |  |
| `created_at` | datetime | yes |  |

### integrations

Encrypted credentials for optional outside services such as Google Workspace.

| Column | Type | Required | Notes |
|---|---|---|---|
| `key` | varchar(40) | yes | primary key |
| `status` | varchar(24) | yes |  |
| `secret` | blob |  |  |
| `detail` | jsonb | yes |  |
| `updated_at` | datetime | yes |  |

### model_versions

Which AI model and file produced a result.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `kind` | varchar(20) | yes |  |
| `model_key` | varchar(80) | yes |  |
| `fingerprint` | varchar(80) | yes |  |
| `details` | jsonb | yes |  |
| `first_used_at` | datetime | yes |  |

### permissions

One thing a role may allow, for example approving customer summaries.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | varchar(64) | yes | primary key |
| `description` | text | yes |  |

### roles

A named set of permissions, for example manager or astrologer.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | varchar(32) | yes | primary key |
| `name` | varchar(80) | yes |  |
| `description` | text | yes |  |

### staff

Employees and astrologers whose conversations are analysed. Separate from login accounts.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `kind` | varchar(16) | yes |  |
| `display_name` | varchar(120) | yes |  |
| `team` | varchar(80) |  |  |
| `aliases` | array | yes |  |
| `is_active` | boolean | yes |  |
| `is_demo` | boolean | yes |  |
| `created_at` | datetime | yes |  |

### role_permissions

Which role includes which permission.

| Column | Type | Required | Notes |
|---|---|---|---|
| `role_id` | varchar(32) | yes | primary key, → `roles.id` |
| `permission_id` | varchar(64) | yes | primary key, → `permissions.id` |

### users

Login accounts. A failed sign-in is counted here, and a disabled account loses access at once.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `email` | varchar(254) | yes | unique |
| `full_name` | varchar(120) | yes |  |
| `password_hash` | text | yes |  |
| `role_id` | varchar(32) | yes | → `roles.id` |
| `staff_id` | uuid |  | → `staff.id` |
| `is_active` | boolean | yes |  |
| `must_change_password` | boolean | yes |  |
| `failed_logins` | integer | yes |  |
| `locked_until` | datetime |  |  |
| `last_login_at` | datetime |  |  |
| `created_at` | datetime | yes |  |

### conversations

One WhatsApp chat, call or consultation, with its state, consent and storage time.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `channel` | varchar(32) | yes |  |
| `type` | varchar(16) | yes |  |
| `title` | varchar(200) | yes |  |
| `status` | varchar(16) | yes |  |
| `staff_id` | uuid |  | → `staff.id` |
| `staff_attribution` | varchar(16) | yes |  |
| `staff_label` | varchar(120) |  |  |
| `customer_label` | varchar(120) |  |  |
| `occurred_at` | datetime |  |  |
| `consent_confirmed` | boolean | yes |  |
| `consent_note` | varchar(300) |  |  |
| `input_quality` | jsonb | yes |  |
| `options` | jsonb | yes |  |
| `is_demo` | boolean | yes |  |
| `retain_until` | datetime |  |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |
| `updated_at` | datetime | yes |  |

### evaluation_runs

One run of a test set, with every check and the versions it ran against.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `dataset_id` | uuid | yes | → `evaluation_datasets.id` |
| `status` | varchar(16) | yes |  |
| `trigger` | varchar(60) | yes |  |
| `config` | jsonb | yes |  |
| `metrics` | jsonb | yes |  |
| `cases` | jsonb | yes |  |
| `created_by` | uuid |  | → `users.id` |
| `started_at` | datetime | yes |  |
| `finished_at` | datetime |  |  |

### knowledge_documents

A reference document. Its content lives in versions.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `title` | varchar(200) | yes |  |
| `category` | varchar(40) | yes |  |
| `is_sample` | boolean | yes |  |
| `archived_at` | datetime |  |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |

### refresh_tokens

Rotating refresh tokens. Reuse of an old token revokes the whole session family.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `user_id` | uuid | yes | → `users.id` |
| `session_id` | uuid | yes |  |
| `token_hash` | varchar(64) | yes | unique |
| `device` | varchar(160) |  |  |
| `created_at` | datetime | yes |  |
| `expires_at` | datetime | yes |  |
| `used_at` | datetime |  |  |
| `revoked_at` | datetime |  |  |

### rubric_versions

Rubrics are never edited in place; each change is a new version, so old scores keep their meaning.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `rubric_key` | varchar(32) | yes |  |
| `version` | integer | yes |  |
| `name` | varchar(120) | yes |  |
| `definition` | jsonb | yes |  |
| `status` | varchar(16) | yes |  |
| `change_note` | text | yes |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |
| `activated_at` | datetime |  |  |

### system_settings

Settings an administrator can change in the app.

| Column | Type | Required | Notes |
|---|---|---|---|
| `key` | varchar(60) | yes | primary key |
| `value` | jsonb | yes |  |
| `updated_by` | uuid |  | → `users.id` |
| `updated_at` | datetime | yes |  |

### analyses

One run of the analysis. Re-running creates a new revision; earlier ones are kept.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `revision` | integer | yes |  |
| `is_current` | boolean | yes |  |
| `rubric_version_id` | uuid | yes | → `rubric_versions.id` |
| `model_version_id` | uuid |  | → `model_versions.id` |
| `prompt_version` | varchar(40) | yes |  |
| `overall_score` | float |  |  |
| `evidence_coverage` | float | yes |  |
| `confidence` | float |  |  |
| `needs_attention` | boolean | yes |  |
| `attention_reasons` | jsonb | yes |  |
| `facts` | jsonb | yes |  |
| `limits` | jsonb | yes |  |
| `timings` | jsonb | yes |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |

### conversation_media

The original files. The content is stored encrypted outside the database; this row holds its key and checksum.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `kind` | varchar(16) | yes |  |
| `original_name` | varchar(200) | yes |  |
| `mime` | varchar(100) | yes |  |
| `size` | bigint | yes |  |
| `sha256` | varchar(64) | yes |  |
| `storage_key` | varchar(80) | yes |  |
| `position` | integer | yes |  |
| `duration_ms` | integer |  |  |
| `meta` | jsonb | yes |  |
| `created_at` | datetime | yes |  |

### knowledge_versions

One version of a document. Only approved versions are used to check statements.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `document_id` | uuid | yes | → `knowledge_documents.id` |
| `version` | integer | yes |  |
| `status` | varchar(16) | yes |  |
| `file_name` | varchar(200) | yes |  |
| `mime` | varchar(100) | yes |  |
| `size` | bigint | yes |  |
| `sha256` | varchar(64) | yes |  |
| `storage_key` | varchar(80) | yes |  |
| `issues` | jsonb | yes |  |
| `stats` | jsonb | yes |  |
| `review_note` | text |  |  |
| `reviewed_by` | uuid |  | → `users.id` |
| `reviewed_at` | datetime |  |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |

### meet_sessions

A Google Meet consultation and how its recording or transcript reached the platform.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `title` | varchar(200) | yes |  |
| `meeting_code` | varchar(40) |  |  |
| `conference_record` | varchar(120) |  | unique |
| `route` | varchar(32) | yes |  |
| `conversation_id` | uuid |  | → `conversations.id` |
| `status` | varchar(24) | yes |  |
| `detail` | jsonb | yes |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |

### notifications

Notices for one person.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `user_id` | uuid | yes | → `users.id` |
| `kind` | varchar(40) | yes |  |
| `title` | varchar(200) | yes |  |
| `body` | text | yes |  |
| `conversation_id` | uuid |  | → `conversations.id` |
| `read_at` | datetime |  |  |
| `created_at` | datetime | yes |  |

### processing_jobs

Work for the background worker: reading, transcribing, analysing, importing, testing. Survives a restart.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `kind` | varchar(32) | yes |  |
| `conversation_id` | uuid |  | → `conversations.id` |
| `payload` | jsonb | yes |  |
| `status` | varchar(16) | yes |  |
| `stage` | varchar(120) |  |  |
| `progress` | integer | yes |  |
| `attempts` | integer | yes |  |
| `max_attempts` | integer | yes |  |
| `run_after` | datetime | yes |  |
| `idempotency_key` | varchar(120) |  | unique |
| `worker` | varchar(80) |  |  |
| `heartbeat_at` | datetime |  |  |
| `error_code` | varchar(60) |  |  |
| `error_message` | text |  |  |
| `result` | jsonb | yes |  |
| `created_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |
| `started_at` | datetime |  |  |
| `finished_at` | datetime |  |  |

### transcripts

How a recording was turned into text: models, language, audio quality.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `source` | varchar(20) | yes |  |
| `language` | varchar(20) |  |  |
| `duration_ms` | integer |  |  |
| `asr_model` | varchar(80) |  |  |
| `diarization` | varchar(80) |  |  |
| `audio_quality` | jsonb | yes |  |
| `timings` | jsonb | yes |  |
| `created_at` | datetime | yes |  |

### uploads

A file being sent in parts, so a phone can continue after losing its connection. Parts are encrypted like all files.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `user_id` | uuid | yes | → `users.id` |
| `file_name` | varchar(200) | yes |  |
| `size` | bigint | yes |  |
| `received` | bigint | yes |  |
| `parts` | jsonb | yes |  |
| `conversation_id` | uuid |  | → `conversations.id` |
| `created_at` | datetime | yes |  |

### approved_facts

A single checkable statement from approved knowledge, for example blue sapphire / finger / middle.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `version_id` | uuid | yes | → `knowledge_versions.id` |
| `subject` | varchar(80) | yes |  |
| `attribute` | varchar(48) | yes |  |
| `values` | jsonb | yes |  |
| `source_text` | text | yes |  |
| `location` | varchar(80) |  |  |

### customer_questions

Questions the customer asked, and whether they were answered.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `analysis_id` | uuid | yes | → `analyses.id` |
| `position` | integer | yes |  |
| `ref` | varchar(12) | yes |  |
| `text` | text | yes |  |
| `topic` | varchar(32) | yes |  |
| `status` | varchar(16) | yes |  |
| `answer_ref` | varchar(12) |  |  |
| `note` | text |  |  |

### customer_reports

The customer's summary of a consultation. It holds no scores or internal comments.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `analysis_id` | uuid |  | → `analyses.id` |
| `revision` | integer | yes |  |
| `status` | varchar(16) | yes |  |
| `content` | jsonb | yes |  |
| `ai_content` | jsonb | yes |  |
| `checks` | jsonb | yes |  |
| `lock_version` | integer | yes |  |
| `updated_by` | uuid |  | → `users.id` |
| `updated_at` | datetime | yes |  |
| `created_at` | datetime | yes |  |

### evaluation_scores

The score of one rubric parameter. The AI's own score stays in ai_score when a person corrects it.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `analysis_id` | uuid | yes | → `analyses.id` |
| `position` | integer | yes |  |
| `parameter_key` | varchar(48) | yes |  |
| `name` | varchar(120) | yes |  |
| `weight` | float | yes |  |
| `status` | varchar(32) | yes |  |
| `score` | integer |  |  |
| `ai_score` | integer |  |  |
| `confidence` | float |  |  |
| `explanation` | text | yes |  |
| `improvement` | text |  |  |
| `criteria` | jsonb | yes |  |

### follow_up_actions

Tasks that follow from a conversation, with a person, a priority and a due date.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `analysis_id` | uuid |  | → `analyses.id` |
| `source` | varchar(8) | yes |  |
| `kind` | varchar(40) | yes |  |
| `title` | varchar(200) | yes |  |
| `detail` | text | yes |  |
| `priority` | varchar(8) | yes |  |
| `status` | varchar(16) | yes |  |
| `due_at` | datetime |  |  |
| `assigned_to` | uuid |  | → `users.id` |
| `note` | text |  |  |
| `closed_by` | uuid |  | → `users.id` |
| `closed_at` | datetime |  |  |
| `created_at` | datetime | yes |  |

### knowledge_chunks

Passages of an approved document, with search vectors.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `version_id` | uuid | yes | → `knowledge_versions.id` |
| `seq` | integer | yes |  |
| `heading` | varchar(300) |  |  |
| `location` | varchar(80) |  |  |
| `text` | text | yes |  |
| `embedding` | blob |  |  |

### product_catalogue

Products read from an approved catalogue.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `version_id` | uuid | yes | → `knowledge_versions.id` |
| `sku` | varchar(60) | yes |  |
| `name` | varchar(200) | yes |  |
| `gemstone` | varchar(48) |  |  |
| `price_inr` | float |  |  |
| `price_unit` | varchar(24) |  |  |
| `availability` | varchar(40) |  |  |
| `url` | varchar(500) |  |  |
| `attributes` | jsonb | yes |  |

### product_claims

Statements about products, remedies and policies, with their verification status and an expert's decision.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `analysis_id` | uuid | yes | → `analyses.id` |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `position` | integer | yes |  |
| `ref` | varchar(12) | yes |  |
| `statement` | text | yes |  |
| `subject` | varchar(80) |  |  |
| `topic` | varchar(32) | yes |  |
| `stated_value` | varchar(200) |  |  |
| `status` | varchar(32) | yes |  |
| `explanation` | text | yes |  |
| `expert_decision` | varchar(32) |  |  |
| `expert_reason` | text |  |  |
| `decided_by` | uuid |  | → `users.id` |
| `decided_at` | datetime |  |  |

### reviewer_feedback

Human corrections. The original AI value is preserved; approved items become evaluation examples.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `analysis_id` | uuid |  | → `analyses.id` |
| `target_type` | varchar(20) | yes |  |
| `target_id` | uuid | yes |  |
| `original` | jsonb | yes |  |
| `corrected` | jsonb | yes |  |
| `reason` | text | yes |  |
| `reviewer_id` | uuid |  | → `users.id` |
| `dataset_status` | varchar(16) | yes |  |
| `dataset_decided_by` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |

### risk_flags

Risks and missed opportunities raised by an analysis, with a human resolution trail.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `analysis_id` | uuid | yes | → `analyses.id` |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `category` | varchar(16) | yes |  |
| `kind` | varchar(48) | yes |  |
| `severity` | varchar(8) | yes |  |
| `title` | varchar(200) | yes |  |
| `explanation` | text | yes |  |
| `status` | varchar(16) | yes |  |
| `resolution_reason` | text |  |  |
| `resolved_by` | uuid |  | → `users.id` |
| `resolved_at` | datetime |  |  |
| `created_at` | datetime | yes |  |

### utterances

One WhatsApp message or one transcript passage. References (M1, M2...) never change once given.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `conversation_id` | uuid | yes | → `conversations.id` |
| `media_id` | uuid |  | → `conversation_media.id` |
| `seq` | integer | yes |  |
| `ref` | varchar(12) | yes |  |
| `role` | varchar(16) | yes |  |
| `speaker` | varchar(120) |  |  |
| `speaker_confidence` | float |  |  |
| `text` | text | yes |  |
| `original_text` | text | yes |  |
| `confidence` | float |  |  |
| `sent_at` | datetime |  |  |
| `time_text` | varchar(40) |  |  |
| `start_ms` | integer |  |  |
| `end_ms` | integer |  |  |
| `flags` | array | yes |  |
| `meta` | jsonb | yes |  |
| `edited_by` | uuid |  | → `users.id` |
| `edited_at` | datetime |  |  |

### evidence_references

Links a finding to the exact message or transcript passage. Quotes are copied from the source, never written by a model.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `analysis_id` | uuid | yes | → `analyses.id` |
| `owner_type` | varchar(20) | yes |  |
| `owner_id` | uuid | yes |  |
| `utterance_id` | uuid |  | → `utterances.id` |
| `ref` | varchar(12) | yes |  |
| `quote` | text | yes |  |

### report_approvals

Every step of a customer summary: submitted, approved, sent back or reopened, by whom and why.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `report_id` | uuid | yes | → `customer_reports.id` |
| `action` | varchar(16) | yes |  |
| `note` | text |  |  |
| `content_sha256` | varchar(64) | yes |  |
| `acknowledged` | jsonb | yes |  |
| `actor_id` | uuid |  | → `users.id` |
| `created_at` | datetime | yes |  |

### verification_results

What each claim was checked against. Kept even after the knowledge document changes.

| Column | Type | Required | Notes |
|---|---|---|---|
| `id` | uuid | yes | primary key |
| `claim_id` | uuid | yes | → `product_claims.id` |
| `method` | varchar(24) | yes |  |
| `outcome` | varchar(32) | yes |  |
| `knowledge_version_id` | uuid |  | → `knowledge_versions.id` |
| `source_title` | varchar(200) |  |  |
| `source_excerpt` | text |  |  |
| `detail` | jsonb | yes |  |
| `created_at` | datetime | yes |  |

<!-- end: tables -->
