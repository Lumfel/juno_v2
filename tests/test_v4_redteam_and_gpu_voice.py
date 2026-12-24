"""Regression & feature tests for Red-Team V4 fixes and CUDA/warm-cache Voice STT & TTS."""

from __future__ import annotations

import io
import sys
import time
import types
import wave
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core.decks import _sanitize_css_color, normalize_element
from backend.core.tts import OfflineTTSEngine
from backend.core.voice import LocalVoiceTranscriber


def _make_wav_bytes(duration_ms: int = 80, sample_rate: int = 16000) -> bytes:
    n_frames = max(160, int(sample_rate * (duration_ms / 1000.0)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)
    return buf.getvalue()


# ----------------------------------------------------------------------
# 1. Red-Team V4: CSS Color Sanitization (decks.py + API)
# ----------------------------------------------------------------------
def test_v4_css_color_sanitization_blocks_injection(tmp_path: Path):
    evil = "#fff; background-image: url(https://attacker.example/p.gif)"
    assert _sanitize_css_color(evil, "#111111") == "#111111"
    assert _sanitize_css_color("red; position:fixed", "") == ""
    assert _sanitize_css_color("url(https://evil.example/x)", "#000000") == "#000000"
    assert _sanitize_css_color("#abc", "") == "#abc"
    assert _sanitize_css_color("#1E3A5F", "") == "#1E3A5F"
    assert _sanitize_css_color("#1E3A5FCC", "") == "#1E3A5FCC"
    assert _sanitize_css_color("transparent", "#000") == "transparent"
    assert _sanitize_css_color("rgba(15, 23, 42, 0.85)", "") == "rgba(15, 23, 42, 0.85)"
    assert _sanitize_css_color("rgb(999, 0, 0)", "#000") == "#000"

    norm_shape = normalize_element(
        {
            "kind": "shape",
            "text": "x",
            "fill": evil,
            "stroke": evil,
            "text_color": evil,
        }
    )
    assert "url(" not in norm_shape["fill"]
    assert "url(" not in norm_shape["stroke"]
    assert "url(" not in norm_shape["text_color"]
    assert ";" not in norm_shape["text_color"]

    app = create_app(
        mode="web",
        db_path=tmp_path / "v4.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)
    res = client.post(
        "/api/decks",
        json={
            "title": "CSS Guard Deck",
            "slides": [
                {
                    "id": "s1",
                    "layout": "blank",
                    "background": {"color": evil, "gradient": "linear-gradient(red,blue); background:url(https://x)"},
                    "elements": [
                        {
                            "id": "sh1",
                            "kind": "shape",
                            "shape_kind": "rounded",
                            "text": "Hello",
                            "fill": evil,
                            "stroke": evil,
                            "text_color": evil,
                        },
                        {
                            "id": "tx1",
                            "kind": "text",
                            "text": "Body",
                            "color": evil,
                            "bg_color": evil,
                        },
                    ],
                }
            ],
        },
    )
    assert res.status_code == 201
    slide = res.json()["deck"]["slides"][0]
    assert slide["background"]["color"] == ""
    assert slide["background"]["gradient"] == ""
    for el in slide["elements"]:
        for field in ("fill", "stroke", "text_color", "color", "bg_color"):
            val = el.get(field, "")
            assert ";" not in val and "url(" not in val.lower()


# ----------------------------------------------------------------------
# 2. Red-Team V4: Offline MediaEmbedModal & Zero Drive Path Literals
# ----------------------------------------------------------------------
def test_v4_offline_media_modal_and_no_drive_literals():
    root = Path(__file__).resolve().parents[1]
    media_modal = (root / "frontend" / "src" / "components" / "slides" / "MediaEmbedModal.svelte").read_text(
        encoding="utf-8"
    )
    assert "fetch(" not in media_modal

    checked_files = [
        root / "backend" / "core" / "system_fonts.py",
        root / "backend" / "api" / "routes.py",
        root / "frontend" / "src" / "App.svelte",
        root / "frontend" / "src" / "components" / "PoemBox.svelte",
        root / "frontend" / "src" / "lib" / "musicPlayer.ts",
        root / "frontend" / "src" / "lib" / "themes.ts",
    ]
    for fp in checked_files:
        content = fp.read_text(encoding="utf-8")
        assert "G:\\" not in content, f"Found G:\\ literal in {fp}"
        assert "C:\\" not in content, f"Found C:\\ literal in {fp}"


# ----------------------------------------------------------------------
# 3. GPU Voice STT: CUDA -> CPU Fallback, Warm Cache & Idle/Manual Unload
# ----------------------------------------------------------------------
def test_voice_cuda_to_cpu_fallback_and_warm_cache(tmp_path: Path, monkeypatch: Any):
    model_dir = tmp_path / "whisper"
    (model_dir / "small").mkdir(parents=True, exist_ok=True)
    (model_dir / "small" / "model.bin").write_bytes(b"fake-ct2-model")

    init_calls: list[tuple[str, str]] = []

    class FakeSegment:
        def __init__(self, text: str) -> None:
            self.text = text

    class FakeInfo:
        language = "en"

    class FakeWhisperModel:
        def __init__(self, _src: str, *, device: str, compute_type: str, **_kwargs: Any) -> None:
            init_calls.append((device, compute_type))
            if device == "cuda":
                raise RuntimeError("Simulated CUDA DLL / OOM init error")
            self.device = device
            self.compute_type = compute_type

        def transcribe(self, _pcm: Any, **_kwargs: Any):
            return [FakeSegment("hello from juno")], FakeInfo()

    fake_mod = types.SimpleNamespace(WhisperModel=FakeWhisperModel)
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_mod)
    monkeypatch.setattr("backend.core.voice.detect_ctranslate2_cuda", lambda: True)

    vt = LocalVoiceTranscriber(
        model_size="small",
        model_dir=model_dir,
        unload_after=False,
        idle_unload_seconds=0.12,
        device_preference="auto",
        offline_only=True,
    )
    wav_bytes = _make_wav_bytes()

    # 1st call: tries cuda int8_float16 -> cuda float16 -> falls back cleanly to cpu int8
    r1 = vt.transcribe_bytes(wav_bytes)
    assert r1.text == "hello from juno"
    assert r1.device == "cpu"
    assert r1.compute_type == "int8"
    assert init_calls == [("cuda", "int8_float16"), ("cuda", "float16"), ("cpu", "int8")]
    assert vt.get_status()["model_warm"] is True

    # Switch preference to cpu -> unloads warm model, then warm-caches on CPU
    vt.set_device_preference("cpu")
    assert vt.get_status()["model_warm"] is False
    init_calls.clear()

    r2 = vt.transcribe_bytes(wav_bytes)
    r3 = vt.transcribe_bytes(wav_bytes)
    assert r2.text == "hello from juno"
    assert r3.text == "hello from juno"
    # Loaded once and reused from warm cache on 2nd utterance
    assert init_calls == [("cpu", "int8")]
    assert vt.get_status()["model_warm"] is True

    # Idle timer auto-unloads after ~0.12s
    time.sleep(0.25)
    assert vt.get_status()["model_warm"] is False

    # Manual unload after warming again
    vt.transcribe_bytes(wav_bytes)
    assert vt.get_status()["model_warm"] is True
    assert vt.unload() is True
    assert vt.get_status()["model_warm"] is False
    assert vt.unload() is False


def test_voice_runtime_cuda_error_retries_on_cpu(tmp_path: Path, monkeypatch: Any):
    model_dir = tmp_path / "whisper"
    (model_dir / "small").mkdir(parents=True, exist_ok=True)
    (model_dir / "small" / "model.bin").write_bytes(b"fake-ct2-model")

    class FakeSegment:
        def __init__(self, text: str) -> None:
            self.text = text

    class FakeInfo:
        language = "en"

    class RuntimeFailCudaModel:
        def __init__(self, _src: str, *, device: str, compute_type: str, **_kwargs: Any) -> None:
            self.device = device
            self.compute_type = compute_type

        def transcribe(self, _pcm: Any, **_kwargs: Any):
            if self.device == "cuda":
                raise RuntimeError("CUDA out of memory during inference")
            return [FakeSegment("cpu fallback ok")], FakeInfo()

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=RuntimeFailCudaModel))
    monkeypatch.setattr("backend.core.voice.detect_ctranslate2_cuda", lambda: True)

    vt = LocalVoiceTranscriber(
        model_size="small",
        model_dir=model_dir,
        unload_after=False,
        idle_unload_seconds=60.0,
        device_preference="cuda",
        offline_only=True,
    )
    try:
        res = vt.transcribe_bytes(_make_wav_bytes())
        assert res.text == "cpu fallback ok"
        assert res.device == "cpu"
        assert res.compute_type == "int8"
    finally:
        vt.unload()


# ----------------------------------------------------------------------
# 4. TTS Warm Cache + CUDA Fallback & API Settings / Unload Endpoints
# ----------------------------------------------------------------------
def test_tts_warm_cache_and_voice_api_controls(tmp_path: Path, monkeypatch: Any):
    tts_dir = tmp_path / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    fake_onnx = tts_dir / "en_US-lessac-medium.onnx"
    fake_onnx.write_bytes(b"fake-onnx-model")

    load_calls: list[bool] = []

    class FakePiperVoice:
        @classmethod
        def load(cls, _path: str, *, config_path: str | None = None, use_cuda: bool = False):
            load_calls.append(use_cuda)
            if use_cuda:
                raise RuntimeError("Simulated ONNX CUDA provider failure")
            return cls()

        def synthesize(self, _text: str, wav_file: wave.Wave_write) -> None:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(b"\x01\x00" * 160)

    fake_piper_pkg = types.ModuleType("piper")
    fake_piper_voice = types.ModuleType("piper.voice")
    fake_piper_voice.PiperVoice = FakePiperVoice  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "piper", fake_piper_pkg)
    monkeypatch.setitem(sys.modules, "piper.voice", fake_piper_voice)
    monkeypatch.setattr(OfflineTTSEngine, "is_cuda_available", staticmethod(lambda: True))

    tts = OfflineTTSEngine(model_dir=tts_dir, device_preference="auto", idle_unload_seconds=60.0)
    try:
        r1 = tts.synthesize("Hello world")
        r2 = tts.synthesize("Second sentence")
        assert r1["engine"] == "piper_onnx"
        assert r2["engine"] == "piper_onnx"
        # Tried CUDA once, fell back to CPU once, then reused cached voice on 2nd call
        assert load_calls == [True, False]
        assert tts.get_status()["model_warm"] is True
        assert tts.unload() is True
        assert tts.get_status()["model_warm"] is False
    finally:
        tts.unload()

    # API integration for voice_device setting + POST /api/voice/unload
    app = create_app(
        mode="web",
        db_path=tmp_path / "api_voice.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        whisper_dir=tmp_path / "whisper",
        tts_dir=tts_dir,
    )
    client = TestClient(app)
    bad = client.put("/api/settings/voice_device", json={"value": "tpu"})
    assert bad.status_code == 400

    ok = client.put("/api/settings/voice_device", json={"value": "cpu"})
    assert ok.status_code == 200
    st = client.get("/api/voice/status").json()
    assert st["device_preference"] == "cpu"
    assert st["active_device"] == "cpu"
    assert "cuda_available" in st
    assert "model_warm" in st

    un = client.post("/api/voice/unload")
    assert un.status_code == 200
    assert un.json()["status"]["model_warm"] is False
