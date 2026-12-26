# Phone test: Google sdk_gphone64_x86_64, Android 16 (API 36)

An emulator, not a real phone. 17 of 17 steps passed.

- file: AstroLaabh-Intelligence-1.0.0.apk
- sha256: 7af00f2ba5b1164b489f9c77dd066fbf612b89d2e2d5e0d008be0ff536d7b97c
- bytes: 3689213
- version: 1.0.0
- target: API 36
- cold_start_ms: [1225, 1375, 1378, 1381, 1434]
- memory_mb: 32

## trouble

| Step | Result | Seconds | Notes |
|---|---|---:|---|
| Copy the sample files to the phone | passed | 27 |  |
| Install the finished app | passed | 8 | version 1.0.0, SHA-256 7af00f2ba5b1164b…, cannot be debugged, not part of backups |
| Addresses that lead nowhere are explained | passed | 36 | not a server: Enter an address such as astro.example.com or 192.168.1.20:8443.<br>10.0.2.2:9: The server cannot be reached. Check your internet connection and try again. |
| A certificate with another code is not accepted | passed | 17 |  |
| A wrong password is refused, with the on-screen keyboard open | passed | 44 | the on-screen keyboard is open |
| An employee sees the own work, but no scores and no management pages | passed | 58 | Hello, Riya |
| Without a network the app says so and keeps what is shown | passed | 36 | with the network back, “Try again” loads the page<br>open connections before the loss: 1, after it: 0<br>The server cannot be reached. Check your internet connection and try again.<br>2 s after pull 1<br>still there: Sample gemstone catalogue |
| An upload waits without a network, survives the end of the app and then goes on | passed | 67 | without a network: Waiting for a connection. It goes on by itself.<br>read after 2 s |
| The same file again is noticed | passed | 34 |  |
| Share a chat from another app, as people do from WhatsApp | passed | 39 | offered as “Analyse in AstroLaabh” |
| Turning the phone keeps what was typed | passed | 51 |  |
| Large text and the dark appearance | passed | 32 | every entry can still be reached |
| The server is away for a while, and the app comes back by itself | passed | 18 |  |
| Start time and memory | passed | 24 | five cold starts: middle 1378 ms, longest 1434 ms. Memory: 32 MB (emulator) |
| What stays on the phone: no readable token, no password, no copies of uploads | passed | 6 | 9 files looked at |
| After signing out nothing opens without the password | passed | 26 |  |
| No crash and no freeze during this part | passed | 0 | 16 ends of the app, none by a crash or a freeze |
