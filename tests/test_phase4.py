"""Unit & integration tests for Phase 4 (CPU faster-whisper voice, reminder ticker, & pystray)."""

import io
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import JunoDatabase, LocalVoiceTranscriber, ReminderTicker


def _make_dummy_wav_bytes(duration_ms: int = 200, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    n_samples = int(sample_rate * (duration_ms / 1000.0))
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_samples)
    return buf.getvalue()


def test_voice_transcriber_enforces_cpu_int8_and_edit_before_send(tmp_path: Path):
    captured: list[tuple[int, str | None]] = []

    def fake_transcribe(raw: bytes, language: str | None) -> tuple[str, str]:
        captured.append((len(raw), language))
        return ("Remind me to back up Juno tonight", language or "en")

    voice = LocalVoiceTranscriber(
        model_size="small",
        model_dir=tmp_path / "whisper_models",
        unload_after=True,
        device_preference="cpu",
        transcribe_override=fake_transcribe,
    )
    status = voice.get_status()
    assert status["device"] == "cpu"
    assert status["compute_type"] == "int8"
    assert status["vram_mb"] == 0
    assert status["unload_after"] is True
    assert status["model_size"] == "small"

    app = create_app(
        mode="desktop",
        db_path=tmp_path / "voice.db",
        music_dir=tmp_path / "music",
        voice_transcriber=voice,
    )
    client = TestClient(app)

    st = client.get("/api/voice/status")
    assert st.status_code == 200
    assert st.json()["vram_mb"] == 0

    wav = _make_dummy_wav_bytes()
    resp = client.post(
        "/api/voice/transcribe",
        files={"audio": ("clip.wav", wav, "audio/wav")},
        data={"language": "en"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["text"] == "Remind me to back up Juno tonight"
    assert data["device"] == "cpu"
    assert data["compute_type"] == "int8"
    assert len(captured) == 1 and captured[0][0] == len(wav)


def test_reminder_ticker_fires_due_reminders_once_and_exposes_notifications(tmp_path: Path):
    db = JunoDatabase(tmp_path / "reminders.db")
    fired_events: list[dict] = []

    due = db.create_reminder("Stretch and drink water", "2026-12-16T08:00")
    future = db.create_reminder("Tomorrow standup", "2026-12-17T09:00")

    ticker = ReminderTicker(db, interval_seconds=5.0, on_due=fired_events.append)

    first_batch = ticker.check_due_once(now_iso="2026-12-16T08:05:00")
    assert len(first_batch) == 1
    assert first_batch[0]["id"] == due["id"]
    assert len(fired_events) == 1

    # Running again must NOT duplicate already-notified reminders
    second_batch = ticker.check_due_once(now_iso="2026-12-16T08:10:00")
    assert second_batch == []

    # Future reminder remains unnotified until its due_at arrives
    future_row = db.get_reminder(future["id"])
    assert future_row is not None and future_row["notified"] == 0

    third_batch = ticker.check_due_once(now_iso="2026-12-17T09:01:00")
    assert len(third_batch) == 1
    assert third_batch[0]["id"] == future["id"]


def test_pystray_and_faster_whisper_installed_in_venv():
    import faster_whisper
    import pystray

    assert hasattr(faster_whisper, "WhisperModel")
    assert hasattr(pystray, "Icon")


def test_desktop_bridge_close_exits_by_default_and_pauses_audio_on_tray_hide():
    from app_desktop import DesktopWindowBridge, silence_window_audio

    class FakeTray:
        active = True

        def __init__(self) -> None:
            self.notified: list[tuple[str, str]] = []

        def notify(self, title: str, message: str) -> bool:
            self.notified.append((title, message))
            return True

    class FakeWindow:
        title = "Juno"

        def __init__(self) -> None:
            self.hidden = False
            self.destroyed = False
            self.scripts: list[str] = []

        def evaluate_js(self, script: str) -> bool:
            self.scripts.append(script)
            return True

        def hide(self) -> None:
            self.hidden = True

        def destroy(self) -> None:
            self.destroyed = True

    tray = FakeTray()
    win = FakeWindow()
    quit_calls: list[bool] = []
    bridge = DesktopWindowBridge(
        frameless=True,
        close_to_tray=False,
        on_quit=lambda: quit_calls.append(True),
        tray_ref=tray,  # type: ignore[arg-type]
    )
    bridge.attach(win)  # type: ignore[arg-type]

    # Default close_to_tray=False -> clicking X performs full quit, NOT hide to tray
    assert bridge.get_window_state()["close_to_tray"] is False
    bridge.close()
    assert quit_calls == [True]
    assert win.hidden is False

    # Opt-in close_to_tray=True -> clicking X hides to tray AND pauses audio
    bridge.set_close_to_tray(True)
    assert bridge.get_window_state()["close_to_tray"] is True
    res = bridge.close()
    assert res["hidden"] is True
    assert win.hidden is True
    assert any("__junoPauseAudio" in s for s in win.scripts)

    # Full audio shutdown hook releases audio source safely
    assert silence_window_audio(win, release=True) is True
    assert any("__junoShutdownAudio" in s and "el.load()" in s for s in win.scripts)


def test_pythonw_windowless_stdio_guard_and_uvicorn_config(tmp_path: Path, monkeypatch):
    import sys
    import uvicorn
    from app_desktop import ensure_windowless_stdio

    log_file = tmp_path / "desktop.log"
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)

    ensure_windowless_stdio(log_file)
    assert sys.stdout is not None
    assert sys.stderr is not None

    app = create_app(mode="desktop", db_path=tmp_path / "stdio.db", music_dir=tmp_path / "music")
    cfg = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", use_colors=False, log_config=None)
    assert cfg.use_colors is False


