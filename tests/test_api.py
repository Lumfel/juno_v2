"""Integration tests for backend.api (REST routes, {id} params, Undo, Translator, and SSE streaming)."""

import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import OllamaClient


def _make_mock_ollama() -> OllamaClient:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("stream") is True:
            ndjson = "\n".join(
                [
                    json.dumps({"message": {"role": "assistant", "content": "<think>plan</think>Hello"}, "done": False}),
                    json.dumps({"message": {"role": "assistant", "content": " from Juno!"}, "done": True}),
                ]
            )
            return httpx.Response(200, content=ndjson.encode("utf-8"))

        has_tool = any(m.get("role") == "tool" for m in body["messages"])
        if not has_tool:
            return httpx.Response(
                200,
                json={
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "create_task",
                                    "arguments": {
                                        "title": "Test Gantt task",
                                        "start_date": "2026-12-18",
                                        "days": 2,
                                    },
                                }
                            }
                        ],
                    }
                },
            )
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "Added task #1."}})

    return OllamaClient(model="qwen3:4b", transport=httpx.MockTransport(handler))


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.strip().split("\n\n"):
        ev_name = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                ev_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if data_lines:
            events.append((ev_name, json.loads("\n".join(data_lines))))
    return events


def test_rest_crud_ledger_translator_and_undo(tmp_path: Path):
    app = create_app(mode="web", db_path=tmp_path / "api.db", ollama_client=_make_mock_ollama())
    client = TestClient(app)

    # Health & WAL pragma verification
    health = client.get("/api/health").json()
    assert health["mode"] == "web"
    assert health["offline"] is True
    assert health["db_pragmas"]["journal_mode"] == "wal"

    # Settings PUT + Undo
    r = client.put("/api/settings/theme", json={"value": "lantern"})
    assert r.status_code == 200
    assert client.get("/api/settings").json()["settings"]["theme"] == "lantern"
    assert client.post("/api/undo/last").status_code == 200
    assert client.get("/api/settings").json()["settings"]["theme"] == "paul"

    # Tasks CRUD via /{id}
    created = client.post("/api/tasks", json={"title": "Review UI", "start_date": "2026-12-19", "days": 3}).json()
    task_id = created["task"]["id"]
    patched = client.patch(f"/api/tasks/{task_id}", json={"done": True}).json()
    assert patched["task"]["done"] == 1
    deleted = client.delete(f"/api/tasks/{task_id}").json()
    assert deleted["deleted"] is True

    # Ledger record + reverse + summary
    entry = client.post(
        "/api/ledger/entries",
        json={"kind": "expense", "amount_cents": 15000, "description": "Matcha", "template_key": "dining"},
    ).json()["entry"]
    assert client.get("/api/ledger/summary").json()["summary"]["total_expense_cents"] == 15000
    rev = client.post(f"/api/ledger/entries/{entry['id']}/reverse", json={"reason": "refund"}).json()
    assert rev["reversal"]["amount_cents"] == -15000
    assert client.get("/api/ledger/summary").json()["summary"]["total_expense_cents"] == 0

    # Dedicated 0-AI Translator + inline lexicon addition
    tr1 = client.post("/api/translate", json={"text": "Good morning!", "source_lang": "en", "target_lang": "hil"}).json()
    assert tr1["used_ai"] is False
    assert tr1["translated_text"] == "Maayong aga!"

    add_lex = client.post("/api/lexicon", json={"en": "lantern", "tl": "parol", "hil": "parol", "pos": "noun"})
    assert add_lex.status_code == 201
    tr2 = client.post("/api/translate", json={"text": "I see lantern", "source_lang": "en", "target_lang": "hil"}).json()
    assert "parol" in tr2["translated_text"]
    assert tr2["unknown_words"] == []

    # Daily brief endpoint
    brief = client.get("/api/daily-brief").json()
    assert "open_tasks_count" in brief and "ledger" in brief

    # Editable local memory CRUD + FTS5 search
    mem = client.post(
        "/api/memory",
        json={"title": "Quiet hours", "content": "Prefers calm music at night", "tags": "music", "pinned": True},
    )
    assert mem.status_code == 201
    mem_id = mem.json()["note"]["id"]
    upd = client.patch(f"/api/memory/{mem_id}", json={"content": "Prefers Debussy piano at night"})
    assert upd.status_code == 200
    assert "Debussy" in upd.json()["note"]["content"]
    found = client.get("/api/memory", params={"q": "Debussy"}).json()["notes"]
    assert len(found) == 1
    assert client.delete(f"/api/memory/{mem_id}").json()["deleted"] is True


def test_music_scan_and_static_serving(tmp_path: Path):
    music_dir = tmp_path / "music"
    music_dir.mkdir()
    (music_dir / "clair_de_lune.mp3").write_bytes(b"ID3fake-mp3-bytes")
    (music_dir / "notes.txt").write_text("ignore non-audio", encoding="utf-8")

    app = create_app(mode="web", db_path=tmp_path / "music.db", music_dir=music_dir)
    client = TestClient(app)

    res = client.get("/api/music")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] == 1
    track = data["tracks"][0]
    assert track["file"] == "clair_de_lune.mp3"
    assert track["name"] == "clair de lune"
    assert track["url"] == "/music/clair_de_lune.mp3"

    audio_resp = client.get(track["url"])
    assert audio_resp.status_code == 200
    assert audio_resp.content == b"ID3fake-mp3-bytes"


def test_sse_chat_streaming_pure_and_routed_tool(tmp_path: Path):
    for mode in ("web", "desktop"):
        app = create_app(mode=mode, db_path=tmp_path / f"sse_{mode}.db", ollama_client=_make_mock_ollama())
        client = TestClient(app)

        # Pure chat SSE streaming with <think> stripped
        pure_resp = client.post(
            "/api/chat/stream",
            json={"message": "Hey Juno, how is the night?", "session_id": "s1", "mode": "friend"},
        )
        assert pure_resp.status_code == 200
        assert pure_resp.headers["content-type"].startswith("text/event-stream")
        pure_events = _parse_sse(pure_resp.text)
        tokens = "".join(data["delta"] for name, data in pure_events if name == "token")
        done_ev = [data for name, data in pure_events if name == "done"][0]
        assert tokens == "Hello from Juno!"
        assert done_ev["intent"] == "pure_chat"
        assert done_ev["content"] == "Hello from Juno!"

        # Routed workspace tool SSE streaming + Undo ID returned
        tool_resp = client.post(
            "/api/chat/stream",
            json={"message": "Add a task to test Gantt tomorrow", "session_id": "s1", "mode": "friend"},
        )
        assert tool_resp.status_code == 200
        tool_events = _parse_sse(tool_resp.text)
        tool_calls = [data for name, data in tool_events if name == "tool"]
        done_tool = [data for name, data in tool_events if name == "done"][0]
        assert len(tool_calls) == 1
        assert tool_calls[0]["tool"] == "create_task"
        assert len(done_tool["undo_ids"]) == 1
        assert len(client.get("/api/tasks").json()["tasks"]) == 1

        # Chat history persisted and searchable via FTS5
        search = client.get("/api/chats/search", params={"q": "Juno"}).json()
        assert len(search["results"]) >= 1


def test_background_3d_settings_persistence_and_validation(tmp_path: Path):
    """Phase 3: Background 3D mode, shape, scale, spread, and opacity persist & clamp cleanly."""
    app = create_app(mode="web", db_path=tmp_path / "bg3d.db")
    client = TestClient(app)

    defaults = client.get("/api/settings").json()["settings"]
    assert defaults["bg_3d_mode"] == "juno_3d"
    assert defaults["bg_3d_scale"] == 1.0
    assert defaults["bg_3d_spread"] == 1.0
    assert defaults["bg_3d_opacity"] == 0.65

    assert client.put("/api/settings/bg_3d_mode", json={"value": "custom_shape"}).status_code == 200
    assert client.put("/api/settings/bg_3d_shape", json={"value": "torus"}).status_code == 200
    assert client.put("/api/settings/bg_3d_scale", json={"value": 1.65}).status_code == 200
    assert client.put("/api/settings/bg_3d_spread", json={"value": 2.25}).status_code == 200
    assert client.put("/api/settings/bg_3d_opacity", json={"value": 0.45}).status_code == 200

    # Out-of-range numeric values clamp safely
    r_clamp = client.put("/api/settings/bg_3d_spread", json={"value": 99.0})
    assert r_clamp.status_code == 200
    assert r_clamp.json()["setting"]["value"] == 2.5

    # Invalid mode/shape rejected with 400
    assert client.put("/api/settings/bg_3d_mode", json={"value": "invalid_mode"}).status_code == 400
    assert client.put("/api/settings/bg_3d_shape", json={"value": "cube"}).status_code == 400

    saved = client.get("/api/settings").json()["settings"]
    assert saved["bg_3d_mode"] == "custom_shape"
    assert saved["bg_3d_shape"] == "torus"
    assert saved["bg_3d_scale"] == 1.65
    assert saved["bg_3d_spread"] == 2.5
    assert saved["bg_3d_opacity"] == 0.45
