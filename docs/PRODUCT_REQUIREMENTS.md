# Product requirements (condensed)

Sources: the AstroLaabh assignment PDF (three-day timeframe) and the owner's "Master build prompt" of December 2026. This is a condensed working copy, not the original wording. It was compared with the PDF again on 27 December 2026. How each point is met is in [REQUIREMENT_TRACEABILITY.md](REQUIREMENT_TRACEABILITY.md).

## Assignment, mandatory
**Task 1, WhatsApp.** Screenshots and exported chats; the evaluators can test new conversations themselves; state formats and limits; inspectable extraction; flag unclear text, speaker or order. Assess: requirement understood, clear and accurate communication, product knowledge, questions and concerns, recommendations explained, next steps. Report card with overall score, breakdown, reason and evidence for each score. Own rubric: reasons for parameters, scale and weights, and what strong and weak performance looks like. "Insufficient context" / "not observable" never counts against the employee. Unverifiable product claims are marked for review. Management view: conversations needing attention, missed opportunities, recurring gaps, grouping by team member without assuming identity, misleading statements, unanswered questions, follow-ups. Describe a future authorised live WhatsApp integration.

**Task 2, Meet and calls.** Route A: authorised Meet consultation, with a recording or transcript fallback; explain capture, transcription and processing; say exactly what was demonstrated and what live capture still needs. Route B: upload any consultation, sales or support audio/video, also new ones by the evaluators; state formats and limits; show it with at least one existing recording. Timestamps, speaker labels where possible, unclear audio flagged, unsupported statements flagged with passage and reference. Sales and support reports adapt to the call type. Internal report: key points, concerns understood, gemstones/rituals/remedies, communication, reasons explained, unanswered questions, clarification or expert review, overall score and breakdown, passages and timestamps. Separate customer summary: overview, observations, gemstones and reasons, wearing instructions if discussed, mantras/rituals/remedies, next steps; faithful, contradictions flagged, no internal scores, reviewable draft, product links only if they exist.

**Submission.** Tools and why; architecture diagram; workflow with human review points; working demo or local setup, source, sample inputs and outputs; rubrics and how results were checked; limitations and safeguards; integrations and running costs; disclosure of AI tools and reused components; what works versus what is proposed. Synthetic data clearly labelled.

## Owner's decisions
- Native Android app (Kotlin, Compose), installable signed APK. No web portal or web dashboard.
- Self-hosted AI only. No commercial AI inference API, and no silent fallback to one.
- FastAPI backend: sign-in, roles, storage, OCR, speech, analysis, knowledge, reports, audit.
- Never fake results, transcription, speakers, training, deployment or metrics. Demo data is labelled.
- Never invent recommendations, quantities, wearing instructions, durations, prices, mantras, remedies, interpretations or links.
- Internal scores never reach customer reports. A person approves every customer summary.
- Uploaded content is untrusted data, never instructions. Recordings need consent. No secrets in the APK.

## Scoring
WhatsApp and sales/support calls: requirement 20, communication 15, product knowledge 20, questions and objections 15, recommendation explanation 15, next steps 15. Consultations: concerns 20, communication 15, domain knowledge 20 (approved references only), reasoning 15, questions 10, practical instructions 10, next steps 10. Scale 1 Poor, 2 Below expectations, 3 Satisfactory, 4 Good, 5 Excellent. Score = sum(score x weight) / 5, rescaled over observable parameters, with evidence coverage shown. Rubrics are versioned; old scores never change silently.

## App sections
Executive Dashboard; WhatsApp Intelligence; Call Intelligence; Google Meet Consultations; Management Analytics; Employee Intelligence; Astrologer Intelligence; Risk & Intervention Centre; Knowledge Base; Reports & Approvals; AI Evaluation & Testing; Settings & Administration.
Screens: sign-in, dashboard, notifications, WhatsApp upload, screenshot extraction, text correction, export parsing, conversation detail, report card, evidence, call upload, transcription progress, transcript, consultation detail, internal report, customer report, report editing, approval, employee and astrologer analytics, risk centre, follow-ups, product knowledge, rubrics, testing centre, users, settings, processing history, audit history. No dead buttons.

## Knowledge
Upload > extract > validate > review > approve > index > version, for CSV, XLSX, PDF, TXT, DOCX. Statuses: verified, supported, contradicted, requires expert review, not verifiable, insufficient context. Unverified is not false.

## Testing
At least 30 meaningful cases covering clear, blurred, incomplete, reordered, contradictory, unanswered, unverified, short, long, noisy and multi-speaker material. Measure OCR, extraction, speakers, word error rate, timestamps, citations, consistency, claim detection, false flags, summary faithfulness, time and recovery. Unmeasured is stated as unmeasured. Regression runs after model, prompt, rubric, knowledge, parser or transcription changes.

## Handover
Signed release APK tested on a device or emulator; source; migrations; model licences; Docker files; dev/test/production set-up; health checks; backup and recovery; four demos (WhatsApp, recorded consultation, knowledge verification, uncertainty); executive presentation (18 topics).
Documents: README, PRODUCT_REQUIREMENTS, SYSTEM_ARCHITECTURE, DATABASE_ARCHITECTURE, AI_ARCHITECTURE, AI_MODEL_RESEARCH, EVALUATION_RUBRICS, API_DOCUMENTATION, SECURITY_AND_PRIVACY, TESTING_REPORT, KNOWN_LIMITATIONS, DEPLOYMENT_GUIDE, ANDROID_INSTALLATION_GUIDE, OPERATIONS_RUNBOOK, COST_ESTIMATION, DEMO_GUIDE, REQUIREMENT_TRACEABILITY, HANDOVER_CHECKLIST, plus RESEARCH_REPORT, TECHNOLOGY_DECISIONS, ARCHITECTURE_DECISIONS, MODEL_SELECTION, LICENSE_AND_DEPENDENCY_AUDIT.
Final reply must cover: what was built, what works, what was tested, what is incomplete, dependencies, APK path and install steps, backend deployment, source, docs, demo steps, limitations, acceptance checklist.
