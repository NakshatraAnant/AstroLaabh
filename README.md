# AstroLaabh Intelligence

**Turns WhatsApp chats, calls and astrology consultations into quality reports that people can check.** Every finding names the message it comes from. Every customer summary needs a person's approval.

![The app with sample data: overview for management, report card of a chat, a flagged promise, a customer summary](docs/pictures/readme-overview.jpg)

| Works today | Tested | Not claimed |
|---|---|---|
| Signed Android app, own server, own AI models, from the upload to the approved PDF | 1,225 server tests, 193 of 193 steps with the signed app, AI measured on 55 labelled conversations | No real conversation was ever used. No live WhatsApp or Meet connection. No permanent server |

[Executive summary (PDF, 5 pages)](docs/AstroLaabh_Executive_Submission.pdf) · [Pictures](docs/WALKTHROUGH.md) · [Test results](docs/TESTING_REPORT.md) · [All documents](docs/README.md)

**State: a working, tested demonstration and pilot candidate, subject to the documented production dependencies and validation requirements.** Not a production service ([assessment](docs/PRODUCTION_READINESS.md)).

## The problem

Customers decide about a gemstone or a ritual because of what somebody wrote in a chat or said in a call. Hardly anybody ever reads these conversations again. So a question about delivery stays open, a salesperson guarantees a result, an astrologer names two different fingers for the same ring, and nobody notices.

An AI summary alone does not solve this. It reads well and can be wrong. This product therefore shows evidence instead of opinions, and leaves the decision to people.

## What it does

| You add | You get |
|---|---|
| Screenshots or an exported chat from WhatsApp | The text beside the original, open for corrections. A report card with six scored parameters, open questions, risky statements and follow-ups |
| A recorded call or consultation, or its transcript | A transcript with times and speakers. The same report card, or for a consultation the management report and a separate summary for the customer |
| A catalogue, wearing guide or policy | Approved references, against which statements about products are checked |
| Everything together | An overview for management: risks, tasks, recurring gaps, employees and astrologers without a ranking |

What it does when it does not know: refuses unreadable pictures, asks about unknown speakers, gives no score when too little can be seen, sends unverified statements to an expert, and shows both versions of a contradiction ([16 cases](docs/EDGE_CASES.md)).

## How it works

![Seven steps. Read text, speakers and times. A person checks text and speakers. Ask: rules, then short questions to the model. Compare with approved documents. Score from the verdicts. Report with quotes copied from the text. A person approves what a customer gets.](docs/pictures/from-file-to-finding.png)

**Models observe, rules verify, arithmetic scores, people approve.** No model gives a score or decides whether a statement is true.

![Architecture. The Android app talks to one server run by AstroLaabh over HTTPS. On the server: proxy, API with 95 endpoints, daily encrypted backup, PostgreSQL 16 with data, job queue, access rules and audit history, encrypted files, and a worker that runs all AI models one after the other. The Google Meet import was tested against a copy only. WhatsApp Business is designed, not built.](docs/pictures/architecture.png)

| Layer | Technology |
|---|---|
| App | Kotlin, Jetpack Compose, OkHttp, WorkManager, Media3 |
| Server | Python 3.12, FastAPI, SQLAlchemy, PostgreSQL 16 with row-level security and job queue |
| AI, all on the own server | llama.cpp, CTranslate2, ONNX Runtime |
| Operation | Docker Compose, Caddy, GitHub Actions |

No conversation is sent to an outside AI service. More: [system architecture](docs/SYSTEM_ARCHITECTURE.md), [AI architecture](docs/AI_ARCHITECTURE.md).

## Watch it

https://github.com/user-attachments/assets/c7e7cfeb-0c79-41e8-acac-0a91e23361bc

*The executive preview, 66 seconds, with sound. All people, conversations and voices are made up.*

| More | What it shows |
|---|---|
| [Product demonstration, 14 minutes](docs/DEMONSTRATION_FILM.md) | The complete work with the app, in nine chapters that play in the browser |
| [Both films on Google Drive](https://drive.google.com/drive/folders/1AqYo1R6HRnoq4vBZrNK3OUHDzr4mx6fE?usp=sharing) | The same films as files in full size |
| [Walkthrough in pictures](docs/WALKTHROUGH.md) | 49 screens of the signed app, taken by the phone test |
| [Sample reports](docs/samples/README.md) | Nine conversations with the reports the server made of them |
| [Video evidence index](docs/VIDEO_EVIDENCE_INDEX.md) | Which minute of the films proves what |

## Try it

**On a Windows PC** (8 GB of memory are enough, 16 GB are better; about 7.5 GB of downloads):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup\setup-backend.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Demo
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -Only wa02,ca02
```

The first line installs Python, PostgreSQL and the AI models into the folders `.toolchain` and `models`, and nothing outside this project. If the PC does not have Microsoft's C++ runtime, it stops at once and names the download. The second starts the server and prints its address and the code of its certificate. The third analyses two sample conversations. These steps run on a fresh Windows computer at every push, without the AI models.

**On a server with Docker:** `cd deploy && ./start-testing.sh` starts a test server with sample data. Production is described in the [deployment guide](docs/DEPLOYMENT_GUIDE.md).

**On the phone:** install `release/AstroLaabh-Intelligence-1.0.0.apk` ([guide](docs/ANDROID_INSTALLATION_GUIDE.md)), enter the server's address, and follow the [demo guide](docs/DEMO_GUIDE.md): four demonstrations, 25 minutes.

## How well it works

The software: 1,225 of 1,225 server tests, 193 of 193 steps with the signed app on Android 16, 9 and 8, a backup restored completely on an empty server.

The judgement, measured once on 19 conversations that the program had never seen (large model):

| | Result |
|---|---|
| Customer questions judged as labelled | 35 of 43 |
| Behaviours judged as labelled | 72 of 84 |
| Expected warnings raised | 16 of 17 |
| Risky messages marked | 12 of 16 |
| Overall score in the expected range | 12 of 15 |
| Messages read from readable unseen screenshots | 20 of 20 |
| Words that differ, clear consultation of 20 minutes | 6.6% |
| The same in short recordings with noise or telephone sound | 20.4% |

Read one by one afterwards, with the delivered version:

| | Result |
|---|---|
| Quoted messages show the finding | 80 of 124 directly, 22 state that something is missing, 12 incomplete, **10 wrong** |
| Risk flags supported by their quote | 27 of 29 |
| Customer drafts | 5 clean, 5 incomplete, **4 of 14 had to be corrected.** No invented stone, weight, price or mantra |

**How to read these figures.** All material is made up. Conversations, expected answers and rules have the same author, an AI assistant, and no person has labelled anything yet. The first table belongs to a version before the last repairs. Real conversations will be harder. Methods, raw files, errors and withdrawn claims: [testing report](docs/TESTING_REPORT.md), [evaluation method](docs/AI_EVALUATION_METHODOLOGY.md).

## Security and privacy

Verified: six roles with 21 rights, checked again inside the database; Argon2id and lockout; encrypted files and backups; append-only audit history; uploads checked by their content; no export of a customer summary without approval. No passwords, keys or customer data in this repository or its history.

Open: no second factor, no test by outside experts, virus scanner off by default, outgoing connections of the server not blocked. [Security and privacy](docs/SECURITY_AND_PRIVACY.md), [security review](docs/SECURITY_REVIEW.md).

## Limits

- It has never seen a real conversation, and it makes mistakes that sound convincing. People have to check.
- WhatsApp chats are uploaded. A live connection is [designed](docs/SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later), not built.
- It does not record a running Google Meet. The fallback of the assignment is shown: an uploaded recording or transcript. The import of finished meetings was tested against a copy of Google's interface only ([what was shown, and what is missing](docs/SYSTEM_ARCHITECTURE.md#google-meet)).
- It never judges astrology. It compares statements with documents that AstroLaabh has approved.
- Scores are for coaching. They should have no consequences before they were measured with real conversations.

All of them, with 13 open defects and a risk register: [known limitations](docs/KNOWN_LIMITATIONS.md).

## Repository

| Folder | Content |
|---|---|
| `android/` | The app, its tests, and the program that uses it on a phone |
| `backend/` | Server, worker, analysis, quality tests |
| `datasets/` | Sample conversations, pictures, recordings and knowledge, with the expected answers |
| `deploy/` | Containers, secrets, start, recovery |
| `docs/` | [Documents](docs/README.md), results, sample reports |
| `models/` | List of the AI models with fixed versions and checksums. The models are downloaded |
| `release/` | The signed app, its checksum and the fingerprint of its certificate |
| `scripts/` | Setup, start, stop, sample data, backup and costs |

## Disclosure

- **Made with an AI tool.** Claude Code by Anthropic wrote the code, tests, documents, sample conversations and presentation, from the assignment and the candidate's brief. The review of 27 December 2026 was made with Claude as well. The product itself does not use Claude or any other AI service.
- **AI models in the product** were made by others and are used unchanged, apart from compression: Qwen3.5, Whisper-Hindi2Hinglish, whisper-small, PP-OCR, pyannote segmentation, CAM++ and multilingual-e5-small. No model was trained here.
- **Other reused parts** are open-source libraries, fonts and tools, listed with version and licence in the [audit](docs/LICENSE_AND_DEPENDENCY_AUDIT.md).
- **All data is made up:** people, conversations, phone numbers, products, prices and references. The voices were produced by a computer. The app marks sample data with a banner that cannot be hidden.
- **Proposed, not built:** live messages from WhatsApp, several servers side by side, a second factor at sign-in.

## Ownership and licence

**This repository contains no licence for the product's own code, documents and data.** All rights stay with its owner. That it can be read publicly gives no right to copy, change, distribute or use it. Whoever wants to do that needs the owner's permission. Parts made by others stay under their own licences ([audit](docs/LICENSE_AND_DEPENDENCY_AUDIT.md)).
