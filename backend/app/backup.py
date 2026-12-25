"""Backup and recovery of the database and the stored files.

    python -m app.backup create  [--folder D:\\backups] [--keep 14]
    python -m app.backup verify  <backup folder>
    python -m app.backup restore <backup folder> --into astrolaabh_restored [--files C:\\restored-files]

A backup folder holds the database dump (encrypted with the storage key), the stored files (already encrypted) and a
list with the checksum of every file. Stored files never change, so a file that the backup before already holds takes no
space a second time: both folders point to the same data, and deleting one leaves the other complete. Restoring always writes to a new, empty database, never over the running one. The
login astro_app must exist on that server, because the dump gives it its rights back.
Keep a copy of ASTRO_STORAGE_KEY in a separate safe place: without it neither the dump nor the files can be opened.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .core import storage
from .core.config import PROJECT_ROOT, get_settings

BLOCK = 1024 * 1024
DUMP = ["--format=custom", "--no-owner"]  # everything in the database; tests that share one add their own schema


def _tool(name: str) -> str:
    """The PostgreSQL client program: from ASTRO_PG_BIN, the path, or the local development database."""
    if found := shutil.which(name, path=os.environ.get("ASTRO_PG_BIN")) or shutil.which(name):
        return found
    from .localenv import pg_bin

    return pg_bin(name)


def _connection(database: str | None = None) -> tuple[list[str], dict[str, str]]:
    """The owner of the tables does backups, because row-level security hides rows from the application's own login."""
    settings = get_settings()
    url = urlsplit((settings.database_owner_url or settings.database_url).replace("postgresql+psycopg", "postgresql", 1))
    env = {**os.environ, "PGPASSWORD": unquote(url.password or "")}  # not on the command line, where other users could see it
    return ["--host", url.hostname or "127.0.0.1", "--port", str(url.port or 5432), "--username", unquote(url.username or ""), "--dbname", database or url.path.strip("/")], env


def _checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(BLOCK):
            digest.update(block)
    return digest.hexdigest()


def _files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.is_file() and not p.suffix)


def _finished(target: Path) -> list[Path]:
    """All complete backups in a folder, the oldest first."""
    return sorted(p for p in target.glob("astrolaabh-*Z") if (p / "manifest.json").is_file())


def _copy(path: Path, copy: Path, earlier: Path, known: str | None) -> str:
    """Copies a stored file, or shares the copy in the earlier backup when that one is still undamaged. Returns the checksum."""
    copy.parent.mkdir(parents=True, exist_ok=True)
    if known and earlier.is_file() and earlier.stat().st_size == path.stat().st_size and _checksum(earlier) == known:
        try:
            os.link(earlier, copy)
            return known
        except OSError:
            pass  # this disk cannot share files, for example a USB stick
    shutil.copy2(path, copy)
    return _checksum(copy)


def create(target: Path, keep: int = 0) -> Path:
    settings = get_settings()
    name = datetime.now(UTC).strftime("astrolaabh-%Y%m%d-%H%M%SZ")
    part, final = target / f"{name}.part", target / name
    before = _finished(target)[-1:]
    part.mkdir(parents=True)
    try:
        # The database first: a file that is uploaded meanwhile is then an extra copy, never a missing one.
        connect, env = _connection()
        dump = subprocess.Popen([_tool("pg_dump"), *DUMP, *connect], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        sealed = storage.seal(iter(lambda: dump.stdout.read(BLOCK), b""), part / "database.dump.enc", "database.dump")
        problem = dump.stderr.read().decode("utf-8", "replace")
        if dump.wait() != 0:
            raise SystemExit(f"The database could not be backed up: {problem.strip()[:500]}")
        listing = {}
        known = json.loads((before[0] / "manifest.json").read_text("utf-8")).get("files", {}) if before else {}
        for path in _files(settings.storage_dir):
            key = path.relative_to(settings.storage_dir).as_posix()
            try:
                listing[key] = _copy(path, part / "files" / key, (before[0] if before else part) / "files" / key, known.get(key))
            except FileNotFoundError:
                continue  # deleted by the retention rules while the backup was running
        manifest = {"created_at": datetime.now(UTC).isoformat(timespec="seconds"), "app_version": settings.app_version, "database": {"bytes": sealed.size, "sha256": sealed.sha256, "file_sha256": _checksum(part / "database.dump.enc")}, "files": listing}
        (part / "manifest.json").write_text(json.dumps(manifest, indent=1), "utf-8")
        part.rename(final)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    verify(final)
    if keep:
        for old in _finished(target)[:-keep]:
            shutil.rmtree(old)
    return final


def verify(folder: Path) -> dict:
    """Checks every checksum and that the dump can be decrypted and read by PostgreSQL."""
    manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
    wrong = [key for key, digest in manifest["files"].items() if not (folder / "files" / key).is_file() or _checksum(folder / "files" / key) != digest]
    if _checksum(folder / "database.dump.enc") != manifest["database"]["file_sha256"]:
        wrong.append("database.dump.enc")
    if wrong:
        raise SystemExit(f"This backup is damaged. Wrong or missing: {', '.join(wrong[:10])}")
    with storage.opened(folder / "database.dump.enc", "database.dump", manifest["database"]["bytes"]) as plain:
        listing = subprocess.run([_tool("pg_restore"), "--list", str(plain)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if listing.returncode != 0:
        raise SystemExit(f"The database dump cannot be read: {listing.stderr.strip()[:500]}")
    return {"tables": len(re.findall(r" TABLE DATA ", listing.stdout)), "files": len(manifest["files"]), "created_at": manifest["created_at"], "app_version": manifest["app_version"]}


def restore(folder: Path, database: str, files: Path | None) -> dict:
    found = verify(folder)
    connect, env = _connection(database)
    count = subprocess.run([_tool("psql"), "--no-psqlrc", "--tuples-only", "--no-align", *connect, "--command", "select count(*) from pg_tables where schemaname = 'public'"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if count.returncode != 0:
        raise SystemExit(f"The database “{database}” cannot be opened. Create it first, owned by the owner login: {count.stderr.strip()[:300]}")
    if count.stdout.strip() != "0":
        raise SystemExit(f"The database “{database}” is not empty. Restore into a new database, check it, then switch over.")
    if files and files.exists() and any(files.iterdir()):
        raise SystemExit(f"The folder {files} is not empty.")
    manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
    with storage.opened(folder / "database.dump.enc", "database.dump", manifest["database"]["bytes"]) as plain:
        done = subprocess.run([_tool("pg_restore"), "--no-owner", "--exit-on-error", "--single-transaction", *connect, str(plain)], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise SystemExit(f"Restoring failed, nothing was changed: {done.stderr.strip()[:500]}")
    if files:
        shutil.copytree(folder / "files", files, dirs_exist_ok=True) if (folder / "files").is_dir() else files.mkdir(parents=True, exist_ok=True)
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    make = actions.add_parser("create")
    make.add_argument("--folder", type=Path, default=PROJECT_ROOT / ".runtime" / "backups")
    make.add_argument("--keep", type=int, default=0, help="delete older backups in this folder and keep only this many")
    check = actions.add_parser("verify")
    check.add_argument("backup", type=Path)
    back = actions.add_parser("restore")
    back.add_argument("backup", type=Path)
    back.add_argument("--into", required=True, help="name of a new, empty database")
    back.add_argument("--files", type=Path, help="new folder for the stored files")
    args = parser.parse_args()
    if args.action == "create":
        made = create(args.folder, args.keep)
        size = sum(p.stat().st_size for p in made.rglob("*") if p.is_file())
        print(f"Backup finished and checked: {made} ({size / 1024 / 1024:.1f} MB)")
    elif args.action == "verify":
        found = verify(args.backup)
        print(f"This backup is complete: {found['tables']} tables and {found['files']} files from {found['created_at']}")
    else:
        found = restore(args.backup, args.into, args.files)
        print(f"Restored {found['tables']} tables into “{args.into}”" + (f" and {found['files']} files into {args.files}" if args.files else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
