r"""Juno v2 — Local Web Mode Launcher.

Run directly (zero .bat reliance):
    .\.venv\Scripts\python.exe app_web.py

Serves the built Svelte 5 frontend, /api/* REST routes, and SSE streaming on http://127.0.0.1:8000.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import sys
import threading
import time

import uvicorn

from backend.api import create_app

app = create_app(mode="web")


def is_loopback_host(host: str) -> bool:
    """Return True only for loopback hosts (`127.0.0.1`, `localhost`, `::1`, `127.x.x.x`)."""
    cleaned = (host or "").strip().lower()
    if cleaned in ("localhost", "127.0.0.1", "::1"):
        return True
    try:
        return ipaddress.ip_address(cleaned).is_loopback
    except ValueError:
        return False


def validate_web_host(host: str, *, allow_lan: bool = False) -> str:
    """Reject non-loopback bindings unless `--allow-lan` is explicitly passed (H-01)."""
    if not allow_lan and not is_loopback_host(host):
        raise ValueError(
            f"Refusing to bind unauthenticated local server to non-loopback host '{host}'. "
            "Use --host 127.0.0.1 (default) or pass --allow-lan explicitly if you accept LAN exposure."
        )
    return host


def main(argv: list[str] | None = None) -> None:
    if sys.stdout is None or sys.stderr is None:
        null_stream = open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = null_stream
        if sys.stderr is None:
            sys.stderr = null_stream

    parser = argparse.ArgumentParser(description="Juno v2 Local Web Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--allow-lan",
        action="store_true",
        help="Explicitly allow binding to a non-loopback address on the local network.",
    )
    args = parser.parse_args(argv)

    try:
        validate_web_host(args.host, allow_lan=args.allow_lan)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    server_holder: dict[str, uvicorn.Server | None] = {"server": None}

    def _trigger_web_shutdown() -> None:
        srv = server_holder["server"]
        if srv is not None:
            srv.should_exit = True

        def _watchdog() -> None:
            time.sleep(2.0)
            os._exit(0)

        threading.Thread(target=_watchdog, daemon=True).start()

    active_app = create_app(
        mode="web",
        allow_lan=args.allow_lan,
        on_shutdown_request=_trigger_web_shutdown,
    )
    print(f"Juno v2 (Web mode) listening on http://{args.host}:{args.port}")
    config = uvicorn.Config(
        active_app,
        host=args.host,
        port=args.port,
        log_level="info",
        use_colors=False,
        timeout_graceful_shutdown=1,
    )
    server = uvicorn.Server(config)
    server_holder["server"] = server
    server.run()


if __name__ == "__main__":
    main()
