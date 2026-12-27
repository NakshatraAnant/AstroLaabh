# Production readiness

An assessment of AstroLaabh Intelligence 1.0.0 on 27 December 2026, by the AI assistant that prepared the submission.

## Conclusion

**AstroLaabh Intelligence is a working, tested demonstration and pilot candidate, subject to the documented production dependencies and validation requirements. It is not ready for production.**

| Use | Ready? | Why |
|---|---|---|
| Demonstration with sample data | **Yes** | Shown on film, tested in 193 steps, reproducible from the repository |
| Pilot with real conversations, a small team, every result checked by a person | **After the first gate** | Needs a server, a legal basis, own knowledge documents, and four repairs |
| Scores that have consequences for employees | **No** | Nobody has measured how well it judges real conversations |
| Customer summaries without a person | **No, and not intended** | 4 of 14 drafts needed a correction |
| A service the business depends on every day | **After the second gate** | One server, no second factor, no outside security test, no experience with real load |

## Assessment

| Area | What exists | What is missing | Grade |
|---|---|---|---|
| Functions | Both tasks of the assignment work from upload to approved PDF | Live WhatsApp, live Meet capture, Meet import with a real account | Ready for a pilot |
| Quality of the judgement | Measured on 55 made-up conversations, with published errors | Real conversations, human reviewers, a new unseen set for the delivered version | **Not proven** |
| Customer summaries | Approval cannot be skipped, figures are compared | A check of the meaning (D1) | Ready with a person |
| App | Signed, tested on three Android versions, errors explained in plain words | Physical phones, a crash report, a Play Store entry | Ready for a pilot |
| Server | 1,224 tests, containers without special rights, fixed versions | Load test | Ready for a pilot |
| Data | Encrypted files and backups, rules in the database, storage time, deletion | Encrypted disk, change of the storage key | Ready for a pilot |
| Security | Rights, lockout, upload checks, audit history | Second factor, outside test, virus scanner on, outgoing connections closed | **Gaps** |
| Law | Consent is demanded and stored | Legal check of notice, consent and storage time. India's data protection rules apply in full from mid-May 2027 | **Open** |
| Reliability | Jobs survive a crash, recovery on an empty server is tested at every push | A second server, a measured recovery time | Ready for a pilot |
| Operation | Runbook, health checks, state page, daily backup | An outside monitor, somebody who is responsible | **Open** |
| Speed | Enough for about 50 conversations a day on 8 processors, calculated | Measurement on the real server. Graphics card never tried | Ready for a pilot |
| Maintenance | Documentation, tests, fixed versions with checksums | Somebody who knows the code. It was written by an AI tool | **Open** |

## First gate: before the first real conversation

| | Condition | Proof |
|---|---|---|
| 1 | Consent, notice and storage time checked by a lawyer | Written result |
| 2 | Server in India with encrypted disk, public certificate, only ports 80 and 443 open | “System state” shows everything as working |
| 3 | VPN or second factor in front of the server | A phone outside cannot sign in |
| 4 | Virus scanner on | The EICAR test file is refused |
| 5 | Outgoing connections of API and worker closed, or limited to Google | A request to another address fails |
| 6 | Own catalogue, wearing guide, claims policy and customer policy approved | Statements are no longer all “requires expert review” |
| 7 | Repairs D1, D3, D7 and D8, then all measurements once more | New results in `docs/results` |
| 8 | A copy of the storage key and of the signing key in a password manager | Seen by two people |
| 9 | One recovery exercise on another machine | A file can be opened there |
| 10 | Three real phones of the team tried | Demo guide completed |
| 11 | Employees informed: scores have no consequences in the pilot | Written |

## Second gate: before daily dependence

| | Condition | Proof |
|---|---|---|
| 1 | 50 to 100 real conversations labelled by two people and compared | The limits in the [evaluation method](AI_EVALUATION_METHODOLOGY.md#the-evaluation-with-real-conversations) are met |
| 2 | Outside security test, serious findings repaired | Report |
| 3 | Second factor at sign-in | Test |
| 4 | Load measured: the queue is empty every morning for four weeks | Records of the monitor |
| 5 | Recovery time and acceptable loss of data agreed and tried. Proposal: 4 hours, one day | Exercise with a clock |
| 6 | One person responsible for operation, one for the quality of the results | Names |
| 7 | A maintainer who has built and released a version | Signed app with a higher number |

## When to stop the pilot

- A customer received a wrong summary although a person approved it, and the reason is not understood.
- More than one in five high-risk flags is wrong, or a random check finds risks in more than one in ten conversations without a flag.
- Reviewers approve in seconds. Then the approval protects nobody.
- Somebody saw data that they may not see.
