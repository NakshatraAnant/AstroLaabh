# Demo guide

Four demonstrations, about 25 minutes in total. Everything shown is made up: people, products, prices and voices. The results are not. The server really reads the files and analyses them while you watch.

## Preparation, the day before

1. Start the server with sample data. On a Windows PC:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Demo
   ```
   On a server with Docker, see [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md#3-a-test-server-with-sample-data).
2. Load the sample conversations, so that the dashboard has something to show. Each one is really analysed. That takes about 40 minutes on a computer with 4 processors, and several hours on an older PC with 8 GB of memory. The results stay when the server is stopped and started again:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1
   ```
   If there is no time for this, eight of them take 5 to 10 minutes on 4 processors:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -Only wa01,wa02,wa16,sc14,au01,ca02,ca05,ca07
   ```
   If loading was stopped or a sample failed, for example because memory was short, run the same command again. It adds what is missing and repeats what failed.
3. Copy these files to the phone's Downloads folder: `sc01.png`, `sc07.png`, `sc09.png` and `sc13.png` from `datasets/screenshots`, `wa02.txt`, `wa08.txt` and `wa16.txt` from `datasets/whatsapp`, `au01.mp3` and `au05.mp3` from `datasets/audio`, `ca02.vtt` from `datasets/calls`, `sample_new_arrivals_guide.pdf` from `datasets/knowledge`, and `opal_chat.txt` from `android/device-test/files`.
4. Install the app ([ANDROID_INSTALLATION_GUIDE.md](ANDROID_INSTALLATION_GUIDE.md)), enter the server's address and compare the code of its certificate.
5. Sign in as `demo.manager@example.com`. The password is in `.runtime\first-logins.txt`.
6. On “More”, switch on “Show sample data”. A banner stays visible, so nobody takes the figures for real ones.

On the day itself, only step 1 is needed again. It prints the address of the PC. If that has changed, sign out in the app, choose “Use another server” and enter the new one.

**How long things take.** In the tests, on computers with 4 processors and the large models, the analysis of a chat took one to three minutes. The two-minute consultation took one to two minutes to transcribe, and one to three and a half to analyse. On an older PC with 8 GB of memory it takes longer, and transcribing a recording takes up to three times its length. For a short demonstration, upload the recording of demo 2 first and begin with demo 1.

## Demo 1: WhatsApp screenshot (6 minutes)

| | Do this | Point out |
|---|---|---|
| 1 | “Add”, “Screenshots”, “Choose pictures or a PDF from files”, `sc01.png` | Several pictures of one chat can be chosen together |
| 2 | “The team's phone”, choose Riya Sharma as team member, “Upload” | Who owns the phone is asked, not assumed |
| 3 | “Open the conversation”, “Check the text”, “Show the original” | Text and picture can be compared side by side |
| 4 | Tap a message, change it, “Save correction” | The first reading is kept, and the message is marked as checked by a person |
| 5 | “Confirm speakers” | The analysis waits until a person starts it. An unknown speaker stops it |
| 6 | “Start the analysis” | The progress names each step |
| 7 | The dial at the top | The inner scale is the score, the outer ring shows for how much of the rubric there was evidence |
| 8 | Tap any parameter | Score, reason, what was looked for, and what would have been better |
| 9 | Tap a message number such as “M4” | Every finding leads to the message it came from |
| 10 | “Customer questions” | “And how many days for delivery to Pune?” has no reply in the picture. The app says “Unclear”, because an answer may have been sent later |
| 11 | “Recommended follow-ups”, “Edit”, assign it to a person | It then appears on “Actions” |
| 12 | “Home” and “More”, “Management analytics” | The figures come from the analysed conversations only |

**A second example with a risk.** “Add”, “Exported chat”, `wa02.txt`. The employee promises a result and puts pressure on the customer. The analysis shows a high risk with the exact message. “Resolve” asks for a reason and records who decided.

## Demo 2: Recorded consultation (9 minutes)

| | Do this | Point out |
|---|---|---|
| 1 | “Add”, “Recording”, `au01.mp3` | “Upload” stays locked until consent is confirmed |
| 2 | Tick the consent, choose Acharya Dev, “Upload” | Large files are sent in parts and continue after an interruption |
| 3 | “Check the text” | Times, voices and unclear passages |
| 4 | “Play recording”, tap a time | The recording jumps to that passage |
| 5 | Correct the chant | Speech recognition cannot know every mantra, so people can correct it |
| 6 | Say which voice is the team, “Confirm speakers”, “Start the analysis” | Voices are only numbered until a person names them |
| 7 | “Gemstones, mantras and remedies” | What was recommended, the reason in the astrologer's own words, and wearing instructions |
| 8 | “Management report” | Internal, with scores, open questions and passages. It can be shared as a PDF |
| 9 | Back, “Customer summary”, “Write the draft” | No scores, no comments, only what was said |
| 10 | “Edit”, add a sentence, “Save” | Each version is kept |
| 11 | “Submit”, “Approve” | Everything the computer could not find in the recording has to be confirmed point by point. Without approval there is no PDF and no text to copy |
| 12 | “Copy text” or “Share PDF” | The app sends nothing by itself. A person shares it |

## Demo 3: Checking statements against approved knowledge (5 minutes)

This demo uses the chat `opal_chat.txt` from `android/device-test/files`. In it an employee says that an opal is set in silver, is first worn on a Sunday, and comes from Coober Pedy.

| | Do this | Point out |
|---|---|---|
| 1 | Upload and analyse `opal_chat.txt` | No approved document mentions opals yet. The statements are “Not verifiable” or “Requires expert review”, and not wrong |
| 2 | “Add”, “Catalogue, guide or policy”, `sample_new_arrivals_guide.pdf`, “Approved wearing instructions”, “This is sample data”, “Upload” | The document waits for approval and changes nothing yet |
| 3 | “Open the document” | The text and the facts that were read, with their page |
| 4 | “Approve” | Now it counts, as version 1 |
| 5 | Open the chat, “More actions”, “Analyse again” | The first result stays in the history |
| 6 | “Statements about products and remedies” | Silver is verified. Sunday is contradicted, because the guide says Friday. Coober Pedy is still open |
| 7 | “Open the reference” | The exact passage and its page |
| 8 | Sign out, sign in as `demo.expert@example.com`, “Decide as an expert” | An expert has the last word, with a reason |

## Demo 4: What the system does when it does not know (5 minutes)

| Situation | File | What happens |
|---|---|---|
| Unreadable picture | `sc09.png` | It is refused with an explanation. Nothing is guessed |
| Slightly blurred picture | `sc07.png` | It is read, with a warning to check the text carefully |
| Picture that ends in the middle | `sc13.png` | The cut message and the missing time are marked. What happened afterwards counts against nobody |
| Conversation that has hardly begun | `wa16.txt` | No overall score, and “Not observable” instead of a bad mark |
| Product that nobody has approved | `wa08.txt` | “Requires expert review” or “Not verifiable” |
| Contradictory instructions | `ca02.vtt`, under “Transcript” | Both versions are shown. In the customer summary they stand under “To confirm with the astrologer” |
| Unclear passages, a third voice | `au05.mp3`, choose 3 speakers | Unclear passages are marked. Without known speakers the analysis asks first |

With the sample data loaded, all these situations also exist as finished conversations.

**A long consultation.** `al01.ogg` from `datasets/audio/long` lasts 20 minutes. The metal of the ring is said twice, nine minutes apart and differently, and one question is answered 17 minutes after it was asked. It takes too long for a live demonstration, so load it the day before: `scripts\demo.ps1 -Only al01`.

## Management view

With the sample data loaded: “Home” (what needs attention), “More”, then “Management analytics”, “Employees”, “Astrologers”, “Risks and interventions”. Names are in alphabetical order. An average appears only after enough conversations, so that nobody is judged by a single chat. The period at the top applies to all these pages. Only the open work on “Home” is counted over all days, because it still needs somebody. When the period holds nothing, “Show all time” brings back older conversations.

## Questions that will come

| Question | Answer |
|---|---|
| Is it live from WhatsApp? | No. Screenshots and exports are uploaded. The official way to connect a number is described in [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later) |
| Does it record Google Meet? | No. The recording or transcript of a meeting is uploaded as a file. An import of finished meetings is built, but was tested only against a copy of Google's interface. [What is missing](SYSTEM_ARCHITECTURE.md#google-meet) |
| Does data go to OpenAI or Google? | No. All models run on this server |
| How often is it wrong? | On first contact 8 of 43 questions were judged differently from the label, and 4 of 16 risky messages were missed. In 4 of 14 customer drafts a person had to correct a statement. [TESTING_REPORT.md](TESTING_REPORT.md) has all figures |
| Can the summary go to the customer without reading it? | No. The app demands an approval, and the approval is needed: the automatic check finds figures and stones that nobody said, but not a lost condition |
| Was the AI trained on our data? | No. Approved corrections are collected, so that this becomes possible later |

## Afterwards

`scripts\demo.ps1 -Clear` deletes all sample conversations, `scripts\stop.ps1` stops the server.
