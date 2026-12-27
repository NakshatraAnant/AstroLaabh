# Research report

What was looked at before and during development, what was found, and what followed from it. Research date: December 2026. Figures from publishers are marked as such. Figures measured in this project are in [TESTING_REPORT.md](TESTING_REPORT.md).

## In short

| Question | Answer |
|---|---|
| Can the AI run without a commercial AI service? | Yes. All models fit on one ordinary server with 16 GB of memory and no graphics card. |
| Is a small language model good enough to judge conversations? | Not if it is asked for a score. Yes, within limits, if it answers short questions and rules, references and arithmetic do the rest. |
| Is standard speech recognition good enough for Hindi mixed with English? | No. A model trained on Indian speech made far fewer mistakes. |
| Can Google Meet be recorded live by an outside program? | No longer worth building. Google is closing the interface for it in January 2027. Finished recordings and transcripts can be fetched officially. |
| Can WhatsApp chats arrive automatically? | Yes, officially, and staff can keep their app. This is proposed, not built. |

## 1. Android app

Google recommends at least a UI layer and a data layer, Jetpack Compose for screens, and an extra domain layer only for large apps ([recommendations](https://developer.android.com/topic/architecture/recommendations)). The app follows this: one activity, Compose, a data layer with one server connection, and no domain layer, because all business rules are on the server. Long uploads use WorkManager, which continues after interruptions and restarts.

Newer apps that target Android 17 need a permission of their own for connections in the local network ([documentation](https://developer.android.com/privacy-and-security/local-network-permission)). The app therefore targets Android 16, so that a test server in the office network can be reached without a further question.

## 2. Language models

Requirements: open weights, a licence that allows commercial use, Hindi and English, and a size that fits a server without a graphics card.

The Qwen3.5 family (0.8B, 2B, 4B and 9B, released in March 2026 under Apache-2.0) covers all four. The published results of the 4B model on multilingual knowledge are above those of a much larger open model ([model card](https://huggingface.co/Qwen/Qwen3.5-4B)). Details and figures are in [AI_MODEL_RESEARCH.md](AI_MODEL_RESEARCH.md).

No published test was found that measures Hindi written in Latin letters, which is what WhatsApp chats mostly contain. That is why the project has labelled conversations of its own, most of them in this mixture.

## 3. Can a language model be a judge?

Recent papers are sceptical:

- Judges change their verdict in identical repetitions, and swapping the order of two answers reverses most verdicts on difficult tasks. Scoring against a written rubric is more trustworthy than comparing two answers ([ACL Anthology, 2026](https://aclanthology.org/2026.aacl-long.207/)).
- Verdicts often do not follow from the judge's own criteria. For one model more than 90% of the variation could not be explained by the rubric it was given ([arXiv 2509.20293](https://arxiv.org/abs/2509.20293)).
- The choice of model and wording changes results more than usual error bars show ([arXiv 2604.11581](https://arxiv.org/abs/2604.11581)).

What the project does about it:

| Problem | Countermeasure |
|---|---|
| A free score cannot be explained | The model never gives a score. It answers questions such as “Did the reply answer this question?” |
| The order of options matters | Questions about customer questions are asked twice, in other words and in the opposite order |
| Certainty is invented in the text | The probability of each allowed answer is read from the model itself |
| Verdicts vary | Fixed rules decide whatever wording can decide. Limits are set by measurement |
| The author tunes until it looks good | Two blind measurements with conversations that were not used for tuning |

Asking small questions does not make a model reliable by itself. The remaining errors are measured and published, and people can correct every result.

## 4. Speech recognition

Whisper models are the usual open choice. On Hindi with English words, the standard models are weak. Two models by Oriserve were trained for Indian speech and write it the way people type it, in Latin letters. The publisher reports 36.0% word errors for the larger one (“Apex”) against 61.9% for Whisper Large V3 on the same Hindi test ([model card](https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Apex)).

The project's own test with eight made-up recordings agreed on the direction: whisper-small made about twice as many mistakes as Apex. Other candidates such as [IndicConformer](https://huggingface.co/NiranjanYadavIN/indicconformer-sherpa-onnx), [DKube ASR Hinglish](https://huggingface.co/dkubeio/DKube-asr-hinglish-v1-0.8B) and [Trelis Hinglish](https://huggingface.co/Trelis/whisper-hinglish-preview) were not tested. No independent comparison of them was found.

## 5. Who is speaking

pyannote is the best-known open system. Its newest package needs PyTorch and a signed-in download ([model card](https://huggingface.co/pyannote/speaker-diarization-community-1)). The project uses its freely available segmentation model together with a voice model (CAM++) through sherpa-onnx, which runs without PyTorch. The number of people is asked on upload, because in the tests this mattered most: told the number, the system found the right count in all eight recordings, otherwise in five of eight.

## 6. Reading screenshots

PP-OCRv5 has small models for English and for Devanagari that run on a processor within seconds. The publisher reports an accuracy of about 85% per line on its own test pictures ([documentation](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.en.md)). Chat screenshots contain clean computer type, and the project's own tests gave far better results. RapidOCR runs the same models with ONNX Runtime, so the large PaddlePaddle framework is not needed. Tesseract was not chosen because it expects printed pages and would need a separate step for coloured bubbles. This was a judgement, not a measurement.

No reading program knows who wrote a bubble. That part was built for this project: bubbles, sides, times and day separators are found by colour and position.

## 7. Finding approved references

The approved material is small: some hundreds or thousands of passages. For this size an exact comparison in memory is fast, and a separate vector database would only add another system to look after. Search combines words (after bringing Hinglish spellings to one form) with meaning (multilingual-e5-small). If the library grows beyond some ten thousand passages, `pgvector` in the existing database is the next step.

Prices, fingers, metals, days and origins are not searched but stored as facts and compared exactly.

## 8. Measuring quality

- Labelled conversations with expected questions, claims, behaviours, flags and score ranges, and harmless neighbours that must not raise a flag.
- Three sets: a development set, and two blind sets that were run only after rules and limits had been fixed.
- Every message of a conversation is checked, so false alarms are counted and not only hits.
- Tests start by themselves when a model, prompt, rubric, rule or approved reference changes.

## 9. Files from outside

Chats, pictures and documents come from people nobody knows. They are recognised by content and not by name, limited in size and in the number of pixels, and read only by the few formats that are needed. Speech runs in a process of its own. Office files that unpack to an unusual size are refused. An optional virus scanner (ClamAV) checks uploads. Details: [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md).

## 10. Background work

A queue inside PostgreSQL (`SKIP LOCKED`) is enough for small teams, roughly below 100 jobs per second ([comparison](https://markaicode.com/vs/celery-vs-postgres/)). Very busy systems see hidden costs ([Microsoft](https://techcommunity.microsoft.com/blog/adforpostgresql/potential-consequences-of-using-postgres-as-a-job-queue/4514332)). AstroLaabh will have some hundreds of jobs per day, so no extra message system was added.

## 11. Servers and graphics cards in India

E2E Networks publishes prices per hour: an NVIDIA T4 for ₹30 and an L4 for ₹49, before 18% GST ([price list](https://www.e2enetworks.com/pricing.md), 24 December 2026). A pilot does not need a graphics card. The calculation is in [COST_ESTIMATION.md](COST_ESTIMATION.md).

## 12. Google Meet

- The interface for live audio and video (Meet Media API) will be switched off on 15 January 2027 ([release notes](https://developers.google.com/workspace/meet/release-notes)). It was therefore not used.
- The Meet REST API is not affected. After a meeting, and with the host's permission, it gives the list of participants, recordings and transcripts with names and times ([guide](https://developers.google.com/meet/api/guides/artifacts)). The server has an import for this. It was tested against a copy of the interface, not against Google, because that needs a Google Workspace account of AstroLaabh.
- Bots of other companies join a meeting as a participant and record it, also without a paid Google account ([example](https://www.recall.ai/product/meeting-bot-api/google-meet), [overview, November 2026](https://www.forasoft.com/blog/article/meeting-bot-api-architecture)). They were not used, because the consultation would go to another company.
- Without an account, a downloaded recording or transcript can be uploaded.

## 13. WhatsApp

A business can connect the number it uses in the WhatsApp Business app to the official platform and go on using the app ([Meta's documentation](https://developers.facebook.com/docs/whatsapp/embedded-signup/custom-flows/onboarding-business-app-users/)). New messages then arrive on the server by themselves. The proposal and its conditions are in [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md#live-whatsapp-messages-how-it-could-be-added-later). Reading WhatsApp Web with a program was ruled out, because it breaks WhatsApp's terms.

## 14. Data protection

India's Digital Personal Data Protection Rules were published in November 2025. Most duties apply 18 months later, around May 2027 ([overview](https://www.india-briefing.com/news/dpdp-rules-2025-india-data-protection-law-compliance-40769.html), [key points](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/)). The product supports consent for recordings, limited storage, deletion and an access history. A lawyer should check the notice to customers and the storage time before real data is used.

## What was not found

- An independent test of small language models on Hinglish chats.
- A comparison of Hinglish speech models by somebody other than their publishers.
- Published accuracy figures for speaker separation with sherpa-onnx on phone calls.
