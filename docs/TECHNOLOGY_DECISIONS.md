# Technology decisions

Each important technology, what else was considered, and the price of the choice. Exact versions are in `backend/requirements.lock`, `android/gradle/libs.versions.toml` and `models/manifest.json`.

## Android app

| Technology | Instead of | Reason | Price of the choice |
|---|---|---|---|
| Kotlin and Jetpack Compose | Flutter, React Native, XML layouts | The brief asks for a native app. Google recommends Compose. One language for everything | iPhone users need a separate app |
| One module, two layers | Many modules, a domain layer | About 7,000 lines and no business rules on the phone. More structure would only add files | If several teams work on it, split `feature/*` into modules |
| Own small design system on Material 3 parts | Ready-made admin template | The result should look like AstroLaabh and not like a template | Charts and icons had to be drawn |
| OkHttp and kotlinx.serialization | Retrofit, Ktor | Uploads in parts, progress and the certificate check need direct control anyway | A few lines more per request |
| WorkManager | Foreground service of its own | Continues uploads after a lost connection or a restart, and saves battery | Android decides the exact moment |
| No local database | Room | Customer data should not stay on phones | Without a connection only what is on the screen can be read |
| Media3 | MediaPlayer | Plays recordings from the protected server connection and jumps to a passage exactly | One more library in the app |
| Android Keystore | Encrypted Preferences | The library for it is no longer developed. The key never leaves the phone | None |

## Server

| Technology | Instead of | Reason | Price of the choice |
|---|---|---|---|
| Python 3.12 and FastAPI | Node.js, Django, Java | All AI libraries are at home in Python. Requests are checked against types, and the API description writes itself | One process per processor core for heavy load |
| PostgreSQL 16 | MySQL, MongoDB | Access rules per row, reliable transactions, and it carries the job queue too | None at this size |
| Job queue in PostgreSQL | Celery with Redis or RabbitMQ | One system less to run, back up and secure. A job and its result are saved in the same transaction | Not made for thousands of jobs per second |
| Encrypted files in a folder | S3-compatible storage | Works on one server without another service. Files are encrypted before they reach the disk | With several servers the folder must be shared, or replaced by object storage |
| Search in memory with numpy | pgvector, a vector database | Some hundreds of passages are compared exactly within milliseconds | Above some ten thousand passages `pgvector` is better |
| ReportLab and HarfBuzz | HTML to PDF with a browser | No browser on the server, and Devanagari is shaped correctly | Layout is written in code |
| Argon2id, short-lived signed tokens | bcrypt, sessions in cookies | Current recommendation for passwords. An app has no cookies | Refresh tokens need a table |

## Artificial intelligence

| Technology | Instead of | Reason | Price of the choice |
|---|---|---|---|
| llama.cpp | vLLM, Ollama, PyTorch | Runs on a processor, enforces the form of an answer, gives the probability of each word, small | With many simultaneous users on a graphics card vLLM is faster |
| faster-whisper (CTranslate2) | The original Whisper, whisper.cpp | Fast on a processor, times per word, compressed models | Models must be converted once |
| sherpa-onnx | pyannote.audio with PyTorch | No PyTorch on the server | Fewer settings |
| RapidOCR's detector and ONNX Runtime | PaddlePaddle, Tesseract | The same good models without the large framework | The reading order of chat bubbles had to be built |
| Fixed rules for prices, days, metals, promises | Leaving everything to the model | The same every time, explainable, free, and testable | Wording that no rule knows is only found by the model |

Reasons for the individual models are in [MODEL_SELECTION.md](MODEL_SELECTION.md).

## Operation

| Technology | Instead of | Reason | Price of the choice |
|---|---|---|---|
| Docker Compose | Kubernetes | One server, one file, readable by anybody | No automatic move to another server |
| Caddy | nginx | Gets and renews certificates by itself | None |
| GitHub Actions | Own build server | Free for a public repository. Tests, the release build, containers, AI measurements and Android emulators run there | For a private repository, minutes are limited |
| Lock files with checksums (`requirements.lock`), made with uv | Version ranges | The same packages everywhere, and a changed package is refused | Updates are a deliberate step |

## Considered and dropped

| Idea | Why not |
|---|---|
| A meeting bot of another company for Google Meet | It works, but the whole consultation would go to that company ([comparison](SYSTEM_ARCHITECTURE.md#google-meet)) |
| Reading WhatsApp Web automatically | Against WhatsApp's terms |
| A language model on the phone | Large, slow, and customer data would lie on phones |
| Letting the model write the customer summary freely | It could add something that nobody said. The summary is assembled from checked parts |
| Training a model of our own | There are no reviewed real conversations yet. Approved corrections are collected as examples for later |
