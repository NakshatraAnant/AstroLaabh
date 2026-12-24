"""Starts the API over HTTPS:  python -m app.server [--host 0.0.0.0] [--port 8443] [--behind-proxy]"""
from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets phones on the same network connect")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--behind-proxy", action="store_true", help="plain HTTP for a reverse proxy that handles HTTPS")
    parser.add_argument("--proxy-address", default="127.0.0.1", help="only this address may set the client address")
    args = parser.parse_args()
    tls = {}
    if not args.behind_proxy:
        from .localenv import TLS

        if not (TLS / "server.key").is_file():
            raise SystemExit("No certificate found. Run: python -m app.localenv certificate")
        tls = {"ssl_certfile": str(TLS / "server.crt"), "ssl_keyfile": str(TLS / "server.key")}
    uvicorn.run("app.main:app", host=args.host, port=args.port, log_level="warning", server_header=False, access_log=False, proxy_headers=args.behind_proxy, forwarded_allow_ips=args.proxy_address if args.behind_proxy else None, timeout_keep_alive=30, limit_concurrency=100, **tls)


if __name__ == "__main__":
    main()
