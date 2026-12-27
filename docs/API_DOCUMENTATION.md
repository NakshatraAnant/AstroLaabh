# API documentation

The Android app is the only client AstroLaabh needs. This document is for whoever maintains the server or connects another system to it.

- **Address:** `https://<server>:8443/api/v1`. All paths below are relative to it, except `/health` and `/ready`, which stand at the root.
- **Format:** JSON in UTF-8. Times are ISO 8601 with a time zone. Ids are UUIDs.
- **Interactive description:** `/api/docs` and `/api/openapi.json` on development and test servers. They are switched off when `ASTRO_ENVIRONMENT=production`.

## Signing in

1. `POST /auth/login` with `email`, `password` and, optionally, `device` returns `access_token`, `expires_in`, `refresh_token` and `user`, including the permissions of that person.
2. Send `Authorization: Bearer <access_token>` with every request. It is valid for 15 minutes.
3. `POST /auth/refresh` swaps the refresh token for a new pair. Each refresh token works once. A repeat within 30 seconds is accepted, because a phone may lose the answer. A later repeat is treated as theft and ends the whole session.

New accounts have a first password that must be changed. Until then every call except `/auth/me`, `/auth/password` and `/auth/logout` answers `403 password_change_required`.

Five wrong passwords lock an account for 15 minutes. The answer for an unknown email is the same, and takes the same time, as for a wrong password.

## A conversation from start to finish

These calls were made on 27 December 2026 against the running server, with the sample `wa02.txt`. No language model was available there, so the analysis used the fixed rules only and gave no overall score. The answers are shortened, nothing in them was changed. The complete list, with the attempts that were refused, is in [server-walk.json](results/server-walk.json).

**1. Send the file**

```http
POST /uploads                      {"file_name": "wa02.txt", "size": 737}
201                                {"id": "4b133d3c-…", "part_size": 4194304, …}
PUT  /uploads/4b133d3c-…?offset=0  <the bytes>
200
```

**2. Make a conversation of it.** Reading starts in the background.

```http
POST /conversations  {"source": "whatsapp", "type": "sales", "upload_ids": ["4b133d3c-…"], "is_demo": true}
201  {"conversation": {"id": "9a14b73b-…", "channel": "whatsapp_export", "status": "extracting", "staff": {"id": null, "attribution": "unknown"}, "score": null, …},
      "job": {"kind": "extract_whatsapp", "status": "queued", "attempts": 0, "max_attempts": 3, …}}
```

**3. Look at the text, confirm who is who, start the analysis**

```http
GET  /conversations/9a14b73b-…/messages
200  {"items": [{"ref": "M3", "role": "team", "speaker": "Kabir (AstroLaabh)", "speaker_confidence": 0.95, "text": "Nahi ji, bilkul safe hai. 100% result milega, guarantee hai", "original_text": null, "flags": [], …}, …]}

PUT  /conversations/9a14b73b-…/speakers  {"assignments": [{"speaker": "Neha Verma", "role": "customer"}, {"speaker": "Kabir (AstroLaabh)", "role": "team"}], "customer_label": "Neha Verma"}
POST /conversations/9a14b73b-…/analyse   {}
202  {"job": {"kind": "analyse", "status": "queued", "stage": "Waiting to start", "progress": 0, …}}
```

With an unknown speaker the last call answers `409 speakers_unconfirmed`, unless it carries `"accept_unknown_speakers": true`.

**4. Read the result**

```http
GET  /conversations/9a14b73b-…/analysis
200  {"revision": 1, "overall_score": null, "evidence_coverage": 35.0, "score_note": "No overall score: only 35% of the rubric could be assessed and at least 40% is needed.", "attention_reasons": ["Promises a guaranteed result", …],
      "scores":     [{"key": "knowledge", "weight": 20.0, "status": "assessed", "score": 2, "ai_score": 2, "corrected": false,
                      "behaviours": [{"key": "matches_reference", "verdict": "no", "refs": ["M5"], "why": "0 of 1 checkable statements matched approved references.", …}]}, …],
      "questions":  [{"ref": "M6", "text": "Certificate milega kya?", "status": "unanswered", …}, …],
      "claims":     [{"ref": "M3", "statement": "100% result milega, guarantee hai", "status": "contradicted", "source": {"title": "Sample approved claims (version 1)", "excerpt": "Never guarantee or promise a result …"}, …}, …],
      "findings":   [{"kind": "guaranteed_result", "severity": "high", "status": "open", "evidence": [{"ref": "M3", "quote": "Nahi ji, bilkul safe hai. …"}], …}, …],
      "follow_ups": [{"kind": "correct_statement", "title": "Correct a promise made to the customer", "priority": "high", "due_at": …}, …],
      "limits": […], "produced_by": {…}}
```

**5. Decide**

```http
PATCH /findings/206acbd4-…  {"status": "resolved", "reason": "Customer was called and the promise was corrected."}
200
```

Without `reason` the answer is `422 invalid_request`.

**6. For a consultation: the summary for the customer**

```http
GET  /customer-reports/0d3f1eb4-…/pdf        409  not_approved
POST /customer-reports/0d3f1eb4-…/submit     409  must_be_fixed       a score was typed into the text
POST /customer-reports/0d3f1eb4-…/submit     200                      after it was removed
POST /customer-reports/0d3f1eb4-…/approve    409  confirm_points      “7.25” does not appear in the transcript, …
POST /customer-reports/0d3f1eb4-…/approve    200                      with the ids of the points in "acknowledged"
GET  /customer-reports/0d3f1eb4-…/pdf        200  application/pdf
```

## Errors

Every error has the same shape:

```json
{"error": {"code": "file_too_large", "message": "Files can be up to 300 MB.", "details": null}}
```

`message` is written for people and is shown in the app as it is. `code` does not change and is meant for programs.

| Status | Meaning | Examples of `code` |
|---|---|---|
| 401 | Not signed in | `not_signed_in`, `session_ended`, `wrong_credentials` |
| 403 | Not allowed | `forbidden`, `password_change_required` |
| 404 | Not found, or not visible to this person | `not_found` |
| 409 | Does not fit the current state | `duplicate_upload`, `wrong_offset`, `upload_incomplete`, `not_configured` |
| 413 | Too large | `file_too_large`, `part_too_large`, `request_too_large` |
| 422 | Something is missing or not valid | `invalid_request`, `unsupported_file`, `consent_required` |
| 423 | Account locked | `account_locked` |
| 429 | Too many requests | `too_many_requests`, with `retry_after` in seconds |
| 500, 503 | A problem on the server | `server_error`, `scanner_unavailable` |

A conversation that belongs to somebody else answers 404 rather than 403, so its existence is not revealed.

## Lists

Lists take `offset` and `limit` (at most 100) and answer with `items`, `total` and `has_more`.

## Sending files

Files are sent first and used afterwards, so a phone can continue after losing its connection.

1. `POST /uploads` with `file_name` and `size` returns an `id` and the `part_size` (4 MB).
2. `PUT /uploads/{id}?offset=<bytes already sent>` with the raw bytes. Sending the same part twice is harmless. After an interruption, `GET /uploads/{id}` says how much has arrived.
3. `POST /conversations` or `POST /knowledge/documents` with the finished upload ids. The real type of each file is read from its content. Its name and declared type are not trusted.

If the same phone repeats step 3 because the answer was lost, it gets the conversation that was already created. If the same file was uploaded before, the answer is `409 duplicate_upload` with the earlier conversation. Send `allow_duplicate: true` to upload it anyway.

`GET /system/limits` lists the formats and sizes the server accepts.

## What some answers mean

- **Created conversations and documents.** `POST /conversations` and `POST /meet/import` answer `{"conversation": …, "job": …}`, `POST /knowledge/documents` answers `{"version": …, "job": …}`. Without a `title` a conversation is named after its kind, its source and its day.
- **Nobody chosen.** `staff` is always there. When nobody was identified, its `id` and `name` are `null` and `attribution` is `unknown`.
- **Corrected scores.** A score that a reviewer changed carries `corrected: true`, the original in `ai_score`, and the reviewer's words in `correction_reason`.
- **Open points of a customer summary.** A point in `clarifications` may carry `about: "gemstones"`. The summary then says “Not clear yet” instead of “None recommended”.
- **Periods and open work.** `attention` in `/analytics/dashboard` counts open work of all days, so that each number equals the length of the list behind it. Only its two numbers about questions belong to the chosen period.
- **Empty periods.** The management pages count the day on which a conversation took place. When the chosen period holds nothing but other days do, the answer carries `outside_period` with the number of those conversations and the newest day.
- **Own corrections.** Rows of `GET /feedback` carry `own: true` when the signed-in person made the correction. Somebody else has to approve it as a test example.

The app's tests check every request and every kind of answer against [contract.json](../android/app/src/test/resources/contract.json), which the server's own tests write.

## Long work

Reading, transcribing, analysing, importing and testing run in the background. These calls answer `202` with a `job`. Its `status` is `queued`, `running`, `succeeded`, `failed` or `cancelled`, with a `progress` in percent and a readable `stage`. Ask `GET /jobs/{id}` or `GET /conversations/{id}` for the current state. A job that stops because of a temporary problem is tried again, three times in total.

## What the server writes down

| | Content | Where |
|---|---|---|
| Access log | One line per request: number, person, route without ids of content, result, duration. No text, no search words, no tokens | Log of `api` |
| Job log | Start, end, duration, and the reason of a failure | Log of `worker` |
| Audit history | Who did what: sign-ins, uploads, corrections, decisions, approvals, exports, deletions, changed settings. Each entry holds the hash of the one before | Table `audit_logs`, `GET /audit`, `GET /audit/verify` |

Every answer carries the number of its request in the header `X-Request-Id`.

## Other systems

| System | Needed for | State |
|---|---|---|
| PostgreSQL 16 | Everything | Verified |
| llama.cpp, on the same computer or at `ASTRO_LLM_URL` | Analysis with a language model | Verified on the same computer |
| ClamAV at `ASTRO_CLAMAV_HOST` | Scanning uploads | Simulated |
| Google Meet REST API and Drive, after an administrator connected an account | Import of finished meetings | Simulated |
| WhatsApp Business Platform | Live messages | Proposed |

No other system is contacted.

## Limits per minute

| Kind of request | Limit |
|---|---|
| Sign-in, per address | 10 |
| Token refresh, per address | 60 |
| New conversations, per person | 20 |
| Announced files, per person | 40 |
| Everything else, per person | 240 |

## Roles and permissions

The server checks permissions on every call. The app only hides what a person cannot use. Besides these permissions, PostgreSQL itself limits which conversations a person can read: people without `conversations.view_all` see only conversations they uploaded or took part in.

<!-- begin: roles (written by python -m app.reference) -->

| Permission | Allows | Administrator | Manager | Quality reviewer | Domain expert | Sales or support | Astrologer |
|---|---|---|---|---|---|---|---|
| `conversations.view_all` | See every conversation | yes | yes | yes | yes |  |  |
| `conversations.view_own` | See conversations they uploaded or handled | yes | yes | yes | yes | yes | yes |
| `conversations.upload` | Upload chats, screenshots, recordings and transcripts | yes | yes | yes |  | yes | yes |
| `conversations.edit` | Correct extracted text, speakers and details | yes | yes | yes |  | yes | yes |
| `conversations.analyse` | Run or re-run analysis | yes | yes | yes |  |  |  |
| `conversations.delete` | Permanently delete a conversation and its files | yes | yes |  |  |  |  |
| `internal_reports.view` | See scores, coaching notes and management reports | yes | yes | yes | yes |  |  |
| `analysis.review` | Correct AI findings, scores and flags | yes | yes | yes | yes |  |  |
| `customer_reports.edit` | Edit customer summaries | yes | yes | yes | yes |  | yes |
| `customer_reports.approve` | Approve customer summaries for sharing | yes | yes |  | yes |  |  |
| `claims.expert_review` | Decide product and astrology claims sent for expert review | yes | yes |  | yes |  |  |
| `followups.manage` | Assign and complete follow-up actions | yes | yes | yes |  | yes | yes |
| `analytics.view` | See management dashboards and team analytics | yes | yes | yes |  |  |  |
| `knowledge.view` | Search approved knowledge | yes | yes | yes | yes | yes | yes |
| `knowledge.upload` | Upload knowledge documents | yes | yes | yes | yes |  |  |
| `knowledge.approve` | Approve or reject knowledge documents | yes | yes |  | yes |  |  |
| `rubrics.manage` | Create and activate scoring rubric versions | yes | yes |  |  |  |  |
| `evaluation.run` | Run and view AI quality tests | yes | yes | yes |  |  |  |
| `users.manage` | Create users and change roles | yes |  |  |  |  |  |
| `settings.manage` | Change system settings and integrations | yes |  |  |  |  |  |
| `audit.view` | See the audit history | yes | yes |  |  |  |  |

<!-- end: roles -->

## Endpoints

The permission column shows what a call requires. “Signed in” means that every account may call it and gets only what its role allows.

<!-- begin: endpoints (written by python -m app.reference) -->

95 endpoints.

### Sign-in and account

| Method | Path | What it does | Permission |
|---|---|---|---|
| `POST` | `/auth/login` | Returns a short-lived access token and a refresh token. Repeated failures lock the account for a while. | none |
| `POST` | `/auth/refresh` | Swaps a refresh token for a new pair. Each token works once; using an old one again ends the whole session. | none |
| `POST` | `/auth/logout` | Ends this session on the server. | signed in |
| `GET` | `/auth/me` | The signed-in person and what they may do. | signed in |
| `POST` | `/auth/password` | Sets a new password and ends all other sessions. | signed in |
| `GET` | `/auth/sessions` | Devices that are signed in. | signed in |
| `DELETE` | `/auth/sessions/{session_id}` | Signs one device out. | signed in |

### File uploads

| Method | Path | What it does | Permission |
|---|---|---|---|
| `POST` | `/uploads` | Announces a file. It is then sent in parts, so a lost connection does not mean starting again. | `conversations.upload` or `knowledge.upload` |
| `GET` | `/uploads/{upload_id}` | How much has arrived, so an interrupted upload can continue from there. | signed in |
| `PUT` | `/uploads/{upload_id}` | Body: the raw bytes that follow `offset`. Sending a part again is harmless. | signed in |

### Conversations and messages

| Method | Path | What it does | Permission |
|---|---|---|---|
| `POST` | `/conversations` | Starts processing and returns at once. Follow the job to see progress. | `conversations.upload` |
| `GET` | `/conversations` | Conversations the caller may see, newest first. Scores are included only with the right to see internal reports. | signed in |
| `GET` | `/conversations/{conversation_id}` | One conversation: its files, processing state, input quality, consent and reports. | signed in |
| `GET` | `/conversations/{conversation_id}/messages` | The messages or transcript passages, with uncertain places marked and suggestions for who is who. | signed in |
| `GET` | `/media/{media_id}` | The original file. Supports ranges, so a recording can be played from any point. | signed in |
| `PATCH` | `/conversations/{conversation_id}/messages` | Corrections made while checking an extraction. The extracted original stays stored next to each change. | `conversations.edit` |
| `PUT` | `/conversations/{conversation_id}/speakers` | A person confirms who is who. Without this the analysis uses the suggested speakers, and is refused only when one is unknown. | `conversations.edit` |
| `PATCH` | `/conversations/{conversation_id}` | Changes the title, type, customer, date or team member. | `conversations.edit` |
| `POST` | `/conversations/{conversation_id}/analyse` | Queues the analysis. Refuses to guess: speakers must be confirmed, or accepted as unknown. | `conversations.analyse` or `conversations.upload` |
| `POST` | `/conversations/{conversation_id}/retry` | Repeats the last step after a failure. | `conversations.upload` |
| `POST` | `/conversations/{conversation_id}/delete` | Permanently deletes the conversation, its files, transcript, scores and reports. The audit entry stays. | `conversations.delete` |

### Results, risks, statements and follow-ups

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/conversations/{conversation_id}/analysis` | The current report card, or an earlier one. Earlier results are kept exactly as they were. | `internal_reports.view` |
| `PUT` | `/scores/{score_id}` | Corrects one parameter. The AI score stays stored, and the overall score is calculated again. | `analysis.review` |
| `PUT` | `/questions/{question_id}` | Corrects whether a customer question was answered. | `analysis.review` |
| `GET` | `/claims` | Statements waiting for an expert, or already decided. | `claims.expert_review` or `internal_reports.view` |
| `PUT` | `/claims/{claim_id}/decision` | An expert's judgement. The automatic result is kept next to it, and the expert's answer is not turned into approved knowledge by itself. | `claims.expert_review` |
| `GET` | `/findings` | Risks and possible opportunities in the current analyses, most serious first. | `internal_reports.view` |
| `PATCH` | `/findings/{finding_id}` | Closes, dismisses or escalates a flag. A reason is always recorded. | `analysis.review` |
| `GET` | `/follow-ups` | Open tasks, most urgent first. People without access to all conversations see only their own. | signed in |
| `POST` | `/follow-ups` | Adds a task to a conversation. | `followups.manage` |
| `PATCH` | `/follow-ups/{follow_up_id}` | Assigns, plans, finishes or dismisses a task. Dismissing needs a note. | `followups.manage` |
| `GET` | `/feedback` | Corrections made by reviewers. Approved ones become test examples; none changes a model by itself. | `analysis.review` |
| `PUT` | `/feedback/{feedback_id}` | Approves a correction for the test dataset. A second person must do this. | `rubrics.manage` |

### Customer summaries

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/conversations/{conversation_id}/internal-report` | The internal management report. Never part of anything a customer receives. | `internal_reports.view` |
| `GET` | `/conversations/{conversation_id}/internal-report.pdf` | The internal management report as a PDF. | `internal_reports.view` |
| `GET` | `/customer-reports` | The latest summary of each consultation. | signed in |
| `GET` | `/conversations/{conversation_id}/customer-report` | The newest customer summary of a consultation, with its safety checks and history. | signed in |
| `PUT` | `/customer-reports/{report_id}` | Saves changes to a draft and repeats the safety checks. The AI draft stays stored for comparison. | `customer_reports.edit` |
| `POST` | `/customer-reports/{report_id}/submit` | Hands a draft over for approval. Places that must be fixed block this. | `customer_reports.edit` |
| `POST` | `/customer-reports/{report_id}/approve` | Records who approved exactly which text. Open points must be acknowledged one by one. | `customer_reports.approve` |
| `POST` | `/customer-reports/{report_id}/reject` | Sends a summary back with a reason. | `customer_reports.approve` |
| `POST` | `/customer-reports/{report_id}/reopen` | Starts a new revision. The approved one stays as it was. | `customer_reports.edit` |
| `GET` | `/customer-reports/{report_id}/pdf` | The approved summary as a PDF. Refused while it is not approved. | signed in |
| `GET` | `/customer-reports/{report_id}/text` | The approved summary as text for WhatsApp or email. Refused while it is not approved. | signed in |
| `POST` | `/conversations/{conversation_id}/customer-report` | A fresh draft from the current analysis, for when edits went wrong. | `customer_reports.edit` |

### Knowledge base

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/knowledge/documents` | Reference documents with their approved and newest version. | `knowledge.view` |
| `POST` | `/knowledge/documents` | Adds a document, or a new version of one, and starts reading it. Nothing becomes a reference before a person approves it. | `knowledge.upload` |
| `GET` | `/knowledge/versions/{version_id}` | Everything that was extracted, so the reviewer sees exactly what would become a reference. | `knowledge.view` |
| `POST` | `/knowledge/versions/{version_id}/approve` | Makes this version the reference for new analyses. Earlier analyses keep the version they used. | `knowledge.approve` |
| `POST` | `/knowledge/versions/{version_id}/reject` | Declines a version with a reason. | `knowledge.approve` |
| `POST` | `/knowledge/documents/{document_id}/archive` | Stops using a document. Its history stays available for older analyses. | `knowledge.approve` |
| `GET` | `/knowledge/search` | Searches approved documents only, with the exact place each answer comes from. | `knowledge.view` |
| `GET` | `/knowledge/products` | The approved catalogue. | `knowledge.view` |

### Management analytics

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/analytics/dashboard` | Totals, averages, open work, weekly trend and recurring gaps, counted from stored results only. | `analytics.view` |
| `GET` | `/analytics/staff` | People in alphabetical order. Scores are not a ranking: conversations differ in type and difficulty. | `analytics.view` |
| `GET` | `/analytics/staff/{staff_id}` | One person's results, with the conversations behind each recurring gap and the coaching advice that follows from it. | `analytics.view` |
| `GET` | `/analytics/customers` | What customers ask about, where answers are missing, their objections and complaints. | `analytics.view` |
| `GET` | `/analytics/opportunities` | Possible missed opportunities. These are signals in conversations, never an amount of money. | `analytics.view` |
| `GET` | `/analytics/gaps` | Behaviours that are often missing, with how many conversations could be judged. | `analytics.view` |
| `GET` | `/analytics/export.csv` | The filtered conversations as a table for a spreadsheet. | `analytics.view` |

### Quality tests and corrections

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/evaluation/overview` | The labelled sets, what is running now, and whether a change made new tests necessary. | `evaluation.run` |
| `POST` | `/evaluation/runs` | Runs the labelled test conversations through the current rules, prompts and model. | `evaluation.run` |
| `GET` | `/evaluation/runs` | Earlier test runs, newest first. | `evaluation.run` |
| `GET` | `/evaluation/runs/{run_id}` | One test run with every check, and what became better or worse since the run before. | `evaluation.run` |

### Google Meet

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/meet/status` | Says plainly what works here. Live capture inside a running meeting is not part of this product yet. | signed in |
| `POST` | `/meet/connect` | Starts the sign-in with Google for the company account. Returns the address to open. | `settings.manage` |
| `GET` | `/meet/callback` | Google sends the browser here after sign-in. The state value proves which user started it. | none |
| `POST` | `/meet/disconnect` | Forgets the Google sign-in and withdraws it at Google. | `settings.manage` |
| `GET` | `/meet/conferences` | Finished meetings of the connected account, and whether each was already imported. Only for people who may see all conversations. | `conversations.upload` |
| `POST` | `/meet/import` | Brings the recording or transcript of a finished meeting into the platform. Needs confirmed consent, and the right to see all conversations. | `conversations.upload` |
| `GET` | `/meet/sessions` | Every Meet consultation in the platform, however it arrived. | signed in |

### Administration

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/users` | Accounts and the roles they can have. | `users.manage` |
| `GET` | `/people` | Names only, for assigning follow-ups. | `followups.manage` |
| `POST` | `/users` | Creates an account. The first password is chosen by the administrator and must be changed at the first sign-in. | `users.manage` |
| `PATCH` | `/users/{user_id}` | Changes a name, role or team member, resets a password, or switches an account off. Switching off ends its sessions at once. | `users.manage` |
| `GET` | `/staff` | Used to say who handled a conversation. Everyone who uploads needs the names; aliases are for administrators. | signed in |
| `POST` | `/staff` | Adds a team member whose conversations can be analysed. This is not an account. | `users.manage` |
| `PATCH` | `/staff/{staff_id}` | Changes a team member. Other names, such as the one used in WhatsApp, help to suggest who is who. | `users.manage` |
| `GET` | `/rubrics` | Every version of the scoring rules, with the weights. | `internal_reports.view` |
| `GET` | `/rubrics/{rubric_id}` | One version in full: what is observed, what strong and weak look like, and how many results were scored with it. | `internal_reports.view` |
| `POST` | `/rubrics` | Creates a draft version from an existing one. Existing versions and earlier scores never change. | `rubrics.manage` |
| `POST` | `/rubrics/{rubric_id}/activate` | New analyses use this version from now on. Analyses already made keep the version they were scored with. | `rubrics.manage` |
| `GET` | `/settings` | Settings that can be changed while the server runs, with their allowed values. | `settings.manage` |
| `PUT` | `/settings/{key}` | Changes one setting. The old and new value are kept in the audit history. | `settings.manage` |
| `GET` | `/jobs` | Processing history. People without access to all conversations see only their own jobs. | signed in |
| `GET` | `/jobs/{job_id}` | The progress of one job. | signed in |
| `POST` | `/jobs/{job_id}/cancel` | A waiting job stops at once; a running one stops at its next checkpoint. | `conversations.upload` |
| `GET` | `/notifications` | Notices for the signed-in person. | signed in |
| `POST` | `/notifications/read` | Marks some or all notices as read. | signed in |
| `GET` | `/audit` | Who did what and when, newest first. | `audit.view` |
| `GET` | `/audit/verify` | Recalculates the chain of hashes to show that no entry was changed or removed. | `audit.view` |
| `GET` | `/system/limits` | The formats and sizes this server really accepts. The app shows these instead of fixed text. | signed in |
| `GET` | `/system/status` | What is running and what is not set up, stated plainly. | `evaluation.run` |

### Health checks

| Method | Path | What it does | Permission |
|---|---|---|---|
| `GET` | `/health` | The process is running. | none |
| `GET` | `/ready` | The database answers and has the expected tables. | none |

<!-- end: endpoints -->
