"""Download the models listed in models/manifest.json and verify every file.

Usage: python scripts/setup/fetch_models.py [--only id ...] [--stage runtime build test] [--check] [--folder D:\\models] [--keep-sources]
Downloads resume after an interruption. A file whose hash does not match is deleted, never used. The two Hinglish speech
models are published in another format; they are converted here once, and the downloaded originals are then removed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[2] / "models" / "manifest.json"
CHUNK = 1 << 20


def file_ok(path: Path, spec: dict) -> bool:
    if not path.is_file():
        return False
    if spec.get("sha256"):
        digest = hashlib.sha256()
        with path.open("rb") as fh:
            while block := fh.read(CHUNK):
                digest.update(block)
        return digest.hexdigest() == spec["sha256"]
    if spec.get("git_sha1"):
        data = path.read_bytes()
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == spec["git_sha1"]  # noqa: S324  (how Git names a file)
    return path.stat().st_size > 0


def download(url: str, dest: Path) -> None:
    """Resumes until the whole file has arrived. A dropped connection looks like a normal end of file, so the
    length is always compared with what the server announced before the file is accepted."""
    if not url.startswith("https://"):
        raise SystemExit(f"Models are only fetched over HTTPS: {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    stalled = 0
    while stalled < 12:
        have = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={"User-Agent": "model-fetch/1.0", **({"Range": f"bytes={have}-"} if have else {})})  # noqa: S310
        total, problem = None, None
        try:
            with urllib.request.urlopen(request, timeout=45) as response:  # noqa: S310
                resumed = have > 0 and response.status == 206
                length = response.headers.get("Content-Length")
                if length is not None:
                    total = int(length) + (have if resumed else 0)
                with part.open("ab" if resumed else "wb") as fh:
                    while block := response.read(CHUNK):
                        fh.write(block)
        except Exception as exc:  # network errors are expected on slow links
            if getattr(exc, "code", None) == 416:  # nothing left to fetch
                break
            problem = type(exc).__name__
        now = part.stat().st_size if part.exists() else 0
        if problem is None and (total is None or now >= total):
            break
        stalled = 0 if now > have else stalled + 1
        print(f"  connection dropped at {now >> 20} MB ({problem or 'short read'}); resuming", flush=True)
        time.sleep(min(20, 2 + 3 * stalled))
    else:
        raise RuntimeError(f"no progress downloading {url}")
    part.replace(dest)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--stage", nargs="*", default=["runtime"])
    parser.add_argument("--check", action="store_true", help="verify only, download nothing")
    parser.add_argument("--folder", type=Path, default=MANIFEST.parent, help="where the models are stored")
    parser.add_argument("--keep-sources", action="store_true", help="keep the originals of converted models")
    args = parser.parse_args()
    models = args.folder
    models.mkdir(parents=True, exist_ok=True)
    if models.resolve() != MANIFEST.parent:
        shutil.copyfile(MANIFEST, models / "manifest.json")  # the server reads names and versions from it
    manifest = json.loads(MANIFEST.read_text("utf-8"))
    failed = 0
    if args.only is not None:  # fetched in the order given
        known = {model["id"]: model for model in manifest["models"]}
        chosen = [known[i] for i in args.only]
    else:
        chosen = [model for model in manifest["models"] if model["stage"] in args.stage]
    for model in chosen:
        ready = models / model["converted"] if model.get("converted") else None
        if ready and (ready / "model.bin").is_file():
            print(f"ready    {model['id']}: {model['converted']}", flush=True)
            continue
        before = failed
        for spec in model["files"]:
            dest = models / model["target"] / spec["path"]
            stamp = dest.with_name(dest.name + ".verified")
            if dest.is_file() and stamp.is_file() and not args.check:
                continue
            if not file_ok(dest, spec):
                if args.check:
                    print(f"MISSING OR BAD  {model['id']}  {spec['path']}")
                    failed += 1
                    continue
                url = spec.get("url") or f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{spec['path']}"
                print(f"downloading {model['id']}: {spec['path']}", flush=True)
                download(url, dest)
                if not file_ok(dest, spec):
                    dest.unlink(missing_ok=True)
                    print(f"CHECKSUM MISMATCH {spec['path']}", file=sys.stderr)
                    failed += 1
                    continue
            stamp.write_text("ok\n")
            print(f"verified {model['id']}: {spec['path']}", flush=True)
            if model.get("archive"):
                with tarfile.open(dest) as tar:
                    tar.extractall(dest.parent, filter="data")
        if ready and failed == before and not args.check:
            from convert_whisper import convert

            part = ready.with_name(ready.name + ".part")
            convert(models / model["target"], part, "int8")
            part.replace(ready)  # complete or not there at all
            if not args.keep_sources:
                shutil.rmtree(models / model["target"])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
