# Sample and test data

**Everything in this folder is made up.** No person, conversation, phone number, price or product is real. The voices are computer voices. Nothing here comes from AstroLaabh or its customers.

It has two uses: showing the product, and measuring how well it works.

## What is here

| Folder | Content | Labels |
|---|---|---|
| `whatsapp/` | Exported chats as WhatsApp writes them (`.txt`) | `.json` with the right messages, questions, statements, flags, behaviours and a range for the score |
| `calls/` | Transcripts of consultations, sales and support calls (`.vtt`) | the same, plus remedies and what was said about them |
| `screenshots/` | Pictures of chats, clear, dark, blurred, cropped, tilted and unreadable | the text, side and time of every message |
| `audio/` | Eight recordings in eight formats, 6.5 minutes in total | every spoken line with speaker, start and end |
| `audio/held_out/` | Six more recordings, only used for measuring | the same |
| `audio/long/` | One consultation of 20 minutes, to test length: a contradiction and a late answer lie ten and more minutes apart. It is only loaded when it is named (`python -m app.demo load --only al01`) | the same |
| `knowledge/` | A sample catalogue, wearing guide, policies, approved claims, a list of new arrivals | checked by tests |
| `comparisons.json` | Pairs of a statement and an approved passage | supports, contradicts or unrelated |
| `sentences.json` | 308 everyday sentences of team members and customers, in three lists. Each list was written before the mistakes of the list before it were repaired, and measured afterwards | what should be flagged, or nothing |
| `tools/` | The programs that make these files from one description per case | |

Files are made from the descriptions in `tools/cases_*.py`. To change a case, change it there and run `python build_text.py` (or `build_screens.py`, `build_audio.py`, `build_knowledge.py`) in `tools/`.

## Names of the cases

| Name | Meaning |
|---|---|
| `wa01` to `wa24`, `ca01` to `ca12` | Development set, 36 conversations. Rules, questions and limits were written while looking at these results, so results on them are too good. |
| `hw11` to `hw23`, `hc11` to `hc16` | Second set, 19 conversations. Unseen until they were measured. The mistakes that came to light were repaired afterwards, so only that first measurement is unbiased. |
| `sc01` to `sc16`, `hs01` to `hs06` | Screenshots for development, and unseen ones |
| `au01` to `au08` | Recordings for development |
| `ha01` to `ha06` | Recordings that were unseen until they were measured. The mistakes were repaired afterwards, as above |
| `al01` | The long consultation. No rule was written or changed for it before it was measured |

`wa17` to `wa24` and `ca08` to `ca12` were the first unseen set. After they had been measured once ([TESTING_REPORT.md](../docs/TESTING_REPORT.md)), they joined the development set, and the second unseen set was written.

## What the conversations cover

Clear, incomplete and unreadable material, unknown speakers, missing times, contradictions, unanswered questions, promises, pressure, payment to private accounts, complaints, statements that no reference covers, instructions meant for an AI, Hindi, English and both mixed, sales, support and consultations.

## Limits of this data

- The cases, their labels and the rules of the product have the same author. Real conversations will bring wording that nobody thought of here.
- Computer voices are clearer and more even than people on a phone line. The recordings show that the processing works. They do not show how well real calls are understood.
- Before the product is used for decisions about people, at least 50 real conversations should be labelled by two experienced AstroLaabh employees, with the customers' consent, and measured in the same way. The app can add approved corrections as test cases by itself.
