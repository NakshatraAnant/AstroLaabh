"""Download the models listed in models/manifest.json and verify every file.

Usage: python scripts/setup/fetch_models.py [--only id ...] [--stage runtime build test] [--check]
Downloads resume after an interruption. A file whose hash does not match is deleted, never used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"
MANIFEST = MODELS / "manifest.json"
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
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == spec["git_sha1"]
    return path.stat().st_size > 0


def download(url: str, dest: Path) -> None:
    """Resumes until the whole file has arrived. A dropped connection looks like a normal end of file, so the
    length is always compared with what the server announced before the file is accepted."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    stalled = 0
    while stalled < 12:
        have = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={"User-Agent": "model-fetch/1.0", **({"Range": f"bytes={have}-"} if have else {})})
        total, problem = None, None
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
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
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text("utf-8"))
    failed = 0
    if args.only is not None:  # fetched in the order given
        known = {model["id"]: model for model in manifest["models"]}
        chosen = [known[i] for i in args.only]
    else:
        chosen = [model for model in manifest["models"] if model["stage"] in args.stage]
    for model in chosen:
        for spec in model["files"]:
            dest = MODELS / model["target"] / spec["path"]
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
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
