"""Wave 1 Security & Reliability Regression Tests (C-01, C-02, C-03, C-13, H-01, H-02, H-04, H-05, H-06, H-13)."""

from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

import app_desktop
import app_web
from backend.api import create_app
from backend.core import JunoDatabase, LocalVoiceTranscriber, OllamaClient
from backend.core.documents import sanitize_document_html


# ----------------------------------------------------------------------
# 1. C-01 — Stored & Export XSS Sanitization in Juno Word
# ----------------------------------------------------------------------
def test_c01_word_html_sanitizer_strips_xss_and_external_beacons(tmp_path: Path):
    dirty = (
        '<h1>Report</h1>'
        '<script>alert("xss")</script>'
        '<img src="https://evil.example/beacon.png" onerror="fetch(\'/api/settings\')" />'
        '<img src="/gallery/safe_art.png" alt="Art" onclick="alert(1)" />'
        '<a href="javascript:alert(1)">Bad Link</a>'
        '<a href="https://example.com/docs">Good Link</a>'
        '<p style="color: #111827; background-image: url(https://evil.example/a.png);" onmouseover="alert(2)">Body</p>'
        '<svg onload="alert(3)"><circle r="10"/></svg>'
        '<hr class="juno-page-break" data-page-break="true" />'
    )
    cleaned = sanitize_document_html(dirty)
    low = cleaned.lower()
    assert "<script" not in low
    assert "alert(" not in low
    assert "onerror" not in low
    assert "onclick" not in low
    assert "onmouseover" not in low
    assert "javascript:" not in low
    assert "<svg" not in low
    assert "evil.example" not in low
    # Safe formatting & local assets preserved
    assert "<h1>Report</h1>" in cleaned
    assert 'src="/gallery/safe_art.png"' in cleaned
    assert 'href="https://example.com/docs"' in cleaned
    assert 'rel="noopener noreferrer"' in cleaned
    assert 'data-page-break="true"' in cleaned

    # End-to-end API create + update + HTML export sanitization
    app = create_app(
        mode="web",
        db_path=tmp_path / "c01.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)
    r_c = client.post("/api/documents", json={"title": "Safe Doc", "content_html": dirty})
    assert r_c.status_code == 201
    doc = r_c.json()["document"]
    assert "<script" not in doc["content_html"].lower()
    assert "onerror" not in doc["content_html"].lower()
    assert "evil.example" not in doc["content_html"].lower()

    r_exp = client.get(f"/api/documents/{doc['id']}/export?format=html")
    assert r_exp.status_code == 200
    exp_low = r_exp.text.lower()
    assert "<script" not in exp_low
    assert "javascript:" not in exp_low
    assert "evil.example" not in exp_low


# ----------------------------------------------------------------------
# 2. C-02, H-04, H-05, H-06 — Desktop Exports, Shutdown & Audio Hooks
# ----------------------------------------------------------------------
def test_c02_h04_h05_h06_desktop_downloads_closing_and_exit_guards():
    src = (Path(__file__).resolve().parents[1] / "app_desktop.py").read_text(encoding="utf-8")
    assert 'webview.settings["ALLOW_DOWNLOADS"] = True' in src
    assert "timeout_graceful_shutdown=1" in src
    assert "juno:pause-audio" in app_desktop._JS_PAUSE_AUDIO
    assert "juno:shutdown-audio" in app_desktop._JS_SHUTDOWN_AUDIO

    # H-04: close_to_tray=True cancels native close (returns False) & dispatches hide_to_tray off UI thread
    hide_called = threading.Event()
    stop_called = False

    class FakeBridge:
        _close_to_tray = True

        def hide_to_tray(self) -> None:
            hide_called.set()

    class FakeTray:
        active = True

    def stop_services() -> None:
        nonlocal stop_called
        stop_called = True

    quitting = threading.Event()
    res = app_desktop.handle_native_closing(FakeBridge(), FakeTray(), quitting, stop_services)
    assert res is False
    assert hide_called.wait(timeout=1.0) is True
    assert stop_called is False
    assert quitting.is_set() is False

    # H-04: close_to_tray=False sets quitting, stops services, and returns True without UI deadlock
    FakeBridge._close_to_tray = False
    res2 = app_desktop.handle_native_closing(FakeBridge(), FakeTray(), quitting, stop_services)
    assert res2 is True
    assert quitting.is_set() is True
    assert stop_called is True

    # H-05: Force exit detects lingering daemon ThreadPoolExecutor workers or alive server thread
    gate = threading.Event()
    worker = threading.Thread(target=lambda: gate.wait(2.0), name="ThreadPoolExecutor-0_0", daemon=True)
    worker.start()
    try:
        assert app_desktop.should_force_process_exit(None) is True
    finally:
        gate.set()
        worker.join(timeout=1.0)


# ----------------------------------------------------------------------
# 3. C-03 — Global Shortcuts Guard in App.svelte
# ----------------------------------------------------------------------
def test_c03_global_shortcuts_guard_present_in_app_svelte():
    src = (Path(__file__).resolve().parents[1] / "frontend" / "src" / "App.svelte").read_text(encoding="utf-8")
    assert "isContentEditable" in src
    assert "e.ctrlKey || e.metaKey || e.altKey" in src
    assert "page === 'study'" in src


# ----------------------------------------------------------------------
# 4. C-13 & H-13 — Ollama Mid-Stream Error, Tool Guard & SSE aclosing
# ----------------------------------------------------------------------
def test_h13_ollama_stream_error_and_guarded_tool_calls(tmp_path: Path):
    db = JunoDatabase(tmp_path / "h13.db")

    # 1. Mid-stream HTTP 200 {"error": ...} must raise RuntimeError instead of silently succeeding
    def err_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b'{"error":"model runner crashed (OOM)"}\n')

    client_err = OllamaClient(transport=httpx.MockTransport(err_handler))

    async def _consume() -> list[str]:
        out = []
        async for tok in client_err.stream_chat([{"role": "user", "content": "hi"}], intent="pure_chat"):
            out.append(tok)
        return out

    with pytest.raises(RuntimeError, match="OOM"):
        asyncio.run(_consume())

    # 2. Malformed tool JSON & disallowed setting key do not crash routed turn; earlier undo_id preserved
    round_num = 0

    def tool_handler(req: httpx.Request) -> httpx.Response:
        nonlocal round_num
        round_num += 1
        if round_num == 1:
            return httpx.Response(
                200,
                json={
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {"function": {"name": "set_theme", "arguments": {"theme": "cherry"}}},
                            {"function": {"name": "update_setting", "arguments": {"key": "close_to_tray", "value": True}}},
                            {"function": {"name": "update_setting", "arguments": "{bad-json"}},
                        ],
                    }
                },
            )
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "Switched to Cherry Bough."}})

    client_tool = OllamaClient(transport=httpx.MockTransport(tool_handler))
    turn = asyncio.run(client_tool.run_routed_turn("change theme to cherry", [], db))
    assert "Cherry Bough" in turn.content
    assert len(turn.undo_ids) == 1
    assert turn.tool_events[0]["result"]["ok"] is True
    assert turn.tool_events[1]["result"]["ok"] is False
    assert "not editable" in turn.tool_events[1]["result"]["error"]
    assert turn.tool_events[2]["result"]["ok"] is False

    # 3. SSE route formats empty httpx.ReadTimeout("") cleanly into non-empty error event
    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("")

    app = create_app(
        mode="web",
        db_path=tmp_path / "sse.db",
        dictionary_db_path=tmp_path / "sse_dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        ollama_client=OllamaClient(transport=httpx.MockTransport(timeout_handler)),
    )
    tc = TestClient(app)
    r = tc.post("/api/chat/stream", json={"message": "hello there", "session_id": "s1", "mode": "friend"})
    assert r.status_code == 200
    assert "event: error" in r.text
    assert "ReadTimeout" in r.text


# ----------------------------------------------------------------------
# 5. H-01, H-02 & app_web.py — Localhost & Offline Lockdown
# ----------------------------------------------------------------------
def test_h01_h02_localhost_csrf_trusted_host_web_host_and_voice_offline(tmp_path: Path):
    # app_web.py rejects non-loopback hosts unless --allow-lan
    assert app_web.validate_web_host("127.0.0.1") == "127.0.0.1"
    assert app_web.validate_web_host("localhost") == "localhost"
    assert app_web.validate_web_host("::1") == "::1"
    with pytest.raises(ValueError, match="non-loopback"):
        app_web.validate_web_host("0.0.0.0")
    with pytest.raises(ValueError, match="non-loopback"):
        app_web.validate_web_host("192.168.1.25")
    with pytest.raises(ValueError, match="unauthenticated"):
        app_web.validate_web_host("0.0.0.0", allow_lan=True)
    assert (
        app_web.validate_web_host("0.0.0.0", allow_lan=True, lan_auth_token="x" * 32)
        == "0.0.0.0"
    )

    # H-02: LocalVoiceTranscriber defaults strictly to offline_only=True
    vt = LocalVoiceTranscriber(model_dir=tmp_path / "empty_whisper")
    assert vt.offline_only is True

    # H-01: TrustedHostMiddleware & cross-site Origin / Sec-Fetch-Site blocks
    app = create_app(
        mode="web",
        db_path=tmp_path / "lock.db",
        dictionary_db_path=tmp_path / "lock_dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    # DNS rebinding Host header rejected with 400
    r_host = client.get("/api/health", headers={"host": "evil.rebind.example"})
    assert r_host.status_code == 400

    # Cross-site Sec-Fetch-Site mutation blocked with 403
    r_sfs = client.post(
        "/api/tasks",
        json={"title": "CSRF task"},
        headers={"sec-fetch-site": "cross-site"},
    )
    assert r_sfs.status_code == 403

    # Cross-origin Origin header on multipart/JSON POST blocked with 403
    r_org = client.post(
        "/api/tasks",
        json={"title": "CSRF task"},
        headers={"origin": "https://evil.example"},
    )
    assert r_org.status_code == 403

    # Legitimate same-origin localhost Origin matching active Host:port succeeds
    r_ok = client.post(
        "/api/tasks",
        json={"title": "Localhost task"},
        headers={"host": "127.0.0.1:8000", "origin": "http://127.0.0.1:8000", "sec-fetch-site": "same-origin"},
    )
    assert r_ok.status_code == 201
