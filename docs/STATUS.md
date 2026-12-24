# Build status, 25 December 2026

Not finished. There is no Android app or APK yet, and nothing is deployed.

## Working and checked
- Screenshot reading (19 synthetic images) and WhatsApp export parsing (16/16 cases).
- Knowledge import of the sample catalogue, wearing guide, policies and claims.
- Analysis with rules only, on 23 labelled synthetic conversations: claims 32/32, flags found 21/23, false alarms avoided 55/56, overall score as expected 16/23, questions 32/50, behaviours 97/147. The misses mostly need the language model. The rules were written while looking at these cases, so the figures are optimistic.
- Database schema and migrations; sign-in, sessions and roles (tests/test_auth.py).

## Written, not tested
- Speech recognition, speaker separation, recording checks (services/audio.py, speech.py).
- Pipeline, worker, uploads, conversations, corrections, reviews, claims, risks, follow-ups, customer reports and approval, knowledge approval, most of analytics, administration, evaluation runs, Google Meet import, first-time setup (seed.py).
- PDF reports: the customer summary was rendered once and looked right; the internal report was never rendered.

## Not measured
- The language model with the current prompts. Two full runs were stopped because this PC ran out of memory (7.7 GB, no graphics card).
- Speech accuracy, speaker accuracy, reference comparison, OCR number check.

## Next steps
1. `alembic upgrade head` on the development database (migration 0003 is new), then write API tests for the full path: upload, correct, analyse, review, approve, export.
2. With other programs closed: `python -m app.quality.benchmark --out results.json`, then speech tests. Convert the larger speech model: `python scripts/setup/convert_whisper.py models/src/hinglish-apex models/asr/hinglish-apex`.
3. Held-out test cases (ids hw.., hc..), synthetic audio, demo loader through the API, start/stop and backup scripts.
4. Android app, signed APK, device test.
5. Docker files, remaining documents, presentation, acceptance checklist.

Check before publishing: that Google's Meet Media API is still in developer preview (stated in api/meet.py), and that a Hindi font with a free licence is bundled for PDFs (this PC uses a Windows font, which may not be shipped).
