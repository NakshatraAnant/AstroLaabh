# Product demonstration

The complete demonstration of 14 minutes, in nine chapters. Each part plays on this page. The players start without sound, so switch it on.

The film shows the signed app on an Android 16 emulator, connected to its own server with the real AI models. People, conversations, products, prices and voices are made up, and the narrator is a computer voice. What each minute proves is listed in the [video evidence index](VIDEO_EVIDENCE_INDEX.md).

These copies are smaller, 1280 × 720. The film in full size, with chapters and subtitles, is on [Google Drive](https://drive.google.com/drive/folders/1AqYo1R6HRnoq4vBZrNK3OUHDzr4mx6fE?usp=sharing).

| Chapter | Length | What it shows |
|---|---|---|
| [1. Introduction](#1-introduction) | 1:03 | Three conversations that nobody noticed, and what is real in this film |
| [2. Product architecture](#2-product-architecture) | 1:35 | What runs where, and who does what |
| [3. WhatsApp intelligence](#3-whatsapp-intelligence) | 3:05 | From a screenshot to a report card, bad pictures, and a chat that should worry a manager |
| [4. Management intelligence](#4-management-intelligence) | 1:20 | What needs attention, without reading every conversation |
| [5. Consultation intelligence](#5-consultation-intelligence) | 2:14 | A recorded talk between an astrologer and a customer, and what happens when nobody can hear it |
| [6. Internal and customer reports](#6-internal-and-customer-reports) | 1:10 | The same conversation, for two different readers |
| [7. Knowledge intelligence](#7-knowledge-intelligence) | 0:53 | Statements about products, compared with approved documents |
| [8. Technical validation](#8-technical-validation) | 1:27 | What was measured, and what was tested |
| [9. Limitations and next steps](#9-limitations-and-next-steps) | 1:18 | What is not proven, not built, or not possible |

## 1. Introduction

https://github.com/user-attachments/assets/abd8639e-0a72-4866-976c-14c6ccb7160d

<details>
<summary>What is said</summary>

A customer asks how many days delivery takes. There is no reply. Another one is promised a 100% result, guaranteed. A third asks her astrologer: will this definitely get me a promotion? Conversations like these decide whether people trust AstroLaabh. But no manager can read every chat, or listen to every call.

AstroLaabh Intelligence does the reading. It turns chats, calls and consultations into quality reports that people can check. Every score shows its reason. Every finding leads to the message behind it. And what could not be seen is never held against anybody. What follows is the real application: the signed Android app, filmed on an Android 16 emulator, connected to its own server, with AI models that really do the work.

Only the people and their conversations are made up. The app says so itself, in a banner that cannot be hidden.

</details>

## 2. Product architecture

https://github.com/user-attachments/assets/e1d423a5-1c0c-45a2-8b91-acd4e4c59154

<details>
<summary>What is said</summary>

The system has two parts: an app on the phone, and one server that AstroLaabh runs itself. The app is native Android, written in Kotlin. It talks to the server over an encrypted connection, and keeps no local copy of the conversations. On the server, an API handles sign-in, permissions, files and reports. PostgreSQL holds the data, the job queue and the audit history. The original files are stored encrypted.

The heavy work happens in a background worker. It reads the text in screenshots, turns speech into text, separates the voices, searches approved knowledge, and consults a language model. All of these are open models, and all of them run on this one server. No conversation is sent to an outside AI service.

The design follows one rule. Models observe. Rules verify. Arithmetic scores. People approve. The AI is never asked for a score. It answers small questions, such as: did the team say when the next step will happen? The score is then calculated from the answers, so it can be traced and repeated.

What comes out is a report for management, follow-ups, an overview of the whole team and, after a consultation, a summary for the customer. Twice, the process stops and waits for a person. Before the analysis, somebody confirms the text and the speakers. And before anything can reach a customer, somebody has to approve it.

</details>

## 3. WhatsApp intelligence

https://github.com/user-attachments/assets/8d5c363d-d01b-49f6-8ae0-e8584a656d90

https://github.com/user-attachments/assets/1346e62f-c10c-4c34-af70-01fcf84d58b0

<details>
<summary>What is said</summary>

Let's begin with a chat. A customer called Rohan wants a yellow sapphire for his wife. A manager uploads the screenshot. The app asks whose phone it came from, and who the team member is. A screenshot does not say, so the app does not guess. Five seconds later, the server has read the picture. The original stays available, so that picture and text can be compared.

If something was misread, a person corrects it. The message is marked as checked, and the first reading is kept. Then somebody confirms who wrote what. Only after that can the analysis begin. It took a little over two minutes here, on a server without a graphics card. We'll skip the wait. And this is the report card. 79 out of 100. The inner scale is the score. The brass ring around it shows how much could be judged from the evidence: here, 85%.

Six parameters make up the score. Understanding, communication and product knowledge are excellent. The next step is poor: the chat simply ends. One parameter has no score at all. Nothing was recommended in this chat, so nobody can judge how well it was explained. It is left out, and it counts against nobody. Behind each parameter is a list of what was looked for. A clear next step: missing. With the messages that show it. Each of these numbers opens the message itself. Rohan's last question was: how many days for delivery to Pune?

There is no reply. But the app does not claim that he never got one. It says: unclear. No reply follows in the material provided, and one may have been sent later. Statements about products are compared with approved references. This price matches the catalogue. And gaps turn into work: a possible missed opportunity, and a follow-up with a date, a priority, and a person who takes care of it.

What if the material is bad? A screenshot that nobody can read is refused, not guessed. A blurred one is read, with a warning. And a chat that has hardly begun gets no overall score. Now a chat that should worry a manager. It was exported from WhatsApp, and it is in Hinglish.

Neha asks whether a blue sapphire could harm her. Kabir replies: 100% result, guaranteed. Then: order today, tomorrow the price goes up. And finally: pay to my own number. 36 out of 100. But more important than the score are the warnings. A promised result. A payment to a personal account. And a price that does not match: he said 38,000 rupees. The approved price is 34,000. The manager speaks with Kabir, and closes the warning with a note. What was decided, and why, stays on record.

And when a reviewer disagrees with a score, the reviewer has the last word. The correction stands beside what the AI had given, together with the reason.

</details>

## 4. Management intelligence

https://github.com/user-attachments/assets/f3a9e42f-9896-4ea5-b509-e1caaf8684e9

<details>
<summary>What is said</summary>

One conversation is a detail. Together, they become a picture. This is the overview, after the server has worked through the complete sample data: 17 chats, 3 calls and 5 consultations. The two dials show the averages. Below them is what needs attention: high risks, questions without a full answer, statements to verify, follow-ups, and a customer summary that waits for approval. Each number opens the list behind it. In one consultation, somebody said: hessonite will cure his blood pressure in one month. He can stop the medicine.

A sentence like that must not wait until someone happens to come across it. The analytics show what the team misses most often, and in which share of the conversations. Every bar opens the conversations it comes from, with advice on what helps. What customers ask about. What they object to, in their own words. And possible missed opportunities, without any invented revenue, because no order data is connected. Employees appear in alphabetical order. They are not ranked, and nobody gets an average from fewer than three conversations.

What each person gets is coaching, and every suggestion says what it is based on.

</details>

## 5. Consultation intelligence

https://github.com/user-attachments/assets/a2d108ae-088a-4f98-a51f-f35b2cfcd4eb

https://github.com/user-attachments/assets/b110bbdb-23d2-4fcf-a1f2-befd9f59c2e6

<details>
<summary>What is said</summary>

Consultations are harder. They are long, they are spoken, and a single sentence can matter. A recording is added. The upload stays locked until somebody confirms that everyone agreed to be recorded. This is how it sounds. Both voices were made by a computer. \[Customer, recording\] Okay. So is there any remedy for this?

\[Astrologer\] Yes. I recommend a yellow sapphire, because it is the stone of Jupiter and your Jupiter needs strength for career matters. Two minutes of recording were transcribed in 42 seconds. Every passage has its time. The voices are only numbered. The app suggests who is who, says how sure it is, and a person confirms.

Speech recognition makes mistakes, and the app shows where to look. This number should be checked. And this mantra came out wrong. So a person listens to the passage again, and writes down what was really said. \[Astrologer\] Chant Om Brim Brihaspataye Namah one hundred and eight times on Thursdays.

If a recording is poor, nothing is filled in by guessing. Unclear speech is marked as unclear. And a voice that nobody knows is never used as evidence, for or against anyone. Consultations have a rubric of their own, with seven parameters. Did the astrologer understand the concern? Was there a reason for every remedy? Were the instructions clear?

94 out of 100. One thing is still missing: a reason for the mantra. What was recommended is listed in the astrologer's own words. A yellow sapphire, because it is the stone of Jupiter. 5.25 ratti, in gold, on the index finger, starting on a Thursday. Touch a number, and the passage opens, together with the recording at exactly that moment. What the system does not do is judge astrology. No document can confirm the reading of a chart, so that goes to a senior astrologer. And when an astrologer contradicts himself, first the middle finger, then the ring finger, the app does not choose.

It shows both, and asks for confirmation.

</details>

## 6. Internal and customer reports

https://github.com/user-attachments/assets/e95b6087-3414-49a7-bd53-5ca5dd849fc6

<details>
<summary>What is said</summary>

One consultation, two very different documents. The management report is internal, and its first line says so. It holds the scores, the evidence, the open points, the promises that were made, and suggestions for coaching. The customer summary has none of that. No scores, no comments. Only what was said: the reason for the visit, the gemstone and how to wear it, other remedies, and the next steps.

It is assembled from checked parts, and not written freely by a model. If no reason was given, it says exactly that. A person can edit it. And before anyone approves it, the server compares stones, weights, days and prices with the conversation once more. What it cannot find there has to be confirmed, point by point.

Then it is submitted, and approved by a manager or an expert.

Only now is there a PDF, and a text to copy. The app sends nothing by itself. A person decides to share it.

</details>

## 7. Knowledge intelligence

https://github.com/user-attachments/assets/8e5d85a4-1c9f-4fac-aac3-ffc48ae4d060

<details>
<summary>What is said</summary>

How does the system know whether a statement about a gemstone is true? It does not ask the AI. It compares the statement with documents that AstroLaabh has approved. Here, an employee makes statements about an opal: the finger, the day, and where it comes from. No approved document mentions opals yet. So the app calls them not verifiable. Not wrong. Now a wearing guide is added. The system finds eleven facts in it. But they count only after a person has compared and approved them.

The same chat is analysed again. Sunday is contradicted, because the guide says Friday. The origin is still open. And the ring finger is verified. Every result opens the exact passage, with its page. And an expert has the last word.

</details>

## 8. Technical validation

https://github.com/user-attachments/assets/6ff58b62-160a-4ac5-8805-b1bd810275ae

<details>
<summary>What is said</summary>

So how well does it work? These figures were measured on 19 made-up conversations that the program had never seen before. 35 of 43 customer questions were judged correctly. 72 of 84 behaviours. 16 of 17 expected warnings were raised. Speech is harder. In a clear consultation of twenty minutes, one word in fifteen was wrong, or spelled differently. In short recordings with noise or telephone sound, it was one in five. That is why a person checks the text.

The signed app passed all 193 steps of its phone test, on emulators with Android 16, 9 and 8. What you have been watching is that test, filmed. On GitHub, more than twelve hundred server tests run with every change. So do the app tests, a release build, the complete container setup, and the recovery of a backup on an empty machine.

For deployment, everything is packed into containers: the server, the worker, the database, and a daily encrypted backup. Only one door is open to the outside, and it is encrypted. Six roles decide who may see what. An employee sees only their own work, and no scores. And an audit history records every step, so that a later change would be noticed.

</details>

## 9. Limitations and next steps

https://github.com/user-attachments/assets/36fba873-4abd-4e53-b3d2-c14ecd086663

<details>
<summary>What is said</summary>

Just as important is what it cannot do yet. It has never seen a real customer conversation. Real ones will be harder. Before scores influence decisions about people, at least fifty real conversations should be labelled and measured, with the customers' consent.

There is no live connection to WhatsApp. Chats are uploaded, as screenshots or exports. The official way to connect is described, but not built. The import from Google Meet was tested against a copy of Google's interface, and not with a real account. And there is no live capture: Google is closing that interface in January 2027.

There is no permanent server yet. That needs AstroLaabh's own hosting account and domain. And the AI makes mistakes. That is why people check the text, review the findings, and approve what a customer receives.

AstroLaabh Intelligence reads what nobody has the time to read. It shows the evidence for what it says. It admits what it cannot know. And it leaves the decision to people.

</details>

## Corrections

- **Cut out on 27 December 2026:** two sentences about quoted messages and customer summaries. They claimed more than the checks behind them can show ([explanation](VIDEO_EVIDENCE_INDEX.md#correction-of-27-december-2026)).
- **Said too simply, in chapters 2 and 3:** a person confirms the speakers before the analysis. The server insists on that only when a speaker is unknown ([D7](KNOWN_LIMITATIONS.md#open-defects)).
- **Older figures, in chapter 8:** they come from the first contact with unseen conversations, before the last repairs. The [testing report](TESTING_REPORT.md) has both.
