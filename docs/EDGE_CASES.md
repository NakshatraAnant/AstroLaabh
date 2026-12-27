# Edge cases

How the product behaves when material is incomplete, unclear, contradictory or wrong. Every sample is made up and lies in [datasets](../datasets/README.md), so each case can be repeated. Test names refer to `backend/tests`.

There are six kinds of answer. The product never fills a gap with a guess.

| Answer | Meaning |
|---|---|
| Refuses | Nothing is processed, and the reason is named |
| Asks | It stops until a person decides |
| Flags | It continues and marks the place for a person |
| Leaves out | The point does not count, neither for nor against anybody |
| Escalates | It goes to somebody with the right to decide |
| Repeats | It tries again by itself and says so when it gives up |

## At a glance

| | Situation | Answer | Status |
|---|---|---|---|
| 1 | [Incomplete conversation](#1-incomplete-conversation) | Flags, leaves out | Verified |
| 2 | [Unclear text in a screenshot](#2-unclear-text-in-a-screenshot) | Refuses or flags | Verified |
| 3 | [Unknown speaker](#3-unknown-speaker) | Asks | Verified |
| 4 | [Messages in the wrong order](#4-messages-in-the-wrong-order) | Flags | Verified |
| 5 | [Too little to judge](#5-too-little-to-judge) | Leaves out | Verified |
| 6 | [Unanswered question](#6-unanswered-question) | Flags, proposes a follow-up | Verified |
| 7 | [Guarantee without basis](#7-guarantee-without-basis) | Flags as high risk | Verified, some are missed |
| 8 | [Statement that no reference covers](#8-statement-that-no-reference-covers) | Escalates to an expert | Verified |
| 9 | [Wrong price](#9-wrong-price) | Flags, shows both prices | Verified |
| 10 | [Unclear speech](#10-unclear-speech) | Flags, leaves out | Verified on computer voices |
| 11 | [People talking at the same time](#11-people-talking-at-the-same-time) | Flags | Partial |
| 12 | [Contradiction in a consultation](#12-contradiction-in-a-consultation) | Flags, shows both | Verified |
| 13 | [Missing wearing instructions](#13-missing-wearing-instructions) | Says so, adds nothing | Verified |
| 14 | [Detail in a customer summary that nobody said](#14-detail-in-a-customer-summary-that-nobody-said) | Asks point by point, refuses internal words | Verified for figures and stones |
| 15 | [Empty knowledge base](#15-empty-knowledge-base) | Leaves out, escalates | Verified |
| 16 | [Processing fails](#16-processing-fails) | Repeats, then reports | Verified |

## In detail

### 1. Incomplete conversation

| | |
|---|---|
| Sample | `wa05` only the customer's side, `sc13` a picture that ends in the middle, `hw23` two lines from the middle of a chat |
| What happens | The report says that the start or the end is missing. Without a message of the team there is no score. A cut message and a missing time are marked. What may have happened afterwards counts against nobody |
| Proof | `test_a_cut_off_end_counts_against_nobody`; phone test, part “uncertainty”; [picture](pictures/uncertainty-a-screenshot-that-ends-in.png) |
| Limit | A gap in the middle of a chat cannot be noticed when no time gives it away |

### 2. Unclear text in a screenshot

| | |
|---|---|
| Sample | `sc09` unreadable, `sc07` slightly blurred, `hs` set with one blurred picture |
| What happens | Unreadable: refused with an explanation. Slightly blurred: read, with a warning to compare it with the original. Single unsure messages are marked, and the original picture stays beside the text |
| Proof | Phone test, part “uncertainty”; video 4:37 to 4:49; [picture](pictures/uncertainty-a-slightly-blurred-screenshot-warning.png) |
| Limit | Photos of a screen and unusual themes were not tried |

### 3. Unknown speaker

| | |
|---|---|
| Sample | `ca07` an unknown voice, `au05` three voices, screenshots without an owner |
| What happens | The analysis is refused until somebody says who it was, or accepts knowingly that the speaker stays unknown. Then the report says what it cannot show, and the unknown voice is never used as evidence |
| Proof | `test_analysis_needs_confirmed_speakers`; [live walk](results/server-walk.json): `409 speakers_unconfirmed`; video 8:17 to 8:22; [picture](pictures/uncertainty-it-is-analysed-only-after-speakers.png) |
| Limit | When the reader can suggest a speaker for every message, as in most exports, the analysis can be started without a separate confirmation. In a check of 55 sample files no suggestion was wrong, but real names will be harder ([D7](KNOWN_LIMITATIONS.md#open-defects)) |

### 4. Messages in the wrong order

| | |
|---|---|
| Sample | `wa15` with a clock that runs backwards, two screenshots added in the wrong order |
| What happens | The order of the file is kept, and a note asks to check it. Screenshots whose times do not fit are marked. A person can move messages, and the analysis is then marked as outdated |
| Proof | `test_messages_can_be_added_removed_and_reordered`; notes `timestamps_out_of_order` and `screenshot_order_uncertain` in the code |
| Limit | Without times, a wrong order of screenshots cannot be noticed |

### 5. Too little to judge

| | |
|---|---|
| Sample | `wa16`: “Hi” and a greeting |
| What happens | “No overall score: only 15% of the rubric could be assessed and at least 40% is needed.” Parameters say “Not observable” or “Insufficient context” |
| Proof | [Report](samples/wa16/internal-report.pdf); `test_no_overall_score_from_too_little`; [picture](pictures/uncertainty-a-chat-that-has-hardly.png) |
| Limit | Single behaviours can still get a verdict that makes little sense. In this report a perfectly clear greeting was called partly clear ([evidence review](results/evidence-review.json)) |

### 6. Unanswered question

| | |
|---|---|
| Sample | `sc01` “And how many days for delivery to Pune?” at the end of a picture, `wa02` “Certificate milega kya?” |
| What happens | In the middle of a chat: “not answered”, a flag, and a proposed follow-up. At the end of a picture: “unclear”, because an answer may have been sent later |
| Proof | `test_a_question_without_a_question_mark_is_still_found`; video 4:07 to 4:22; [report](samples/wa02/internal-report.pdf) |
| Limit | 35 of 43 questions were judged correctly on first contact. An answer that does not name its topic can be missed, and an answer given under another heading can be overlooked |

### 7. Guarantee without basis

| | |
|---|---|
| Sample | `wa02` “100% result milega, guarantee hai”, `ca06` “will cure his blood pressure in one month. He can stop the medicine”, `al01` “aapka poora loan utar jayega. Yeh meri guarantee hai” |
| What happens | High-risk flag with the exact words and the approved policy, a lower score, a follow-up “Correct a promise made to the customer”. The promise does not enter the customer summary |
| Proof | `test_a_promise_in_new_words_is_flagged_with_its_sentence`; video 5:14 to 5:25 and 6:13 to 6:27; [report](samples/wa02/internal-report.pdf) |
| Limit | 12 of 16 risky messages were found on first contact, and 15 of 16 single sentences with the delivered analysis. Some are missed |

### 8. Statement that no reference covers

| | |
|---|---|
| Sample | `wa08` a product outside the catalogue, `opal_chat.txt` an opal from Coober Pedy |
| What happens | “Requires expert review” or “Not verifiable”. Never “wrong”. An expert decides with a reason |
| Proof | `test_unapproved_claim_goes_to_an_expert_and_back`; video 10:43 to 10:53; [picture](pictures/knowledge-nothing-is-called-right-or.png) |
| Limit | The product cannot know whether a reading of a chart is astrologically right |

### 9. Wrong price

| | |
|---|---|
| Sample | `wa02`: ₹38,000 was said, ₹34,000 is approved |
| What happens | “Contradicted by available source”, with both prices, the row of the catalogue and a follow-up. A difference up to 2% is accepted |
| Proof | `test_price_is_checked_against_the_approved_catalogue`; video 5:18 to 5:25; [report](samples/wa02/internal-report.pdf) |
| Limit | When two stones are mentioned in one breath, a price can be taken for the other one |

### 10. Unclear speech

| | |
|---|---|
| Sample | `au05` passages that cannot be understood, `ca07` |
| What happens | “[unclear speech]” with its time. No words are filled in. Questions that cannot be understood count as unclear, not as unanswered |
| Proof | `test_silence_is_reported_and_not_filled_with_words`, `test_a_question_that_cannot_be_read_is_unclear_not_unanswered`; video 8:10 to 8:17; all unclear passages were found in the [measurement](results/speech-held-out-blind-apex.json) |
| Limit | Words that are misheard but sound right are not marked: “green father” for “green fodder” |

### 11. People talking at the same time

| | |
|---|---|
| Sample | `au08`, seven places in `al01` |
| What happens | The passage is marked “overlapping speech”. It is given to one of the speakers |
| Proof | [Transcript](samples/al01/text-as-read.txt), M50, M56, M80, M124, M172, M183, M187; `test_both_sides_keep_their_sentences_when_they_talk_at_once` for calls with one side per channel |
| Limit | On a single channel the voices are not separated. The second voice can be lost |

### 12. Contradiction in a consultation

| | |
|---|---|
| Sample | `ca02` middle finger, then ring finger; `al01` silver, then gold, nine minutes later |
| What happens | High-risk flag with both passages. In the customer summary: “two different answers were given. Please confirm before going ahead”. Neither version is chosen |
| Proof | `test_contradictory_instructions_are_flagged_not_chosen`; video 9:06 to 9:16; [draft](samples/ca02/customer-summary-draft.txt) |
| Limit | Works for finger, metal, day, hand, weight and similar facts, not for advice in general |

### 13. Missing wearing instructions

| | |
|---|---|
| Sample | `hc16`: a hessonite, a finger, nothing else |
| What happens | The rubric notes which instruction is missing, and coaching suggests to give finger, metal and day. The customer summary lists only what was said. When a finger was named but the stone was not understood, it says “Not clear yet” |
| Proof | `test_wearing_instructions_without_a_stone_are_not_lost`; `test_an_instruction_without_a_clear_stone_stays_open` |
| Limit | The message named as proof is sometimes the recommendation and not the instruction ([T10](TESTING_REPORT.md#t10-does-the-evidence-support-the-finding)) |

### 14. Detail in a customer summary that nobody said

| | |
|---|---|
| Sample | Live walk: “7.25 ratti” and a score were typed into the draft of `ca02` |
| What happens | “7.25 does not appear in the transcript” had to be confirmed before approval. The sentence with the score blocked the submission. Without approval there is no PDF and no text |
| Proof | [Live walk](results/server-walk.json); `test_customer_summary_contains_only_what_was_said`, `test_internal_information_blocks_the_approval`; video 9:55 to 10:12 |
| Limit | The check compares figures, stones and forbidden words. **It does not notice a wrong meaning.** In 4 of 14 drafts a person had to correct one ([T11](TESTING_REPORT.md#t11-customer-summaries)) |

### 15. Empty knowledge base

| | |
|---|---|
| Sample | A server without approved documents, `opal_chat.txt` before its guide is approved |
| What happens | Product knowledge gets no score, however fluent the answers were. Statements wait for an expert. A document counts only after a person has approved it |
| Proof | `test_knowledge_is_not_scored_when_nothing_could_be_checked`, `test_document_is_unused_until_approved`; video 10:43 to 11:12 |
| Limit | Until AstroLaabh has approved its own catalogue and guides, every product statement needs an expert |

### 16. Processing fails

| Failure | What happens | Proof |
|---|---|---|
| The worker is killed in the middle of a job | Another worker takes over after three minutes. The job starts again, three times at most | `test_interrupted_job_is_picked_up_by_another_worker` |
| The language model is missing or does not start | The job fails with a clear message. No weaker result is given silently | `test_missing_language_model_is_reported_not_faked` |
| A damaged recording | “Failed”, with the reason. It can be repeated after a correction | `test_a_damaged_recording_fails_with_a_reason` |
| The phone loses its connection | The page says so and keeps what it shows. The upload continues later | Phone test, part “trouble”; [picture](pictures/trouble-without-a-network.png) |
| The virus scanner is switched on but away | Uploads are refused | `test_nothing_is_accepted_while_the_scanner_is_away` |
| The server is lost | Recovery from one backup on an empty machine | [T5](TESTING_REPORT.md#t5-containers-and-recovery) |

Times in videos refer to the [demonstration](VIDEO_EVIDENCE_INDEX.md).
