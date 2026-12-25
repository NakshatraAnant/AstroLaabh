# Installing the Android app

| | |
|---|---|
| File | `release/AstroLaabh-Intelligence-1.0.0.apk`, about 3.7 MB |
| App name and package | AstroLaabh Intelligence, `com.astrolaabh.intelligence` |
| Version | 1.0.0 (1) |
| Android | 8.0 or newer |
| Needs | The address of a running AstroLaabh server, an account on it, and a connection to it |

The app alone does nothing. All data and all analysis are on the server ([DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)).

## 1. Install

**On the phone**

1. Send the APK to the phone, for example with a USB cable, Google Drive or email, and open it there.
2. Android asks once whether this source may install apps. Allow it, install, and switch the permission off again.
3. Google Play Protect may say that it does not know the developer, because the app does not come from the Play Store. Before you continue, compare the file with the checksum below.

**From a computer**, with USB debugging switched on:

```powershell
adb install release\AstroLaabh-Intelligence-1.0.0.apk
```

**Is it the right file?** Its SHA-256 checksum is in `release/AstroLaabh-Intelligence-1.0.0.apk.sha256`:

```powershell
Get-FileHash release\AstroLaabh-Intelligence-1.0.0.apk
```

Every version is signed with the same key. The fingerprint of its certificate is in `release/certificate-sha256.txt`. Android refuses an update that was signed with another key.

## 2. Connect

1. Enter the server's address, for example `intelligence.example.com`, or `192.168.1.20:8443` for a PC in the same network.
2. A server with a public certificate is accepted at once. A test server or PC shows a code. Compare it with the one on the server, and press “The codes match” only if every group is the same:
   - Windows PC: `scripts\start.ps1` prints the code.
   - Docker test server: `docker compose -p astrolaabh-testing exec api python -m app.localenv certificate`
3. Sign in. New accounts choose their own password at the first sign-in.
4. Android 13 and newer ask whether the app may show notifications. They never contain a customer's name.

## 3. Permissions

| Permission | Why |
|---|---|
| Internet, network state | Connection to the server |
| Notifications | Finished analyses, tasks, approvals. Can be refused |
| Run at startup, foreground service, wake lock | Uploads continue after an interruption or a restart |

The app does not ask for contacts, storage, camera, microphone or location. Files are chosen with Android's own picker.

## 4. Useful to know

- **From WhatsApp:** open a chat, choose “Export chat” without media, and pick “Analyse in AstroLaabh” from the list.
- **Sample data:** “More”, “Show sample data”.
- **Security:** screenshots can be blocked under “More”, account and app settings. The preview in the list of recent apps is hidden on Android 13 and newer.
- **Lost phone:** change your password on another phone, which ends all other sessions. Or an administrator opens “More”, “Accounts”, the person, and “Block sign-in”. Both work at once.

## 5. When something does not work

| Message or problem | What to do |
|---|---|
| “The server cannot be reached” | Check the internet connection and the address. For a PC, the phone must be in the same network, and Windows must allow connections for Python |
| The code of the certificate is different | Do not continue. Ask the person who runs the server. A new installation of a test server has a new code |
| “App not installed” | An older copy with another signature is on the phone. Uninstall it first |
| An upload is waiting | It continues when the connection is back. The state is on the upload page |
| “No app on this phone can open this file” | Install a PDF viewer, or use “Share PDF” |

## 6. Updating and removing

Install the newer APK over the old one. The sign-in stays. Removing the app deletes everything it had stored on the phone and nothing on the server.

## Building it yourself

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md#5-the-android-app). Your own build has another signature, unless you use the original key.
