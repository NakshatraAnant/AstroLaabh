# Deployment guide

The app runs on phones. Everything else runs on one server: the API, the background worker, PostgreSQL, the stored files and the AI models. No part of the analysis is sent to an outside AI service.

There are three environments. They use the same code and the same database changes.

| | Development | Testing | Production |
|---|---|---|---|
| Purpose | Writing and trying code | Trying a version with sample data | Real customers |
| Where | A Windows PC, `scripts/start.ps1` | Docker, `compose.yml` + `compose.testing.yml` | Docker, `compose.yml` |
| Data | Sample data on request | Sample data and demo accounts | Real data only. The sample loader refuses to run |
| Certificate | Its own, compared once in the app | Its own, compared once in the app | Let's Encrypt, for a domain name |
| API description page | `/api/docs` | `/api/docs` | Switched off |

**What was really tested**

| Part of this guide | State |
|---|---|
| [3. Test server with sample data](#3-a-test-server-with-sample-data): secrets, start, sample data, analysis, backup, recovery | Verified at every push ([T5](TESTING_REPORT.md#t5-containers-and-recovery)) |
| [4. On a Windows PC](#4-on-a-windows-pc) | Verified at every push without AI models, completely with version `91ee22c` ([T6](TESTING_REPORT.md#t6-a-fresh-windows-computer)) |
| [5. Android app](#5-the-android-app): release build | Verified at every push |
| [2. Production in containers](#2-production-in-containers): the same containers with a public domain and certificate | Implemented, not fully verified. No production server exists, because that needs a hosting account and a domain name of AstroLaabh |
| Virus scanner, several workers | Implemented, not fully verified |
| Graphics card | Implemented, never run |
| Google Meet import | Simulated |

## 1. What the server needs

| | Pilot, without a graphics card | With a graphics card |
|---|---|---|
| Processor | 8 cores (x86-64 with AVX2) | 8 cores |
| Memory | 16 GB | 32 GB |
| Graphics card | none | NVIDIA with 16 GB or more, for example T4 or L4 |
| Disk | 100 GB SSD | 200 GB SSD |
| System | A current Linux with Docker 24 or newer and Compose 2.24 or newer | The same, plus the NVIDIA driver and Container Toolkit |
| Network | Ports 80 and 443 open to the internet, everything else closed | The same |

Recordings take about 1 MB per minute as MP3 and about 10 MB per minute as WAV. Plan about twice the size of the stored files, because the daily backup keeps them a second time. Prices are in [COST_ESTIMATION.md](COST_ESTIMATION.md).

## 2. Production in containers

```mermaid
flowchart TB
    phone["Android app"] -- "HTTPS 443" --> proxy
    subgraph server["The server"]
        proxy["proxy: Caddy"] --> api["api"]
        worker["worker<br/>speech, OCR, language model"]
        api --> db
        worker --> db
        api --- files[("Encrypted files")]
        worker --- files
        worker --- models[("AI models")]
        subgraph inside["Closed network, no way out"]
            db[("db: PostgreSQL 16")]
            backup["backup, daily"] --> db
        end
        backup --- backups[("Backups")]
    end
    api -. "only for Google Meet, if connected" .-> google["Google"]
    worker -. "the same" .-> google
```

1. Point a domain name, for example `intelligence.example.com`, to the server.
2. Copy the project to the server: `git clone https://github.com/NakshatraAnant/AstroLaabh.git && cd AstroLaabh/deploy`
3. Create the secrets. This writes three files that only the owner can read, and never changes existing ones:
   ```bash
   ./new-secrets.sh intelligence.example.com admin@example.com "Admin Name"
   ```
   Save a copy of `server.env` in a password manager now. **Without `ASTRO_STORAGE_KEY` no uploaded file and no backup can ever be opened again.**
4. Start everything. The first start builds the image and downloads about 5 GB of models, each checked against its checksum:
   ```bash
   docker compose up -d --build --wait
   ```
5. Read the first password of the administrator, then delete the file:
   ```bash
   docker compose exec api cat /srv/.runtime/first-logins.txt
   docker compose exec api rm /srv/.runtime/first-logins.txt
   ```
6. Install the app ([ANDROID_INSTALLATION_GUIDE.md](ANDROID_INSTALLATION_GUIDE.md)), enter the domain name and sign in. The app asks for a new password at once.
7. In the app, open More, then System state. The database, the worker and all models must show as working.
8. Create accounts for the team, upload the real product catalogue and have an expert approve it. Until then product statements are marked "requires review".

### What protects this setup

- Only the proxy can be reached from outside. The database has no open port and sits in a network without a way out.
- **Not closed:** the API and the worker can reach the internet, because the import from Google Meet needs it. Without Meet, block their outgoing connections in the firewall, or remove the network `outside` from the worker in `compose.yml`.
- The API and the worker use the database login `astro_app`, which owns nothing: it cannot change tables, skip row-level security or edit audit entries. The owner's login is given only to `prepare` and `backup`.
- All own containers run as an ordinary user, with a read-only file system and without special rights.
- Base images are pinned to exact versions, Python packages and models to checksums.
- Uploaded files and database backups are encrypted with `ASTRO_STORAGE_KEY`.

### Optional parts

| Part | How |
|---|---|
| Virus scanner | `docker compose --profile virus-scan up -d`, then add `ASTRO_CLAMAV_HOST=clamav` to `server.env` and run `docker compose up -d api`. It needs about 2 GB of memory. When it is switched on but does not answer, uploads are refused and not let through unchecked |
| Graphics card | `docker compose -f compose.yml -f compose.gpu.yml up -d --build`. The language model then runs as a service of its own, with the larger model |
| Google Meet import | Create a Google Cloud project with the Meet API and a web sign-in client, then add `ASTRO_GOOGLE_CLIENT_ID`, `ASTRO_GOOGLE_CLIENT_SECRET` and `ASTRO_GOOGLE_REDIRECT_URI` (`https://<domain>/api/v1/meet/callback`) to `server.env`. It needs a Google Workspace edition with recording or transcripts |
| Several workers | `docker compose up -d --scale worker=2`. Jobs are shared safely. Each worker needs its own memory for the models |

## 3. A test server with sample data

```bash
cd deploy
./new-secrets.sh localhost you@example.com "Your Name"
./start-testing.sh
docker compose -p astrolaabh-testing exec api python -m app.localenv certificate       # compare this code in the app
docker compose -p astrolaabh-testing exec api cat /srv/.runtime/first-logins.txt       # demo accounts
docker compose -p astrolaabh-testing exec api python -m app.demo load --server http://127.0.0.1:8000
```

The test server answers on port 8443, so enter an address such as `192.168.1.20:8443` in the app. `ASTRO_TEST_PORT=9443 ./start-testing.sh` uses another port.

`bash deploy/check.sh` does all of this in a fresh copy of the project, recovers a backup on an empty server and removes everything again.

If a start stops with “address already in use”, another program uses the port: 80 or 443 for the real server, 8443 for the test server. `sudo ss -ltnp` shows which one.

## 4. On a Windows PC

For trying it out and for development. No administrator rights are needed, and everything is installed inside the project folder. The only thing the PC must have already is Microsoft's Visual C++ runtime, which most PCs have. If it is missing, the setup stops at once and names [the download](https://aka.ms/vc14/vc_redist.x64.exe).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup\setup-backend.ps1
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Demo
```

The start script prints the address for the app and the certificate code. The passwords of the demo accounts are in `.runtime\first-logins.txt`. Phones must be in the same network, and Windows may ask once whether Python may accept connections. `scripts\stop.ps1` stops everything.

`scripts\check.ps1` does all of this in a fresh copy of the project, analyses samples, makes a backup, and starts everything a second time.

## 5. The Android app

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup\setup-android.ps1 -AcceptAndroidSdkLicense
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\android.ps1 :app:assembleRelease
```

- The signing key is read from `.runtime\android-signing.properties` (`storeFile`, `storePassword`, `keyAlias`, `keyPassword`) or from the file given with `-Pastro.signing=…`. It is never part of the repository. **Keep a copy of the key: updates of the app must be signed with the same one.**
- A build that was made elsewhere, for example by the checks on GitHub, is signed on the computer that has the key: `scripts\release\sign.ps1 -Apk <file>`. The finished app is then in `release/`, with its checksum.
- `-Pastro.server=intelligence.example.com` puts your address into the first screen as a suggestion. The app contains no password, key or other secret.
- Raise `versionCode` in `android/app/build.gradle.kts` for every release.

## 6. Updates and the way back

1. Make a backup: `docker compose exec backup python -m app.backup create --folder /backups`
2. Get the new version: `git pull`, and read the changes.
3. `docker compose up -d --build --wait`. Database changes run before the new version starts.
4. Check System state in the app and run the quality tests (More, AI quality tests).

To go back, check out the earlier version, build it with `docker compose build`, then run `./recover.sh` with the name of the backup from step 1. It brings back the data and the tables of that time ([OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md#going-back-to-a-backup)).

A change of model, prompt, rubric, rule or approved knowledge starts the quality tests by itself, so a worse result is seen before people rely on it.

## 7. Settings

All settings are environment variables. In production they are in `server.env`, in development in `.runtime\backend.env`.

<!-- begin: settings (written by python -m app.reference) -->

| Setting | Type | Default | Meaning |
|---|---|---|---|
| `ASTRO_ENVIRONMENT` | ["development", "testing", "production"] | `"development"` | production refuses sample data and hides the API description page |
| `ASTRO_APP_VERSION` | str | `"1.0.0"` | shown in the app and in reports |
| `ASTRO_DATABASE_URL` | str | `"postgresql+psycopg://astro_app@127.0.0.1:55432/astrolaabh"` | the restricted login of the API and the worker |
| `ASTRO_DATABASE_OWNER_URL` | str \| None | `None` | the owner's login, only for database changes and backups |
| `ASTRO_JWT_SECRET` | SecretStr | must be set | at least 32 random characters, signs the short-lived access tokens |
| `ASTRO_STORAGE_KEY` | SecretStr | must be set | 32 random bytes as base64, encrypts uploaded files and backups; keep a copy in a safe place |
| `ASTRO_ACCESS_TOKEN_MINUTES` | int | `15` | after this the app fetches a new one by itself |
| `ASTRO_REFRESH_TOKEN_DAYS` | int | `14` | people who do not open the app for this long sign in again |
| `ASTRO_MAX_FAILED_LOGINS` | int | `5` | then the account is locked for a while |
| `ASTRO_LOCKOUT_MINUTES` | int | `15` | how long |
| `ASTRO_STORAGE_DIR` | Path | `PROJECT_ROOT / ".runtime" / "storage"` | uploaded files, encrypted |
| `ASTRO_TEMP_DIR` | Path | `PROJECT_ROOT / ".runtime" / "tmp"` | working copies, removed after each step |
| `ASTRO_MODELS_DIR` | Path | `PROJECT_ROOT / "models"` | AI models |
| `ASTRO_DATASETS_DIR` | Path | `PROJECT_ROOT / "datasets"` | labelled test conversations |
| `ASTRO_FONTS_DIR` | Path | `PROJECT_ROOT / "backend" / "app" / "assets" / "fonts"` | for the PDF reports |
| `ASTRO_MAX_IMAGES_PER_UPLOAD` | int | `12` | screenshots of one conversation |
| `ASTRO_MAX_IMAGE_MB` | int | `15` | each screenshot |
| `ASTRO_MAX_TEXT_MB` | int | `10` | exported chats and transcripts |
| `ASTRO_MAX_DOCUMENT_MB` | int | `25` | PDF and knowledge documents |
| `ASTRO_MAX_RECORDING_MB` | int | `300` | audio and video |
| `ASTRO_MAX_RECORDING_MINUTES` | int | `60` | audio and video |
| `ASTRO_MAX_MESSAGES` | int | `1500` | in one conversation |
| `ASTRO_RATE_LOGIN` | int | `10` | sign-ins |
| `ASTRO_RATE_UPLOAD` | int | `20` | new conversations |
| `ASTRO_RATE_DEFAULT` | int | `240` | everything else |
| `ASTRO_LANGUAGE_MODEL` | bool | `True` | false = analyse with the fixed rules only; every report then says so |
| `ASTRO_LLAMA_SERVER` | Path | `PROJECT_ROOT / ".toolchain" / "llama" / "llama-server"` | the program that runs the language model |
| `ASTRO_LLM_URL` | str \| None | `None` | set to use a llama.cpp server that runs elsewhere, for example with a graphics card |
| `ASTRO_LLM_API_KEY` | SecretStr \| None | `None` | the key of that server |
| `ASTRO_LLM_MODEL` | str | `"auto"` | auto (by memory) \| llm-qwen3.5-4b \| llm-qwen3.5-2b; with ASTRO_LLM_URL, the name of the model that server runs. Written into every report |
| `ASTRO_LLM_PORT` | int | `55480` | only reachable from the same computer |
| `ASTRO_LLM_CONTEXT` | int | `8192` | tokens; longer conversations are read in overlapping parts |
| `ASTRO_LLM_MEMORY_MB` | int | `1024` | room in which the model keeps the parts it has read, so that it need not read them again. 0 = none |
| `ASTRO_LLM_THREADS` | int | `0` | 0 = physical performance and efficiency cores |
| `ASTRO_LLM_GPU_LAYERS` | int | `0` | 99 = the whole model on the graphics card |
| `ASTRO_LLM_TIMEOUT_SECONDS` | int | `900` | longest wait for one answer |
| `ASTRO_LLM_IDLE_SECONDS` | int | `180` | then all models are unloaded and their memory is free again |
| `ASTRO_ASR_MODEL` | str | `"auto"` | auto (by memory) \| hinglish-apex \| hinglish-swift \| whisper-small |
| `ASTRO_ASR_THREADS` | int | `0` | 0 = chosen by the number of cores |
| `ASTRO_ASR_DEVICE` | str | `"cpu"` | cpu or cuda |
| `ASTRO_ASR_COMPUTE_TYPE` | str | `"int8"` | int8 on a processor, float16 or int8_float16 on a graphics card |
| `ASTRO_ASR_BEAM_SIZE` | int | `2` | higher = slower and slightly better |
| `ASTRO_SPEAKER_THRESHOLD` | float | `0.65` | lower = more speakers |
| `ASTRO_RETRIEVAL_DENSE` | bool | `True` | also search references by meaning, not only by words |
| `ASTRO_CLAMAV_HOST` | str \| None | `None` | address of the virus scanner; when set, nothing is accepted unchecked |
| `ASTRO_CLAMAV_PORT` | int | `3310` | its port |
| `ASTRO_GOOGLE_CLIENT_ID` | str \| None | `None` | Google Cloud sign-in client, for Google Meet import |
| `ASTRO_GOOGLE_CLIENT_SECRET` | SecretStr \| None | `None` | its secret |
| `ASTRO_GOOGLE_REDIRECT_URI` | str \| None | `None` | https://<server>/api/v1/meet/callback |
| `ASTRO_WORKER_POLL_SECONDS` | float | `1.0` | how often the worker looks for new jobs |
| `ASTRO_JOB_HEARTBEAT_SECONDS` | int | `20` | how often a running job reports |
| `ASTRO_JOB_STALE_SECONDS` | int | `180` | a job without a report for this long is started again |
| `ASTRO_DEFAULT_RETENTION_DAYS` | int | `365` | conversations are deleted after this; can be changed in the app |
| `ASTRO_LOG_LEVEL` | str | `"INFO"` | DEBUG, INFO, WARNING or ERROR |

<!-- end: settings -->
