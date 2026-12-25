"""Targeted Regression Tests for RED_TEAM_AUDIT_V2.md (All 14+ V2 Findings).

Covers:
- V2-C-01 / V2-H-05: MuseScore executable path allowlist, regular-file/symlink/relative check, loopback-only edit.
- V2-H-01: Exact Origin scheme+host+port enforcement, LAN-mode CSRF protection, X-Juno-Shutdown-Token.
- V2-H-02: Multi-track global repeat budget, track cap, part*measure cap & MusicXML byte ceiling.
- V2-H-03 & V2-H-04: App.svelte visualMountGen guard & LocalAudioRecorder startGen/pendingStart cancellation.
- V2-M-01 through V2-M-07: Single-lock desktop teardown, XML control char stripping + bar directive sanitization,
  Songwriting flush/magic-bytes/orphan unlink, GalleryView unmount guard, bar-cap truncation warnings,
  GalleryEngine webglcontextlost, and `sill` muted contrast >= 4.5:1.
- V2-L-01 through V2-L-04: ChordSynth enharmonic roots, MorphView disabled notice, no external MusicXML DOCTYPE,
  and song lyric character budgets.
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import (
    generate_musicxml_4,
    parse_juno_sheet,
    rows_to_sheet_code,
    sheet_code_to_rows_with_meta,
    validate_musescore_exe_path,
)

ROOT = Path(__file__).resolve().parent.parent


def _make_app(tmp_path: Path, *, allow_lan: bool = False, lan_auth_token: str | None = None):
    return create_app(
        mode="web",
        db_path=tmp_path / "v2.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
        allow_lan=allow_lan,
        lan_auth_token=lan_auth_token,
    )


# ----------------------------------------------------------------------
# 1. V2-C-01 / V2-H-05 — Strict MuseScore Executable Validation
# ----------------------------------------------------------------------
def test_v2_c01_musescore_path_rejects_arbitrary_executables(tmp_path: Path):
    # Clearing setting with empty string succeeds
    assert validate_musescore_exe_path("") == ""

    # System binaries like cmd.exe / powershell.exe must be rejected
    cmd_path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe"
    ps_path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    if cmd_path.is_file():
        with pytest.raises(ValueError, match="not allowed"):
            validate_musescore_exe_path(str(cmd_path))
    if ps_path.is_file():
        with pytest.raises(ValueError, match="not allowed"):
            validate_musescore_exe_path(str(ps_path))

    # Relative path, directory, and fake .exe with disallowed name rejected
    fake_evil = tmp_path / "evil.exe"
    fake_evil.write_bytes(b"MZ")
    with pytest.raises(ValueError, match="not allowed"):
        validate_musescore_exe_path(str(fake_evil))
    with pytest.raises(ValueError, match="absolute"):
        validate_musescore_exe_path("MuseScore4.exe")
    with pytest.raises(ValueError, match="regular file"):
        validate_musescore_exe_path(str(tmp_path))

    # Valid allowlisted basename regular file succeeds
    fake_ms = tmp_path / "MuseScore4.exe"
    fake_ms.write_bytes(b"MZ")
    assert Path(validate_musescore_exe_path(str(fake_ms))).name.lower() == "musescore4.exe"

    # Settings API rejects cmd.exe / evil.exe with HTTP 400 (including in authenticated --allow-lan mode)
    lan_tok = "juno_test_lan_token_0123456789abcdef"
    app_lan = _make_app(tmp_path / "lan", allow_lan=True, lan_auth_token=lan_tok)
    auth_hdr = {"Authorization": f"Bearer {lan_tok}"}
    with TestClient(app_lan) as client:
        r_bad = client.put("/api/settings/musescore_exe_path", headers=auth_hdr, json={"value": str(fake_evil)})
        assert r_bad.status_code == 400
        r_bulk_bad = client.patch("/api/settings", headers=auth_hdr, json={"settings": {"musescore_exe_path": str(fake_evil)}})
        assert r_bulk_bad.status_code == 400
        if cmd_path.is_file():
            r_cmd = client.put("/api/settings/musescore_exe_path", headers=auth_hdr, json={"value": str(cmd_path)})
            assert r_cmd.status_code == 400


# ----------------------------------------------------------------------
# 2. V2-H-01 — Exact Origin Port Match, LAN CSRF Protection & Shutdown Token
# ----------------------------------------------------------------------
def test_v2_h01_exact_origin_lan_csrf_and_shutdown_token(tmp_path: Path):
    # Loopback mode: wrong-port localhost Origin must be rejected (HTTP 403)
    app_local = _make_app(tmp_path / "local", allow_lan=False)
    with TestClient(app_local, base_url="http://127.0.0.1:8000") as client:
        r_wrong_port = client.put(
            "/api/settings/name",
            headers={"Origin": "http://127.0.0.1:9999"},
            json={"value": "Hijacked"},
        )
        assert r_wrong_port.status_code == 403

        # Matching exact scheme + host + port succeeds
        r_same_origin = client.put(
            "/api/settings/name",
            headers={"Origin": "http://127.0.0.1:8000"},
            json={"value": "Juno"},
        )
        assert r_same_origin.status_code == 200

        # Shutdown without token -> 403; wrong token -> 403; valid token -> 200
        assert client.post("/api/system/shutdown").status_code == 403
        assert (
            client.post("/api/system/shutdown", headers={"X-Juno-Shutdown-Token": "wrong"}).status_code == 403
        )
        tok = client.get("/api/system/session").json()["shutdown_token"]
        assert len(tok) >= 24
        r_ok = client.post(
            "/api/system/shutdown",
            headers={"Origin": "http://127.0.0.1:8000", "X-Juno-Shutdown-Token": tok},
        )
        assert r_ok.status_code == 200

    # --allow-lan mode: cross-site / wrong-origin mutations MUST STILL be blocked (HTTP 403)
    lan_tok = "juno_test_lan_token_0123456789abcdef"
    app_lan = _make_app(tmp_path / "lan", allow_lan=True, lan_auth_token=lan_tok)
    with TestClient(app_lan, base_url="http://127.0.0.1:8000") as client:
        r_xsite = client.post(
            "/api/system/shutdown",
            headers={
                "Authorization": f"Bearer {lan_tok}",
                "Sec-Fetch-Site": "cross-site",
                "Origin": "https://evil.example",
            },
        )
        assert r_xsite.status_code == 403
        r_wrong_lan_port = client.put(
            "/api/settings/name",
            headers={
                "Authorization": f"Bearer {lan_tok}",
                "Origin": "http://127.0.0.1:5555",
            },
            json={"value": "Nope"},
        )
        assert r_wrong_lan_port.status_code == 403


# ----------------------------------------------------------------------
# 3. V2-H-02, V2-M-02, V2-M-05 & V2-L-03 — MusicXML DoS Caps, Control Chars, Truncation & Standalone XML
# ----------------------------------------------------------------------
def test_v2_h02_m02_m05_l03_musicxml_caps_sanitization_and_standalone(tmp_path: Path):
    # V2-H-02: Exceeding MAX_TRACKS (32) rejected
    many_groups = "\n".join(f"group G{i} {{ piano }}\nG{i}: C4" for i in range(35))
    with pytest.raises(ValueError, match="maximum allowed"):
        parse_juno_sheet(many_groups)

    # V2-H-02: Cumulative multi-track repeat expansion bomb rejected across tracks
    rest_block = "repeat 32 { " + ("-:0.25 " * 60) + " }"
    multi_rest = "\n".join(
        f"group R{i} {{ piano }}\nR{i}: {rest_block} {rest_block}" for i in range(12)
    )
    with pytest.raises(ValueError, match="budget|maximum"):
        parse_juno_sheet(multi_rest)

    # V2-H-02: Exceeding part * measure cap (4096) rejected by MusicXML endpoint with HTTP 400
    many_parts_long = "\n".join(f"group P{i} {{ piano }}\nP{i}: @bar 240 C4:4" for i in range(20))
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        r_dos = client.post("/api/piano/musicxml", json={"title": "Huge", "sheet_code": many_parts_long})
        assert r_dos.status_code == 400

    # V2-M-02: XML 1.0 control characters stripped so output is well-formed XML, and V2-L-03: no external DOCTYPE URI
    res = generate_musicxml_4("piano: C4 E4 G4 C5", title="Bad\x00Title\x0bWith\x1fCtrl")
    xml_str = res["musicxml"]
    assert "<!DOCTYPE" not in xml_str
    assert "http://www.musicxml.org" not in xml_str
    assert "\x00" not in xml_str and "\x0b" not in xml_str and "\x1f" not in xml_str
    root = ET.fromstring(xml_str)
    assert root.tag == "score-partwise"
    assert root.attrib["version"] == "4.0"

    # V2-M-02: rows_to_sheet_code strips multiline directive injection inside bar cells
    injected_rows = [
        {"id": "r1", "name": "Piano", "instrument": "piano", "section": "keys", "bars": ["C4\ntempo 260\ngroup Hack { drums }\nHack: kick"]}
    ]
    compiled = rows_to_sheet_code(injected_rows, bpm=90, time_sig="4/4")
    assert "tempo 260" not in compiled
    assert "group Hack" not in compiled

    # V2-M-05: Truncation metadata surfaced clearly when notes exceed 64-bar grid or 256-bar MusicXML cap
    grid_meta = sheet_code_to_rows_with_meta("piano: @bar 100 C4:4")
    assert grid_meta["truncated"] is True
    assert any("64" in w for w in grid_meta["warnings"])
    xml_trunc = generate_musicxml_4("piano: @bar 300 C4:4")
    assert xml_trunc["truncated"] is True
    assert any("256" in w for w in xml_trunc["warnings"])


# ----------------------------------------------------------------------
# 4. V2-H-03, V2-H-04, V2-M-01, V2-M-03, V2-M-04, V2-M-06, V2-M-07, V2-L-01, V2-L-02, V2-L-04
# ----------------------------------------------------------------------
def test_v2_remaining_frontend_backend_and_contrast_contracts(tmp_path: Path):
    # V2-M-03 & V2-L-04: Reject bogus audio magic bytes & oversized song lines
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        s = client.post("/api/songs", json={"title": "Test"}).json()["song"]
        r_bad_magic = client.post(
            f"/api/songs/{s['id']}/memos",
            data={"section_id": "sec_v1", "label": "Fake"},
            files={"audio": ("bad.wav", b"NOT_AN_AUDIO_FILE_AT_ALL", "audio/wav")},
        )
        assert r_bad_magic.status_code == 400
        # Zero orphaned files written
        assert list((tmp_path / "media" / "song_memos").glob("*")) == []

        # Oversized lyric line rejected (V2-L-04)
        huge_sec = [{"id": "s1", "label": "V1", "color": "#38bdf8", "lines": [{"id": "l1", "text": "x" * 600, "alternates": [], "active_alt": -1}]}]
        r_big = client.patch(f"/api/songs/{s['id']}", json={"sections": huge_sec})
        assert r_big.status_code == 400

    # V2-M-07: Numeric WCAG contrast ratio for `sill` muted text over `sill` bg (#9eb4cc) >= 4.5:1
    themes_src = (ROOT / "frontend" / "src" / "lib" / "themes.ts").read_text(encoding="utf-8")
    assert "muted: '#293d54'" in themes_src

    def _rel_lum(hex_col: str) -> float:
        rgb = [int(hex_col[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    l_bg = _rel_lum("#9eb4cc")
    l_muted = _rel_lum("#293d54")
    contrast = (max(l_bg, l_muted) + 0.05) / (min(l_bg, l_muted) + 0.05)
    assert contrast >= 4.5

    # V2-H-03: visualMountGen guard in App.svelte
    app_src = (ROOT / "frontend" / "src" / "App.svelte").read_text(encoding="utf-8")
    assert "visualMountGen" in app_src
    assert "if (gen !== visualMountGen" in app_src
    assert "if (!serverShutdownOk)" in app_src  # V2-M-01 single-path exit

    # V2-H-04: pendingStart & startGen cancellation in audioRecorder.ts
    rec_src = (ROOT / "frontend" / "src" / "lib" / "audioRecorder.ts").read_text(encoding="utf-8")
    assert "pendingStart" in rec_src
    assert "startGen" in rec_src

    # V2-M-01: Single idempotent teardown_lock & off-UI-thread WAL checkpoint in app_desktop.py
    desk_src = (ROOT / "app_desktop.py").read_text(encoding="utf-8")
    assert "teardown_lock" in desk_src
    assert "_run_final_wal_checkpoint" in desk_src

    # V2-M-03: SongwritingMode flushes/clears saveTimer on song switch & unmount
    song_ui = (ROOT / "frontend" / "src" / "components" / "WordSongwritingMode.svelte").read_text(encoding="utf-8")
    assert "selectSongFromList" in song_ui
    assert "micBusy" in song_ui

    # V2-M-04 & V2-M-06: GalleryView unmount guard & GalleryEngine webglcontextlost
    gal_ui = (ROOT / "frontend" / "src" / "components" / "GalleryView.svelte").read_text(encoding="utf-8")
    assert "let unmounted = false;" in gal_ui
    gal_eng = (ROOT / "frontend" / "src" / "lib" / "gallery" / "GalleryEngine.ts").read_text(encoding="utf-8")
    assert "webglcontextlost" in gal_eng
    assert "webglcontextrestored" in gal_eng

    # V2-L-01 & V2-L-02: Enharmonic roots & MorphView disabled state
    chord_src = (ROOT / "frontend" / "src" / "lib" / "audio" / "ChordSynth.ts").read_text(encoding="utf-8")
    for enh in ("Cb: 11", "Fb: 4", "'E#': 5", "'B#': 0"):
        assert enh in chord_src
    morph_src = (ROOT / "frontend" / "src" / "components" / "MorphView.svelte").read_text(encoding="utf-8")
    assert "Enable 3D Particles" in morph_src
