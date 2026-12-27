# Handover checklist

What is handed over, what must be kept safe, and what AstroLaabh has to do before real customers' conversations go in. Tick the boxes on the way.

The acceptance criteria of the brief, each with its evidence, are in [REQUIREMENT_TRACEABILITY.md](REQUIREMENT_TRACEABILITY.md#owners-brief-acceptance-criteria). What has to be true before the first real conversation and before daily use is in [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).

## What is handed over

| | Where | Check it |
|---|---|---|
| The app, signed | `release/AstroLaabh-Intelligence-1.0.0.apk` | Compare its SHA-256 with the file next to it, then [install it](ANDROID_INSTALLATION_GUIDE.md) |
| Source code of app, server and AI processing | `android/`, `backend/` | All tests pass on GitHub at every change |
| Database with its changes | `backend/migrations`, [DATABASE_ARCHITECTURE.md](DATABASE_ARCHITECTURE.md) | `prepare` runs them at every start |
| AI models with fixed versions and licences | `models/manifest.json`, [audit](LICENSE_AND_DEPENDENCY_AUDIT.md) | Downloaded during setup, each compared with its checksum |
| Installation for a server | `deploy/` | `bash deploy/check.sh` on any computer with Docker |
| Installation on a Windows PC, for trying it out | `scripts/` | `scripts\check.ps1` in a fresh copy of the project |
| Sample data with expected answers | `datasets/` | [datasets/README.md](../datasets/README.md) |
| Measured results, and reports of the samples | `docs/results/`, `docs/samples/` | [TESTING_REPORT.md](TESTING_REPORT.md) |
| Executive submission, 5 pages, and presentation, 20 slides | [Submission](AstroLaabh_Executive_Submission.pdf), [presentation](AstroLaabh-Intelligence-Presentation.pdf) | Every figure in them is also in the documents |
| Documents | `docs/` | The list is in the [index](README.md). Without a phone at hand, start with the [walkthrough in pictures](WALKTHROUGH.md) |

## What is not in the project, and must be kept safe

These things exist once. Nobody can make them again.

- [ ] **The app's signing key**, `.runtime\astrolaabh-release.p12` with `.runtime\android-signing.properties`, on the PC where the app was built. Without it no update can be installed over the app. Copy both into a password manager.
- [ ] **`server.env` of the server**, after `new-secrets.sh` has made it. Without `ASTRO_STORAGE_KEY` no uploaded file and no backup can be opened.
- [ ] A copy of the **backups** outside the server, at least once a week.
- [ ] The rights on the **GitHub repository**. It is public at the moment. Decide whether it should stay so. The automatic tests cost nothing only as long as it is public.

## Decisions AstroLaabh has to make

| Decision | Recommendation |
|---|---|
| Where does the server run? | In India, 8 processors and 16 GB for a pilot. Prices are in [COST_ESTIMATION.md](COST_ESTIMATION.md) |
| How long are conversations kept? | As short as useful. 365 days is set, 7 to 3,650 are possible (More, Settings) |
| Who approves customer summaries? | Somebody who was not in the consultation. “Approval by a second person” in the settings enforces that |
| Who approves knowledge and decides about statements? | One experienced astrologer with the role “expert” |
| How do customers and employees learn about it? | Before the first recording, in writing. Whether a consent is sufficient is a legal question ([SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md)) |
| May scores have consequences for employees? | Not before real conversations have been measured |

## Before the first real conversation

- [ ] Server rented, domain name points to it, ports 80 and 443 open ([steps](DEPLOYMENT_GUIDE.md#2-production-in-containers))
- [ ] `./new-secrets.sh` and `docker compose up -d --build --wait` finished, `server.env` saved elsewhere
- [ ] First administrator signed in, file with the first password deleted
- [ ] More, System state: database, worker and all models work
- [ ] Virus scanner switched on and tried with the EICAR test file. It needs 2 GB of memory
- [ ] Outgoing connections of the server closed, or limited to Google ([F5](SECURITY_REVIEW.md#findings))
- [ ] Open defects D1, D3, D7 and D8 repaired and measured again ([list](KNOWN_LIMITATIONS.md#open-defects))
- [ ] Own catalogue, wearing guide, claims policy and customer policy uploaded and approved. Until then every statement about products needs an expert
- [ ] Employees, astrologers and accounts created, each with the smallest suitable role
- [ ] One backup made, copied elsewhere, and restored once on another machine ([steps](OPERATIONS_RUNBOOK.md#going-back-to-a-backup))
- [ ] Consent for recordings settled
- [ ] The app tried on at least three real phones that the team uses

## The first month

- [ ] **50 real conversations** labelled by two experienced employees, independently, with the customers' consent. Compare them with the app's results, and the two people with each other
- [ ] Rubric adjusted after that. A change makes a new version, earlier scores stay as they were
- [ ] Every correction in the app gets a reason, and a second person approves it as a test case
- [ ] Open statements decided once a week, and missing products added to the knowledge base
- [ ] Time per consultation observed. If the queue is not empty in the morning, see [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md)

## Not included

| | What is needed |
|---|---|
| A server that is always on | Hosting account and domain name of AstroLaabh |
| Google Meet import with a real account | A Google Workspace edition with recording or transcripts, a Google Cloud project, half an hour for a test |
| Live WhatsApp messages | WhatsApp Business Platform account, then development ([proposal](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later)) |
| Publication in the Google Play Store | A developer account, a privacy statement, and a check whether a private distribution is enough |
| iPhone app, web pages | Not asked for |
| Second factor at sign-in | Development |
