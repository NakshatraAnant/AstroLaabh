# Documentation

Start with the row that fits your question. Documents marked with ★ are enough for a first impression.

## For the evaluation

| Question | Document |
|---|---|
| What is it, in five pages? ★ | [Executive submission (PDF)](AstroLaabh_Executive_Submission.pdf) |
| Why does it matter for the business? | [Executive overview](EXECUTIVE_OVERVIEW.md) |
| Is every requirement met, and how is that proved? ★ | [Requirement traceability](REQUIREMENT_TRACEABILITY.md) |
| What does it look like? ★ | [Product demonstration (film)](DEMONSTRATION_FILM.md), [walkthrough in pictures](WALKTHROUGH.md), [video evidence index](VIDEO_EVIDENCE_INDEX.md), [presentation](AstroLaabh-Intelligence-Presentation.pdf) |
| What does it produce? | [Reports of nine samples](samples/README.md) |
| How well does it work? ★ | [Testing and evaluation report](TESTING_REPORT.md), [raw results](results/README.md) |
| How was that measured? | [Evaluation method](AI_EVALUATION_METHODOLOGY.md), [edge cases](EDGE_CASES.md) |
| How are scores made? | [Rubrics](EVALUATION_RUBRICS.md) |
| What does not work? ★ | [Known limitations, open defects and risks](KNOWN_LIMITATIONS.md) |
| Could it be used tomorrow? | [Production readiness](PRODUCTION_READINESS.md), [roadmap](ROADMAP.md) |
| What does it cost? | [Implementation and operating costs](COST_ESTIMATION.md) |

## The assignment, point by point

| In the assignment | Where it is answered | In the [film](DEMONSTRATION_FILM.md) |
|---|---|---|
| Task 1: upload, extraction, report card | [Workflows 1 to 5](WORKFLOWS.md), [sample reports](samples/README.md) | Chapter 3 |
| Task 1: rubric and evidence | [Evaluation rubrics](EVALUATION_RUBRICS.md) | Chapter 3 |
| Task 1: management view, follow-up actions | [Workflows 6, 7 and 13](WORKFLOWS.md) | Chapter 4 |
| Task 1: later live connection to WhatsApp | [Proposal](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later) | Chapter 9 |
| Task 2 A: Google Meet, fallback, what is missing | [Google Meet](SYSTEM_ARCHITECTURE.md#google-meet) | Chapter 9 |
| Task 2 B: recorded calls | [Workflows 8 to 10](WORKFLOWS.md) | Chapter 5 |
| Task 2: internal report, customer summary | [Workflows 10 and 11](WORKFLOWS.md), [sample reports](samples/README.md) | Chapter 6 |
| Tools and technologies | [Technology](TECHNOLOGY_DECISIONS.md), [AI models](MODEL_SELECTION.md) | Chapter 2 |
| System architecture | [System architecture](SYSTEM_ARCHITECTURE.md) | Chapter 2 |
| End-to-end workflow with human review | [Workflows](WORKFLOWS.md), [AI architecture](AI_ARCHITECTURE.md) | Chapters 3 and 5 |
| Build and execution | [Setup](../README.md#try-it), [source code](../README.md#repository), [sample inputs](../datasets/README.md), [sample outputs](samples/README.md) | – |
| Evaluation and testing | [Testing report](TESTING_REPORT.md), [incomplete and unclear examples](EDGE_CASES.md) | Chapter 8 |
| Limitations and safeguards | [Known limitations](KNOWN_LIMITATIONS.md), [production readiness](PRODUCTION_READINESS.md) | Chapter 9 |
| Practical implementation | [Access, integrations and costs](COST_ESTIMATION.md) | – |
| AI tools and reused parts | [Disclosure](../README.md#disclosure), [licences](LICENSE_AND_DEPENDENCY_AUDIT.md) | – |

Sentence by sentence, with the state of each point: [requirement traceability](REQUIREMENT_TRACEABILITY.md).

## For the people who work with it

| Task | Document |
|---|---|
| All workflows, step by step | [Workflows](WORKFLOWS.md) |
| Show it to somebody | [Demo guide](DEMO_GUIDE.md) |
| Install the app | [App installation](ANDROID_INSTALLATION_GUIDE.md) |
| Take it over | [Handover checklist](HANDOVER_CHECKLIST.md) |

## For engineers

| Topic | Document |
|---|---|
| The whole system | [System architecture](SYSTEM_ARCHITECTURE.md) |
| The AI | [AI architecture](AI_ARCHITECTURE.md), [model selection](MODEL_SELECTION.md), [model research](AI_MODEL_RESEARCH.md) |
| Interface | [API documentation](API_DOCUMENTATION.md) |
| Data | [Database](DATABASE_ARCHITECTURE.md) |
| Security | [Security and privacy](SECURITY_AND_PRIVACY.md), [security review](SECURITY_REVIEW.md) |
| Running it | [Deployment](DEPLOYMENT_GUIDE.md), [operations and troubleshooting](OPERATIONS_RUNBOOK.md) |
| Why it was built this way | [Architecture decisions](ARCHITECTURE_DECISIONS.md), [technology decisions](TECHNOLOGY_DECISIONS.md), [research](RESEARCH_REPORT.md) |
| Rights | [Licences and dependencies](LICENSE_AND_DEPENDENCY_AUDIT.md) |
| What was asked for | [Product requirements](PRODUCT_REQUIREMENTS.md) |

## Words used everywhere

| Status | Meaning |
|---|---|
| Verified | Tested directly, or supported by clear evidence that is named |
| Implemented, not fully verified | In the code, but not tested comprehensively |
| Partial | Only a part of the workflow works |
| Simulated | Shown with synthetic data, a stand-in or a copied interface |
| Proposed | Designed, not built |
| Not implemented | Nothing exists |

T1 to T18 are test records in the [testing report](TESTING_REPORT.md#test-records). D1 to D13 are [open defects](KNOWN_LIMITATIONS.md#open-defects). F1 to F12 are findings of the [security review](SECURITY_REVIEW.md#findings).

Some lists are written by a program from the code (endpoints, tables, settings, rubrics, models, licences, test cases). They stand between two marker lines, and a test fails when they are out of date: `python -m app.reference` in `backend` writes them again.
