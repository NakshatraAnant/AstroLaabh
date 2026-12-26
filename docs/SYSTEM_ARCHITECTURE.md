# System architecture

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

The six-sided boxes are the points where the process waits for a person. The app does not send anything to customers. It creates an approved file or text that a person shares.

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

| Route | State |
|---|---|
| Upload a Meet recording or transcript | Works |
| Import finished meetings from Google | Built and tested against example answers. Needs AstroLaabh's Google Cloud project and a Workspace plan with recording or transcripts before it can be tested for real. |
| Capture a running meeting | Not available. Google shuts down its interface for this, the Meet Media API, on 15 January 2027 ([release notes](https://developers.google.com/workspace/meet/release-notes)). |
