"""Unit & API tests for Phase 4 Hybrid Offline TTS, Prosody Engine & Path Containment."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core.tts import (
    OfflineTTSEngine,
    normalize_text_for_tts,
    resolve_tts_model_path,
    split_prosody_clauses,
)


def test_tts_text_normalizer_markdown_abbreviations_currency_and_numbers():
    raw = (
        "# Chapter 1\n"
        "Dr. Rivera paid $42.50 & ₱1,250 for the 1st edition in 2026 (approx. 85% off).\n\n"
        "```python\nprint('secret code block')\n```\n"
        "Read [the API guide](https://example.com/api), e.g. **bold** vs. `inline`."
    )
    norm = normalize_text_for_tts(raw)
    assert "```" not in norm
    assert "secret code block" not in norm
    assert "https://example.com" not in norm
    assert "Doctor Rivera" in norm
    assert "forty two dollars and fifty cents" in norm
    assert "one thousand two hundred fifty pesos" in norm
    assert "first edition" in norm
    assert "twenty twenty six" in norm
    assert "approximately eighty five percent" in norm
    assert "the A P I guide" in norm
    assert "for example bold versus inline" in norm


def test_tts_prosody_clause_splitter_and_pause_hints():
    text = (
        "Are you ready for the quiet evening? "
        "Yes! Let us review the schedule carefully, step by step, "
        "so every single chapter flows smoothly without rushing through the finale.\n\n"
        "(Take a slow breath.) All done."
    )
    clauses = split_prosody_clauses(text, base_rate=1.0)
    assert len(clauses) >= 4
    assert clauses[0].pitch_hint == "rising"
    assert clauses[0].pause_ms >= 400
    assert any(c.pitch_hint == "emphatic" for c in clauses)
    assert any(c.pitch_hint == "aside" and c.rate_scale < 1.0 for c in clauses)
    # Paragraph boundary pause is noticeably longer than comma pause
    assert any(c.pause_ms >= 560 for c in clauses)
    assert all(c.est_duration_ms >= 260 for c in clauses)


def test_tts_canonical_path_containment_rejects_traversal_and_symlink_escape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    tts_dir = tmp_path / "models" / "tts"
    tts_dir.mkdir(parents=True)
    valid_voice = tts_dir / "en_US-lessac-medium.onnx"
    valid_voice.write_bytes(b"FAKE_ONNX_HEADER")

    nested_dir = tts_dir / "piper"
    nested_dir.mkdir()
    nested_voice = nested_dir / "juno.onnx"
    nested_voice.write_bytes(b"FAKE_ONNX_HEADER")

    # Valid models inside models/tts/ resolve cleanly
    assert resolve_tts_model_path("en_US-lessac-medium.onnx", tts_dir) == valid_voice.resolve()
    assert resolve_tts_model_path("piper/juno.onnx", tts_dir) == nested_voice.resolve()

    # Outside file for traversal / symlink tests
    outside = tmp_path / "escape.onnx"
    outside.write_bytes(b"OUTSIDE")

    with pytest.raises(ValueError):
        resolve_tts_model_path("../escape.onnx", tts_dir)
    with pytest.raises(ValueError):
        resolve_tts_model_path(str(outside), tts_dir)
    with pytest.raises(ValueError):
        resolve_tts_model_path("en_US-lessac-medium.onnx\x00.txt", tts_dir)
    with pytest.raises(ValueError):
        resolve_tts_model_path("notes.txt", tts_dir)

    # Test real OS symlink when permitted, otherwise simulate a symlink resolving outside models/tts/
    symlink_path = tts_dir / "evil_link.onnx"
    created_os_symlink = False
    try:
        os.symlink(outside, symlink_path)
        created_os_symlink = True
    except OSError:
        symlink_path.write_bytes(b"SIMULATED_SYMLINK")
        orig_resolve = Path.resolve

        def _fake_resolve(self: Path, strict: bool = False) -> Path:
            if self.name == "evil_link.onnx":
                return orig_resolve(outside, strict=strict)
            return orig_resolve(self, strict=strict)

        monkeypatch.setattr(Path, "resolve", _fake_resolve)

    with pytest.raises(ValueError):
        resolve_tts_model_path("evil_link.onnx", tts_dir)

    engine = OfflineTTSEngine(model_dir=tts_dir)
    listed_ids = [m["id"] for m in engine.list_local_models()]
    assert "evil_link.onnx" not in listed_ids
    assert "en_US-lessac-medium.onnx" in listed_ids
    assert created_os_symlink or symlink_path.exists()


def test_tts_fastapi_endpoints_fallback_and_settings_validation(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "tts_api.db",
        tts_dir=tmp_path / "models" / "tts",
    )
    client = TestClient(app)

    status = client.get("/api/voice/tts/status")
    assert status.status_code == 200
    st = status.json()
    assert st["offline"] is True
    assert st["vram_mb"] == 0
    assert st["active_engine"] == "browser_speech"

    synth = client.post(
        "/api/voice/tts",
        json={"text": "Hello Dr. Juno! Total is $15.00.", "rate": 1.1},
    )
    assert synth.status_code == 200
    payload = synth.json()
    assert payload["engine"] == "browser_speech"
    assert payload["used_ai"] is False
    assert "Doctor Juno" in payload["normalized_text"]
    assert "fifteen dollars" in payload["normalized_text"]
    assert len(payload["clauses"]) >= 2

    # Traversal voice name returns HTTP 400
    bad_voice = client.post(
        "/api/voice/tts",
        json={"text": "Hi", "voice": "../../windows/system32/cmd.exe"},
    )
    assert bad_voice.status_code == 400

    # Cross-app dictation hotkey & tts_rate validation
    assert client.put("/api/settings/cross_app_dictation_enabled", json={"value": True}).status_code == 200
    assert client.put("/api/settings/cross_app_dictation_hotkey", json={"value": "ctrl+alt+j"}).status_code == 200
    assert client.put("/api/settings/cross_app_dictation_hotkey", json={"value": "win+r"}).status_code == 400
    assert client.put("/api/settings/tts_rate", json={"value": 1.25}).status_code == 200


def test_voice_wav_decoder_bypasses_pyav_and_resamples_stereo_to_16k():
    """Regression test: WAV decoding uses stdlib wave + numpy (avoids PyAV metadata_errors crash)."""
    import io
    import struct
    import wave

    from backend.core.voice import _decode_audio_bytes_to_float32_16k

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(32000)
        # 0.25s stereo @ 32 kHz -> should resample cleanly to ~4000 mono 16 kHz float32 samples
        frames = b"".join(struct.pack("<hh", 8192, -8192) for _ in range(8000))
        wf.writeframes(frames)

    pcm = _decode_audio_bytes_to_float32_16k(buf.getvalue(), suffix=".wav")
    assert pcm.ndim == 1
    assert abs(len(pcm) - 4000) <= 2
    assert float(pcm.max()) <= 1.0 and float(pcm.min()) >= -1.0
