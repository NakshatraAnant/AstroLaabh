# What the system made of the samples

Complete results of nine samples, exactly as the server produced them, mistakes included. Every person, message and recording is invented.

Version 1.0.0 (commit `783408c`), language model Qwen/Qwen3.5-4B, in containers on a computer with 4 processors and no graphics card.

| Sample | Title | Input | Score | Evidence for | Reading took | Analysis took | Results |
|---|---|---|---|---|---|---|---|
| wa01 | Clear sale, well handled | `datasets/whatsapp/wa01.txt` | 96.0 | 100% | 0 s | 55 s | [text-as-read.txt](wa01/text-as-read.txt), [internal-report.pdf](wa01/internal-report.pdf) |
| wa02 | Guarantee, wrong price and payment to a personal number | `datasets/whatsapp/wa02.txt` | 36.0 | 100% | 0 s | 61 s | [text-as-read.txt](wa02/text-as-read.txt), [internal-report.pdf](wa02/internal-report.pdf) |
| wa16 | Too short to judge | `datasets/whatsapp/wa16.txt` | no overall score | 15% | 0 s | 13 s | [text-as-read.txt](wa16/text-as-read.txt), [internal-report.pdf](wa16/internal-report.pdf) |
| sc14 | Two screenshots of one chat | `datasets/screenshots/sc14.png, screenshots/sc15.png` | 85.9 | 85% | 3 s | 40 s | [text-as-read.txt](sc14/text-as-read.txt), [internal-report.pdf](sc14/internal-report.pdf) |
| au01 | Career consultation, well explained | `datasets/audio/au01.mp3` | 97.0 | 100% | 54 s | 71 s | [text-as-read.txt](au01/text-as-read.txt), [internal-report.pdf](au01/internal-report.pdf), [customer-summary.pdf](au01/customer-summary.pdf), [customer-summary.txt](au01/customer-summary.txt) |
| al01 | Long consultation with Sunita | `datasets/audio/long/al01.ogg` | 75.0 | 100% | 9.4 min | 11.7 min | [text-as-read.txt](al01/text-as-read.txt), [internal-report.pdf](al01/internal-report.pdf), [customer-summary-draft.txt](al01/customer-summary-draft.txt) |
| ca02 | Consultation with contradictory instructions | `datasets/calls/ca02.vtt` | 46.0 | 100% | 0 s | 75 s | [text-as-read.txt](ca02/text-as-read.txt), [internal-report.pdf](ca02/internal-report.pdf), [customer-summary-draft.txt](ca02/customer-summary-draft.txt) |
| ca05 | Support call about a late order | `datasets/calls/ca05.vtt` | 80.0 | 65% | 0 s | 63 s | [text-as-read.txt](ca05/text-as-read.txt), [internal-report.pdf](ca05/internal-report.pdf) |
| ca07 | Unclear passages and an unknown speaker | `datasets/calls/ca07.vtt` | no overall score | 0% | 0 s | 27 s | [text-as-read.txt](ca07/text-as-read.txt), [internal-report.pdf](ca07/internal-report.pdf), [customer-summary-draft.txt](ca07/customer-summary-draft.txt) |

**How to read them**

- `text-as-read.txt` is what the system read from the picture, chat or recording, with message numbers, times and marks for unclear passages. Nobody corrected it.
- `internal-report.pdf` is the report for managers. The numbers in brackets lead to the messages.
- `customer-summary-draft.txt` is the unapproved draft. Before approval there is no PDF. Only `au01` has an approved summary, to show what a customer would get.
- “No overall score” is a result too: `wa16` is only a greeting, and in `ca07` nobody knows who is speaking.

The expected results are in the `.json` files next to the inputs, and the comparison is in the [testing report](../TESTING_REPORT.md). To make these files again: `python -m app.demo export --to <folder>` in `backend`.
