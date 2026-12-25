# AI model research

The candidates for each task with what their publishers report. Which ones were chosen, and what they achieved in this project's own tests, is in [MODEL_SELECTION.md](MODEL_SELECTION.md).

Publishers choose their own test conditions. Their figures only helped to decide what to test.

## Language models

| Model | Size of the file used | Languages | Multilingual knowledge (MMMLU) | Regional knowledge (INCLUDE) | Following instructions (IFEval) | Licence |
|---|---|---|---|---|---|---|
| Qwen3.5-2B | 1.3 GB | 201 languages and dialects | 56.9 | 55.4 | 61.2 | Apache-2.0 |
| **Qwen3.5-4B** | 2.7 GB | 201 | 76.1 | 71.0 | 89.8 | Apache-2.0 |
| Qwen3.5-9B | not downloaded | 201 | 81.2 | – | – | Apache-2.0 |
| GPT-OSS-20B | not downloaded | – | 69.7 | – | – | not checked |

Source: the cards of [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) and [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B). A dash means that the figure was not found there.

An independent index gives 32 points to the 9B, 27 to the 4B, 16 to the 2B and 9 to the 0.8B model ([Artificial Analysis](https://artificialanalysis.ai/articles/qwen3-5-small-models)). Those runs let the model think before it answers. This product does not, because it reads the probability of the first word and because thinking takes minutes on a processor. The figures are therefore only a rough guide.

Other families were looked at in overviews ([1](https://www.promptquorum.com/local-llms/small-local-llm-models), [2](https://www.ertas.ai/best/best-small-llm-for-local-deployment), [3](https://huggingface.co/blog/daya-shankar/open-source-llm-models-to-run-locally), [4](https://www.layer3labs.io/guides/best-local-llms)) but not tested.

## Programs that run language models

| Program | Strong at | Weak at | Used |
|---|---|---|---|
| llama.cpp | Processors and small graphics cards, compressed model files (GGUF), enforced output form, small | Many simultaneous users | yes |
| vLLM | Many simultaneous users on graphics cards | Needs a graphics card in practice, GGUF only experimental | no |

Sources: [benchmark article](https://markaicode.com/benchmarks/vllm-vs-llamacpp-performance/), [Red Hat](https://developers.redhat.com/articles/2026/06/15/llamacpp-vs-vllm-choosing-right-local-llm-inference-engine). Only excerpts of both were read.

## Speech recognition

Word errors against Hindi written in Latin letters, as reported by the publisher. Lower is better, and more than 100% is possible when a model adds words.

| Model | Common Voice | FLEURS | Indic-Voices | Size used | Licence |
|---|---|---|---|---|---|
| Whisper Base | 106.8 | 104.3 | 110.8 | not downloaded | – |
| Hindi2Hinglish **Swift** | 38.7 | 35.1 | 65.2 | 76 MB | Apache-2.0 |
| Whisper Large V3 | 61.9 | 50.8 | 82.6 | not downloaded | – |
| Hindi2Hinglish Prime | 32.4 | 28.7 | 60.8 | not downloaded | Apache-2.0 |
| Hindi2Hinglish **Apex** | 36.0 | 29.8 | 47.6 | 820 MB | Apache-2.0 |

Sources: the cards of [Apex](https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Apex) and [Swift](https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Swift). Apex was trained with about 700 hours of noisy Indian speech, labelled by a model and corrected by people. It is better than Prime on the noisiest test, which is closest to phone calls, and it is faster.

Not tested: [IndicConformer](https://huggingface.co/NiranjanYadavIN/indicconformer-sherpa-onnx) (several Indian languages, another program), [DKube ASR Hinglish 0.8B](https://huggingface.co/dkubeio/DKube-asr-hinglish-v1-0.8B), [Trelis Hinglish](https://huggingface.co/Trelis/whisper-hinglish-preview), and the services listed in [this overview](https://simplismart.ai/blog/voice-ai-models-indian-languages). Services were ruled out because recordings would leave AstroLaabh.

## Speaker separation

| System | Published error rate (DIHARD 3 / CALLHOME) | Needs | Licence |
|---|---|---|---|
| pyannote 3.1 | 21.4 / 28.5 | PyTorch, sign-in for the download | MIT |
| pyannote community-1 | 20.2 / 26.7 | PyTorch, sign-in for the download | CC-BY-4.0 |
| **pyannote segmentation 3.0 + CAM++ in sherpa-onnx** | none published | nothing further, 35 MB | MIT, Apache-2.0 |

Source for the first two: [community-1 card](https://huggingface.co/pyannote/speaker-diarization-community-1). CALLHOME consists of real phone calls: even the newest pyannote is wrong for about a quarter of the speaking time there. This is why the app marks uncertain speakers and asks a person to confirm them.

The separation alone gave 140 of 2,995 words in the 20-minute sample consultation to the wrong person, mostly short sentences between two long ones. A second step now compares the voice of every whole sentence (CAM++ again) with the voices of the whole recording. On the same transcript 8 words were wrong afterwards, and none of the nine short recordings with several voices on one track got worse. All of these voices are computer-generated.

## Reading screenshots

| Model | Published accuracy per line | Size | Licence |
|---|---|---|---|
| **PP-OCRv5 mobile, English** | 85.25% of 6,530 pictures | 7.9 MB | Apache-2.0 |
| **PP-OCRv5 mobile, Devanagari** | 84.96% of 3,611 pictures | 7.9 MB | Apache-2.0 |

Source: [PaddleOCR documentation](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.en.md). The generation before reached about 17% for Devanagari, so older comparisons no longer say much.

## Search by meaning

[multilingual-e5-small](https://huggingface.co/Xenova/multilingual-e5-small) (118 MB, MIT) covers Hindi and English and runs on a processor. Larger models need several times the memory. For a library of some hundreds of passages, with word search beside it, the small one was enough: the tests in this project look for approved passages with Hinglish questions.

## Which models were left out, and why

| Left out | Reason |
|---|---|
| Commercial AI services | Excluded by the brief: customer conversations stay on AstroLaabh's server |
| Models above about 5 GB | Would need a graphics card or more than 16 GB of memory. A sensible next step once there is a graphics card |
| Models without a clear licence | Cannot be used commercially with a good conscience |
| One model for everything | Special models are smaller, faster and better for text in pictures, speech and voices |
