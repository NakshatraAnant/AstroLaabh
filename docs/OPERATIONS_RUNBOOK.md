# Operations and troubleshooting

For the person who looks after the server. All commands are run in the `deploy` folder on the server. On a Windows PC the scripts in `scripts/` do the same, see the last section.

## Every day, one minute

Open the app, “More”, “System state”. Everything there should be fine: database, worker, language model, speech, screenshots, search. Then “Processing history”: are there jobs that failed?

The same from the command line:

```bash
docker compose ps                                   # every service “healthy”, prepare and models “exited (0)”
curl -fsS https://your-domain/ready                 # {"status":"ready", …}
docker compose logs --since 24h backup | tail -3    # “Backup finished and checked”
```

An outside monitor, for example Uptime Kuma or the one of your hosting provider, should call `https://your-domain/ready` every minute and send a message when it does not answer with 200.

### What to watch

| Value | Where | When to act |
|---|---|---|
| `/ready` answers 200 | Outside monitor, every minute | Three failures in a row |
| Jobs that wait | “Processing history”, `GET /jobs` | The queue is not empty in the morning |
| Jobs that failed | The same | Any with the same reason twice |
| Free disk | `df -h` | Below 20% |
| Last backup | Log of `backup` | Older than 26 hours |
| Sign-ins that were refused | “Audit history”, filter “Sign-in” | Many for one account |
| Certificate | Log of `proxy` | Renewal failed |

### Which of these commands were tested

| Commands | State |
|---|---|
| Start, health, logs, backup, verify, taking a backup out, `recover.sh`, recovery on an empty server | Verified at every push by [check.sh](../deploy/check.sh) |
| The Windows scripts for start, stop, sample data and backup | Verified at every push |
| Smaller models, blocking an account, deleting on request | Verified in the server tests and in the app |
| Several workers | Implemented, not fully verified: two workers in the automatic tests, not in containers |
| Virus scanner, certificate of a public authority, new administrator from the command line, changing `ASTRO_JWT_SECRET` | Not verified on a real server |

## Every week

- Copy the newest backup to another place (see below). A backup on the same server does not help when the server is lost.
- `df -h`: keep at least 20% of the disk free.
- Look through “Audit history” for sign-ins and approvals that nobody expects.

## Every month

- Install updates of the system and of Docker, then restart in a quiet hour.
- Get the newest version of the product, see [Updates](DEPLOYMENT_GUIDE.md#6-updates-and-the-way-back).
- Restore a backup on a test machine once. Only a backup that has been restored is a backup.

## Logs

```bash
docker compose logs --tail 200 -f api worker
```

| Service | What it writes |
|---|---|
| `api` | One line per request: person, route, result, duration. No message text and no search words |
| `worker` | Start, end and duration of every job, and the reason when one fails |
| `proxy` | Certificates and connection problems |
| `backup` | Result of the daily backup |

Each service keeps at most 100 MB of logs. Every answer of the server carries a number in the header `X-Request-Id`. The same number is in the log of `api`.

## Backups

The service `backup` makes one a day and keeps 14. Each contains the whole database and all stored files, is encrypted, and is checked after writing.

Stored files never change. Backups on the same disk therefore share them, and 14 backups need little more space than one. The disk needs about twice the size of the stored files. Sharing also means that a damaged file is damaged in every backup that shares it, so **a copy in another place is necessary**. A copy that is taken out as described below is complete on its own.

```bash
docker compose exec backup python -m app.backup create --folder /backups                       # make one now
docker compose exec backup ls -1 /backups                                                      # list
docker compose exec backup python -m app.backup verify /backups/astrolaabh-20261225-020000Z    # check one
docker compose exec -T backup tar -c -C /backups astrolaabh-20261225-020000Z > backup.tar      # take it out, then copy it elsewhere
```

**Nobody can read a backup without `ASTRO_STORAGE_KEY` from `server.env`. If this key is lost, all files and backups are lost.** Keep a copy in a password manager.

### Going back to a backup

```bash
./recover.sh                                # shows the backups
./recover.sh astrolaabh-20261225-020000Z    # goes back to this one
```

The script checks the backup, restores it into a new database, stops the server, switches over and starts again. The database that was in use stays under the name `before_…` until you delete it. Everything that happened after the backup is only in that one.

### The server is lost

1. Set up a new server as described in the [deployment guide](DEPLOYMENT_GUIDE.md#2-production-in-containers), but copy your saved `.env`, `server.env` and `database.env` into `deploy` instead of making new ones.
2. `docker compose up -d --build --wait`
3. Bring the backup in: `docker compose exec -T backup tar -x -C /backups < backup.tar`
4. `./recover.sh astrolaabh-20261225-020000Z`
5. Point the domain name to the new server.

This whole procedure is tested automatically after every change ([check.sh](../deploy/check.sh)): the test deletes the database and all files, starts an empty server, recovers, opens every file and checks the audit history.

## When something is wrong

| What you see | Likely reason | What to do |
|---|---|---|
| The app says the server cannot be reached | Server, proxy or network | `docker compose ps`. Restart what is not healthy: `docker compose restart api proxy` |
| Uploads arrive but nothing is analysed | The worker is not running or has too little memory | `docker compose logs --tail 50 worker`, then `docker compose restart worker`. Interrupted jobs start again by themselves after three minutes |
| “model_missing” | A model file was not downloaded completely | `docker compose up models`. It checks every file and fetches what is missing |
| The worker stops again and again | Not enough memory for the large models | Put `ASTRO_LLM_MODEL=llm-qwen3.5-2b` and `ASTRO_ASR_MODEL=hinglish-swift` into `server.env`, and `llm-qwen3.5-2b` into `ASTRO_MODELS` in `.env`, then `docker compose up -d` |
| Uploads are refused with “scanner_unavailable” | The virus scanner is still loading or has stopped | `docker compose logs clamav`. It needs some minutes after a start |
| The certificate has expired | Port 80 or 443 is closed, or the domain points elsewhere | `docker compose logs proxy` names the reason |
| Somebody is locked out | Five wrong passwords | It ends after 15 minutes. Or reset the password under “More”, “Accounts” |
| The disk is full | Recordings, backups, old images | `docker system df`, `docker image prune`. Shorten the storage time in the app, or keep fewer backups (`ASTRO_BACKUPS_KEPT` in `.env`) |
| Quality tests are worse than before | A changed rubric, document, model or version | “More”, “AI quality tests” shows which cases changed. Go back to the earlier version of the rubric or document |

## People and access

- One account per person. Choose the role with the fewest rights that is enough.
- When somebody leaves: “More”, “Accounts”, the person, “Block sign-in”. This ends all sessions at once. The account stays, so that the history keeps its names.
- When the last administrator has lost the password:
  ```bash
  docker compose run --rm prepare python -m app.seed --admin-email new-admin@example.com --admin-name "New Admin"
  ```
  This creates another administrator. The first password is in `/srv/.runtime/first-logins.txt`.

## If data may have been seen by the wrong people

1. Close the way in: `docker compose stop proxy`. The app stops working for everybody.
2. Keep the evidence: `docker compose logs --no-color > incident.log`, and make a backup.
3. In the app or the database, “Audit history” shows who opened what and when.
4. Change `ASTRO_JWT_SECRET` in `server.env`. All sign-ins end. Reset the passwords of the accounts concerned.
5. Inform the person responsible for data protection. The law sets duties to inform customers and authorities.

Do not change `ASTRO_STORAGE_KEY`: existing files could no longer be opened. There is no tool yet for changing this key ([KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)).

## Deleting customers' data on request

Find the conversations by the customer's name, open each one, “More actions”, “Delete”. Give the reason. Files, text, results and summaries are deleted at once. In older backups they disappear when those backups are removed, after 14 days with the standard setting.

## Several workers

`docker compose up -d --scale worker=2` when jobs wait too long. Each worker needs about 5 GB of memory for the large models.

## On a Windows PC

| Task | Command |
|---|---|
| Start, stop | `scripts\start.ps1`, `scripts\stop.ps1` |
| Backup now | `scripts\backup.ps1 -Folder D:\backups -Keep 14` |
| Logs | `.runtime\logs` |

There is no daily backup on a PC. Use the Windows Task Scheduler for `scripts\backup.ps1`. This setup is made for development and demonstrations, not for real customers.
