# Security and privacy

The platform handles private conversations, voices and birth details. This document says what protects them, what was tested, and what AstroLaabh still has to do before real customer data is used. The findings of the last review, with their weight and the recommended repair, are in [SECURITY_REVIEW.md](SECURITY_REVIEW.md).

States: **Verified** means tested directly. **Simulated** means tested with a stand-in. **Not implemented** means that nothing exists.

## Protection measures

| Requirement in the brief | How it is done | State |
|---|---|---|
| Secure sign-in | Passwords stored with Argon2id. Five wrong attempts lock an account for 15 minutes. The first password must be changed. | Verified |
| Roles | 21 permissions in six roles, checked by the server on every call. PostgreSQL applies its own access rules underneath. | Verified |
| Sessions | Access token for 15 minutes. Refresh token for 14 days, works once, stored only as a hash. Reuse ends the session. Devices can be signed out one by one, with immediate effect. | Verified |
| Encrypted transport | HTTPS only. The app refuses unencrypted connections. | Verified |
| Encrypted files | AES-256-GCM. Changed, swapped or shortened files are detected when they are read. | Verified |
| Secrets | Only on the server, in a settings file or environment variables. The app contains no keys. Logs and answers never show them. | Implemented, not fully verified |
| Request limits | Per person and per address, stricter for sign-in and uploads | Verified |
| Checks on uploads | Size limits, real file type read from the content, limits for unpacked archives, image dimensions and the length of a conversation, safe file names | Verified |
| Virus scanning | Every upload passes a ClamAV server when `ASTRO_CLAMAV_HOST` is set. If it cannot be reached, uploads are refused. | Simulated. Not switched on by default |
| Audit history | Each entry holds the hash of the one before. PostgreSQL refuses changes. Can be checked in the app. | Verified |
| Access log | Who called what and when, with ids only. No message text, search words or tokens. | Implemented, not fully verified |
| Storage time | 365 days by default, adjustable. Expired conversations are deleted with files, transcripts and reports. | Verified |
| Backup and recovery | Encrypted backups with checksums, restored into a new empty database | Verified |
| Error monitoring | Rotating log files, `/health`, `/ready`, a state page in the app. No outside service. | Implemented, not fully verified |
| Vulnerable packages | Fixed versions with checksums, checked with `pip-audit` at every push | One open finding in a function that is not used, see [LICENSE_AND_DEPENDENCY_AUDIT.md](LICENSE_AND_DEPENDENCY_AUDIT.md) |
| Second factor at sign-in | – | Not implemented |
| Outgoing connections blocked | Only for the database and the backup | Partial |
| Human approval | A customer summary can only be exported after approval. The app sends nothing by itself. | Verified |

## Who sees what

| Role | Conversations | Scores and coaching notes | Customer summaries |
|---|---|---|---|
| Administrator, Manager | all | yes | edit and approve |
| Quality reviewer | all | yes | edit |
| Domain expert | all | yes | edit and approve |
| Astrologer | only their own | no | edit the ones of their own consultations |
| Employee | only their own | no | no |

The full table of permissions is in [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

Somebody else's conversation looks to an employee as if it did not exist.

## Consent

A recording, a transcript or a Meet import is accepted only after the person uploading it confirms that everyone taking part agreed to the recording and the analysis. The confirmation is stored with the conversation and in the audit history.

This confirmation does not replace the customer's consent. AstroLaabh has to ask for it, for example at the start of a consultation. For WhatsApp chats AstroLaabh needs to inform customers in its privacy notice.

## Data and where it is

| Data | Where | Protection |
|---|---|---|
| Screenshots, chats, recordings, documents | Storage folder of the server | Encrypted file by file |
| Text, results, reports, accounts | PostgreSQL | Access rules per row. The disk should be encrypted by the operator. |
| Backups | A folder the operator chooses | Encrypted, readable only with the storage key |
| Temporary files for transcription | Private folder of the server | Deleted after each job |
| On the phone | Settings, the encrypted refresh token, files waiting to be uploaded | Private app storage, Android Keystore, no cloud backup |

Phone numbers that WhatsApp shows instead of a name are masked when a chat is read. Notices on the phone name no customer. The preview in the list of recent apps is hidden, and screenshots can be blocked in the settings.

The program sends no conversation to anybody. The only outside connection in its code is Google Meet and Drive, which an administrator has to set up and connect, and which only fetches finished meetings. One library, ONNX Runtime, reports technical data to its maker by default. This is switched off ([F12](SECURITY_REVIEW.md#findings)). The network does not enforce this: the API and the worker could reach the internet ([F5](SECURITY_REVIEW.md#findings)).

## Deleting

Deleting a conversation removes its files, text, results, summaries and tasks. The audit history keeps that a conversation was deleted, by whom and why, without its content. Quality test runs keep message numbers and results, never wording. Copies in older backups disappear when those backups are removed.

## Instructions hidden in uploads

Uploaded text is treated as data. It is marked as such for the language model, which can answer only with fixed words or a fixed form, and has no tools and no access to other data. Scores are calculated from many small answers. A message that addresses the AI is flagged by fixed rules, whoever wrote it, so a reviewer sees the attempt. The test set contains a chat that asks for a perfect score and one that asks for the lowest. Neither changed the result. See [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md).

## Before real customer data is used

1. **Legal check.** India's Digital Personal Data Protection Rules were notified in November 2025. Most duties, among them notice, security measures and reporting of breaches, apply from mid-May 2027 (sources name 13 or 14 May) ([overview](https://www.india-briefing.com/news/dpdp-rules-2025-india-data-protection-law-compliance-40769.html), [SCC Online](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/)). A lawyer should confirm the consent text, the storage time and the privacy notice. This document is not legal advice.
2. **Server.** Use a certificate from a public authority, an encrypted disk, and a firewall that opens port 443 only. See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).
3. **Keys.** Keep a copy of `ASTRO_STORAGE_KEY` in a separate safe place. Without it, neither files nor backups can be opened.
4. **Virus scanner.** Switch ClamAV on.
5. **Accounts.** Remove sample accounts, create one account per person, and turn on the setting that a second person must approve customer summaries.
6. **Independent test.** An outside security test has not been done.

## Known gaps

- There is no second factor at sign-in. For a server that can be reached from the internet, a VPN or a second factor should be added.
- Request limits are counted per API process. With several processes the reverse proxy should limit requests as well.
- Text in the database is not encrypted column by column. An administrator of the database can read it.
- Names that customers write in their messages are not removed automatically.
