"""Files: resuming, real type checks, limits and encryption at rest."""
from __future__ import annotations

import io
import socketserver
import struct
import threading
import zipfile
import zlib
from pathlib import Path

import pytest

from app.core import storage
from app.core.config import get_settings
from app.services import files


def test_upload_continues_after_an_interruption(as_):
    c, data = as_("employee"), b"12/11/26, 10:03 am - A: hello\n" * 200_000
    up = c.post("/uploads", {"file_name": "chat.txt", "size": len(data)}, 201)
    size = up["part_size"]
    c.request("PUT", f"/uploads/{up['id']}?offset=0", content=data[:size])
    assert c.get(f"/uploads/{up['id']}")["received"] == size
    assert c.request("PUT", f"/uploads/{up['id']}?offset=0", content=data[:size])["received"] == size  # sending a part twice is harmless
    assert c.request("PUT", f"/uploads/{up['id']}?offset={size + 5}", 409, content=b"x")["error"]["code"] == "wrong_offset"
    assert c.request("PUT", f"/uploads/{up['id']}?offset={size}", content=data[size:])["complete"]


def test_uploads_belong_to_one_person(as_):
    up = as_("employee").post("/uploads", {"file_name": "a.txt", "size": 5}, 201)
    as_("employee2").get(f"/uploads/{up['id']}", 404)


def test_unfinished_upload_cannot_be_used(as_):
    c = as_("employee")
    up = c.post("/uploads", {"file_name": "a.txt", "size": 500}, 201)
    assert c.post("/conversations", {"source": "whatsapp", "type": "sales", "upload_ids": [up["id"]]}, 409)["error"]["code"] == "upload_incomplete"


@pytest.mark.parametrize(("name", "data"), [("photo.png", b"MZ\x90\x00" + b"\0" * 200), ("chat.txt", b"\x7fELF" + b"\0" * 200), ("image.jpg", b"%!PS-Adobe\x00\x01" * 20)])
def test_disguised_files_are_refused(as_, name, data):
    c = as_("employee")
    answer = c.post("/conversations", {"source": "whatsapp", "type": "sales", "upload_ids": [c.upload(name, data)]}, 422)
    assert answer["error"]["code"] == "unsupported_file"


def test_wrong_kind_for_the_route_is_refused(as_):
    c = as_("employee")
    answer = c.post("/conversations", {"source": "recording", "type": "sales", "consent_confirmed": True, "upload_ids": [c.upload("notes.txt", b"just some text")]}, 422)
    assert "MP3" in answer["error"]["message"]


def test_too_large_is_refused_before_uploading(as_):
    limit = get_settings().max_recording_mb * 1024 * 1024
    assert as_("employee").post("/uploads", {"file_name": "big.mp4", "size": limit + 1}, 413)["error"]["code"] == "file_too_large"


def test_same_file_twice_is_noticed(as_, worker):
    c, data = as_("employee"), b"12/11/26, 10:03 am - Zed: only once please\n"
    c.post("/conversations", {"source": "whatsapp", "type": "sales", "upload_ids": [c.upload("once.txt", data)]}, 201)
    again = c.upload("once.txt", data)
    answer = c.post("/conversations", {"source": "whatsapp", "type": "sales", "upload_ids": [again]}, 409)
    assert answer["error"]["code"] == "duplicate_upload"
    worker()


def test_repeated_request_does_not_create_a_second_conversation(as_, worker):
    c = as_("employee")
    body = {"source": "whatsapp", "type": "sales", "upload_ids": [c.upload("retry.txt", b"12/11/26, 10:03 am - Yan: retry me\n")]}
    assert c.post("/conversations", body, 201)["conversation"]["id"] == c.post("/conversations", body, 201)["conversation"]["id"]
    worker()


def test_files_are_encrypted_on_disk():
    secret = b"Customer phone 98765" * 50
    saved = storage.save_bytes(secret)
    found = [f for f in Path(get_settings().storage_dir).rglob("*") if f.is_file() and f.name.startswith(saved.key.rsplit("/", 1)[-1])]
    assert found and all(b"98765" not in f.read_bytes() for f in found)
    assert storage.read_all(saved.key, saved.size) == secret
    broken = bytearray(found[0].read_bytes())
    broken[len(broken) // 2] ^= 1
    found[0].write_bytes(broken)
    with pytest.raises(storage.StorageError):
        storage.read_all(saved.key, saved.size)


@pytest.mark.parametrize(("name", "expected"), [("../../etc/passwd", "passwd"), ("C:\\Users\\x\\chat.txt", "chat.txt"), ("a\u202etxt.exe", "atxt.exe"), ("  ..  ", "file"), ("चैट.txt", "चैट.txt")])
def test_file_names_are_cleaned(name, expected):
    assert files.clean_name(name) == expected


@pytest.mark.parametrize(("head", "name", "kind", "suffix"), [
    (b"ID3\x04" + b"\0" * 20, "a.mp3", "audio", ".mp3"), (b"\xff\xf1\x50\x80" + b"\0" * 20, "a.aac", "audio", ".aac"), (b"\xff\xfb\x90\x00" + b"\0" * 20, "a.mp3", "audio", ".mp3"), (b"RIFF\0\0\0\0WAVEfmt ", "a.wav", "audio", ".wav"),
    (b"\0\0\0\x20ftypM4A ", "a.m4a", "audio", ".m4a"), (b"\0\0\0\x20ftypisom", "a.mp4", "video", ".mp4"), (b"\0\0\0\x14ftypqt  ", "a.mov", "video", ".mov"), (b"OggS\0" + b"\0" * 23 + b"OpusHead", "voice.opus", "audio", ".opus"), (b"\x1a\x45\xdf\xa3" + b"\0" * 20 + b"webm", "a.webm", "video", ".webm"),
])
def test_recording_types(head, name, kind, suffix):
    found = files.sniff(head, name)
    assert (found.kind, found.suffix) == (kind, suffix)


def test_pasted_picture_of_random_noise_is_handled(as_, worker):
    """A picture without any text must end in a clear message, not in a crash."""
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (600, 900), (240, 240, 240)).save(out, "PNG")
    c = as_("employee")
    made = c.post("/conversations", {"source": "whatsapp", "type": "sales", "upload_ids": [c.upload("blank.png", out.getvalue())]}, 201)["conversation"]["id"]
    assert worker() == ["failed"]
    seen = c.get(f"/conversations/{made}")
    assert seen["status"] == "failed" and seen["last_job"]["error"]["message"]


class PretendScanner(socketserver.StreamRequestHandler):
    """Speaks ClamAV's INSTREAM protocol and calls every file with the word below infected."""
    MARK = b"pretend-virus"

    def handle(self):
        assert self.rfile.read(10) == b"zINSTREAM\0"
        data = b""
        while size := struct.unpack(">I", self.rfile.read(4))[0]:
            data += self.rfile.read(size)
        self.wfile.write(b"stream: Pretend.Test FOUND\0" if self.MARK in data else b"stream: OK\0")


@pytest.fixture
def scanner(monkeypatch):
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), PretendScanner) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setattr(get_settings(), "clamav_host", "127.0.0.1")
        monkeypatch.setattr(get_settings(), "clamav_port", server.server_address[1])
        yield server
        server.shutdown()


def test_every_upload_passes_the_virus_scanner(as_, scanner):
    c = as_("employee")
    send = lambda text, expect: c.post("/conversations", {"source": "whatsapp", "type": "sales", "allow_duplicate": True, "upload_ids": [c.upload("chat.txt", text)]}, expect)  # noqa: E731
    line = b"12/11/26, 10:03 am - A: hello\n"
    assert send(line * 3, 201)["conversation"]["id"]
    assert send(line * 300_000 + PretendScanner.MARK, 422)["error"]["code"] == "malware_found"  # also at the end of a file sent in parts


def test_nothing_is_accepted_while_the_scanner_is_away(as_, monkeypatch):
    monkeypatch.setattr(get_settings(), "clamav_host", "127.0.0.1")
    monkeypatch.setattr(get_settings(), "clamav_port", 9)  # nobody answers here
    c = as_("employee")
    answer = c.post("/conversations", {"source": "whatsapp", "type": "sales", "upload_ids": [c.upload("chat.txt", b"12/11/26, 10:03 am - A: hi\n")]}, 503)
    assert answer["error"]["code"] == "scanner_unavailable"


@pytest.mark.parametrize("name", ["xl/worksheets/sheet1.xml", "word/document.xml"])
def test_office_files_that_unpack_to_gigabytes_are_refused(name):
    from app.services import extraction, ingest

    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z, z.open(name, "w") as f:
        for _ in range(extraction.MAX_UNZIPPED // 2**20 + 1):
            f.write(b" " * 2**20)
    assert len(packed.getvalue()) < 200_000
    with pytest.raises(extraction.ExtractionError) as e:
        ingest.ingest(packed.getvalue(), ".xlsx" if name.startswith("xl") else ".docx")
    assert e.value.code == "document_too_large"


def test_pictures_with_absurd_dimensions_are_refused_before_decoding():
    from app.services.extraction import ExtractionError
    from app.services.ocr import decode_image

    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
    for width, height in ((30_000, 10), (9_000, 9_000)):
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")
        with pytest.raises(ExtractionError) as e:
            decode_image(png)
        assert e.value.code == "image_too_large"


def test_pdf_pages_of_any_size_become_pictures_of_a_sensible_size():
    from app.services.ocr import page_scale

    class Page:
        def __init__(self, *size):
            self.size = size

        def get_size(self):
            return self.size

    assert page_scale(Page(595, 842), 2) == 2
    assert page_scale(Page(14_400, 14_400), 2) * 14_400 == pytest.approx(4_000)
