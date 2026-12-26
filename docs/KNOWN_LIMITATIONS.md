# Known limitations

What the product cannot do, does badly, or has not been tested with. Figures are in [TESTING_REPORT.md](TESTING_REPORT.md).

## The most important ones

1. **It has never seen a real conversation.** All tests use made-up chats, drawn screenshots and computer voices. Real material will be harder. Before scores influence decisions about people, at least 50 real conversations should be labelled and measured, with the customers' consent.
2. **It makes mistakes.** On conversations that nobody had tuned it for, the large model judged 81% of customer questions and 86% of behaviours as expected, and found 12 of 16 risky messages. Of single promises, pressure and health claims in everyday words that it had never seen, it found 15 of 16. People have to check important findings, and the app is built for that.
3. **It is not deployed.** The complete setup is built, started and tested automatically, but there is no server that is always on. This needs a hosting account and a domain name of AstroLaabh.
4. **The author of the rules also wrote the test cases and their expected answers.** Somebody else will find wording that nobody here thought of.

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

- **No live recording.** Google is switching off the interface for that on 15 January 2027.
- **The import of finished recordings and transcripts was tested against a copy of Google's interface, not with a real account.** It needs a Google Workspace edition with recording or transcripts, and the host's permission. Details can differ in practice.
- Uploading a downloaded recording or transcript works without Google.

## Analysis and scores

- **Answers near a limit can change.** The same conversation on another processor gave the same result in 97% of the checks. Scores differed by 1 to 2 points on average, and by 9 points in the worst case.
- **The small model is clearly weaker**, and does not compare statements with references. Reports name the model that was used.
- **Without a language model** less than half of the risks are found. The report says that only fixed rules were used. In this mode a forbidden promise may be missing from the score, because too little of the parameter could be judged. It is still raised as a high risk.
- **Known mistakes that remain:** an answer that does not name its topic can be missed (“Yes any time, even after a month”). “7k max” is not recognised as a budget. A second gemstone name in passing can change what a price is taken to belong to.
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
- One known security problem in a package: CVE-2026-137940 in Pillow 13.0.0. It concerns a function that this product does not use, and there is no corrected version yet.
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
