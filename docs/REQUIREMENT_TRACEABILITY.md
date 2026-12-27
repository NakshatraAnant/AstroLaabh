# Requirement traceability

Every requirement of the assignment, what was built for it, what proves it, what is still missing, and the words to use when describing it.

**Sources.** Compared line by line with the original assignment (PDF, four pages) on 27 December 2026. That added five rows: W19, M5 and R12 to R14. A condensed copy of the assignment is in [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md).

## How to read it

| Status | Meaning |
|---|---|
| **Verified** | Tested directly, or supported by the evidence that is named |
| **Implemented, not fully verified** | In the code, but not tested comprehensively |
| **Partial** | Only a part of what is asked for works |
| **Simulated** | Shown with a copied interface or a stand-in |
| **Proposed** | Designed, not built |
| **Not implemented** | Nothing exists |

“Verified” always means: with made-up data. No real conversation was used anywhere.

| Evidence | Where |
|---|---|
| T1 to T18 | Test records in the [testing report](TESTING_REPORT.md#test-records) |
| Video 4:07 | Time in the [product demonstration](VIDEO_EVIDENCE_INDEX.md) |
| `test_…` | Automatic test in `backend/tests` |
| D1 to D13 | [Open defects](KNOWN_LIMITATIONS.md#open-defects) |

## Summary

| Part | Requirements | Verified | Not fully verified | Partial | Simulated | Proposed | Not implemented |
|---|---|---|---|---|---|---|---|
| Task 1: WhatsApp conversations | 24 | 21 | – | 2 | – | 1 | – |
| Task 2, route A: Google Meet | 5 | 3 | – | – | 1 | – | 1 |
| Task 2, route B: recorded calls | 14 | 14 | – | – | – | – | – |
| Task 2: internal management report | 12 | 11 | – | 1 | – | – | – |
| Task 2: customer summary | 13 | 10 | 1 | 2 | – | – | – |
| Submission | 14 | 14 | – | – | – | – | – |
| **Together** | **82** | **73** | **1** | **5** | **1** | **1** | **1** |

## Task 1: WhatsApp conversations

| | Requirement | Product | Status | Evidence | Limitation | Words to use |
|---|---|---|---|---|---|---|
| W1 | Accept WhatsApp screenshots and exported conversations | Add: Screenshots (PNG, JPG, WEBP, PDF), Exported chat (TXT, ZIP); share from WhatsApp | Verified | T3, T14, T15; video 2:42, 4:52 | No screenshot or export from a real customer | “Accepts screenshots and exported chats” |
| W2 | State formats and limits | The upload page shows the real limits of the server: 12 pictures of 15 MB, chats of 10 MB, 1,500 messages | Verified | T7, `test_limits_and_status_are_the_real_ones` | None | “States its formats and limits in the app” |
| W3 | Extract the text of screenshots | PP-OCR models on the own server, bubbles found by colour and position | Verified | T14; video 2:56 | Drawn pictures only. Photos of a screen, unusual themes and emojis are not covered | “Read all 20 messages of the readable test pictures. Unreadable ones are refused” |
| W4 | Make the text inspectable | “Check the text”, with the original beside it. Corrections keep the first reading | Verified | T3; video 3:00 to 3:12 | None | “Text and original side by side, open for correction” |
| W5 | Flag unclear text, speaker and order instead of assuming | Marks on each message, notes, question who owns the phone | Verified | T3; [edge cases 2 to 4](EDGE_CASES.md); video 2:49, 4:43 | An analysis can be started without a separate confirmation when a speaker could be suggested for every message (D7) | “Unclear text, speakers and order are marked. Unknown speakers stop the analysis” |
| W6a | Assess: understood the requirement | Rubric parameter, weight 20% | Verified | T8; [report](samples/wa01/internal-report.pdf) | Behaviours were judged as labelled in 72 of 84 cases | “Judged as labelled in 72 of 84 behaviours on unseen, made-up conversations” |
| W6b | Assess: clear and accurate communication | Rubric parameter, 15% | Verified | T8 | The same | The same |
| W6c | Assess: relevant product knowledge | Rubric parameter, 20%, only against approved references | Verified | T8; `test_price_is_checked_against_the_approved_catalogue` | The catalogue is a sample. Without approved documents there is no knowledge score | “Checked against approved references, never against the opinion of an AI” |
| W6d | Assess: questions and concerns | Rubric parameter, 15%, and a list of all questions | Verified | T8; video 4:07 | 35 of 43 questions judged as labelled. Some answered questions count as open (D4) | “35 of 43 questions judged as labelled” |
| W6e | Assess: recommendations explained | Rubric parameter, 15% | Verified | T8 | As W6a | As W6a |
| W6f | Assess: next steps | Rubric parameter, 15% | Verified | T8; video 3:42, 3:59 | As W6a | As W6a |
| W7 | Overall quality score | 0 to 100, calculated, never given by the AI | Verified | T8; video 3:23; `test_the_formula_from_the_assignment` | 12 of 15 unseen scores in the expected range. The same chat can differ by some points on another computer | “12 of 15 overall scores in the expected range” |
| W8 | Score per parameter, and the rubric explained | Six parameters with weight, scale, reasons, strong and weak examples; changeable, with versions | Verified | [Rubrics](EVALUATION_RUBRICS.md); video 3:36; `test_rubric_change_is_a_new_version` | The weights are a proposal of the author | “Every parameter has a reason and can be changed by AstroLaabh” |
| W9 | Evidence for every meaningful score and flag | Quotes with message numbers that open the message | Partial | T10; video 3:56 to 4:11 | Every judgement names a message, but not always the right one: 80 of 124 direct, 12 incomplete, 10 wrong. Flags: 27 of 29 | “Every finding links to a message. In a review of nine reports 10 of 124 links did not support the finding, so a person has to check” |
| W10 | Tell insufficient context from poor performance | “Not observable”, “Insufficient context”, share of evidence beside every score | Verified | T3; `test_score_without_context_is_left_out_of_the_total`; video 3:45 | Below 40% there is no overall score. Single lines can still sound like a reproach (D5) | “What cannot be seen is left out, not held against anybody” |
| W11 | Do not penalise what cannot be observed | The weight of a missing parameter is spread over the others | Verified | `test_what_could_not_be_seen_neither_raises_nor_lowers_the_score`; [report](samples/sc14/internal-report.pdf) | None | The same |
| W12 | Explain references and assumptions for accuracy | Each statement names its document, version and row | Verified | T3; video 10:30 to 11:18; `test_search_shows_the_exact_source` | Sample catalogue | “Compared with approved documents. Those in the demonstration are samples” |
| W13 | Mark claims that cannot be verified for review | Six states, among them “Requires expert review” and “Not verifiable” | Verified | T3; video 10:47; `test_unapproved_claim_goes_to_an_expert_and_back` | None | “Unverified is not called wrong” |
| W14 | Show management which conversations need attention | Overview, risks, open work; every number opens its list | Verified | T3; video 5:46 to 6:27; `test_every_number_on_the_overview_is_the_length_of_the_list_behind_it` | None | “Shows what needs attention” |
| W15 | Missed opportunities and unanswered questions | Lists with examples, without invented revenue | Verified | T3; video 6:27 to 6:49 | An opportunity can be flagged wrongly: in `sc14` a suggestion within the budget was overlooked (D6) | “Possible missed opportunities, never with an amount of money” |
| W16 | Group by employee only when the identity is established | Team member is chosen or confirmed; no ranking, no average below three conversations | Partial | T3; video 6:49; `test_no_average_of_a_person_from_too_few_conversations` | A person recognised only by the name in an export is shown as “not confirmed” but already counts in the figures (D8) | “Grouped by the team member who was chosen. Names recognised in an export should be confirmed first” |
| W17 | Recommend interventions and follow-ups | Risks with decision and reason, follow-ups with person and date, coaching | Verified | T3, T7; video 4:28, 5:25, 6:57 | None | “Turns findings into tasks” |
| W18 | Explain a later live connection | WhatsApp Business Platform with an existing number, step by step | Proposed | [Proposal](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later); video 13:07 | Needs Meta's approval, a partner and development | “Designed, not built” |
| W19 | Evaluators can test new conversations themselves and inspect the result | Any screenshot or exported chat can be added in the app. Text, report card and quotes are open to them | Verified | T3, T6; [setup](../README.md#try-it) | It has to be installed first. There is no public test server | “Can be tested with your own files after the setup” |

## Task 2, route A: Google Meet

| | Requirement | Product | Status | Evidence | Limitation | Words to use |
|---|---|---|---|---|---|---|
| M1 | Capture a live, authorised Meet consultation where possible | None. The fallback of the assignment is used instead (M3) | Not implemented | [Google Meet](SYSTEM_ARCHITECTURE.md#google-meet): three ways, and what each one needs | No Workspace account that may record was available. A bot of another company was ruled out, because it would send the consultation outside | “No live capture. Shown with the fallback that the assignment allows” |
| M2 | Import finished meetings from an authorised account | Recordings and transcripts through the Meet REST API and Drive | Simulated | Five tests in `test_google_meet.py` against a copy of the interface | Never tried with a real account. Needs AstroLaabh's Google Workspace and a Google Cloud project | “Built and tested against a copy of Google's interface, not with a real account” |
| M3 | Otherwise show the workflow with a recording or transcript | Upload marked as Google Meet, with consent | Verified | T3, T7; sample `ca02`, video 9:06 | A sample transcript, not from a real meeting | “Shown with an uploaded transcript” |
| M4 | Say what was shown and what is missing | Page “Google Meet” in the app, this matrix, the video | Verified | [Picture](pictures/office-google-meet-the-page-says.png); [Google Meet](SYSTEM_ARCHITECTURE.md#google-meet); video 13:17 to 13:30 | None | As M1 and M2 |
| M5 | Explain how a consultation is captured, transcribed and processed | Step by step, for the fallback and for a real account | Verified | [From the meeting to the report](SYSTEM_ARCHITECTURE.md#from-the-meeting-to-the-report), [recordings](AI_ARCHITECTURE.md#3-recordings) | None | – |

## Task 2, route B: recorded calls

| | Requirement | Product | Status | Evidence | Limitation | Words to use |
|---|---|---|---|---|---|---|
| R1 | Accept audio and video, disclose formats | 14 formats: 3GP, AAC, AMR, AVI, FLAC, M4A, MKV, MOV, MP3, MP4, OGG, OPUS, WAV, WEBM | Verified | `test_every_offered_format_can_be_opened`; T3 | None | “14 audio and video formats” |
| R2 | State limits of length and size | 60 minutes and 300 MB, shown before the upload | Verified | T7; a recording of 59 minutes was measured | None | The same |
| R3 | Transcribe | Whisper-Hindi2Hinglish on the own server | Verified | T12; video 7:36 | Computer voices only. One word in five differs in short, difficult recordings | “6.6% of the words differ in a clear test consultation, 20.4% in short difficult recordings” |
| R4 | Inspectable transcript with times | Playback at the passage, corrections, first version kept | Verified | T3; video 7:49 to 8:07 | None | “Open for correction, passage by passage” |
| R5 | Speaker labels | Voices are numbered, roles suggested, open for confirmation | Verified | T13; video 7:42 | People talking at once are not separated. A confirmation is demanded only for unknown speakers (D7) | “Speakers are numbered, and a person should confirm who is who” |
| R6 | Flag unclear audio and uncertain speakers | “[unclear speech]”, “Speaker not certain” | Verified | T3, T12; video 8:10 | Misheard words that sound right are not marked | “Unclear speech stays marked as unclear” |
| R7 | Call insights | Report card, key points, commitments, follow-ups | Verified | T3; [report](samples/ca05/internal-report.pdf) | The short written summary can be wrong (D2) | “Insights for a person to check” |
| R8 | Find misleading or unsupported statements | Risk flags for promises, pressure, health and money, wrong prices | Verified | T8, T9; video 6:13 | 12 of 16 risky messages on first contact; some are missed | “Finds most risky statements, not all” |
| R9 | Evidence with passage and time | Every flag quotes the passage; a touch plays it | Verified | T10; video 8:52 | As W9 for behaviours. All flags of the call reports but one were supported | “Opens the passage and the recording at that moment” |
| R10 | Unverified claims go to review, not “false” | The same six states as in task 1 | Verified | T3; video 8:58 | None | As W13 |
| R11 | One reporting workflow for both routes | Meet, recording and transcript run through the same steps | Verified | T7; [architecture](SYSTEM_ARCHITECTURE.md#the-way-of-a-conversation) | None | “One workflow for all sources” |
| R12 | Evaluators can upload a new recording themselves | Any recording within the limits can be added in the app | Verified | T3, T6; [setup](../README.md#try-it) | As W19 | As W19 |
| R13 | Adapt the reports to sales and support calls. Consultation details count as not discussed | Calls have their own rubric. Sections that do not apply say “Not discussed”, and there is no customer summary | Verified | `test_sales_call_has_no_customer_summary_and_says_not_discussed`; [support call](samples/ca05/internal-report.pdf) | The app still offers a customer summary for calls and then answers “not found” (D13) | “Reports follow the type of the call” |
| R14 | Show the upload with at least one existing recording | 15 sample recordings. The film follows one from the upload to the approved PDF | Verified | T12; video 7:12 to 10:26 | Computer voices. No recording of a real call was used | “Shown with recordings made of computer voices” |

## Task 2: internal management report

Samples: [ca02](samples/ca02/internal-report.pdf), [au01](samples/au01/internal-report.pdf), [al01](samples/al01/internal-report.pdf).

| | Requirement | Product | Status | Evidence | Limitation | Words to use |
|---|---|---|---|---|---|---|
| I1 | Key points discussed | “Key discussion points”, quoted or marked as AI reading | Verified | T3; video 9:24 | In some points the AI's wording is loose | “Quoted where possible, marked where the AI worded it” |
| I2 | Concerns understood and addressed | Own section and parameter | Verified | T3, T8 | As W6a | As W6a |
| I3 | Gemstones, rituals, remedies | List with reason, instructions, advised for or against | Verified | T3; 11 of 14 as labelled on first contact, 14 of 14 now | None | “Lists what was recommended, in the words of the astrologer” |
| I4 | Communication quality | Own section, separate from correctness | Verified | T3 | As W6a | As W6a |
| I5 | Were reasons explained | Own section; missing reasons are flagged | Verified | T3; video 8:33 | A reason given much earlier can be overlooked | “Says when no reason was found” |
| I6 | Unanswered questions | List with state and time | Verified | T8 | In `al01` two of four listed questions had been answered (D4) | As W6d |
| I7 | Follow-up and expert review | Follow-ups, statements for an expert, commitments of both sides | Verified | T3 | None | As W17 |
| I8 | Overall score | 0 to 100, no score below 40% evidence | Verified | T8 | `ca02` got 46, expected were at most 40 | As W7 |
| I9 | Score per parameter | Seven parameters for consultations | Verified | T3; [rubric](EVALUATION_RUBRICS.md) | None | As W8 |
| I10 | Evidence with passages and times | As R9 | Partial | T10 | As W9: wearing instructions are often proved with the wrong passage (D3) | As W9 |
| I11 | References and assumptions | Reference with document and row at each statement | Verified | T3; [report](samples/au01/internal-report.pdf) | Sample documents | As W12 |
| I12 | Observable quality apart from domain judgement | “Judges how things were explained, not whether they are correct”; chart readings go to an expert | Verified | T3; video 8:58 | None | “Astrology itself is never judged” |

## Task 2: customer summary

Samples: [approved PDF](samples/au01/customer-summary.pdf), [draft with open points](samples/ca02/customer-summary-draft.txt).

| | Requirement | Product | Status | Evidence | Limitation | Words to use |
|---|---|---|---|---|---|---|
| C1 | Overview of the discussion | One sentence by the language model, the rest by rules | Partial | T11; video 9:40 | Two of 14 overviews contained something wrong (D1) | “A draft that a person has to read and approve” |
| C2 | Observations of the astrologer | Quoted | Verified | T11 | Misheard words are quoted as heard | “In the astrologer's words” |
| C3 | Gemstones recommended | Only from the conversation | Verified | T11: none invented in 14 drafts | None found | “No invented gemstone in 14 drafts that were read” |
| C4 | Reasons actually explained | Quoted, otherwise “not explained in this consultation” | Verified | T11; video 9:51 | None found | The same |
| C5 | Wearing instructions, if discussed | Finger, metal, day, weight and more, each with its passage | Verified | T11; T7: an added weight was found | None found | The same |
| C6 | Mantras, rituals, remedies | Unclear mantras are put up for confirmation | Partial | T11 | `ca03`: a condition about health was lost. `hc11`: a deadline became a day (D1) | As C1 |
| C7 | Next steps | Quoted | Verified | T11 | A very short answer such as “in two weeks” can be missed | As C1 |
| C8 | Never invent recommendations, reasons, quantities, instructions | Assembled from checked parts; figures and stones are compared once more | Verified | T11, T7; `test_customer_summary_contains_only_what_was_said` | The check does not understand meaning | “No invented stone, weight, price or mantra was found. Meaning has to be checked by a person” |
| C9 | Flag unclear or contradictory information | “Please confirm with us” | Verified | `test_contradictory_instructions_are_flagged_not_chosen`; video 9:06 | None | “Shows both versions and asks” |
| C10 | No internal scores or coaching | Separate data; internal words block the approval | Verified | T7: refused; `test_no_internal_information_reaches_the_customer` | In one benchmark draft a remark of the AI about its task got through (D1) | “Scores and comments are blocked” |
| C11 | Product links only when product and link are certain | Only when the approved catalogue holds exactly one product with a link | Implemented, not fully verified | `test_links_must_be_real_web_addresses`; code of `consultation.py` | The sample catalogue has no links, so none was ever shown | “Links only from the approved catalogue. The samples contain none” |
| C12 | Editable draft | Edit, submit, approve or send back, versions kept | Verified | T3, T7; video 9:55 to 10:12 | None | “Editable, and shared only after approval” |
| C13 | No claim of automatic delivery | The app sends nothing. It makes a PDF and a text | Verified | T3; video 10:17 | WhatsApp and email delivery are not implemented, on purpose | “A person shares it” |

## Submission

| | Requirement | Product | Status | Evidence | Limitation | Words to use |
|---|---|---|---|---|---|---|
| A1 | Tools and why | Technology, architecture and model decisions | Verified | [Technology](TECHNOLOGY_DECISIONS.md), [architecture decisions](ARCHITECTURE_DECISIONS.md), [models](MODEL_SELECTION.md) | None | – |
| A2 | Architecture and workflow diagrams | Diagrams in the documents and the executive summary | Verified | [System](SYSTEM_ARCHITECTURE.md), [AI](AI_ARCHITECTURE.md), [database](DATABASE_ARCHITECTURE.md) | None | – |
| A3 | End-to-end process | All workflows with pictures | Verified | [Workflows](WORKFLOWS.md); video | None | – |
| A4 | Source code and reproducible setup | This repository; fixed versions and checksums | Verified | T5, T6 | The complete Windows check ran some versions earlier | “Setup is tested automatically” |
| A5 | Sample inputs and outputs | Datasets with labels, nine sample reports | Verified | [Datasets](../datasets/README.md), [samples](samples/README.md) | Made up | “All sample data is synthetic” |
| A6 | Evaluation method and evidence | Method, results, raw files, readings by hand | Verified | [Method](AI_EVALUATION_METHODOLOGY.md), [report](TESTING_REPORT.md) | No human reviewers | “Measured on made-up data, labelled by the same author” |
| A7 | Examples of incomplete or unclear information | 16 situations | Verified | [Edge cases](EDGE_CASES.md); video 4:37, 8:10 | None | – |
| A8 | Errors and limitations | Open defects, limits, risk register | Verified | [Limitations](KNOWN_LIMITATIONS.md) | None | – |
| A9 | Accuracy safeguards and human review | Two gates, corrections, expert decisions, approval | Verified | T3, T7 | D7 | “People approve what a customer receives” |
| A10 | What a real deployment needs | Readiness, gates, decisions | Verified | [Readiness](PRODUCTION_READINESS.md), [deployment](DEPLOYMENT_GUIDE.md) | No permanent server exists | “Pilot candidate, not a production service” |
| A11 | Access and integrations | WhatsApp, Google, hosting, domain | Verified | [Costs and access](COST_ESTIMATION.md#access-permissions-and-decisions) | None | – |
| A12 | Operating costs with assumptions | Three sizes, calculator | Verified | [Costs](COST_ESTIMATION.md), `scripts/cost.py` | Indicative. Volumes, maintenance and the speed of a graphics card are assumed | “Indicative, not quoted” |
| A13 | Disclose AI tools and reused parts | README, licence audit | Verified | [README](../README.md#disclosure), [audit](LICENSE_AND_DEPENDENCY_AUDIT.md) | None | “Written with Claude Code. The product itself uses no outside AI service” |
| A14 | Separate working from proposed | This matrix, labels in all documents | Verified | This page | None | – |

## Owner's brief: acceptance criteria

The owner's build brief asked for more than the assignment. “phone: …” names a part of the test on Android emulators (T3), “measured” the results in the [testing report](TESTING_REPORT.md).

### WhatsApp

| Criterion | State | Evidence |
|---|---|---|
| Upload a screenshot | Verified | phone: whatsapp |
| Extract text | Verified | phone: whatsapp; measured |
| Show extraction confidence | Verified | Marks per message, note on the picture's quality |
| Flag unclear text | Verified | phone: uncertainty |
| Upload an exported chat | Verified | phone: whatsapp |
| Preserve message order | Verified | phone: whatsapp compares the order |
| Identify speakers where possible | Verified | Suggestions from names and wording, to be confirmed by a person (D7) |
| Allow extraction correction | Verified | phone: whatsapp |
| Generate weighted evaluation | Verified | phone: whatsapp |
| Show evidence for each score | Partial | phone: whatsapp. Some quotes do not support their finding ([T10](TESTING_REPORT.md#t10-does-the-evidence-support-the-finding)) |
| Handle insufficient context correctly | Verified | phone: uncertainty |
| Identify unanswered questions | Verified | phone: whatsapp; measured |
| Identify potentially unsupported claims | Verified | phone: knowledge; measured |
| Generate follow-up recommendations | Verified | phone: whatsapp |
| Display management analytics | Verified | phone: management, whatsapp |

### Calls

| Criterion | State | Evidence |
|---|---|---|
| Upload audio, upload video, process audio | Verified | phone: consultation; `test_every_offered_format_can_be_opened` |
| Generate transcription, show timestamps | Verified | phone: consultation; measured |
| Identify speakers where possible, flag uncertainty | Verified | phone: consultation, uncertainty; measured |
| Allow transcript inspection | Verified | phone: consultation |
| Consultation analysis with evidence-backed scores | Verified | phone: consultation |
| Internal management report | Verified | phone: consultation |
| Separate customer summary, editing, human approval | Verified | phone: consultation |

### Intelligence

| Criterion | State | Evidence |
|---|---|---|
| Structured product knowledge | Verified | `test_search_shows_the_exact_source` |
| Knowledge ingestion | Verified | phone: knowledge |
| Knowledge approval | Verified | phone: knowledge; `test_document_is_unused_until_approved` |
| Claim verification | Verified | phone: knowledge; measured |
| Risk identification | Verified | phone: whatsapp; measured |
| Follow-up recommendations | Verified | phone: whatsapp |
| Employee and astrologer analytics where data exists | Verified | phone: management, consultation, office |
| Human correction feedback | Verified | phone: office; `test_approved_corrections_become_a_test_set` |
| Audit history | Verified | phone: office; `test_audit_history_is_complete_and_cannot_be_changed` |

### Technical

| Criterion | State | Evidence |
|---|---|---|
| Android release build | Verified | Built on GitHub after every change |
| Installable APK | Verified | phone: all parts install the signed file |
| Backend, database and AI infrastructure deployed | Partial | Complete container setup, started, used, backed up and recovered automatically. **No server that is always on**: this needs AstroLaabh's hosting account and domain |
| Authentication working | Verified | phone: all parts; `test_auth.py` |
| Secure file processing | Verified | `test_uploads.py` |
| Actual end-to-end tests | Verified | phone: nine runs on three Android versions |
| Failure handling | Verified | phone: trouble; `test_worker.py` |
| Documentation | Verified | [README](../README.md) lists all documents |
| Reproducible build | Verified | Fixed versions and checksums for packages, models and containers. The README is followed on a new Windows computer at every change |
| Complete source code | Verified | This repository |
| Cost estimation | Verified | [COST_ESTIMATION.md](COST_ESTIMATION.md) |
| Final handover | Verified | [HANDOVER_CHECKLIST.md](HANDOVER_CHECKLIST.md) |

## Owner's brief: further requirements

| Requirement | State | Remark |
|---|---|---|
| Native Android app, no web portal | Verified | Kotlin, Jetpack Compose |
| No commercial AI service | Verified | All models run on the own server. No connection to an AI service exists in the code |
| Research documents, model comparison | Verified | [RESEARCH_REPORT.md](RESEARCH_REPORT.md), [MODEL_SELECTION.md](MODEL_SELECTION.md) |
| Twelve sections, 28 screens, no dead buttons | Verified | An automatic test presses every button on every screen |
| Dashboard with filters, trends, drill-down, export, sample mode | Verified | `test_analytics.py`; phone: management, whatsapp |
| 15 knowledge categories, CSV, XLSX, PDF, TXT, DOCX | Partial | All five formats are tested. The categories are grouped into nine kinds of documents. Fields such as SKU, price, availability and link are columns of the catalogue |
| Six statement states, audit trail | Verified | phone: knowledge |
| Rubrics can be changed, versions kept | Verified | phone: office; `test_rubric_change_is_a_new_version` |
| Coaching, astrologer quality, customer experience, opportunities, risks | Verified | phone: management. Opportunities never show money |
| Learning from corrections | Partial | Corrections are kept, approved and measured. Whether they improve results cannot be shown yet, because there are no real ones |
| Agents only where useful, checked output, retries, provenance | Verified | [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md#the-agents-in-the-brief-and-what-became-of-them) |
| Security list | Partial | See [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md). Virus scanner built, tested with a simulated one. No second factor |
| At least 30 test cases, positive, negative, boundary, failure | Verified | 55 labelled conversations, 22 screenshots, 15 recordings, 36 pairs of a statement and a reference |
| Listed measurements | Verified | [TESTING_REPORT.md](TESTING_REPORT.md) |
| Regression tests on every change of model, prompt, rubric, knowledge, parser | Verified | On GitHub after every push, and on the server when model, prompt, rubric or knowledge change |
| Four demonstrations | Verified | [DEMO_GUIDE.md](DEMO_GUIDE.md); phone: whatsapp, consultation, knowledge, uncertainty |
| Containers, three environments, health checks, backup, recovery, runbook | Verified | [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md), [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) |
| Signed APK tested on a device or emulator | Verified | Emulators with Android 8, 9 and 16. Not on a physical phone |
| 18 documents, presentation | Verified | [Documentation index](README.md), [presentation](AstroLaabh-Intelligence-Presentation.pdf) |
| Trained own model | Not implemented | Not possible without reviewed real conversations, and not claimed |
