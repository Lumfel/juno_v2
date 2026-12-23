"""Focused regression tests for RED_TEAM_AUDIT_V3 fixes (#1-#4 and #7-#9)."""

from __future__ import annotations

import gzip
import io
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.api import create_app
from backend.core.db import JunoDatabase
from backend.core.decks import _sanitize_font_family, normalize_element
from backend.core.dictionary import (
    MAX_DEFINITION_CHARS,
    MAX_IMPORT_LINE_CHARS,
    OfflineDictionary,
)
from backend.core.documents import (
    MAX_IMPORT_BYTES,
    MAX_MEDIA_BYTES,
    DocumentsService,
    _sanitize_storyboard_image_filename,
)
from backend.core.grammar import GrammarEngine
from backend.core.translator.deep_offline import DeepOfflineTranslator


# ------------------------------------------------------------------
# Fix #1: Gzip bomb ceiling, single-line cap & definition length cap
# ------------------------------------------------------------------
def test_v3_fix1_dictionary_gzip_bomb_line_cap_and_definition_truncation(tmp_path: Path):
    dct = OfflineDictionary(tmp_path / "dict_v3.db")

    # 1a. Gzip bomb expanding well beyond cap must abort via streaming ceiling
    bomb_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=bomb_buf, mode="wb") as gz:
        chunk = (b'{"word":"bomb","lang":"en","pos":"noun","definition":"boom"}\n') * 200
        for _ in range(30):
            gz.write(chunk)
    bomb_bytes = bomb_buf.getvalue()
    assert len(bomb_bytes) < 40_000  # Highly compressed

    with pytest.raises(ValueError, match="uncompressed size limit"):
        dct.import_pack(bomb_bytes, filename="bomb.jsonl.gz", max_uncompressed_bytes=64 * 1024)

    bomb_file = tmp_path / "bomb.jsonl.gz"
    bomb_file.write_bytes(bomb_bytes)
    with pytest.raises(ValueError, match="uncompressed size limit"):
        dct.import_pack_file(bomb_file, max_uncompressed_bytes=64 * 1024)

    # 1b. Single line exceeding 64 KB cap must fail cleanly
    huge_line = ('{"word":"big","lang":"en","definition":"' + ("a" * (MAX_IMPORT_LINE_CHARS + 500)) + '"}\n').encode("utf-8")
    with pytest.raises(ValueError, match="maximum length limit"):
        dct.import_pack(huge_line, filename="huge_line.jsonl")

    # 1c. Oversized definition (> 2,000 chars, within 64 KB line cap) is truncated to <= 2,000 chars
    long_def = "x" * (MAX_DEFINITION_CHARS + 1200)
    rec_line = (json.dumps({"word": "verylongdef", "lang": "en", "pos": "noun", "definition": long_def}) + "\n").encode("utf-8")
    res = dct.import_pack(rec_line, filename="long_def.jsonl")
    assert res["imported"] == 1
    found = dct.lookup("verylongdef", lang="en")
    assert found["exact"]
    assert len(found["exact"][0]["definitions"][0]) == MAX_DEFINITION_CHARS


# ------------------------------------------------------------------
# Fix #2: Font-family CSS injection allowlist sanitization
# ------------------------------------------------------------------
def test_v3_fix2_deck_font_family_css_injection_sanitized():
    evil_payload = "Arial; background: url(https://evil.example/p.png); } body { color: red"
    assert _sanitize_font_family(evil_payload) == "Arial"

    el = normalize_element(
        {
            "kind": "text",
            "text": "Hello",
            "font_family": "Georgia, 'Times New Roman'; background-image: url(http://x)",
        }
    )
    assert ";" not in el["font_family"]
    assert "url" not in el["font_family"].lower()
    assert "(" not in el["font_family"]
    assert "{" not in el["font_family"]
    assert el["font_family"] == "Georgia, Times New Roman"

    # Pure injection payload falls back safely to Segoe UI
    assert _sanitize_font_family("; } <script>alert(1)</script>") == "Segoe UI"


# ------------------------------------------------------------------
# Fix #3: Grammar sentence-bound O(log N) lookup performance
# ------------------------------------------------------------------
def test_v3_fix3_grammar_large_repeated_input_stays_fast():
    eng = GrammarEngine()
    unit = "Their is a problem with teh system in this report. "
    big_text = unit * 545  # ~27,795 chars (> 27,600 chars)
    assert len(big_text) >= 27_600

    t0 = time.perf_counter()
    res = eng.check(big_text, dialect="en-US")
    elapsed = time.perf_counter() - t0

    assert elapsed < 0.5, f"Grammar check took {elapsed:.3f}s on {len(big_text)} chars (expected < 0.5s)"
    assert res["findings"]
    first = res["findings"][0]
    assert first["sentence_start"] == 0
    assert first["sentence_text"].startswith("Their is a problem")


# ------------------------------------------------------------------
# Fix #4: Streamed upload size caps (HTTP 413) for media & import
# ------------------------------------------------------------------
def test_v3_fix4_streamed_document_upload_caps_return_413(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "docs_cap.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    # Media upload > 15 MB -> 413 Payload Too Large
    oversized_media = b"\x00" * (MAX_MEDIA_BYTES + 1024)
    r_media = client.post(
        "/api/documents/media",
        files={"file": ("huge.png", oversized_media, "image/png")},
    )
    assert r_media.status_code == 413

    # Document import > 25 MB -> 413 Payload Too Large
    oversized_doc = b"a" * (MAX_IMPORT_BYTES + 1024)
    r_imp = client.post(
        "/api/documents/import",
        files={"file": ("huge.txt", oversized_doc, "text/plain")},
    )
    assert r_imp.status_code == 413

    # Direct service-level guard also rejects > 25 MB
    db = JunoDatabase(tmp_path / "docs_direct.db")
    svc = DocumentsService(db, media_dir=tmp_path / "media_direct")
    with pytest.raises(ValueError, match="25 MB"):
        svc.import_file_bytes(oversized_doc, filename="huge.txt")


# ------------------------------------------------------------------
# Fix #7: Orphaned media cleanup on document delete / storyboard unlink
# ------------------------------------------------------------------
def test_v3_fix7_orphaned_media_cleanup(tmp_path: Path):
    db = JunoDatabase(tmp_path / "media_clean.db")
    media_dir = tmp_path / "media"
    svc = DocumentsService(db, media_dir=media_dir)

    buf = io.BytesIO()
    Image.new("RGB", (16, 16), (40, 120, 200)).save(buf, format="PNG")
    png_bytes = buf.getvalue()

    saved1 = svc.save_media_bytes(png_bytes, "scene1.png")
    saved2 = svc.save_media_bytes(png_bytes, "shared.png")
    f1 = media_dir / saved1["filename"]
    f2 = media_dir / saved2["filename"]
    assert f1.is_file() and f2.is_file()

    doc_a = svc.create_document(
        title="Doc A",
        content_html=f'<p><img src="/media/{saved2["filename"]}" /></p>',
        storyboard={
            "scenes": [
                {
                    "id": "sc1",
                    "title": "Opening",
                    "image_filename": saved1["filename"],
                    "image_src_kind": "media",
                }
            ]
        },
    )
    doc_b = svc.create_document(
        title="Doc B",
        content_html=f'<p><img src="/media/{saved2["filename"]}" /></p>',
    )

    # Removing image from storyboard node unlinks unreferenced f1
    svc.update_storyboard(doc_a["id"], {"scenes": [{"id": "sc1", "title": "Opening", "image_filename": "", "image_src_kind": ""}]})
    assert not f1.exists()
    assert f2.is_file()

    # Deleting Doc A keeps f2 because Doc B still references it
    svc.delete_document(doc_a["id"])
    assert f2.is_file()

    # Deleting Doc B unlinks f2 once nothing references it
    svc.delete_document(doc_b["id"])
    assert not f2.exists()


# ------------------------------------------------------------------
# Fix #8: Reject NUL bytes & control chars in storyboard filenames
# ------------------------------------------------------------------
def test_v3_fix8_reject_nul_and_control_chars_in_storyboard_filenames():
    assert _sanitize_storyboard_image_filename("media_abc123.png") == "media_abc123.png"
    assert _sanitize_storyboard_image_filename("pic.png\x00.txt") == ""
    assert _sanitize_storyboard_image_filename("\x00pic.png") == ""
    assert _sanitize_storyboard_image_filename("pic\x00.png") == ""
    assert _sanitize_storyboard_image_filename("pic\n.png") == ""
    assert _sanitize_storyboard_image_filename("pic\r.png") == ""
    assert _sanitize_storyboard_image_filename("pic\x1f.png") == ""
    assert _sanitize_storyboard_image_filename("../escape.png") == ""


# ------------------------------------------------------------------
# Fix #9: Canonical translator model path containment
# ------------------------------------------------------------------
def test_v3_fix9_deep_offline_translator_path_containment(tmp_path: Path):
    allowed = tmp_path / "models" / "translator"
    allowed.mkdir(parents=True)
    outside = tmp_path / "outside_model"
    outside.mkdir(parents=True)
    (outside / "model.bin").write_bytes(b"fake")
    (outside / "tokenizer.json").write_text("{}", encoding="utf-8")

    # Reject explicit path escaping allowed_root
    with pytest.raises(ValueError, match="escapes allowed root"):
        DeepOfflineTranslator(model_dir=outside, allowed_root=allowed)

    with pytest.raises(ValueError, match="escapes allowed root"):
        DeepOfflineTranslator(model_dir=allowed / ".." / "outside_model", allowed_root=allowed)

    # Inside allowed_root succeeds
    tr = DeepOfflineTranslator(model_dir=allowed, allowed_root=allowed)
    assert tr._is_within_allowed_root(allowed) is True
    assert tr._is_within_allowed_root(outside) is False

    # If symlink creation is permitted on host OS, verify escaping symlink is ignored/rejected
    escape_link = allowed / "evil_link"
    try:
        escape_link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pass
    else:
        assert tr._is_within_allowed_root(escape_link) is False
        folder, tok, kind = tr._discover_model_dir()
        assert folder is None and tok is None and kind is None
