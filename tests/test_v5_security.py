"""Regression tests for Batch 1A — Backend Security V5 Hardening & LAN Binding Guard."""

from __future__ import annotations

import io
import struct
import wave
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app_web
from backend.api import create_app
from backend.api._uploads import validate_zip_bomb
from backend.core.voice import LocalVoiceTranscriber, _decode_audio_bytes_to_float32_16k


def _make_v5_app(tmp_path: Path, *, allow_lan: bool = False, lan_auth_token: str | None = None):
    return create_app(
        mode="web",
        db_path=tmp_path / "juno.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
        whisper_dir=tmp_path / "whisper",
        allow_lan=allow_lan,
        lan_auth_token=lan_auth_token,
    )


def _make_zip_bomb_bytes(uncompressed_size: int = 105 * 1024 * 1024) -> bytes:
    """Create a tiny highly-compressed ZIP whose uncompressed size exceeds 100 MB."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("bomb.xml", b"0" * uncompressed_size)
    return buf.getvalue()


def test_v5_loopback_only_and_lan_bearer_auth_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("JUNO_LAN_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("JUNO_DEV_CORS", raising=False)

    # Fail closed on unauthenticated --allow-lan in both app_web and create_app
    with pytest.raises(ValueError, match="unauthenticated"):
        app_web.validate_web_host("0.0.0.0", allow_lan=True)
    with pytest.raises(ValueError, match="loopback-only"):
        _make_v5_app(tmp_path / "unauth", allow_lan=True)

    # With a >= 24-char token, LAN mode enforces Bearer auth on /api/* and private static mounts
    tok = "juno_lan_bearer_secret_token_2026_v5"
    app = _make_v5_app(tmp_path / "auth", allow_lan=True, lan_auth_token=tok)
    (tmp_path / "auth" / "receipts" / "r1.txt").write_text("secret", encoding="utf-8")
    (tmp_path / "auth" / "media" / "m1.txt").write_text("secret", encoding="utf-8")
    (tmp_path / "auth" / "gallery" / "g1.txt").write_text("secret", encoding="utf-8")

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 401
        assert client.get("/receipts/r1.txt").status_code == 401
        assert client.get("/media/m1.txt").status_code == 401
        assert client.get("/gallery/g1.txt").status_code == 401

        hdr = {"Authorization": f"Bearer {tok}"}
        assert client.get("/api/health", headers=hdr).status_code == 200
        r_rec = client.get("/receipts/r1.txt", headers=hdr)
        assert r_rec.status_code == 200
        assert r_rec.headers.get("x-content-type-options") == "nosniff"


def test_v5_cors_gated_by_env_and_static_nosniff_headers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("JUNO_DEV_CORS", raising=False)
    app = _make_v5_app(tmp_path)
    (tmp_path / "receipts" / "sample.txt").write_text("ok", encoding="utf-8")
    (tmp_path / "media" / "sample.txt").write_text("ok", encoding="utf-8")
    (tmp_path / "gallery" / "sample.txt").write_text("ok", encoding="utf-8")
    (tmp_path / "music" / "sample.txt").write_text("ok", encoding="utf-8")

    with TestClient(app) as client:
        # Without JUNO_DEV_CORS=1, CORSMiddleware is not installed
        r_health = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert "access-control-allow-origin" not in {k.lower() for k in r_health.headers.keys()}

        # All 4 static mounts emit X-Content-Type-Options: nosniff
        for path in ("/receipts/sample.txt", "/media/sample.txt", "/gallery/sample.txt", "/music/sample.txt"):
            resp = client.get(path)
            assert resp.status_code == 200
            assert resp.headers.get("x-content-type-options") == "nosniff"


def test_v5_bounded_upload_413_and_receipt_magic_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import backend.api.gallery as gallery_api_mod
    import backend.api.decks as decks_api_mod

    # Temporarily lower caps to 64 bytes so test runs instantaneously with tiny memory
    monkeypatch.setattr(gallery_api_mod, "MAX_MEDIA_UPLOAD_BYTES", 64)
    monkeypatch.setattr(decks_api_mod, "MAX_DEFAULT_UPLOAD_BYTES", 64)

    app = _make_v5_app(tmp_path)
    with TestClient(app) as client:
        r_gal = client.post(
            "/api/gallery",
            files={"file": ("big.png", b"A" * 256, "image/png")},
        )
        assert r_gal.status_code == 413

        r_deck = client.post(
            "/api/decks/import",
            files={"file": ("big.pptx", b"B" * 256, "application/octet-stream")},
        )
        assert r_deck.status_code == 413

        # Receipt magic-byte verification rejects spoofed PNG and spoofed PDF
        entry_id = client.post(
            "/api/ledger/entries",
            json={"kind": "expense", "amount_cents": 10000, "description": "Coffee", "category": "Food"},
        ).json()["entry"]["id"]

        r_bad_png = client.post(
            f"/api/ledger/entries/{entry_id}/receipt",
            files={"file": ("spoof.png", b"<script>alert(1)</script>", "image/png")},
        )
        assert r_bad_png.status_code == 400

        r_bad_pdf = client.post(
            f"/api/ledger/entries/{entry_id}/receipt",
            files={"file": ("spoof.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
        )
        assert r_bad_pdf.status_code == 400


def test_v5_zip_bomb_rejected_across_docx_pptx_and_xlsx(tmp_path: Path):
    bomb = _make_zip_bomb_bytes(105 * 1024 * 1024)
    assert len(bomb) < 512 * 1024  # tiny compressed payload

    with pytest.raises(ValueError, match="uncompressed content exceeds"):
        validate_zip_bomb(bomb)

    app = _make_v5_app(tmp_path)
    with TestClient(app) as client:
        r_doc = client.post(
            "/api/documents/import",
            files={"file": ("bomb.docx", bomb, "application/octet-stream")},
        )
        assert r_doc.status_code == 400

        r_ppt = client.post(
            "/api/decks/import",
            files={"file": ("bomb.pptx", bomb, "application/octet-stream")},
        )
        assert r_ppt.status_code == 400

        r_xls = client.post(
            "/api/ledger/import/preview",
            files={"file": ("bomb.xlsx", bomb, "application/octet-stream")},
        )
        assert r_xls.status_code == 400


def test_v5_wav_1hz_oom_guard_and_unload_resets_device(tmp_path: Path):
    # Craft a tiny valid WAV header with sample rate = 1 Hz (would previously trigger massive OOM resample)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(1)
        wf.writeframes(struct.pack("<10h", *([0] * 10)))
    bad_wav = buf.getvalue()

    with pytest.raises(ValueError, match="Unsupported WAV sample rate"):
        _decode_audio_bytes_to_float32_16k(bad_wav, suffix=".wav")

    # Verify _unload_locked resets active_device and device to cpu
    vt = LocalVoiceTranscriber(model_dir=tmp_path / "whisper")
    vt._model = object()
    vt.active_device = "cuda"
    vt.device = "cuda"
    vt.compute_type = "int8_float16"
    assert vt.unload() is True
    assert vt.active_device == "cpu"
    assert vt.device == "cpu"
    assert vt.compute_type == "int8"


def test_v5_ledger_redos_rejection_and_month_ym_validation(tmp_path: Path):
    app = _make_v5_app(tmp_path)
    with TestClient(app) as client:
        # Nested quantifier ReDoS rejected
        r_nest = client.post(
            "/api/ledger/rules",
            json={"name": "Bad1", "pattern": "(a+)+$", "match_type": "regex"},
        )
        assert r_nest.status_code == 400

        # Backreference rejected
        r_ref = client.post(
            "/api/ledger/rules",
            json={"name": "Bad2", "pattern": r"(foo)\1", "match_type": "regex"},
        )
        assert r_ref.status_code == 400

        # Quantified overlapping alternation ReDoS rejected
        r_alt = client.post(
            "/api/ledger/rules",
            json={"name": "BadAlt", "pattern": "(a|aa)+$", "match_type": "regex"},
        )
        assert r_alt.status_code == 400

        # Safe simple regex still succeeds
        r_ok = client.post(
            "/api/ledger/rules",
            json={"name": "Coffee", "pattern": r"coffee|latte", "match_type": "regex", "set_category": "Food"},
        )
        assert r_ok.status_code == 201

        # Invalid month_ym rejected with 422
        r_ym = client.get("/api/ledger/budgets?month_ym=not-a-month")
        assert r_ym.status_code == 422

        # Corrupted JSON in settings table does not crash get_setting / get_all_settings
        db = app.state.services.db
        with db.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                ("corrupt_key", "{not-valid-json", "2026-12-25T00:00:00Z"),
            )
        assert db.get_setting("corrupt_key", "fallback_val") == "fallback_val"
        assert "corrupt_key" in db.get_all_settings()


def test_batch2a_docx_native_track_changes_and_watermark_export(tmp_path: Path):
    """Verify .docx exports native OOXML <w:ins>/<w:del> revisions and diagonal text Watermarks."""
    app = _make_v5_app(tmp_path)
    with TestClient(app) as client:
        html_body = (
            '<p>Draft '
            '<ins class="doc-ins" data-author="Alice" data-ts="2026-12-25T10:30:00Z">added clause</ins> '
            '<del class="doc-del" data-author="Bob" data-ts="2026-12-25T10:31:00Z">removed clause</del>'
            '</p>'
        )
        create_resp = client.post(
            "/api/documents",
            json={
                "title": "Contract Review",
                "content_html": html_body,
                "watermark_text": "CONFIDENTIAL",
            },
        )
        assert create_resp.status_code == 201
        doc_obj = create_resp.json()["document"]
        doc_id = doc_obj["id"]
        assert doc_obj["watermark_text"] == "CONFIDENTIAL"
        assert doc_obj["header_footer"]["watermark_text"] == "CONFIDENTIAL"

        # Export with track_mode=markup -> native OOXML <w:ins> & <w:del> + diagonal Watermark in header
        exp = client.get(f"/api/documents/{doc_id}/export?format=docx&track_mode=markup")
        assert exp.status_code == 200
        with zipfile.ZipFile(io.BytesIO(exp.content)) as zf:
            doc_xml = zf.read("word/document.xml").decode("utf-8")
            assert "<w:ins " in doc_xml
            assert 'w:author="Alice"' in doc_xml
            assert 'w:date="2026-12-25T10:30:00Z"' in doc_xml
            assert "added clause" in doc_xml

            assert "<w:del " in doc_xml
            assert 'w:author="Bob"' in doc_xml
            assert 'w:date="2026-12-25T10:31:00Z"' in doc_xml
            assert "<w:delText" in doc_xml
            assert "removed clause" in doc_xml

            header_files = [n for n in zf.namelist() if n.startswith("word/header") and n.endswith(".xml")]
            assert len(header_files) >= 1
            headers_xml = "\n".join(zf.read(hf).decode("utf-8") for hf in header_files)
            assert "PowerPlusWaterMarkObject" in headers_xml
            assert "rotation:315" in headers_xml
            assert 'string="CONFIDENTIAL"' in headers_xml

        # Export with track_mode=accept -> clean final text without <w:ins>/<w:del> tags
        exp_clean = client.get(f"/api/documents/{doc_id}/export?format=docx&track_mode=accept")
        assert exp_clean.status_code == 200
        with zipfile.ZipFile(io.BytesIO(exp_clean.content)) as zf:
            clean_xml = zf.read("word/document.xml").decode("utf-8")
            assert "<w:ins " not in clean_xml
            assert "<w:del " not in clean_xml
            assert "added clause" in clean_xml
            assert "removed clause" not in clean_xml
