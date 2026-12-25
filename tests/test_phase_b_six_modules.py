"""Comprehensive Verification Suite for Phase B (All 6 Modules).

Covers:
1. Active-Tab Focus & Resource Scheduler + SQLite WAL checkpoint/release.
2. Main Settings `particles_3d_enabled` toggle & canvas unmounting.
3. Offline MuseScore-compatible MusicXML 4.0 generator + OSMD SVG engraving (0 native .node binaries).
4. Piano Row-by-Row Orchestration Grid, section grouping & floating music note pop-outs.
5. Versh-Style Songwriting Mode under Juno Word (sections, chords, syllables, rhymes, alternates, memos, exports).
6. Clean Exit, G:\\ drive release (WebView2 off G:\\, POST /api/system/shutdown, Exit Confirmation Modal).
"""

from __future__ import annotations

import threading
import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi.testclient import TestClient

import app_desktop
from backend.api import create_app
from backend.core import (
    JunoDatabase,
    OfflineDictionary,
    SongsService,
    count_line_syllables,
    find_offline_rhymes,
    generate_musicxml_4,
    rows_to_sheet_code,
    sheet_code_to_rows,
)

ROOT = Path(__file__).resolve().parent.parent


# ----------------------------------------------------------------------
# Module 1 & 2: Active-Tab Focus Scheduler, 3D Particles Toggle & SQLite Cleanup
# ----------------------------------------------------------------------
def test_m1_m2_scheduler_particles_toggle_and_sqlite_checkpoint(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "m1.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
    )
    with TestClient(app) as client:
        s0 = client.get("/api/settings").json()["settings"]
        assert s0["particles_3d_enabled"] is True
        assert "musescore_exe_path" in s0

        res = client.put("/api/settings/particles_3d_enabled", json={"value": False})
        assert res.status_code == 200
        assert client.get("/api/settings").json()["settings"]["particles_3d_enabled"] is False

    # Direct WAL checkpoint & release
    db = JunoDatabase(tmp_path / "m1.db")
    cp = db.checkpoint_and_release()
    assert "error" not in cp
    assert cp["busy"] == 0

    d = OfflineDictionary(tmp_path / "dict.db")
    dcp = d.checkpoint_and_release()
    assert "error" not in dcp
    assert dcp["busy"] == 0

    # Frontend scheduler & complete canvas unmounting when particles3dEnabled=false
    sched_src = (ROOT / "frontend" / "src" / "lib" / "engineScheduler.ts").read_text(encoding="utf-8")
    assert "visibilitychange" in sched_src
    assert "releaseAllMediaStreams" in sched_src
    assert "shutdownAll" in sched_src

    app_src = (ROOT / "frontend" / "src" / "App.svelte").read_text(encoding="utf-8")
    assert "{#if particles3dEnabled}" in app_src
    assert "teardownVisualEngines" in app_src
    assert "particles_3d_enabled" in app_src


# ----------------------------------------------------------------------
# Module 3 & 4: MusicXML 4.0, Row-by-Row Orchestration & Floating Note Pop-Outs
# ----------------------------------------------------------------------
def test_m3_m4_musicxml4_row_grid_and_note_popouts(tmp_path: Path):
    rows = [
        {
            "id": "r1",
            "name": "Piano",
            "instrument": "piano",
            "section": "keys",
            "bars": ["[C4 E4 G4]:2 G4:2", "A4:4"],
        },
        {
            "id": "r2",
            "name": "Violin",
            "instrument": "violin",
            "section": "strings",
            "bars": ["E5:3 ~:2", "C5:3"],  # crosses barline -> must emit <tie> / <tied>
        },
        {
            "id": "r3",
            "name": "Cello",
            "instrument": "cello",
            "section": "strings",
            "bars": ["C3:4", "A2:4"],
        },
        {
            "id": "r4",
            "name": "Drums",
            "instrument": "drums",
            "section": "percussion",
            "bars": ["kick snare kick snare", "timpani:2 -"],
        },
    ]

    sheet = rows_to_sheet_code(rows, bpm=92, time_sig="4/4")
    assert "tempo 92" in sheet
    assert "@bar 1" in sheet and "@bar 2" in sheet

    # Round-trip sheet -> rows
    extracted = sheet_code_to_rows(sheet, bpm=92, time_sig="4/4")
    assert len(extracted) == 4
    assert any(r["instrument"] == "violin" and r["section"] == "strings" for r in extracted)

    # MusicXML 4.0 generation + strict XML parse validation
    xml_res = generate_musicxml_4(sheet, title="Orchestra Spec", bpm=92, time_sig="4/4", rows=rows)
    xml_str = xml_res["musicxml"]
    assert '<score-partwise version="4.0">' in xml_str
    assert "<group-symbol>bracket</group-symbol>" in xml_str
    assert "<chord/>" in xml_str
    assert '<tie type="start"/>' in xml_str
    assert '<tied type="start"/>' in xml_str
    assert "<unpitched>" in xml_str
    assert "<sign>F</sign><line>4</line>" in xml_str  # Cello bass clef

    # Ensure well-formed XML (strip DOCTYPE for stdlib ET.fromstring)
    clean_xml = "\n".join(ln for ln in xml_str.splitlines() if not ln.startswith("<!DOCTYPE"))
    root = ET.fromstring(clean_xml)
    assert root.tag == "score-partwise"
    assert root.attrib.get("version") == "4.0"
    assert len(root.findall("part")) == 4

    # Single-part filter
    solo_xml = generate_musicxml_4(sheet, title="Violin Part", bpm=92, time_sig="4/4", rows=rows, part_filter="Violin")
    assert solo_xml["rendered_parts"] == ["Violin"]

    # End-to-end API endpoints
    app = create_app(
        mode="web",
        db_path=tmp_path / "m34.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
    )
    with TestClient(app) as client:
        r_comp = client.post("/api/piano/rows-to-sheet", json={"rows": rows, "bpm": 92, "time_sig": "4/4"})
        assert r_comp.status_code == 200
        assert r_comp.json()["parsed"]["note_count"] > 0

        r_xml = client.post("/api/piano/musicxml", json={"title": "Test", "sheet_code": sheet, "rows": rows})
        assert r_xml.status_code == 200
        assert '<score-partwise version="4.0">' in r_xml.json()["musicxml"]

        r_dl = client.post("/api/piano/export-musicxml", json={"title": "Test", "sheet_code": sheet, "rows": rows})
        assert r_dl.status_code == 200
        assert ".musicxml" in r_dl.headers.get("content-disposition", "")

        # Persisted rows on composition CRUD
        r_save = client.post(
            "/api/piano/compositions",
            json={"title": "Row Saved", "sheet_code": sheet, "bpm": 92, "time_sig": "4/4", "rows": rows},
        )
        assert r_save.status_code == 201
        assert len(r_save.json()["composition"]["rows"]) == 4

    # Verify zero native .node binaries inside opensheetmusicdisplay
    osmd_dir = ROOT / "frontend" / "node_modules" / "opensheetmusicdisplay"
    assert osmd_dir.is_dir()
    assert list(osmd_dir.rglob("*.node")) == []

    # Verify floating musical note pop-outs & row-by-row grid in frontend
    twinkle_src = (ROOT / "frontend" / "src" / "lib" / "audio" / "TwinkleCanvas.ts").read_text(encoding="utf-8")
    for glyph in ("♩", "♪", "♫", "♬"):
        assert glyph in twinkle_src
    piano_src = (ROOT / "frontend" / "src" / "components" / "PianoStudioView.svelte").read_text(encoding="utf-8")
    assert "Row-by-Row Orchestration" in piano_src
    assert "SheetMusicEngraver" in piano_src
    assert "liveChordReadout" in piano_src


# ----------------------------------------------------------------------
# Module 5: Versh-Style Songwriting Mode under Juno Word
# ----------------------------------------------------------------------
def test_m5_versh_songwriting_mode_backend_and_frontend(tmp_path: Path):
    # Pure-algorithm syllable counting (ignoring [Chord] tags)
    assert count_line_syllables("[C]Soft blue [G]harbor in the [Am]rain") == 7
    assert count_line_syllables("[F]Starlight [G]melody") == 5

    # Offline rhyme lookup
    d = OfflineDictionary(tmp_path / "dict.db")
    rh = find_offline_rhymes("night", d)
    assert rh["used_ai"] is False
    assert rh["syllables"] == 1
    assert "light" in rh["perfect"] or "bright" in rh["perfect"]

    # End-to-end /api/songs CRUD, alternate takes, memos on disk, exports
    app = create_app(
        mode="web",
        db_path=tmp_path / "m5.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
    )
    with TestClient(app) as client:
        r_create = client.post("/api/songs", json={"title": "Midnight Harbor", "key_sig": "G", "bpm": 84, "capo": 2})
        assert r_create.status_code == 201
        song = r_create.json()["song"]
        song_id = int(song["id"])
        assert song["key_sig"] == "G"
        assert len(song["sections"]) >= 3

        # Update with alternate takes
        secs = song["sections"]
        secs[0]["lines"][0]["alternates"] = ["[G]Golden lantern in the [D]rain"]
        secs[0]["lines"][0]["active_alt"] = 0
        r_upd = client.patch(f"/api/songs/{song_id}", json={"sections": secs})
        assert r_upd.status_code == 200
        assert r_upd.json()["song"]["sections"][0]["lines"][0]["active_alt"] == 0

        # Upload per-section voice memo -> saved on disk (not SQLite blob)
        r_memo = client.post(
            f"/api/songs/{song_id}/memos",
            data={"section_id": secs[0]["id"], "label": "Verse 1 Hum", "duration_s": "4.2"},
            files={"audio": ("take1.wav", b"RIFF\x24\x00\x00\x00WAVEfmt ", "audio/wav")},
        )
        assert r_memo.status_code == 201
        memo = r_memo.json()["memo"]
        assert memo["url"].startswith("/media/song_memos/")
        assert (tmp_path / "media" / "song_memos" / memo["filename"]).is_file()

        # Rhyme endpoint
        r_rh = client.get("/api/songs/rhymes?word=rain")
        assert r_rh.status_code == 200
        assert "train" in r_rh.json()["perfect"] or "pain" in r_rh.json()["perfect"]

        # Markdown & JSON exports
        r_md = client.get(f"/api/songs/{song_id}/export?format=md")
        assert r_md.status_code == 200
        assert "# Midnight Harbor" in r_md.text
        assert "Golden lantern" in r_md.text

        r_js = client.get(f"/api/songs/{song_id}/export?format=json")
        assert r_js.status_code == 200
        assert r_js.json()["title"] == "Midnight Harbor"

        # Delete memo removes file from disk
        r_dm = client.delete(f"/api/songs/{song_id}/memos/{memo['id']}")
        assert r_dm.status_code == 200
        assert not (tmp_path / "media" / "song_memos" / memo["filename"]).exists()

    # Frontend mode switcher & Versh features
    word_src = (ROOT / "frontend" / "src" / "components" / "DocumentStudioView.svelte").read_text(encoding="utf-8")
    assert "Songwriting (Versh Mode)" in word_src
    assert "WordSongwritingMode" in word_src
    chord_src = (ROOT / "frontend" / "src" / "lib" / "audio" / "ChordSynth.ts").read_text(encoding="utf-8")
    assert "transposeChordSymbol" in chord_src
    assert "parseChordVoicing" in chord_src


# ----------------------------------------------------------------------
# Module 6: Clean Exit, Full G:\ Release & "Are You Sure?" Confirmation Modal
# ----------------------------------------------------------------------
def test_m6_clean_exit_g_drive_release_and_confirm_modal(tmp_path: Path):
    # WebView2 storage path MUST NOT reside on G:\
    storage_dir = app_desktop.get_webview_storage_dir()
    assert not str(storage_dir).upper().startswith("G:")
    assert storage_dir.is_dir()

    # Native close intercepts X / Alt+F4 cleanly without WinForms UI deadlock and requests modal
    modal_dispatched = threading.Event()
    stop_called = False

    class DummyBridge:
        _close_to_tray = False

    class DummyTray:
        active = False

    def stop_services() -> None:
        nonlocal stop_called
        stop_called = True

    quitting = threading.Event()
    res_cancel = app_desktop.handle_native_closing(
        DummyBridge(),
        DummyTray(),
        quitting,
        stop_services,
        request_exit_modal=lambda: modal_dispatched.set(),
    )
    assert res_cancel is False
    assert modal_dispatched.wait(timeout=1.0) is True
    assert stop_called is False

    # Once user confirms exit (`quitting.set()`), native close returns True immediately
    quitting.set()
    res_allow = app_desktop.handle_native_closing(
        DummyBridge(),
        DummyTray(),
        quitting,
        stop_services,
        request_exit_modal=lambda: None,
    )
    assert res_allow is True
    assert stop_called is True

    # Localhost-only POST /api/system/shutdown checkpoints SQLite WAL & invokes shutdown callback
    shutdown_called = threading.Event()
    app = create_app(
        mode="web",
        db_path=tmp_path / "m6.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
        on_shutdown_request=lambda: shutdown_called.set(),
    )
    with TestClient(app) as client:
        # Missing shutdown token must be rejected (V2-H-01)
        assert client.post("/api/system/shutdown", json={"confirm": True}).status_code == 403
        tok = client.get("/api/system/session").json()["shutdown_token"]
        r_shut = client.post(
            "/api/system/shutdown",
            headers={"X-Juno-Shutdown-Token": tok},
            json={"confirm": True},
        )
        assert r_shut.status_code == 200
        body = r_shut.json()
        assert body["ok"] is True
        assert body["checkpoint"]["juno_db"]["busy"] == 0
        assert "stopped cleanly" in body["message"].lower()

    # Frontend Exit Confirmation Modal & Web Stopped Screen assertions
    app_src = (ROOT / "frontend" / "src" / "App.svelte").read_text(encoding="utf-8")
    assert "Exit Juno?" in app_src
    assert "Save & Exit" in app_src
    assert "Exit Juno" in app_src
    assert "Release Drive" not in app_src
    assert "safely eject" not in app_src.lower()
    assert "juno:request-exit" in app_src
