# Executive overview

For readers who decide, not for those who build.

## The problem

AstroLaabh sells trust. A customer decides about a gemstone, a ritual or a consultation because of what somebody wrote in a chat or said in a call. These conversations are the business, and hardly anybody ever reads them again.

That has a price. A question about delivery stays open, and nobody notices. A salesperson guarantees a result, asks for payment to a private number, or names a wrong price. An astrologer says silver at the beginning and gold at the end. A sentence like “he can stop the medicine” is found by chance, or not at all.

## What was built

One system that reads both kinds of conversations and answers the same four questions about each: What was said? How good was it? What is the evidence? Who has to do something now?

| WhatsApp conversation intelligence | Consultation and call intelligence |
|---|---|
| Screenshots and exported chats | Recordings, transcripts, finished meetings |
| Text is read and checked by a person | Speech becomes text, voices are separated, a person checks |
| Six parameters | Six for sales and support, seven for consultations |
| Open questions, risks, wrong prices | The same, and remedies with reasons and instructions |
| Report for management | Report for management, and a separate summary for the customer |

They are not two tools. Both turn a conversation into the same list of numbered messages. From there on they share the rubric, the evidence, the approved knowledge, the risks, the follow-ups and the overview for management.

**Customer interaction → evidence → AI reads → people check → quality → risks → management acts → follow-up → the team learns.**

## Why evidence, and not just a summary

A summary written by an AI is easy to make and hard to trust. This product demonstrates the difference itself: its own short summaries read well, and when 28 of them were compared with the conversations, 8 said something wrong.

So nothing important rests on a summary. A finding names its message, and one touch opens it. A score is calculated from small answers that a person can check. A product statement is compared with a document that AstroLaabh has approved. What cannot be seen is left out. And a customer receives only what a person has read and approved.

## What it can do for management

| Goal | How |
|---|---|
| The same quality from everybody | One rubric with reasons, visible to all |
| Less time for reviewing | Read what was flagged, and a random sample |
| No forgotten customers | Every open question becomes a task with a date |
| No dangerous promises | Guarantees, pressure, health and money promises are flagged with the sentence |
| Right product information | Prices, metals, days and origins are compared with approved documents |
| Better consultations | Were reasons given, were instructions clear, was there a contradiction? |
| Coaching instead of guessing | Advice with the messages it comes from. No ranking |
| Consistent care after a consultation | A summary in the same form for every customer |
| An overview that grows with the team | Gaps, objections and topics across all conversations |

## What it could save: a calculation, not a result

There is no real data yet, so there is no return to report. This is a calculation with assumptions, for the size of a small pilot (40 chats, 4 consultations of 30 minutes and 6 calls of 6 minutes per working day).

| Assumed time per item | Read and assess by hand | Check what the product prepared |
|---|---|---|
| Chat | 6 minutes | 2 minutes |
| Consultation | 40 minutes (listen, notes) | 10 minutes |
| Call | 9 minutes | 3 minutes |
| **Per day** | **7.6 hours** | **2.3 hours** |

**What follows from it:** looking at every conversation by hand would take a full-time person. With the product it would take a part of a day. The running cost of about ₹13,300 a month equals 44 hours of work at ₹300 per hour, which is 1.7 hours per working day. All these times are assumptions. The pilot should replace them with measured ones in its first two weeks.

## What exists today, and what does not

| Works, tested with made-up data | Not yet |
|---|---|
| Android app, server, own AI models, from upload to approved PDF | A real conversation. None was ever used |
| Scores, evidence, risks, follow-ups, overview | A permanent server |
| Knowledge base with approval | Live connection to WhatsApp |
| Backup and recovery | Google Meet with a real account |

**Position: a working, tested demonstration and pilot candidate, subject to the documented production dependencies and validation requirements** ([assessment](PRODUCTION_READINESS.md)).

## What to decide

1. Should there be a pilot, and who is responsible for it?
2. Which two people label 50 real conversations?
3. Who checks the legal side of recording and analysing?

Everything else can wait for the answer of step 2 ([roadmap](ROADMAP.md)).

**Evidence first. Decisions by people.**
