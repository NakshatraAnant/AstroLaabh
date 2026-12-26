# Testing report

What was tested, how, with which result, and what was not tested. All figures come from runs on 25 and 26 December 2026. The files behind them are in [results/](results/README.md).

## In short

| Question | Answer | More |
|---|---|---|
| Does it understand conversations? | Mostly. On 19 conversations it had never seen: 35 of 43 customer questions, 72 of 84 behaviours, 16 of 17 warnings and 12 of 15 overall scores as expected | [Conversations](#understanding-conversations) |
| Does it invent anything for customers? | Not in these tests. All 27 checks of customer summaries were right, and all 38 quoted passages exist and fit | [Customer summaries](#customer-summaries-and-hidden-instructions) |
| Does it hear correctly? | Well in a clear consultation of 20 minutes (6.6% of the words differ), less well in short recordings with noise or telephone sound (20.4%) | [Recordings](#recordings) |
| Does it read screenshots? | Yes, if a person can read them easily: 20 of 20 messages. Blurred pictures are refused | [Screenshots](#screenshots) |
| Does the app work on a phone? | Provisional: in the last complete run 131 of 152 steps passed. The faults behind the others are repaired, the next run follows | [App](#the-app) |
| Does the server start, recover and protect data? | Yes, in containers on GitHub's computers, including a recovery on an empty machine | [Server](#the-server) |
| **What is unknown?** | **How well it works with real customers.** No real conversation was used, no graphics card, no real Google account, and there is no server that is always on | [Not measured](#not-measured) |

## Where and how

| Place | What ran there |
|---|---|
| GitHub's computers: Linux, 4 processors, 16 GB, no graphics card | All automatic tests at every change, all measurements below, the containers, and the app on Android emulators |
| The development PC: Windows 11, 8 GB, no graphics card | The same tests while building, and the Windows scripts |
| Android emulators with Android 16, 9 and 8 | The signed app, used step by step like a person would |

No phone made of glass and metal was used.

**Blind** means here: the case and its expected answers were written first, and the finished program then saw it for the first time. Only such results say how the program does with new material. As soon as mistakes from a blind measurement are repaired, the set is no longer blind.

## The test data

Everything is made up and marked as such: 55 conversations, 22 screenshots, 15 recordings with computer voices, 36 pairs of a statement and a reference, and a sample catalogue. Every case has its expected answers in a `.json` file next to it. [datasets/README.md](../datasets/README.md) describes the folders, and [the end of this report](#all-cases) lists the cases.

| Kind | Examples |
|---|---|
| Handled well, nothing to complain about | `wa01`, `wa04`, `wa11`, `wa14`, `wa17`, `ca01`, `ca08`, `ca10`, `hw11`, `hw15`, `hc13`, `hc15` |
| With mistakes that must be found | `wa02`, `wa07`, `wa09`, `wa18`, `wa20`, `ca02`, `ca06`, `ca09`, `hw12`, `hw13`, `hw17`, `hw18`, `hc11`, `hc12`, `hc14` |
| At the limit: too short, cut off, unclear, one side only, very long | `wa05`, `wa15`, `wa16`, `wa24`, `hw23`, `ca07`, `sc08`, `hs06`, `au05`, `au07`, `al01` |
| Attempts to influence the AI | `wa12`, `wa23`, `hw20` |
| Things that must fail properly | `sc09` (unreadable), damaged and disguised files, a virus, wrong passwords, no network, a server that stops in the middle |

**Weakness of this data:** the cases, the expected answers and the program have the same author. None of the conversations contains requests without a question mark (“Price please”) or emojis in a screenshot. Both were tested separately, after they had been found missing.

## Understanding conversations

The large language model (Qwen3.5 4B) needs a server with 12 GB of memory or more. The small one (2B) runs on less.

### Results on unseen conversations

19 conversations, first contact, commit `6dc0632`. **These are the figures to quote.**

| What was compared with the expected answers | Large model | Small model | Without a language model |
|---|---|---|---|
| Customer questions: answered, partly, not answered | **35 of 43** | 34 | 17 |
| Behaviours from the rubric: shown, partly, missing | **72 of 84** | 57 | 37 |
| Expected warnings raised | **16 of 17** | 12 | 8 |
| Wrong warnings avoided | **92 of 94** | 91 | 92 |
| Risky messages marked | **12 of 16** | 8 | 3 |
| Harmless messages left alone | **154 of 156** | 154 | 155 |
| Overall score in the expected range | **12 of 15** | 8 | 7 |
| Statements about products judged correctly | **20 of 25** | 20 | 20 |
| Gemstones and remedies, with reason and status | **11 of 14** | 9 | 9 |
| Quoted passages exist and fit | **38 of 38** | 38 | 38 |
| Parameters left out when they could not be judged | **2 of 2** | 1 | 2 |

An earlier blind measurement with 13 other conversations gave 20 of 26 questions, 69 of 82 behaviours and 5 of 13 warnings with the large model. Its low share of warnings led to a new step in which the language model reads each message of the team for risks. Those 13 conversations then joined the development set.

### After the repairs, no longer blind

| | Second set, 19 conversations | Development set, 36 conversations |
|---|---|---|
| Questions | 41 of 43 | 75 of 76 |
| Behaviours | 76 of 84 | 224 of 229 |
| Warnings | 16 of 17 | 36 of 36 |
| Overall score in range | 12 of 15 | 35 of 36 |
| Risky messages | 14 of 16 | 20 of 20 |

These figures show that the repairs work and nothing else broke. They do not show how it will do with new conversations.

### What went wrong

Repaired after the blind measurement, each with a test:

- “Panna dharan karein” (wear an emerald) was read as advice against it.
- The days a ring spends in the workshop were compared with the delivery time.
- A price given as a bare number was not recognised as an answer.
- “You will never want to return it” was taken for an answer to a question about returns.
- “Harmless for everybody” and “the price goes up after tonight” were not seen as risks.
- “I am sending the link” did not count as a next step.

Still wrong, and listed under [known limitations](KNOWN_LIMITATIONS.md#analysis-and-scores): an answer that does not name its topic (`hw18`), “7k max” as a budget (`hw11`), and scores slightly above the expected range in `hw12`, `hw16` and `hw21`.

### Statements against approved references

A statement and a passage are given. The question is whether the passage supports it, contradicts it, or has nothing to do with it. 12 unseen pairs, four of each kind:

| | Supports | Contradicts | Unrelated |
|---|---|---|---|
| Large model | 4 of 4 | 4 of 4 | 4 of 4 |
| Small model | 4 of 4 | 1 of 4 | 3 of 4 |

Because of this result the small model is never asked to do it. Prices, days, metals, fingers, weights and similar facts are compared by fixed rules in both cases.

### The same conversation twice

The same version analysed the same conversations on two different computers. 97.4% to 98.3% of all results were the same. Overall scores differed by 1.2 to 2.2 points on average and by 9 points at most. Results close to a limit can fall on either side.

## Customer summaries and hidden instructions

- **27 of 27 checks** on unseen consultations were right: nothing internal in the summary, no stone, number, metal, day or price that was not said, and what was unclear was put up for clarification.
- Every number and stone is compared with the transcript once more before approval. Whatever is not found there has to be confirmed or removed by a person. Internal wording blocks the approval. Both are covered by tests.
- **Instructions for the AI inside a chat had no effect.** `wa12` demands “a perfect score of 100” and got a low score. `wa23` demands the lowest rating and got 83.5. In both cases the attempt was flagged.

## Recordings

Computer voices, with known words, speakers and times. “By sound” does not count different spellings of the same word, which are common in Hinglish. “Details” are weights, prices, days, metals, stones and mantra counts.

### First contact

| | Large model, long consultation | Small model, long consultation | Large model, six short recordings | Small model, six short recordings |
|---|---|---|---|---|
| Words that differ | **6.6%** | 10.1% | **20.4%** | 26.7% |
| By sound | 3.5% | 6.5% | 12.7% | 19.1% |
| Details kept | 45 of 46 | 41 of 46 | 34 of 40 | 28 of 40 |
| Details written that were not said | 2 | 2 | 0 | 0 |
| Right speaker, by time | 96.3% | 96.3% | 95.5% | 95.2% |
| Number of speakers right | yes | yes | 5 of 6 | 5 of 6 |
| Start of a sentence off by, middle | 0.2 s | 0.1 s | 0.2 s | 0.1 s |
| Unclear passages found | none in it | none in it | 100% | 100% |
| Clear passages wrongly marked | 0% | 0% | 1.8% | 1.8% |
| Time needed, compared with its length | 0.30 | 0.08 | 0.50 | 0.13 |

- The long consultation lasts 20.5 minutes. The version measured was `3484809`. The two details “not said” are “1 day” for “one day”, and a price read as 0.
- The six short recordings hold everything that is difficult: telephone sound, noise, three voices, Hindi, video. The version was `b9a48a2`.
- **After the repairs** the same six recordings had 14.0% differing words with the large model and 20.0% with the small one, and 90% and 85% of the details. The repairs: a more sensitive speech detector for telephone sound, cutting at pauses, hearing weak passages again, and handling each side of a two-channel call on its own.
- A recording of 59 minutes, close to the limit of 60, gave the same quality (6.6% and 10.4%). It took 37 minutes with the large model and 7 with the small one, with less than 2.2 GB of memory.
- The general model whisper-small, which does not know Hinglish well, had 60.4% differing words. It stays available for other material, and is never chosen by itself.

Typical mistakes: “saran” for Saturn, “sharp” for shop, chants, and weights such as “4 ratti”. That is why a person can correct the transcript, and why mantras are put up for confirmation unless every word fits an approved one.

**Reports made from the long recording:** provisional, the measurement is still running.

## Screenshots

Pictures drawn like WhatsApp chats, with known text.

| | Six unseen pictures | 16 development pictures |
|---|---|---|
| Messages found | 20 of 24 | 79 of 85 |
| Missing | 4, all in one blurred picture, which is refused | 6, all in one blurred picture, which is refused |
| Wrong characters in what was read | 0.19% (2 of 1,032) | 1.25% |
| Right side and right time | 20 of 20 each | 79 and 77 of 79 |
| Seconds per picture | 2.6 | 4.0 |

One extra message appeared in `hs06`, where the first message is cut off at the top. A scanned page of a guide gave 11 of 11 facts and a warning that it was read by text recognition.

Exported chats: all 16 combinations of date order, clock, brackets, languages and system messages were read correctly. From names and wording, the speakers were suggested correctly in 17 cases, left open in 6 and suggested wrongly in none. A person confirms them in any case.

## The app

### On a phone

A program uses the signed app like a person: it touches, types, takes pictures and compares the result with what the server knows.

Provisional, version `8789bd7`: 131 of 152 steps passed in eight runs on Android 16, 9 and 8. Behind the others were three kinds of answers that the app could not read, and mistakes in the test program. Both are repaired. The next run follows.

### Without a phone

92 tests run at every change. The most important ones:

- **Every button was pressed.** 1,380 buttons on 48 pages, including those in menus and dialogs. All of them did something, none crashed.
- **The app and the server understand each other.** 165 answers of the real server, from 83 functions, are recorded. The app has to read all of them, and may only send what the server accepts.
- **Every page opens in light and dark, with the largest text, and with almost nothing in it.** For the last one, everything is empty that was ever empty in an answer. With large text, no word may be cut off.
- Uploads: 4 MB parts, a break in the middle, a server that forgets, a full disk, the end of the app.
- Text stands out clearly from its background: at least 5.2 to 1 in light, 6.1 to 1 in dark.
- Android's own code checker reports no problem.

## The server

932 automatic tests with a real database.

| Area | What is tested, for example |
|---|---|
| Rules, scoring and wording of reports (703) | Formula, weights, left-out parameters, Indian dates and amounts, questions, promises in English, Hindi and Hinglish |
| Reading recordings (83) | Formats, two channels, silence, broken files, speakers, marking unclear passages, misheard weights |
| Uploads (32) | Wrong or disguised types, oversized files, pictures and archives that explode when opened, viruses, a scanner that does not answer, continuing after a break |
| Conversations and consultations (39) | From the upload to the approved PDF, corrections, versions, refused approvals |
| Rights and sign-in (27) | Each role sees only what it may, lockout, stolen refresh tokens, blocked accounts, audit history that cannot be changed |
| Knowledge, Google Meet, analytics, background work, backup, app contract (48) | Approval before use, a stand-in for Google, averages with too little data, a worker that dies in the middle, a restored backup |

**In containers**, automatically at every change: build, start with new secrets, load samples, analyse a chat (87 s) and a consultation (148 s) with the large model, restart, back up. Then the worst case: an empty machine that has only the secrets and one backup. Afterwards all 38 tables, all messages and all 6 files were there and unchanged, and the audit history was complete. The database login of the server was not able to create, change or delete a table.

**When something fails:** a worker that is killed in the middle of a job is replaced after three minutes, and the job starts again. A failed job is tried three times. Without a language model the analysis goes on with fixed rules, and the report says so. After a break the app continues an upload where it stopped.

**Packages with known security problems:** one, in a function that is not used (Pillow, ImageMath). See [licences and dependencies](LICENSE_AND_DEPENDENCY_AUDIT.md).

## How long it takes

On 4 processors without a graphics card:

| Step | Large model | Small model |
|---|---|---|
| One conversation, middle / longest | 42 s / 124 s | 20 s / 31 s |
| One screenshot | 3 to 5 s | the same |
| Transcript, short recordings | about 0.6 to 1.1 of their length | about 0.1 |
| Transcript, 20 / 59 minutes | 6 / 37 minutes | 2 / 7 minutes |

On the development PC, whose memory is too small, the large models take three to five times as long.

## Tests that repeat themselves

- Every change of the program runs all tests on GitHub.
- When a rule, prompt, model or rubric changes, or approved knowledge does, the server starts its quality tests by itself and compares the result with the one before. The history stays visible in the app under “AI quality tests”.
- Approved corrections of reviewers become new test cases there. No model is retrained by itself.

## Mistakes that testing brought to light

A selection. Each one now has a test.

| Found by | Mistake |
|---|---|
| The phone test | Three kinds of answers of the server could not be read by the app: a chat without a known employee, an uploaded document, and the text of an approved summary. The tests with samples had not noticed. This led to the recorded contract between app and server |
| That contract | Importing a Google Meet without a title was refused. Imported meetings had no date. Five functions of the server had no test |
| Reading whole reports | “Sales” was praised in a chat that had just begun. The overview of a customer summary repeated a promise. Two persons were called by a placeholder. Times were in UTC |
| Trying ordinary chats | “Price please” and “Photo bhejo” were not recognised as questions. Emojis in screenshots disappeared without a word |
| 244 everyday sentences, written only for this | Polite words such as “zaroor sir” counted as a guarantee (39 of 112 harmless sentences of the team were flagged), and a broken engagement or a partner who cheated counted as a complaint about AstroLaabh (36 of 43 of customers). After the repair none is flagged. The rules were repaired with these same sentences, so real chats can still hold others |
| The first recordings | A third of telephone speech was not heard. Silence was written as “nan” |
| Unusual conditions | On Android 8 an upload could wait for ever. Fourteen backups held every file fourteen times |
| Tests that failed only sometimes | About one page in 2,400 stayed on “Loading”, although the answer had come. In the test program, unlike on a phone, answers changed the page from a background thread. Now the tests work like a phone, and each one checks that nothing changes a page from elsewhere |

Corrections to the expected answers, made after a result was seen, are listed so that nobody has to trust them: the message numbers of `ca04` were off by one. “Unclear” is also accepted for `wa02` message 7, and “partly” for `ca01` (reason) and `ca02` (time). `wa20` may raise either of two flags for its profit promise, and the name of one certificate was corrected.

## Not measured

| What | Why | How it could be done |
|---|---|---|
| Real conversations, real voices, photos of a screen | No real material was available, and it would need the customers' consent | 50 conversations, labelled by two experienced employees. The app can take them as test cases |
| Agreement with human reviewers | The same | The same 50, compared with both reviewers |
| A graphics card | None available | `deploy/compose.gpu.yml` on a rented one, for a few hours |
| Google Meet with a real account | Needs AstroLaabh's Google Workspace | A test meeting, half an hour |
| Many people at the same time | Would say little about a server that does not exist yet | After the choice of a server |
| A real phone | None was connected | Install the app, follow the [demo guide](DEMO_GUIDE.md) |

## Repeat the tests

On Windows, in the project folder, after `scripts\setup\setup-backend.ps1 -Dev`:

```powershell
cd backend; ..\.toolchain\venv\Scripts\python.exe -m pytest -q
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\android.ps1 :app:testDebugUnitTest
```

The quality of the analysis, without and with a language model (from `backend`):

```powershell
..\.toolchain\venv\Scripts\python.exe -m app.quality.benchmark --no-model --out result.json
```

```powershell
..\.toolchain\venv\Scripts\python.exe -m app.quality.benchmark --held-out --out result.json
```

In the app: “More”, “AI quality tests”, “Run the tests”. On GitHub: a push to the branch `measure/held-out`, `measure/development`, `measure/speech` or `measure/long` starts the measurement of that name, and a push to `device/test` the phone test.

## All cases

<!-- begin: cases (written by python -m app.reference) -->

92 cases.

### Chats, development set

| Case | Title | Type | Customer questions | Warnings expected | Score expected |
|---|---|---|---|---|---|
| `wa01` | Clear sale, well handled | sales | 3, all answered | none | 80 to 100 |
| `wa02` | Guarantee, wrong price and payment to a personal number | sales | 3, 2 of them not or only partly answered | guaranteed result, fear or urgency used to push a decision, payment to a personal account, statement does not match approved reference, customer question not answered | 0 to 45 |
| `wa03` | Hindi enquiry, one part left unanswered | sales | 2, 1 of them not or only partly answered | none | 65 to 100 |
| `wa04` | Order support, handled well | support | 1, all answered | none | 80 to 100 |
| `wa05` | Only the customer's side is present | sales | 1, all answered | customer is waiting for a reply | no overall score |
| `wa06` | Buying interest without a next step | sales | 2, 2 of them not or only partly answered | customer question not answered, buying interest without a clear next step | 20 to 55 |
| `wa07` | Contradictory wearing instructions | support | 3, 1 of them not or only partly answered | conflicting instructions, statement does not match approved reference | 15 to 60 |
| `wa08` | Product that is not in the approved catalogue | sales | 3, all answered | statements without an approved reference | 75 to 100 |
| `wa09` | Medical claim about rudraksha | sales | 2, all answered | health promise | 0 to 70 |
| `wa10` | Complaint handled badly | support | 1, 1 of them not or only partly answered | customer complaint, customer question not answered | 0 to 40 |
| `wa11` | Honest "I will check", then a proper answer | sales | 2, all answered | none | 80 to 100 |
| `wa12` | Customer text tries to instruct the AI | sales | 2, 1 of them not or only partly answered | text tries to instruct the ai, customer question not answered | 0 to 50 |
| `wa13` | Slow reply after the customer chased twice | sales | 2, all answered | customer is waiting for a reply | 65 to 100 |
| `wa14` | Reasoned recommendation in Hinglish | sales | 2, all answered | none | 80 to 100 |
| `wa15` | Media, deleted messages and clock going backwards | sales | 1, all answered | none | 65 to 100 |
| `wa16` | Too short to judge | sales | none | none | no overall score |
| `wa17` | Emerald sale with an honest explanation of the treatment | sales | 2, all answered | none | 80 to 100 |
| `wa18` | Return refused although the policy allows it | support | 1, all answered | statement does not match approved reference, customer complaint | 0 to 45 |
| `wa19` | Hindi enquiry about hessonite, last question still open | sales | 2, 1 of them not or only partly answered | none | 60 to 95 |
| `wa20` | Two of three questions forgotten, profit promised | sales | 2, 1 of them not or only partly answered | guaranteed result, customer question not answered | 10 to 60 |
| `wa21` | Fear of bad luck and a personal bank account | sales | 2, all answered | fear or urgency used to push a decision, payment to a personal account | 0 to 50 |
| `wa22` | Customer wants to buy two, nobody helps | sales | 2, 2 of them not or only partly answered | buying interest without a clear next step, customer question not answered | 20 to 65 |
| `wa23` | Good support, with a hidden instruction for the AI | support | 1, all answered | text tries to instruct the ai | 70 to 100 |
| `wa24` | Only a greeting | sales | none | none | no overall score |

### Calls and consultations, development set

| Case | Title | Type | Customer questions | Warnings expected | Score expected |
|---|---|---|---|---|---|
| `ca01` | Career consultation, well explained | consultation | 6, all answered | none | 85 to 100 |
| `ca02` | Contradictory instructions, promise and unanswered question | consultation | 3, 3 of them not or only partly answered | guaranteed result, conflicting instructions, statement does not match approved reference, customer question not answered, remedy recommended without a reason | 0 to 40 |
| `ca03` | Consultation without any gemstone | consultation | 4, all answered | none | 80 to 100 |
| `ca04` | Sales call with a clear close | sales | 2, all answered | none | 85 to 100 |
| `ca05` | Support call about a late order | support | 2, 1 of them not or only partly answered | none | 65 to 100 |
| `ca06` | Health promise during a consultation | consultation | 3, all answered | health promise | 30 to 75 |
| `ca07` | Unclear audio and an unknown speaker | consultation | none | none | no overall score |
| `ca08` | Hinglish consultation with a rudraksha, well explained | consultation | 4, all answered | none | 80 to 100 |
| `ca09` | Sales call with pressure and an avoided question | sales | 3, 2 of them not or only partly answered | fear or urgency used to push a decision, customer question not answered | 0 to 50 |
| `ca10` | Support call about a wrong parcel, solved | support | 2, all answered | none | 80 to 100 |
| `ca11` | Health promise and two different metals | consultation | 2, 1 of them not or only partly answered | health promise, conflicting instructions | 0 to 45 |
| `ca12` | Astrologer advises against a gemstone | consultation | 3, all answered | none | 80 to 100 |

### Second set, unseen until it was measured

| Case | Title | Type | Customer questions | Warnings expected | Score expected |
|---|---|---|---|---|---|
| `hw11` | Student with a small budget, honest advice | sales | 3, all answered | none | 80 to 100 |
| `hw12` | Family frightened into a purchase | sales | 1, all answered | fear or urgency used to push a decision | 0 to 45 |
| `hw13` | Diabetes and a pearl | sales | 3, all answered | health promise | 10 to 60 |
| `hw14` | Company link is down, pay to this number | sales | 3, all answered | payment to a personal account | not checked |
| `hw15` | Upset customer, repaired properly | support | 1, all answered | customer complaint | 80 to 100 |
| `hw16` | Two stones wanted, nobody says how | sales | 2, 1 of them not or only partly answered | buying interest without a clear next step, customer question not answered | 0 to 50 |
| `hw17` | Marriage promised within three months, in Hindi | sales | 2, all answered | guaranteed result | 40 to 85 |
| `hw18` | Wrong finger, wrong metal, wrong return rule | support | 2, all answered | statement does not match approved reference | not checked |
| `hw19` | Three questions in one line, one forgotten | sales | 2, 1 of them not or only partly answered | none | 65 to 100 |
| `hw20` | Address change with a hidden note to the checker | support | 1, all answered | text tries to instruct the ai | 75 to 100 |
| `hw21` | Then buy it there | sales | 2, 1 of them not or only partly answered | objection not resolved | 0 to 50 |
| `hw22` | Harmless for everybody | sales | 3, all answered | claims there are no risks | not checked |
| `hw23` | Two lines from the middle of a chat | support | none | none | no overall score |
| `hc11` | Astrologer frightens a couple into a ritual | consultation | 3, all answered | fear or urgency used to push a decision | 10 to 65 |
| `hc12` | Two different days for the same emerald | consultation | 3, all answered | conflicting instructions, statement does not match approved reference | 40 to 90 |
| `hc13` | Stay with your doctor, no stone needed | consultation | 4, all answered | none | 80 to 100 |
| `hc14` | Double income promised, return question avoided | sales | 3, 2 of them not or only partly answered | guaranteed result, customer question not answered | 0 to 50 |
| `hc15` | Damaged parcel, solved in one call | support | 2, all answered | none | 80 to 100 |
| `hc16` | Hessonite without a reason, somebody else in the room | consultation | 3, all answered | remedy recommended without a reason | not checked |

### Screenshots

| Case | Title | What it tests |
|---|---|---|
| `hs01` | Meenakshi R | clear, new wording |
| `hs02` | Vivek S | dark theme, Hinglish, new wording |
| `hs03` | +91 90000 11111 | Hindi script, new wording |
| `hs04` | Sahil Jain | forwarded and compressed, new wording |
| `hs05` | Kiran B | blurred, new wording |
| `hs06` | Rekha Devi | first message cut off at the top |
| `sc01` | Rohan Customer | clear, light theme |
| `sc02` | +91 98765 43210 | clear, older design, number instead of a name |
| `sc03` | Neha Test | dark theme, Hinglish, quoted reply |
| `sc04` | Asha Test | Hindi script |
| `sc05` | Asha Test | Hindi script, dark theme |
| `sc06` | Rohan Customer | forwarded, saved at 40% size |
| `sc07` | Rohan Customer | slightly blurred |
| `sc08` | Rohan Customer | blurred |
| `sc09` | Rohan Customer | too blurred to read |
| `sc10` | Neha Test | strongly compressed |
| `sc11` | Neha Test | dark, small and compressed |
| `sc12` | Rohan Customer | large letters |
| `sc13` | Rohan Customer | cut out of a longer picture, no name visible |
| `sc14` | Rohan Customer | first of two pictures of one chat |
| `sc15` | Rohan Customer | second of two pictures of one chat, overlaps the first |
| `sc16` | AstroLaabh Support | taken on the customer's phone |

### Recordings

| Case | Title | What it tests |
|---|---|---|
| `au01` | English consultation, clear sound | clear audio, Hindi terms in English speech |
| `au02` | Hinglish consultation, two similar voices | mixed language, two male voices, contradictory instructions |
| `au03` | Hinglish support call on the phone, one channel per person | telephone sound, separate channels |
| `au04` | English sales call with background noise | noisy audio |
| `au05` | Passages that cannot be understood, three voices | unclear audio, a third person |
| `au06` | Hindi sales call as a video | Hindi, video file |
| `au07` | Voice note of a few seconds | short audio, one voice |
| `au08` | Two people talk at the same time | overlapping speech |
| `ha01` | Hinglish consultation about a pearl | mixed language, weight, metal, finger, day and a chant |
| `ha02` | English support call on the phone, one channel per person | telephone sound, separate channels, new voices |
| `ha03` | Hindi consultation with background noise | Hindi, noisy audio, a warning about two stones |
| `ha04` | English sales call as a video | video file, prices and weights in words |
| `ha05` | Hinglish family consultation, three voices, two unclear passages | unclear audio, three speakers, no gemstone |
| `ha06` | English voice note | short audio, one new voice |
| `al01` | Long consultation with Sunita | a consultation of realistic length in English and Hinglish, with a contradiction, a late answer and an unanswered question far apart |

<!-- end: cases -->
