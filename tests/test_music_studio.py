"""Unit & FastAPI integration tests for Phase 9 Juno Piano & Pocket Orchestra."""

import io
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import parse_juno_sheet, render_sheet_to_wav_bytes


def test_juno_sheet_parser_timings_repeats_triplets_bar_sync_dynamics_and_groups():
    sheet = """
    # Test Pocket Orchestra
    tempo 120
    time 4/4
    group Strings { violin, cello }

    piano:
      @soft
      repeat 2 { C4 D4:0.5 E4:e [C4 E4 G4]:q | }
      tri(C4 D4 E4):1.5 ~ - |

    Strings:
      @bar 3.5
      @loud
      A4:h ~ |

    drums:
      @bar 1
      kick:q snare:q hat:e timpani:e
    """
    parsed = parse_juno_sheet(sheet)
    assert parsed["used_ai"] is False
    assert parsed["bpm"] == 120
    assert parsed["time_sig"] == "4/4"
    assert parsed["groups"] == {"Strings": ["violin", "cello"]}
    assert parsed["warnings"] == []

    # Verify @bar 3.5 in 4/4 starts at beat (3.5 - 1) * 4 = 10.0 across BOTH violin and cello
    string_events = [e for e in parsed["events"] if e["track"] == "Strings"]
    assert len(string_events) == 2
    assert {e["instrument"] for e in string_events} == {"violin", "cello"}
    assert all(abs(e["start_beat"] - 10.0) < 0.001 for e in string_events)
    # `A4:h ~` -> 2 beats + 1 beat sustain = 3.0 beats, @loud velocity >= 0.95
    assert all(abs(e["duration_beats"] - 3.0) < 0.001 for e in string_events)
    assert all(e["velocity"] >= 0.95 for e in string_events)

    # Verify drums parsed kick/snare/hat/timpani
    drum_events = [e for e in parsed["events"] if e["track"] == "drums"]
    assert [e["note"] for e in drum_events] == ["kick", "snare", "hat", "timpani"]


def test_offline_wav_renderer_produces_valid_stereo_pcm16():
    sheet = """
    tempo 110
    time 3/4
    piano: C4:1 E4:1 G4:1 | [C4 E4 G4]:3 |
    flute: @bar 2 G5:2 E5:1 |
    drums: timpani:1 - - |
    """
    wav_bytes, parsed = render_sheet_to_wav_bytes(sheet, sample_rate=16000)
    assert parsed["used_ai"] is False
    assert wav_bytes[:4] == b"RIFF"
    assert wav_bytes[8:12] == b"WAVE"
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() > 16000


def test_phase9_piano_fastapi_crud_wav_export_and_save_to_music_folder(tmp_path: Path):
    music_dir = tmp_path / "music"
    app = create_app(
        mode="web",
        db_path=tmp_path / "piano.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=music_dir,
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    r_tpl = client.get("/api/piano/templates")
    assert r_tpl.status_code == 200
    templates = r_tpl.json()["templates"]
    assert len(templates) >= 4

    r_parse = client.post(
        "/api/piano/parse",
        json={"sheet_code": templates[0]["sheet_code"], "bpm": 90, "time_sig": "4/4"},
    )
    assert r_parse.status_code == 200
    assert r_parse.json()["note_count"] > 20
    assert r_parse.json()["used_ai"] is False

    # Create, update, list, delete composition in SQLite
    r_create = client.post(
        "/api/piano/compositions",
        json={
            "title": "Twilight Etude",
            "sheet_code": "tempo 92\npiano: C4 E4 G4 C5 |",
            "bpm": 92,
            "time_sig": "4/4",
            "mixer": {"piano": {"muted": False, "solo": False, "volume": 0.9, "pan": 0.0}},
        },
    )
    assert r_create.status_code == 201
    comp_id = r_create.json()["composition"]["id"]

    r_patch = client.patch(f"/api/piano/compositions/{comp_id}", json={"title": "Twilight Etude v2", "bpm": 100})
    assert r_patch.status_code == 200
    assert r_patch.json()["composition"]["title"] == "Twilight Etude v2"
    assert r_patch.json()["composition"]["bpm"] == 100

    # Export offline .wav
    r_wav = client.post(
        "/api/piano/export-wav",
        json={"title": "Twilight Etude", "sheet_code": "tempo 100\npiano: C4:1 E4:1 G4:2 |"},
    )
    assert r_wav.status_code == 200
    assert r_wav.headers["content-type"].startswith("audio/wav")
    assert r_wav.content[:4] == b"RIFF"

    # 1-click Save .wav directly into music/ folder -> appears in GET /api/music!
    r_save = client.post(
        "/api/piano/save-to-music",
        json={"title": "Starlight Sketch", "sheet_code": "tempo 108\npiano: C4:1 G4:1 E5:2 |"},
    )
    assert r_save.status_code == 201
    saved = r_save.json()
    assert saved["filename"] == "Starlight Sketch.wav"
    assert (music_dir / "Starlight Sketch.wav").is_file()

    r_music = client.get("/api/music")
    assert r_music.status_code == 200
    assert any(tr["file"] == "Starlight Sketch.wav" for tr in r_music.json()["tracks"])

    assert client.delete(f"/api/piano/compositions/{comp_id}").status_code == 200
