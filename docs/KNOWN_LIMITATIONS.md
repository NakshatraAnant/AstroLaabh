# Known limitations, open defects and risks

What the product cannot do, does badly, or has not been tested with. Figures are explained in the [testing report](TESTING_REPORT.md).

## The most important ones

1. **It has never seen a real conversation.** All tests use made-up chats, drawn screenshots and computer voices. Real material will be harder. Before scores influence decisions about people, at least 50 real conversations should be labelled and measured, with the customers' consent.
2. **It makes mistakes, also in texts that sound convincing.** On first contact the large model judged 81% of customer questions and 86% of behaviours as labelled, and found 12 of 16 risky messages. In 4 of 14 customer drafts a person had to correct a statement. People have to check, and the app is built for that.
3. **It is not deployed.** The complete setup is built, started and tested automatically, but there is no server that is always on. This needs a hosting account and a domain name of AstroLaabh.
4. **The author of the rules also wrote the test cases and their expected answers**, and that author was an AI assistant. Nobody at AstroLaabh has judged the results yet.

## Open defects

Found by testing or by the review of 27 December 2026, and not repaired. The analysis code was left as it is, because a change could not have been measured again before the submission. D7, D8 and D10 are small changes in the server, D13 is one in the app.

| | Defect | Weight | What helps today | Proposed repair |
|---|---|---|---|---|
| D1 | **A customer draft can misstate something** (4 of 14): a condition is lost (“only if your health allows it”), “before Sunday” becomes “Sunday”, a debt is turned round, a remark of the AI gets into the overview | High | Nothing leaves the server without a person's approval | Keep conditions with the remedy they belong to. Refuse sentences in brackets and remarks about the text. Check the overview against the facts with a second question, or build it from quotes only |
| D2 | **The short internal summary can be wrong** (8 of 28), once as the opposite of the advice | High | It is marked as written by the AI. The findings below it are separate | Build it from checked facts, or show quotes instead |
| D3 | **Some findings quote the wrong message** (10 of 124, another 12 incompletely). Wearing instructions are proved with the message that recommends the stone | Medium | Every quote opens the conversation | Use the passages of the instructions, which are already stored. Name all question and answer pairs |
| D4 | **Answered questions can count as open**, and a verdict can contradict the list of questions (`al01`, `ca02`, `sc14`) | Medium | A reviewer can change the state of each question | Compare the verdict with the list before it is saved |
| D5 | **Single lines can sound like a reproach although nothing could be judged** (`ca07`, `wa16`) | Medium | Such parameters get no score | Hide the lines of a parameter that has no score |
| D6 | **Wrong flags** (2 of 29): “budget but no suggestion” although a stone within the budget was offered (`sc14`), “waiting for a reply” for an ordinary question (`ca05`) | Low | Flags can be closed with a reason | Compare the price that was offered with the budget. Demand an earlier unanswered message |
| D7 | **An analysis can start without a separate confirmation of the speakers** when the reader could suggest one for every message | Medium | Somebody has to start the analysis, and the page shows the suggested roles | Refuse the start until `speakers_confirmed` is set |
| D8 | **A team member recognised only by the name in an export counts in the figures of that person before anybody has confirmed it** | High for decisions about people | The page says “not confirmed”. Choose the person at upload | Count only conversations with a confirmed team member |
| D9 | An answer that does not name its topic can be missed (“Yes any time, even after a month”). “7k max” is not recognised as a budget. A second stone named in passing can change what a price is taken to belong to | Low | Corrections by a reviewer | Rules and tests for these forms |
| D10 | **API and worker can reach the internet.** Only the database is in a closed network. No conversation is sent anywhere, but that rests on the code and not on the network | Medium | Firewall of the server | Allow outgoing connections only to Google, and only when Meet is used ([review](SECURITY_REVIEW.md)) |
| D11 | One package with a known weakness: CVE-2026-137940 in Pillow 13.0.0. It concerns a function that this product does not use, and there is no corrected version yet | Low | Not reachable from uploads | Update as soon as there is one |
| D12 | **Weak conversations are scored a little too kindly:** 1 to 10 points above the expected range in `hw12`, `hw16`, `hw21` and `ca02` | Low | The flags are more important than the score | Adjust after the measurement with real conversations |
| D13 | **A dead end in the app:** sales and support conversations show “Customer summary, write a draft for the customer”, but the server only prepares one for consultations. “Write the draft” answers “not found” | Low | Use it for consultations only | Show the entry for consultations only |

## Risk register

| | Risk | Probability | Damage | What limits it today | Next step | Who |
|---|---|---|---|---|---|---|
| K1 | A wrong statement reaches a customer | Medium | High | Approval by a person, comparison of figures and stones | Second person approves (setting exists). Repair D1. Count corrections during the pilot | Approver, development |
| K2 | An employee is judged unfairly by a wrong score | Medium | High | Evidence, corrections, no ranking, no average below three conversations | No consequences from scores before the measurement with real conversations. Repair D8 | Management |
| K3 | A risky promise is not found | Medium | High | Rules and language model look at every message | Random checks of conversations without a flag | Quality reviewer |
| K4 | Personal data is seen by the wrong people | Low | High | Roles, rules in the database, encrypted files, audit history | VPN or second factor, outside security test, encrypted disk | Administrator |
| K5 | Conversations are analysed without valid consent | Medium | High | Confirmation is demanded for recordings and stored | Legal check of notice and consent before the first real upload | Management, lawyer |
| K6 | The storage key is lost | Low | Very high: files and backups unreadable | Warnings in the guides | Copy in a password manager before the first upload | Administrator |
| K7 | The server fails | Medium | Medium | Daily encrypted backup, tested recovery | Copy in another place, outside monitor, recovery exercise every month | Administrator |
| K8 | The queue does not get empty | Medium at medium size | Medium | One job at a time, small speech model to choose | Measure in the first weeks. Graphics card if needed, after a test | Administrator |
| K9 | Real recordings are understood much worse than the samples | High | Medium | Unclear passages are marked, text is checked by a person | Measure five hours of real calls | Quality reviewer |
| K10 | Reviewers have no time, and approve without reading | High | High | Points must be confirmed one by one | Plan 2.3 hours a day for the pilot. Analyse samples instead of everything | Management |
| K11 | Google or Meta change their interfaces or prices | Medium | Low | Upload works without them | Check before development | Management |
| K12 | The app cannot be updated because the signing key is lost | Low | High | It never leaves the PC | Copy of the key in a password manager now | Owner of the repository |

## WhatsApp

| Limit | What it means |
|---|---|
| No live connection | Chats are uploaded as screenshots or exports. The official way is described in [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later) and not built |
| Screenshots have no sender names | Left and right are recognised. Who that is has to be confirmed. In a group chat, everybody on the left counts as one side, and the name above a message is read as part of its text. Use the export for groups |
| “Today” and “Yesterday” | Are not turned into dates |
| Photos of a screen, unusual themes, stylised fonts | Not tested. Drawn screenshots with light, dark and WhatsApp's usual colours were |
| Voice notes, pictures and documents inside a chat | Are listed as media. Their content is not analysed. A voice note can be uploaded as a recording |
| Length | 1,500 messages and 400,000 characters per conversation. One message of more than 3,000 characters is divided into parts, and a note says so |
| Emojis | Are not read from screenshots. The message is marked “Emoji not read”, so that a person can add it. Exports keep them |

## Recordings

| Limit | What it means |
|---|---|
| Wrong words | With the large model, one word in fifteen was wrong or spelled differently in a clear consultation of 20 minutes, and one in five in short recordings with noise or telephone sound when they were measured for the first time. All voices were made by a computer. Names, chants and weights are the most frequent important mistakes |
| Mantras | Are often misheard. Unless every word fits an approved mantra, the customer summary asks for the exact words |
| Short replies | A quick “yes” or “fine” is sometimes added to the sentence of the other person |
| Who is speaking | Voices are numbered. People who talk at the same time are not separated: the passage goes to one of them |
| Number of speakers | Should be given on upload. Without it, similar voices are sometimes counted as one |
| Languages | Hindi, English and both mixed. Other Indian languages were not tested |
| Length | 60 minutes and 300 MB per recording |
| Time | On 4 processors without a graphics card, the large model needs between a third and two thirds of the recording's length, the small one a tenth to a fifth. The analysis comes on top: 6 to 15 minutes for a consultation of 20 minutes, depending on the computer |

## Google Meet

- **No live recording.** Google is switching off its own interface for that on 15 January 2027. A meeting bot of another company would work, but would send the consultation outside ([comparison](SYSTEM_ARCHITECTURE.md#google-meet)).
- **The import of finished recordings and transcripts was tested against a copy of Google's interface, not with a real account.** It needs a Google Workspace edition with recording or transcripts, and the host's permission. Details can differ in practice.
- Uploading a downloaded recording or transcript works without Google.

## Analysis and scores

- **Answers near a limit can change.** The same conversation can get another score on another computer: up to 6 points in the published runs, 9 in the worst case the project reported.
- **The small model is clearly weaker**, and does not compare statements with references. Reports name the model that was used.
- **Without a language model** less than half of the risks are found. The report says that only fixed rules were used. In this mode a forbidden promise may be missing from the score, because too little of the parameter could be judged. It is still raised as a high risk.
- **Risks and complaints in unusual words can be missed.** Of 44 such messages that it had never seen, the large model missed 5: a claim that a stone suits everybody, and four complaints that sound like plain facts (“The weight on the bill says 5 and my jeweller measured 4.2”). The small model missed 19.
- **Mood of the customer** comes from wording only. Irony is not recognised.
- **Astrology is never judged.** The product compares with approved documents. It does not know whether a recommendation is astrologically right.
- **Employees and astrologers are not ranked**, and nobody gets an average from fewer than three scored conversations. This is intended.

## Knowledge

- The catalogue, prices, wearing instructions and policies are **samples**. AstroLaabh has to upload and approve its own.
- Scanned pages are read by text recognition and marked, so that the person who approves them compares them with the original. Tables in PDF files are read less well than CSV or XLSX.
- Facts are taken from sentences and tables in usual forms. Unusual wording stays searchable text, but is not compared exactly.
- Hindi documents in Devanagari can be searched. Facts are read mainly from English and Hinglish.

## App

- The texts of the app are in English only. Conversations can be in Hindi or Hinglish.
- It needs a connection. There is no offline reading. If a connection dies without Android noticing it, for example in a lift, a page can wait up to a minute before it says so.
- If the connection breaks at the very moment of saving, the app cannot know whether it still arrived. A new task, team member, rubric draft or added message can then exist twice after a second attempt. Uploads, changed texts and approvals are protected against this.
- Filters on the overview, such as a team, change its numbers. The lists behind the numbers show everything, and the page says so.
- Android 8 or newer. There is no iPhone version.
- It was tested on Android emulators and not on a physical phone.
- Notices arrive within about 15 minutes, not at once, because the app does not use Google's push service.
- It is not in the Play Store.

## Security and operation

- No second factor at sign-in. For a server on the internet, add a VPN or a second factor.
- No outside security test has been made.
- The virus scanner is optional, and was tested with a simulated scanner only.
- There is no tool for changing the storage key.
- Text in the database is not encrypted column by column. The disk has to be encrypted by the operator.
- Limits of requests are counted per process, in memory.
- The setup with a graphics card is written, but was never run, because no such computer was available.
- One server. If it fails, the service is away until it is repaired or a backup is restored elsewhere.

## Learning

Approved corrections are collected as test examples. **No model was trained**, and nothing is retrained by itself. Whether corrections make the results better can only be shown when there are enough of them.

## What would help most

| Step | Effect |
|---|---|
| 50 to 100 real, labelled conversations and 5 hours of labelled calls | Honest figures, and the basis for every further improvement |
| AstroLaabh's real catalogue and wearing guide, approved by an expert | Statements can really be checked |
| A server with a graphics card | Larger models, results in seconds |
| A Google Workspace account and a WhatsApp Business number for tests | The two connections can be finished and tested |
