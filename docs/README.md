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
