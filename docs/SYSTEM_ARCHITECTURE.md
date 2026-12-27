# System architecture

The technical architecture of AstroLaabh Intelligence 1.0.0. For the AI in detail see [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md), for the data [DATABASE_ARCHITECTURE.md](DATABASE_ARCHITECTURE.md), for the reasons [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

| Size of the system | |
|---|---|
| Android app | about 7,100 lines of Kotlin, one module, 48 pages tested |
| Server and worker | about 15,800 lines of Python |
| Interface | 95 endpoints under `/api/v1`, plus `/health` and `/ready` |
| Database | 37 tables, 4 migrations |
| AI models | 11 open models to choose from. The large set takes about 4.3 GB of disk, all on the own server |
| Tests | 1,225 for the server, 193 steps with the signed app |

## In one paragraph

A native Android app talks over HTTPS to one server that AstroLaabh runs itself. The server stores files encrypted, reads chats and recordings, checks statements against approved references, scores conversations and prepares reports. All AI models run on that server. Nothing is sent to an outside AI service. People correct what was read, review what was found and approve what a customer receives.

## Overview

```mermaid
flowchart LR
    subgraph phone["Android phone"]
        app["AstroLaabh Intelligence app"]
    end
    subgraph server["AstroLaabh's own server"]
        api["API<br/>sign-in, permissions, files, reports"]
        db[("PostgreSQL<br/>data, job queue, audit history")]
        store[("Encrypted files")]
        worker["Worker<br/>one job at a time"]
        ocr["Screenshot reader<br/>PP-OCRv5"]
        asr["Speech recognition<br/>and speaker separation"]
        rules["Rules<br/>questions, claims, behaviours"]
        llm["Language model<br/>Qwen3.5, own process"]
        search["Knowledge search<br/>words and meaning"]
    end
    google["Google Meet and Drive<br/>optional, only after connecting"]
    app -- "HTTPS" --> api
    api --> db
    api --> store
    worker --> db
    worker --> store
    worker --> ocr
    worker --> asr
    worker --> rules
    rules --> llm
    rules --> search
    worker -. "finished recordings and transcripts" .-> google
```

| Part | Technology | Task |
|---|---|---|
| App | Kotlin, Jetpack Compose | Every screen, uploads that survive interruptions, notices, playback |
| API | FastAPI on Uvicorn | Sign-in, permissions, files, reading and changing data. Never runs a model itself. |
| Worker | Python process | Reads, transcribes, analyses, imports knowledge, runs quality tests, removes expired data |
| Database | PostgreSQL 16 | All data, the job queue, access rules per row, audit history |
| Files | AES-256-GCM in a folder | Original screenshots, chats, recordings and documents |
| Language model | llama.cpp server | Started by the worker when needed, reachable only from the same computer |

### Parts of the server

| Part | Folder | Task |
|---|---|---|
| Interface | `app/api` | One file per area: sign-in, uploads, conversations, analysis, customer reports, analytics, knowledge, Google Meet, quality tests, administration |
| Core | `app/core` | Settings, database sessions with the scope of the person, permissions, tokens, encrypted storage, audit history, request limits |
| Reading | `app/services`: `whatsapp_export`, `whatsapp_screenshot`, `ocr`, `audio`, `speech`, `transcript_files`, `speakers` | Turns files into numbered messages with speaker, time and marks |
| Judging | `app/services`: `analysis`, `behaviours`, `signals`, `verification`, `consultation`, `context`, `llm`, `prompts` | Turns messages into findings, scores and drafts |
| Knowledge | `app/services`: `ingest`, `retrieval` | Reads documents, keeps approved facts, finds passages |
| Results | `app/services`: `reports`, `pdf`, `analytics` | Reports, PDF files, figures for management |
| Rules of the subject | `app/domain` | Rubrics, stones, planets, Hindi numbers, wording of promises and complaints |
| Worker | `app/worker` | Takes jobs, watches over them, starts models and stops them |
| Quality | `app/quality` | Measures the analysis against labelled samples |

The analysis does not know where a conversation came from. A screenshot, an export, a recording, a transcript and a Google Meet all end as the same list of messages. That is why both tasks of the assignment share one reporting workflow.

## The way of a conversation

```mermaid
flowchart TD
    up["Upload<br/>screenshots, export, recording, transcript or Google Meet"] --> check["Check file type, size, consent, duplicates"]
    check --> read["Read or transcribe<br/>mark unclear text, speakers and order"]
    read --> review{{"A person checks the text<br/>and confirms who is who"}}
    review --> analyse["Analyse<br/>facts, questions, claims, behaviours, score"]
    analyse --> report["Internal report<br/>every finding with its message"]
    analyse --> draft["Customer summary, draft<br/>consultations only"]
    report --> decide{{"Reviewers correct scores, decide risks<br/>Experts decide unclear claims"}}
    draft --> edit{{"A person edits and submits"}}
    edit --> approve{{"A manager or expert approves"}}
    approve --> share["PDF and text for WhatsApp or email"]
    decide --> follow["Follow-ups, coaching, management view"]
    decide --> examples["Approved corrections become test examples"]
```

The six-sided boxes are the points where the process waits for a person. Who is speaking has to be confirmed only when a speaker is unknown ([D7](KNOWN_LIMITATIONS.md#open-defects)). The app does not send anything to customers. It creates an approved file or text that a person shares.

## How a finding gets its evidence

```mermaid
flowchart TB
    m["Messages M1, M2, …<br/>stored once, numbers never change"] --> r["Rules<br/>price, day, promise, question"]
    m --> q["Language model<br/>one short question at a time,<br/>answers with a message number"]
    r --> f["Finding<br/>verdict and message numbers"]
    q --> f
    k["Approved references"] --> f
    f --> s["Score<br/>calculated from the verdicts"]
    f --> e["Report<br/>quotes copied from the stored text"]
    e --> p{{"A person opens the message,<br/>corrects or decides"}}
    p --> h["Correction stored beside<br/>the original finding"]
```

A quote is always a copy of the stored text, never something a model wrote. A number that does not exist cannot get into a report. Whether the right message was named is another question: in a review of nine reports, 10 of 124 links did not support their finding ([T10](TESTING_REPORT.md#t10-does-the-evidence-support-the-finding)).

## Division of work: observe, verify, calculate, approve

| Step | Done by | Reason |
|---|---|---|
| Which words were written or said | OCR and speech models | Nothing else can do it |
| Questions, promises, prices, days, metals, contradictions | Fixed rules | They can be found reliably by wording, always the same way |
| Whether a reply was on topic, clear or a real answer | Language model, one short question at a time | It needs understanding |
| Whether a product statement is true | Comparison with approved references | A language model is not a source of truth |
| Scores | Arithmetic | Traceable and repeatable |
| Release to a customer | A person | Responsibility cannot be automated |

Details are in [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md).

## Background work

Jobs are rows in the database. A worker takes the next one with `FOR UPDATE SKIP LOCKED`, so several workers can share the queue without doing anything twice.

- The worker signs its job every 20 seconds. A job without a sign of life for 180 seconds goes back into the queue.
- Temporary problems are tried again after 20 and then 40 seconds, three attempts in total. Problems that cannot go away by themselves, such as an unreadable file, are reported at once.
- The same request twice creates one job only.
- A running job can be cancelled in the app.
- Conversations go before quality tests and clean-up.
- One heavy model at a time: the worker unloads what the next job does not need. Each transcription runs in a process of its own, so its memory is returned completely.

## What happens when something fails

| Situation | Behaviour |
|---|---|
| The phone loses its connection | A page says so within seconds and keeps what it shows. The upload continues where it stopped, also after a restart of the phone |
| The server is not reachable | The app says so, keeps what is on the screen and offers to try again |
| The worker is not running | The app shows that work is waiting and that the worker is not answering |
| A model file is missing | The job fails with a clear message. No other model or outside service is used instead. |
| The language model gives an unusable answer | Up to three attempts. After that the behaviour counts as not observable, never as a guess. |
| A page of a chat cannot be read | It is kept and marked. Nothing is left out silently. |

## App structure

One module with clear layers. `core/net` holds the server connection and data types, `core/data` the sign-in and settings, `core/work` uploads and notices, `core/ui` the design system, and `feature/*` one package per area. A screen asks `Loading` for its data, which keeps earlier results visible while it refreshes. There is no local copy of customer data. The app keeps only settings, the encrypted refresh token and files that are waiting to be uploaded.

## On the server

```mermaid
flowchart TB
    phone["Phones"] -- "HTTPS 443" --> proxy
    subgraph host["One server, Docker Compose"]
        proxy["proxy<br/>Caddy, certificate"]
        subgraph app["Can reach the internet"]
            api["api"]
            worker["worker<br/>starts the language model as a process of its own"]
        end
        subgraph closed["Closed network"]
            db[("db<br/>PostgreSQL 16")]
            backup["backup<br/>daily, encrypted, keeps 14"]
        end
        prepare["prepare<br/>migrations, once at the start"]
        models["models<br/>download with checksums, once"]
        clam["clamav<br/>optional"]
        files[("Encrypted files")]
    end
    proxy --> api
    api --> db
    worker --> db
    backup --> db
    prepare --> db
    api --- files
    worker --- files
    api -.-> clam
```

All own containers run as an ordinary user, with a read-only file system and without special rights. Base images, packages and models are pinned to checksums.

## Layers of protection

| Layer | What it does |
|---|---|
| Transport | HTTPS only. A self-made certificate is compared once by its fingerprint |
| Sign-in | Argon2id, short access tokens, refresh tokens that work once, lockout |
| Permissions | 21 rights in six roles, checked at every call |
| Database | Checks every row again. The login of the server cannot change tables or the audit history |
| Files | AES-256-GCM, file by file |
| Uploads | Real type, size, unpacked size and dimensions are checked before anything is opened |
| AI | Uploaded text is data. Models have no tools, no network and no access to other data |
| People | Nothing reaches a customer without an approval |

## When more is needed

| Step | When | What changes |
|---|---|---|
| Larger server | The queue is not empty in the morning | Nothing in the program |
| Second worker | The same, with 5 GB of memory to spare | `--scale worker=2`. Implemented, not fully verified: tested with two workers in the automatic tests, not on a server |
| Graphics card | From about 250 chats and 25 consultations a day | `compose.gpu.yml`. Implemented, not verified: never run |
| Several servers | When one server is no longer safe enough | Files into object storage, database as a service. Proposed |
| More than some ten thousand passages of knowledge | | `pgvector` instead of the comparison in memory. Proposed |

## Environments

| | Development | Testing | Production |
|---|---|---|---|
| `ASTRO_ENVIRONMENT` | `development` | `testing` | `production` |
| Database | local PostgreSQL | a container with its own data; the automatic tests use a schema of their own per run | a container with its own data |
| Certificate | self-made, compared once by its fingerprint | the same, on port 8443 | from a public authority |
| API description | on | on | off |
| Sample accounts and data | allowed | allowed | refused |

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).

## Live WhatsApp messages: how it could be added later

This is a proposal. It is not built.

Meta offers an official way for businesses: the WhatsApp Business Platform. Since a business can now keep using the WhatsApp Business app and connect the same number (“coexistence”), sales staff would not have to change how they work.

1. AstroLaabh connects its number through a Meta Solution Partner or Tech Provider and agrees to share the chats.
2. Meta sends every new message to a webhook on the server: customers' messages, and messages staff send from the app (`smb_message_echoes`).
3. The server checks Meta's signature, stores the message with its real sender and time, and groups messages into conversations by pauses.
4. From there the existing path applies. Reading errors and uncertain speakers disappear, because sender and time are known.

What to know before deciding, as documented by Meta in December 2026:

- Up to 180 days of earlier one-to-one chats can be taken over, once, within 24 hours after connecting.
- Group chats are not included, and some app features such as broadcast lists stop working.
- Receiving messages is free. Replies sent through the platform are charged per message after a monthly free amount. Messages sent from the app stay free.
- Customers have to be informed, and a storage time has to be set.

Sources: [connecting a WhatsApp Business app number](https://developers.facebook.com/docs/whatsapp/embedded-signup/custom-flows/onboarding-business-app-users/), [prices](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing).

## Google Meet

**The product does not capture a running meeting.** That needs a Google Workspace account that may record, which was not available, or a meeting bot of another company, which was ruled out for privacy. So the fallback that the assignment allows is shown: a transcript and recordings of made-up consultations, uploaded by hand. From the upload on, everything really runs.

### From the meeting to the report

| Step | The fallback, as shown | With AstroLaabh's Google account, not tried yet |
|---|---|---|
| Consent | Whoever uploads confirms that everybody agreed. Until then the upload stays locked | The same before each import |
| Capture | The host records in Meet and downloads the recording or the transcript | The app lists finished meetings and fetches the recording or the transcript through Google's Meet REST API |
| Transcript | Whisper on the own server, or Google's transcript as VTT, SRT, TXT or DOCX | The same |
| Speakers | Voices are numbered, and a person says who is who | Names and times come with Google's transcript |
| Analysis, reports, approval | The same steps as for every conversation | The same |
| State | **Verified**, with made-up material | **Simulated**, tested against a copy of Google's interface |

### What a capture without manual upload still needs

| Way | What is missing | Assessment |
|---|---|---|
| Google's own recording, imported after the meeting | A Workspace edition with recording or transcripts, a Google Cloud project, the approval of the administrator, one test meeting | **Recommended.** The import is built, and the consultation goes from AstroLaabh's Google account straight to its own server |
| A meeting bot of another company, which joins as a participant | A contract, the consent of everybody, a host who lets it in | Possible, also with a free Google account ([example](https://www.recall.ai/product/meeting-bot-api/google-meet)). Not used, because the whole consultation would go to another company. Its recording could be uploaded like any other |
| Google's interface for live sound, the Meet Media API | – | Not used. Google switches it off on 15 January 2027 ([release notes](https://developers.google.com/workspace/meet/release-notes)) |
