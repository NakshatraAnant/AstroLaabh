# Implementation and operating costs

What it costs to run the system, for three sizes, and what it takes to get there. In Indian rupees per month, unless something else is said.

**These figures are indicative. They are no offer, and nobody has quoted them to AstroLaabh.** The prices for servers come from a public price list, checked on 27 December 2026. AstroLaabh's real numbers of chats and calls are not known, so the sizes are assumptions. Put in your own:

```powershell
python scripts\cost.py --chats 60 --consultations 8 --calls 10
```

## In short

| | Small pilot | Medium | Large |
|---|---|---|---|
| Per working day | 40 chats, 4 consultations, 6 calls | 250 chats, 25 consultations, 40 calls | 1,200 chats, 100 consultations, 200 calls |
| Server | 8 processors, 16 GB | 16 processors, 32 GB, small speech model at busy times | Graphics card L4, 24 GB |
| **Server, disk and copy, with 18% GST** | **₹8,682** | **₹19,707** | **₹55,085** |
| Domain, outside monitoring, maintenance (estimates) | ₹4,600 | ₹8,600 | ₹20,600 |
| **Together per month** | **about ₹13,300** | **about ₹28,300** | **about ₹75,700** |
| Per chat or call, server only | ₹6.68 | ₹2.41 | ₹1.41 |
| Confidence | Good: measured work, listed prices | Fair: speed on 16 processors is not measured | Low: a graphics card was never tried |

These are the same totals as in the earlier estimate. They were recalculated from the price list and the measured times, and confirmed. No fee is due per message, per minute or per user, because no outside AI service is used.

**The largest cost is not in this table: people's time.** Somebody checks each text, confirms who is speaking and approves the summaries. With 2 minutes for a chat, 10 for a consultation and 3 for a call (assumed):

| | Small pilot | Medium | Large |
|---|---|---|---|
| Time of people, if everything is checked | 2.3 hours a day | 14.5 hours a day | 67 hours a day |
| What that means | One person, part of the day | Two people, full time | Not sensible. Check what was flagged, and a random sample |

## What is included, and what is not

| Included | Not included |
|---|---|
| Server for app interface, background work, database and AI models | Time of the people who check and approve |
| Disk, and a copy of the backups in another place | Phones |
| 18% GST on server, disk and copy | GST on domain, monitoring and maintenance |
| Domain, outside monitoring, some hours of maintenance | Google Workspace and WhatsApp Business Platform |
| AI models: no fee, they run on this server | Repairs, new functions, second factor |
| | Legal check, outside security test |
| | A second server for the case that the first one fails |

## What is certain and what is not

| | Basis |
|---|---|
| Prices for server, disk and storage | **Listed**: public price list of E2E Networks, data centres in Delhi NCR and Chennai ([price list](https://www.e2enetworks.com/pricing.md), generated 24 December, read again on 27 December 2026). Before GST. No recommendation of this company over others |
| Price of a graphics card per month | **Calculated**: ₹49 (L4) and ₹30 (T4) per hour × 730 hours. Monthly prices are only given on request |
| Working time on 4 processors | **Measured** with sample data ([T16](TESTING_REPORT.md#t16-how-long-it-takes)) |
| Working time on 8 or 16 processors | **Not measured.** More processors help, but not in proportion |
| Working time with a graphics card | **Assumed**: language model 8 times faster, transcription in a tenth of the recording's length. This setup was never run |
| Number and length of chats and calls | **Assumed** |
| Domain, monitoring, maintenance | **Estimated** |

## What the server needs

| | Small pilot | Medium | Large |
|---|---|---|---|
| Processors | 8, x86-64 with AVX2 | 16 | 25 |
| Memory | 16 GB | 32 GB | 110 GB |
| Graphics card | none | none. T4 (16 GB) as the next step | L4 (24 GB) |
| Disk for files, backups, programs, models | 99 GB | 385 GB | 775 GB |
| AI models on disk | about 5 GB | about 5 GB | about 5 GB |
| Network | Ports 80 and 443 | the same | the same |
| Monitoring | A call to `/ready` every minute | the same | the same, and the length of the queue |

## Calculation

26 working days per month. A consultation lasts 30 minutes, a call 6. Half of the chats come as two screenshots each.

| Work of the server | Measured on 4 processors |
|---|---|
| Read a screenshot | 5 seconds, on the safe side (measured: about 1) |
| Analyse a chat, large language model | 51 seconds (middle value; the mean is 56) |
| Transcribe, large speech model | 0.6 of the recording's length (measured: 0.3 to 0.7) |
| Transcribe, small speech model | 0.1 of the length (measured: 0.1 to 0.2) |
| Analyse a consultation of 30 minutes | 22 minutes, calculated from up to 14.7 minutes for one of 20 minutes |
| Analyse a call of 6 minutes | 4.5 minutes, calculated in the same way |

| Hours of work per day | Small pilot | Medium | Large |
|---|---|---|---|
| Chats and screenshots | 0.6 | 3.9 | 18.7 |
| Transcription, large model | 1.6 | 9.9 | 42.0 |
| Analysis of recordings | 1.9 | 12.2 | 51.7 |
| **Together on 4 processors** | **4.1** | **26.0** | **112.3** |
| With the small speech model | 2.8 | 17.7 | 77.3 |
| With a graphics card (assumed) | 0.6 | 4.0 | 17.2 |

- **Small pilot:** a server without a graphics card is enough, with room to spare. Work that arrives in the evening is finished during the night.
- **Medium:** 16 processors should manage it in 8 to 13 hours, and in 5 to 9 with the small speech model. Measure this in the first weeks.
- **Large:** not possible without a graphics card.

| Storage | Small pilot | Medium | Large |
|---|---|---|---|
| New files per month (1 MB per minute of recording as MP3, 0.4 MB per chat) | 4.5 GB | 28.3 GB | 121.7 GB |
| Kept for | 180 days | 180 days | 90 days |
| Files after that time | 27 GB | 170 GB | 365 GB |

Recordings as WAV need ten times as much.

## Per month, by item

Listed prices are before GST.

| Item | Small pilot | Medium | Large | Kind |
|---|---|---|---|---|
| Server | 6,733 (C3.16GB) | 13,576 (C3.32GB) | 35,770 (L4, 730 hours) | listed |
| Disk | included, 150 GB | 2,500 (200 GB included, 250 GB more) | 10,000 (1 TB) | listed |
| Copy of the backups in another place | 625 | 625 | 913 | listed |
| Network traffic | the price list names no charge | the same | the same | listed |
| **Sum** | **7,358** | **16,701** | **46,683** | |
| **with 18% GST** | **8,682** | **19,707** | **55,085** | |
| Domain name | 100 | 100 | 100 | estimate |
| Monitoring from outside | 500 | 500 | 500 | estimate |
| Maintenance: updates, control of backups, new accounts, at ₹1,000 per hour | 4,000 (4 hours) | 8,000 (8 hours) | 20,000 (20 hours) | estimate |
| **Together** | **13,282** | **28,307** | **75,685** | |

## What changes the result

| If … | Then |
|---|---|
| conversations of the pilot are kept for 365 days instead of 180 | 250 GB more disk: ₹2,950 more per month |
| the computers are only half as fast as the ones measured | Pilot: still enough (8 hours a day). Medium: a T4 is needed, together about ₹41,100 instead of ₹28,300 |
| maintenance costs twice as much | Pilot about ₹17,300, medium ₹36,300, large ₹95,700 |
| a graphics card is less than 8 times faster | The large size needs a second card: about ₹42,200 more |
| only flagged and randomly chosen conversations are checked by people | The largest cost of all falls in proportion |

## From today to a pilot

One-off work, estimated in days of one person. **No quotes were obtained.**

| Step | Effort | Who |
|---|---|---|
| Server, domain, certificate, accounts, first recovery exercise | 1 day | Administrator |
| Repair of the open defects D1, D3, D7 and D8, and measuring again | 3 to 5 days | Development |
| Own catalogue, wearing guide and policies uploaded and approved | 2 to 3 days | Product team, senior astrologer |
| Introduction of the people who upload, check and approve | 1 day | Management |
| 50 real conversations labelled by two people | 4 days | Two experienced employees |
| Legal check of consent, notice and storage time | quote needed | Lawyer |
| Virus scanner switched on, VPN or firewall rules | 1 day | Administrator |

Later, only if wanted:

| Step | Effort | Running cost |
|---|---|---|
| Google Meet import with a real account | 1 to 2 days after access | Google Workspace Business Standard, which includes recording: ₹1,080 per user and month on an annual plan, before 18% GST ([price page for India](https://workspace.google.com/intl/en_in/pricing.html), as reported by resellers in November and December 2026) |
| Live messages from WhatsApp | 10 to 15 days, and the approval of Meta | Receiving is free. Since 1 October 2026 Meta charges ₹0.115 per service message after the first 1,000 per number and month, the same for utility and sign-in messages, and ₹0.8631 for advertising, before GST ([Meta's price list](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)). Example: 10,000 answers a month cost about ₹1,220 with GST. A partner may add fees |
| Second factor at sign-in | 3 to 5 days | none |
| Outside security test | quote needed | once, then after larger changes |
| App in the Google Play Store | 1 to 2 days | Not necessary. The signed file can be installed directly |

## Access, permissions and decisions

| Needed for | What | From whom |
|---|---|---|
| The pilot | Hosting account in India, domain name | AstroLaabh |
| The pilot | A written consent for recordings, a privacy notice that names the analysis | Management, lawyer |
| The pilot | Who approves customer summaries, who approves knowledge, who is administrator | Management |
| The pilot | How long conversations are kept | Management |
| The pilot | A statement to the employees: what is measured, and that scores have no consequences for now | Management |
| Google Meet | Workspace edition with recording or transcripts, a Google Cloud project, permission to read recordings | Administrator of the Workspace |
| WhatsApp | A verified business at Meta, a number that may be connected, a partner (Solution Partner or Tech Provider) | Owner of the WhatsApp number |
| Scores with consequences | The measurement with real conversations | Management |

## How to spend less

- Keep conversations for a shorter time. After the chosen period the recording, its text and its reports are deleted together.
- Upload MP3 or M4A instead of WAV.
- Use the small speech model for clear recordings. It can be chosen for each upload.
- Do not analyse every chat. A random sample per employee shows the same patterns.
- For a first trial without costs, the system runs on a PC with 16 GB of memory in the office.

The copy of the backups to another place has to be set up once by hand. See the [runbook](OPERATIONS_RUNBOOK.md#backups).
