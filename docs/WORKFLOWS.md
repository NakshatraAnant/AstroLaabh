# Workflows

How people work with AstroLaabh Intelligence, step by step. All pictures were taken by the phone test in the signed app with sample data. Who may do what is listed in the [API documentation](API_DOCUMENTATION.md#roles-and-permissions).

| | Workflow | Who | State |
|---|---|---|---|
| 1 | [Add WhatsApp screenshots](#1-add-whatsapp-screenshots) | Everybody except experts | Verified |
| 2 | [Add an exported chat](#2-add-an-exported-chat) | The same | Verified |
| 3 | [Check the text and the speakers](#3-check-the-text-and-the-speakers) | The same | Verified |
| 4 | [Start the analysis](#4-start-the-analysis) | The same | Verified |
| 5 | [Read a report card](#5-read-a-report-card) | Manager, reviewer, expert | Verified |
| 6 | [Decide about a risk](#6-decide-about-a-risk) | Manager, reviewer, expert | Verified |
| 7 | [Work with follow-ups](#7-work-with-follow-ups) | Everybody except experts | Verified |
| 8 | [Add a recorded call or consultation](#8-add-a-recorded-call-or-consultation) | Everybody except experts | Verified on computer voices |
| 9 | [Correct a transcript](#9-correct-a-transcript) | The same | Verified |
| 10 | [Read a consultation report](#10-read-a-consultation-report) | Manager, reviewer, expert | Verified |
| 11 | [Approve a customer summary](#11-approve-a-customer-summary) | Editor, then manager or expert | Verified |
| 12 | [Keep the knowledge base](#12-keep-the-knowledge-base) | Upload: manager, reviewer, expert. Approval: manager, expert | Verified |
| 13 | [Look at the whole team](#13-look-at-the-whole-team) | Manager, reviewer | Verified |
| 14 | [Import from Google Meet](#14-import-from-google-meet) | Manager, reviewer | Simulated |

```mermaid
flowchart LR
    a["Customer<br/>interaction"] --> b["Evidence<br/>is captured"] --> c["AI reads<br/>and judges"] --> d{{"People<br/>check"}} --> e["Quality<br/>and risks"] --> f["Management<br/>acts"] --> g["Follow-up<br/>with customer"] --> h["Team<br/>learns"]
    h -.-> a
```

## 1. Add WhatsApp screenshots

**When:** somebody has pictures of a chat on the phone.

1. “Add”, “Screenshots”. Up to 12 pictures (PNG, JPG, WEBP) of 15 MB, or a PDF. Pictures can also be shared from another app.
2. Say whose phone the pictures come from. A screenshot does not show it, so the app asks.
3. Choose the team member, if known.
4. “Upload”. Large files go in parts and continue after a break.

| ![Upload](pictures/whatsapp-choose-a-whatsapp-screenshot.png) | ![Original](pictures/whatsapp-compare-the-messages-original.png) |
|---|---|
| The app asks for the owner of the phone | The original stays beside the text |

**What can go wrong.** An unreadable picture is refused. A blurred one is read with a warning. Emojis are marked, not read.

## 2. Add an exported chat

**When:** the whole chat is needed, or a group chat.

1. In WhatsApp: open the chat, “Export chat”, without media.
2. Share the file with AstroLaabh Intelligence, or “Add”, “Exported chat”. TXT or ZIP, 10 MB, 1,500 messages.
3. The names in the export are compared with the names of the team. The app suggests who belongs to AstroLaabh.

**What can go wrong.** If a date can be read in two ways, the whole file is searched for evidence, and the assumption is written down. Media that is not in the export is listed as missing.

## 3. Check the text and the speakers

1. Open the conversation, “Check the text”, “Show the original”.
2. Marked messages first: “Unclear”, “Speaker not certain”, “Check numbers”.
3. Tap a message to correct it. The first reading is kept, and the message is marked as checked by a person. Messages can be added, removed and moved.
4. Say who is who, “Confirm speakers”.

| ![Correction](pictures/whatsapp-correct-one-message.png) | ![Warning](pictures/uncertainty-a-slightly-blurred-screenshot-warning.png) |
|---|---|
| A corrected message | A warning about a blurred picture |

**Please confirm the speakers and the team member every time.** The app demands it only when a speaker is unknown ([D7, D8](KNOWN_LIMITATIONS.md#open-defects)).

## 4. Start the analysis

1. “Start the analysis”. With an unknown speaker the app asks first.
2. The progress names each step. On four processors a chat takes one to three minutes. The app can be closed meanwhile.
3. “Analyse again” makes a new revision, for example after a correction. Decisions that people already made stay.

## 5. Read a report card

| Part | What it says |
|---|---|
| Dial | Inner scale: the score. Outer ring: how much of the rubric could be judged |
| Needs attention | The reasons why somebody should look at this conversation |
| Parameters | Score, reason, what was looked for, what would have been better |
| Customer questions | Each question with its state and answer |
| Statements | Each statement with the approved document it was compared with |

| ![Score](pictures/whatsapp-analyse-the-conversation.png) | ![Parameters](pictures/whatsapp-open-all-six-parameters.png) | ![Evidence](pictures/whatsapp-open-the-messages-behind-evidence.png) |
|---|---|---|
| Score and share of evidence | Parameters, one without a score | A number opens the message |

A reviewer who disagrees changes the score with a reason. Both values stay visible. **Open the messages before acting on a score:** in a review of nine reports, 10 of 124 findings quoted a message that did not support them.

## 6. Decide about a risk

1. “Home” or “Risks and interventions”. High risks first.
2. Read the message, not only the title.
3. “Resolve”, “Dismiss” or “Escalate”, always with a reason. The name and the time are recorded.

| ![Risk](pictures/whatsapp-decide-about-the-risk.png) | ![Escalated](pictures/management-an-escalated-risk-keeps-escalated.png) |
|---|---|
| A promised result, with the decision | A risk that was passed on |

## 7. Work with follow-ups

1. The analysis proposes tasks: answer an open question, correct a promise, check a commitment.
2. “Edit”: person, date, priority. Tasks can also be written by hand.
3. The person sees them under “Actions” and sets them to done.

![Follow-up](pictures/whatsapp-assign-a-follow-up.png)

## 8. Add a recorded call or consultation

1. Before the recording: everybody taking part has agreed to it and to the analysis.
2. “Add”, “Recording”. 14 audio and video formats, 300 MB, 60 minutes. Or “Transcript” with VTT, SRT, TXT or DOCX.
3. Confirm the consent. Before that the upload stays locked.
4. Choose the type (sales, support, consultation), the person, and the number of speakers if known.

| ![Consent](pictures/consultation-choose-a-recording-no-consent.png) | ![Voices](pictures/consultation-listen-to-the-recording.png) |
|---|---|
| Locked without consent | Voices are only numbered |

**What can go wrong.** People talking at the same time are not separated. Telephone sound and noise cost accuracy: one word in five differed in short, difficult samples.

## 9. Correct a transcript

1. “Check the text”, “Play recording”. A touch on a time plays that passage.
2. Marked passages first. Then names, numbers, stones, weights and mantras, because these mistakes matter most.
3. Say which voice is AstroLaabh, “Confirm speakers”.

| ![Transcript](pictures/consultation-correct-the-mantra.png) | ![Unclear](pictures/uncertainty-a-recording-with-unclear-passages.png) |
|---|---|
| A corrected mantra | Unclear speech stays unclear |

## 10. Read a consultation report

The internal report answers: was the concern understood, what was recommended and why, was it explained, what stayed open, what needs an expert. It judges **how** something was explained. It does not judge whether the astrology is right.

| ![Score](pictures/consultation-analyse-the-consultation.png) | ![Content](pictures/consultation-the-recommendation-its-reason.png) | ![Passage](pictures/consultation-open-the-passage-behind-it-evidence.png) |
|---|---|---|
| Seven parameters | Recommendation and reason | The passage with its sound |

“Management report” shares it as a PDF. It is marked “Internal, not for customers” on every page.

## 11. Approve a customer summary

| Step | Who | What the app does |
|---|---|---|
| Draft | – | Assembled from what was said. Contradictions stand under “Please confirm with us” |
| Edit | Manager, reviewer, expert, or the astrologer of this consultation | Compares figures and stones again after every change |
| Submit | The same | Refused while an internal word such as a score is in the text |
| Approve | Manager or expert. If the setting is on, somebody else than the one who submitted | Every open point has to be confirmed one by one |
| Share | A person | Only now there is a PDF and a text to copy. The app sends nothing |

| ![Draft](pictures/consultation-write-the-separate-summary.png) | ![Approval](pictures/consultation-submit-it-check-the-open-approve.png) | ![PDF](pictures/consultation-share-and-open-the-approved-pdf.png) |
|---|---|---|
| No scores, no comments | Point by point | After the approval |

Only consultations have a customer summary. In sales and support conversations the app shows the entry too, but no draft can be written there ([D13](KNOWN_LIMITATIONS.md#open-defects)).

**Read the whole text against the conversation before approving.** The automatic check finds figures and stones that nobody said. It does not find a lost condition or a wrong meaning. In 4 of 14 drafts a person had to correct one. Look at these four things: the first sentence, conditions (“only if …”), days and deadlines, and advice to see a doctor.

## 12. Keep the knowledge base

1. “Add”, “Catalogue, guide or policy”: CSV, XLSX, PDF, TXT, MD or DOCX, 25 MB.
2. The server reads facts such as price, metal, finger and day, and shows them with their place in the document.
3. A manager or expert compares and approves. Before that, the document changes nothing.
4. A new version replaces the old one. Old results still show the version they were made with.
5. Open statements (“Requires expert review”) are decided by an expert, with a reason.

| ![New guide](pictures/knowledge-add-a-new-wearing-guide.png) | ![Reference](pictures/knowledge-open-the-exact-reference-reference.png) | ![Expert](pictures/knowledge-the-expert-decides.png) |
|---|---|---|
| Read, but not approved yet | The exact passage | The last word |

## 13. Look at the whole team

| Page | What it is good for |
|---|---|
| Home | What needs attention today. Each number opens its list |
| Management analytics | Averages, trend, what is missed most often, what customers ask and object to |
| Employees, Astrologers | Alphabetical, not ranked. An average only from three scored conversations on. Coaching with its reason |
| Missed opportunities | Possible ones, never with an amount of money |

| ![Overview](pictures/management-the-overview-shows-both-averages-dials.png) | ![Gaps](pictures/management-what-is-missed-most-often-gaps.png) | ![Coaching](pictures/management-employees-in-alphabetical-order-coaching.png) |
|---|---|---|
| Overview | Recurring gaps | Coaching |

**Use the scores for coaching, not for consequences,** until real conversations have been measured ([method](AI_EVALUATION_METHODOLOGY.md#the-evaluation-with-real-conversations)).

## 14. Import from Google Meet

**State: Simulated.** Built and tested against a copy of Google's interface, never with a real account.

1. An administrator connects a Google Workspace account that is allowed to read recordings or transcripts.
2. “Add”, “Google Meet” lists finished meetings.
3. Confirm the consent, choose the meeting, import. From there on it is a recording or a transcript like any other.

Until then: download the recording or transcript from Google and upload it as in workflow 8. This works today. The product does not record a running meeting ([what that needs](SYSTEM_ARCHITECTURE.md#google-meet)).

![Google Meet](pictures/office-google-meet-the-page-says.png)
