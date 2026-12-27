# Measured results

The files behind the figures in the [testing report](../TESTING_REPORT.md). Each one says in `about` when, with which version and on what kind of computer it was measured. All conversations and recordings are made up.

**First time** means: the program saw this material for the first time, and nothing was adjusted to it before. Only these files say how the program does with new material. The others were measured with material whose mistakes had been repaired, or that was used while building.

| Files | What was measured | First time |
|---|---|---|
| `second-blind-4B`, `-2B`, `-rules-only` | 19 conversations, with the large model, the small model and no language model. **The figures to quote** | Yes |
| `first-blind-4B`, `-2B`, `-rules-only` | 13 other conversations, one version earlier | Yes |
| `everyday-sentences-first-time-4B`, `-2B` | 150 single sentences: which promises and complaints are found in wording nobody had prepared for, and what is wrongly flagged | Yes |
| `everyday-sentences-second-time-4B`, `-2B` | The same 150 sentences after the step that looks for risks was repaired, and a second list of 74 that it had never seen | Only the second list |
| `everyday-sentences-third-time-4B`, `-2B` | Both lists after a second repair, and a third one of 84 sentences that the program had never seen | Only the third list |
| `speech-held-out-blind-apex`, `-swift`, `-whisper-small` | Six short recordings with three speech models | Yes |
| `speech-long-20-minutes-apex`, `-swift` | The consultation of 20.5 minutes | Yes |
| `speech-long-59-minutes-apex`, `-swift` | The same consultation almost three times in a row, to test the greatest length | Yes, for its length |
| `long-consultation-first-time/` | The transcript, the internal report and the draft summary the server made of the long consultation | Yes |
| `second-set-after-repairs-4B`, `-2B` | The 19 conversations again with the final version | No |
| `speech-held-out-after-repairs-…` | The six short recordings again with the final version | No |
| `development-4B`, `-2B` | The 36 conversations used while building, with the final version | No |
| `speech-development-…` | The eight recordings used while building, with the final version | No |
| `screens-development` | 16 screenshots used while building | No |
| `screens-held-out` | Six screenshots made after the reader was finished | Yes |
| `evidence-review` | Do the quoted messages show the finding? 124 judged behaviours and 29 flags in the nine published reports, read one by one on 27 December 2026 | Yes, for this question |
| `summary-review` | What 14 customer drafts and 28 internal summaries say, compared with what was said. Read on the same day | Yes, for this question |
| `exported-chats` | 32 export formats written only for this check, and the 37 sample exports read again | Yes, for the formats |
| `server-walk` | 53 calls to the running server, 47 of them with an answer that was fixed beforehand, also attempts to get around the rules | Yes |
| `phone-test` | Every step of the phone test with the delivered app, on Android 16, 9 and 8, with its time and remarks | No. It is repeated after every repair of the app |
| `lost-network` | How long a page takes to say that the server cannot be reached, with the app before and after the repair | No |

**Two areas in the conversation files promise more than they check.** `evidence` only tests that named messages exist and that every judgement names one. `faithful text` only looks for figures, stones and internal words that were not said, in internal and customer summaries together. Whether a quote fits and a summary is true was read by hand (`evidence-review`, `summary-review`).

In the conversation files, `areas` holds the totals and `cases` lists for every case what differed from the expected answer. In the speech files, `recordings` holds what was heard. Reports of nine samples made with the final version are in [docs/samples](../samples/README.md).
