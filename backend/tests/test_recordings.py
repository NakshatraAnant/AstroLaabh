"""Recordings: the formats the app offers, clear answers for files that cannot be used, and the clean-up of transcripts."""
from __future__ import annotations

import json
import os
import random
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from app.core.config import get_settings
from app.domain import spelling
from app.services import audio, files, isolated, speech
from app.services.extraction import ExtractionError
from app.services.speech import Word

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "datasets" / "tools"))


# ---------------------------------------------------------------- files

def tone(seconds: float, channels: int = 1, other: float = 330.0) -> np.ndarray:
    """A sound that is not speech, at 24 kHz. With two channels each side is different."""
    t = np.arange(int(seconds * 24_000)) / 24_000
    left = 0.3 * np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 1.5 * t) > 0)
    return np.stack([left, 0.3 * np.sin(2 * np.pi * other * t) * (np.sin(2 * np.pi * 1.5 * t) <= 0)], 1) if channels == 2 else left[:, None]


def amr(seconds: float) -> bytes:
    """A phone recording in the AMR format, which has no free encoder here: valid frames with random content."""
    rng = random.Random(1)
    return b"#!AMR\n" + b"".join(bytes([0x3C]) + rng.randbytes(31) for _ in range(int(seconds * 50)))


def opened(path: Path, tmp_path: Path, limit: int = 60) -> audio.Audio:
    return audio.open_recording(path, max_seconds=limit, temp_dir=tmp_path / "tmp")


@pytest.mark.parametrize("kind", sorted(f.strip(".") for f in files.RECORDING_FORMATS))
def test_every_offered_format_can_be_opened(kind, tmp_path):
    from build_audio import CODECS, VIDEO, encode

    path = tmp_path / f"test.{kind}"
    if kind == "amr":
        path.write_bytes(amr(2))
    else:
        if kind == "3gp":
            CODECS.setdefault("3gp", CODECS["mp4"])
            VIDEO.setdefault("3gp", VIDEO["mp4"])
        encode(path, tone(2), kind)
    with opened(path, tmp_path) as found:
        assert 1.8 < found.seconds < 2.4 and found.quality["seconds"] > 1.8
        assert found.has_video == (kind in VIDEO)
        assert np.abs(found.samples()).max() > 0.02
        kept = found.path
    assert not kept.exists(), "the temporary copy is deleted"
    known = files.sniff(path.read_bytes()[:4096], path.name)
    assert known.kind in ("audio", "video") and known.suffix.strip(".") in ({"ogg", "opus"} if kind in ("ogg", "opus") else {kind})


def test_two_sides_of_a_call_stay_separate(tmp_path):
    from build_audio import encode

    encode(tmp_path / "call.wav", tone(2, channels=2), "wav")
    with opened(tmp_path / "call.wav", tmp_path) as found:
        assert found.channels == 2 and found.separate_channels
    both = np.repeat(tone(2), 2, axis=1)
    encode(tmp_path / "same.wav", both, "wav")
    with opened(tmp_path / "same.wav", tmp_path) as found:
        assert found.channels == 2 and not found.separate_channels


def refused(path: Path, tmp_path: Path, limit: int = 60) -> str:
    with pytest.raises(ExtractionError) as e:
        opened(path, tmp_path, limit).close()
    assert not list((tmp_path / "tmp").glob("*")) if (tmp_path / "tmp").exists() else True
    return e.value.code


def test_unusable_files_get_a_clear_answer(tmp_path):
    import av
    from build_audio import encode

    (tmp_path / "noise.mp3").write_bytes(random.Random(2).randbytes(5000))
    assert refused(tmp_path / "noise.mp3", tmp_path) == "unsupported_recording"
    (tmp_path / "text.wav").write_text("This is not a recording")
    assert refused(tmp_path / "text.wav", tmp_path) == "unsupported_recording"
    encode(tmp_path / "short.wav", tone(0.3), "wav")
    assert refused(tmp_path / "short.wav", tmp_path) == "too_short"
    encode(tmp_path / "long.mp3", tone(8), "mp3")
    assert refused(tmp_path / "long.mp3", tmp_path, limit=4) == "too_long"
    with av.open(str(tmp_path / "silent-film.mp4"), "w") as container:
        picture = container.add_stream("mpeg4", rate=2)
        picture.width, picture.height, picture.pix_fmt = 64, 64, "yuv420p"
        for _ in range(4):
            container.mux(picture.encode(av.VideoFrame.from_ndarray(np.zeros((64, 64, 3), dtype=np.uint8), format="rgb24")))
        container.mux(picture.encode(None))
    assert refused(tmp_path / "silent-film.mp4", tmp_path) == "no_audio"


def test_a_playlist_cannot_make_the_server_read_other_files(tmp_path):
    secret = tmp_path / "secret.wav"
    from build_audio import encode

    encode(secret, tone(1), "wav")
    (tmp_path / "list.mp3").write_text(f"#EXTM3U\n#EXTINF:1,\n{secret.as_uri()}\n")
    assert refused(tmp_path / "list.mp3", tmp_path) == "unsupported_recording"
    (tmp_path / "concat.mp3").write_text(f"ffconcat version 1.0\nfile '{secret.as_posix()}'\n")
    assert refused(tmp_path / "concat.mp3", tmp_path) == "unsupported_recording"


def test_silence_is_reported_and_not_filled_with_words(tmp_path):
    if not speech.available():
        pytest.skip("no speech model is installed")
    from build_audio import encode

    encode(tmp_path / "silence.wav", np.random.default_rng(3).normal(0, 0.0004, (24_000 * 3, 1)), "wav")
    with opened(tmp_path / "silence.wav", tmp_path) as found, pytest.raises(ExtractionError) as e:
        speech.transcribe(found)
    assert e.value.code == "no_speech"


# ---------------------------------------------------------------- wording of the transcript

@pytest.mark.parametrize(("heard", "expected"), [
    ("Mujhe pukharaaj chaahie", "Mujhe pukhraj chahiye"), ("Aap bataaie, main bhej doonga", "Aap bataiye, main bhej doonga"), ("Kripaya link bhej dijie", "Kripaya link bhej dijiye"), ("Nilam silva mein pahaniye", "Neelam silver mein peheniye"),
    ("Yeh shrilanka ka hai", "Yeh Sri Lanka ka hai"), ("Welcome to astro lab", "Welcome to AstroLaabh"), ("Kal ho jaega", "Kal ho jayega"),
    ("Main do haphte baad phone karoonga", "Main do hafte baad phone karoonga"), ("sirph ek yellow saphar", "sirf ek yellow sapphire"),
    ("Donate chana dao on Thursday", "Donate chana dal on Thursday"), ("Masoor ki doll daan karein", "Masoor ki dal daan karein"),
])
def test_known_words_get_the_usual_spelling(heard, expected):
    assert spelling.usual(heard) == expected


@pytest.mark.parametrize("text", ["I like this movie and a cookie", "Marie will lie down", "Please call me at 5 pm", "The lab report is ready", "Pukhraj 5.25 ratti, price 21,000", "Gaay ko chana do", "Thursday ko chana daan karein", "A doll for my daughter"])
def test_other_words_stay_as_they_are(text):
    assert spelling.usual(text) == text


def test_a_repaired_weight_is_marked_for_checking():
    assert spelling.weights("5.25 vetti ka pukhraj") == ("5.25 ratti ka pukhraj", True)
    assert spelling.weights("Rakti Devi ne 5 baje call kiya") == ("Rakti Devi ne 5 baje call kiya", False)
    assert spelling.weights("5.25 ratti ka pukhraj") == ("5.25 ratti ka pukhraj", False)


@pytest.mark.parametrize(("heard", "weight"), [
    ("Take 5.25 reddi. Wear it in a gold ring.", "Take 5.25 ratti. Wear it in a gold ring."), ("We have a 5.25 wetty emerald.", "We have a 5.25 ratti emerald."), ("It was size 16 with 8 dutty coral.", "It was size 16 with 8 ratti coral."),
    ("Paanch rahti ka taambe ki angoothi.", "Paanch ratti ka taambe ki angoothi."), ("saat rati ka moti", "saat ratti ka moti"),
    ("Take 5.25 ruphti. Wear it in a gold ring.", "Take 5.25 ratti. Wear it in a gold ring."), ("A 5.25 bretti pukhraj", "A 5.25 ratti pukhraj"), ("7.5 vetty neelam", "7.5 ratti neelam"),
])
def test_a_misheard_weight_unit_is_repaired_and_marked(heard, weight):
    assert spelling.weights(heard) == (weight, True)


@pytest.mark.parametrize("heard", ["Meri behen mere saat rahti hai.", "Flat 5 Reddy Nagar", "Gaay ko 5 roti khilaiye.", "Paanch roti daan kijiye.", "Kal 5 vyakti aaye the.", "Subah 2 vati lijiye.", "I have 5 ready pieces.", "It takes 5 duty hours.", "In 8 weeks it is ready.", "5 witty people", "We charge at a rate of 5 rupees.", "Take 5.5 daily.", "Yeh 7.5 wali ring hai.", "It is 5.25 really.", "At 5.25 ruby prices rise.", "Haldi 2.5 vati lijiye.", "It costs 5.25 rupees more."])
def test_other_words_after_a_number_stay(heard):
    assert spelling.weights(heard) == (heard, False)


def test_names_of_stones_are_only_repaired_from_words_that_do_not_exist():
    assert spelling.usual("I brought a yellow saffer from zambiya.") == "I brought a yellow sapphire from Zambia."
    assert spelling.usual("Apply a yellow saffron tilak.") == "Apply a yellow saffron tilak."  # a real word is never turned into a gemstone


def words(*items: tuple[str, float, float, float]) -> list[Word]:
    return [Word(f" {t}", a, b, p) for t, a, b, p in items]


def test_words_without_sound_are_left_out():
    levels = np.full(50 * 10, -60.0, dtype=np.float32)
    levels[50:250] = -20  # someone speaks from 1 s to 5 s
    levels[250:262] = -32  # the voice fades
    said = words(("Aap", 1.0, 1.4, 0.9), ("ka", 1.5, 1.7, 0.9), ("order", 1.8, 2.4, 0.95), ("nikal", 3.0, 3.6, 0.9), ("gaya", 3.7, 4.2, 0.9), ("hai", 4.4, 4.9, 0.9))
    made_up = words(("Haan.", 5.05, 5.2, 0.3), ("Music", 7.0, 7.4, 0.5))
    assert speech.invented(said + made_up, levels, [(0.8, 5.2)]) == {6, 7}
    assert speech.invented(said, levels, [(0.8, 5.2)]) == set()
    certain = words(("ji", 5.05, 5.2, 0.9))  # a quiet last word that was clearly heard stays
    assert speech.invented(said + certain, levels, [(0.8, 5.2)]) == set()


def test_long_speech_is_cut_in_pauses():
    levels = np.full(50 * 100, -20.0, dtype=np.float32)
    levels[1000:1010] = -60  # a breath at 20 s in the middle of a long monologue
    found = speech.parts([(0.0, 40.0), (41.0, 46.0), (47.0, 70.0), (80.0, 81.0)], levels)
    assert all(sum(b - a for a, b in part) <= speech.PART for part in found)
    assert 20.0 <= found[0][0][1] <= 20.2, "the cut is where the speaker breathes"
    assert found[0][0][0] == 0.0 and found[-1][-1] == (80.0, 81.0)
    assert [x for part in found for x in part][1][0] == found[0][0][1], "nothing is lost at the cut"
    first, second = speech._halves([(0.0, 4.0), (5.0, 9.0), (10.0, 18.0)], levels)
    assert first == [(0.0, 4.0), (5.0, 9.0)] and second == [(10.0, 18.0)]
    assert speech._halves([(0.0, 5.0)], levels) == []


def test_the_first_word_after_a_pause_is_kept():
    """Pauses are left out before the model listens, and it places the first word after a joint a little too early."""
    levels = np.full(50 * 10, -20.0, dtype=np.float32)
    levels[int(2.75 * 50):int(3.2 * 50)] = -70  # the silent end of the first sentence, up to the joint at 3.18 s
    begins = [0.0, 3.18, 5.09]
    assert speech._stretch_of(3.04, 3.48, begins, levels) == 1, "it can be heard after the joint"
    assert speech._stretch_of(2.30, 3.25, begins, levels) == 0, "it can be heard before the joint"
    assert speech._stretch_of(0.10, 0.40, begins, levels) == 0 and speech._stretch_of(5.09, 5.30, begins, levels) == 2
    assert speech._stretch_of(3.18, 3.18, begins, levels) == 1, "a word without a length"


def test_quiet_voices_on_phone_lines_are_found():
    labels = json.loads((ROOT / "datasets" / "audio" / "au03.json").read_text("utf-8"))
    with audio.open_recording(ROOT / "datasets" / "audio" / labels["file"], max_seconds=600, temp_dir=get_settings().temp_dir) as recording:
        found = [r for c in ([0, 1] if recording.separate_channels else [None]) for r in speech.speech_regions(recording.samples(c))]
    for line in labels["lines"]:
        heard = sum(max(0.0, min(b, line["end"]) - max(a, line["start"])) for a, b in found)
        assert heard > 0.7 * (line["end"] - line["start"]), line["text"]


def test_the_other_side_of_a_call_is_not_written_twice():
    agent, customer = np.full(500, -70.0, dtype=np.float32), np.full(500, -70.0, dtype=np.float32)
    agent[50:150], customer[50:150] = -20, -45  # the agent speaks and is faintly heard on the customer's channel
    agent[200:300], customer[200:300] = -46, -22  # the other way round
    agent[350:400], customer[350:400] = -21, -23  # both at once
    said = [(1.0, 3.0), (4.0, 6.0), (7.0, 8.0)]
    assert speech.own_voice(said, agent, customer, -20, -22) == [(1.0, 3.0), (7.0, 8.0)]
    assert speech.own_voice(said, customer, agent, -22, -20) == [(4.0, 6.0), (7.0, 8.0)]


def test_both_sides_keep_their_sentences_when_they_talk_at_once():
    agent = words(("Your", 1.0, 1.2, 0.9), ("ring", 1.3, 1.6, 0.9), ("is", 1.7, 1.8, 0.9), ("ready.", 1.9, 2.4, 0.9))
    customer = words(("Haan", 1.5, 1.7, 0.9), ("ji.", 1.8, 2.0, 0.9))
    for w in agent + customer:
        w.channel = w.speaker = 0 if w in agent else 1
        w.speaker_share = 0.95
    found = speech._build(sorted(agent + customer, key=lambda w: w.start), [(5.0, 7.0, 1), (8.0, 9.5, None)], None).items
    assert [(i.speaker, i.text) for i in found] == [("Speaker 1", "Your ring is ready."), ("Speaker 2", "Haan ji."), ("Speaker 2", speech.UNCLEAR), (None, speech.UNCLEAR)]
    assert found[2].flags == ["unclear"] and found[3].flags == ["unclear", "speaker_unknown"]


# ---------------------------------------------------------------- who says a sentence

def talk(*said: tuple[str, float, float, str]) -> tuple[list[Word], speech.Voice, str]:
    """Sentences with start, end and the person who really speaks. Every person sounds like one direction in space."""
    sound = {"A": np.array([1.0, 0.0, 0.0]), "C": np.array([0.4, 0.92, 0.0]), "B": np.array([0.3, 0.1, 0.95])}
    words, true = [], ""
    for text, start, end, who in said:
        parts = text.split()
        for i, w in enumerate(parts):
            words.append(Word(w, start + (end - start) * i / len(parts), start + (end - start) * (i + 1) / len(parts), 0.9, speaker=0, speaker_share=1.0))
            true += who

    def voice(start: float, end: float) -> np.ndarray:
        heard = sum(max(0.0, min(end, w.end) - max(start, w.start)) * sound[who] for w, who in zip(words, true, strict=True))
        return heard / np.linalg.norm(heard)

    return words, voice, true


def given(words: list[Word]) -> str:
    return "".join("-" if w.speaker is None else "ACB"[w.speaker] for w in words)


LONG_TALK = (("Your chart shows a strong Venus in the seventh house.", 0, 4, "A"), ("And what does that mean for my marriage this year?", 5, 9, "C"), ("It means that the talks will move forward from March on.", 10, 15, "A"))


def test_a_short_sentence_between_long_ones_gets_its_own_speaker():
    words, voice, true = talk(*LONG_TALK, ("I am so relieved.", 15.4, 16.6, "C"), ("Please keep the ring on the little finger of the right hand.", 17, 21, "A"))
    for w, who in zip(words, true, strict=True):
        w.speaker = "AC".index(who)
    late = [i for i, w in enumerate(words) if 15.4 <= w.start < 16.6]
    for i in (*late, 0, 1):  # the separation missed the short sentence and noticed the first speaker two words late
        words[i].speaker = 1 - words[i].speaker
    assert given(words) != true
    assert speech.by_sentence(words, voice, 2) is False
    assert given(words) == true
    assert all(w.speaker_share >= 0.6 for w in words)


def test_two_people_without_a_pause_between_them_stay_apart():
    words, voice, true = talk(*LONG_TALK, ("so it will take until the end of March", 16, 19, "A"), ("but what do I tell my parents until then?", 19.05, 22, "C"))
    for w, who in zip(words, true, strict=True):
        w.speaker = "AC".index(who)
    speech.by_sentence(words, voice, 2)
    assert given(words) == true


def test_voices_that_were_mixed_up_are_sorted_anew():
    words, voice, true = talk(*LONG_TALK, ("I will tell my mother about it tonight.", 16, 19, "C"), ("Please also ask her for the exact time of birth.", 20, 24, "A"))
    for w in words:  # everything before the tenth second is one speaker, everything after it the other one
        w.speaker = int(w.start >= 10)
    speech.by_sentence(words, voice)
    assert given(words) in (true, true.translate(str.maketrans("AC", "CA")))
    # a third person who was not found is found when the user says that three people speak
    words, voice, true = talk(*LONG_TALK, ("We both came because of the new house.", 16, 19, "B"), ("When should we move in, before or after Diwali?", 20, 24, "B"), ("After Diwali, in the first week of the new month.", 25, 29, "A"), ("Then I will call the owner tomorrow morning.", 30, 33, "C"))
    for w, who in zip(words, true, strict=True):
        w.speaker = "AC".index(who.replace("B", "C"))
    assert speech.by_sentence(words, voice, 3) is True
    assert len({w.speaker for w in words}) == 3
    assert len({(w.speaker, who) for w, who in zip(words, true, strict=True)}) == 3


def test_one_person_is_never_cut_in_two():
    words, voice, _ = talk(*((text, start, end, "A") for text, start, end, _ in LONG_TALK), ("Thank you for listening to this message.", 16, 19, "A"))
    speech.by_sentence(words, voice, 2)
    assert {w.speaker for w in words} == {0}


def test_a_word_too_short_to_compare_keeps_its_speaker():
    words, voice, _ = talk(*LONG_TALK, ("Ji.", 15.5, 15.8, "C"))
    for w in words:
        w.speaker = int(5 <= w.start < 10 or w.start > 15.2)
    speech.by_sentence(words, voice, 2)
    assert words[-1].speaker == 1


def test_only_the_letters_that_the_model_writes_are_allowed():
    pieces = {"Ġmoti": 1, "5": 2, ".": 3, "<|en|>": 4, "Ġв": 5, "vá»ģ": 6, "à¤": 7, "'s": 8}
    assert speech._foreign(pieces) == [5, 6, 7]


# ---------------------------------------------------------------- a process of its own

def test_heavy_work_runs_in_its_own_process():
    seen = []
    result = isolated.run("tests.isolated_targets:add", 2, 3, extra=4, progress=lambda p, s: seen.append((p, s)))
    assert result["sum"] == 9 and result["pid"] != os.getpid() and (40, "Adding") in seen


def test_problems_come_back_in_words():
    nothing = lambda p, s: None  # noqa: E731
    with pytest.raises(ExtractionError) as e:
        isolated.run("tests.isolated_targets:refuse", progress=nothing)
    assert e.value.code == "too_short"
    with pytest.raises(RuntimeError, match="ZeroDivisionError"):
        isolated.run("tests.isolated_targets:fail", progress=nothing)
    with pytest.raises(ExtractionError) as e:
        isolated.run("tests.isolated_targets:crash", progress=nothing)
    assert e.value.code == "processing_stopped"


def test_cancelling_stops_the_process(tmp_path):
    class Cancelled(Exception):
        pass

    def progress(percent, stage):
        if stage == "Waiting":
            raise Cancelled()

    started = time.monotonic()
    with pytest.raises(Cancelled):
        isolated.run("tests.isolated_targets:wait", tmp_path, progress=progress)
    assert time.monotonic() - started < 30 and not (tmp_path / "finished").exists()


def test_a_stuck_process_is_stopped(tmp_path):
    with pytest.raises(ExtractionError) as e:
        isolated.run("tests.isolated_targets:wait", tmp_path, progress=lambda p, s: None, silence_seconds=2)
    assert e.value.code == "processing_stuck"


# ---------------------------------------------------------------- the whole way

@pytest.mark.skipif(not speech.available(), reason="no speech model is installed")
def test_a_voice_note_from_upload_to_transcript(as_, worker):
    c = as_("employee")
    data = (ROOT / "datasets" / "audio" / "au07.opus").read_bytes()
    made = c.post("/conversations", {"source": "recording", "type": "sales", "upload_ids": [c.upload("voice note.opus", data)], "consent_confirmed": True, "allow_duplicate": True}, 201)
    found = made["conversation"]["id"]
    assert worker() == ["succeeded"]
    items = c.get(f"/conversations/{found}/messages")["items"]
    text = " ".join(i["text"] for i in items).lower()
    assert "neelam" in text and "rakhte" in text
    assert items[0]["role"] == "unknown", "nobody has confirmed who is speaking"
    assert abs(items[0]["start_ms"] - 600) < 700
    seen = c.get(f"/conversations/{found}")
    assert seen["status"] == "needs_review" and seen["transcript"]["source"] == "speech_recognition" and seen["transcript"]["speech_model"] and 3500 < seen["transcript"]["duration_ms"] < 4500
    part = c.request("GET", f"/media/{seen['media'][0]['id']}", 206, headers={"Range": "bytes=0-99"})
    assert part.content == data[:100]


def test_a_damaged_recording_fails_with_a_reason(as_, worker):
    c = as_("employee")
    data = b"ID3\x04\x00\x00\x00\x00\x00\x00" + random.Random(4).randbytes(4000)
    made = c.post("/conversations", {"source": "recording", "type": "sales", "upload_ids": [c.upload("broken.mp3", data)], "consent_confirmed": True, "allow_duplicate": True}, 201)
    found = made["conversation"]["id"]
    assert worker() == ["failed"]
    seen = c.get(f"/conversations/{found}")
    assert seen["status"] == "failed" and seen["last_job"]["error"]["code"] == "unsupported_recording" and "damaged" in seen["last_job"]["error"]["message"]


def test_the_model_fits_the_memory_of_the_computer(monkeypatch):
    monkeypatch.setattr(speech, "available", lambda: ["hinglish-apex", "hinglish-swift"])
    monkeypatch.setattr(get_settings(), "asr_model", "auto")
    monkeypatch.setattr(speech, "memory_mb", lambda: (2_000, 7_900))
    assert speech.standard() == "hinglish-swift"
    monkeypatch.setattr(speech, "memory_mb", lambda: (9_000, 16_000))
    assert speech.standard() == "hinglish-apex"
    monkeypatch.setattr(speech, "available", lambda: ["whisper-small"])
    assert speech.standard() == "whisper-small"
