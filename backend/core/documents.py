"""Juno Word Pro (`documents`) SQLite storage, Version History, Templates, Media & `.docx`/`.md`/`.html` I/O.

Strictly enforces rules.md & office_grammar_overhaul_plan.md (Overhaul Phase B):
- 100% offline using `python-docx` + `Pillow` installed inside `.venv`.
- Stores documents, layout settings (`page_size`, `margins`, `orientation`, `paper_style`,
  `header_text`, `footer_text`, `line_spacing`), and `document_versions` snapshots in `data\\juno.db`.
- Stores uploaded/imported document images as files in `media/` (never SQLite blobs).
- Bidirectional `.docx` round-trip preserving H1-H3, tables, embedded images (from `/gallery/` or `/media/`),
  bold/italic/underline/strikethrough, text colors, alignment, lists, blockquotes, headers, footers,
  page size, margins, and orientation.
"""

from __future__ import annotations

import html
import io
import json
import re
import uuid
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from PIL import Image

from .db import ROOT_DIR, JunoDatabase, utc_now_iso
from .gallery import DEFAULT_GALLERY_DIR

DEFAULT_MEDIA_DIR = ROOT_DIR / "media"
ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_MEDIA_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_IMPORT_BYTES = 25 * 1024 * 1024  # 25 MB for .docx/.md/.html/.txt imports

VALID_PAGE_SIZES = ("a4", "letter", "legal", "a5", "b5")
VALID_MARGINS = ("normal", "narrow", "wide", "custom")
PAGE_DIMENSIONS_IN: dict[str, tuple[float, float]] = {
    "a4": (8.27, 11.69),
    "letter": (8.5, 11.0),
    "legal": (8.5, 14.0),
    "a5": (5.83, 8.27),
    "b5": (6.93, 9.84),
}
DEFAULT_CUSTOM_MARGINS: dict[str, float] = {
    "top_in": 1.0,
    "bottom_in": 1.0,
    "left_in": 1.0,
    "right_in": 1.0,
}
DEFAULT_INDENTS: dict[str, float] = {
    "first_line_in": 0.0,
    "hanging_in": 0.0,
    "left_in": 0.0,
    "right_in": 0.0,
}
DEFAULT_HEADER_FOOTER: dict[str, Any] = {
    "header_left": "",
    "header_center": "",
    "header_right": "",
    "footer_left": "",
    "footer_center": "",
    "footer_right": "",
    "first_header_left": "",
    "first_header_center": "",
    "first_header_right": "",
    "first_footer_left": "",
    "first_footer_center": "",
    "first_footer_right": "",
    "even_header_left": "",
    "even_header_center": "",
    "even_header_right": "",
    "even_footer_left": "",
    "even_footer_center": "",
    "even_footer_right": "",
    "different_first_page": False,
    "different_odd_even": False,
    "show_page_numbers": True,
    "page_num_position": "footer",
    "page_num_align": "right",
    "page_num_format": "page_x_of_y",
    "page_num_start": 1,
    "header_from_top_in": 0.35,
    "footer_from_bottom_in": 0.35,
    "header_border": False,
    "footer_border": False,
    "font_size_pt": 10,
    "font_family": "",
    "text_color": "",
    "bold": False,
    "italic": False,
    "author": "",
    "header_bg_tint": "",
    "footer_bg_tint": "",
    "header_logo_url": "",
    "header_logo_height_px": 32,
    "header_logo_align": "left",
    "header_logo_opacity": 1.0,
    "header_logo_washout": False,
    "header_logo_behind": False,
    "footer_logo_url": "",
    "footer_logo_height_px": 24,
    "footer_logo_align": "left",
    "footer_logo_opacity": 1.0,
    "footer_logo_washout": False,
    "footer_logo_behind": False,
    "watermark_text": "",
}
_HF_TEXT_KEYS = (
    "header_left",
    "header_center",
    "header_right",
    "footer_left",
    "footer_center",
    "footer_right",
    "first_header_left",
    "first_header_center",
    "first_header_right",
    "first_footer_left",
    "first_footer_center",
    "first_footer_right",
    "even_header_left",
    "even_header_center",
    "even_header_right",
    "even_footer_left",
    "even_footer_center",
    "even_footer_right",
)

_HF_ALLOWED_TAGS = frozenset({"b", "strong", "i", "em", "u", "br", "span", "font", "div", "p"})
_HF_BLOCKED_TAGS = frozenset({"script", "style", "iframe", "object", "embed", "svg", "math", "template", "noscript"})
_HF_LOCAL_IMG_RE = re.compile(r"^/(?:gallery|media)/[A-Za-z0-9._%-]+$")
_HF_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_HF_RGB_COLOR_RE = re.compile(
    r"^rgba?\(\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\s*,\s*(?:0|1|0?\.\d+))?\s*\)$"
)
_HF_FONT_FAMILY_RE = re.compile(r"^[A-Za-z0-9 ,_-]{1,80}$")
_HF_FONT_SIZE_RE = re.compile(r"^(\d{1,2}(?:\.\d)?)(pt|px)$", re.IGNORECASE)


def _sanitize_hf_css_color(raw: Any) -> str:
    val = str(raw or "").strip()
    if not val or len(val) > 48:
        return ""
    if _HF_HEX_COLOR_RE.match(val) or _HF_RGB_COLOR_RE.match(val):
        return val
    return ""


def _sanitize_hf_font_family(raw: Any) -> str:
    val = str(raw or "").strip().strip("'\"")
    if not val or len(val) > 80:
        return ""
    cleaned = re.sub(r"[^A-Za-z0-9 ,_-]", "", val).strip()
    return cleaned if _HF_FONT_FAMILY_RE.match(cleaned) else ""


def _sanitize_hf_logo_url(raw: Any) -> str:
    val = str(raw or "").strip()
    if not val or ".." in val or "\\" in val or "\x00" in val:
        return ""
    return val if _HF_LOCAL_IMG_RE.match(val) else ""


def _sanitize_hf_inline_style(style_raw: str) -> str:
    safe: list[str] = []
    for part in (style_raw or "").split(";"):
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        prop = k.strip().lower()
        val = v.strip()
        if not val:
            continue
        low_v = val.lower()
        if any(bad in low_v for bad in ("url(", "expression(", "javascript:", "vbscript:", "@import")):
            continue
        if prop == "color":
            c = _sanitize_hf_css_color(val)
            if c:
                safe.append(f"color: {c}")
        elif prop == "font-family":
            ff = _sanitize_hf_font_family(val)
            if ff:
                safe.append(f"font-family: {ff}")
        elif prop == "font-size":
            m = _HF_FONT_SIZE_RE.match(val)
            if m:
                num = float(m.group(1))
                unit = m.group(2).lower()
                if (unit == "pt" and 7.0 <= num <= 28.0) or (unit == "px" and 9.0 <= num <= 38.0):
                    safe.append(f"font-size: {m.group(1)}{unit}")
        elif prop == "font-weight" and low_v in ("normal", "bold", "600", "700"):
            safe.append(f"font-weight: {low_v}")
        elif prop == "font-style" and low_v in ("normal", "italic"):
            safe.append(f"font-style: {low_v}")
        elif prop == "text-decoration" and low_v in ("none", "underline"):
            safe.append(f"text-decoration: {low_v}")
    return "; ".join(safe)


class _StrictHfSlotSanitizer(HTMLParser):
    """Strict allowlist sanitizer for rich Header/Footer contenteditable slot HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._blocked_depth = 0
        self._open_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _HF_BLOCKED_TAGS:
            self._blocked_depth += 1
            return
        if self._blocked_depth > 0 or t not in _HF_ALLOWED_TAGS:
            return
        if t == "br":
            self.parts.append("<br />")
            return
        amap = {k.lower(): (v or "") for k, v in attrs if k}
        safe_attrs: list[str] = []
        css = _sanitize_hf_inline_style(amap.get("style", ""))
        if css:
            safe_attrs.append(f'style="{html.escape(css, quote=True)}"')
        if t == "font":
            c = _sanitize_hf_css_color(amap.get("color", ""))
            if c:
                safe_attrs.append(f'color="{c}"')
            ff = _sanitize_hf_font_family(amap.get("face", ""))
            if ff:
                safe_attrs.append(f'face="{html.escape(ff, quote=True)}"')
        attr_str = (" " + " ".join(safe_attrs)) if safe_attrs else ""
        self.parts.append(f"<{t}{attr_str}>")
        self._open_stack.append(t)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _HF_BLOCKED_TAGS:
            if self._blocked_depth > 0:
                self._blocked_depth -= 1
            return
        if self._blocked_depth > 0 or t not in _HF_ALLOWED_TAGS or t == "br":
            return
        if t in self._open_stack:
            while self._open_stack:
                top = self._open_stack.pop()
                self.parts.append(f"</{top}>")
                if top == t:
                    break

    def handle_data(self, data: str) -> None:
        if self._blocked_depth > 0:
            return
        self.parts.append(html.escape(data, quote=False))

    def finish(self) -> str:
        while self._open_stack:
            self.parts.append(f"</{self._open_stack.pop()}>")
        return "".join(self.parts)


def sanitize_hf_slot_html(raw: Any) -> str:
    """Sanitize a rich Header/Footer slot while leaving plain-text values intact."""
    txt = str(raw or "").replace("\x00", "")[:2000]
    if not txt:
        return ""
    if "<" not in txt and ">" not in txt:
        return txt
    san = _StrictHfSlotSanitizer()
    san.feed(txt)
    san.close()
    return san.finish()


def _hf_slot_to_plain(raw: Any) -> str:
    txt = str(raw or "")
    if not txt:
        return ""
    if "<" not in txt:
        return txt.strip()
    no_br = re.sub(r"<\s*(?:br|/div|/p)\s*/?\s*>", " ", txt, flags=re.IGNORECASE)
    stripped = re.sub(r"<[^>]+>", "", no_br)
    return re.sub(r"\s+", " ", html.unescape(stripped)).strip()


def _normalize_header_footer(
    raw: Any,
    *,
    fallback_header: str = "",
    fallback_footer: str = "",
) -> dict[str, Any]:
    out = dict(DEFAULT_HEADER_FOOTER)
    src = raw if isinstance(raw, dict) else {}
    for k in _HF_TEXT_KEYS:
        if k in src and src[k] is not None:
            out[k] = sanitize_hf_slot_html(src[k])
    if not src:
        if fallback_header:
            out["header_left"] = sanitize_hf_slot_html(fallback_header)
        if fallback_footer:
            out["footer_left"] = sanitize_hf_slot_html(fallback_footer)
    out["different_first_page"] = bool(src.get("different_first_page", out["different_first_page"]))
    out["different_odd_even"] = bool(src.get("different_odd_even", out["different_odd_even"]))
    out["show_page_numbers"] = bool(src.get("show_page_numbers", out["show_page_numbers"]))
    pos = str(src.get("page_num_position") or out["page_num_position"]).strip().lower()
    out["page_num_position"] = pos if pos in ("header", "footer") else "footer"
    align = str(src.get("page_num_align") or out["page_num_align"]).strip().lower()
    out["page_num_align"] = align if align in ("left", "center", "right") else "right"
    fmt = str(src.get("page_num_format") or out["page_num_format"]).strip().lower()
    out["page_num_format"] = (
        fmt if fmt in ("plain", "page_x_of_y", "roman_lower", "roman_upper") else "page_x_of_y"
    )
    try:
        out["page_num_start"] = max(0, min(999, int(src.get("page_num_start", out["page_num_start"]))))
    except (TypeError, ValueError):
        out["page_num_start"] = 1
    out["header_from_top_in"] = _clamp_in(src.get("header_from_top_in"), 0.15, 1.8, 0.35)
    out["footer_from_bottom_in"] = _clamp_in(src.get("footer_from_bottom_in"), 0.15, 1.8, 0.35)
    out["header_border"] = bool(src.get("header_border", out["header_border"]))
    out["footer_border"] = bool(src.get("footer_border", out["footer_border"]))
    try:
        out["font_size_pt"] = max(7, min(18, int(src.get("font_size_pt", out["font_size_pt"]))))
    except (TypeError, ValueError):
        out["font_size_pt"] = 10
    out["font_family"] = _sanitize_hf_font_family(src.get("font_family", out["font_family"]))
    out["text_color"] = _sanitize_hf_css_color(src.get("text_color", out["text_color"]))
    out["bold"] = bool(src.get("bold", out["bold"]))
    out["italic"] = bool(src.get("italic", out["italic"]))
    out["author"] = str(src.get("author") or "").replace("\x00", "").strip()[:120]
    out["header_bg_tint"] = _sanitize_hf_css_color(src.get("header_bg_tint", ""))
    out["footer_bg_tint"] = _sanitize_hf_css_color(src.get("footer_bg_tint", ""))
    out["header_logo_url"] = _sanitize_hf_logo_url(src.get("header_logo_url", ""))
    try:
        out["header_logo_height_px"] = max(18, min(72, int(src.get("header_logo_height_px", 32))))
    except (TypeError, ValueError):
        out["header_logo_height_px"] = 32
    hl_al = str(src.get("header_logo_align") or "left").strip().lower()
    out["header_logo_align"] = hl_al if hl_al in ("left", "center", "right") else "left"
    try:
        out["header_logo_opacity"] = round(max(0.15, min(1.0, float(src.get("header_logo_opacity", 1.0)))), 2)
    except (TypeError, ValueError):
        out["header_logo_opacity"] = 1.0
    out["header_logo_washout"] = bool(src.get("header_logo_washout", False))
    out["header_logo_behind"] = bool(src.get("header_logo_behind", False))
    out["footer_logo_url"] = _sanitize_hf_logo_url(src.get("footer_logo_url", ""))
    try:
        out["footer_logo_height_px"] = max(18, min(72, int(src.get("footer_logo_height_px", 24))))
    except (TypeError, ValueError):
        out["footer_logo_height_px"] = 24
    fl_al = str(src.get("footer_logo_align") or "left").strip().lower()
    out["footer_logo_align"] = fl_al if fl_al in ("left", "center", "right") else "left"
    try:
        out["footer_logo_opacity"] = round(max(0.15, min(1.0, float(src.get("footer_logo_opacity", 1.0)))), 2)
    except (TypeError, ValueError):
        out["footer_logo_opacity"] = 1.0
    out["footer_logo_washout"] = bool(src.get("footer_logo_washout", False))
    out["footer_logo_behind"] = bool(src.get("footer_logo_behind", False))
    out["watermark_text"] = str(src.get("watermark_text") or "").replace("\x00", "").strip()[:80]
    return out


_SECTION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,48}$")


def _normalize_sections(
    raw: Any,
    *,
    fallback_orientation: str = "portrait",
    fallback_hf: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    base_orient = "landscape" if fallback_orientation == "landscape" else "portrait"
    for idx, item in enumerate(raw[:40]):
        if not isinstance(item, dict):
            continue
        raw_id = str(item.get("id") or f"sec_{idx + 1}").strip()
        sec_id = raw_id if _SECTION_ID_RE.match(raw_id) else f"sec_{idx + 1}"
        if sec_id in seen_ids:
            sec_id = f"sec_{idx + 1}_{uuid.uuid4().hex[:4]}"
        seen_ids.add(sec_id)

        bt = str(item.get("break_type") or "next_page").strip().lower()
        break_type = "continuous" if bt == "continuous" else "next_page"
        orient = str(item.get("orientation") or base_orient).strip().lower()
        orientation = "landscape" if orient == "landscape" else "portrait"
        try:
            cols = int(item.get("columns", 1))
        except (TypeError, ValueError):
            cols = 1
        cols = cols if cols in (1, 2, 3) else 1
        fmt = str(item.get("page_num_format") or "page_x_of_y").strip().lower()
        if fmt not in ("plain", "page_x_of_y", "roman_lower", "roman_upper"):
            fmt = "page_x_of_y"
        raw_start = item.get("page_num_start")
        pn_start: int | None = None
        if raw_start is not None and raw_start != "":
            try:
                pn_start = max(0, min(999, int(raw_start)))
            except (TypeError, ValueError):
                pn_start = None
        raw_hf = item.get("header_footer")
        sec_hf = (
            _normalize_header_footer(raw_hf)
            if isinstance(raw_hf, dict) and len(raw_hf) > 0
            else (dict(fallback_hf) if (idx == 0 and isinstance(fallback_hf, dict)) else _normalize_header_footer({}))
        )
        out.append(
            {
                "id": sec_id,
                "break_type": break_type,
                "orientation": orientation,
                "columns": cols,
                "page_num_format": fmt,
                "page_num_start": pn_start,
                "link_header_prev": True if idx == 0 else bool(item.get("link_header_prev", True)),
                "link_footer_prev": True if idx == 0 else bool(item.get("link_footer_prev", True)),
                "header_footer": sec_hf,
            }
        )
    return out


def _clamp_in(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return default
    return round(max(lo, min(hi, f)), 2)


def _normalize_custom_margins(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {**DEFAULT_CUSTOM_MARGINS, "mirror_margins": False, "gutter_in": 0.0}
    return {
        "top_in": _clamp_in(raw.get("top_in"), 0.25, 2.5, 1.0),
        "bottom_in": _clamp_in(raw.get("bottom_in"), 0.25, 2.5, 1.0),
        "left_in": _clamp_in(raw.get("left_in"), 0.25, 2.5, 1.0),
        "right_in": _clamp_in(raw.get("right_in"), 0.25, 2.5, 1.0),
        "mirror_margins": bool(raw.get("mirror_margins", False)),
        "gutter_in": _clamp_in(raw.get("gutter_in"), 0.0, 1.5, 0.0),
    }


def _normalize_tab_stops(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw[:16]:
        if not isinstance(item, dict):
            continue
        pos = _clamp_in(item.get("pos_in"), 0.1, 12.0, -1.0)
        if pos < 0.1:
            continue
        al = str(item.get("align") or "left").strip().lower()
        align = al if al in ("left", "center", "right") else "left"
        out.append({"pos_in": pos, "align": align})
    out.sort(key=lambda t: t["pos_in"])
    return out


def _normalize_indents(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {**DEFAULT_INDENTS, "tab_stops": []}
    return {
        "first_line_in": _clamp_in(raw.get("first_line_in"), 0.0, 2.5, 0.0),
        "hanging_in": _clamp_in(raw.get("hanging_in"), 0.0, 2.5, 0.0),
        "left_in": _clamp_in(raw.get("left_in"), 0.0, 2.5, 0.0),
        "right_in": _clamp_in(raw.get("right_in"), 0.0, 2.5, 0.0),
        "tab_stops": _normalize_tab_stops(raw.get("tab_stops")),
    }


VALID_STYLE_KEYS = ("normal", "h1", "h2", "h3", "quote")


def _normalize_style_set(raw: Any) -> dict[str, dict[str, Any]]:
    """Sanitize and normalize custom document Style Set definitions (`normal`, `h1`, `h2`, `h3`, `quote`)."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for key in VALID_STYLE_KEYS:
        entry = raw.get(key)
        if not isinstance(entry, dict):
            continue
        clean: dict[str, Any] = {}
        ff = _sanitize_hf_font_family(entry.get("font_family", ""))
        if ff:
            clean["font_family"] = ff
        if entry.get("font_size_pt") is not None:
            try:
                pt = round(max(7.0, min(72.0, float(entry["font_size_pt"]))), 1)
                clean["font_size_pt"] = pt
            except (TypeError, ValueError):
                pass
        col = _sanitize_hf_css_color(entry.get("color", ""))
        if col:
            clean["color"] = col
        bcol = _sanitize_hf_css_color(entry.get("border_color", ""))
        if bcol:
            clean["border_color"] = bcol
        for bkey in ("bold", "italic", "underline"):
            if bkey in entry and isinstance(entry[bkey], bool):
                clean[bkey] = entry[bkey]
        if entry.get("line_height") is not None:
            try:
                lh = round(max(1.0, min(3.0, float(entry["line_height"]))), 2)
                clean["line_height"] = lh
            except (TypeError, ValueError):
                pass
        if entry.get("space_before_px") is not None:
            try:
                clean["space_before_px"] = max(0, min(64, int(round(float(entry["space_before_px"])))))
            except (TypeError, ValueError):
                pass
        if entry.get("space_after_px") is not None:
            try:
                clean["space_after_px"] = max(0, min(64, int(round(float(entry["space_after_px"])))))
            except (TypeError, ValueError):
                pass
        if clean:
            out[key] = clean
    return out


_HEX6_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
VALID_STORYBOARD_NODE_TYPES = ("scene", "character", "image", "note")


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return default
    if f != f or f in (float("inf"), float("-inf")):
        return default
    return round(max(lo, min(hi, f)), 2)


_MEDIA_HTML_REF_RE = re.compile(r"/media/([A-Za-z0-9._-]+)")
_STORYBOARD_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._ -]+$")


def _sanitize_storyboard_image_filename(val: Any) -> str:
    raw_full = str(val or "")
    # Reject NUL bytes and any ASCII control characters before trimming (RED_TEAM_AUDIT_V3 #8)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw_full):
        return ""
    raw = raw_full.strip()
    if not raw or "/" in raw or "\\" in raw or ".." in raw:
        return ""
    if not _STORYBOARD_SAFE_NAME_RE.match(raw):
        return ""
    name = Path(raw).name
    if name != raw or len(name) > 180:
        return ""
    if Path(name).suffix.lower() not in ALLOWED_MEDIA_EXTS:
        return ""
    return name


def _extract_media_filenames_from_doc(
    doc_html: str,
    storyboard: Any,
    header_footer: Any = None,
    sections: Any = None,
) -> set[str]:
    """Extract all `media/` filenames referenced by a document's HTML, storyboard nodes, or header/footer logos."""
    names: set[str] = set()
    for m in _MEDIA_HTML_REF_RE.finditer(doc_html or ""):
        clean = _sanitize_storyboard_image_filename(m.group(1))
        if clean:
            names.add(clean)
    if isinstance(storyboard, dict):
        for sc in storyboard.get("scenes") or []:
            if not isinstance(sc, dict):
                continue
            if str(sc.get("image_src_kind") or "").lower() == "media":
                clean = _sanitize_storyboard_image_filename(sc.get("image_filename", ""))
                if clean:
                    names.add(clean)
    hf_dicts: list[dict[str, Any]] = []
    if isinstance(header_footer, dict):
        hf_dicts.append(header_footer)
    if isinstance(sections, list):
        for sec in sections:
            if isinstance(sec, dict) and isinstance(sec.get("header_footer"), dict):
                hf_dicts.append(sec["header_footer"])
    for hfd in hf_dicts:
        for logo_key in ("header_logo_url", "footer_logo_url"):
            lurl = str(hfd.get(logo_key) or "").strip()
            if lurl.startswith("/media/"):
                clean = _sanitize_storyboard_image_filename(lurl[len("/media/") :])
                if clean:
                    names.add(clean)
    return names


def _normalize_storyboard(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        scenes_in = raw.get("scenes")
        if scenes_in is None:
            scenes_in = raw.get("nodes", [])
        edges_in = raw.get("edges", [])
        groups_in = raw.get("groups", [])
        vp_in = raw.get("viewport", {})
    elif isinstance(raw, list):
        scenes_in = raw
        edges_in = []
        groups_in = []
        vp_in = {}
    else:
        scenes_in = []
        edges_in = []
        groups_in = []
        vp_in = {}

    scenes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    if isinstance(scenes_in, list):
        for idx, item in enumerate(scenes_in[:150]):
            if not isinstance(item, dict):
                continue
            node_id = str(item.get("id") or f"sc_{idx + 1}_{uuid.uuid4().hex[:6]}").strip()[:80]
            if not node_id or node_id in seen_ids:
                node_id = f"sc_{idx + 1}_{uuid.uuid4().hex[:6]}"
            seen_ids.add(node_id)

            try:
                ant = max(1, min(10, int(item.get("anticipation", 5))))
            except (TypeError, ValueError):
                ant = 5
            try:
                wt = max(0, int(item.get("word_target", 0)))
            except (TypeError, ValueError):
                wt = 0

            default_x = 80.0 + (idx % 4) * 330.0
            default_y = 70.0 + (idx // 4) * 320.0
            raw_color = str(item.get("color") or "").strip()
            color = raw_color if _HEX6_RE.match(raw_color) else ""

            img_file = _sanitize_storyboard_image_filename(item.get("image_filename"))
            raw_kind = str(item.get("image_src_kind") or "").strip().lower()
            if not img_file:
                img_kind = ""
            elif raw_kind == "gallery":
                img_kind = "gallery"
            else:
                img_kind = "media"

            raw_fit = str(item.get("image_fit") or "cover").strip().lower()
            img_fit = "contain" if raw_fit == "contain" else "cover"
            raw_type = str(item.get("node_type") or "scene").strip().lower()
            if raw_type == "plot_beat":
                raw_type = "scene"
            node_type = raw_type if raw_type in VALID_STORYBOARD_NODE_TYPES else "scene"

            raw_traits = item.get("traits")
            traits_list: list[str] = []
            if isinstance(raw_traits, list):
                for t in raw_traits[:40]:
                    s_t = str(t or "").strip()[:120]
                    if s_t:
                        traits_list.append(s_t)
            else:
                legacy_traits = str(item.get("char_traits") or "").strip()
                if legacy_traits:
                    traits_list = [p.strip()[:120] for p in legacy_traits.split(",") if p.strip()][:40]

            raw_blocks = item.get("text_blocks")
            text_blocks: list[str] = []
            if isinstance(raw_blocks, list):
                for blk in raw_blocks[:20]:
                    text_blocks.append(str(blk or "")[:1000])

            scenes.append(
                {
                    "id": node_id,
                    "title": str(item.get("title") or f"Scene {idx + 1}").strip()[:140],
                    "summary": str(item.get("summary") or "").strip()[:1000],
                    "section_anchor": str(item.get("section_anchor") or "").strip()[:160],
                    "anticipation": ant,
                    "beat_done": bool(item.get("beat_done", False)),
                    "foreshadowing": str(item.get("foreshadowing") or "").strip()[:400],
                    "payoff_done": bool(item.get("payoff_done", False)),
                    "word_target": wt,
                    "x": _clamp_float(item.get("x"), -4000.0, 8000.0, default_x),
                    "y": _clamp_float(item.get("y"), -4000.0, 8000.0, default_y),
                    "color": color,
                    "node_type": node_type,
                    "char_role": str(item.get("char_role") or "").strip()[:120],
                    "char_arc": str(item.get("char_arc") or "").strip()[:200],
                    "char_traits": ", ".join(traits_list)[:240],
                    "traits": traits_list,
                    "text_blocks": text_blocks,
                    "image_filename": img_file,
                    "image_src_kind": img_kind,
                    "image_fit": img_fit,
                }
            )

    edges: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    if isinstance(edges_in, list):
        for idx, edge in enumerate(edges_in[:300]):
            if not isinstance(edge, dict):
                continue
            src = str(edge.get("source_id") or "").strip()
            dst = str(edge.get("target_id") or "").strip()
            if not src or not dst or src == dst:
                continue
            if src not in seen_ids or dst not in seen_ids:
                continue
            if (src, dst) in seen_pairs:
                continue
            seen_pairs.add((src, dst))
            raw_ec = str(edge.get("color") or "").strip()
            ec = raw_ec if _HEX6_RE.match(raw_ec) else ""
            edges.append(
                {
                    "id": str(edge.get("id") or f"edge_{idx + 1}_{uuid.uuid4().hex[:6]}").strip()[:80],
                    "source_id": src,
                    "target_id": dst,
                    "label": str(edge.get("label") or "").strip()[:120],
                    "color": ec,
                }
            )

    groups: list[dict[str, Any]] = []
    seen_gids: set[str] = set()
    if isinstance(groups_in, list):
        for idx, grp in enumerate(groups_in[:40]):
            if not isinstance(grp, dict):
                continue
            gid = str(grp.get("id") or f"grp_{idx + 1}_{uuid.uuid4().hex[:6]}").strip()[:80]
            if not gid or gid in seen_gids:
                gid = f"grp_{idx + 1}_{uuid.uuid4().hex[:6]}"
            seen_gids.add(gid)
            raw_gc = str(grp.get("color") or "").strip()
            gc = raw_gc if _HEX6_RE.match(raw_gc) else ""
            groups.append(
                {
                    "id": gid,
                    "title": str(grp.get("title") or f"Act {idx + 1}").strip()[:100],
                    "x": _clamp_float(grp.get("x"), -4000.0, 8000.0, 40.0 + idx * 420.0),
                    "y": _clamp_float(grp.get("y"), -4000.0, 8000.0, 30.0),
                    "w": _clamp_float(grp.get("w"), 220.0, 4000.0, 660.0),
                    "h": _clamp_float(grp.get("h"), 180.0, 3000.0, 440.0),
                    "color": gc,
                }
            )

    vp = vp_in if isinstance(vp_in, dict) else {}
    viewport = {
        "x": _clamp_float(vp.get("x"), -5000.0, 5000.0, 0.0),
        "y": _clamp_float(vp.get("y"), -5000.0, 5000.0, 0.0),
        "zoom": _clamp_float(vp.get("zoom"), 0.25, 2.0, 1.0),
    }

    return {"scenes": scenes, "edges": edges, "groups": groups, "viewport": viewport}


DOCUMENTS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'Untitled Document',
    content_html TEXT NOT NULL DEFAULT '',
    plain_text TEXT NOT NULL DEFAULT '',
    dialect TEXT NOT NULL DEFAULT 'en-US' CHECK (dialect IN ('en-US', 'en-GB')),
    ignored_rules_json TEXT NOT NULL DEFAULT '[]',
    word_count INTEGER NOT NULL DEFAULT 0,
    page_size TEXT NOT NULL DEFAULT 'a4',
    margins TEXT NOT NULL DEFAULT 'normal',
    orientation TEXT NOT NULL DEFAULT 'portrait',
    paper_style TEXT NOT NULL DEFAULT 'print_white',
    header_text TEXT NOT NULL DEFAULT '',
    footer_text TEXT NOT NULL DEFAULT '',
    line_spacing TEXT NOT NULL DEFAULT '1.5',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT 'Checkpoint',
    title TEXT NOT NULL DEFAULT '',
    content_html TEXT NOT NULL DEFAULT '',
    plain_text TEXT NOT NULL DEFAULT '',
    word_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_decks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id INTEGER NOT NULL REFERENCES study_decks(id) ON DELETE CASCADE,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    cloze_text TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    image_filename TEXT NOT NULL DEFAULT '',
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval_days INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    next_review_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_documents_updated ON documents(updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_doc_versions_doc ON document_versions(document_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_study_cards_deck ON study_cards(deck_id, next_review_at);
"""

DOCUMENT_TEMPLATES: list[dict[str, str]] = [
    {
        "id": "blank",
        "key": "blank",
        "category": "General",
        "name": "Blank Document",
        "description": "Clean A4 sheet ready for writing.",
        "title": "Untitled Document",
        "page_size": "a4",
        "margins": "normal",
        "orientation": "portrait",
        "line_spacing": "1.5",
        "header_text": "",
        "footer_text": "",
        "content_html": "<p></p>",
    },
    {
        "id": "academic",
        "key": "academic",
        "category": "Research",
        "name": "Academic Paper",
        "description": "Structured research paper with Abstract, Methodology, Results & References.",
        "title": "Research Paper Title",
        "page_size": "a4",
        "margins": "normal",
        "orientation": "portrait",
        "line_spacing": "2.0",
        "header_text": "Running Head · Research Paper",
        "footer_text": "Juno Word Pro",
        "content_html": (
            "<h1>Research Paper Title</h1>"
            "<p><em>Author Name · Department · Date</em></p>"
            "<h2>Abstract</h2>"
            "<p>Summarize the research problem, method, key findings, and practical contribution in 150–250 words.</p>"
            "<h2>1. Introduction</h2>"
            "<p>IT has changed the way how information, communication and services are managed in the community. "
            "Introduce the context and clearly state your research objective.</p>"
            "<h2>2. Methodology</h2>"
            "<table><thead><tr><th>Stage</th><th>Instrument</th><th>Target Sample</th></tr></thead>"
            "<tbody><tr><td>Phase 1</td><td>Structured Survey</td><td>120 participants</td></tr>"
            "<tr><td>Phase 2</td><td>Field Validation</td><td>30 interviews</td></tr></tbody></table>"
            "<h2>3. Results &amp; Discussion</h2>"
            "<p>Present empirical outcomes objectively and connect them back to prior literature.</p>"
            "<h2>References</h2>"
            "<ul><li>Author, A. (2026). <em>Title of Reference Work</em>. Publisher.</li></ul>"
        ),
    },
    {
        "id": "proposal",
        "key": "proposal",
        "category": "Business",
        "name": "Business Proposal",
        "description": "Executive summary, deliverables table, timeline, and budget breakdown.",
        "title": "Project Proposal",
        "page_size": "letter",
        "margins": "normal",
        "orientation": "portrait",
        "line_spacing": "1.5",
        "header_text": "Client Proposal",
        "footer_text": "Confidential",
        "content_html": (
            "<h1>Project Proposal</h1>"
            "<p><strong>Prepared for:</strong> Client Name · <strong>Date:</strong> Today</p>"
            "<h2>Executive Summary</h2>"
            "<p>Outline the client challenge and how this proposal delivers measurable value within schedule and budget.</p>"
            "<h2>Scope &amp; Deliverables</h2>"
            "<table><thead><tr><th>Deliverable</th><th>Timeline</th><th>Estimate</th></tr></thead>"
            "<tbody><tr><td>Discovery &amp; Architecture</td><td>Week 1–2</td><td>$1,500</td></tr>"
            "<tr><td>Implementation &amp; QA</td><td>Week 3–6</td><td>$4,500</td></tr></tbody></table>"
            "<h2>Next Steps</h2>"
            "<ol><li>Review and approve project scope.</li><li>Schedule kickoff meeting.</li><li>Begin Phase 1 execution.</li></ol>"
        ),
    },
    {
        "id": "minutes",
        "key": "minutes",
        "category": "Operations",
        "name": "Meeting Minutes",
        "description": "Attendees, key decisions, and action items table.",
        "title": "Meeting Minutes",
        "page_size": "a4",
        "margins": "narrow",
        "orientation": "portrait",
        "line_spacing": "1.15",
        "header_text": "Weekly Sync",
        "footer_text": "Internal Notes",
        "content_html": (
            "<h1>Meeting Minutes</h1>"
            "<p><strong>Date:</strong> Today · <strong>Facilitator:</strong> Team Lead · <strong>Attendees:</strong> List names</p>"
            "<h2>Key Decisions</h2>"
            "<ul><li>Approved Q4 roadmap milestones.</li><li>Confirmed offline-first delivery architecture.</li></ul>"
            "<h2>Action Items</h2>"
            "<table><thead><tr><th>Owner</th><th>Action Item</th><th>Due Date</th></tr></thead>"
            "<tbody><tr><td>Alex</td><td>Finalize design review deck</td><td>Friday</td></tr>"
            "<tr><td>Sam</td><td>Verify release test suite</td><td>Monday</td></tr></tbody></table>"
        ),
    },
    {
        "id": "editorial",
        "key": "editorial",
        "category": "Writing",
        "name": "Editorial Essay",
        "description": "Long-form essay with pull quote and clear section hierarchy.",
        "title": "On Quiet Craft",
        "page_size": "a4",
        "margins": "wide",
        "orientation": "portrait",
        "line_spacing": "1.5",
        "header_text": "Essay Draft",
        "footer_text": "",
        "content_html": (
            "<h1>On Quiet Craft</h1>"
            "<blockquote>Good tools disappear when you are thinking clearly, leaving only your voice on the page.</blockquote>"
            "<p>Begin with a concrete scene or question that anchors your thesis for the reader.</p>"
            "<h2>Developing the Argument</h2>"
            "<p>Support each claim with evidence, rhythm, and clear transitions between ideas.</p>"
        ),
    },
    {
        "id": "resume",
        "key": "resume",
        "category": "Career",
        "name": "Executive Resume",
        "description": "Clean Swiss-style CV with Summary, Experience, and Skills.",
        "title": "Your Name — Resume",
        "page_size": "letter",
        "margins": "narrow",
        "orientation": "portrait",
        "line_spacing": "1.15",
        "header_text": "",
        "footer_text": "",
        "content_html": (
            "<h1>Your Name</h1>"
            "<p>City, Country · email@example.com · Portfolio / GitHub</p>"
            "<h2>Professional Summary</h2>"
            "<p>Results-focused specialist with experience delivering reliable software, research, and design systems.</p>"
            "<h2>Experience</h2>"
            "<h3>Senior Role · Company Name (2024 – Present)</h3>"
            "<ul><li>Led end-to-end delivery of core workflows, cutting turnaround time by 40%.</li>"
            "<li>Collaborated across engineering and design to maintain high quality standards.</li></ul>"
            "<h2>Skills</h2>"
            "<p><strong>Core:</strong> Systems Design, Technical Writing, Analytics, Leadership.</p>"
        ),
    },
]

_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_WORD_RE = re.compile(r"\b[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?\b")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")
_HEX_COLOR_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_RGB_COLOR_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*[\d.]+)?\s*\)")

# Strict allowlist HTML sanitizer (`C-01` stored/export XSS defense)
_BLOCKED_HTML_TAGS = frozenset(
    {
        "script",
        "style",
        "iframe",
        "object",
        "embed",
        "applet",
        "svg",
        "math",
        "template",
        "noscript",
        "form",
        "textarea",
        "select",
        "button",
        "link",
        "meta",
        "base",
    }
)
_ALLOWED_HTML_TAGS = frozenset(
    {
        "p",
        "br",
        "div",
        "span",
        "h1",
        "h2",
        "h3",
        "h4",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "s",
        "ins",
        "del",
        "strike",
        "sub",
        "sup",
        "blockquote",
        "pre",
        "code",
        "ul",
        "ol",
        "li",
        "table",
        "thead",
        "tbody",
        "tfoot",
        "tr",
        "th",
        "td",
        "figure",
        "figcaption",
        "img",
        "a",
        "hr",
        "input",
        "font",
    }
)
_VOID_HTML_TAGS = frozenset({"br", "hr", "img", "input"})
_SAFE_CSS_PROPS = frozenset(
    {
        "color",
        "background-color",
        "font-family",
        "font-size",
        "font-weight",
        "font-style",
        "text-decoration",
        "text-align",
        "margin-left",
        "margin-top",
        "margin-bottom",
        "padding-left",
        "padding-right",
        "text-indent",
        "width",
        "height",
        "min-width",
        "line-height",
        "clip-path",
        "transform",
        "filter",
        "left",
        "top",
        "z-index",
    }
)
_CLIP_PATH_INSET_RE = re.compile(
    r"^(?:inset\(\s*\d{1,2}(?:\.\d+)?%\s+\d{1,2}(?:\.\d+)?%\s+\d{1,2}(?:\.\d+)?%\s+\d{1,2}(?:\.\d+)?%(?:\s+round\s+\d{1,3}px)?\s*\)|ellipse\([0-9.% a-z]+\)|polygon\([0-9.%, ]+\))$",
    re.IGNORECASE,
)
_IMG_WRAP_MODES = frozenset(
    {"inline", "square", "square_left", "square_right", "tight", "through", "top_bottom", "behind", "in_front"}
)
_IMG_FILTER_MODES = frozenset({"none", "grayscale", "sepia", "washout"})
_IMG_STYLE_MODES = frozenset({"none", "rounded", "shadow", "glass", "border"})
_IMG_CROP_SHAPES = frozenset({"rect", "rounded", "circle", "diamond", "hexagon", "pill", "triangle"})
_CROP_ATTR_RE = re.compile(r"^\d{1,2},\d{1,2},\d{1,2},\d{1,2}$")
_PTABS_ATTR_RE = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})?:(?:left|center|right))(?:,\d{1,2}(?:\.\d{1,2})?:(?:left|center|right)){0,15}$")
_SAFE_ID_ATTR_RE = re.compile(r"^[A-Za-z0-9_-]{2,48}$")
_TABLE_FORMULA_RE = re.compile(r"^=(?:SUM|AVG|COUNT)\((?:ABOVE|LEFT)\)$", re.IGNORECASE)
_LOCAL_IMG_RE = re.compile(r"^/(?:gallery|media)/[A-Za-z0-9._%-]+$")


def _is_safe_href(raw: str) -> bool:
    cleaned = re.sub(r"[\x00-\x1f\x7f\s]+", "", raw or "").lower()
    return (
        cleaned.startswith("http://")
        or cleaned.startswith("https://")
        or cleaned.startswith("mailto:")
        or cleaned.startswith("#")
    )


def _sanitize_css_style(style: str) -> str:
    safe_decls: list[str] = []
    for part in (style or "").split(";"):
        if ":" not in part:
            continue
        prop, val = part.split(":", 1)
        prop_low = prop.strip().lower()
        val_clean = val.strip()
        if prop_low not in _SAFE_CSS_PROPS or not val_clean:
            continue
        val_low = val_clean.lower()
        if any(bad in val_low for bad in ("url(", "expression(", "javascript:", "vbscript:", "@import")):
            continue
        if prop_low == "clip-path" and not _CLIP_PATH_INSET_RE.match(val_clean):
            continue
        safe_decls.append(f"{prop_low}: {val_clean}")
    return "; ".join(safe_decls)


class _StrictHtmlSanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._blocked_depth = 0
        self._open_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _BLOCKED_HTML_TAGS:
            self._blocked_depth += 1
            return
        if self._blocked_depth > 0 or t not in _ALLOWED_HTML_TAGS:
            return

        amap = {k.lower(): (v or "") for k, v in attrs if k}
        if t == "input" and amap.get("type", "").lower() != "checkbox":
            return
        if t == "img":
            src = amap.get("src", "").strip()
            if ".." in src or "\\" in src or not _LOCAL_IMG_RE.match(src):
                return

        safe_attrs: list[str] = []
        cls = " ".join(tok for tok in amap.get("class", "").split() if re.match(r"^[A-Za-z0-9_-]+$", tok))
        if cls:
            safe_attrs.append(f'class="{html.escape(cls, quote=True)}"')
        css = _sanitize_css_style(amap.get("style", ""))
        if css:
            safe_attrs.append(f'style="{html.escape(css, quote=True)}"')

        if t == "a":
            href = amap.get("href", "").strip()
            if _is_safe_href(href):
                safe_attrs.append(f'href="{html.escape(href, quote=True)}"')
                safe_attrs.append('target="_blank"')
                safe_attrs.append('rel="noopener noreferrer"')
        elif t == "img":
            safe_attrs.append(f'src="{html.escape(amap["src"].strip(), quote=True)}"')
            if amap.get("alt"):
                safe_attrs.append(f'alt="{html.escape(amap["alt"][:240], quote=True)}"')
            dw = amap.get("data-w", "").strip()
            if dw.isdigit():
                safe_attrs.append(f'data-w="{max(10, min(100, int(dw)))}"')
            for px_attr in ("data-w-px", "data-h-px"):
                pv = amap.get(px_attr, "").strip()
                if pv.isdigit():
                    safe_attrs.append(f'{px_attr}="{max(24, min(2400, int(pv)))}"')
            drot = amap.get("data-rot", "").strip()
            if re.match(r"^-?\d{1,3}$", drot):
                safe_attrs.append(f'data-rot="{max(-360, min(360, int(drot)))}"')
            for b_attr in ("data-flip-h", "data-flip-v"):
                if amap.get(b_attr, "").strip().lower() == "true":
                    safe_attrs.append(f'{b_attr}="true"')
            if amap.get("data-lock-ratio", "").strip().lower() in ("true", "false"):
                safe_attrs.append(f'data-lock-ratio="{amap["data-lock-ratio"].strip().lower()}"')
            df = amap.get("data-filter", "").strip().lower()
            if df in _IMG_FILTER_MODES:
                safe_attrs.append(f'data-filter="{df}"')
            for bc_attr in ("data-brightness", "data-contrast"):
                bcv = amap.get(bc_attr, "").strip()
                if bcv.isdigit():
                    safe_attrs.append(f'{bc_attr}="{max(40, min(180, int(bcv)))}"')
            dst = amap.get("data-img-style", "").strip().lower()
            if dst in _IMG_STYLE_MODES:
                safe_attrs.append(f'data-img-style="{dst}"')
            dcs = amap.get("data-crop-shape", "").strip().lower()
            if dcs in _IMG_CROP_SHAPES:
                safe_attrs.append(f'data-crop-shape="{dcs}"')
            dlink = amap.get("data-link", "").strip()
            if dlink and _is_safe_href(dlink):
                safe_attrs.append(f'data-link="{html.escape(dlink[:500], quote=True)}"')
            dcrop = amap.get("data-crop", "").strip()
            if _CROP_ATTR_RE.match(dcrop):
                vals = [max(0, min(45, int(x))) for x in dcrop.split(",")]
                if vals[0] + vals[2] <= 80 and vals[1] + vals[3] <= 80:
                    safe_attrs.append(f'data-crop="{vals[0]},{vals[1]},{vals[2]},{vals[3]}"')
        elif t == "figure":
            al = amap.get("data-align", "").strip().lower()
            if al in ("left", "center", "right"):
                safe_attrs.append(f'data-align="{al}"')
            wr = amap.get("data-wrap", "").strip().lower()
            if wr in _IMG_WRAP_MODES:
                safe_attrs.append(f'data-wrap="{wr}"')
            for coord_attr in ("data-x", "data-y"):
                cv = amap.get(coord_attr, "").strip()
                if re.match(r"^-?\d{1,4}(?:\.\d+)?$", cv):
                    safe_attrs.append(f'{coord_attr}="{round(max(-2000.0, min(2000.0, float(cv))), 1)}"')
            dz = amap.get("data-z", "").strip()
            if re.match(r"^-?\d{1,3}$", dz):
                safe_attrs.append(f'data-z="{max(-10, min(100, int(dz)))}"')
            fid = amap.get("data-juno-fid", "").strip()
            if fid and _SAFE_ID_ATTR_RE.match(fid):
                safe_attrs.append(f'data-juno-fid="{fid}"')
        elif t == "figcaption":
            ck = amap.get("data-caption-kind", "").strip().lower()
            if ck in ("figure", "table"):
                safe_attrs.append(f'data-caption-kind="{ck}"')
            cid = amap.get("data-caption-id", "").strip()
            if cid and _SAFE_ID_ATTR_RE.match(cid):
                safe_attrs.append(f'data-caption-id="{cid}"')
            cnum = amap.get("data-caption-num", "").strip()
            if cnum.isdigit():
                safe_attrs.append(f'data-caption-num="{max(1, min(999, int(cnum)))}"')
        elif t in ("p", "li", "blockquote"):
            ck = amap.get("data-caption-kind", "").strip().lower()
            if ck in ("figure", "table"):
                safe_attrs.append(f'data-caption-kind="{ck}"')
            cid = amap.get("data-caption-id", "").strip()
            if cid and _SAFE_ID_ATTR_RE.match(cid):
                safe_attrs.append(f'data-caption-id="{cid}"')
            cnum = amap.get("data-caption-num", "").strip()
            if cnum.isdigit():
                safe_attrs.append(f'data-caption-num="{max(1, min(999, int(cnum)))}"')
            for p_attr in ("data-p-left", "data-p-first", "data-p-hang", "data-p-right"):
                pv = amap.get(p_attr, "").strip()
                if pv:
                    try:
                        fval = round(max(0.0, min(3.5, float(pv))), 2)
                        safe_attrs.append(f'{p_attr}="{fval}"')
                    except ValueError:
                        pass
            ptabs = amap.get("data-p-tabs", "").strip().lower()
            if ptabs and _PTABS_ATTR_RE.match(ptabs):
                safe_attrs.append(f'data-p-tabs="{ptabs}"')
            for pg_attr in ("data-keep-next", "data-keep-lines", "data-widow-ctrl"):
                if amap.get(pg_attr, "").strip().lower() == "true":
                    safe_attrs.append(f'{pg_attr}="true"')
        elif t == "table":
            if amap.get("data-repeat-header", "").strip().lower() == "true":
                safe_attrs.append('data-repeat-header="true"')
        elif t in ("ins", "del"):
            auth = amap.get("data-author", "").replace("\x00", "").strip()[:80]
            if auth:
                safe_attrs.append(f'data-author="{html.escape(auth, quote=True)}"')
            ts = amap.get("data-ts", "").replace("\x00", "").strip()[:40]
            if ts:
                safe_attrs.append(f'data-ts="{html.escape(ts, quote=True)}"')
            ttl = amap.get("title", "").replace("\x00", "").strip()[:140]
            if ttl:
                safe_attrs.append(f'title="{html.escape(ttl, quote=True)}"')
        elif t == "span":
            ta = amap.get("data-tab-align", "").strip().lower()
            if ta in ("left", "center", "right"):
                safe_attrs.append(f'data-tab-align="{ta}"')
            sbn = amap.get("data-sb-node-id", "").strip()
            if sbn and re.match(r"^[A-Za-z0-9_-]{2,48}$", sbn):
                safe_attrs.append(f'data-sb-node-id="{sbn}"')
                ttl = amap.get("title", "").replace("\x00", "").strip()[:140]
                if ttl:
                    safe_attrs.append(f'title="{html.escape(ttl, quote=True)}"')
        elif t == "sup":
            if amap.get("data-fn"):
                safe_attrs.append(f'data-fn="{html.escape(amap["data-fn"][:500], quote=True)}"')
            if amap.get("title"):
                safe_attrs.append(f'title="{html.escape(amap["title"][:500], quote=True)}"')
        elif t == "hr":
            if amap.get("data-page-break", "").lower() == "true":
                safe_attrs.append('data-page-break="true"')
        elif t == "input":
            safe_attrs.append('type="checkbox"')
            if "checked" in amap:
                safe_attrs.append('checked="checked"')
        elif t in ("td", "th"):
            cs = amap.get("colspan", "").strip()
            if cs.isdigit():
                n = max(1, min(12, int(cs)))
                if n > 1:
                    safe_attrs.append(f'colspan="{n}"')
            rs = amap.get("rowspan", "").strip()
            if rs.isdigit():
                n = max(1, min(12, int(rs)))
                if n > 1:
                    safe_attrs.append(f'rowspan="{n}"')
            df = amap.get("data-formula", "").strip().upper()
            if df and _TABLE_FORMULA_RE.match(df):
                safe_attrs.append(f'data-formula="{df}"')
        elif t in ("h1", "h2", "h3"):
            anc = amap.get("data-juno-anchor", "").strip()
            if anc and re.match(r"^[A-Za-z0-9_-]{2,48}$", anc):
                safe_attrs.append(f'data-juno-anchor="{anc}"')
            for pg_attr in ("data-keep-next", "data-keep-lines", "data-widow-ctrl"):
                if amap.get(pg_attr, "").strip().lower() == "true":
                    safe_attrs.append(f'{pg_attr}="true"')
        elif t == "div":
            if amap.get("data-juno-toc", "").lower() == "true":
                safe_attrs.append('data-juno-toc="true"')
            if amap.get("data-juno-lof", "").lower() == "true":
                safe_attrs.append('data-juno-lof="true"')
            lang = amap.get("data-lang", "").strip()
            if lang and re.match(r"^[A-Za-z0-9_+.# -]{1,24}$", lang):
                safe_attrs.append(f'data-lang="{html.escape(lang, quote=True)}"')
            sec_id = amap.get("data-section-id", "").strip()
            if sec_id and _SECTION_ID_RE.match(sec_id):
                safe_attrs.append(f'data-section-id="{sec_id}"')
            bt = amap.get("data-break-type", "").strip().lower()
            if bt in ("next_page", "continuous"):
                safe_attrs.append(f'data-break-type="{bt}"')
            if "doc-section-break" in cls.split():
                safe_attrs.append('contenteditable="false"')
        elif t == "font":
            col = amap.get("color", "").strip()
            if re.match(r"^#[0-9a-fA-F]{3,6}$", col):
                safe_attrs.append(f'color="{col}"')
            face = amap.get("face", "").strip()
            if re.match(r"^[A-Za-z0-9 ,'\"-]+$", face):
                safe_attrs.append(f'face="{html.escape(face, quote=True)}"')

        attr_str = (" " + " ".join(safe_attrs)) if safe_attrs else ""
        if t in _VOID_HTML_TAGS:
            self.parts.append(f"<{t}{attr_str} />")
        else:
            self.parts.append(f"<{t}{attr_str}>")
            self._open_stack.append(t)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _BLOCKED_HTML_TAGS:
            if self._blocked_depth > 0:
                self._blocked_depth -= 1
            return
        if self._blocked_depth > 0 or t not in _ALLOWED_HTML_TAGS or t in _VOID_HTML_TAGS:
            return
        if t in self._open_stack:
            while self._open_stack:
                top = self._open_stack.pop()
                self.parts.append(f"</{top}>")
                if top == t:
                    break

    def handle_data(self, data: str) -> None:
        if self._blocked_depth > 0:
            return
        self.parts.append(html.escape(data, quote=False))

    def finish(self) -> str:
        while self._open_stack:
            self.parts.append(f"</{self._open_stack.pop()}>")
        return "".join(self.parts)


def sanitize_document_html(raw_html: str) -> str:
    """Sanitize Word document HTML with a strict allowlist (blocks XSS & external image beacons)."""
    if not raw_html:
        return ""
    san = _StrictHtmlSanitizer()
    san.feed(raw_html)
    san.close()
    return san.finish()


def resolve_tracked_changes_html(raw_html: str, track_mode: str = "accept") -> str:
    """Resolve `<ins class="doc-ins|tc-ins">` and `<del class="doc-del|tc-del">` for clean export.

    - `accept`: keep inserted text (unwrap `<ins>` / `.tc-ins`) and remove `<del>` blocks.
    - `reject`: remove inserted blocks (`<ins>` / `.tc-ins`) and keep deleted text (unwrap `<del>`).
    - `markup`: preserve both `<ins>` and `<del>` for redline export.
    """
    if not raw_html or track_mode == "markup":
        return raw_html or ""
    mode = "reject" if track_mode == "reject" else "accept"
    out = raw_html
    if mode == "accept":
        # Remove deleted spans completely
        out = re.sub(
            r"<del\b[^>]*>.*?</del>",
            "",
            out,
            flags=re.IGNORECASE | re.DOTALL,
        )
        # Unwrap <ins> and legacy <span class="tc-ins">
        out = re.sub(r"</?ins\b[^>]*>", "", out, flags=re.IGNORECASE)
        out = re.sub(
            r'<span\b[^>]*class="[^"]*\b(?:tc-ins|doc-ins)\b[^"]*"[^>]*>(.*?)</span>',
            r"\1",
            out,
            flags=re.IGNORECASE | re.DOTALL,
        )
    else:
        # Reject: remove inserted blocks, unwrap deleted blocks
        out = re.sub(
            r"<ins\b[^>]*>.*?</ins>",
            "",
            out,
            flags=re.IGNORECASE | re.DOTALL,
        )
        out = re.sub(
            r'<span\b[^>]*class="[^"]*\b(?:tc-ins|doc-ins)\b[^"]*"[^>]*>.*?</span>',
            "",
            out,
            flags=re.IGNORECASE | re.DOTALL,
        )
        out = re.sub(r"</?del\b[^>]*>", "", out, flags=re.IGNORECASE)
    return out


def html_to_plain_text(content_html: str) -> str:
    """Convert structured editor HTML into clean plain text preserving paragraph breaks."""
    if not content_html:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", content_html, flags=re.IGNORECASE)
    text = re.sub(r"</(?:p|div|h1|h2|h3|li|blockquote|tr|pre)>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</(?:td|th)>", " \t ", text, flags=re.IGNORECASE)
    text = _TAG_STRIP_RE.sub("", text)
    text = html.unescape(text)
    lines = [ln.rstrip() for ln in text.splitlines()]
    return "\n".join(lines).strip()


def count_words(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def safe_doc_filename(title: str, ext: str = "docx") -> str:
    base = _SAFE_FILENAME_RE.sub("", (title or "Untitled Document").strip()).strip(" .")
    if not base:
        base = "Untitled Document"
    return f"{base[:80]}.{ext}"


def _parse_hex_or_rgb(val: str) -> tuple[int, int, int] | None:
    mh = _HEX_COLOR_RE.search(val)
    if mh:
        h = mh.group(1)
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    mr = _RGB_COLOR_RE.search(val)
    if mr:
        return (
            max(0, min(255, int(mr.group(1)))),
            max(0, min(255, int(mr.group(2)))),
            max(0, min(255, int(mr.group(3)))),
        )
    return None


def _parse_css_color(style: str) -> tuple[int, int, int] | None:
    if not style:
        return None
    # Match `color:` (not `background-color:`)
    m_prop = re.search(r"(?:^|;)\s*color\s*:\s*([^;]+)", style, re.IGNORECASE)
    if not m_prop:
        return None
    return _parse_hex_or_rgb(m_prop.group(1).strip())


def _parse_css_align(style: str) -> str:
    if not style:
        return ""
    m = re.search(r"text-align\s*:\s*(left|center|right|justify)", style, re.IGNORECASE)
    return m.group(1).lower() if m else ""


def _parse_css_font_family(style: str) -> str | None:
    if not style:
        return None
    m = re.search(r"font-family\s*:\s*([^;]+)", style, re.IGNORECASE)
    if not m:
        return None
    primary = m.group(1).split(",")[0].strip(" '\"`")
    return primary or None


def _parse_css_font_size_pt(style: str) -> float | None:
    if not style:
        return None
    m = re.search(r"font-size\s*:\s*(\d+(?:\.\d+)?)\s*(pt|px)", style, re.IGNORECASE)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).lower()
    pt = val if unit == "pt" else round(val * 0.75, 1)
    return max(7.0, min(72.0, pt))


def _parse_css_bg_color(style: str) -> tuple[int, int, int] | None:
    if not style:
        return None
    m_prop = re.search(r"background(?:-color)?\s*:\s*([^;]+)", style, re.IGNORECASE)
    if not m_prop:
        return None
    val = m_prop.group(1).strip().lower()
    if "transparent" in val:
        return None
    return _parse_hex_or_rgb(val)


def _parse_img_width_pct(attr_map: dict[str, str]) -> int:
    dw = attr_map.get("data-w", "").strip().rstrip("%")
    if dw.isdigit():
        return max(15, min(100, int(dw)))
    style = attr_map.get("style", "")
    m = re.search(r"width\s*:\s*(\d+)%", style, re.IGNORECASE)
    if m:
        return max(15, min(100, int(m.group(1))))
    return 85


class _RichHtmlToBlocks(HTMLParser):
    """Parse rich Word HTML into structured blocks (paragraphs, headings, lists, checklists, tables, images, footnotes, hr)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict[str, Any]] = []
        self.footnotes: list[str] = []
        self.endnotes: list[str] = []
        self._block_kind: str = "p"
        self._block_align: str = ""
        self._block_meta: dict[str, Any] = {}
        self._figure_align: str = "center"
        self._figure_wrap: str = "inline"
        self._figure_x: float = 0.0
        self._figure_y: float = 0.0
        self._figure_z: int = 0
        self._runs: list[dict[str, Any]] = []
        self._list_stack: list[str] = []
        self._bold = 0
        self._italic = 0
        self._underline = 0
        self._strike = 0
        self._sub = 0
        self._sup = 0
        self._color_stack: list[tuple[int, int, int] | None] = []
        self._bg_stack: list[tuple[int, int, int] | None] = []
        self._font_stack: list[str | None] = []
        self._size_stack: list[float | None] = []
        self._span_flags_stack: list[tuple[bool, bool, bool, bool, bool]] = []
        self._rev_stack: list[dict[str, str]] = []

        # Table parsing state
        self._in_table = False
        self._table_repeat_header = False
        self._table_rows: list[list[tuple[str, bool]]] = []
        self._current_row: list[tuple[str, bool]] = []
        self._in_cell = False
        self._cell_is_header = False
        self._cell_text: list[str] = []
        self._section_break_depth = 0

    def _top_non_none(self, stack: list[Any]) -> Any:
        for item in reversed(stack):
            if item is not None:
                return item
        return None

    def _current_color(self) -> tuple[int, int, int] | None:
        return self._top_non_none(self._color_stack)

    def _flush_runs(self) -> None:
        if self._runs:
            blk: dict[str, Any] = {
                "kind": self._block_kind,
                "align": self._block_align,
                "runs": list(self._runs),
            }
            if self._block_meta:
                blk.update(self._block_meta)
            self.blocks.append(blk)
            self._runs.clear()
            self._block_align = ""
            self._block_meta = {}

    def _capture_para_meta(self, attr_map: dict[str, str]) -> dict[str, Any]:
        meta: dict[str, Any] = {}
        for k, attr in (
            ("p_left", "data-p-left"),
            ("p_first", "data-p-first"),
            ("p_hang", "data-p-hang"),
            ("p_right", "data-p-right"),
        ):
            raw_v = attr_map.get(attr, "").strip()
            if raw_v:
                try:
                    meta[k] = round(max(0.0, min(3.5, float(raw_v))), 2)
                except ValueError:
                    pass
        ptabs = attr_map.get("data-p-tabs", "").strip().lower()
        if ptabs and _PTABS_ATTR_RE.match(ptabs):
            parsed_tabs: list[dict[str, Any]] = []
            for tok in ptabs.split(","):
                if ":" in tok:
                    ps, al = tok.split(":", 1)
                    try:
                        parsed_tabs.append({"pos_in": round(max(0.1, min(12.0, float(ps))), 2), "align": al})
                    except ValueError:
                        pass
            if parsed_tabs:
                meta["p_tabs"] = parsed_tabs
        if attr_map.get("data-keep-next", "").strip().lower() == "true":
            meta["keep_with_next"] = True
        if attr_map.get("data-keep-lines", "").strip().lower() == "true":
            meta["keep_together"] = True
        if attr_map.get("data-widow-ctrl", "").strip().lower() == "true":
            meta["widow_control"] = True
        return meta

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        style = attr_map.get("style", "")
        cls = attr_map.get("class", "")

        if t == "table":
            self._flush_runs()
            self._in_table = True
            self._table_repeat_header = attr_map.get("data-repeat-header", "").strip().lower() == "true"
            self._table_rows = []
            return
        if self._in_table:
            if t == "thead":
                self._table_repeat_header = True
            elif t == "tr":
                self._current_row = []
            elif t in ("th", "td"):
                self._in_cell = True
                self._cell_is_header = t == "th"
                self._cell_text = []
            return

        if t == "figure":
            self._flush_runs()
            wr = attr_map.get("data-wrap", "").strip().lower()
            valid_wraps = ("inline", "square", "square_left", "square_right", "tight", "through", "top_bottom", "behind", "in_front")
            self._figure_wrap = wr if wr in valid_wraps else "inline"
            if self._figure_wrap == "square_left":
                self._figure_align = "left"
            elif self._figure_wrap == "square_right":
                self._figure_align = "right"
            else:
                self._figure_align = _parse_css_align(style) or attr_map.get("data-align", "center") or "center"
            try:
                self._figure_x = max(-2000.0, min(2000.0, float(attr_map.get("data-x", "0") or 0)))
            except ValueError:
                self._figure_x = 0.0
            try:
                self._figure_y = max(-2000.0, min(2000.0, float(attr_map.get("data-y", "0") or 0)))
            except ValueError:
                self._figure_y = 0.0
            try:
                self._figure_z = max(-10, min(100, int(attr_map.get("data-z", "0") or 0)))
            except ValueError:
                self._figure_z = 0
        elif t == "figcaption":
            self._flush_runs()
            self._block_kind = "p"
            self._block_align = self._figure_align
            self._italic += 1
        elif t in ("h1", "h2", "h3", "blockquote", "pre"):
            self._flush_runs()
            self._block_kind = t
            self._block_align = _parse_css_align(style)
            self._block_meta = self._capture_para_meta(attr_map)
        elif t in ("p", "div"):
            self._flush_runs()
            cls_tokens = cls.split()
            if t == "div" and ("doc-section-break" in cls_tokens or attr_map.get("data-section-id")):
                self._section_break_depth += 1
                bt = attr_map.get("data-break-type", "next_page").strip().lower()
                self.blocks.append(
                    {
                        "kind": "section_break",
                        "section_id": attr_map.get("data-section-id", "").strip(),
                        "break_type": "continuous" if bt == "continuous" else "next_page",
                    }
                )
                return
            if t == "div" and "doc-equation" in cls_tokens:
                self._block_kind = "equation"
                self._block_align = "center"
                self._block_meta = {}
                return
            self._block_kind = "p"
            self._block_align = _parse_css_align(style) or attr_map.get("align", "").lower()
            self._block_meta = self._capture_para_meta(attr_map)
        elif t == "hr":
            self._flush_runs()
            if attr_map.get("data-page-break", "").lower() == "true" or "juno-page-break" in cls:
                self.blocks.append({"kind": "page_break"})
            else:
                self.blocks.append({"kind": "hr"})
        elif t == "img":
            self._flush_runs()
            src = attr_map.get("src", "").strip()
            alt = attr_map.get("alt", "").strip()
            crop_str = attr_map.get("data-crop", "").strip()
            try:
                w_px = max(24, min(2400, int(attr_map.get("data-w-px", "0") or 0))) if attr_map.get("data-w-px") else 0
            except ValueError:
                w_px = 0
            try:
                h_px = max(24, min(2400, int(attr_map.get("data-h-px", "0") or 0))) if attr_map.get("data-h-px") else 0
            except ValueError:
                h_px = 0
            try:
                rot_deg = max(-360, min(360, int(round(float(attr_map.get("data-rot", "0") or 0)))))
            except ValueError:
                rot_deg = 0
            if src:
                self.blocks.append(
                    {
                        "kind": "img",
                        "src": src,
                        "alt": alt,
                        "width_pct": _parse_img_width_pct(attr_map),
                        "width_px": w_px,
                        "height_px": h_px,
                        "rotation": rot_deg,
                        "align": self._figure_align,
                        "wrap": self._figure_wrap,
                        "x_px": self._figure_x,
                        "y_px": self._figure_y,
                        "z_idx": self._figure_z,
                        "crop": crop_str if _CROP_ATTR_RE.match(crop_str) else "",
                    }
                )
        elif t == "input" and attr_map.get("type", "").lower() == "checkbox":
            checked = "checked" in attr_map
            self._runs.append(
                {
                    "text": "☑ " if checked else "☐ ",
                    "bold": False,
                    "italic": False,
                    "underline": False,
                    "strike": False,
                    "sub": False,
                    "sup": False,
                    "color": None,
                    "bg_color": None,
                    "font_family": None,
                    "font_size_pt": None,
                }
            )
        elif t in ("ul", "ol"):
            self._flush_runs()
            self._list_stack.append("checklist" if "doc-checklist" in cls else t)
        elif t == "li":
            self._flush_runs()
            top = self._list_stack[-1] if self._list_stack else "ul"
            self._block_kind = "p" if top == "checklist" else ("ol_li" if top == "ol" else "ul_li")
            self._block_meta = self._capture_para_meta(attr_map)
        elif t in ("strong", "b"):
            self._bold += 1
        elif t in ("em", "i"):
            self._italic += 1
        elif t == "u":
            self._underline += 1
        elif t == "ins":
            self._underline += 1
            self._color_stack.append((5, 150, 105))  # Emerald green for redline insertions
            self._rev_stack.append(
                {
                    "kind": "ins",
                    "author": attr_map.get("data-author", "").replace("\x00", "").strip()[:80],
                    "date": attr_map.get("data-ts", "").replace("\x00", "").strip()[:40],
                }
            )
        elif t in ("s", "del", "strike"):
            self._strike += 1
            if t == "del":
                self._color_stack.append((220, 38, 38))  # Red for redline deletions
                self._rev_stack.append(
                    {
                        "kind": "del",
                        "author": attr_map.get("data-author", "").replace("\x00", "").strip()[:80],
                        "date": attr_map.get("data-ts", "").replace("\x00", "").strip()[:40],
                    }
                )
        elif t == "sub":
            self._sub += 1
        elif t == "sup":
            self._sup += 1
            fn_note = attr_map.get("data-fn", "").strip()
            if fn_note:
                if "doc-en" in cls:
                    self.endnotes.append(fn_note)
                else:
                    self.footnotes.append(fn_note)
        elif t in ("span", "font"):
            if t == "span" and "doc-tab" in cls.split():
                self._runs.append(
                    {
                        "text": "\t",
                        "bold": False,
                        "italic": False,
                        "underline": False,
                        "strike": False,
                        "sub": False,
                        "sup": False,
                        "color": None,
                        "bg_color": None,
                        "font_family": None,
                        "font_size_pt": None,
                    }
                )
                self._color_stack.append(None)
                self._bg_stack.append(None)
                self._font_stack.append(None)
                self._size_stack.append(None)
                self._span_flags_stack.append((False, False, False, False, False))
                return
            col = _parse_css_color(style)
            if col is None and t == "font" and attr_map.get("color"):
                col = _parse_hex_or_rgb(attr_map["color"])
            self._color_stack.append(col)
            self._bg_stack.append(_parse_css_bg_color(style))
            face = attr_map.get("face", "").split(",")[0].strip(" '\"`") if t == "font" else ""
            self._font_stack.append(_parse_css_font_family(style) or (face or None))
            self._size_stack.append(_parse_css_font_size_pt(style))
            s_low = style.lower()
            add_b = bool(re.search(r"font-weight\s*:\s*(?:bold|[6-9]00)", s_low))
            add_i = bool(re.search(r"font-style\s*:\s*italic", s_low))
            add_u = bool(re.search(r"text-decoration[^;]*underline", s_low))
            add_s = bool(re.search(r"text-decoration[^;]*line-through", s_low))
            cls_tokens = set(cls.split())
            pushed_rev = False
            if "doc-ins" in cls_tokens or "tc-ins" in cls_tokens:
                self._rev_stack.append(
                    {
                        "kind": "ins",
                        "author": attr_map.get("data-author", "").replace("\x00", "").strip()[:80],
                        "date": attr_map.get("data-ts", "").replace("\x00", "").strip()[:40],
                    }
                )
                pushed_rev = True
            elif "doc-del" in cls_tokens or "tc-del" in cls_tokens:
                self._rev_stack.append(
                    {
                        "kind": "del",
                        "author": attr_map.get("data-author", "").replace("\x00", "").strip()[:80],
                        "date": attr_map.get("data-ts", "").replace("\x00", "").strip()[:40],
                    }
                )
                pushed_rev = True
            if add_b:
                self._bold += 1
            if add_i:
                self._italic += 1
            if add_u:
                self._underline += 1
            if add_s:
                self._strike += 1
            self._span_flags_stack.append((add_b, add_i, add_u, add_s, pushed_rev))
        elif t == "br":
            self._runs.append(
                {
                    "text": "\n",
                    "bold": False,
                    "italic": False,
                    "underline": False,
                    "strike": False,
                    "sub": False,
                    "sup": False,
                    "color": None,
                    "bg_color": None,
                    "font_family": None,
                    "font_size_pt": None,
                }
            )

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "table" and self._in_table:
            if self._table_rows:
                self.blocks.append(
                    {
                        "kind": "table",
                        "rows": self._table_rows,
                        "repeat_header": self._table_repeat_header,
                    }
                )
            self._in_table = False
            self._table_repeat_header = False
            self._table_rows = []
            return
        if self._in_table:
            if t in ("th", "td") and self._in_cell:
                self._current_row.append(("".join(self._cell_text).strip(), self._cell_is_header))
                self._in_cell = False
                self._cell_text = []
            elif t == "tr" and self._current_row:
                self._table_rows.append(self._current_row)
                self._current_row = []
            return

        if t == "figure":
            self._flush_runs()
            self._figure_align = "center"
            self._figure_wrap = "top_bottom"
        elif t == "figcaption":
            self._flush_runs()
            self._italic = max(0, self._italic - 1)
            self._block_kind = "p"
        elif t in ("h1", "h2", "h3", "p", "div", "li", "blockquote", "pre"):
            if t == "div" and self._section_break_depth > 0:
                self._section_break_depth -= 1
                return
            self._flush_runs()
            self._block_kind = "p"
        elif t in ("ul", "ol"):
            self._flush_runs()
            if self._list_stack:
                self._list_stack.pop()
            self._block_kind = "p"
        elif t in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
        elif t in ("em", "i"):
            self._italic = max(0, self._italic - 1)
        elif t == "u":
            self._underline = max(0, self._underline - 1)
        elif t == "ins":
            self._underline = max(0, self._underline - 1)
            if self._color_stack:
                self._color_stack.pop()
            if self._rev_stack:
                self._rev_stack.pop()
        elif t in ("s", "del", "strike"):
            self._strike = max(0, self._strike - 1)
            if t == "del":
                if self._color_stack:
                    self._color_stack.pop()
                if self._rev_stack:
                    self._rev_stack.pop()
        elif t == "sub":
            self._sub = max(0, self._sub - 1)
        elif t == "sup":
            self._sup = max(0, self._sup - 1)
        elif t in ("span", "font"):
            if self._color_stack:
                self._color_stack.pop()
            if self._bg_stack:
                self._bg_stack.pop()
            if self._font_stack:
                self._font_stack.pop()
            if self._size_stack:
                self._size_stack.pop()
            if self._span_flags_stack:
                add_b, add_i, add_u, add_s, popped_rev = self._span_flags_stack.pop()
                if add_b:
                    self._bold = max(0, self._bold - 1)
                if add_i:
                    self._italic = max(0, self._italic - 1)
                if add_u:
                    self._underline = max(0, self._underline - 1)
                if add_s:
                    self._strike = max(0, self._strike - 1)
                if popped_rev and self._rev_stack:
                    self._rev_stack.pop()

    def handle_data(self, data: str) -> None:
        if not data or self._section_break_depth > 0:
            return
        if self._in_table:
            if self._in_cell:
                self._cell_text.append(data)
            return
        if not self._runs and not data.strip():
            return
        self._runs.append(
            {
                "text": data,
                "bold": self._bold > 0,
                "italic": self._italic > 0,
                "underline": self._underline > 0,
                "strike": self._strike > 0,
                "sub": self._sub > 0,
                "sup": self._sup > 0,
                "color": self._current_color(),
                "bg_color": self._top_non_none(self._bg_stack),
                "font_family": self._top_non_none(self._font_stack),
                "font_size_pt": self._top_non_none(self._size_stack),
                "revision": dict(self._rev_stack[-1]) if self._rev_stack else None,
            }
        )


def _markdown_to_html(md_text: str) -> str:
    """Pure-Python deterministic Markdown -> HTML importer for `.md` files."""
    parts: list[str] = []
    in_ul = False
    for raw_line in (md_text or "").splitlines():
        line = raw_line.strip()
        if not line:
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            continue
        if line.startswith("### "):
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            parts.append(f"<h3>{html.escape(line[4:])}</h3>")
        elif line.startswith("## "):
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            parts.append(f"<h2>{html.escape(line[3:])}</h2>")
        elif line.startswith("# "):
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            parts.append(f"<h1>{html.escape(line[2:])}</h1>")
        elif line.startswith("> "):
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            parts.append(f"<blockquote>{html.escape(line[2:])}</blockquote>")
        elif line.startswith(("- ", "* ")):
            if not in_ul:
                parts.append("<ul>")
                in_ul = True
            parts.append(f"<li>{html.escape(line[2:])}</li>")
        elif line == "---":
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            parts.append("<hr>")
        else:
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            esc = html.escape(line)
            esc = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", esc)
            esc = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc)
            parts.append(f"<p>{esc}</p>")
    if in_ul:
        parts.append("</ul>")
    return "\n".join(parts)


def _blocks_to_markdown(blocks: list[dict[str, Any]], footnotes: list[str] | None = None) -> str:
    """Convert parsed HTML blocks cleanly to GitHub-Flavored Markdown."""
    lines: list[str] = []
    ol_idx = 1
    for blk in blocks:
        kind = blk["kind"]
        if kind != "ol_li":
            ol_idx = 1
        if kind == "page_break":
            lines.extend(["---", "<!-- pagebreak -->", ""])
            continue
        if kind == "hr":
            lines.append("---")
            lines.append("")
            continue
        if kind == "img":
            lines.append(f"![{blk.get('alt', 'Image')}]({blk.get('src', '')})")
            lines.append("")
            continue
        if kind == "table":
            rows = blk.get("rows", [])
            if rows:
                ncols = max(len(r) for r in rows)
                for r_i, row in enumerate(rows):
                    cells = [row[c][0] if c < len(row) else "" for c in range(ncols)]
                    lines.append("| " + " | ".join(cells) + " |")
                    if r_i == 0:
                        lines.append("| " + " | ".join("---" for _ in range(ncols)) + " |")
                lines.append("")
            continue

        run_bits: list[str] = []
        for r in blk.get("runs", []):
            txt = r["text"]
            if r.get("bold"):
                txt = f"**{txt}**"
            if r.get("italic"):
                txt = f"*{txt}*"
            if r.get("strike"):
                txt = f"~~{txt}~~"
            run_bits.append(txt)
        body = "".join(run_bits).strip()
        if not body:
            continue
        if kind == "h1":
            lines.extend([f"# {body}", ""])
        elif kind == "h2":
            lines.extend([f"## {body}", ""])
        elif kind == "h3":
            lines.extend([f"### {body}", ""])
        elif kind == "blockquote":
            lines.extend([f"> {body}", ""])
        elif kind == "ul_li":
            lines.append(f"- {body}")
        elif kind == "ol_li":
            lines.append(f"{ol_idx}. {body}")
            ol_idx += 1
        else:
            lines.extend([body, ""])
    if footnotes:
        lines.extend(["---", ""])
        for idx, fn in enumerate(footnotes, start=1):
            lines.append(f"[^{idx}]: {fn}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _row_to_doc(row: Any) -> dict[str, Any]:
    d = dict(row)
    try:
        ignored = json.loads(d.pop("ignored_rules_json", "[]"))
        if not isinstance(ignored, list):
            ignored = []
    except Exception:
        ignored = []
    d["ignored_rules"] = [str(x) for x in ignored]
    try:
        comments = json.loads(d.pop("comments_json", "[]"))
        if not isinstance(comments, list):
            comments = []
    except Exception:
        comments = []
    d["comments"] = comments
    d["word_goal"] = int(d.get("word_goal") or 0)
    try:
        cm_raw = json.loads(d.pop("custom_margins_json", "{}"))
    except Exception:
        cm_raw = {}
    d["custom_margins"] = _normalize_custom_margins(cm_raw)
    try:
        ind_raw = json.loads(d.pop("indents_json", "{}"))
    except Exception:
        ind_raw = {}
    d["indents"] = _normalize_indents(ind_raw)
    try:
        sb_raw = json.loads(d.pop("storyboard_json", "{}"))
    except Exception:
        sb_raw = {}
    d["storyboard"] = _normalize_storyboard(sb_raw)
    try:
        hf_raw = json.loads(d.pop("header_footer_json", "{}"))
    except Exception:
        hf_raw = {}
    d["header_footer"] = _normalize_header_footer(
        hf_raw,
        fallback_header=str(d.get("header_text") or ""),
        fallback_footer=str(d.get("footer_text") or ""),
    )
    d["watermark_text"] = str(d["header_footer"].get("watermark_text") or "")
    try:
        sec_raw = json.loads(d.pop("sections_json", "[]"))
    except Exception:
        sec_raw = []
    d["sections"] = _normalize_sections(
        sec_raw,
        fallback_orientation=str(d.get("orientation") or "portrait"),
        fallback_hf=d["header_footer"],
    )
    try:
        st_raw = json.loads(d.pop("styles_json", "{}"))
    except Exception:
        st_raw = {}
    d["styles"] = _normalize_style_set(st_raw)
    return d


class DocumentsService:
    """SQLite-backed Word Pro document store, version checkpoints, media & `.docx`/`.md`/`.html` I/O."""

    def __init__(
        self,
        db: JunoDatabase,
        *,
        gallery_dir: str | Path = DEFAULT_GALLERY_DIR,
        media_dir: str | Path = DEFAULT_MEDIA_DIR,
    ) -> None:
        self.db = db
        self.gallery_dir = Path(gallery_dir)
        self.media_dir = Path(media_dir)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.transaction() as conn:
            conn.executescript(DOCUMENTS_SCHEMA_SQL)
            existing_cols = {
                str(r["name"]) for r in conn.execute("PRAGMA table_info(documents);").fetchall()
            }
            additions = (
                ("page_size", "TEXT NOT NULL DEFAULT 'a4'"),
                ("margins", "TEXT NOT NULL DEFAULT 'normal'"),
                ("orientation", "TEXT NOT NULL DEFAULT 'portrait'"),
                ("paper_style", "TEXT NOT NULL DEFAULT 'print_white'"),
                ("header_text", "TEXT NOT NULL DEFAULT ''"),
                ("footer_text", "TEXT NOT NULL DEFAULT ''"),
                ("line_spacing", "TEXT NOT NULL DEFAULT '1.5'"),
                ("comments_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("word_goal", "INTEGER NOT NULL DEFAULT 0"),
                ("custom_margins_json", "TEXT NOT NULL DEFAULT '{}'"),
                ("indents_json", "TEXT NOT NULL DEFAULT '{}'"),
                ("storyboard_json", "TEXT NOT NULL DEFAULT '{}'"),
                ("header_footer_json", "TEXT NOT NULL DEFAULT '{}'"),
                ("sections_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("styles_json", "TEXT NOT NULL DEFAULT '{}'"),
            )
            for col_name, col_def in additions:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE documents ADD COLUMN {col_name} {col_def};")
            ver_cols = {
                str(r["name"]) for r in conn.execute("PRAGMA table_info(document_versions);").fetchall()
            }
            if "title" not in ver_cols:
                conn.execute("ALTER TABLE document_versions ADD COLUMN title TEXT NOT NULL DEFAULT '';")

    def get_templates(self) -> list[dict[str, str]]:
        return list(DOCUMENT_TEMPLATES)

    # ------------------------------------------------------------------
    # File-Backed Document Media (`media/`)
    # ------------------------------------------------------------------
    def save_media_bytes(self, raw_bytes: bytes, filename: str) -> dict[str, Any]:
        if not raw_bytes:
            raise ValueError("Uploaded image is empty.")
        if len(raw_bytes) > MAX_MEDIA_BYTES:
            raise ValueError("Image exceeds 15 MB limit.")
        ext = Path(filename or "").suffix.lower()
        if ext not in ALLOWED_MEDIA_EXTS:
            raise ValueError(f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_MEDIA_EXTS)}")
        try:
            with Image.open(io.BytesIO(raw_bytes)) as im:
                im.verify()
            with Image.open(io.BytesIO(raw_bytes)) as im2:
                width, height = im2.size
        except Exception as exc:
            raise ValueError(f"Invalid image file: {exc}") from exc

        new_name = f"media_{uuid.uuid4().hex[:12]}{ext}"
        dest = (self.media_dir / new_name).resolve()
        if self.media_dir.resolve() not in dest.parents:
            raise ValueError("Invalid media path.")
        dest.write_bytes(raw_bytes)
        return {
            "filename": new_name,
            "url": f"/media/{new_name}",
            "width": int(width),
            "height": int(height),
            "bytes": len(raw_bytes),
        }

    # ------------------------------------------------------------------
    # Document CRUD & Version History Snapshots
    # ------------------------------------------------------------------
    def list_documents(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY updated_at DESC, id DESC"
            ).fetchall()
            return [_row_to_doc(r) for r in rows]

    def get_document(self, doc_id: int) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
            return _row_to_doc(row) if row is not None else None

    def create_document(
        self,
        *,
        title: str = "Untitled Document",
        content_html: str = "",
        plain_text: str | None = None,
        dialect: str = "en-US",
        ignored_rules: list[str] | None = None,
        page_size: str = "a4",
        margins: str = "normal",
        orientation: str = "portrait",
        paper_style: str = "print_white",
        header_text: str = "",
        footer_text: str = "",
        line_spacing: str = "1.5",
        comments: list[dict[str, Any]] | None = None,
        word_goal: int = 0,
        custom_margins: dict[str, Any] | None = None,
        indents: dict[str, Any] | None = None,
        storyboard: dict[str, Any] | None = None,
        header_footer: dict[str, Any] | None = None,
        sections: list[dict[str, Any]] | None = None,
        styles: dict[str, Any] | None = None,
        watermark_text: str | None = None,
    ) -> dict[str, Any]:
        resolved_dialect = dialect if dialect in ("en-US", "en-GB") else "en-US"
        resolved_title = (title or "Untitled Document").strip() or "Untitled Document"
        sanitized_html = sanitize_document_html(content_html)
        resolved_plain = plain_text if plain_text is not None else html_to_plain_text(sanitized_html)
        if not sanitized_html and resolved_plain:
            sanitized_html = "".join(
                f"<p>{html.escape(line)}</p>" for line in resolved_plain.splitlines() if line.strip()
            )
        content_html = sanitized_html
        wc = count_words(resolved_plain)
        ignored_json = json.dumps(list(ignored_rules or []))
        comments_json = json.dumps(list(comments or []), ensure_ascii=False)
        custom_margins_json = json.dumps(_normalize_custom_margins(custom_margins))
        indents_json = json.dumps(_normalize_indents(indents))
        storyboard_json = json.dumps(_normalize_storyboard(storyboard), ensure_ascii=False)
        hf_seed = dict(header_footer) if isinstance(header_footer, dict) else {}
        if watermark_text is not None:
            hf_seed["watermark_text"] = watermark_text
        hf_norm = _normalize_header_footer(
            hf_seed if hf_seed else None,
            fallback_header=header_text,
            fallback_footer=footer_text,
        )
        sections_norm = _normalize_sections(
            sections,
            fallback_orientation=orientation if orientation in ("portrait", "landscape") else "portrait",
            fallback_hf=hf_norm,
        )
        effective_hdr = header_text if header_text else (
            _hf_slot_to_plain(hf_norm["header_left"])
            or _hf_slot_to_plain(hf_norm["header_center"])
            or _hf_slot_to_plain(hf_norm["header_right"])
        )
        effective_ftr = footer_text if footer_text else (
            _hf_slot_to_plain(hf_norm["footer_left"])
            or _hf_slot_to_plain(hf_norm["footer_center"])
            or _hf_slot_to_plain(hf_norm["footer_right"])
        )
        hf_json = json.dumps(hf_norm, ensure_ascii=False)
        sections_json = json.dumps(sections_norm, ensure_ascii=False)
        styles_json = json.dumps(_normalize_style_set(styles), ensure_ascii=False)
        now = utc_now_iso()

        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO documents (
                    title, content_html, plain_text, dialect, ignored_rules_json, word_count,
                    page_size, margins, orientation, paper_style, header_text, footer_text,
                    line_spacing, comments_json, word_goal, custom_margins_json, indents_json,
                    storyboard_json, header_footer_json, sections_json, styles_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_title,
                    content_html,
                    resolved_plain,
                    resolved_dialect,
                    ignored_json,
                    wc,
                    page_size if page_size in VALID_PAGE_SIZES else "a4",
                    margins if margins in VALID_MARGINS else "normal",
                    orientation if orientation in ("portrait", "landscape") else "portrait",
                    paper_style if paper_style in ("print_white", "sepia", "dark") else "print_white",
                    effective_hdr,
                    effective_ftr,
                    line_spacing if line_spacing in ("1.15", "1.5", "2.0") else "1.5",
                    comments_json,
                    max(0, int(word_goal or 0)),
                    custom_margins_json,
                    indents_json,
                    storyboard_json,
                    hf_json,
                    sections_json,
                    styles_json,
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _row_to_doc(row)

    def update_document(
        self,
        doc_id: int,
        *,
        title: str | None = None,
        content_html: str | None = None,
        plain_text: str | None = None,
        dialect: str | None = None,
        ignored_rules: list[str] | None = None,
        page_size: str | None = None,
        margins: str | None = None,
        orientation: str | None = None,
        paper_style: str | None = None,
        header_text: str | None = None,
        footer_text: str | None = None,
        line_spacing: str | None = None,
        comments: list[dict[str, Any]] | None = None,
        word_goal: int | None = None,
        custom_margins: dict[str, Any] | None = None,
        indents: dict[str, Any] | None = None,
        storyboard: dict[str, Any] | None = None,
        header_footer: dict[str, Any] | None = None,
        sections: list[dict[str, Any]] | None = None,
        styles: dict[str, Any] | None = None,
        watermark_text: str | None = None,
    ) -> dict[str, Any] | None:
        current = self.get_document(doc_id)
        if current is None:
            return None

        next_title = (title.strip() or "Untitled Document") if title is not None else current["title"]
        next_html = sanitize_document_html(content_html) if content_html is not None else current["content_html"]
        if plain_text is not None:
            next_plain = plain_text
        elif content_html is not None:
            next_plain = html_to_plain_text(next_html)
        else:
            next_plain = current["plain_text"]

        next_dialect = dialect if dialect in ("en-US", "en-GB") else current["dialect"]
        next_ignored = ignored_rules if ignored_rules is not None else current["ignored_rules"]
        next_ps = page_size if page_size in VALID_PAGE_SIZES else current.get("page_size", "a4")
        next_mg = margins if margins in VALID_MARGINS else current.get("margins", "normal")
        next_or = orientation if orientation in ("portrait", "landscape") else current.get("orientation", "portrait")
        next_style = paper_style if paper_style in ("print_white", "sepia", "dark") else current.get("paper_style", "print_white")
        if header_footer is not None:
            hf_in = dict(header_footer)
            if watermark_text is not None:
                hf_in["watermark_text"] = watermark_text
            elif "watermark_text" not in hf_in:
                hf_in["watermark_text"] = (current.get("header_footer") or {}).get("watermark_text", "")
            next_hf = _normalize_header_footer(hf_in)
            next_hdr = (
                header_text
                if header_text is not None
                else (
                    _hf_slot_to_plain(next_hf["header_left"])
                    or _hf_slot_to_plain(next_hf["header_center"])
                    or _hf_slot_to_plain(next_hf["header_right"])
                )
            )
            next_ftr = (
                footer_text
                if footer_text is not None
                else (
                    _hf_slot_to_plain(next_hf["footer_left"])
                    or _hf_slot_to_plain(next_hf["footer_center"])
                    or _hf_slot_to_plain(next_hf["footer_right"])
                )
            )
        else:
            next_hdr = header_text if header_text is not None else current.get("header_text", "")
            next_ftr = footer_text if footer_text is not None else current.get("footer_text", "")
            next_hf = dict(current.get("header_footer") or _normalize_header_footer({}))
            if header_text is not None:
                next_hf["header_left"] = next_hdr
            if footer_text is not None:
                next_hf["footer_left"] = next_ftr
            if watermark_text is not None:
                next_hf["watermark_text"] = watermark_text
            next_hf = _normalize_header_footer(next_hf)
        next_sections = (
            _normalize_sections(sections, fallback_orientation=next_or, fallback_hf=next_hf)
            if sections is not None
            else current.get("sections", [])
        )
        next_styles = (
            _normalize_style_set(styles)
            if styles is not None
            else current.get("styles", {})
        )
        next_ls = line_spacing if line_spacing in ("1.15", "1.5", "2.0") else current.get("line_spacing", "1.5")
        next_comments = comments if comments is not None else current.get("comments", [])
        next_goal = max(0, int(word_goal)) if word_goal is not None else int(current.get("word_goal", 0))
        next_cm = _normalize_custom_margins(custom_margins) if custom_margins is not None else current.get("custom_margins", dict(DEFAULT_CUSTOM_MARGINS))
        next_ind = _normalize_indents(indents) if indents is not None else current.get("indents", dict(DEFAULT_INDENTS))
        next_sb = _normalize_storyboard(storyboard) if storyboard is not None else current.get("storyboard", {"scenes": []})
        prev_media = _extract_media_filenames_from_doc(
            str(current.get("content_html") or ""),
            current.get("storyboard"),
            current.get("header_footer"),
            current.get("sections"),
        )
        next_media = _extract_media_filenames_from_doc(next_html, next_sb, next_hf, next_sections)
        removed_media = prev_media - next_media
        wc = count_words(next_plain)
        now = utc_now_iso()

        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE documents
                SET title = ?, content_html = ?, plain_text = ?, dialect = ?,
                    ignored_rules_json = ?, word_count = ?, page_size = ?, margins = ?,
                    orientation = ?, paper_style = ?, header_text = ?, footer_text = ?,
                    line_spacing = ?, comments_json = ?, word_goal = ?,
                    custom_margins_json = ?, indents_json = ?, storyboard_json = ?,
                    header_footer_json = ?, sections_json = ?, styles_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    next_title,
                    next_html,
                    next_plain,
                    next_dialect,
                    json.dumps(list(next_ignored)),
                    wc,
                    next_ps,
                    next_mg,
                    next_or,
                    next_style,
                    next_hdr,
                    next_ftr,
                    next_ls,
                    json.dumps(list(next_comments), ensure_ascii=False),
                    next_goal,
                    json.dumps(next_cm),
                    json.dumps(next_ind),
                    json.dumps(next_sb, ensure_ascii=False),
                    json.dumps(next_hf, ensure_ascii=False),
                    json.dumps(next_sections, ensure_ascii=False),
                    json.dumps(next_styles, ensure_ascii=False),
                    now,
                    doc_id,
                ),
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
            updated_doc = _row_to_doc(row)
        if removed_media:
            self._cleanup_unreferenced_media(removed_media)
        return updated_doc

    def get_storyboard(self, doc_id: int) -> dict[str, Any] | None:
        doc = self.get_document(doc_id)
        if doc is None:
            return None
        return doc.get("storyboard") or _normalize_storyboard({})

    def update_storyboard(self, doc_id: int, storyboard: dict[str, Any]) -> dict[str, Any] | None:
        updated = self.update_document(doc_id, storyboard=storyboard)
        if updated is None:
            return None
        return updated.get("storyboard") or _normalize_storyboard({})

    def send_to_flashcards(
        self,
        *,
        front: str,
        back: str,
        tags: str = "",
        deck_name: str = "Word & Dictionary",
    ) -> dict[str, Any]:
        """Persist a 1-click flashcard directly into SQLite `study_decks`/`study_cards` for Phase 8 Juno Study."""
        clean_front = (front or "").strip()
        clean_back = (back or "").strip()
        if not clean_front or not clean_back:
            raise ValueError("Both front and back are required to create a flashcard.")
        dname = (deck_name or "Word & Dictionary").strip() or "Word & Dictionary"
        now = utc_now_iso()
        with self.db.transaction() as conn:
            deck_row = conn.execute("SELECT id FROM study_decks WHERE name = ?", (dname,)).fetchone()
            if deck_row is None:
                cur_d = conn.execute(
                    "INSERT INTO study_decks (name, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (dname, "Cards sent from Juno Word, Dictionary, and Translator.", now, now),
                )
                deck_id = int(cur_d.lastrowid)
            else:
                deck_id = int(deck_row["id"])
            cur_c = conn.execute(
                """
                INSERT INTO study_cards (
                    deck_id, front, back, cloze_text, tags, image_filename,
                    ease_factor, interval_days, repetitions, next_review_at, created_at, updated_at
                ) VALUES (?, ?, ?, '', ?, '', 2.5, 0, 0, ?, ?, ?)
                """,
                (deck_id, clean_front, clean_back, (tags or "").strip(), now, now, now),
            )
            card_row = conn.execute("SELECT * FROM study_cards WHERE id = ?", (cur_c.lastrowid,)).fetchone()
            return {"card": dict(card_row), "deck_name": dname}

    def _cleanup_unreferenced_media(self, candidate_filenames: set[str]) -> int:
        """Delete orphaned `media/` files no longer referenced by any remaining document, version, or deck."""
        clean_candidates = {
            c for c in (_sanitize_storyboard_image_filename(n) for n in candidate_filenames) if c
        }
        if not clean_candidates:
            return 0
        referenced: set[str] = set()
        with self.db.transaction() as conn:
            for r in conn.execute("SELECT content_html, storyboard_json, header_footer_json, sections_json FROM documents").fetchall():
                c_html = str(r["content_html"] or "")
                try:
                    sb_obj = json.loads(str(r["storyboard_json"] or "{}"))
                except Exception:
                    sb_obj = {}
                try:
                    hf_obj = json.loads(str(r["header_footer_json"] or "{}"))
                except Exception:
                    hf_obj = {}
                try:
                    sec_obj = json.loads(str(r["sections_json"] or "[]"))
                except Exception:
                    sec_obj = []
                referenced.update(_extract_media_filenames_from_doc(c_html, sb_obj, hf_obj, sec_obj))
            for r in conn.execute("SELECT content_html FROM document_versions").fetchall():
                referenced.update(_extract_media_filenames_from_doc(str(r["content_html"] or ""), {}))
            # Also protect any media images referenced by Juno Slides decks
            has_decks = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='decks'"
            ).fetchone()
            if has_decks is not None:
                for r in conn.execute("SELECT slides_json FROM decks").fetchall():
                    raw_s = str(r["slides_json"] or "")
                    for cand in clean_candidates:
                        if cand in raw_s:
                            referenced.add(cand)

        removed = 0
        media_root = self.media_dir.resolve()
        for fname in clean_candidates - referenced:
            try:
                target = (media_root / fname).resolve()
                if media_root in target.parents and target.is_file():
                    target.unlink(missing_ok=True)
                    removed += 1
            except OSError:
                pass
        return removed

    def delete_document(self, doc_id: int) -> bool:
        existing = self.get_document(doc_id)
        candidates = (
            _extract_media_filenames_from_doc(
                str(existing.get("content_html") or ""),
                existing.get("storyboard"),
                existing.get("header_footer"),
                existing.get("sections"),
            )
            if existing is not None
            else set()
        )
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            deleted = cur.rowcount > 0
        if deleted and candidates:
            self._cleanup_unreferenced_media(candidates)
        return deleted

    def list_versions(self, doc_id: int) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM document_versions WHERE document_id = ? ORDER BY id DESC LIMIT 30",
                (doc_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_version(self, doc_id: int, label: str = "Checkpoint") -> dict[str, Any]:
        doc = self.get_document(doc_id)
        if doc is None:
            raise LookupError(f"Document #{doc_id} not found.")
        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO document_versions (document_id, label, title, content_html, plain_text, word_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    (label or "Checkpoint").strip() or "Checkpoint",
                    str(doc["title"]),
                    doc["content_html"],
                    doc["plain_text"],
                    doc["word_count"],
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM document_versions WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def restore_version(self, doc_id: int, version_id: int) -> dict[str, Any]:
        with self.db.transaction() as conn:
            ver = conn.execute(
                "SELECT * FROM document_versions WHERE id = ? AND document_id = ?",
                (version_id, doc_id),
            ).fetchone()
        if ver is None:
            raise LookupError(f"Version #{version_id} not found for document #{doc_id}.")
        # Auto-snapshot current state before restoring so restoring is always reversible
        self.create_version(doc_id, label="Auto-backup before restore")
        restore_title = str(ver["title"]).strip() if "title" in ver.keys() else ""
        updated = self.update_document(
            doc_id,
            title=restore_title or None,
            content_html=str(ver["content_html"]),
            plain_text=str(ver["plain_text"]),
        )
        assert updated is not None
        return updated

    # ------------------------------------------------------------------
    # Offline Import (`.docx`, `.md`, `.txt`)
    # ------------------------------------------------------------------
    def import_file_bytes(
        self,
        raw_bytes: bytes,
        *,
        filename: str = "Imported.docx",
        dialect: str = "en-US",
    ) -> dict[str, Any]:
        if len(raw_bytes) > MAX_IMPORT_BYTES:
            raise ValueError(f"Imported document exceeds {MAX_IMPORT_BYTES // (1024 * 1024)} MB limit.")
        ext = Path(filename or "").suffix.lower()
        if ext in (".md", ".markdown"):
            text = raw_bytes.decode("utf-8", errors="replace")
            stem = Path(filename).stem.strip() or "Imported Markdown"
            return self.create_document(title=stem, content_html=_markdown_to_html(text), dialect=dialect)
        if ext == ".txt":
            text = raw_bytes.decode("utf-8", errors="replace")
            stem = Path(filename).stem.strip() or "Imported Text"
            return self.create_document(title=stem, plain_text=text, dialect=dialect)
        return self.import_docx_bytes(raw_bytes, filename=filename, dialect=dialect)

    def import_docx_bytes(
        self,
        raw_bytes: bytes,
        *,
        filename: str = "Imported.docx",
        dialect: str = "en-US",
    ) -> dict[str, Any]:
        """Parse an uploaded `.docx` (preserving headings, tables, runs & lists) into SQLite."""
        if not raw_bytes:
            raise ValueError("Uploaded .docx file is empty.")

        from backend.api._uploads import validate_zip_bomb

        validate_zip_bomb(raw_bytes, label="Uploaded .docx")

        try:
            from docx import Document as DocxDocument
            from docx.oxml.table import CT_Tbl
            from docx.oxml.text.paragraph import CT_P
            from docx.table import Table
            from docx.text.paragraph import Paragraph
        except ImportError as exc:
            raise RuntimeError("python-docx is not installed in the local venv.") from exc

        try:
            doc = DocxDocument(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted .docx file: {exc}") from exc

        html_parts: list[str] = []
        plain_lines: list[str] = []
        open_list: str | None = None

        def _close_list() -> None:
            nonlocal open_list
            if open_list:
                html_parts.append(f"</{open_list}>")
                open_list = None

        # Iterate paragraphs AND tables in exact document order
        for child in doc.element.body.iterchildren():
            if isinstance(child, CT_Tbl):
                _close_list()
                tbl = Table(child, doc)
                tbl_html = ["<table>"]
                for r_i, row in enumerate(tbl.rows):
                    tag = "th" if r_i == 0 else "td"
                    cells_html = []
                    row_plain = []
                    for cell in row.cells:
                        c_txt = (cell.text or "").strip()
                        row_plain.append(c_txt)
                        cells_html.append(f"<{tag}>{html.escape(c_txt)}</{tag}>")
                    tbl_html.append("<tr>" + "".join(cells_html) + "</tr>")
                    if any(row_plain):
                        plain_lines.append(" | ".join(row_plain))
                tbl_html.append("</table>")
                html_parts.append("".join(tbl_html))
                continue

            if not isinstance(child, CT_P):
                continue

            para = Paragraph(child, doc)
            # Detect explicit Word page breaks (`w:br w:type="page"`)
            has_page_break = any(
                el.tag.endswith("}br") and el.attrib.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type") == "page"
                for el in child.iter()
            )
            style_name = (para.style.name if para.style is not None else "") or ""
            run_html_bits: list[str] = []
            run_plain_bits: list[str] = []

            for run in para.runs:
                txt = run.text or ""
                if not txt:
                    continue
                run_plain_bits.append(txt)
                chunk = html.escape(txt).replace("\n", "<br>")
                if run.font.strike:
                    chunk = f"<s>{chunk}</s>"
                if run.underline:
                    chunk = f"<u>{chunk}</u>"
                if run.italic:
                    chunk = f"<em>{chunk}</em>"
                if run.bold:
                    chunk = f"<strong>{chunk}</strong>"
                span_styles: list[str] = []
                if run.font.color and run.font.color.rgb:
                    span_styles.append(f"color: #{run.font.color.rgb}")
                if run.font.name:
                    span_styles.append(f"font-family: {run.font.name}")
                if run.font.size:
                    span_styles.append(f"font-size: {round(run.font.size.pt, 1)}pt")
                if span_styles:
                    chunk = f'<span style="{html.escape("; ".join(span_styles), quote=True)};">{chunk}</span>'
                run_html_bits.append(chunk)

            line_plain = "".join(run_plain_bits).strip() or (para.text or "").strip()
            inner_html = "".join(run_html_bits) or html.escape(para.text or "")
            if not line_plain:
                if has_page_break:
                    _close_list()
                    html_parts.append('<hr class="juno-page-break" data-page-break="true" />')
                continue

            plain_lines.append(line_plain)
            style_low = style_name.lower()

            align_attr = ""
            if para.alignment is not None:
                al_name = str(para.alignment).lower()
                if "center" in al_name:
                    align_attr = ' style="text-align: center;"'
                elif "right" in al_name:
                    align_attr = ' style="text-align: right;"'
                elif "justify" in al_name:
                    align_attr = ' style="text-align: justify;"'

            if "heading 1" in style_low or style_low == "title":
                _close_list()
                html_parts.append(f"<h1{align_attr}>{inner_html}</h1>")
            elif "heading 2" in style_low:
                _close_list()
                html_parts.append(f"<h2{align_attr}>{inner_html}</h2>")
            elif "heading 3" in style_low:
                _close_list()
                html_parts.append(f"<h3{align_attr}>{inner_html}</h3>")
            elif "quote" in style_low:
                _close_list()
                html_parts.append(f"<blockquote>{inner_html}</blockquote>")
            elif "list bullet" in style_low:
                if open_list != "ul":
                    _close_list()
                    html_parts.append("<ul>")
                    open_list = "ul"
                html_parts.append(f"<li>{inner_html}</li>")
            elif "list number" in style_low:
                if open_list != "ol":
                    _close_list()
                    html_parts.append("<ol>")
                    open_list = "ol"
                html_parts.append(f"<li>{inner_html}</li>")
            else:
                _close_list()
                html_parts.append(f"<p{align_attr}>{inner_html}</p>")

        _close_list()

        header_txt = ""
        footer_txt = ""
        imp_page_size = "a4"
        imp_orientation = "portrait"
        imp_margins = "normal"
        imp_custom_margins: dict[str, float] | None = None
        imp_hf: dict[str, Any] = dict(DEFAULT_HEADER_FOOTER)
        if doc.sections:
            sec0 = doc.sections[0]
            header_txt = (sec0.header.paragraphs[0].text if sec0.header and sec0.header.paragraphs else "").strip()
            footer_txt = (sec0.footer.paragraphs[0].text if sec0.footer and sec0.footer.paragraphs else "").strip()
            imp_hf["header_left"] = header_txt
            imp_hf["footer_left"] = footer_txt
            try:
                if getattr(sec0, "different_first_page_header_footer", False):
                    imp_hf["different_first_page"] = True
                    fh = (sec0.first_page_header.paragraphs[0].text if sec0.first_page_header and sec0.first_page_header.paragraphs else "").strip()
                    ff = (sec0.first_page_footer.paragraphs[0].text if sec0.first_page_footer and sec0.first_page_footer.paragraphs else "").strip()
                    imp_hf["first_header_left"] = fh
                    imp_hf["first_footer_left"] = ff
                if getattr(doc.settings, "odd_and_even_pages_header_footer", False):
                    imp_hf["different_odd_even"] = True
                    eh = (sec0.even_page_header.paragraphs[0].text if sec0.even_page_header and sec0.even_page_header.paragraphs else "").strip()
                    ef = (sec0.even_page_footer.paragraphs[0].text if sec0.even_page_footer and sec0.even_page_footer.paragraphs else "").strip()
                    imp_hf["even_header_left"] = eh
                    imp_hf["even_footer_left"] = ef
                if getattr(sec0, "header_distance", None):
                    imp_hf["header_from_top_in"] = _clamp_in(sec0.header_distance.inches, 0.15, 1.8, 0.35)
                if getattr(sec0, "footer_distance", None):
                    imp_hf["footer_from_bottom_in"] = _clamp_in(sec0.footer_distance.inches, 0.15, 1.8, 0.35)
            except Exception:
                pass
            try:
                pw_in = round(sec0.page_width.inches, 2) if sec0.page_width else 8.27
                ph_in = round(sec0.page_height.inches, 2) if sec0.page_height else 11.69
                if pw_in > ph_in + 0.1:
                    imp_orientation = "landscape"
                    short_in, long_in = ph_in, pw_in
                else:
                    short_in, long_in = pw_in, ph_in
                best_ps = "a4"
                best_diff = 999.0
                for ps_k, (dim_w, dim_h) in PAGE_DIMENSIONS_IN.items():
                    diff = abs(dim_w - short_in) + abs(dim_h - long_in)
                    if diff < best_diff:
                        best_diff = diff
                        best_ps = ps_k
                if best_diff < 0.6:
                    imp_page_size = best_ps
                mt = round(sec0.top_margin.inches, 2) if sec0.top_margin else 1.0
                mb = round(sec0.bottom_margin.inches, 2) if sec0.bottom_margin else 1.0
                ml = round(sec0.left_margin.inches, 2) if sec0.left_margin else 1.0
                mr = round(sec0.right_margin.inches, 2) if sec0.right_margin else 1.0
                if abs(mt - mb) < 0.05 and abs(ml - mr) < 0.05 and abs(mt - ml) < 0.05:
                    if abs(ml - 0.5) < 0.08:
                        imp_margins = "narrow"
                    elif abs(ml - 1.25) < 0.08:
                        imp_margins = "wide"
                    elif abs(ml - 1.0) < 0.08:
                        imp_margins = "normal"
                    else:
                        imp_margins = "custom"
                        imp_custom_margins = {"top_in": mt, "bottom_in": mb, "left_in": ml, "right_in": mr}
                else:
                    imp_margins = "custom"
                    imp_custom_margins = {"top_in": mt, "bottom_in": mb, "left_in": ml, "right_in": mr}
            except Exception:
                pass

        stem = Path(filename or "Imported.docx").stem.strip() or "Imported Document"
        return self.create_document(
            title=stem,
            content_html="\n".join(html_parts),
            plain_text="\n".join(plain_lines),
            dialect=dialect,
            page_size=imp_page_size,
            margins=imp_margins,
            orientation=imp_orientation,
            custom_margins=imp_custom_margins,
            header_text=header_txt,
            footer_text=footer_txt,
            header_footer=imp_hf,
        )

    # ------------------------------------------------------------------
    # Offline Export (`.docx`, `.md`, `.html`)
    # ------------------------------------------------------------------
    def _resolve_local_image(self, src: str) -> Path | None:
        cleaned = (src or "").strip()
        if cleaned.startswith("/gallery/"):
            fname = Path(cleaned[len("/gallery/") :]).name
            cand = (self.gallery_dir / fname).resolve()
            if self.gallery_dir.resolve() in cand.parents and cand.is_file():
                return cand
        elif cleaned.startswith("/media/"):
            fname = Path(cleaned[len("/media/") :]).name
            cand = (self.media_dir / fname).resolve()
            if self.media_dir.resolve() in cand.parents and cand.is_file():
                return cand
        return None

    def _parse_record_blocks(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        content_html = str(record.get("content_html") or "").strip()
        plain_text = str(record.get("plain_text") or "").strip()
        if content_html:
            parser = _RichHtmlToBlocks()
            parser.feed(content_html)
            parser.close()
            parser._flush_runs()
            return parser.blocks
        return [
            {"kind": "p", "align": "", "runs": [{"text": ln, "bold": False, "italic": False, "underline": False, "strike": False, "sub": False, "sup": False, "color": None}]}
            for ln in plain_text.splitlines()
            if ln.strip()
        ]

    def export_markdown_bytes(self, doc_id: int, *, track_mode: str = "accept") -> tuple[bytes, str]:
        record = self.get_document(doc_id)
        if record is None:
            raise LookupError(f"Document #{doc_id} not found.")
        parser_obj = _RichHtmlToBlocks()
        if str(record.get("content_html") or "").strip():
            resolved_export_html = resolve_tracked_changes_html(
                str(record["content_html"]),
                track_mode=track_mode,
            )
            parser_obj.feed(resolved_export_html)
            parser_obj.close()
            parser_obj._flush_runs()
            blocks = parser_obj.blocks
        else:
            blocks = self._parse_record_blocks(record)
        md = _blocks_to_markdown(blocks, footnotes=parser_obj.footnotes)
        return md.encode("utf-8"), safe_doc_filename(str(record["title"]), "md")

    def export_html_bytes(self, doc_id: int, *, track_mode: str = "accept") -> tuple[bytes, str]:
        record = self.get_document(doc_id)
        if record is None:
            raise LookupError(f"Document #{doc_id} not found.")
        title_esc = html.escape(str(record["title"]))
        body_html = resolve_tracked_changes_html(
            sanitize_document_html(str(record.get("content_html") or "")),
            track_mode=track_mode,
        )
        # Hide visual section-break markers in standalone HTML export
        body_html = re.sub(
            r'<div\b[^>]*class="[^"]*\bdoc-section-break\b[^"]*"[^>]*>.*?</div>',
            "",
            body_html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        doc_html = (
            f"<!doctype html><html lang='{record.get('dialect', 'en-US')}'><head><meta charset='utf-8'>"
            f"<title>{title_esc}</title>"
            "<style>body{font-family:Georgia,serif;max-width:780px;margin:48px auto;padding:0 24px;line-height:1.65;color:#111827;}"
            "table{border-collapse:collapse;width:100%;margin:16px 0;}th,td{border:1px solid #cbd5e1;padding:8px 10px;text-align:left;}"
            "th{background:#f1f5f9;}blockquote{border-left:3px solid #0b72a8;margin:14px 0;padding:4px 14px;color:#475569;font-style:italic;}"
            "img{max-width:100%;height:auto;}</style></head><body>"
            f"{body_html}</body></html>"
        )
        return doc_html.encode("utf-8"), safe_doc_filename(str(record["title"]), "html")

    def export_docx_bytes(self, doc_id: int, *, track_mode: str = "accept") -> tuple[bytes, str]:
        """Render a stored Juno Word document to `.docx` with tables, images, page setup, & headers/footers."""
        record = self.get_document(doc_id)
        if record is None:
            raise LookupError(f"Document #{doc_id} not found.")
        return self._render_record_to_docx_bytes(record, track_mode=track_mode)

    def export_mail_merge_bytes(
        self,
        doc_id: int,
        rows: list[dict[str, Any]],
        *,
        output_format: str = "docx_zip",
        filename_column: str = "",
        track_mode: str = "accept",
    ) -> tuple[bytes, str, str]:
        """Offline CSV Mail Merge: substitute `{{column}}` placeholders safely into `.docx` zip or printable HTML pack."""
        import zipfile

        record = self.get_document(doc_id)
        if record is None:
            raise LookupError(f"Document #{doc_id} not found.")
        if not rows:
            raise ValueError("Provide at least 1 CSV row for Mail Merge.")
        capped_rows = rows[:200]
        template_html = resolve_tracked_changes_html(
            sanitize_document_html(str(record.get("content_html") or "")),
            track_mode=track_mode,
        )
        base_title = str(record.get("title") or "Merged Document")

        def _substitute_row(src_html: str, row_dict: dict[str, Any]) -> str:
            ci_map = {str(k).strip().lower(): str(v or "").replace("\x00", "") for k, v in row_dict.items() if str(k).strip()}

            def _repl(match: re.Match[str]) -> str:
                key = match.group(1).strip().lower()
                if key in ci_map:
                    return html.escape(ci_map[key], quote=True)
                return match.group(0)

            return re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", _repl, src_html)

        if output_format == "html_pack":
            pages: list[str] = []
            for idx, rdict in enumerate(capped_rows):
                merged_html = sanitize_document_html(_substitute_row(template_html, rdict))
                brk = " style='break-before: page; page-break-before: always;'" if idx > 0 else ""
                pages.append(f"<section class='mm-page'{brk}>{merged_html}</section>")
            pack_html = (
                f"<!doctype html><html lang='{record.get('dialect', 'en-US')}'><head><meta charset='utf-8'>"
                f"<title>{html.escape(base_title)} — Mail Merge ({len(capped_rows)})</title>"
                "<style>*{print-color-adjust:exact;-webkit-print-color-adjust:exact;}"
                "body{font-family:Georgia,serif;max-width:780px;margin:36px auto;padding:0 24px;line-height:1.6;color:#111827;}"
                ".mm-page{padding:24px 0;}table{border-collapse:collapse;width:100%;margin:14px 0;}"
                "th,td{border:1px solid #cbd5e1;padding:7px 10px;text-align:left;}thead{display:table-header-group;}"
                "th{background:#f1f5f9;}@media print{body{margin:0;max-width:none;padding:0.75in;}}</style></head><body>"
                + "\n".join(pages)
                + "</body></html>"
            )
            return (
                pack_html.encode("utf-8"),
                safe_doc_filename(f"{base_title}_mail_merge", "html"),
                "text/html; charset=utf-8",
            )

        zip_buf = io.BytesIO()
        fn_col_low = (filename_column or "").strip().lower()
        with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for idx, rdict in enumerate(capped_rows, start=1):
                merged_html = sanitize_document_html(_substitute_row(template_html, rdict))
                row_record = {
                    **record,
                    "content_html": merged_html,
                    "plain_text": html_to_plain_text(merged_html),
                }
                docx_bytes, _ = self._render_record_to_docx_bytes(row_record, track_mode="accept")
                suffix = ""
                if fn_col_low:
                    for k, v in rdict.items():
                        if str(k).strip().lower() == fn_col_low and str(v or "").strip():
                            suffix = "_" + _SAFE_FILENAME_RE.sub("", str(v).strip()).replace(" ", "_")[:40]
                            break
                entry_name = f"{idx:03d}_{safe_doc_filename(base_title + suffix, 'docx')}"
                zf.writestr(entry_name, docx_bytes)
        return (
            zip_buf.getvalue(),
            safe_doc_filename(f"{base_title}_mail_merge", "zip"),
            "application/zip",
        )

    def _render_record_to_docx_bytes(self, record: dict[str, Any], *, track_mode: str = "accept") -> tuple[bytes, str]:
        """Internal renderer from a document record dict to `.docx` bytes."""

        try:
            from docx import Document as DocxDocument
            from docx.enum.section import WD_ORIENT, WD_SECTION
            from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT
            from docx.shared import Inches, Pt, RGBColor
        except ImportError as exc:
            raise RuntimeError("python-docx is not installed in the local venv.") from exc

        def _nearest_highlight(rgb: tuple[int, int, int]) -> Any:
            r, g, b = rgb
            if r > 220 and g > 210 and b < 170:
                return WD_COLOR_INDEX.YELLOW
            if g > 200 and r < 200 and b < 210:
                return WD_COLOR_INDEX.BRIGHT_GREEN
            if b > 210 and r < 205:
                return WD_COLOR_INDEX.TURQUOISE
            if r > 220 and b > 190:
                return WD_COLOR_INDEX.PINK
            return WD_COLOR_INDEX.YELLOW

        docx_obj = DocxDocument()

        ps_key = str(record.get("page_size") or "a4").lower()
        w_in, h_in = PAGE_DIMENSIONS_IN.get(ps_key, (8.27, 11.69))
        doc_indents = _normalize_indents(record.get("indents"))
        try:
            doc_line_spacing = max(1.0, min(3.0, float(record.get("line_spacing") or 1.5)))
        except (TypeError, ValueError):
            doc_line_spacing = 1.5

        base_hf_cfg = _normalize_header_footer(
            record.get("header_footer"),
            fallback_header=str(record.get("header_text") or ""),
            fallback_footer=str(record.get("footer_text") or ""),
        )
        doc_sections = _normalize_sections(
            record.get("sections"),
            fallback_orientation=str(record.get("orientation") or "portrait"),
            fallback_hf=base_hf_cfg,
        )
        sections_by_id: dict[str, dict[str, Any]] = {str(s["id"]): s for s in doc_sections}

        def _default_sec_cfg(idx: int) -> dict[str, Any]:
            if 0 <= idx < len(doc_sections):
                return doc_sections[idx]
            return {
                "id": f"sec_{idx + 1}",
                "break_type": "next_page",
                "orientation": str(record.get("orientation") or "portrait"),
                "columns": 1,
                "page_num_format": str(base_hf_cfg.get("page_num_format") or "page_x_of_y"),
                "page_num_start": base_hf_cfg.get("page_num_start", 1) if idx == 0 else None,
                "link_header_prev": True,
                "link_footer_prev": True,
                "header_footer": dict(base_hf_cfg),
            }

        max_img_w = 6.27

        def _configure_docx_section(target_sec: Any, sec_cfg: dict[str, Any], sec_index: int) -> float:
            sec_orient = str(sec_cfg.get("orientation") or record.get("orientation") or "portrait")
            if sec_orient == "landscape":
                target_sec.orientation = WD_ORIENT.LANDSCAPE
                target_sec.page_width = Inches(h_in)
                target_sec.page_height = Inches(w_in)
                usable_w = h_in
            else:
                target_sec.orientation = WD_ORIENT.PORTRAIT
                target_sec.page_width = Inches(w_in)
                target_sec.page_height = Inches(h_in)
                usable_w = w_in

            cm = _normalize_custom_margins(record.get("custom_margins"))
            if record.get("margins") == "custom":
                target_sec.top_margin = Inches(cm["top_in"])
                target_sec.bottom_margin = Inches(cm["bottom_in"])
                target_sec.left_margin = Inches(cm["left_in"])
                target_sec.right_margin = Inches(cm["right_in"])
                sec_max_w = max(2.2, usable_w - cm["left_in"] - cm["right_in"] - cm["gutter_in"])
            else:
                mg_val = 0.5 if record.get("margins") == "narrow" else (1.25 if record.get("margins") == "wide" else 1.0)
                target_sec.top_margin = Inches(mg_val)
                target_sec.bottom_margin = Inches(mg_val)
                target_sec.left_margin = Inches(mg_val)
                target_sec.right_margin = Inches(mg_val)
                sec_max_w = max(2.2, usable_w - 2 * mg_val - cm["gutter_in"])

            if cm.get("gutter_in", 0.0) > 0:
                target_sec.gutter = Inches(float(cm["gutter_in"]))
            if sec_index == 0 and cm.get("mirror_margins"):
                try:
                    from docx.oxml import OxmlElement as _MirEl
                    from docx.oxml.ns import qn as _mir_qn

                    if docx_obj.settings.element.find(_mir_qn("w:mirrorMargins")) is None:
                        docx_obj.settings.element.append(_MirEl("w:mirrorMargins"))
                except Exception:
                    pass

            hf_cfg = _normalize_header_footer(sec_cfg.get("header_footer")) if sec_cfg.get("header_footer") else dict(base_hf_cfg)
            link_hdr = True if sec_index == 0 else bool(sec_cfg.get("link_header_prev", True))
            link_ftr = True if sec_index == 0 else bool(sec_cfg.get("link_footer_prev", True))

            try:
                from docx.enum.text import WD_TAB_ALIGNMENT
                from docx.oxml import OxmlElement
                from docx.oxml.ns import qn

                # Multi-column layout (<w:cols w:num="...">)
                sec_cols = int(sec_cfg.get("columns") or 1)
                if sec_cols in (2, 3):
                    existing_cols = target_sec._sectPr.find(qn("w:cols"))
                    if existing_cols is not None:
                        target_sec._sectPr.remove(existing_cols)
                    cols_el = OxmlElement("w:cols")
                    cols_el.set(qn("w:num"), str(sec_cols))
                    cols_el.set(qn("w:space"), "720")
                    target_sec._sectPr.append(cols_el)

                target_sec.header_distance = Inches(float(hf_cfg["header_from_top_in"]))
                target_sec.footer_distance = Inches(float(hf_cfg["footer_from_bottom_in"]))
                target_sec.different_first_page_header_footer = bool(hf_cfg["different_first_page"])
                if hf_cfg["different_odd_even"]:
                    docx_obj.settings.odd_and_even_pages_header_footer = True

                # Per-section page number format (Roman/Arabic) & optional restart
                raw_sec_start = sec_cfg.get("page_num_start")
                pn_start: int | None = (
                    int(raw_sec_start)
                    if raw_sec_start is not None
                    else (int(hf_cfg.get("page_num_start") or 1) if sec_index == 0 else None)
                )
                pn_fmt = str(sec_cfg.get("page_num_format") or hf_cfg.get("page_num_format") or "page_x_of_y")
                if (pn_start is not None and (sec_index > 0 or pn_start != 1)) or pn_fmt in ("roman_lower", "roman_upper"):
                    existing_pg = target_sec._sectPr.find(qn("w:pgNumType"))
                    if existing_pg is not None:
                        target_sec._sectPr.remove(existing_pg)
                    pg_num_el = OxmlElement("w:pgNumType")
                    if pn_start is not None:
                        pg_num_el.set(qn("w:start"), str(pn_start))
                    if pn_fmt == "roman_lower":
                        pg_num_el.set(qn("w:fmt"), "lowerRoman")
                    elif pn_fmt == "roman_upper":
                        pg_num_el.set(qn("w:fmt"), "upperRoman")
                    else:
                        pg_num_el.set(qn("w:fmt"), "decimal")
                    target_sec._sectPr.append(pg_num_el)

                if sec_index > 0:
                    target_sec.header.is_linked_to_previous = link_hdr
                    target_sec.footer.is_linked_to_previous = link_ftr
                    if hf_cfg["different_first_page"]:
                        target_sec.first_page_header.is_linked_to_previous = link_hdr
                        target_sec.first_page_footer.is_linked_to_previous = link_ftr
                    if hf_cfg["different_odd_even"]:
                        target_sec.even_page_header.is_linked_to_previous = link_hdr
                        target_sec.even_page_footer.is_linked_to_previous = link_ftr

                doc_title_txt = str(record.get("title") or "Untitled Document")
                now_iso = utc_now_iso()
                today_txt = now_iso[:10]
                now_time_txt = now_iso[11:16]
                doc_author_txt = str(hf_cfg.get("author") or "").strip() or "Author"
                doc_wc_txt = str(int(record.get("word_count") or 0))
                hf_pt = float(hf_cfg.get("font_size_pt") or 10)
                hf_font_family = str(hf_cfg.get("font_family") or "").strip()
                hf_base_rgb = _parse_hex_or_rgb(str(hf_cfg.get("text_color") or ""))
                hf_bold = bool(hf_cfg.get("bold"))
                hf_italic = bool(hf_cfg.get("italic"))

                def _style_hf_run(
                    run: Any,
                    *,
                    bold: bool | None = None,
                    italic: bool | None = None,
                    underline: bool = False,
                    rgb: tuple[int, int, int] | None = None,
                    font_name: str | None = None,
                    font_pt: float | None = None,
                ) -> None:
                    run.bold = hf_bold if bold is None else (hf_bold or bold)
                    run.italic = hf_italic if italic is None else (hf_italic or italic)
                    if underline:
                        run.underline = True
                    run.font.size = Pt(float(font_pt or hf_pt))
                    eff_ff = font_name or hf_font_family
                    if eff_ff:
                        run.font.name = eff_ff
                    eff_rgb = rgb or hf_base_rgb
                    if isinstance(eff_rgb, tuple) and len(eff_rgb) == 3:
                        run.font.color.rgb = RGBColor(eff_rgb[0], eff_rgb[1], eff_rgb[2])

                def _add_word_field(
                    paragraph: Any,
                    field_instr: str,
                    *,
                    display_fallback: str = "",
                    run_style: dict[str, Any] | None = None,
                ) -> None:
                    rs = run_style or {}
                    run_b = paragraph.add_run()
                    _style_hf_run(run_b, **rs)
                    fld_begin = OxmlElement("w:fldChar")
                    fld_begin.set(qn("w:fldCharType"), "begin")
                    run_b._r.append(fld_begin)

                    run_i = paragraph.add_run()
                    _style_hf_run(run_i, **rs)
                    instr = OxmlElement("w:instrText")
                    instr.set(qn("xml:space"), "preserve")
                    instr.text = f" {field_instr} "
                    run_i._r.append(instr)

                    run_s = paragraph.add_run()
                    fld_sep = OxmlElement("w:fldChar")
                    fld_sep.set(qn("w:fldCharType"), "separate")
                    run_s._r.append(fld_sep)

                    if display_fallback:
                        run_val = paragraph.add_run(display_fallback)
                        _style_hf_run(run_val, **rs)

                    run_e = paragraph.add_run()
                    fld_end = OxmlElement("w:fldChar")
                    fld_end.set(qn("w:fldCharType"), "end")
                    run_e._r.append(fld_end)

                _HF_FIELD_RE = re.compile(
                    r"(\{page\}|\{pages\}|\{chapter\}|\{heading\}|\{wordcount\})",
                    re.IGNORECASE,
                )

                def _append_hf_text_with_tokens(
                    paragraph: Any,
                    text: str,
                    run_style: dict[str, Any] | None = None,
                ) -> None:
                    rs = run_style or {}
                    expanded = (
                        text.replace("{date}", today_txt)
                        .replace("{DATE}", today_txt)
                        .replace("{time}", now_time_txt)
                        .replace("{TIME}", now_time_txt)
                        .replace("{title}", doc_title_txt)
                        .replace("{TITLE}", doc_title_txt)
                        .replace("{author}", doc_author_txt)
                        .replace("{AUTHOR}", doc_author_txt)
                    )
                    parts = _HF_FIELD_RE.split(expanded)
                    for part in parts:
                        low_p = part.lower()
                        if low_p == "{page}":
                            _add_word_field(paragraph, "PAGE", run_style=rs)
                        elif low_p == "{pages}":
                            _add_word_field(paragraph, "NUMPAGES", run_style=rs)
                        elif low_p == "{chapter}":
                            _add_word_field(paragraph, 'STYLEREF "Heading 1" \\* MERGEFORMAT', run_style=rs)
                        elif low_p == "{heading}":
                            _add_word_field(paragraph, 'STYLEREF "Heading 2" \\* MERGEFORMAT', run_style=rs)
                        elif low_p == "{wordcount}":
                            _add_word_field(paragraph, "NUMWORDS", display_fallback=doc_wc_txt, run_style=rs)
                        elif part:
                            r_hf = paragraph.add_run(part)
                            _style_hf_run(r_hf, **rs)

                def _append_hf_rich_slot(paragraph: Any, raw_slot: str) -> None:
                    clean_slot = sanitize_hf_slot_html(raw_slot).strip()
                    if not clean_slot:
                        return
                    if "<" not in clean_slot:
                        lines = clean_slot.splitlines()
                        for li, ln in enumerate(lines):
                            if li > 0:
                                paragraph.add_run().add_break()
                            _append_hf_text_with_tokens(paragraph, ln)
                        return
                    slot_parser = _RichHtmlToBlocks()
                    slot_parser.feed(clean_slot)
                    slot_parser.close()
                    slot_parser._flush_runs()
                    slot_blocks = slot_parser.blocks
                    for bi, sblk in enumerate(slot_blocks):
                        if bi > 0:
                            paragraph.add_run().add_break()
                        for r in sblk.get("runs", []):
                            txt = r.get("text", "")
                            if txt == "\n":
                                paragraph.add_run().add_break()
                                continue
                            r_style = {
                                "bold": bool(r.get("bold")),
                                "italic": bool(r.get("italic")),
                                "underline": bool(r.get("underline")),
                                "rgb": r.get("color"),
                                "font_name": r.get("font_family"),
                                "font_pt": r.get("font_size_pt"),
                            }
                            _append_hf_text_with_tokens(paragraph, txt, r_style)

                def _prepare_hf_logo_source(logo_p: Path, opacity: float, washout: bool) -> Any:
                    if not washout and opacity >= 0.99:
                        return str(logo_p)
                    try:
                        from PIL import ImageEnhance
                        with Image.open(logo_p) as im_l:
                            rgba = im_l.convert("RGBA")
                            if washout:
                                rgb = rgba.convert("RGB")
                                rgb = ImageEnhance.Brightness(rgb).enhance(1.38)
                                rgb = ImageEnhance.Contrast(rgb).enhance(0.45)
                                r_ch, g_ch, b_ch = rgb.split()
                                a_ch = rgba.split()[3]
                                rgba = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
                            eff_op = max(0.15, min(1.0, opacity * (0.55 if washout else 1.0)))
                            if eff_op < 0.99:
                                r_ch, g_ch, b_ch, a_ch = rgba.split()
                                a_ch = a_ch.point(lambda px: int(round(px * eff_op)))
                                rgba = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
                            buf_l = io.BytesIO()
                            rgba.save(buf_l, format="PNG")
                            buf_l.seek(0)
                            return buf_l
                    except Exception:
                        return str(logo_p)

                def _apply_drawing_ooxml(
                    run_obj: Any,
                    *,
                    wrap_mode: str = "inline",
                    align: str = "center",
                    x_px: float = 0.0,
                    y_px: float = 0.0,
                    z_idx: int = 0,
                    rot_deg: int = 0,
                    alt_text: str = "",
                ) -> None:
                    """Apply alt text, rotation, and optional OOXML wp:anchor wrapping to a picture run."""
                    try:
                        from copy import deepcopy
                        drawing = run_obj._r.find(qn("w:drawing"))
                        if drawing is None:
                            return
                        inline = drawing.find(qn("wp:inline"))
                        if inline is None:
                            return
                        doc_pr = inline.find(qn("wp:docPr"))
                        if doc_pr is not None and alt_text:
                            doc_pr.set("descr", alt_text[:240])
                        graphic = inline.find(qn("a:graphic"))
                        if graphic is not None and rot_deg:
                            for xfrm in graphic.iter(qn("a:xfrm")):
                                rot_60k = int(round((rot_deg % 360) * 60000))
                                xfrm.set("rot", str(rot_60k))
                                break
                        wm = (wrap_mode or "inline").strip().lower()
                        if wm == "inline":
                            return
                        extent = inline.find(qn("wp:extent"))
                        if extent is None or graphic is None:
                            return
                        anchor = OxmlElement("wp:anchor")
                        anchor.set("distT", "0")
                        anchor.set("distB", "0")
                        anchor.set("distL", "114300")
                        anchor.set("distR", "114300")
                        anchor.set("simplePos", "0")
                        rel_h = 251658240 + max(-10, min(100, int(z_idx))) * 100
                        anchor.set("relativeHeight", str(rel_h))
                        anchor.set("behindDoc", "1" if wm == "behind" else "0")
                        anchor.set("locked", "0")
                        anchor.set("layoutInCell", "1")
                        anchor.set("allowOverlap", "1")

                        simple_pos = OxmlElement("wp:simplePos")
                        simple_pos.set("x", "0")
                        simple_pos.set("y", "0")
                        anchor.append(simple_pos)

                        pos_h = OxmlElement("wp:positionH")
                        pos_h.set("relativeFrom", "column")
                        if abs(x_px) > 0.5 and wm in ("behind", "in_front"):
                            h_off = OxmlElement("wp:posOffset")
                            h_off.text = str(int(round(x_px * 9525)))
                            pos_h.append(h_off)
                        else:
                            h_al = OxmlElement("wp:align")
                            h_al.text = "left" if align == "left" else ("right" if align == "right" else "center")
                            pos_h.append(h_al)
                        anchor.append(pos_h)

                        pos_v = OxmlElement("wp:positionV")
                        pos_v.set("relativeFrom", "paragraph")
                        v_off = OxmlElement("wp:posOffset")
                        v_off.text = str(int(round(y_px * 9525)))
                        pos_v.append(v_off)
                        anchor.append(pos_v)

                        anchor.append(deepcopy(extent))
                        eff_ext = inline.find(qn("wp:effectExtent"))
                        if eff_ext is not None:
                            anchor.append(deepcopy(eff_ext))
                        else:
                            ee = OxmlElement("wp:effectExtent")
                            for a_k in ("l", "t", "r", "b"):
                                ee.set(a_k, "0")
                            anchor.append(ee)

                        if wm in ("square", "square_left", "square_right"):
                            w_el = OxmlElement("wp:wrapSquare")
                            w_el.set("wrapText", "bothSides")
                            anchor.append(w_el)
                        elif wm in ("tight", "through"):
                            w_el = OxmlElement("wp:wrapTight" if wm == "tight" else "wp:wrapThrough")
                            w_el.set("wrapText", "bothSides")
                            poly = OxmlElement("wp:wrapPolygon")
                            poly.set("edited", "0")
                            for tag_p, px, py in (
                                ("wp:start", "0", "0"),
                                ("wp:lineTo", "0", "21600"),
                                ("wp:lineTo", "21600", "21600"),
                                ("wp:lineTo", "21600", "0"),
                                ("wp:lineTo", "0", "0"),
                            ):
                                pt_el = OxmlElement(tag_p)
                                pt_el.set("x", px)
                                pt_el.set("y", py)
                                poly.append(pt_el)
                            w_el.append(poly)
                            anchor.append(w_el)
                        elif wm == "top_bottom":
                            anchor.append(OxmlElement("wp:wrapTopAndBottom"))
                        else:
                            # behind / in_front
                            anchor.append(OxmlElement("wp:wrapNone"))

                        if doc_pr is not None:
                            anchor.append(deepcopy(doc_pr))
                        c_nv = inline.find(qn("wp:cNvGraphicFramePr"))
                        if c_nv is not None:
                            anchor.append(deepcopy(c_nv))
                        anchor.append(deepcopy(graphic))
                        drawing.remove(inline)
                        drawing.append(anchor)
                    except Exception:
                        pass

                def _write_hf_part(
                    part_obj: Any,
                    left_t: str,
                    center_t: str,
                    right_t: str,
                    *,
                    is_header: bool,
                    include_auto_pn: bool,
                    add_border: bool,
                    logo_url: str = "",
                    logo_height_px: int = 32,
                    logo_align: str = "left",
                    logo_opacity: float = 1.0,
                    logo_washout: bool = False,
                    logo_behind: bool = False,
                    bg_tint: str = "",
                ) -> None:
                    l_txt = sanitize_hf_slot_html(left_t).strip()
                    c_txt = sanitize_hf_slot_html(center_t).strip()
                    r_txt = sanitize_hf_slot_html(right_t).strip()
                    logo_path = self._resolve_local_image(logo_url) if logo_url else None
                    has_explicit_pn = "{page}" in f"{l_txt} {c_txt} {r_txt}".lower()
                    if include_auto_pn and not has_explicit_pn:
                        pn_token = "Page {page} of {pages}" if pn_fmt == "page_x_of_y" else "{page}"
                        align_slot = str(hf_cfg.get("page_num_align") or "right")
                        if align_slot == "left":
                            l_txt = f"{l_txt}  {pn_token}".strip() if l_txt else pn_token
                        elif align_slot == "center":
                            c_txt = f"{c_txt}  {pn_token}".strip() if c_txt else pn_token
                        else:
                            r_txt = f"{r_txt}  {pn_token}".strip() if r_txt else pn_token
                    if not (l_txt or c_txt or r_txt or logo_path):
                        return
                    p_hf = part_obj.paragraphs[0]
                    p_hf.text = ""
                    p_hf.paragraph_format.tab_stops.add_tab_stop(Inches(sec_max_w / 2.0), WD_TAB_ALIGNMENT.CENTER)
                    p_hf.paragraph_format.tab_stops.add_tab_stop(Inches(sec_max_w), WD_TAB_ALIGNMENT.RIGHT)

                    def _emit_slot(slot_name: str, slot_html: str) -> None:
                        if logo_path is not None and logo_align == slot_name:
                            try:
                                run_img = p_hf.add_run()
                                logo_src = _prepare_hf_logo_source(logo_path, logo_opacity, logo_washout)
                                run_img.add_picture(logo_src, height=Inches(max(18, min(72, int(logo_height_px))) / 96.0))
                                if logo_behind:
                                    _apply_drawing_ooxml(
                                        run_img,
                                        wrap_mode="behind",
                                        align=logo_align,
                                        alt_text="Header/Footer Logo",
                                    )
                                if slot_html and not logo_behind:
                                    p_hf.add_run("  ")
                            except Exception:
                                pass
                        if slot_html:
                            _append_hf_rich_slot(p_hf, slot_html)

                    has_left = bool(l_txt) or (logo_path is not None and logo_align == "left")
                    has_center = bool(c_txt) or (logo_path is not None and logo_align == "center")
                    has_right = bool(r_txt) or (logo_path is not None and logo_align == "right")

                    if has_left:
                        _emit_slot("left", l_txt)
                    if has_center:
                        p_hf.add_run("\t")
                        _emit_slot("center", c_txt)
                    if has_right:
                        p_hf.add_run("\t" if has_center else "\t\t")
                        _emit_slot("right", r_txt)

                    pPr = p_hf._p.get_or_add_pPr()
                    if add_border:
                        pBdr = OxmlElement("w:pBdr")
                        edge = OxmlElement("w:bottom" if is_header else "w:top")
                        edge.set(qn("w:val"), "single")
                        edge.set(qn("w:sz"), "4")
                        edge.set(qn("w:space"), "4")
                        edge.set(qn("w:color"), "94A3B8")
                        pBdr.append(edge)
                        pPr.append(pBdr)
                    tint_rgb = _parse_hex_or_rgb(bg_tint)
                    if tint_rgb is not None:
                        shd = OxmlElement("w:shd")
                        shd.set(qn("w:val"), "clear")
                        shd.set(qn("w:color"), "auto")
                        shd.set(qn("w:fill"), f"{tint_rgb[0]:02X}{tint_rgb[1]:02X}{tint_rgb[2]:02X}")
                        pPr.append(shd)

                def _inject_docx_watermark(header_part: Any, wm_text: str, shape_idx: int) -> None:
                    clean_wm = wm_text.replace("\x00", "").strip()[:80]
                    if not clean_wm:
                        return
                    from docx.oxml import parse_xml

                    escaped_wm = html.escape(clean_wm, quote=True)
                    pict_xml = (
                        '<w:pict xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                        'xmlns:v="urn:schemas-microsoft-com:vml" '
                        'xmlns:o="urn:schemas-microsoft-com:office:office">'
                        '<v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" adj="10800" '
                        'path="m@7,l@8,m@5,21600l@6,21600e">'
                        '<v:textpath on="t" fitshape="t"/>'
                        '</v:shapetype>'
                        f'<v:shape id="PowerPlusWaterMarkObject{shape_idx}" o:spid="_x0000_s{2049 + shape_idx}" '
                        'type="#_x0000_t136" '
                        'style="position:absolute;margin-left:0;margin-top:0;width:468pt;height:117pt;'
                        'rotation:315;z-index:-251654144;mso-position-horizontal:center;'
                        'mso-position-horizontal-relative:margin;mso-position-vertical:center;'
                        'mso-position-vertical-relative:margin" '
                        'o:allowincell="f" fillcolor="silver" stroked="f">'
                        '<v:fill opacity=".5"/>'
                        f'<v:textpath style="font-family:&quot;Calibri&quot;;font-size:1pt" string="{escaped_wm}"/>'
                        '</v:shape>'
                        '</w:pict>'
                    )
                    p_wm = header_part.paragraphs[0] if header_part.paragraphs else header_part.add_paragraph()
                    r_wm = p_wm.add_run()
                    r_wm._r.append(parse_xml(pict_xml))

                show_pn = bool(hf_cfg.get("show_page_numbers", True))
                pn_in_header = show_pn and hf_cfg.get("page_num_position") == "header"
                pn_in_footer = show_pn and hf_cfg.get("page_num_position") == "footer"
                wm_text = str(hf_cfg.get("watermark_text") or base_hf_cfg.get("watermark_text") or record.get("watermark_text") or "").strip()

                if sec_index == 0 or not link_hdr:
                    hdr_logo_kw = dict(
                        logo_url=str(hf_cfg.get("header_logo_url") or ""),
                        logo_height_px=int(hf_cfg.get("header_logo_height_px") or 32),
                        logo_align=str(hf_cfg.get("header_logo_align") or "left"),
                        logo_opacity=float(hf_cfg.get("header_logo_opacity", 1.0)),
                        logo_washout=bool(hf_cfg.get("header_logo_washout", False)),
                        logo_behind=bool(hf_cfg.get("header_logo_behind", False)),
                        bg_tint=str(hf_cfg.get("header_bg_tint") or ""),
                    )
                    _write_hf_part(
                        target_sec.header,
                        hf_cfg["header_left"],
                        hf_cfg["header_center"],
                        hf_cfg["header_right"],
                        is_header=True,
                        include_auto_pn=pn_in_header,
                        add_border=bool(hf_cfg["header_border"]),
                        **hdr_logo_kw,
                    )
                    if wm_text:
                        _inject_docx_watermark(target_sec.header, wm_text, sec_index * 3 + 1)
                    if hf_cfg["different_first_page"]:
                        _write_hf_part(
                            target_sec.first_page_header,
                            hf_cfg["first_header_left"],
                            hf_cfg["first_header_center"],
                            hf_cfg["first_header_right"],
                            is_header=True,
                            include_auto_pn=False,
                            add_border=bool(hf_cfg["header_border"]),
                            **hdr_logo_kw,
                        )
                        if wm_text:
                            _inject_docx_watermark(target_sec.first_page_header, wm_text, sec_index * 3 + 2)
                    if hf_cfg["different_odd_even"]:
                        _write_hf_part(
                            target_sec.even_page_header,
                            hf_cfg["even_header_left"],
                            hf_cfg["even_header_center"],
                            hf_cfg["even_header_right"],
                            is_header=True,
                            include_auto_pn=pn_in_header,
                            add_border=bool(hf_cfg["header_border"]),
                            **hdr_logo_kw,
                        )
                        if wm_text:
                            _inject_docx_watermark(target_sec.even_page_header, wm_text, sec_index * 3 + 3)

                if sec_index == 0 or not link_ftr:
                    ftr_logo_kw = dict(
                        logo_url=str(hf_cfg.get("footer_logo_url") or ""),
                        logo_height_px=int(hf_cfg.get("footer_logo_height_px") or 24),
                        logo_align=str(hf_cfg.get("footer_logo_align") or "left"),
                        logo_opacity=float(hf_cfg.get("footer_logo_opacity", 1.0)),
                        logo_washout=bool(hf_cfg.get("footer_logo_washout", False)),
                        logo_behind=bool(hf_cfg.get("footer_logo_behind", False)),
                        bg_tint=str(hf_cfg.get("footer_bg_tint") or ""),
                    )
                    _write_hf_part(
                        target_sec.footer,
                        hf_cfg["footer_left"],
                        hf_cfg["footer_center"],
                        hf_cfg["footer_right"],
                        is_header=False,
                        include_auto_pn=pn_in_footer,
                        add_border=bool(hf_cfg["footer_border"]),
                        **ftr_logo_kw,
                    )
                    if hf_cfg["different_first_page"]:
                        _write_hf_part(
                            target_sec.first_page_footer,
                            hf_cfg["first_footer_left"],
                            hf_cfg["first_footer_center"],
                            hf_cfg["first_footer_right"],
                            is_header=False,
                            include_auto_pn=False,
                            add_border=bool(hf_cfg["footer_border"]),
                            **ftr_logo_kw,
                        )
                    if hf_cfg["different_odd_even"]:
                        _write_hf_part(
                            target_sec.even_page_footer,
                            hf_cfg["even_footer_left"],
                            hf_cfg["even_footer_center"],
                            hf_cfg["even_footer_right"],
                            is_header=False,
                            include_auto_pn=pn_in_footer,
                            add_border=bool(hf_cfg["footer_border"]),
                            **ftr_logo_kw,
                        )
            except Exception:
                if sec_index == 0:
                    if str(record.get("header_text") or "").strip():
                        target_sec.header.paragraphs[0].text = str(record["header_text"]).strip()
                    if str(record.get("footer_text") or "").strip():
                        target_sec.footer.paragraphs[0].text = str(record["footer_text"]).strip()
            return sec_max_w

        max_img_w = _configure_docx_section(docx_obj.sections[0], _default_sec_cfg(0), 0)
        section_cursor = 1
        rev_id_counter = 1
        default_rev_author = str(base_hf_cfg.get("author") or "").strip() or "Author"
        default_rev_date = utc_now_iso()

        def _normalize_ooxml_date(raw_dt: str) -> str:
            s = (raw_dt or "").strip()
            if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", s):
                return s[:19] + "Z"
            if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}", s):
                return s[:10] + "T" + s[11:16] + ":00Z"
            return default_rev_date[:19] + "Z"

        align_map = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
            "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        }

        parser_obj = _RichHtmlToBlocks()
        if str(record.get("content_html") or "").strip():
            resolved_export_html = resolve_tracked_changes_html(
                str(record["content_html"]),
                track_mode=track_mode,
            )
            parser_obj.feed(resolved_export_html)
            parser_obj.close()
            parser_obj._flush_runs()
            blocks = parser_obj.blocks
        else:
            blocks = self._parse_record_blocks(record)
        footnotes = parser_obj.footnotes
        endnotes = parser_obj.endnotes
        if not blocks:
            docx_obj.add_paragraph("")

        for blk in blocks:
            kind = blk["kind"]
            if kind == "section_break":
                sid = str(blk.get("section_id") or "").strip()
                bt = str(blk.get("break_type") or "next_page").lower()
                next_sec_cfg = sections_by_id.get(sid) or _default_sec_cfg(section_cursor)
                start_kind = WD_SECTION.CONTINUOUS if bt == "continuous" else WD_SECTION.NEW_PAGE
                new_sec = docx_obj.add_section(start_kind)
                max_img_w = _configure_docx_section(new_sec, next_sec_cfg, section_cursor)
                section_cursor += 1
                continue
            if kind == "page_break":
                docx_obj.add_page_break()
                continue
            if kind == "hr":
                p = docx_obj.add_paragraph("─" * 48)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                continue
            if kind == "equation":
                eq_txt = "".join(r.get("text", "") for r in blk.get("runs", [])).strip()
                if eq_txt:
                    p_eq = docx_obj.add_paragraph()
                    p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_eq.paragraph_format.space_before = Pt(8)
                    p_eq.paragraph_format.space_after = Pt(8)
                    r_eq = p_eq.add_run(eq_txt)
                    r_eq.font.name = "Cambria Math"
                    r_eq.font.size = Pt(13)
                    try:
                        from docx.oxml import OxmlElement as _EqEl
                        from docx.oxml.ns import qn as _eq_qn

                        pPr = p_eq._p.get_or_add_pPr()
                        shd = _EqEl("w:shd")
                        shd.set(_eq_qn("w:val"), "clear")
                        shd.set(_eq_qn("w:color"), "auto")
                        shd.set(_eq_qn("w:fill"), "F8FAFC")
                        pPr.append(shd)
                    except Exception:
                        pass
                continue
            if kind == "img":
                img_path = self._resolve_local_image(str(blk.get("src", "")))
                if img_path is not None:
                    p = docx_obj.add_paragraph()
                    img_al = str(blk.get("align", "center")).lower()
                    p.alignment = align_map.get(img_al, WD_ALIGN_PARAGRAPH.CENTER)
                    w_px = int(blk.get("width_px", 0) or 0)
                    h_px = int(blk.get("height_px", 0) or 0)
                    w_pct = int(blk.get("width_pct", 85))
                    target_w = (
                        max(0.4, min(max_img_w, w_px / 96.0))
                        if w_px > 0
                        else max(1.2, min(max_img_w, max_img_w * (w_pct / 100.0)))
                    )
                    crop_raw = str(blk.get("crop") or "").strip()
                    try:
                        img_source: Any = str(img_path)
                        if crop_raw and _CROP_ATTR_RE.match(crop_raw):
                            ct, cr, cb, cl = [max(0, min(45, int(v))) for v in crop_raw.split(",")]
                            if any((ct, cr, cb, cl)) and (ct + cb <= 80) and (cl + cr <= 80):
                                with Image.open(img_path) as im_orig:
                                    iw, ih = im_orig.size
                                    box = (
                                        int(round(iw * (cl / 100.0))),
                                        int(round(ih * (ct / 100.0))),
                                        max(1, int(round(iw * (1.0 - cr / 100.0)))),
                                        max(1, int(round(ih * (1.0 - cb / 100.0)))),
                                    )
                                    cropped = im_orig.crop(box)
                                    cbuf = io.BytesIO()
                                    cropped.save(cbuf, format="PNG")
                                    cbuf.seek(0)
                                    img_source = cbuf
                        img_run = p.add_run()
                        if h_px > 0 and w_px > 0:
                            img_run.add_picture(img_source, width=Inches(target_w), height=Inches(max(0.3, min(10.0, h_px / 96.0))))
                        else:
                            img_run.add_picture(img_source, width=Inches(target_w))
                        # Apply OOXML wp:anchor wrapping, rotation, and alt text
                        wrap_m = str(blk.get("wrap", "inline") or "inline").lower()
                        alt_t = str(blk.get("alt", "") or "")
                        rot_d = int(blk.get("rotation", 0) or 0)
                        if wrap_m != "inline" or alt_t or rot_d:
                            from docx.oxml import OxmlElement as _ImgEl
                            from docx.oxml.ns import qn as _img_qn
                            from copy import deepcopy as _img_deepcopy

                            drawing = img_run._r.find(_img_qn("w:drawing"))
                            inline = drawing.find(_img_qn("wp:inline")) if drawing is not None else None
                            if drawing is not None and inline is not None:
                                doc_pr = inline.find(_img_qn("wp:docPr"))
                                if doc_pr is not None and alt_t:
                                    doc_pr.set("descr", alt_t[:240])
                                graphic = inline.find(_img_qn("a:graphic"))
                                if graphic is not None and rot_d:
                                    for xfrm in graphic.iter(_img_qn("a:xfrm")):
                                        xfrm.set("rot", str(int(round((rot_d % 360) * 60000))))
                                        break
                                if wrap_m != "inline":
                                    extent = inline.find(_img_qn("wp:extent"))
                                    if extent is not None and graphic is not None:
                                        anchor = _ImgEl("wp:anchor")
                                        anchor.set("distT", "0")
                                        anchor.set("distB", "0")
                                        anchor.set("distL", "114300")
                                        anchor.set("distR", "114300")
                                        anchor.set("simplePos", "0")
                                        rel_h = 251658240 + max(-10, min(100, int(blk.get("z_idx", 0) or 0))) * 100
                                        anchor.set("relativeHeight", str(rel_h))
                                        anchor.set("behindDoc", "1" if wrap_m == "behind" else "0")
                                        anchor.set("locked", "0")
                                        anchor.set("layoutInCell", "1")
                                        anchor.set("allowOverlap", "1")

                                        sp = _ImgEl("wp:simplePos")
                                        sp.set("x", "0")
                                        sp.set("y", "0")
                                        anchor.append(sp)

                                        ph = _ImgEl("wp:positionH")
                                        ph.set("relativeFrom", "column")
                                        x_val = float(blk.get("x_px", 0.0) or 0.0)
                                        if abs(x_val) > 0.5 and wrap_m in ("behind", "in_front"):
                                            ho = _ImgEl("wp:posOffset")
                                            ho.text = str(int(round(x_val * 9525)))
                                            ph.append(ho)
                                        else:
                                            ha = _ImgEl("wp:align")
                                            ha.text = "left" if img_al == "left" else ("right" if img_al == "right" else "center")
                                            ph.append(ha)
                                        anchor.append(ph)

                                        pv = _ImgEl("wp:positionV")
                                        pv.set("relativeFrom", "paragraph")
                                        vo = _ImgEl("wp:posOffset")
                                        vo.text = str(int(round(float(blk.get("y_px", 0.0) or 0.0) * 9525)))
                                        pv.append(vo)
                                        anchor.append(pv)

                                        anchor.append(_img_deepcopy(extent))
                                        ee_src = inline.find(_img_qn("wp:effectExtent"))
                                        if ee_src is not None:
                                            anchor.append(_img_deepcopy(ee_src))
                                        else:
                                            ee = _ImgEl("wp:effectExtent")
                                            for ak in ("l", "t", "r", "b"):
                                                ee.set(ak, "0")
                                            anchor.append(ee)

                                        if wrap_m in ("square", "square_left", "square_right"):
                                            we = _ImgEl("wp:wrapSquare")
                                            we.set("wrapText", "bothSides")
                                            anchor.append(we)
                                        elif wrap_m in ("tight", "through"):
                                            we = _ImgEl("wp:wrapTight" if wrap_m == "tight" else "wp:wrapThrough")
                                            we.set("wrapText", "bothSides")
                                            poly = _ImgEl("wp:wrapPolygon")
                                            poly.set("edited", "0")
                                            for t_p, px_s, py_s in (
                                                ("wp:start", "0", "0"),
                                                ("wp:lineTo", "0", "21600"),
                                                ("wp:lineTo", "21600", "21600"),
                                                ("wp:lineTo", "21600", "0"),
                                                ("wp:lineTo", "0", "0"),
                                            ):
                                                pe = _ImgEl(t_p)
                                                pe.set("x", px_s)
                                                pe.set("y", py_s)
                                                poly.append(pe)
                                            we.append(poly)
                                            anchor.append(we)
                                        elif wrap_m == "top_bottom":
                                            anchor.append(_ImgEl("wp:wrapTopAndBottom"))
                                        else:
                                            anchor.append(_ImgEl("wp:wrapNone"))

                                        if doc_pr is not None:
                                            anchor.append(_img_deepcopy(doc_pr))
                                        cnv = inline.find(_img_qn("wp:cNvGraphicFramePr"))
                                        if cnv is not None:
                                            anchor.append(_img_deepcopy(cnv))
                                        anchor.append(_img_deepcopy(graphic))
                                        drawing.remove(inline)
                                        drawing.append(anchor)
                    except Exception:
                        pass
                continue
            if kind == "table":
                rows = blk.get("rows", [])
                if rows:
                    ncols = max(1, max(len(r) for r in rows))
                    tbl = docx_obj.add_table(rows=len(rows), cols=ncols)
                    try:
                        tbl.style = "Table Grid"
                    except Exception:
                        pass
                    for r_i, row in enumerate(rows):
                        for c_i in range(ncols):
                            txt, is_hdr = row[c_i] if c_i < len(row) else ("", False)
                            cell_p = tbl.cell(r_i, c_i).paragraphs[0]
                            run = cell_p.add_run(txt)
                            if is_hdr or r_i == 0:
                                run.bold = True
                    if blk.get("repeat_header") and len(tbl.rows) > 0:
                        try:
                            from docx.oxml import OxmlElement as _TblHdrEl
                            trPr = tbl.rows[0]._tr.get_or_add_trPr()
                            trPr.append(_TblHdrEl("w:tblHeader"))
                        except Exception:
                            pass
                continue

            doc_styles = _normalize_style_set(record.get("styles"))
            style_key = (
                "h1"
                if kind == "h1"
                else "h2"
                if kind == "h2"
                else "h3"
                if kind == "h3"
                else "quote"
                if kind == "blockquote"
                else "normal"
            )
            style_def = doc_styles.get(style_key) or {}

            if kind == "h1":
                p = docx_obj.add_heading("", level=1)
            elif kind == "h2":
                p = docx_obj.add_heading("", level=2)
            elif kind == "h3":
                p = docx_obj.add_heading("", level=3)
            elif kind == "ul_li":
                p = docx_obj.add_paragraph(style="List Bullet")
            elif kind == "ol_li":
                p = docx_obj.add_paragraph(style="List Number")
            elif kind == "blockquote":
                p = docx_obj.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.4)
            else:
                p = docx_obj.add_paragraph()
                # Preserve per-paragraph OR document horizontal indentation ruler settings
                left_in = float(blk.get("p_left", doc_indents["left_in"]))
                right_in = float(blk.get("p_right", doc_indents["right_in"]))
                first_in = float(blk.get("p_first", doc_indents["first_line_in"]))
                hang_in = float(blk.get("p_hang", doc_indents["hanging_in"]))
                if hang_in > 0:
                    p.paragraph_format.left_indent = Inches(left_in + hang_in)
                    p.paragraph_format.first_line_indent = Inches(-hang_in)
                else:
                    if left_in > 0:
                        p.paragraph_format.left_indent = Inches(left_in)
                    if first_in > 0:
                        p.paragraph_format.first_line_indent = Inches(first_in)
                if right_in > 0:
                    p.paragraph_format.right_indent = Inches(right_in)

            # Apply per-paragraph or document Tab Stops (OOXML <w:tabs>)
            para_tabs = blk.get("p_tabs") or doc_indents.get("tab_stops") or []
            if isinstance(para_tabs, list) and para_tabs:
                tab_align_map = {
                    "left": WD_TAB_ALIGNMENT.LEFT,
                    "center": WD_TAB_ALIGNMENT.CENTER,
                    "right": WD_TAB_ALIGNMENT.RIGHT,
                }
                for tb in para_tabs:
                    if isinstance(tb, dict) and tb.get("pos_in"):
                        try:
                            p.paragraph_format.tab_stops.add_tab_stop(
                                Inches(float(tb["pos_in"])),
                                tab_align_map.get(str(tb.get("align", "left")), WD_TAB_ALIGNMENT.LEFT),
                            )
                        except Exception:
                            pass

            al = str(blk.get("align", "")).lower()
            if al in align_map:
                p.alignment = align_map[al]
            if style_def.get("line_height"):
                p.paragraph_format.line_spacing = float(style_def["line_height"])
            elif kind in ("p", "ul_li", "ol_li", "blockquote"):
                p.paragraph_format.line_spacing = doc_line_spacing
            if style_def.get("space_before_px") is not None:
                p.paragraph_format.space_before = Pt(round(float(style_def["space_before_px"]) * 0.75, 1))
            if style_def.get("space_after_px") is not None:
                p.paragraph_format.space_after = Pt(round(float(style_def["space_after_px"]) * 0.75, 1))
            if blk.get("keep_with_next"):
                p.paragraph_format.keep_with_next = True
            if blk.get("keep_together"):
                p.paragraph_format.keep_together = True
            if blk.get("widow_control"):
                p.paragraph_format.widow_control = True

            st_rgb = _parse_hex_or_rgb(str(style_def.get("color") or "")) if style_def.get("color") else None

            for r in blk.get("runs", []):
                txt = r["text"]
                if txt == "\n":
                    p.add_run().add_break()
                    continue
                run = p.add_run(txt)
                run.bold = bool(r.get("bold")) or bool(style_def.get("bold"))
                run.italic = bool(r.get("italic")) or bool(style_def.get("italic")) or (kind == "blockquote")
                run.underline = bool(r.get("underline")) or bool(style_def.get("underline"))
                if r.get("strike"):
                    run.font.strike = True
                if r.get("sub"):
                    run.font.subscript = True
                if r.get("sup"):
                    run.font.superscript = True
                col = r.get("color") or st_rgb
                if isinstance(col, tuple) and len(col) == 3:
                    run.font.color.rgb = RGBColor(col[0], col[1], col[2])
                bg_col = r.get("bg_color")
                if isinstance(bg_col, tuple) and len(bg_col) == 3:
                    run.font.highlight_color = _nearest_highlight(bg_col)
                ff = r.get("font_family") or style_def.get("font_family")
                if ff:
                    run.font.name = str(ff)
                fpt = r.get("font_size_pt") or style_def.get("font_size_pt")
                if fpt:
                    run.font.size = Pt(float(fpt))

                rev = r.get("revision")
                if isinstance(rev, dict) and rev.get("kind") in ("ins", "del"):
                    try:
                        from docx.oxml import OxmlElement as _RevEl
                        from docx.oxml.ns import qn as _rev_qn

                        rev_kind = str(rev["kind"])
                        rev_el = _RevEl(f"w:{rev_kind}")
                        rev_el.set(_rev_qn("w:id"), str(rev_id_counter))
                        rev_id_counter += 1
                        rev_el.set(_rev_qn("w:author"), str(rev.get("author") or default_rev_author))
                        rev_el.set(_rev_qn("w:date"), _normalize_ooxml_date(str(rev.get("date") or "")))
                        r_xml = run._r
                        if rev_kind == "del":
                            for t_el in list(r_xml.findall(_rev_qn("w:t"))):
                                del_t = _RevEl("w:delText")
                                del_t.set(_rev_qn("xml:space"), "preserve")
                                del_t.text = t_el.text or ""
                                r_xml.replace(t_el, del_t)
                        p._p.remove(r_xml)
                        rev_el.append(r_xml)
                        p._p.append(rev_el)
                    except Exception:
                        pass

        if footnotes:
            p_div = docx_obj.add_paragraph("─" * 32)
            p_div.paragraph_format.space_before = Pt(14)
            h_fn = docx_obj.add_paragraph()
            r_fn = h_fn.add_run("Footnotes")
            r_fn.bold = True
            r_fn.font.size = Pt(10)
            for idx, fn_text in enumerate(footnotes, start=1):
                pf = docx_obj.add_paragraph()
                rf = pf.add_run(f"{idx}. {fn_text}")
                rf.font.size = Pt(9.5)

        if endnotes:
            roman_vals = ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"))

            def _to_roman(num: int) -> str:
                out_r: list[str] = []
                rem = num
                for val, sym in roman_vals:
                    while rem >= val:
                        out_r.append(sym)
                        rem -= val
                return "".join(out_r) or str(num)

            p_ediv = docx_obj.add_paragraph("─" * 32)
            p_ediv.paragraph_format.space_before = Pt(14)
            h_en = docx_obj.add_paragraph()
            r_en = h_en.add_run("Endnotes")
            r_en.bold = True
            r_en.font.size = Pt(10)
            for idx, en_text in enumerate(endnotes, start=1):
                pe = docx_obj.add_paragraph()
                re_run = pe.add_run(f"{_to_roman(idx)}. {en_text}")
                re_run.font.size = Pt(9.5)

        out = io.BytesIO()
        docx_obj.save(out)
        return out.getvalue(), safe_doc_filename(str(record["title"]), "docx")
