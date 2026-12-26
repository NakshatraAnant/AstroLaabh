# Licences and dependencies

Everything that is part of the product or needed to run it, with its licence. The lists below are written by `python -m app.reference` from the lock files and the model list, and a test fails when they are out of date.

This is an engineering overview, not legal advice. Before selling or passing on the product, have the points under "Please check" confirmed.

## In short

- All AI models may be used commercially, under Apache-2.0 or MIT.
- No model or service of OpenAI, Google (Gemini) or Anthropic is called by the product. Claude Code, an AI coding tool, was used to write it; see [README.md](../README.md).
- The Python packages are under MIT, BSD, Apache-2.0, ISC, PSF, MPL-2.0 or LGPL-3.0. None of them is under a licence that would require AstroLaabh to publish its own code, as long as they are used unchanged as separate packages, which is the case.
- The Android libraries are all under Apache-2.0.
- One known security problem is open, in a function that this product does not use (see below).

## Please check

| Component | Licence | Why it needs attention |
|---|---|---|
| `av` (PyAV) with the FFmpeg libraries it brings along | BSD-3-Clause for PyAV; FFmpeg reports "LGPL version 3 or later" | The package also contains `libx264` and `libx265`, video **encoders** that are GPL-2.0. The product only reads audio and never encodes video. On your own server this is unproblematic. When the server software is handed to others, use an FFmpeg build without these two encoders |
| `psycopg`, `psycopg-binary` | LGPL-3.0 | Used unchanged as a separate package, which the licence allows |
| `certifi`, `tqdm` | MPL-2.0 | Only changes to these packages themselves would have to be published |
| H.264 and AAC in uploaded videos | Patents, depending on the country | The product decodes uploaded files on the server. Usual for such software, but worth a question when it is offered to others |
| Speech models Apex and Swift by Oriserve | Apache-2.0 | The training data is not described in detail by the publisher |

## AI models

<!-- begin: models (written by python -m app.reference) -->

| Model | Used for | Where | Licence | Publisher | Version (fixed) |
|---|---|---|---|---|---|
| Qwen/Qwen3.5-4B | Conversation analysis (language model) | in the product | Apache-2.0 | Alibaba Qwen; GGUF quantisation by Unsloth | `e87f176479d0` |
| Qwen/Qwen3.5-2B | Conversation analysis (low-memory alternative) | in the product | Apache-2.0 | Alibaba Qwen; GGUF quantisation by Unsloth | `f6d5376be1ed` |
| openai/whisper-large-v3-turbo | Speech recognition, Hindi and Hinglish (source weights, converted locally to CTranslate2 int8) | converted during setup | Apache-2.0 | Oriserve | `f3214eed20b4` |
| openai/whisper-base | Speech recognition, Hinglish (fast, low-memory; source weights) | converted during setup | Apache-2.0 | Oriserve | `cd0d4d013062` |
| openai/whisper-small | Speech recognition, general multilingual (English and Devanagari output) | in the product | MIT | OpenAI; CTranslate2 conversion by Systran | `536b0662742c` |
| intfloat/multilingual-e5-small | Knowledge retrieval embeddings | in the product | MIT | intfloat; ONNX int8 export by Xenova | `761b726dd34f` |
| PP-OCRv5 mobile (devanagari) | Screenshot text recognition, Hindi script | in the product | Apache-2.0 | PaddlePaddle; ONNX export by RapidAI | SHA-256 of the file |
| PP-OCRv5 mobile (en) | Screenshot text recognition, English and Hinglish in Roman script | in the product | Apache-2.0 | PaddlePaddle; ONNX export by RapidAI | SHA-256 of the file |
| pyannote/segmentation-3.0 | Speaker change detection | in the product | MIT | pyannote; ONNX export by k2-fsa | SHA-256 of the file |
| 3D-Speaker CAM++ (zh/en, common advanced) | Speaker voice embeddings | in the product | Apache-2.0 | Alibaba 3D-Speaker; ONNX export by k2-fsa | SHA-256 of the file |
| hexgrad/Kokoro-82M | Synthetic test recordings only (not used by the product) | test recordings only | Apache-2.0 | hexgrad; ONNX export by k2-fsa | SHA-256 of the file |

<!-- end: models -->

The text detector for screenshots, PP-OCRv6 small, comes with the package `rapidocr` (Apache-2.0) and is not a separate download.

## Python packages on the server

<!-- begin: python (written by python -m app.reference) -->

| Package | Version | Licence | Purpose |
|---|---|---|---|
| alembic | 1.20.1 | MIT | A database migration tool for SQLAlchemy. |
| annotated-doc | 0.0.7 | MIT | Document parameters, class attributes, return types, and variables inline, with Annotated. |
| annotated-types | 0.8.0 | MIT | Reusable constraint types to use with typing.Annotated |
| anyio | 4.16.0 | MIT | High-level concurrency and networking framework on top of asyncio or Trio |
| argon2-cffi | 25.1.0 | MIT | Argon2 for Python |
| argon2-cffi-bindings | 26.2.0 | MIT | Low-level CFFI bindings for Argon2 |
| av | 19.1.0 | BSD-3-Clause | Pythonic bindings for FFmpeg's libraries. |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | Python package for providing Mozilla's CA Bundle. |
| cffi | 2.1.1 | MIT-0 | Foreign Function Interface for Python calling C code. |
| charset-normalizer | 3.5.3 | MIT | The Real First Universal Charset Detector. Open, modern and actively maintained alternative to Chardet. |
| click | 8.5.1 | BSD-3-Clause | Composable command line interface toolkit |
| colorama | 0.4.6 | BSD-3-Clause | Coloured text in the Windows terminal (Windows only) |
| colorlog | 6.12.0 | MIT License | Add colours to the output of Python's logging module. |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | cryptography is a package which provides cryptographic recipes and primitives to Python developers. |
| ctranslate2 | 4.9.4 | MIT | Fast inference engine for Transformer models |
| defusedxml | 0.7.1 | Python Software Foundation License | XML bomb protection for Python stdlib modules |
| dnspython | 2.9.2 | ISC | DNS toolkit |
| email-validator | 2.4.0 | The Unlicense (Unlicense) | A robust email address syntax and deliverability validation library. |
| et_xmlfile | 2.0.0 | MIT License | An implementation of lxml.xmlfile for the standard library |
| fastapi | 0.168.4 | MIT | FastAPI framework, high performance, easy to learn, fast to code, ready for production |
| faster-whisper | 1.2.1 | MIT License | Faster Whisper transcription with CTranslate2 |
| filelock | 4.7.0 | MIT | A platform independent file lock. |
| flatbuffers | 26.12.11 | Apache 2.0 | The FlatBuffers serialization format for Python |
| fsspec | 2026.9.0 | BSD-3-Clause | File-system specification |
| h11 | 0.16.0 | MIT License | A pure-Python, bring-your-own-I/O implementation of HTTP/1.1 |
| hf-xet | 1.8.2 | Apache-2.0 | Fast transfer of large files with the Hugging Face Hub. |
| httpcore | 1.0.9 | BSD-3-Clause | A minimal low-level HTTP client. |
| httpcore2 | 2.18.2 | BSD-3-Clause | A minimal low-level HTTP client. |
| httpx | 0.29.0 | BSD-3-Clause | The next generation HTTP client. |
| httpx2 | 2.18.2 | BSD-3-Clause | The next generation HTTP client. |
| huggingface_hub | 2.8.0 | Apache Software License | Client library to download and publish models, datasets and other repos on the huggingface.co hub |
| idna | 3.22 | BSD-3-Clause | Internationalized Domain Names in Applications (IDNA) |
| lxml | 6.2.1 | BSD-3-Clause | Powerful and Pythonic XML processing library combining libxml2/libxslt with the ElementTree API. |
| Mako | 1.4.3 | MIT | A super-fast templating language that borrows the best ideas from the existing templating languages. |
| MarkupSafe | 3.0.4 | BSD-3-Clause | Safely add untrusted strings to HTML/XML markup. |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Fundamental package for array computing in Python |
| omegaconf | 2.4.0 | BSD License | A flexible configuration library |
| onnxruntime | 1.32.0 | MIT License | ONNX Runtime is a runtime accelerator for Machine Learning models |
| opencv-python-headless | 4.14.0.94 | Apache Software License | Wrapper package for OpenCV python bindings. |
| openpyxl | 3.1.5 | MIT License | A Python library to read/write Excel 2010 xlsx/xlsm files |
| opentelemetry-api | 1.46.2 | Apache-2.0 | OpenTelemetry Python API |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | Core utilities for Python packages |
| pillow | 13.0.0 | MIT-CMU | Python Imaging Library (fork) |
| protobuf | 7.37.1 | BSD-3-Clause |  |
| psycopg | 3.3.11 | LGPL-3.0-only | PostgreSQL database adapter for Python |
| psycopg-binary | 3.3.11 | LGPL-3.0-only | PostgreSQL database adapter for Python -- C optimisation distribution |
| pyclipper | 1.4.0 | OSI Approved, MIT License | Cython wrapper for the C++ translation of the Angus Johnson's Clipper library (ver. 6.4.2) |
| pycparser | 3.12 | BSD-3-Clause | C parser in Python |
| pydantic | 2.14.4 | MIT | Data validation using Python type hints |
| pydantic_core | 2.50.5 | MIT | Core functionality for Pydantic validation and serialization |
| pydantic-settings | 2.16.4 | MIT | Settings management using Pydantic |
| PyJWT | 2.15.1 | MIT | JSON Web Token implementation in Python |
| pypdfium2 | 5.16.0 | BSD-3-Clause, Apache-2.0, dependency licenses | Python bindings to PDFium |
| python-docx | 1.2.0 | MIT License | Create, read, and update Microsoft Word .docx files. |
| python-dotenv | 1.2.4 | BSD-3-Clause | Read key-value pairs from a .env file and set them as environment variables |
| python-multipart | 0.0.37 | Apache-2.0 | A streaming multipart parser for Python |
| PyYAML | 6.0.5 | MIT License | YAML parser and emitter for Python |
| RapidFuzz | 4.0.1 | MIT | rapid fuzzy string matching |
| rapidocr | 3.10.1 | Apache-2.0 | Awesome OCR Library |
| reportlab | 5.2.0 | BSD License | The Reportlab Toolkit |
| requests | 2.34.2 | Apache Software License | Python HTTP for Humans. |
| shapely | 2.2.0 | BSD-3-Clause | Manipulation and analysis of geometric objects |
| sherpa_onnx | 2.0.4 | Apache licensed, as found in the LICENSE file |  |
| sherpa-onnx-core | 2.0.4 | Apache-2.0 | Core shared libraries for sherpa-onnx |
| six | 1.17.0 | MIT License | Python 2 and 3 compatibility utilities |
| SQLAlchemy | 2.1.10 | MIT | Database Abstraction Library |
| starlette | 1.11.2 | BSD-3-Clause | The little ASGI library that shines. |
| tokenizers | 0.23.3 | Apache Software License |  |
| tqdm | 4.70.2 | MPL-2.0 AND MIT | Fast, Extensible Progress Meter |
| truststore | 0.10.5 | MIT | Verify certificates using native system trust stores |
| typing_extensions | 4.16.0 | PSF-2.0 | Backported and Experimental Type Hints for Python 3.9+ |
| typing-inspection | 0.4.5 | MIT | Runtime typing introspection tools |
| tzdata | 2026.6 | Apache-2.0 | Time zones, which Windows does not include (Windows only) |
| uharfbuzz | 0.57.0 | Apache License 2.0 | Streamlined Cython bindings for the harfbuzz shaping engine |
| urllib3 | 2.8.1 | MIT | HTTP library with thread-safe connection pooling, file post, and more. |
| uvicorn | 0.58.0 | BSD-3-Clause | The lightning-fast ASGI server. |

<!-- end: python -->

## Android libraries

<!-- begin: android (written by python -m app.reference) -->

| Library | Version | Licence | Where |
|---|---|---|---|
| `androidx.core:core-ktx` | 1.20.0 | Apache-2.0 | in the app |
| `androidx.core:core-splashscreen` | 1.2.0 | Apache-2.0 | in the app |
| `androidx.activity:activity-compose` | 1.13.1 | Apache-2.0 | in the app |
| `androidx.navigation:navigation-compose` | 2.10.2 | Apache-2.0 | in the app |
| `androidx.lifecycle:lifecycle-viewmodel-compose` | 2.11.1 | Apache-2.0 | in the app |
| `androidx.lifecycle:lifecycle-runtime-compose` | 2.11.1 | Apache-2.0 | in the app |
| `androidx.work:work-runtime` | 2.12.0 | Apache-2.0 | in the app |
| `androidx.work:work-testing` | 2.12.0 | Apache-2.0 | tests only |
| `androidx.datastore:datastore-preferences` | 1.3.0 | Apache-2.0 | in the app |
| `androidx.compose:compose-bom` | 2026.12.00 | Apache-2.0 | in the app |
| `androidx.compose.ui:ui` | from Compose BOM 2026.12.00 | Apache-2.0 | in the app |
| `androidx.compose.foundation:foundation` | from Compose BOM 2026.12.00 | Apache-2.0 | in the app |
| `androidx.compose.material3:material3` | from Compose BOM 2026.12.00 | Apache-2.0 | in the app |
| `androidx.compose.ui:ui-test-junit4` | from Compose BOM 2026.12.00 | Apache-2.0 | tests only |
| `androidx.compose.ui:ui-test-manifest` | from Compose BOM 2026.12.00 | Apache-2.0 | tests only |
| `androidx.media3:media3-exoplayer` | 1.11.2 | Apache-2.0 | in the app |
| `androidx.media3:media3-datasource-okhttp` | 1.11.2 | Apache-2.0 | in the app |
| `com.squareup.okhttp3:okhttp` | 5.5.1 | Apache-2.0 | in the app |
| `com.squareup.okhttp3:mockwebserver3` | 5.5.1 | Apache-2.0 | tests only |
| `com.squareup.okhttp3:okhttp-tls` | 5.5.1 | Apache-2.0 | tests only |
| `org.jetbrains.kotlinx:kotlinx-serialization-json` | 1.13.0 | Apache-2.0 | in the app |
| `org.jetbrains.kotlinx:kotlinx-coroutines-android` | 1.11.0 | Apache-2.0 | in the app |
| `org.jetbrains.kotlinx:kotlinx-coroutines-test` | 1.11.0 | Apache-2.0 | tests only |
| `junit:junit` | 4.13.2 | EPL-1.0 | tests only |
| `org.robolectric:robolectric` | 4.18.1 | MIT | tests only |

<!-- end: android -->

## Programs

| Program | Version | Licence | Used for |
|---|---|---|---|
| llama.cpp | b13691 | MIT | Runs the language model |
| PostgreSQL | 16 | PostgreSQL Licence | Database |
| `pixeltable-pgserver` with `fasteners`, `platformdirs`, `psutil` | 0.7.2 | Apache-2.0, MIT, BSD-3-Clause | Brings PostgreSQL to a Windows PC without Docker, and to the tests. Not on a server with containers |
| Microsoft Visual C++ runtime | 14 | Microsoft's terms | The AI parts need it on Windows. It is not included, most PCs have it already |
| Caddy | 2 | Apache-2.0 | HTTPS in the container setup |
| ClamAV | stable | GPL-2.0, a separate program that is only spoken to over the network | Optional virus scanner |
| Python | 3.12 | PSF | Server |

## Fonts and pictures

| What | Source | Licence |
|---|---|---|
| Source Serif Pro, Source Sans Pro | Adobe | SIL Open Font Licence 1.1 |
| Noto Sans Devanagari | Google | SIL Open Font Licence 1.1 |
| App icon, all symbols and the diagrams | Made for this project | Part of this project |

## Only for development and tests

These are never installed on a production server and are not part of the app.

| What | Licence | Used for |
|---|---|---|
| Kokoro-82M voices | Apache-2.0 | Reads the made-up test conversations aloud |
| espeak-ng through `espeakng-loader` | GPL-3.0 | Pronunciation for these test voices |
| pytest, Ruff, pip-audit, Robolectric, JUnit, MockWebServer | MIT, Apache-2.0, EPL-1.0 and others | Tests and checks |

## Known security problems

Checked with `pip-audit` on 25 December 2026 against the exact versions in `backend/requirements.lock`:

| Package | Problem | Does it matter here? | What to do |
|---|---|---|---|
| Pillow 13.0.0 | CVE-2026-137940: a division in the function `ImageMath` can crash the program | No. The product never uses `ImageMath`, and only opens PNG, JPEG and WebP | Update as soon as a fixed version is published; none was available on that day |

The check runs again on GitHub after every change and fails for any new problem.
