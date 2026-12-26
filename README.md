# AstroLaabh Intelligence

Turns WhatsApp chats, recorded calls and astrology consultations into quality reports that people can check. A native Android app, an own server, and AI models that run on that server. Nothing is sent to an outside AI service.

Every score shows its reason and the messages behind it. What could not be seen is left out of the score instead of counting against anybody. A customer summary contains only what was said, and a person has to approve it.

## What it does

| You add | You get |
|---|---|
| Screenshots or an exported chat from WhatsApp | The text beside the original, open for corrections. Then a report card with six scored parameters, unanswered questions, risky statements and follow-ups |
| A recorded call or consultation, audio or video | A transcript with times and speakers. Then the same report card, or for a consultation the management report and a separate summary for the customer |
| A catalogue, wearing guide or policy | Approved references, against which statements about products are checked |
| Everything together | A dashboard, employees and astrologers, risks, tasks, recurring gaps and open questions of customers |

## What it looks like

| ![Report card of a chat](docs/pictures/whatsapp-analyse-the-conversation.png) | ![The message behind a finding](docs/pictures/whatsapp-open-the-messages-behind-evidence.png) | ![Summary for the customer](docs/pictures/consultation-write-the-separate-summary.png) | ![Overview for management](docs/pictures/management-the-overview-shows-both-averages-dials.png) |
|---|---|---|---|
| Report card of a chat | The message behind a finding | Summary for the customer | Overview for management |

Taken by the phone test in the signed app, with sample data. [More pictures](docs/WALKTHROUGH.md).

## State

| Works and was tested | Limited | Not there |
|---|---|---|
| The whole way from upload to the approved PDF, with the signed app on Android emulators, the real server and the real models | Import from Google Meet was tested against a copy of Google's interface, not with a real account | A server that is always on. It needs AstroLaabh's hosting account and domain |
| Server in containers: start, use, backup, recovery on an empty machine | A server with a graphics card is prepared, but was never run | Live connection to WhatsApp, live recording of Google Meet. The first is described, the second is not possible any more from January 2027 |
| 55 made-up conversations, 22 pictures and 15 recordings with known answers | Real conversations were never used. They will be harder | A model trained for AstroLaabh |

How well it works, measured once on material that nobody had seen while building:

| | Result |
|---|---|
| Customer questions judged correctly | 35 of 43 |
| Behaviours judged as a person would | 72 of 84 |
| Expected warnings raised | 16 of 17 |
| Promises, pressure and complaints noticed when they are said in unusual words | 39 of 44 |
| Overall score in the expected range | 12 of 15 |
| Quoted messages that really exist and fit | 38 of 38 |
| Customer summaries without anything invented | 27 of 27 |
| Messages read from readable screenshots | 20 of 20 |
| Wrong or differently spelled words, consultation of 20 minutes | 6.6% |
| The same in short recordings with noise or telephone sound | 20.4% |

These are results with made-up data, written by the same author as the rules. The figures behind them, and what went wrong, are in the [testing report](docs/TESTING_REPORT.md).

## Try it

**On a Windows PC** (8 GB of memory are enough, 16 GB are better; about 7.5 GB of downloads):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup\setup-backend.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Demo
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -Only wa02,ca02
```

The first line installs Python, PostgreSQL and the models into the folder `.toolchain`, and nothing outside this project. If the PC does not have Microsoft's C++ runtime, it stops at once and names the download. The second starts the server and prints its address and the code of its certificate. The third analyses two sample conversations.

**On a server with Docker:** `cd deploy && ./start-testing.sh` starts a test server with sample data. Production is described in the [deployment guide](docs/DEPLOYMENT_GUIDE.md).

**On the phone:** install `release/AstroLaabh-Intelligence-1.0.0.apk` ([guide](docs/ANDROID_INSTALLATION_GUIDE.md)), enter the server's address, and follow the [demo guide](docs/DEMO_GUIDE.md).

## Folders

| Folder | Content |
|---|---|
| `android/` | The app: Kotlin, Jetpack Compose. Its tests, and the script that uses it on a phone |
| `backend/` | Server, background worker, analysis, quality tests: Python, FastAPI, PostgreSQL |
| `datasets/` | Sample conversations, pictures, recordings and knowledge, with the right answers |
| `deploy/` | Containers, secrets, start, recovery |
| `docs/` | Documents, results, sample reports |
| `models/` | List of the AI models with fixed versions and checksums. The models are downloaded |
| `release/` | The signed app, its checksum and the fingerprint of its certificate |
| `scripts/` | Setup, start, stop, sample data and backup on Windows, and a check of all these steps |

## Documents

| To | Read |
|---|---|
| See what was asked for, and where it is | [Requirements](docs/PRODUCT_REQUIREMENTS.md), [where they are met](docs/REQUIREMENT_TRACEABILITY.md) |
| Show it | [Presentation](docs/AstroLaabh-Intelligence-Presentation.pdf), [demo guide](docs/DEMO_GUIDE.md), [walkthrough in pictures](docs/WALKTHROUGH.md), [reports of the samples](docs/samples/README.md) |
| Understand the scores | [Rubrics](docs/EVALUATION_RUBRICS.md) |
| Judge how good it is | [Testing report](docs/TESTING_REPORT.md), [known limitations](docs/KNOWN_LIMITATIONS.md) |
| Understand how it is built | [System](docs/SYSTEM_ARCHITECTURE.md), [AI](docs/AI_ARCHITECTURE.md), [database](docs/DATABASE_ARCHITECTURE.md), [API](docs/API_DOCUMENTATION.md) |
| See why it was built this way | [Architecture decisions](docs/ARCHITECTURE_DECISIONS.md), [technology decisions](docs/TECHNOLOGY_DECISIONS.md), [model selection](docs/MODEL_SELECTION.md), [model research](docs/AI_MODEL_RESEARCH.md), [research report](docs/RESEARCH_REPORT.md) |
| Run it | [Deployment](docs/DEPLOYMENT_GUIDE.md), [app installation](docs/ANDROID_INSTALLATION_GUIDE.md), [operations](docs/OPERATIONS_RUNBOOK.md), [costs](docs/COST_ESTIMATION.md) |
| Check safety and rights | [Security and privacy](docs/SECURITY_AND_PRIVACY.md), [licences and dependencies](docs/LICENSE_AND_DEPENDENCY_AUDIT.md) |
| Take it over | [Handover checklist](docs/HANDOVER_CHECKLIST.md) |

## Disclosure

- **Made with an AI tool.** Claude Code by Anthropic wrote the code, tests, documents, sample conversations and presentation, from the assignment and the candidate's brief. The product itself does not use Claude or any other AI service.
- **AI models in the product** were made by others and are used unchanged, apart from compression: Qwen3.5, Whisper-Hindi2Hinglish, whisper-small, PP-OCR, pyannote segmentation, CAM++ and multilingual-e5-small. No model was trained here.
- **Other reused parts** are open-source libraries, fonts and tools. All of them are listed with version and licence in the [audit](docs/LICENSE_AND_DEPENDENCY_AUDIT.md).
- **All data is made up:** people, conversations, phone numbers, products, prices and references. The voices were produced by a computer. The app marks sample data with a banner that cannot be hidden.
- **Proposed, not built:** live messages from WhatsApp, several servers side by side, a second factor at sign-in. Where a document describes something that does not exist, it says so.

The repository contains no licence for the product's own code. Its owner decides about that.
