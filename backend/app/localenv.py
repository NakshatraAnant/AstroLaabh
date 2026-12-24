"""Creates and runs a private local environment: secrets, TLS certificate and PostgreSQL. Development and demos only.

Production uses real secret storage, a managed certificate and a managed database; see docs/DEPLOYMENT_GUIDE.md.
Nothing here touches any other PostgreSQL on the machine: it has its own data folder and its own port.
"""
from __future__ import annotations

import base64
import datetime as dt
import ipaddress
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".runtime"
ENV_FILE = RUNTIME / "backend.env"
PGDATA = RUNTIME / "pgdata"
TLS = RUNTIME / "tls"
PG_PORT = 55432


def read_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        return {}
    pairs = (line.split("=", 1) for line in ENV_FILE.read_text("utf-8").splitlines() if "=" in line and not line.startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def write_env(values: dict[str, str]) -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    ENV_FILE.write_text("# Local secrets. Created on this computer; never commit or share this file.\n" + "".join(f"{k}={v}\n" for k, v in values.items()), "utf-8")
    try:
        os.chmod(ENV_FILE, 0o600)
    except OSError:
        pass


def ensure_secrets() -> dict[str, str]:
    env = read_env()
    if "ASTRO_JWT_SECRET" not in env:
        owner, app = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
        env.update({
            "ASTRO_ENVIRONMENT": "development",
            "ASTRO_JWT_SECRET": secrets.token_urlsafe(48),
            "ASTRO_STORAGE_KEY": base64.b64encode(secrets.token_bytes(32)).decode(),
            "ASTRO_DATABASE_URL": f"postgresql+psycopg://astro_app:{app}@127.0.0.1:{PG_PORT}/astrolaabh",
            "ASTRO_DATABASE_OWNER_URL": f"postgresql+psycopg://astro_owner:{owner}@127.0.0.1:{PG_PORT}/astrolaabh",
            "LOCAL_PG_SUPERUSER_PASSWORD": secrets.token_urlsafe(24),
        })
        write_env(env)
    return env


def pg_bin(name: str) -> str:
    override = os.environ.get("ASTRO_PG_BIN")
    if override:
        folder = Path(override)
    else:
        import pixeltable_pgserver

        folder = Path(pixeltable_pgserver.__file__).parent / "pginstall" / "bin"
    return str(folder / (name + (".exe" if os.name == "nt" else "")))


def _run(args: list[str], env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, env={**os.environ, **(env or {})}, check=check, capture_output=True, text=True, encoding="utf-8", errors="replace")


def db_running() -> bool:
    return PGDATA.exists() and _run([pg_bin("pg_ctl"), "status", "-D", str(PGDATA)], check=False).returncode == 0


def start_db() -> None:
    env = ensure_secrets()
    if not (PGDATA / "PG_VERSION").exists():
        pwfile = RUNTIME / "pw.tmp"
        pwfile.write_text(env["LOCAL_PG_SUPERUSER_PASSWORD"], "utf-8")
        try:
            _run([pg_bin("initdb"), "-D", str(PGDATA), "-U", "postgres", "-A", "scram-sha-256", f"--pwfile={pwfile}", "-E", "UTF8", "--locale=C"])
        finally:
            pwfile.unlink(missing_ok=True)
        with (PGDATA / "postgresql.conf").open("a", encoding="utf-8") as fh:
            fh.write(f"\nport = {PG_PORT}\nlisten_addresses = '127.0.0.1'\nshared_buffers = 64MB\nmax_connections = 60\nwork_mem = 8MB\nmaintenance_work_mem = 64MB\n"
                     "timezone = 'UTC'\nlog_timezone = 'UTC'\nlogging_collector = on\nlog_directory = 'log'\nlog_filename = 'postgresql-%a.log'\nlog_truncate_on_rotation = on\nlog_rotation_age = 1d\n")
    if not db_running():
        # A detached server must not inherit our pipes, or this call would wait for it forever.
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        code = subprocess.call([pg_bin("pg_ctl"), "start", "-w", "-t", "60", "-D", str(PGDATA), "-l", str(RUNTIME / "postgres-start.log")],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        if code != 0:
            raise SystemExit(f"PostgreSQL did not start. See {RUNTIME / 'postgres-start.log'}")
    _ensure_roles(env)


def stop_db() -> None:
    if db_running():
        _run([pg_bin("pg_ctl"), "stop", "-m", "fast", "-D", str(PGDATA)], check=False)


def _password(url: str) -> str:
    return url.split("://", 1)[1].split("@", 1)[0].split(":", 1)[1]


def _ensure_roles(env: dict[str, str]) -> None:
    import psycopg
    from psycopg import sql

    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user="postgres", password=env["LOCAL_PG_SUPERUSER_PASSWORD"], dbname="postgres", autocommit=True) as conn:
        for role, key in (("astro_owner", "ASTRO_DATABASE_OWNER_URL"), ("astro_app", "ASTRO_DATABASE_URL")):
            exists = conn.execute("select 1 from pg_roles where rolname = %s", (role,)).fetchone()
            verb = "alter" if exists else "create"
            conn.execute(sql.SQL(verb + " role {} login nosuperuser nocreatedb nocreaterole nobypassrls password {}").format(sql.Identifier(role), sql.Literal(_password(env[key]))))
        for name in ("astrolaabh", "astrolaabh_test"):
            _database(conn, name)


def _database(conn, name: str) -> bool:
    from psycopg import sql

    if conn.execute("select 1 from pg_database where datname = %s", (name,)).fetchone():
        return False
    conn.execute(sql.SQL("create database {} owner astro_owner encoding 'UTF8' template template0").format(sql.Identifier(name)))
    return True


def create_db(name: str) -> bool:
    """An empty database for restoring a backup. False when it exists already."""
    import psycopg

    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user="postgres", password=read_env()["LOCAL_PG_SUPERUSER_PASSWORD"], dbname="postgres", autocommit=True) as conn:
        return _database(conn, name)


def lan_addresses() -> list[str]:
    found = {"127.0.0.1"}
    try:
        found.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:  # no packet is sent; this only asks which address would be used
            probe.connect(("192.0.2.1", 9))
            found.add(probe.getsockname()[0])
    except OSError:
        pass
    return sorted(a for a in found if not a.startswith("169.254."))


def ensure_certificate() -> str:
    """Self-signed certificate. The app shows its fingerprint once and then trusts only that exact certificate."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    cert_path, key_path = TLS / "server.crt", TLS / "server.key"
    if not cert_path.exists():
        TLS.mkdir(parents=True, exist_ok=True)
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "AstroLaabh Intelligence local server")])
        names: list[x509.GeneralName] = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("10.0.2.2"))]
        names += [x509.IPAddress(ipaddress.ip_address(a)) for a in lan_addresses()]
        start = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(start).not_valid_after(start + dt.timedelta(days=825)).add_extension(x509.SubjectAlternativeName(names), False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), True).sign(key, hashes.SHA256()))
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        try:
            os.chmod(key_path, 0o600)
        except OSError:
            pass
    return fingerprint()


def fingerprint() -> str:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes

    digest = x509.load_pem_x509_certificate((TLS / "server.crt").read_bytes()).fingerprint(hashes.SHA256()).hex().upper()
    return ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    if action == "start-db":
        start_db()
        print(f"PostgreSQL is running on 127.0.0.1:{PG_PORT}")
    elif action == "stop-db":
        stop_db()
        print("PostgreSQL stopped")
    elif action == "certificate":
        print(ensure_certificate())
    elif action == "create-db" and len(sys.argv) > 2:
        print("Created" if create_db(sys.argv[2]) else "This database exists already")
    elif action == "addresses":
        print("\n".join(a for a in lan_addresses() if a != "127.0.0.1") or "127.0.0.1")
    else:
        print("running" if db_running() else "stopped")
