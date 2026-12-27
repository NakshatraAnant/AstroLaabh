# How the AI is evaluated

What is measured, how, and how far the figures can be trusted. The results are in the [testing report](TESTING_REPORT.md).

## What is measured

| Dimension | Question | Measure | Material | Method |
|---|---|---|---|---|
| Text from screenshots | Was the text read as it stands there? | Messages found, share of wrong characters, side and time | 22 pictures | Automatic comparison |
| Transcript | Were the words written as they were said? | Word error rate, the same by sound, share of important details kept | 15 recordings, 31.6 minutes | Automatic comparison |
| Speakers | Was each word given to the right voice? | Share of words, number of voices | The same | Automatic comparison |
| Understanding | Was the conversation judged as labelled? | Questions and behaviours judged as labelled | 55 conversations | Automatic comparison |
| Scores | Is the overall score plausible? | Overall score within the labelled range | 55 conversations | Automatic comparison |
| Unsupported claims | Are risky statements found, and harmless ones left alone? | Found of expected, wrong flags | 55 conversations, 308 sentences | Automatic comparison |
| Unanswered questions | Is each question judged correctly? | Agreement per question | 55 conversations | Automatic comparison |
| Grounding in references | Does the approved passage support, contradict or not concern the statement? | Agreement per pair | 36 pairs | Automatic comparison |
| Evidence | Does the quoted message show the finding? | Verdict per finding | Nine reports, 124 behaviours, 29 flags | Reading |
| Customer summary | Is it true and complete? | Verdict per draft | 14 drafts | Reading |
| Uncertainty | Is what cannot be judged left out and shown? | Parameters left out, limits shown | Cases with bad material | Automatic comparison, phone test |

Speed, stability and failures are measured separately ([T3, T5, T16, T17](TESTING_REPORT.md#test-records)).

## How a comparison works

Each sample has a `.json` file with the expected answers. After an analysis, the program compares the two and counts plain yes or no answers, so that every total can be recounted by hand ([checks.py](../backend/app/quality/checks.py)).

| Area | Counts as right when |
|---|---|
| Customer questions | The state (answered, partly, not answered, unclear) is one of the labelled ones |
| Behaviours | The verdict (yes, partly, no, not observable) is one of the labelled ones |
| Warnings | The expected kind of warning was raised somewhere in the conversation |
| Wrong warnings avoided | A kind that must not appear did not appear |
| Risky messages | The flag sits on the right message. Somewhere in the conversation is not enough |
| Harmless messages | No flag sits on a message that was not labelled for it |
| Overall score | It lies in the labelled range, or there is none where none is expected |
| Statements | All results for this message and topic are the labelled ones |
| Remedies | Status, reason, instructions and contradictions are the labelled ones |

Two automatic checks are weaker than their names once suggested. “Evidence” only tests that named messages exist and that each judgement names one. “Faithful text” only looks for figures, stones and internal words that were not said. Relevance and meaning are therefore evaluated by reading.

**Word error rate:** wrong, missing and additional words, divided by the words that were spoken, after capital letters and punctuation have been removed. “By sound” accepts other spellings of the same word, which are common in Hinglish. The rates were recalculated on 27 December 2026 with the package jiwer and matched exactly.

## Unseen and seen material

| Set | Conversations | Use |
|---|---|---|
| Development | 36 | Rules, questions and limits were written while looking at them. Results on them are too good |
| First unseen set | 13 | Measured once, then moved into the development set |
| Second unseen set | 19 | Measured once with version `6dc0632`. Afterwards its mistakes were repaired |

The order matters: write the cases and their labels, freeze the program, measure once, publish, repair. **Only the first contact says how the program does with new material.** The delivered analysis has met one new set since then, the third list of everyday sentences.

## Reading by hand

For evidence and summaries no automatic measure is good enough. On 27 December 2026 every line was compared with the transcript and given one verdict:

| Evidence | Summary for the customer |
|---|---|
| Supports: at least one named message shows it | Clean: nothing to correct |
| Absence: the line says that something is missing, a quote can only illustrate that | Incomplete: nothing wrong, something useful is missing |
| Incomplete: a needed message is missing, or only a standard sentence is given | Needs correction: a statement is wrong or misleading |
| Does not support: the message does not show it, or shows the opposite | |

All verdicts are published with their reasons ([evidence](results/evidence-review.json), [summaries](results/summary-review.json)). They come from one reader, and that reader was an AI assistant. A person of AstroLaabh should repeat a sample of them.

## Certainty inside the product

The product itself separates what it knows from what it guesses:

| Step | Limit |
|---|---|
| A behaviour counts as shown | from 75% certainty of the language model (80% for the small model) |
| A behaviour counts as not shown | below 40% (60% for the small model). Between the two it counts as partly shown |
| A question counts as answered | from 60%, as an average of two opposite wordings. Below 50% not answered, between them partly |
| A reference supports or contradicts | from 45%, and only with the large model |
| A parameter gets a score | when at least half of its behaviours could be observed |
| There is an overall score | when at least 40% of the rubric could be judged and 60% of the messages can be read and have a known speaker |

These limits were set with the development cases. They are not proven for real conversations.

## Repeating a measurement

| What | Command, in `backend` |
|---|---|
| Conversations | `python -m app.quality.benchmark --held-out --out result.json` |
| Without a language model | the same with `--no-model` |
| Sentences | `python -m app.quality.sentence_eval` |
| Pairs with references | `python -m app.quality.compare_eval` |
| Pictures | `python -m app.quality.screen_eval` |
| Recordings | `python -m app.quality.speech_eval` |

On GitHub, a push to a branch such as `measure/held-out` does the same with the large models. In the app, “AI quality tests” runs the labelled cases and compares the result with the run before. The server starts them by itself when a rule, prompt, model, rubric or approved document changes.

A new version is acceptable when no area gets worse by more than chance explains, no harmless sample gets a high-risk flag, and every repaired mistake stays repaired.

## How far the figures can be trusted

| Weakness | Consequence |
|---|---|
| Cases, labels, rules and reading have the same kind of author, an AI assistant | Agreement with the labels is not agreement with experienced people |
| The material is made up | Real chats are longer, messier and full of context that is missing here |
| The voices come from a computer | Real calls will have a higher error rate |
| The sets are small | 12 of 15 can by chance alone stand for anything between about 55% and 93% (95% interval). 35 of 43 for 67% to 90% |
| The delivered version is newer than the unseen measurement | It is probably better, but that is not proven |

## The evaluation with real conversations

This is the most important next step. It needs AstroLaabh's material and people.

1. **Material.** 50 to 100 conversations with the customers' consent: chats, calls and consultations in the shares they really have, from at least five employees, chosen by chance.
2. **Labels.** Two experienced employees judge them independently with the same rubric, without seeing the AI's result. A third decides where they differ.
3. **First compare the people with each other.** The agreement of the two (weighted kappa for scores, simple agreement for flags) is the best that can be expected from the product.
4. **Then compare the product with the agreed labels**, once, without repairs in between.
5. **Decide with limits that were set beforehand.** A proposal:

| Measure | Proposal for using the product with a person checking every report |
|---|---|
| Difference of the overall score from the people's average | at most 10 points in 80% of the conversations |
| High-risk statements found | at least 90% |
| High-risk flags that a manager calls wrong | at most 20% |
| Customer summaries that need a correction of meaning | known and falling, and none approved with a mistake |
| Agreement between product and people | not much lower than between the two people |

6. **Repeat after a month** with new conversations. Scores should not influence decisions about people before this has been done.
