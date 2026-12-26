# Cost estimation

What the system costs per month, for three sizes. AstroLaabh's real numbers of chats and calls are not known, so the sizes are assumptions. Put in your own:

```powershell
python scripts\cost.py --chats 60 --consultations 8 --calls 10
```

## In short

| | Pilot | Medium | High |
|---|---|---|---|
| Per working day | 40 chats, 4 consultations, 6 calls | 250 chats, 25 consultations, 40 calls | 1,200 chats, 100 consultations, 200 calls |
| Server | 8 processors, 16 GB | 16 processors, 32 GB, small speech model at busy times | Graphics card L4, 24 GB |
| **Server, disk and copy, with 18% GST** | **₹8,682** | **₹19,707** | **₹55,085** |
| The same per chat or call | ₹6.68 | ₹2.41 | ₹1.41 |
| Domain, outside monitoring, maintenance (estimates) | ₹4,600 | ₹8,600 | ₹20,600 |
| **Together per month** | **about ₹13,300** | **about ₹28,300** | **about ₹75,700** |

No fee is due per message, per minute or per user, because no outside AI service is used. The cost stays the same until the server has no time left.

**The largest cost is not in this table: people's time.** Somebody checks each text, confirms who is speaking and approves the summaries. At 2 minutes for a chat, 10 for a consultation and 3 for a call (assumed), the pilot needs 2.3 hours of work per day.

## What is certain and what is not

| | Basis |
|---|---|
| Prices for server, disk and storage | **Quoted**: public price list of E2E Networks, data centres in Delhi NCR and Chennai, [24 December 2026](https://www.e2enetworks.com/pricing.md). Before 18% GST. Not an offer, and no recommendation of this company over others |
| Working time on 4 processors | **Measured** with sample data ([TESTING_REPORT.md](TESTING_REPORT.md#how-long-it-takes)) |
| Working time on 8 or 16 processors | **Not measured.** More processors help, but not in proportion |
| Working time with a graphics card | **Assumed**: language model 8 times faster, transcription in a tenth of the recording's length. This setup was never run |
| Number and length of chats and calls | **Assumed** |
| Domain, monitoring, maintenance | **Estimated** |

## Calculation

26 working days per month. A consultation lasts 30 minutes, a call 6. Half of the chats come as two screenshots each.

| Work of the server | Measured on 4 processors |
|---|---|
| Read a screenshot | 5 seconds, on the safe side (measured: about 1) |
| Analyse a chat, large language model | 51 seconds |
| Transcribe, large speech model | 0.6 of the recording's length (measured: 0.3 to 0.7) |
| Transcribe, small speech model | 0.1 of the length (measured: 0.1 to 0.2) |
| Analyse a consultation of 30 minutes | 22 minutes, calculated from up to 14.7 minutes for one of 20 minutes |
| Analyse a call of 6 minutes | 4.5 minutes, calculated in the same way |

| Hours of work per day | Pilot | Medium | High |
|---|---|---|---|
| Chats and screenshots | 0.6 | 3.9 | 18.7 |
| Transcription, large model | 1.6 | 9.9 | 42.0 |
| Analysis of recordings | 1.9 | 12.2 | 51.7 |
| **Together on 4 processors** | **4.1** | **26.0** | **112.3** |
| With the small speech model | 2.8 | 17.7 | 77.3 |
| With a graphics card (assumed) | 0.6 | 4.0 | 17.2 |

What this means:

- **Pilot:** a server without a graphics card is enough. Work that arrives in the evening is finished during the night.
- **Medium:** 16 processors should manage it in 8 to 13 hours, and in 5 to 9 with the small speech model. Measure this in the first weeks. If the queue is not empty in the morning, a T4 for ₹32,480 per month is the next step.
- **High:** not possible without a graphics card.

| Storage | Pilot | Medium | High |
|---|---|---|---|
| New files per month (1 MB per minute of recording as MP3, 0.4 MB per chat) | 4.5 GB | 28.3 GB | 121.7 GB |
| Kept for | 180 days | 180 days | 90 days |
| Files after that time | 27 GB | 170 GB | 365 GB |
| Disk needed: files, backups, programs, models | 99 GB | 385 GB | 775 GB |

Recordings as WAV need ten times as much.

## Per month, by item

In rupees. Quoted prices are before GST.

| Item | Pilot | Medium | High | Kind |
|---|---|---|---|---|
| Computing: server for the app's interface, background work, database, language model, transcription and text recognition | 6,733 (C3.16GB) | 13,576 (C3.32GB) | 35,770 (L4, 730 hours at ₹49) | quoted |
| of it language model, transcription, text recognition | no extra cost | no extra cost | no extra cost | own models |
| Database | on the same server | on the same server | on the same server | |
| Disk | included, 150 GB | 2,500 (200 GB included, 250 GB more) | 10,000 (1 TB) | quoted |
| Copy of the backups in another place | 625 | 625 | 913 | quoted |
| Network traffic | the price list names no charge | the same | the same | quoted |
| **Sum** | **7,358** | **16,701** | **46,683** | |
| **with 18% GST** | **8,682** | **19,707** | **55,085** | |
| Domain name | 100 | 100 | 100 | estimate |
| Monitoring from outside, for example a call every minute | 500 | 500 | 500 | estimate |
| Maintenance: updates, control of backups, new accounts | 4,000 (4 hours) | 8,000 (8 hours) | 20,000 (20 hours) | estimate, ₹1,000 per hour |

**Shares of the working time** in the pilot: analysis 61%, transcription 38%, screenshots 1%. This is where a faster computer would help first.

The copy of the backups to another place has to be set up once by hand. See the [runbook](OPERATIONS_RUNBOOK.md#backups).

## Once, or only on request

| | Cost |
|---|---|
| Setting up the server, domain and certificate | About one day of work (estimate). The certificate from Let's Encrypt is free |
| Labelling 50 real conversations by two people | About 4 days of work (estimate). The best investment before scores have consequences |
| Google Meet import | A Google Workspace edition that records meetings. Its price was not checked |
| Live WhatsApp messages, not built | Receiving messages is free. For answers, press reports name ₹0.115 per service message after the first 1,000 per number and month, and ₹0.86 for advertising ([Free Press Journal](https://www.freepressjournal.in/tech/how-much-does-india-have-to-pay-for-whatsapp-messages-from-october-1), [IBTimes](https://www.ibtimes.co.in/whatsapp-business-messages-become-paid-october-1-india-prices-rules-what-changes-906727)). Check [Meta's price list](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) before deciding. The development comes on top |
| App in the Google Play Store | Not necessary. The signed file can be installed directly |

## How to spend less

- Keep conversations for a shorter time. After the chosen period the recording, its text and its reports are deleted together.
- Upload MP3 or M4A instead of WAV.
- Use the small speech model for clear recordings. It can be chosen for each upload.
- Do not analyse every chat. A random sample per employee shows the same patterns.
- For a first trial without costs, the system runs on a PC with 16 GB of memory in the office.
