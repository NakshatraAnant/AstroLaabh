# Model selection

Which AI models the product uses, and why. The candidates and their publishers' figures are in [AI_MODEL_RESEARCH.md](AI_MODEL_RESEARCH.md). All figures below were measured in this project with made-up material, and are explained in [TESTING_REPORT.md](TESTING_REPORT.md).

## The choice

| Task | Server with 12 GB of memory or more | Smaller computer |
|---|---|---|
| Understanding conversations | **Qwen3.5-4B** | Qwen3.5-2B |
| Speech to text | **Whisper-Hindi2Hinglish Apex** | Whisper-Hindi2Hinglish Swift |
| Who spoke when | **pyannote segmentation 3.0 + CAM++** | the same |
| Reading screenshots | **PP-OCRv5 mobile, English and Devanagari** | the same |
| Search by meaning | **multilingual-e5-small** | the same |

Several small special models are used instead of one large one. Each can be replaced alone, and only one needs memory at a time.

## Comparison

### Understanding conversations

19 conversations that nobody had used for tuning, measured with version `6dc0632`. Counted is the agreement with labels that the author of the conversations wrote, not with the judgement of a person. GitHub computers with 4 processors and no graphics card.

| Criterion | Fixed rules only | Qwen3.5-2B | **Qwen3.5-4B** |
|---|---|---|---|
| Customer questions judged correctly (43) | 17 | 34 | **35** |
| Behaviours judged as expected (84) | 37 | 57 | **72** |
| Expected flags found (17) | 8 | 12 | **16** |
| Risky messages found (16) | 3 | 8 | **12** |
| Harmless messages left alone (156) | 155 | 154 | **154** |
| Overall score in the expected range (15) | 7 | 8 | **12** |
| Comparing statements with approved text (12) | not possible | 8 | **12** |
| Hindi, English, Hinglish | wording lists | all three | all three |
| Structured answers | – | enforced by a grammar | enforced by a grammar |
| Time per conversation, middle / longest (delivered version, 55 conversations) | below 1 s | 20 / 34 s | 51 / 192 s |
| Size of the model | – | 1.3 GB | 2.7 GB |
| Licence | – | Apache-2.0 | Apache-2.0 |

**Decision.** The 4B model finds clearly more and is still fast enough without a graphics card. The 2B model stays as a choice for small computers. It is not allowed to compare statements with references, because it answers “supports” to nearly everything. Without any model the product still works, but it finds less than half of the flags, and every report says that only fixed rules were used.

Not chosen: the 9B model would need about twice the memory and time on a processor. With a graphics card it is the first candidate to test.

### Speech to text

Made-up recordings with computer voices, in Hinglish, Hindi and English. Measured on GitHub computers with 4 processors and no graphics card. The first three rows are the first measurement of six short, difficult recordings (noise, telephone sound, three voices) that nobody had used before. The faults they showed were then repaired, so the later rows are no longer blind. The long consultation was recorded after that and measured once.

| Criterion | whisper-small | Swift | **Apex** |
|---|---|---|---|
| **Six unseen recordings, first measurement:** wrong words | 60.4% | 26.7% | **20.4%** |
| Wrong words, when different spellings of the same word count as right | 36.2% | 19.1% | **12.7%** |
| Important details kept: stones, weights, days, prices (40) | 60% | 70% | **85%** |
| **The same six after the repairs:** wrong words | 54.1% | 19.2% | **15.1%** |
| Different spellings count as right | 29.0% | 11.4% | **7.2%** |
| Important details kept (40) | 70% | 90% | **90%** |
| Clear passages wrongly marked as unclear | 1.8% | 1.8% | **0%** |
| **One unseen consultation of 20.5 minutes:** wrong words | not tested | 10.1% | **6.6%** |
| Different spellings count as right | not tested | 6.5% | **3.5%** |
| Important details kept (46) | not tested | 89% | **98%** |
| Unclear passages found | 100% | 100% | 100% |
| Time compared with the length, short recordings | 0.28× | **0.10×** | 0.76× |
| Time compared with the length, 20 and 59 minutes | not tested | **0.08× and 0.11×** | 0.30× and 0.63× |
| Memory at the peak | 1.2 GB | **0.5 to 1.3 GB** | 1.4 to 2.1 GB |
| Licence | MIT | Apache-2.0 | Apache-2.0 |

**Decision.** Apex on a server, because lost weights and mantras are expensive mistakes. Swift on small computers. Both can be picked for a single upload.

### Who spoke when

| Criterion | pyannote segmentation 3.0 + CAM++ with sherpa-onnx | pyannote community-1 |
|---|---|---|
| Words given to the right speaker, six unseen recordings | 95.5% when the number of speakers was given, 89.5% when not | not tested |
| Words given to the right speaker, consultation of 20.5 minutes | 96.3% | not tested |
| Right number of speakers, six unseen recordings | 5 of 6 when given, 4 of 6 when not | not tested |
| Published error on phone calls | none | 26.7% |
| Needs | 35 MB | PyTorch and a signed-in download |
| Deployment | same runtime as the other models | PyTorch as an extra framework |

**Decision.** The small combination. The number of speakers is asked on upload, and a person is asked to confirm who is who. Real calls with people talking at the same time will be harder than the test recordings.

### Reading screenshots

| Criterion | PP-OCRv5 mobile |
|---|---|
| Wrong characters, 16 pictures used in development | 0.95% |
| Wrong characters, 6 unseen pictures | 0.2% |
| Messages found in readable unseen pictures | 20 of 20 |
| Side (who wrote it) and time | 20 of 20 |
| Pictures too blurred to read | refused, not guessed |
| Time per picture | about 1 s on 4 processors, 3 to 5 s on the development PC |

**Decision.** It is accurate on screenshots, small, and reads Devanagari. The pictures were drawn by a program that imitates WhatsApp. Photos of a screen or unusual colour themes will be harder.

## When to choose again

| Event | What to test |
|---|---|
| A server with a graphics card | Qwen3.5-9B, Apex without compression |
| Fifty or more reviewed real conversations | All models again, with these conversations |
| Customers who write or speak other Indian languages | Speech and OCR models for those languages |

A new model is only used after the quality tests: `python -m app.quality.benchmark` for understanding, `speech_eval` for recordings and `screen_eval` for pictures. The commands and earlier results are in [TESTING_REPORT.md](TESTING_REPORT.md).
