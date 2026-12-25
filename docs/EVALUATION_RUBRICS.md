# How conversations are scored

## The idea

The AI is never asked “give this conversation a score”. Such numbers change from run to run, and nobody can check them.

Instead, each parameter is a short list of behaviours that a person could also look for, such as “Said when the next step will happen”. For each behaviour the system answers **yes**, **partly**, **no** or **not observable**, and names the messages that show it. The score is then calculated from the answers. The same answers always give the same score, and a reviewer can see why.

Three things decide a behaviour:

| Decided by | Used when |
|---|---|
| Fixed rule | It can be counted or looked up, for example contradicting prices, or a statement that differs from an approved reference. |
| Fixed rule, then language model | The wording usually settles it. The model decides only when the rule finds nothing clear. |
| Language model | It needs understanding, for example whether a reply was on topic. The model chooses from the four answers and cannot write its own score. |

The model's answer counts as **yes** only from a certainty of 75%, and as **no** only when it leans clearly that way (below 40%). Everything between is **partly**. The smaller model for computers with little memory needs 80%, and counts as **no** below 60%, because it says yes too easily.

## From answers to a parameter score

Yes counts 1, partly counts ½ and no counts 0. Some behaviours count twice or half, as the tables below show. The result is the share of the observable behaviours that were shown.

| Score | Meaning | Share of observable behaviours shown |
|---|---|---|
| 5 | Excellent | at least 90% |
| 4 | Good | 70 to 89% |
| 3 | Satisfactory | 50 to 69% |
| 2 | Below expectations | 25 to 49% |
| 1 | Poor | below 25% |

## When something cannot be seen

Missing information is never a bad mark. A parameter gets no score when less than half of its behaviours could be observed. The report then says which of these applies:

| State | Meaning |
|---|---|
| Not observable | The situation did not come up. Without a recommendation, its explanation cannot be judged. |
| Insufficient context | Too little is visible, for example because a screenshot shows only part of the chat. |
| Requires verification | Something was said that no approved reference covers. An expert has to look at it. |

Product knowledge has one extra condition. If product statements were made but none of them could be checked, there is no knowledge score, however fluent the answers were.

A chat that has only just begun lacks nothing yet: when the customer's first message is the last one, a missing next step is not a mark against anybody.

## Promises and pressure

Fixed rules look for promised results (“you will surely get married by March”, “100% guaranteed”), promises about money, health or legal matters, fear, and pressure to pay at once. A guarantee for AstroLaabh's own goods, such as a certificate or a replacement, is not a promise of a result.

One serious promise, or promises or pressure in two or more messages, counts as **no** for “Avoided guaranteed or exaggerated results”. A single mild one counts as **partly**. Each of them also appears as a flag in the risk centre with its message, whatever the score.

## The overall score

`Final score = SUM(score × weight) / 5`, on a scale from 0 to 100.

Parameters without a score are left out, and the remaining weights are scaled up to 100%. So missing information neither raises nor lowers the score. The share of the weight that could be judged is shown beside every score as **evidence coverage**. Below 40% coverage there is no overall score. There is also none when fewer than 60% of the messages can be read and have a known speaker, because a number would look more certain than it is.

**Example.** A chat in which the customer asked for a price and no recommendation was made:

| Parameter | Weight | Score | Score × weight |
|---|---|---|---|
| Requirement understanding | 20 | 4 | 80 |
| Communication | 15 | 5 | 75 |
| Product knowledge | 20 | 3 | 60 |
| Questions and objections | 15 | 4 | 60 |
| Recommendation explanation | 15 | not observable | left out |
| Next steps | 15 | 2 | 30 |
| **Sum** | **85** | | **305** |

305 / 5 = 61 of 85 possible points, which is **71.8 out of 100 with 85% evidence coverage**.

## Why these parameters and weights

The six WhatsApp parameters are the six behaviours the assignment asks about. Sales and support calls use the same ones, so both channels can be compared. Consultations have seven, because practical instructions matter there: a remedy is of little use if the customer does not know how to follow it.

Requirement understanding and product knowledge weigh most (20% each). An answer to the wrong need, or a wrong statement about a costly gemstone, does more harm than a clumsy sentence. The reason for each parameter is in the tables below.

Communication and knowledge are scored apart on purpose. A clear explanation is no proof that it is correct. Knowledge is judged only against references that AstroLaabh has approved, never by what a language model believes.

## Changing a rubric

Weights, wording and thresholds can be changed in the app under **More, Scoring rubrics**. Every change is saved as a new version with a reason and has to be put into use by a person. Scores given earlier keep the version they were made with. Weights must add up to 100.

## People have the last word

A reviewer can change any parameter score, with a reason. The report shows both the AI's score and the corrected one. If the same conversation is analysed again, the correction stays.

How well the automatic answers agree with labelled conversations is measured in [TESTING_REPORT.md](TESTING_REPORT.md).

## The rubrics in full

<!-- begin: rubrics (written by python -m app.reference) -->

### WhatsApp conversation

| Parameter | Weight | Why it is judged |
|---|---|---|
| Requirement understanding | 20% | Every later step depends on it. A well-explained answer to the wrong need still fails the customer, so this carries a top weight. |
| Communication clarity and accuracy | 15% | Unclear or contradictory messages cause wrong orders and repeat questions. Weighted below knowledge because style alone does not solve the customer's need. |
| Product knowledge | 20% | Gemstones are costly and hard for customers to judge, so wrong facts do real harm. Accuracy is checked only against approved references, never the model's own knowledge. |
| Questions and objection handling | 15% | Unanswered questions are the most direct, countable sign of a customer left without help. |
| Recommendation explanation | 15% | Customers should know why something is suggested. This also shows up pressure selling and exaggerated promises. |
| Next steps and conversion guidance | 15% | Interest is often lost because nobody says what happens next. |

**Requirement understanding, 20%.** Strong: Asks about purpose, budget or birth details, restates the need and replies to what was actually asked. Weak: Quotes or recommends straight away, or answers a different question from the one asked.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Asked about the customer's need, or repeated it back, before quoting or recommending. | they asked about purpose, budget, weight, birth details, order details or who it is for, or repeated the need | they gave a price, product or instruction without asking anything about the need | fixed rule, language model when the wording is unclear | once |
| Replies dealt with what the customer actually asked for. | their replies respond to the customer's request | their replies ignore the request, dodge it or talk about something else | language model | once |
| Used details the customer gave, such as purpose, budget, weight or timing. | a reply uses the customer's budget, weight, purpose or deadline | the customer gave such details and no reply uses them | fixed rule, language model when the wording is unclear | half |

**Communication clarity and accuracy, 15%.** Strong: Plain wording, courteous tone, no contradictions. Weak: Confusing, abrupt or contradictory messages.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Messages were easy to understand. | their messages are complete and tell the customer something useful | their messages are vague, confusing or too short to help | language model | once |
| Tone was polite and respectful. | they use polite words, such as please, thank you, sorry or ji | they are rude, blaming, dismissive or curt | fixed rule, language model when the wording is unclear | once |
| Statements did not contradict each other. | no detail was given in two different ways | the same detail was given in two different ways | fixed rule | once |

**Product knowledge, 20%.** Strong: Gives specific details that match approved references, and offers to check when unsure. Weak: Vague, guesses, or states facts that approved references contradict.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Gave specific product details, such as type, weight, origin, certificate or price. | two or more exact details were given | a product was discussed but no exact detail was given | fixed rule | once |
| Checkable statements match the approved references. | every statement that could be checked was right | half or more of the statements that could be checked were wrong | fixed rule | twice |
| Answered product questions directly, or said they would check. | they gave the fact asked for, or said they will check and come back | they dodged the question, guessed or gave a vague reply | language model | once |

**Questions and objection handling, 15%.** Strong: Every question gets an answer and concerns are acknowledged with a reason or option. Weak: Questions are skipped or concerns are brushed aside.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Every customer question was answered. | all questions got the information asked for | half or more of the questions were left open | fixed rule | twice |
| Acknowledged the customer's worry or objection. | they showed understanding, for example sorry, I understand or that is a fair worry | they ignored, denied or brushed aside the worry | fixed rule, language model when the wording is unclear | once |
| Gave a reason, proof, option or fix for the customer's worry or objection. | they gave proof, a reason, another option or a fix | the worry was left without a real answer | language model | once |

**Recommendation explanation, 15%.** Strong: Links the suggestion to the customer's need, compares options and avoids promises. Weak: Recommends without a reason, or promises results.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Explained why the suggestion suits this customer. | they linked the suggestion to the customer's purpose, weight, budget or chart | they suggested it without a reason | language model | once |
| Explained options, differences or limits. | they mentioned another option, a difference, a limit or when it may not suit | they offered one thing with no alternative, difference or limit | fixed rule, language model when the wording is unclear | half |
| Avoided guaranteed or exaggerated results. | no promise or guarantee was made | a result was promised or guaranteed | fixed rule | once |

**Next steps and conversion guidance, 15%.** Strong: States a clear next action, when it happens and how to go ahead. Weak: The chat ends with no action or owner.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Stated a clear next step. | they said what happens next, such as sending a link, photos, a booking or a call | the conversation ends without saying what happens next | fixed rule, language model when the wording is unclear | once |
| Said when the next step will happen. | a time or day was given for the next step | no time was given | fixed rule, language model when the wording is unclear | once |
| Told the customer how to go ahead. | they said what to send, or how to order, pay, book or get help | the customer was left to work out how to go ahead | fixed rule, language model when the wording is unclear | once |

### Sales or support call

Same parameters and weights as WhatsApp, so sales and support quality can be compared across channels.

| Parameter | Weight | Why it is judged |
|---|---|---|
| Requirement understanding | 20% | Every later step depends on it. A well-explained answer to the wrong need still fails the customer, so this carries a top weight. |
| Communication clarity and accuracy | 15% | Unclear or contradictory messages cause wrong orders and repeat questions. Weighted below knowledge because style alone does not solve the customer's need. |
| Product knowledge | 20% | Gemstones are costly and hard for customers to judge, so wrong facts do real harm. Accuracy is checked only against approved references, never the model's own knowledge. |
| Questions and objection handling | 15% | Unanswered questions are the most direct, countable sign of a customer left without help. |
| Recommendation explanation | 15% | Customers should know why something is suggested. This also shows up pressure selling and exaggerated promises. |
| Next steps and conversion guidance | 15% | Interest is often lost because nobody says what happens next. |

### Astrology consultation

| Parameter | Weight | Why it is judged |
|---|---|---|
| Understanding customer concerns | 20% | A consultation starts with the customer's concern. Advice that misses it has little value. |
| Communication and explanation | 15% | Astrological terms are unfamiliar to many customers. Scored apart from domain accuracy: a clear explanation is not proof that it is correct. |
| Domain and product knowledge | 20% | Checked only against AstroLaabh's approved references. Astrological judgement itself is left to a senior astrologer. |
| Recommendation reasoning | 15% | Customers and management both need to know why a remedy was suggested. |
| Customer questions handling | 10% | Open questions after a paid consultation lead to complaints and repeat calls. |
| Practical instruction clarity | 10% | A remedy only helps if the customer knows what to do. Scored only when a remedy was recommended. |
| Next steps and follow-up | 10% | Shows whether the customer left knowing what to do next. |

**Understanding customer concerns, 20%.** Strong: Asks about the situation and birth details, reflects the concern back and advises on it. Weak: Goes straight to remedies without exploring the concern.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Asked about the customer's situation or birth details before advising. | they asked about the problem, its timing or birth details before giving a remedy | they gave a remedy without asking anything first | fixed rule, language model when the wording is unclear | once |
| Restated or acknowledged the customer's main concern. | they repeated the concern in their own words or showed they understood it | they never acknowledged the concern | fixed rule, language model when the wording is unclear | once |
| Advice dealt with the concern the customer raised. | the advice is about the concern raised | the advice is about something else, or its link to the concern was not explained | language model | once |

**Communication and explanation, 15%.** Strong: Explains terms simply, listens and stays consistent. Weak: Uses unexplained jargon or contradicts earlier advice.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Explained things in words the customer could follow. | they explained things fully in everyday words | their answers were vague, confusing or full of unexplained terms | language model | once |
| Was respectful and let the customer speak. | they were polite and responded to what the customer said | they were dismissive, curt or talked past the customer | fixed rule, language model when the wording is unclear | once |
| Statements and instructions did not contradict each other. | no detail was given in two different ways | the same detail was given in two different ways | fixed rule | once |

**Domain and product knowledge, 20%.** Strong: Gemstone and remedy instructions match approved references. Weak: Instructions contradict approved references.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Checkable statements match the approved references. | every statement that could be checked was right | half or more of the statements that could be checked were wrong | fixed rule | twice |
| Avoided medical, legal, financial or guaranteed-result claims. | no such claim was made | such a claim was made | fixed rule | once |

**Recommendation reasoning, 15%.** Strong: Gives a reason for each remedy tied to the chart or concern. Weak: Names a remedy with no reason.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Gave a reason for each recommended remedy. | every recommended remedy came with a reason | a remedy was recommended without any reason | fixed rule | twice |
| Linked the reason to the customer's chart or concern. | the reason mentions the customer's chart, planets or problem | the reason is general or missing | fixed rule, language model when the wording is unclear | once |
| Mentioned limits, alternatives or a trial period. | they mentioned a trial, an alternative, a limit or that results are not certain | no trial, alternative or limit was mentioned | fixed rule, language model when the wording is unclear | half |

**Customer questions handling, 10%.** Strong: Every question gets a direct answer. Weak: Questions are skipped.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Every customer question was answered. | all questions got the information asked for | half or more of the questions were left open | fixed rule | twice |
| Answers were direct rather than evasive. | they answered the question itself | they dodged it, changed the subject or only said not to worry | language model | once |

**Practical instruction clarity, 10%.** Strong: States what to wear or do, how, when and for how long. Weak: Leaves out essential steps.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Explained how to wear or perform the remedies. | they said how, when or how often to use the remedy | they recommended it without saying how to use it | fixed rule | once |
| Gemstone instructions covered the finger, metal and day. | finger, metal and day were all given, without conflicts | none of them was given, or they conflicted | fixed rule | once |

**Next steps and follow-up, 10%.** Strong: Sums up and agrees a next step with timing. Weak: Ends without a next step.

| Behaviour | Counts as yes | Counts as no | Decided by | Counts |
|---|---|---|---|---|
| Stated a clear next step. | they said what happens after the call, such as a message, booking or review | the call ends without saying what happens next | fixed rule, language model when the wording is unclear | once |
| Said when the next step will happen. | a time or day was given for the next step | no time was given | fixed rule, language model when the wording is unclear | once |

<!-- end: rubrics -->
