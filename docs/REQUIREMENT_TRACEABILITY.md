# Requirements and where they are met

Every requirement of the AstroLaabh assignment (PDF) and of the owner's build brief, with the place in the product and the evidence.

**State:** ✔ built and tested. ◐ built, but something named here is not tested or not complete. ✘ not built, with the reason.

**Evidence:** “phone: …” is a part of the test on Android emulators with the signed app, the real server and the real models. `test_…` names an automatic test in `backend/tests`. “measured” points to [TESTING_REPORT.md](TESTING_REPORT.md).

## Assignment, task 1: WhatsApp conversations

| Requirement | Where | Evidence | State |
|---|---|---|---|
| Upload screenshots or exported chats, test new ones ourselves | Add: Screenshots, Exported chat; Share from WhatsApp | phone: whatsapp, trouble | ✔ |
| State formats and limits | The app shows the server's real limits on each upload page | `test_limits_and_status_are_the_real_ones` | ✔ |
| Extract text from screenshots, make it inspectable | Check the text, with the original beside it | phone: whatsapp; measured | ✔ |
| Flag unclear text, speaker or order instead of assuming | Marks on each message, notes, question who owns the phone | phone: uncertainty; `test_upload_is_read_and_waits_for_a_person` | ✔ |
| Understood the requirement | Rubric: Requirement understanding | measured, `test_report_card_has_evidence_for_every_score` | ✔ |
| Clear and accurate communication | Rubric: Communication clarity and accuracy | the same | ✔ |
| Relevant product knowledge | Rubric: Product knowledge, only against approved references | the same, `test_price_is_checked_against_the_approved_catalogue` | ✔ |
| Questions and concerns | Rubric: Questions and objection handling; list of all customer questions | the same | ✔ |
| Recommendations explained | Rubric: Recommendation explanation | the same | ✔ |
| Next steps | Rubric: Next steps and conversion guidance | the same | ✔ |
| Report card with overall score and breakdown | Report card of the conversation | phone: whatsapp | ✔ |
| Own rubric, with reasons for parameters, scale and weights; strong and weak performance | [EVALUATION_RUBRICS.md](EVALUATION_RUBRICS.md), and in the app under Scoring rubrics | `test_generated_lists_in_the_documents_are_up_to_date` | ✔ |
| Reason and evidence for each score or flag | Quotes with message number, tap to open | phone: whatsapp; measured: 100% of cited messages exist | ✔ |
| “Insufficient context”, “not observable”, and the effect on the score | Left out, weights rescaled, share of evidence shown | phone: uncertainty; `test_score_without_context_is_left_out_of_the_total` | ✔ |
| Missing information is no negative judgement | The same | the same | ✔ |
| References or assumptions for product accuracy | Knowledge base; each statement names its reference | phone: knowledge | ✔ |
| Unverifiable claims need review | “Requires expert review”, “Not verifiable”, list of open statements | phone: knowledge, uncertainty | ✔ |
| Conversations that need attention, missed opportunities, recurring gaps | Home, Management analytics | phone: management; `test_dashboard_matches_the_stored_results`, `test_every_number_on_the_overview_is_the_length_of_the_list_behind_it` | ✔ |
| Group by team member without assuming identities | Team member is chosen or confirmed by a person | phone: management; `test_people_are_not_ranked_and_small_samples_are_marked` | ✔ |
| Misleading statements, unanswered questions, intervention | Risks and interventions | phone: whatsapp; measured | ✔ |
| Suggested follow-ups | Actions: Follow-ups | phone: whatsapp | ✔ |
| How to add an authorised live connection later | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later) | document | ✔ described, not built, as asked |

## Assignment, task 2: Meet and recorded calls

| Requirement | Where | Evidence | State |
|---|---|---|---|
| A. Authorised Google Meet consultation | Import of finished recordings and transcripts from Google Meet | `test_google_meet.py`, against a copy of Google's interface | ◐ never tested with a real Google account, because AstroLaabh's Workspace account is needed |
| Fallback with recording or transcript, clearly marked | Upload marked as Google Meet; the app's Google Meet page says what works and what is missing | phone: office, uncertainty | ✔ |
| What is needed for live capture | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md#google-meet): Google switches the interface off in January 2027 | document | ✘ not built for this reason |
| B. Upload any audio or video, formats and limits stated | Add: Recording. 14 formats, 300 MB, 60 minutes | phone: consultation; `test_every_offered_format_can_be_opened` | ✔ |
| Transcript to inspect, timestamps, speaker labels | Check the text, with playback | phone: consultation; measured | ✔ |
| Flag unclear audio and uncertain speakers | Marks and filters “Unclear”, “Speaker not certain” | phone: uncertainty; measured | ✔ |
| Call insights, quality assessment, follow-ups | Report card | phone: consultation | ✔ |
| Flag unsupported statements with passage, time and reference | Statements, Risks | phone: consultation, knowledge | ✔ |
| Requires verification instead of declaring it wrong | The same six states as in task 1 | the same | ✔ |
| Sales and support reports adapt, consultation parts “not discussed” | Own rubric and sections | `test_sales_call_has_no_customer_summary_and_says_not_discussed` | ✔ |
| Internal report: key points; concerns understood; remedies; clarity; reasons; open questions; clarification or expert review; score with breakdown | Management report, PDF | phone: consultation checks all sections | ✔ |
| Consultation rubric, observable quality apart from domain judgement | [EVALUATION_RUBRICS.md](EVALUATION_RUBRICS.md) | document, `test_rules.py` | ✔ |
| Customer summary: overview, observations, gemstones with reasons, wearing instructions, mantras and remedies, next steps | Customer summary | phone: consultation; `test_customer_summary_contains_only_what_was_said` | ✔ |
| Nothing added that was not said | Every number and stone is compared with the transcript. What was not said there has to be confirmed or removed before approval | measured: 27 of 27 on unseen conversations | ✔ |
| Unclear or contradictory details are flagged | “To confirm with the astrologer” | phone: uncertainty; `test_contradictory_instructions_are_flagged_not_chosen` | ✔ |
| No internal scores or coaching notes | Separate data, and a check of the text | phone: consultation; `test_no_internal_information_reaches_the_customer` | ✔ |
| Product links only when they exist | Only from the approved catalogue. The sample catalogue has none | `test_links_must_be_real_web_addresses` | ✔ |
| Reviewable draft | Edit, submit, approve | phone: consultation | ✔ |

## Assignment, submission

| Asked for | Where |
|---|---|
| Tools and technologies, and why | [TECHNOLOGY_DECISIONS.md](TECHNOLOGY_DECISIONS.md), [MODEL_SELECTION.md](MODEL_SELECTION.md) |
| System architecture with a diagram | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) |
| Workflow with points of human review | The same, “The way of a conversation” |
| Working demo or local setup, source, sample inputs and outputs | [README](../README.md), [DEMO_GUIDE.md](DEMO_GUIDE.md), [datasets](../datasets/README.md), [results of the samples](samples/README.md) |
| Rubrics, and how results were checked, with unclear examples and errors | [EVALUATION_RUBRICS.md](EVALUATION_RUBRICS.md), [TESTING_REPORT.md](TESTING_REPORT.md) |
| Limitations and safeguards | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md), [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) |
| Access, integrations, running costs | [COST_ESTIMATION.md](COST_ESTIMATION.md), [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) |
| Synthetic data labelled, AI tools disclosed, working and proposed kept apart | [README](../README.md#disclosure), marks in the app |

## Owner's brief: acceptance criteria

### WhatsApp

| Criterion | State | Evidence |
|---|---|---|
| Upload a screenshot | ✔ | phone: whatsapp |
| Extract text | ✔ | phone: whatsapp; measured |
| Show extraction confidence | ✔ | Marks per message, note on the picture's quality |
| Flag unclear text | ✔ | phone: uncertainty |
| Upload an exported chat | ✔ | phone: whatsapp |
| Preserve message order | ✔ | phone: whatsapp compares the order |
| Identify speakers where possible | ✔ | Suggestions from names and wording, confirmed by a person |
| Allow extraction correction | ✔ | phone: whatsapp |
| Generate weighted evaluation | ✔ | phone: whatsapp |
| Show evidence for each score | ✔ | phone: whatsapp |
| Handle insufficient context correctly | ✔ | phone: uncertainty |
| Identify unanswered questions | ✔ | phone: whatsapp; measured |
| Identify potentially unsupported claims | ✔ | phone: knowledge; measured |
| Generate follow-up recommendations | ✔ | phone: whatsapp |
| Display management analytics | ✔ | phone: management, whatsapp |

### Calls

| Criterion | State | Evidence |
|---|---|---|
| Upload audio, upload video, process audio | ✔ | phone: consultation; `test_every_offered_format_can_be_opened` |
| Generate transcription, show timestamps | ✔ | phone: consultation; measured |
| Identify speakers where possible, flag uncertainty | ✔ | phone: consultation, uncertainty; measured |
| Allow transcript inspection | ✔ | phone: consultation |
| Consultation analysis with evidence-backed scores | ✔ | phone: consultation |
| Internal management report | ✔ | phone: consultation |
| Separate customer summary, editing, human approval | ✔ | phone: consultation |

### Intelligence

| Criterion | State | Evidence |
|---|---|---|
| Structured product knowledge | ✔ | `test_search_shows_the_exact_source` |
| Knowledge ingestion | ✔ | phone: knowledge |
| Knowledge approval | ✔ | phone: knowledge; `test_document_is_unused_until_approved` |
| Claim verification | ✔ | phone: knowledge; measured |
| Risk identification | ✔ | phone: whatsapp; measured |
| Follow-up recommendations | ✔ | phone: whatsapp |
| Employee and astrologer analytics where data exists | ✔ | phone: management, consultation, office |
| Human correction feedback | ✔ | phone: office; `test_approved_corrections_become_a_test_set` |
| Audit history | ✔ | phone: office; `test_audit_history_is_complete_and_cannot_be_changed` |

### Technical

| Criterion | State | Evidence |
|---|---|---|
| Android release build | ✔ | Built on GitHub after every change |
| Installable APK | ✔ | phone: all parts install the signed file |
| Backend, database and AI infrastructure deployed | ◐ | Complete container setup, started, used, backed up and recovered automatically. **No server that is always on**: this needs AstroLaabh's hosting account and domain |
| Authentication working | ✔ | phone: all parts; `test_auth.py` |
| Secure file processing | ✔ | `test_uploads.py` |
| Actual end-to-end tests | ✔ | phone: nine runs on three Android versions |
| Failure handling | ✔ | phone: trouble; `test_worker.py` |
| Documentation | ✔ | [README](../README.md) lists all documents |
| Reproducible build | ✔ | Fixed versions and checksums for packages, models and containers. The README is followed on a new Windows computer at every change |
| Complete source code | ✔ | This repository |
| Cost estimation | ✔ | [COST_ESTIMATION.md](COST_ESTIMATION.md) |
| Final handover | ✔ | [HANDOVER_CHECKLIST.md](HANDOVER_CHECKLIST.md) |

## Owner's brief: further requirements

| Requirement | State | Remark |
|---|---|---|
| Native Android app, no web portal | ✔ | Kotlin, Jetpack Compose |
| No commercial AI service | ✔ | All models run on the own server. No connection to an AI service exists in the code |
| Research documents, model comparison | ✔ | [RESEARCH_REPORT.md](RESEARCH_REPORT.md), [MODEL_SELECTION.md](MODEL_SELECTION.md) |
| Twelve sections, 28 screens, no dead buttons | ✔ | An automatic test presses every button on every screen |
| Dashboard with filters, trends, drill-down, export, sample mode | ✔ | `test_analytics.py`; phone: management, whatsapp |
| 15 knowledge categories, CSV, XLSX, PDF, TXT, DOCX | ◐ | All five formats are tested. The categories are grouped into nine kinds of documents. Fields such as SKU, price, availability and link are columns of the catalogue |
| Six statement states, audit trail | ✔ | phone: knowledge |
| Rubrics can be changed, versions kept | ✔ | phone: office; `test_rubric_change_is_a_new_version` |
| Coaching, astrologer quality, customer experience, opportunities, risks | ✔ | phone: management. Opportunities never show money |
| Learning from corrections | ◐ | Corrections are kept, approved and measured. Whether they improve results cannot be shown yet, because there are no real ones |
| Agents only where useful, checked output, retries, provenance | ✔ | [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md#the-agents-in-the-brief-and-what-became-of-them) |
| Security list | ◐ | See [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md). Virus scanner built, tested with a simulated one. No second factor |
| At least 30 test cases, positive, negative, boundary, failure | ✔ | 55 labelled conversations, 22 screenshots, 15 recordings, 36 pairs of a statement and a reference |
| Listed measurements | ✔ | [TESTING_REPORT.md](TESTING_REPORT.md) |
| Regression tests on every change of model, prompt, rubric, knowledge, parser | ✔ | On GitHub after every push, and on the server when model, prompt, rubric or knowledge change |
| Four demonstrations | ✔ | [DEMO_GUIDE.md](DEMO_GUIDE.md); phone: whatsapp, consultation, knowledge, uncertainty |
| Containers, three environments, health checks, backup, recovery, runbook | ✔ | [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md), [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) |
| Signed APK tested on a device or emulator | ✔ | Emulators with Android 8, 9 and 16. Not on a physical phone |
| 18 documents, presentation | ✔ | [docs](.), [presentation](AstroLaabh-Intelligence-Presentation.pdf) |
| Trained own model | ✘ | Not possible without reviewed real conversations, and not claimed |
