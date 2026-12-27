# Roadmap

What should happen next, in which order, and how to know that a step is finished. Durations are estimates and begin when AstroLaabh has given the access that is named. **Nothing on this page exists yet.**

```mermaid
flowchart LR
    a["Now<br/>Demonstration"] --> b["Step 1<br/>Prepare<br/>2 weeks"] --> g1{{"First gate"}} --> c["Step 2<br/>Pilot<br/>6 to 8 weeks"] --> d["Step 3<br/>Measure and improve<br/>4 weeks"] --> g2{{"Second gate"}} --> e["Step 4<br/>Daily use"] --> f["Step 5<br/>Connect and grow"]
```

The gates are described in [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).

## Step 1: Prepare

| Work | Finished when |
|---|---|
| Server, domain, certificate, VPN, virus scanner, outside monitor | The first gate is met |
| Repairs: conditions in customer summaries (D1), right passage as proof (D3), confirmation of speakers (D7), only confirmed people in figures (D8) | Every repair has a test, and all measurements were repeated |
| Own catalogue, wearing guide and policies | Approved by a senior astrologer |
| Consent, privacy notice, information for employees | Checked by a lawyer |

**Needs from AstroLaabh:** hosting account, domain, documents, one responsible person.

## Step 2: Pilot

| Work | Finished when |
|---|---|
| Two or three salespeople and one astrologer, 40 to 50 conversations a day | Four weeks without an unexplained stop |
| Every text checked, every summary approved by somebody who was not in the consultation | The time this takes is known |
| Corrections with reasons, a weekly look at wrong flags | A list of the ten most frequent mistakes |

**What to count from the first day:** time per check, corrections per report, wrong flags, summaries changed before approval, open questions that were answered because of the product.

## Step 3: Measure and improve

| Work | Finished when |
|---|---|
| 50 to 100 real conversations labelled by two people independently | Agreement of the two is known |
| Comparison with the product, once, without repairs in between | Published like the results in this repository |
| Repairs, then a new set | The limits are met, or it is decided to use only parts of the product |
| Rubric and weights adjusted by management | A new version is in use |

**This step decides about the rest.** If the product judges real conversations badly, the money is better spent on the parts that work: search, transcripts, risk flags.

## Step 4: Daily use

| Work | Finished when |
|---|---|
| Second factor, outside security test, closed outgoing connections | The second gate is met |
| Faster computer if the queue demands it. First test of the graphics card | The queue is empty in the morning |
| Random samples instead of everything, chosen by the server | Reviewers need less than two hours a day |
| Release process: who builds, signs and distributes | A second person has done it once |

## Step 5: Connect and grow

| Work | Depends on | State today |
|---|---|---|
| Google Meet import with the real account | Workspace, Google Cloud project | Simulated |
| Live messages from WhatsApp Business | Meta's approval, a partner, legal basis | Proposed |
| Overlapping voices, more Indian languages | Real recordings | Not implemented |
| Larger language model on a graphics card | Step 4 | Proposed |
| Training with approved corrections | Several hundred reviewed conversations | Not implemented |
| Connection to orders, to see what followed from a conversation | A decision about data protection | Not implemented |
| iPhone app, web pages for management | Demand | Not implemented |

## What should not be built

- **Automatic messages to customers.** The approval is the most important protection.
- **Ranking of employees.** Conversations differ too much for that.
- **Judging astrology.** There is no reference that could make it right.
- **Live recording of Google Meet by a bot of another company.** It is possible, but the consultation would leave the own server. Google's own recording, imported after the meeting, does the same job.
