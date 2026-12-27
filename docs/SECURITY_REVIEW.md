# Security review

A review of the repository, the server and the app on 27 December 2026, before the submission. It was made by the AI assistant that prepared the submission, from the inside, with full access to the code. **It does not replace a test by independent security experts.** That has not been done.

What protects the data is described in [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md).

## Result

| | |
|---|---|
| Passwords, keys, tokens or certificates in the repository or its history | **None found** |
| Real customer data | **None.** Everything is made up |
| Problems that must be solved before the first real conversation | F1, F2, F3, F4 |
| Problems that should be solved before a server is open to the internet for good | F5 to F9 |
| Found and repaired in this review | F12: a library sent technical data to its maker |

## What was checked

| Area | How | Result |
|---|---|---|
| Secrets in all commits | gitleaks 8.30.0 over all branches: 87 commits, 19 MB of text | No finding |
| File names in the history | Search for key stores, certificates, environment files, database dumps, first passwords | Only the script that creates secrets (`deploy/new-secrets.sh`) and public build settings |
| Files that must stay outside | `.gitignore` | `.runtime`, `.toolchain`, models, key stores, `deploy/*.env` are excluded |
| Logs of the automatic runs | Search for tokens, passwords, addresses | No secret. Accounts are `example.com` addresses. Network addresses are those of test containers |
| Personal data | Names, numbers and voices in `datasets` and `docs` | Invented. Phone numbers use obvious patterns. Voices are made by a computer |
| Signing of the app | Certificate and checksum compared | They match. The key is not in the repository. GitHub signs its test builds with a key that is thrown away |
| The app | Manifest and code | No backup of app data, no unencrypted traffic, no secrets. Permissions: internet, network state, notices, start after boot, upload in the background |
| Large files | Search over the history | The branches `results/…` hold films of the phone test (up to 64 MB each). `main` alone is 37 MB to download |
| Packages | pip-audit, 27 December | One weakness, F7 |
| Code rules for security | ruff with its security rules | No finding |
| Connections to other computers | Every connection recorded while all server tests ran | One library reported to Microsoft, F12. After the repair: none |
| Rights, sign-in, uploads, approval | Server tests and a [live walk](results/server-walk.json) | As documented |

## Findings

| | Finding | Weight | State | Recommendation |
|---|---|---|---|---|
| F1 | **No second factor at sign-in.** A stolen password is enough to read conversations | High | Open | VPN in front of the server for the pilot, second factor before a wider use |
| F2 | **No test by outside experts** | High | Open | Commission one before the server is open to the internet for good |
| F3 | **The virus scanner is off by default**, and was only tested with a simulated one | Medium | Open | Switch it on (`virus-scan` profile) and try the harmless EICAR test file |
| F4 | **Texts in the database are not encrypted.** Files and backups are | Medium | Open | Encrypted disk. Few people with access to the server |
| F5 | **API and worker can reach the internet.** Both are in the outer network of the containers, because the Google Meet import needs it. The documents said that the worker has no route to the internet. That was wrong and has been corrected | Medium | Documents corrected, network open | A firewall rule or a proxy that lets only Google's addresses through, or no outer network at all when Meet is not used |
| F6 | **Limits of requests are counted in the memory of one process** | Low | Open | Limit at the proxy as well when there are several processes |
| F7 | **Pillow 13.0.0, CVE-2026-137940**, in the function ImageMath. The product does not use it. No corrected version exists | Low | Accepted, exception in the automatic check | Update when a version is out, then remove the exception |
| F8 | **The signing key exists once**, on the PC where the app was built | Medium | Open | Copy into a password manager today. Without it the app can never be updated |
| F9 | **No tool to change the storage key** | Low | Open | Needed after a suspected leak. Until then a leak means a new server |
| F10 | **Figures of a person include conversations nobody has confirmed** ([D8](KNOWN_LIMITATIONS.md#open-defects)) | Medium, fairness | Open | Count confirmed ones only |
| F11 | **The repository is public** | Decision | Open | No secret is in it. AstroLaabh or the owner should decide whether it stays public. It contains no licence, so nobody may reuse the code |
| F12 | **The model runtime reported to Microsoft.** ONNX Runtime 1.32.0 runs the models for searching and for reading scans. Unless it is told not to, it sends a report at each start: its version, the operating system, the path of the program, processor, memory and a permanent device number. The report that was captured held no text from the page being read | Medium, privacy | **Repaired** on 27 December in `backend/app/__init__.py`, with a test that fails without the repair | A server installed before this date: update it, or add `ORT_DISABLE_TELEMETRY=1` to `server.env` |

Nothing had to be removed from the history, and no key had to be changed.

## Tests that were made

| | Result |
|---|---|
| Sign-in: wrong password, unknown account, lockout, stolen refresh token, sign-out of another device | Passed |
| Rights: every role, other people's conversations, rows hidden by the database itself | Passed |
| Uploads: disguised types, archives that unpack to gigabytes, pictures with absurd dimensions, damaged media, a playlist that points to other files | Refused as intended |
| Files on the disk: encrypted, changes and swaps noticed | Passed |
| Audit history: cannot be changed, also not by the owner of the tables | Passed |
| Approval: no export without it, internal words refused, points confirmed one by one, second person if switched on | Passed |
| Instructions for the AI hidden in chats | No effect in three cases, flagged each time |

## Tests that are still needed

- Outside penetration test of server and app
- Real virus scanner with test files
- Review of the containers on the server that will really be used, including firewall and system updates
- Many requests at the same time
- Loss of a phone, on a real phone
- Legal check: consent, privacy notice, storage time, contract with the hosting company

## If a secret is ever committed by mistake

1. Change it at once. A secret that was public for a minute is public.
2. Then remove it from the files, and decide about the history. Rewriting history breaks existing copies, so agree on it first.
3. Write down when it was public and what it opened.
