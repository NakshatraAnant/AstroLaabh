"""First-time setup of a database. Safe to run again: nothing that already exists is changed.

    python -m app.seed --admin-email you@example.com --admin-name "Your Name"
    python -m app.seed --demo      fictional team, demo accounts and sample knowledge, all marked as sample data

First passwords are random and are written to .runtime/first-logins.txt. The administrator must choose a new one at the
first sign-in; the demo accounts keep theirs.
"""
from __future__ import annotations

import argparse
import secrets
from pathlib import Path

from sqlalchemy import delete, select

from . import models as m
from .core import audit, storage
from .core.config import PROJECT_ROOT, get_settings
from .core.db import session_scope
from .core.permissions import PERMISSIONS, ROLES
from .core.security import hash_password, now
from .domain import rubrics
from .domain.wording import many

LOGINS = PROJECT_ROOT / ".runtime" / "first-logins.txt"
DEMO_TEAM = [  # fictional people, the same as in the sample conversations
    ("employee", "Riya Sharma", "Sales", ["Riya"]), ("employee", "Kabir Mehta", "Sales", ["Kabir"]), ("employee", "Meera Pillai", "Sales", ["Meera"]), ("employee", "Arjun Nair", "Support", ["Arjun"]),
    ("astrologer", "Acharya Dev", "Consultations", ["Dev"]), ("astrologer", "Pandit Nilesh", "Consultations", ["Nilesh"]), ("astrologer", "Jyotishi Kavita", "Consultations", ["Kavita"]),
]
DEMO_USERS = [("manager", "Demo Manager", None), ("reviewer", "Demo Reviewer", None), ("expert", "Demo Expert", None), ("employee", "Riya Sharma", "Riya Sharma"), ("astrologer", "Acharya Dev", "Acharya Dev")]
KNOWLEDGE = [  # file, title, category
    ("sample_catalogue.csv", "Sample gemstone catalogue", "catalogue"), ("sample_wearing_guide.docx", "Sample wearing guide", "wearing"),
    ("sample_policies.txt", "Sample store policies", "policy"), ("sample_approved_claims.md", "Sample approved claims", "claims"),
]


def base(s) -> None:
    """Roles, permissions and the first version of each scoring rubric."""
    for key, text in PERMISSIONS.items():
        row = s.get(m.Permission, key)
        if row is None:
            s.add(m.Permission(id=key, description=text))
        else:
            row.description = text
    for key, (name, text, granted) in ROLES.items():
        if s.get(m.Role, key) is None:
            s.add(m.Role(id=key, name=name, description=text))
        s.flush()
        have = set(s.scalars(select(m.RolePermission.permission_id).where(m.RolePermission.role_id == key)))
        s.add_all(m.RolePermission(role_id=key, permission_id=p) for p in granted - have)
        if have - granted:
            s.execute(delete(m.RolePermission).where(m.RolePermission.role_id == key, m.RolePermission.permission_id.in_(have - granted)))
    for key, build in rubrics.DEFAULTS.items():
        if s.scalar(select(m.RubricVersion.id).where(m.RubricVersion.rubric_key == key).limit(1)) is None:
            definition = build()
            s.add(m.RubricVersion(rubric_key=key, version=1, name=definition["name"], definition=definition, status="active", change_note="First version, from the assignment brief.", activated_at=now()))
    s.flush()


def account(s, email: str, name: str, role: str, staff_id=None, demo: bool = False) -> str | None:
    """Creates an account with a random first password. Returns the password, or None when the account exists.

    Real people must choose their own password at the first sign-in. Demo accounts keep the random one."""
    if s.scalar(select(m.User.id).where(m.User.email == email.lower())):
        return None
    password = "-".join(secrets.token_hex(3) for _ in range(3)) + "-Al"
    user = m.User(email=email.lower(), full_name=name, role_id=role, staff_id=staff_id, password_hash=hash_password(password), must_change_password=not demo)
    s.add(user)
    s.flush()
    audit.record(s, "user.created", entity_type="user", entity_id=user.id, role=role, by="setup")
    return password


def demo_people(s) -> dict[str, m.Staff]:
    out = {}
    for kind, name, team, aliases in DEMO_TEAM:
        row = s.scalar(select(m.Staff).where(m.Staff.display_name == name, m.Staff.is_demo))
        if row is None:
            row = m.Staff(kind=kind, display_name=name, team=team, aliases=aliases, is_demo=True)
            s.add(row)
            s.flush()
        out[name] = row
    return out


def sample_knowledge() -> int:
    """Loads the sample documents through the normal reading step, then approves them as sample data."""
    from .services import files, pipeline

    folder, added = Path(get_settings().datasets_dir) / "knowledge", 0
    for name, title, category in KNOWLEDGE:
        data = (folder / name).read_bytes()
        with session_scope() as s:
            if s.scalar(select(m.KnowledgeDocument.id).where(m.KnowledgeDocument.title == title)):
                continue
            kind, saved = files.sniff(data[:8192], name), storage.save_bytes(data)
            document = m.KnowledgeDocument(title=title, category=category, is_sample=True)
            s.add(document)
            s.flush()
            version = m.KnowledgeVersion(document_id=document.id, version=1, status="extracting", file_name=name, mime=kind.mime, size=saved.size, sha256=saved.sha256, storage_key=saved.key)
            s.add(version)
            s.flush()
            version_id = version.id
        pipeline.ingest_knowledge(version_id, lambda percent, stage: None)
        with session_scope() as s:
            version = s.get(m.KnowledgeVersion, version_id)
            if any(i["severity"] == "error" for i in version.issues):
                raise SystemExit(f"{name} has errors: {version.issues}")
            version.status, version.reviewed_at, version.review_note = "approved", now(), "Sample data, approved by the demo setup and not by an expert."
            audit.record(s, "knowledge.approved", entity_type="knowledge_version", entity_id=version_id, title=title, sample=True, by="setup")
        added += 1
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--admin-email")
    parser.add_argument("--admin-name", default="Administrator")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if args.demo and get_settings().environment == "production":
        raise SystemExit("Demo accounts and sample data belong on a test server, not on the production server.")
    created: list[tuple[str, str, str]] = []
    with session_scope() as s:
        base(s)
        if args.admin_email and (password := account(s, args.admin_email, args.admin_name, "admin")):
            created.append(("Administrator", args.admin_email.lower(), password))
        if args.demo:
            team = demo_people(s)
            for role, name, staff in DEMO_USERS:
                email = f"demo.{role}@example.com"
                if password := account(s, email, name, role, team[staff].id if staff else None, demo=True):
                    created.append((ROLES[role][0], email, password))
    if created:
        LOGINS.parent.mkdir(parents=True, exist_ok=True)
        with LOGINS.open("a", encoding="utf-8") as fh:
            fh.write("# First sign-in details. The administrator chooses a new password at the first sign-in. Delete this file when it is no longer needed.\n")
            fh.writelines(f"{role:15} {email:32} {password}\n" for role, email, password in created)
        print(f"{many(len(created), 'account', 'accounts')} created. First passwords: {LOGINS}")
    if args.demo:
        print(f"{many(sample_knowledge(), 'sample knowledge document', 'sample knowledge documents')} added")
    print("Setup finished")


if __name__ == "__main__":
    main()
