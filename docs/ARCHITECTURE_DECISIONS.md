# Architecture decisions

The decisions that shape the system, in the order in which they matter. Each one can be changed later, but not by accident.

### 1. The model observes, rules verify, arithmetic scores, people approve

**Situation.** Scores affect people. A language model that gives scores cannot explain them and changes its mind.
**Decision.** The model answers small questions about messages. Statements are compared with approved references. The score is calculated. A person approves what a customer receives.
**Consequence.** Every score can be traced to messages. More code is needed than for one large request to a model. The remaining errors sit in single answers, where people can see and correct them.

### 2. Everything runs on AstroLaabh's own server

**Situation.** Conversations contain birth details, health and money worries.
**Decision.** No commercial AI service, and no hidden fallback to one: if a model is missing, the job fails and says so. The database sits in a network without a way out. The API and the worker can reach the internet, because the Google Meet import needs it.
**Consequence.** Smaller models than the largest services offer. No costs per request. That no conversation leaves the server is ensured by the code, which contacts only Google, and only after Meet was connected. The usage reports that one library sends to its maker are switched off. The network does not enforce it. A firewall should ([security review](SECURITY_REVIEW.md)).

### 3. A person checks the text before it is analysed

**Situation.** A wrong speaker or a misread price would make everything after it wrong.
**Decision.** After reading or transcribing, the process stops until a person starts the analysis. Uncertain passages are marked. With an unknown speaker the start is refused until somebody says who it was, or accepts knowingly that it stays unknown, and then the report says what it cannot show.
**Consequence.** One more step for each conversation. **A gap remains:** when the reader could suggest a speaker for every message, the server does not demand a separate confirmation ([D7](KNOWN_LIMITATIONS.md#open-defects)).

### 4. What was not visible is not a fault

**Decision.** Behaviours that could not be observed are left out, and the remaining weights are scaled up. The report shows for how much of the rubric there was evidence. Below 40% there is no overall score. A score for product knowledge needs at least one statement that could be checked.
**Consequence.** Short conversations often have no score. That is intended.

### 5. Results are never overwritten

**Decision.** A new analysis is a new version. Rubrics, documents and customer summaries have versions. Corrections are stored next to the original finding, with name and reason.
**Consequence.** The database grows a little faster. Everybody can see later why a decision was made.

### 6. Rules for access are enforced twice

**Situation.** One forgotten check in a program would show conversations to the wrong person.
**Decision.** The API checks permissions, and PostgreSQL checks each row again. The login of the API cannot switch this off, change tables or edit the access history.
**Consequence.** Every request sets the person's scope in its transaction. Tests try to get around it.

### 7. A job queue in the database

**Decision.** Jobs are rows. A worker locks the next one, signs it regularly and gives it back if it stops. The same request twice creates one job.
**Consequence.** No second system. Several workers are possible.

### 8. One heavy model at a time

**Situation.** Speech, language and search models together need more memory than a small server has.
**Decision.** The worker loads what a job needs and unloads the rest. Transcription and the language model run as processes of their own, so that their memory is returned completely.
**Consequence.** A few seconds of loading time. The product runs on 16 GB, and in a reduced form on 8 GB.

### 9. Comparison in memory instead of a vector database

**Situation.** The approved library has some hundreds of passages.
**Decision.** Vectors are stored in PostgreSQL as plain data and compared exactly in memory, together with a word search that knows Hinglish spellings.
**Consequence.** No approximation and no extra extension. Above some ten thousand passages, change to `pgvector`. Only `services/retrieval.py` would change.

### 10. Approved knowledge has two forms

**Decision.** Facts such as “emerald, finger, little finger” are stored in fields and compared exactly. Everything else stays text and is found by search. Both keep the document, version, page or row they came from. Nothing counts before an expert has approved it.
**Consequence.** “Verified” means equal to an approved fact. “Supported” means that the model found an approved passage saying the same. The two are never mixed up.

### 11. The customer summary is assembled, not written

**Decision.** Names, reasons and instructions come from the transcript. One sentence, why the customer came, is written by the language model. A last check compares every number and gemstone with the source. Whatever is missing there has to be confirmed or removed by the person who approves, and internal wording blocks the approval. Internal scores are not part of the data the summary is built from.
**Consequence.** The text is plainer than a freely written one, and no invented stone, weight or price was found in it. The check does not understand meaning, so a lost condition or a wrong overview is only noticed by the person who approves ([T11](TESTING_REPORT.md#t11-customer-summaries)).

### 12. The phone holds as little as possible

**Decision.** No local database, no business rules, no secrets in the APK. The refresh token is encrypted with a key of the phone. Files waiting to be uploaded are deleted after sending.
**Consequence.** The app needs a connection. A lost phone shows nothing without the password, and an administrator can end its session.

### 13. The server's own certificate can be trusted once

**Situation.** A test server in the office has no public certificate, and switching checks off would be dangerous.
**Decision.** On first contact the app shows the fingerprint of the certificate, and the person compares it with the one on the server. Afterwards only this certificate is accepted. A public certificate needs no such step.
**Consequence.** There is no way to use unencrypted connections, not even for tests.

### 14. Test data is marked for ever

**Decision.** Sample conversations, people, products and documents carry a mark in the database. Views show either sample data or real data, never both. The app shows a banner. A production server refuses to load samples.
**Consequence.** Demonstrations cannot distort real figures.
