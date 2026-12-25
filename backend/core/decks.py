r"""Juno Slides Pro (`decks`) SQLite storage, freeform slide object engine, and offline `.pptx` export/import.

Strictly enforces rules.md & office_grammar_overhaul_plan.md (Overhaul Phase C):
- 100% offline using `python-pptx` installed inside `.venv`.
- Persists decks, 6 curated presentation themes, transitions, speaker notes, and freeform
  positioned objects (`text`, `image`, `shape`, `table`, `chart`) in `data/juno.db`.
- Auto-migrates Phase 7 legacy slides (`heading`/`subheading`/`body`/`image_filename`) cleanly
  into positioned `elements` so zero existing decks or tests break.
- Exports every object kind to native PowerPoint `.pptx` (including native OOXML tables and
  charts via `CategoryChartData`) and imports `.pptx` files safely, extracting embedded
  pictures to `media/` (never SQLite blobs).
"""

from __future__ import annotations

import io
import json
import re
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from PIL import Image

from .db import JunoDatabase, utc_now_iso
from .documents import DEFAULT_MEDIA_DIR
from .gallery import DEFAULT_GALLERY_DIR

# Preserved 6 core layouts for Phase 7 backward-compatibility
VALID_SLIDE_LAYOUTS = (
    "title",
    "title_body",
    "two_column",
    "image_right",
    "image_full",
    "quote",
)

# Extended layout kinds supported by the Pro Studio (includes blank + kpi_metrics)
ALL_SLIDE_LAYOUTS = VALID_SLIDE_LAYOUTS + ("blank", "kpi_metrics")

VALID_TRANSITIONS = ("none", "fade", "slide", "wipe", "zoom", "morph")
VALID_TRANSITION_EASINGS = (
    "cubic-bezier(0.22, 1, 0.36, 1)",
    "ease-in-out",
    "ease-out",
    "linear",
)
VALID_ELEMENT_ANIMS = ("none", "fade_in", "fly_up", "zoom_in")
VALID_SHAPE_KINDS = ("rect", "rounded", "circle", "line", "arrow", "callout", "triangle", "star", "diamond", "badge", "custom_svg")
VALID_IMAGE_CROP_SHAPES = ("rect", "rounded", "circle", "diamond", "hexagon", "pill", "triangle")
VALID_IMAGE_COLOR_FILTERS = ("none", "grayscale", "warm", "high_contrast", "soft_fade")
_SAFE_SVG_PATH_D_RE = re.compile(r"^[0-9MmLlHhVvCcSsQqTtAaZz.,\s-]+$")

DECK_THEMES: dict[str, dict[str, str]] = {
    "match_juno": {
        "name": "Match Juno Theme",
        "bg": "#0A1329",
        "surface": "#0F2342",
        "ink": "#E8F0FB",
        "muted": "#9FB9D8",
        "accent": "#B9D3EE",
    },
    "juno_night": {
        "name": "Juno Night",
        "bg": "#0A1329",
        "surface": "#112242",
        "ink": "#F1F5F9",
        "muted": "#B9D3EE",
        "accent": "#FF7A3D",
    },
    "swiss_white": {
        "name": "Swiss White",
        "bg": "#F8FAFC",
        "surface": "#FFFFFF",
        "ink": "#111827",
        "muted": "#475569",
        "accent": "#E11D48",
    },
    "editorial_warm": {
        "name": "Editorial Warm",
        "bg": "#FAF6EE",
        "surface": "#F3EBDC",
        "ink": "#292524",
        "muted": "#78716C",
        "accent": "#C2410C",
    },
    "emerald_exec": {
        "name": "Emerald Executive",
        "bg": "#06281E",
        "surface": "#0B3B2D",
        "ink": "#ECFDF5",
        "muted": "#A7F3D0",
        "accent": "#F59E0B",
    },
    "monochrome_noir": {
        "name": "Monochrome Noir",
        "bg": "#09090B",
        "surface": "#18181B",
        "ink": "#FAFAFA",
        "muted": "#A1A1AA",
        "accent": "#E4E4E7",
    },
    "gradient_prism": {
        "name": "Gradient Prism",
        "bg": "#1E1B4B",
        "surface": "#2E1065",
        "ink": "#EEF2FF",
        "muted": "#C7D2FE",
        "accent": "#38BDF8",
    },
}

JUNO_THEME_PALETTES: dict[str, dict[str, str]] = {
    "paul": {"name": "Paul's Blue", "bg": "#0A1329", "surface": "#0F2342", "ink": "#E8F0FB", "muted": "#9FB9D8", "accent": "#B9D3EE"},
    "warm": {"name": "Warm Hue", "bg": "#151236", "surface": "#221C5A", "ink": "#FFF1DE", "muted": "#D6BCCB", "accent": "#F8B255"},
    "golden": {"name": "Golden Shadows", "bg": "#070A47", "surface": "#10146E", "ink": "#FFF0C2", "muted": "#DCCB92", "accent": "#F7BA25"},
    "far": {"name": "Far Side", "bg": "#12101C", "surface": "#1D1B33", "ink": "#E9E6F5", "muted": "#AAA7C9", "accent": "#F2B04E"},
    "cool": {"name": "Cool Ambient", "bg": "#0E1030", "surface": "#181B4A", "ink": "#E9ECFF", "muted": "#AEB4E8", "accent": "#B6C0FF"},
    "sill": {"name": "Window Sill", "bg": "#9EB4CC", "surface": "#B6CBE0", "ink": "#102033", "muted": "#293D54", "accent": "#164E82"},
    "paris": {"name": "Raining Paris", "bg": "#070C17", "surface": "#13233B", "ink": "#E8F2FC", "muted": "#94AFD0", "accent": "#82CCFC"},
    "mirage": {"name": "Sleep Mirage", "bg": "#0B0B0D", "surface": "#17171A", "ink": "#F0F0ED", "muted": "#9E9EA6", "accent": "#E4E4DF"},
    "lantern": {"name": "Japanese Lantern", "bg": "#110A06", "surface": "#21150E", "ink": "#F2E3CE", "muted": "#BFA082", "accent": "#D9883D"},
    "cherry": {"name": "Cherry Bough", "bg": "#1A0C13", "surface": "#2D1521", "ink": "#FFF0EB", "muted": "#E0B0B8", "accent": "#FFBA8C"},
}


def _rgb_luminance(rgb: tuple[int, int, int]) -> float:
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255.0


VALID_DECK_THEMES = tuple(DECK_THEMES.keys())

DECKS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS decks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'Untitled Deck',
    dialect TEXT NOT NULL DEFAULT 'en-US' CHECK (dialect IN ('en-US', 'en-GB')),
    theme_preset TEXT NOT NULL DEFAULT 'juno_night',
    slides_json TEXT NOT NULL DEFAULT '[]',
    slide_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_decks_updated ON decks(updated_at DESC, id DESC);
"""

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")
_HEX_RE = re.compile(r"^#([0-9a-fA-F]{6})$")
_FONT_FAMILY_DISALLOWED_RE = re.compile(r"[^A-Za-z0-9 _,-]+")
_FONT_CSS_BREAK_RE = re.compile(r"[;{}<>\\]|url\s*\(|expression\s*\(|javascript:", re.IGNORECASE)


def _sanitize_font_family(raw: Any, default: str = "Segoe UI") -> str:
    """Strictly allowlist font family characters to prevent CSS property injection."""
    text = str(raw or "").strip()
    if not text:
        return default
    # Truncate at any CSS injection delimiter/token before allowlist filtering
    m = _FONT_CSS_BREAK_RE.search(text)
    if m:
        text = text[: m.start()]
    cleaned = _FONT_FAMILY_DISALLOWED_RE.sub("", text)
    parts = [" ".join(seg.split()) for seg in cleaned.split(",")]
    parts = [p for p in parts if p]
    if not parts:
        return default
    return ", ".join(parts)[:100]


def safe_pptx_filename(title: str) -> str:
    base = _SAFE_FILENAME_RE.sub("", (title or "Untitled Deck").strip()).strip(" .")
    if not base:
        base = "Untitled Deck"
    return f"{base[:80]}.pptx"


def _sanitize_asset_filename(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        return ""
    base = Path(cleaned).name
    if base in ("", ".", "..") or "/" in cleaned or "\\" in cleaned:
        return ""
    return base


def _clamp(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, round(num, 2)))


_HEX_COLOR_STRICT_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGB_COLOR_STRICT_RE = re.compile(
    r"^rgba?\(\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\s*,\s*(?:0|1|0?\.\d+))?\s*\)$"
)
_UNSAFE_CSS_GRADIENT_RE = re.compile(r"[;{}<>\\]|url\s*\(|expression\s*\(|javascript:", re.IGNORECASE)
_LOCAL_ASSET_URL_RE = re.compile(r"^/(?:gallery|media)/[A-Za-z0-9._%-]+$")

VALID_HF_ZONES = (
    "header_left",
    "header_center",
    "header_right",
    "footer_left",
    "footer_center",
    "footer_right",
)

DEFAULT_SLIDE_HEADER_FOOTER: dict[str, Any] = {
    "header_left": "",
    "header_center": "",
    "header_right": "",
    "footer_left": "",
    "footer_center": "",
    "footer_right": "",
    "show_date": False,
    "date_mode": "auto",
    "fixed_date": "",
    "date_zone": "footer_left",
    "show_slide_number": False,
    "slide_num_format": "slash",  # "plain" | "slash" | "slide_x_of_y"
    "slide_num_start": 1,
    "slide_num_zone": "footer_right",
    "dont_show_on_title": True,
    "font_family": "",
    "font_size": 11,
    "color": "",
    "opacity": 0.78,
    "header_divider": False,
    "footer_divider": False,
}

DEFAULT_SLIDE_MASTER: dict[str, Any] = {
    "logo_url": "",
    "logo_position": "top_right",  # "top_left" | "top_right" | "bottom_left" | "bottom_right"
    "logo_height_px": 30,
    "accent_bar_position": "none",  # "none" | "top" | "bottom" | "left"
    "accent_bar_color": "",
    "accent_bar_thickness_px": 6,
    "title_font_family": "",
    "body_font_family": "",
    "title_color": "",
    "body_color": "",
    "header_y_pct": 2.5,
    "footer_y_pct": 92.5,
}


def _sanitize_local_asset_url(raw: Any) -> str:
    cleaned = str(raw or "").strip()
    if not cleaned or ".." in cleaned or "\\" in cleaned or "\x00" in cleaned:
        return ""
    return cleaned if _LOCAL_ASSET_URL_RE.match(cleaned) else ""


def _normalize_slide_header_footer(raw: Any, *, partial: bool = False) -> dict[str, Any]:
    src = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {} if partial else dict(DEFAULT_SLIDE_HEADER_FOOTER)
    for k in VALID_HF_ZONES:
        if k in src and src[k] is not None:
            out[k] = str(src[k]).replace("\x00", "")[:200]
    if "show_date" in src or not partial:
        out["show_date"] = bool(src.get("show_date", DEFAULT_SLIDE_HEADER_FOOTER["show_date"]))
    if "date_mode" in src or not partial:
        dm = str(src.get("date_mode") or "auto").strip().lower()
        out["date_mode"] = "fixed" if dm == "fixed" else "auto"
    if "fixed_date" in src or not partial:
        out["fixed_date"] = str(src.get("fixed_date") or "").replace("\x00", "")[:80]
    if "date_zone" in src or not partial:
        dz = str(src.get("date_zone") or "footer_left").strip().lower()
        out["date_zone"] = dz if dz in VALID_HF_ZONES else "footer_left"
    if "show_slide_number" in src or not partial:
        out["show_slide_number"] = bool(src.get("show_slide_number", DEFAULT_SLIDE_HEADER_FOOTER["show_slide_number"]))
    if "slide_num_format" in src or not partial:
        sf = str(src.get("slide_num_format") or "slash").strip().lower()
        out["slide_num_format"] = sf if sf in ("plain", "slash", "slide_x_of_y") else "slash"
    if "slide_num_start" in src or not partial:
        try:
            out["slide_num_start"] = max(0, min(999, int(src.get("slide_num_start", 1))))
        except (TypeError, ValueError):
            out["slide_num_start"] = 1
    if "slide_num_zone" in src or not partial:
        sz = str(src.get("slide_num_zone") or "footer_right").strip().lower()
        out["slide_num_zone"] = sz if sz in VALID_HF_ZONES else "footer_right"
    if "dont_show_on_title" in src or not partial:
        out["dont_show_on_title"] = bool(src.get("dont_show_on_title", True))
    if "font_family" in src or not partial:
        ff_raw = str(src.get("font_family") or "").strip()
        out["font_family"] = _sanitize_font_family(ff_raw, "") if ff_raw else ""
    if "font_size" in src or not partial:
        out["font_size"] = int(_clamp(src.get("font_size"), 8, 18, 11))
    if "color" in src or not partial:
        c = _sanitize_css_color(src.get("color", ""), "")
        out["color"] = "" if c == "transparent" else c
    if "opacity" in src or not partial:
        out["opacity"] = _clamp(src.get("opacity"), 0.25, 1.0, 0.78)
    if "header_divider" in src or not partial:
        out["header_divider"] = bool(src.get("header_divider", False))
    if "footer_divider" in src or not partial:
        out["footer_divider"] = bool(src.get("footer_divider", False))
    return out


def _normalize_slide_master(raw: Any) -> dict[str, Any]:
    src = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULT_SLIDE_MASTER)
    out["logo_url"] = _sanitize_local_asset_url(src.get("logo_url", ""))
    lpos = str(src.get("logo_position") or "top_right").strip().lower()
    out["logo_position"] = lpos if lpos in ("top_left", "top_right", "bottom_left", "bottom_right") else "top_right"
    out["logo_height_px"] = int(_clamp(src.get("logo_height_px"), 18, 64, 30))
    bpos = str(src.get("accent_bar_position") or "none").strip().lower()
    out["accent_bar_position"] = bpos if bpos in ("none", "top", "bottom", "left") else "none"
    bc = _sanitize_css_color(src.get("accent_bar_color", ""), "")
    out["accent_bar_color"] = "" if bc == "transparent" else bc
    out["accent_bar_thickness_px"] = int(_clamp(src.get("accent_bar_thickness_px"), 2, 16, 6))
    tff = str(src.get("title_font_family") or "").strip()
    out["title_font_family"] = _sanitize_font_family(tff, "") if tff else ""
    bff = str(src.get("body_font_family") or "").strip()
    out["body_font_family"] = _sanitize_font_family(bff, "") if bff else ""
    tc = _sanitize_css_color(src.get("title_color", ""), "")
    out["title_color"] = "" if tc == "transparent" else tc
    bdc = _sanitize_css_color(src.get("body_color", ""), "")
    out["body_color"] = "" if bdc == "transparent" else bdc
    out["header_y_pct"] = _clamp(src.get("header_y_pct"), 1.5, 10.0, 2.5)
    out["footer_y_pct"] = _clamp(src.get("footer_y_pct"), 88.0, 96.0, 92.5)
    return out


def _normalize_deck_meta(raw: Any) -> dict[str, Any]:
    src = raw if isinstance(raw, dict) else {}
    sections_in = src.get("sections")
    clean_sections: list[dict[str, Any]] = []
    if isinstance(sections_in, list):
        for sec in sections_in[:60]:
            if not isinstance(sec, dict):
                continue
            sid = str(sec.get("id") or "").strip()[:64]
            title = str(sec.get("title") or "").strip()[:120]
            start_id = str(sec.get("startSlideId") or "").strip()[:64]
            if sid and start_id:
                clean_sections.append(
                    {
                        "id": sid,
                        "title": title or "Section",
                        "startSlideId": start_id,
                        "collapsed": bool(sec.get("collapsed", False)),
                    }
                )
    custom_shows_in = src.get("customShows")
    clean_shows: list[dict[str, Any]] = []
    if isinstance(custom_shows_in, list):
        for sh in custom_shows_in[:40]:
            if not isinstance(sh, dict):
                continue
            sh_id = str(sh.get("id") or "").strip()[:64]
            sh_name = str(sh.get("name") or "").strip()[:120]
            raw_sids = sh.get("slideIds")
            sids = (
                [str(x).strip()[:64] for x in raw_sids[:200] if str(x).strip()]
                if isinstance(raw_sids, list)
                else []
            )
            if sh_id and sh_name:
                clean_shows.append({"id": sh_id, "name": sh_name, "slideIds": sids})
    return {
        "headerFooter": _normalize_slide_header_footer(src.get("headerFooter")),
        "slideMaster": _normalize_slide_master(src.get("slideMaster")),
        "sections": clean_sections,
        "customShows": clean_shows,
        "summaryZoomSlideId": str(src.get("summaryZoomSlideId") or "").strip()[:64],
    }


def _sanitize_css_color(raw: Any, fallback: str = "") -> str:
    """Allow only strict hex, transparent, or numeric rgb()/rgba() color strings."""
    cleaned = str(raw or "").strip()
    if not cleaned or len(cleaned) > 64:
        return fallback
    if cleaned.lower() == "transparent":
        return "transparent"
    if _HEX_COLOR_STRICT_RE.match(cleaned) or _RGB_COLOR_STRICT_RE.match(cleaned):
        return cleaned
    return fallback


def _sanitize_css_gradient(raw: Any) -> str:
    cleaned = str(raw or "").strip()
    if not cleaned or len(cleaned) > 256 or _UNSAFE_CSS_GRADIENT_RE.search(cleaned):
        return ""
    return cleaned


def _hex_to_rgb_tuple(color: str, fallback: tuple[int, int, int] = (241, 245, 249)) -> tuple[int, int, int]:
    m = _HEX_RE.match((color or "").strip())
    if not m:
        return fallback
    hx = m.group(1)
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def _sanitize_web_embed_url(raw: str) -> str:
    """Allow only http:// and https:// URLs with a valid host (reject javascript:/file:/data:)."""
    cleaned = (raw or "").strip()
    if not cleaned or len(cleaned) > 2048:
        return ""
    try:
        parsed = urlparse(cleaned)
    except Exception:
        return ""
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return cleaned


def normalize_element(raw: dict[str, Any], index: int = 0) -> dict[str, Any]:
    """Normalize a positioned freeform slide object (`text|image|shape|table|chart|web_embed|connector|equation|media`)."""
    kind = str(raw.get("kind", "text")).strip().lower()
    if kind not in ("text", "image", "shape", "table", "chart", "web_embed", "connector", "equation", "media"):
        kind = "text"

    el_id = str(raw.get("id") or f"el_{index + 1}_{uuid.uuid4().hex[:6]}")
    morph_id = str(raw.get("morph_id") or el_id).strip()[:64] or el_id
    label = str(raw.get("label") or "").strip()[:80]

    base: dict[str, Any] = {
        "id": el_id,
        "morph_id": morph_id,
        "label": label,
        "kind": kind,
        "x": _clamp(raw.get("x"), -10.0, 98.0, 8.0),
        "y": _clamp(raw.get("y"), -10.0, 98.0, 12.0),
        "w": _clamp(raw.get("w"), 3.0, 100.0, 40.0),
        "h": _clamp(raw.get("h"), 3.0, 100.0, 18.0),
        "z": int(_clamp(raw.get("z"), 0, 500, index + 1)),
        "rotation": _clamp(raw.get("rotation"), -360.0, 360.0, 0.0),
        "flip_h": bool(raw.get("flip_h", False)),
        "flip_v": bool(raw.get("flip_v", False)),
        "opacity": _clamp(raw.get("opacity"), 0.05, 1.0, 1.0),
        "locked": bool(raw.get("locked", False)),
        "shadow": bool(raw.get("shadow", False)),
        "anim": str(raw.get("anim", "none")).lower() if str(raw.get("anim", "none")).lower() in VALID_ELEMENT_ANIMS else "none",
        "anim_order": int(_clamp(raw.get("anim_order"), 0, 20, 0)),
    }
    raw_mp = raw.get("motion_path") or raw.get("motionPath")
    if isinstance(raw_mp, dict):
        mp_kind = str(raw_mp.get("kind") or "none").strip().lower()
        if mp_kind in ("line", "arc", "loop"):
            base["motion_path"] = {
                "kind": mp_kind,
                "dxPct": round(_clamp(raw_mp.get("dxPct"), -90.0, 90.0, 22.0), 1),
                "dyPct": round(_clamp(raw_mp.get("dyPct"), -90.0, 90.0, -10.0), 1),
            }

    if kind == "text":
        align = str(raw.get("align", "left")).lower()
        if align not in ("left", "center", "right"):
            align = "left"
        base.update(
            {
                "text": str(raw.get("text", "")),
                "font_family": _sanitize_font_family(raw.get("font_family", "Segoe UI")),
                "font_size": int(_clamp(raw.get("font_size"), 8, 96, 20)),
                "line_height": _clamp(raw.get("line_height"), 1.0, 2.2, 1.28),
                "bold": bool(raw.get("bold", False)),
                "italic": bool(raw.get("italic", False)),
                "underline": bool(raw.get("underline", False)),
                "color": _sanitize_css_color(raw.get("color", ""), ""),
                "bg_color": _sanitize_css_color(raw.get("bg_color", ""), ""),
                "align": align,
                "bullets": bool(raw.get("bullets", False)),
                "auto_fit": bool(raw.get("auto_fit", False)),
                "role": str(raw.get("role", "")),
            }
        )
    elif kind == "image":
        src_kind = str(raw.get("src_kind", "gallery")).lower()
        if src_kind not in ("gallery", "media"):
            src_kind = "gallery"
        fit = str(raw.get("fit", "contain")).lower()
        if fit not in ("contain", "cover"):
            fit = "contain"
        cshape = str(raw.get("crop_shape", "rect")).strip().lower()
        if cshape not in VALID_IMAGE_CROP_SHAPES:
            cshape = "rect"
        cfilt = str(raw.get("color_filter", "none")).strip().lower()
        if cfilt not in VALID_IMAGE_COLOR_FILTERS:
            cfilt = "none"
        alt_txt = str(raw.get("alt_text", "")).replace("\x00", "").strip()[:240]
        base.update(
            {
                "src_kind": src_kind,
                "filename": _sanitize_asset_filename(str(raw.get("filename", ""))),
                "fit": fit,
                "radius": int(_clamp(raw.get("radius"), 0, 48, 8)),
                "crop_shape": cshape,
                "color_filter": cfilt,
                "alt_text": alt_txt,
            }
        )
    elif kind == "shape":
        shape_kind = str(raw.get("shape_kind", "rounded")).lower()
        if shape_kind not in VALID_SHAPE_KINDS:
            shape_kind = "rounded"
        raw_icon = str(raw.get("icon_id", "")).strip().lower()
        icon_id = raw_icon if re.match(r"^[a-z0-9-]{1,32}$", raw_icon) else ""
        merge_op = str(raw.get("merge_op", "")).strip().lower()
        if merge_op not in ("combine", "union", "subtract", "intersect"):
            merge_op = ""
        raw_paths = raw.get("svg_paths")
        clean_paths: list[dict[str, str]] = []
        if isinstance(raw_paths, list):
            for pitem in raw_paths[:16]:
                if isinstance(pitem, dict):
                    d_str = str(pitem.get("d") or "").strip()[:1200]
                    if d_str and _SAFE_SVG_PATH_D_RE.match(d_str):
                        op_str = str(pitem.get("op") or "add").strip().lower()
                        clean_paths.append(
                            {"d": d_str, "op": op_str if op_str in ("add", "sub", "int") else "add"}
                        )
        base.update(
            {
                "shape_kind": shape_kind,
                "fill": _sanitize_css_color(raw.get("fill", "#1E3A5F"), "#1E3A5F"),
                "stroke": _sanitize_css_color(raw.get("stroke", "#FF7A3D"), "#FF7A3D"),
                "stroke_width": int(_clamp(raw.get("stroke_width"), 0, 12, 2)),
                "text": str(raw.get("text", "")),
                "text_color": _sanitize_css_color(raw.get("text_color", "#F8FAFC"), "#F8FAFC"),
                "font_size": int(_clamp(raw.get("font_size"), 10, 48, 16)),
                **({"icon_id": icon_id} if icon_id else {}),
                **({"merge_op": merge_op} if merge_op else {}),
                **({"svg_paths": clean_paths} if clean_paths else {}),
            }
        )
    elif kind == "table":
        raw_rows = raw.get("rows")
        rows: list[list[str]] = []
        if isinstance(raw_rows, list):
            for r in raw_rows[:20]:
                if isinstance(r, list):
                    rows.append([str(c) for c in r[:12]])
        if not rows:
            rows = [["Metric", "Q3", "Q4"], ["Revenue", "$42K", "$58K"], ["Users", "1,240", "1,890"]]
        max_cols = max(len(r) for r in rows)
        rows = [r + [""] * (max_cols - len(r)) for r in rows]
        base.update(
            {
                "rows": rows,
                "header_row": bool(raw.get("header_row", True)),
                "accent_color": _sanitize_css_color(raw.get("accent_color", "#FF7A3D"), "#FF7A3D"),
            }
        )
    elif kind == "equation":
        eq_text = str(raw.get("text") or raw.get("formula") or "").replace("\x00", "").strip()[:600]
        base.update(
            {
                "text": eq_text,
                "formula": eq_text,
                "font_size": int(_clamp(raw.get("font_size"), 12, 72, 26)),
                "color": _sanitize_css_color(raw.get("color", ""), ""),
                "bg_color": _sanitize_css_color(raw.get("bg_color", ""), ""),
            }
        )
    elif kind == "media":
        mk = str(raw.get("media_kind") or "video").strip().lower()
        base.update(
            {
                "media_kind": "audio" if mk == "audio" else "video",
                "title": str(raw.get("title") or "Local Media").replace("\x00", "").strip()[:120],
                "filename": _sanitize_asset_filename(str(raw.get("filename") or raw.get("ref") or "")),
                "autoplay": bool(raw.get("autoplay", False)),
                "loop": bool(raw.get("loop", False)),
                "muted": bool(raw.get("muted", False)),
            }
        )
    elif kind == "chart":
        chart_type = str(raw.get("chart_type", "bar")).lower()
        if chart_type not in ("bar", "line", "pie", "donut"):
            chart_type = "bar"
        labels = raw.get("labels")
        values = raw.get("values")
        norm_labels = [str(x) for x in labels[:16]] if isinstance(labels, list) and labels else ["Q1", "Q2", "Q3", "Q4"]
        norm_values: list[float] = []
        if isinstance(values, list) and values:
            for v in values[: len(norm_labels)]:
                try:
                    norm_values.append(round(float(v), 2))
                except (TypeError, ValueError):
                    norm_values.append(0.0)
        while len(norm_values) < len(norm_labels):
            norm_values.append(10.0)
        base.update(
            {
                "chart_type": chart_type,
                "title": str(raw.get("title", "Quarterly Growth")),
                "labels": norm_labels,
                "values": norm_values[: len(norm_labels)],
                "color": _sanitize_css_color(raw.get("color", "#FF7A3D"), "#FF7A3D"),
            }
        )
    elif kind == "web_embed":
        safe_url = _sanitize_web_embed_url(str(raw.get("url", "")))
        base.update(
            {
                "url": safe_url,
                "title": str(raw.get("title", "")).strip()[:120] or (urlparse(safe_url).netloc if safe_url else "Live Web Embed"),
                "zoom": _clamp(raw.get("zoom"), 0.5, 1.25, 1.0),
                "interactive": bool(raw.get("interactive", False)),
            }
        )
    elif kind == "connector":
        cstyle = str(raw.get("connector_style", "straight")).strip().lower()
        if cstyle not in ("straight", "elbow", "curved"):
            cstyle = "straight"
        sp = str(raw.get("start_port", "right")).strip().lower()
        if sp not in ("top", "right", "bottom", "left"):
            sp = "right"
        ep = str(raw.get("end_port", "left")).strip().lower()
        if ep not in ("top", "right", "bottom", "left"):
            ep = "left"
        base.update(
            {
                "connector_style": cstyle,
                "start_el_id": str(raw.get("start_el_id") or "").strip()[:64],
                "start_port": sp,
                "end_el_id": str(raw.get("end_el_id") or "").strip()[:64],
                "end_port": ep,
                "x1": _clamp(raw.get("x1"), -120.0, 220.0, 20.0),
                "y1": _clamp(raw.get("y1"), -120.0, 220.0, 50.0),
                "x2": _clamp(raw.get("x2"), -120.0, 220.0, 60.0),
                "y2": _clamp(raw.get("y2"), -120.0, 220.0, 50.0),
                "stroke": _sanitize_css_color(raw.get("stroke", "#FF7A3D"), "#FF7A3D"),
                "stroke_width": int(_clamp(raw.get("stroke_width"), 1, 10, 3)),
                "arrow_end": bool(raw.get("arrow_end", True)),
                "arrow_start": bool(raw.get("arrow_start", False)),
                "dashed": bool(raw.get("dashed", False)),
            }
        )

    return base


def _legacy_slide_to_elements(slide: dict[str, Any]) -> list[dict[str, Any]]:
    """Auto-migrate Phase 7 field-based slide content into positioned Pro `elements`."""
    layout = slide.get("layout", "title_body")
    heading = str(slide.get("heading", ""))
    subheading = str(slide.get("subheading", ""))
    body = str(slide.get("body", ""))
    body_right = str(slide.get("body_right", ""))
    img = _sanitize_asset_filename(str(slide.get("image_filename", "")))

    els: list[dict[str, Any]] = []
    if layout == "blank":
        return els

    if layout == "title":
        if heading:
            els.append(
                normalize_element(
                    {
                        "id": "el_heading",
                        "kind": "text",
                        "role": "heading",
                        "x": 8,
                        "y": 28,
                        "w": 84,
                        "h": 22,
                        "text": heading,
                        "font_family": "Georgia",
                        "font_size": 44,
                        "bold": True,
                        "align": "center",
                    },
                    0,
                )
            )
        if subheading or body:
            els.append(
                normalize_element(
                    {
                        "id": "el_sub",
                        "kind": "text",
                        "role": "subheading",
                        "x": 12,
                        "y": 53,
                        "w": 76,
                        "h": 15,
                        "text": subheading or body,
                        "font_family": "Segoe UI",
                        "font_size": 20,
                        "align": "center",
                    },
                    1,
                )
            )
    elif layout == "two_column":
        if heading:
            els.append(
                normalize_element(
                    {
                        "id": "el_heading",
                        "kind": "text",
                        "role": "heading",
                        "x": 6,
                        "y": 8,
                        "w": 88,
                        "h": 13,
                        "text": heading,
                        "font_family": "Georgia",
                        "font_size": 32,
                        "bold": True,
                    },
                    0,
                )
            )
        if subheading:
            els.append(
                normalize_element(
                    {
                        "id": "el_sub",
                        "kind": "text",
                        "role": "subheading",
                        "x": 6,
                        "y": 20,
                        "w": 88,
                        "h": 7,
                        "text": subheading,
                        "font_size": 15,
                    },
                    1,
                )
            )
        els.append(
            normalize_element(
                {
                    "id": "el_body_l",
                    "kind": "text",
                    "role": "body",
                    "x": 6,
                    "y": 29,
                    "w": 42,
                    "h": 60,
                    "text": body,
                    "font_size": 18,
                    "bullets": True,
                },
                2,
            )
        )
        els.append(
            normalize_element(
                {
                    "id": "el_body_r",
                    "kind": "text",
                    "role": "body_right",
                    "x": 52,
                    "y": 29,
                    "w": 42,
                    "h": 60,
                    "text": body_right,
                    "font_size": 18,
                    "bullets": True,
                },
                3,
            )
        )
    elif layout == "image_right":
        if heading:
            els.append(
                normalize_element(
                    {
                        "id": "el_heading",
                        "kind": "text",
                        "role": "heading",
                        "x": 6,
                        "y": 8,
                        "w": 47,
                        "h": 13,
                        "text": heading,
                        "font_family": "Georgia",
                        "font_size": 30,
                        "bold": True,
                    },
                    0,
                )
            )
        if subheading:
            els.append(
                normalize_element(
                    {
                        "id": "el_sub",
                        "kind": "text",
                        "role": "subheading",
                        "x": 6,
                        "y": 21,
                        "w": 47,
                        "h": 7,
                        "text": subheading,
                        "font_size": 15,
                    },
                    1,
                )
            )
        if body:
            els.append(
                normalize_element(
                    {
                        "id": "el_body",
                        "kind": "text",
                        "role": "body",
                        "x": 6,
                        "y": 30,
                        "w": 46,
                        "h": 58,
                        "text": body,
                        "font_size": 18,
                        "bullets": True,
                    },
                    2,
                )
            )
        if img:
            els.append(
                normalize_element(
                    {
                        "id": "el_img",
                        "kind": "image",
                        "x": 54,
                        "y": 12,
                        "w": 40,
                        "h": 76,
                        "src_kind": "gallery",
                        "filename": img,
                        "fit": "contain",
                        "radius": 10,
                    },
                    3,
                )
            )
    elif layout == "image_full":
        if img:
            els.append(
                normalize_element(
                    {
                        "id": "el_img",
                        "kind": "image",
                        "x": 5,
                        "y": 6,
                        "w": 90,
                        "h": 72,
                        "src_kind": "gallery",
                        "filename": img,
                        "fit": "contain",
                        "radius": 10,
                    },
                    0,
                )
            )
        if heading:
            els.append(
                normalize_element(
                    {
                        "id": "el_heading",
                        "kind": "text",
                        "role": "heading",
                        "x": 6,
                        "y": 81,
                        "w": 88,
                        "h": 10,
                        "text": heading,
                        "font_family": "Georgia",
                        "font_size": 24,
                        "bold": True,
                        "align": "center",
                    },
                    1,
                )
            )
        if subheading or body:
            els.append(
                normalize_element(
                    {
                        "id": "el_sub",
                        "kind": "text",
                        "role": "subheading",
                        "x": 8,
                        "y": 90,
                        "w": 84,
                        "h": 7,
                        "text": subheading or body,
                        "font_size": 14,
                        "align": "center",
                    },
                    2,
                )
            )
    elif layout == "quote":
        quote_text = heading or body
        if quote_text:
            els.append(
                normalize_element(
                    {
                        "id": "el_heading",
                        "kind": "text",
                        "role": "heading",
                        "x": 10,
                        "y": 24,
                        "w": 80,
                        "h": 36,
                        "text": f"“{quote_text}”",
                        "font_family": "Georgia",
                        "font_size": 34,
                        "italic": True,
                        "align": "center",
                    },
                    0,
                )
            )
        attrib = subheading or (body if heading else "")
        if attrib:
            els.append(
                normalize_element(
                    {
                        "id": "el_sub",
                        "kind": "text",
                        "role": "subheading",
                        "x": 14,
                        "y": 64,
                        "w": 72,
                        "h": 12,
                        "text": f"— {attrib}",
                        "font_size": 18,
                        "align": "center",
                    },
                    1,
                )
            )
    elif layout == "kpi_metrics":
        els.append(
            normalize_element(
                {
                    "id": "el_heading",
                    "kind": "text",
                    "role": "heading",
                    "x": 6,
                    "y": 8,
                    "w": 88,
                    "h": 12,
                    "text": heading or "Key Metrics",
                    "font_family": "Georgia",
                    "font_size": 32,
                    "bold": True,
                },
                0,
            )
        )
        els.append(
            normalize_element(
                {
                    "id": "el_chart",
                    "kind": "chart",
                    "x": 6,
                    "y": 24,
                    "w": 52,
                    "h": 64,
                    "chart_type": "bar",
                    "title": "Quarterly Trajectory",
                    "labels": ["Q1", "Q2", "Q3", "Q4"],
                    "values": [24, 38, 52, 76],
                    "color": "#FF7A3D",
                },
                1,
            )
        )
        els.append(
            normalize_element(
                {
                    "id": "el_tbl",
                    "kind": "table",
                    "x": 61,
                    "y": 28,
                    "w": 33,
                    "h": 54,
                    "rows": [["KPI", "Result"], ["Velocity", "+42%"], ["Uptime", "100%"], ["Offline", "Yes"]],
                    "header_row": True,
                    "accent_color": "#FF7A3D",
                },
                2,
            )
        )
    else:  # title_body
        if heading:
            els.append(
                normalize_element(
                    {
                        "id": "el_heading",
                        "kind": "text",
                        "role": "heading",
                        "x": 6,
                        "y": 9,
                        "w": 88,
                        "h": 13,
                        "text": heading,
                        "font_family": "Georgia",
                        "font_size": 32,
                        "bold": True,
                    },
                    0,
                )
            )
        if subheading:
            els.append(
                normalize_element(
                    {
                        "id": "el_sub",
                        "kind": "text",
                        "role": "subheading",
                        "x": 6,
                        "y": 21,
                        "w": 88,
                        "h": 7,
                        "text": subheading,
                        "font_size": 15,
                    },
                    1,
                )
            )
        if body:
            els.append(
                normalize_element(
                    {
                        "id": "el_body",
                        "kind": "text",
                        "role": "body",
                        "x": 6,
                        "y": 30,
                        "w": 88,
                        "h": 58,
                        "text": body,
                        "font_size": 20,
                        "bullets": True,
                    },
                    2,
                )
            )

    return els


def normalize_slide(raw: dict[str, Any], index: int = 0) -> dict[str, Any]:
    layout = str(raw.get("layout", "title_body")).strip()
    if layout not in ALL_SLIDE_LAYOUTS:
        layout = "title_body"
    slide_id = str(raw.get("id") or f"s{index + 1}_{uuid.uuid4().hex[:6]}")
    transition = str(raw.get("transition", "fade")).strip().lower()
    if transition not in VALID_TRANSITIONS:
        transition = "fade"
    transition_ms = int(_clamp(raw.get("transition_ms"), 150, 2000, 420))
    transition_easing = str(raw.get("transition_easing", "cubic-bezier(0.22, 1, 0.36, 1)")).strip()
    if transition_easing not in VALID_TRANSITION_EASINGS:
        transition_easing = "cubic-bezier(0.22, 1, 0.36, 1)"

    raw_bg = raw.get("background")
    if isinstance(raw_bg, dict):
        background = {
            "color": _sanitize_css_color(raw_bg.get("color", ""), ""),
            "gradient": _sanitize_css_gradient(raw_bg.get("gradient", "")),
            "image_filename": _sanitize_asset_filename(str(raw_bg.get("image_filename", ""))),
        }
    else:
        background = {"color": "", "gradient": "", "image_filename": ""}

    base_slide: dict[str, Any] = {
        "id": slide_id,
        "layout": layout,
        "heading": str(raw.get("heading", "")),
        "subheading": str(raw.get("subheading", "")),
        "body": str(raw.get("body", "")),
        "body_right": str(raw.get("body_right", "")),
        "image_filename": _sanitize_asset_filename(str(raw.get("image_filename", ""))),
        "notes": str(raw.get("notes", "")),
        "background": background,
        "transition": transition,
        "transition_ms": transition_ms,
        "transition_easing": transition_easing,
        "hidden": bool(raw.get("hidden", False)),
        "show_slide_number": bool(raw.get("show_slide_number", False)),
        "footer_text": str(raw.get("footer_text", "")),
        "hide_master_graphics": bool(raw.get("hide_master_graphics", False)),
        "section_name": str(raw.get("section_name", "")).strip()[:120],
        "header_footer_override": (
            _normalize_slide_header_footer(raw.get("header_footer_override"), partial=True)
            if isinstance(raw.get("header_footer_override"), dict) and len(raw.get("header_footer_override") or {}) > 0
            else None
        ),
    }

    raw_elements = raw.get("elements")
    if isinstance(raw_elements, list) and len(raw_elements) > 0:
        elements = [normalize_element(e, i) for i, e in enumerate(raw_elements) if isinstance(e, dict)]
    elif isinstance(raw_elements, list) and layout == "blank":
        elements = []
    else:
        elements = _legacy_slide_to_elements(base_slide)

    # Keep `heading` synced with the primary text element for thumbnail titles
    if not base_slide["heading"]:
        for el in elements:
            if el["kind"] == "text" and el.get("text", "").strip():
                base_slide["heading"] = el["text"].splitlines()[0][:80]
                break

    base_slide["elements"] = elements
    return base_slide


def default_starter_slides(title: str = "Untitled Deck") -> list[dict[str, Any]]:
    return [
        normalize_slide(
            {
                "id": "s1",
                "layout": "title",
                "heading": title or "Untitled Deck",
                "subheading": "Offline Presentation · Built in Juno Slides Pro",
                "body": "",
                "notes": "Welcome everyone. Use arrow keys or Space in Presenter Mode, toggle Laser Pointer with L.",
                "transition": "fade",
            },
            0,
        ),
        normalize_slide(
            {
                "id": "s2",
                "layout": "kpi_metrics",
                "heading": "Executive Highlights",
                "subheading": "Local-First Workflow",
                "notes": "Highlight the live interactive chart and table — both export natively to PowerPoint .pptx.",
                "transition": "slide",
            },
            1,
        ),
    ]


def _row_to_deck(row: Any) -> dict[str, Any]:
    d = dict(row)
    try:
        raw_slides = json.loads(d.pop("slides_json", "[]"))
        if not isinstance(raw_slides, list):
            raw_slides = []
    except Exception:
        raw_slides = []
    slides = [normalize_slide(s, idx) for idx, s in enumerate(raw_slides) if isinstance(s, dict)]
    d["slides"] = slides
    d["slide_count"] = len(slides)
    try:
        raw_meta = json.loads(d.pop("deck_meta_json", "{}"))
    except Exception:
        raw_meta = {}
    d["deck_meta"] = _normalize_deck_meta(raw_meta)
    return d


class DecksService:
    """SQLite-backed Slide Deck store + offline `.pptx` exporter & importer (`python-pptx`)."""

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
            conn.executescript(DECKS_SCHEMA_SQL)
            cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(decks);").fetchall()}
            if "deck_meta_json" not in cols:
                conn.execute("ALTER TABLE decks ADD COLUMN deck_meta_json TEXT NOT NULL DEFAULT '{}';")

    def get_themes(self) -> dict[str, dict[str, str]]:
        return dict(DECK_THEMES)

    def list_decks(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM decks ORDER BY updated_at DESC, id DESC"
            ).fetchall()
            return [_row_to_deck(r) for r in rows]

    def get_deck(self, deck_id: int) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM decks WHERE id = ?", (deck_id,)).fetchone()
            return _row_to_deck(row) if row is not None else None

    def create_deck(
        self,
        *,
        title: str = "Untitled Deck",
        dialect: str = "en-US",
        theme_preset: str = "juno_night",
        slides: list[dict[str, Any]] | None = None,
        deck_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        resolved_title = (title or "Untitled Deck").strip() or "Untitled Deck"
        resolved_dialect = dialect if dialect in ("en-US", "en-GB") else "en-US"
        resolved_theme = theme_preset if theme_preset in VALID_DECK_THEMES else "juno_night"
        if slides is None or len(slides) == 0:
            norm_slides = default_starter_slides(resolved_title)
        else:
            norm_slides = [normalize_slide(s, idx) for idx, s in enumerate(slides)]
        norm_meta = _normalize_deck_meta(deck_meta)

        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO decks (title, dialect, theme_preset, slides_json, slide_count, deck_meta_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_title,
                    resolved_dialect,
                    resolved_theme,
                    json.dumps(norm_slides, ensure_ascii=False),
                    len(norm_slides),
                    json.dumps(norm_meta, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM decks WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _row_to_deck(row)

    def update_deck(
        self,
        deck_id: int,
        *,
        title: str | None = None,
        dialect: str | None = None,
        theme_preset: str | None = None,
        slides: list[dict[str, Any]] | None = None,
        deck_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        current = self.get_deck(deck_id)
        if current is None:
            return None

        next_title = (title.strip() or "Untitled Deck") if title is not None else current["title"]
        next_dialect = dialect if dialect in ("en-US", "en-GB") else current["dialect"]
        next_theme = theme_preset if theme_preset in VALID_DECK_THEMES else current["theme_preset"]
        if slides is not None:
            next_slides = [normalize_slide(s, idx) for idx, s in enumerate(slides)]
            if not next_slides:
                next_slides = default_starter_slides(next_title)[:1]
        else:
            next_slides = current["slides"]
        next_meta = _normalize_deck_meta(deck_meta) if deck_meta is not None else current.get("deck_meta", _normalize_deck_meta({}))

        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE decks
                SET title = ?, dialect = ?, theme_preset = ?, slides_json = ?, slide_count = ?, deck_meta_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    next_title,
                    next_dialect,
                    next_theme,
                    json.dumps(next_slides, ensure_ascii=False),
                    len(next_slides),
                    json.dumps(next_meta, ensure_ascii=False),
                    now,
                    deck_id,
                ),
            )
            row = conn.execute("SELECT * FROM decks WHERE id = ?", (deck_id,)).fetchone()
            return _row_to_deck(row)

    def delete_deck(self, deck_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM decks WHERE id = ?", (deck_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Safe Local Asset Resolution (`gallery/` and `media/`)
    # ------------------------------------------------------------------
    def _resolve_asset_image(self, filename: str, src_kind: str = "gallery") -> Path | None:
        safe = _sanitize_asset_filename(filename)
        if not safe:
            return None
        root = self.media_dir if src_kind == "media" else self.gallery_dir
        try:
            root_resolved = root.resolve()
            candidate = (root / safe).resolve()
        except Exception:
            return None
        if root_resolved not in candidate.parents or not candidate.is_file():
            return None
        return candidate

    # ------------------------------------------------------------------
    # Offline `.pptx` Export (`python-pptx` — Text, Shapes, Images, Tables, Native Charts)
    # ------------------------------------------------------------------
    def export_pptx_bytes(self, deck_id: int) -> tuple[bytes, str]:
        """Render a stored slide deck to native 16:9 `.pptx` bytes and return `(bytes, filename)`."""
        deck = self.get_deck(deck_id)
        if deck is None:
            raise LookupError(f"Deck #{deck_id} not found.")

        try:
            from pptx import Presentation
            from pptx.chart.data import CategoryChartData
            from pptx.dml.color import RGBColor
            from pptx.enum.chart import XL_CHART_TYPE
            from pptx.enum.shapes import MSO_SHAPE
            from pptx.enum.text import PP_ALIGN
            from pptx.util import Inches, Pt
        except ImportError as exc:
            raise RuntimeError("python-pptx is not installed in the local venv.") from exc

        SLIDE_W = 13.333
        SLIDE_H = 7.5
        prs = Presentation()
        prs.slide_width = Inches(SLIDE_W)
        prs.slide_height = Inches(SLIDE_H)
        blank_layout = prs.slide_layouts[6]

        preset_key = str(deck.get("theme_preset") or "juno_night")
        if preset_key == "match_juno":
            active_juno = str(self.db.get_setting("theme", "paul") or "paul").strip().lower()
            theme = JUNO_THEME_PALETTES.get(active_juno, JUNO_THEME_PALETTES["paul"])
        else:
            theme = DECK_THEMES.get(preset_key, DECK_THEMES["juno_night"])
        default_bg_rgb = RGBColor(*_hex_to_rgb_tuple(theme["bg"], (10, 19, 41)))
        default_ink_rgb = RGBColor(*_hex_to_rgb_tuple(theme["ink"], (241, 245, 249)))
        default_muted_rgb = RGBColor(*_hex_to_rgb_tuple(theme["muted"], (185, 211, 238)))
        default_accent_rgb = RGBColor(*_hex_to_rgb_tuple(theme["accent"], (255, 122, 61)))

        align_map = {
            "left": PP_ALIGN.LEFT,
            "center": PP_ALIGN.CENTER,
            "right": PP_ALIGN.RIGHT,
        }
        shape_map = {
            "rect": MSO_SHAPE.RECTANGLE,
            "rounded": MSO_SHAPE.ROUNDED_RECTANGLE,
            "circle": MSO_SHAPE.OVAL,
            "arrow": MSO_SHAPE.RIGHT_ARROW,
            "callout": MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT,
            "line": MSO_SHAPE.RECTANGLE,
            "triangle": MSO_SHAPE.ISOSCELES_TRIANGLE,
            "star": MSO_SHAPE.STAR_5_POINT,
            "diamond": MSO_SHAPE.DIAMOND,
            "badge": MSO_SHAPE.FLOWCHART_TERMINATOR,
        }
        chart_map = {
            "bar": XL_CHART_TYPE.COLUMN_CLUSTERED,
            "line": XL_CHART_TYPE.LINE_MARKERS,
            "pie": XL_CHART_TYPE.PIE,
            "donut": XL_CHART_TYPE.DOUGHNUT,
        }

        def _pct_box(el: dict[str, Any]) -> tuple[float, float, float, float]:
            left = (float(el.get("x", 0)) / 100.0) * SLIDE_W
            top = (float(el.get("y", 0)) / 100.0) * SLIDE_H
            width = max(0.3, (float(el.get("w", 20)) / 100.0) * SLIDE_W)
            height = max(0.2, (float(el.get("h", 10)) / 100.0) * SLIDE_H)
            return left, top, width, height

        def _add_fitted_picture(
            slide: Any,
            img_path: Path,
            box_left: float,
            box_top: float,
            box_w: float,
            box_h: float,
            rotation: float = 0.0,
        ) -> None:
            try:
                with Image.open(img_path) as im:
                    iw, ih = im.size
                if iw <= 0 or ih <= 0:
                    return
                aspect = iw / ih
                box_aspect = box_w / box_h
                if aspect > box_aspect:
                    draw_w = box_w
                    draw_h = box_w / aspect
                else:
                    draw_h = box_h
                    draw_w = box_h * aspect
                x = box_left + (box_w - draw_w) / 2.0
                y = box_top + (box_h - draw_h) / 2.0
                pic = slide.shapes.add_picture(
                    str(img_path), Inches(x), Inches(y), width=Inches(draw_w), height=Inches(draw_h)
                )
                if rotation:
                    pic.rotation = rotation
            except Exception:
                return

        raw_slides = deck.get("slides") or default_starter_slides(deck["title"])
        visible_slides = [s for s in raw_slides if not bool(s.get("hidden", False))]
        slides = visible_slides or raw_slides[:1]
        deck_meta = _normalize_deck_meta(deck.get("deck_meta"))
        base_hf = deck_meta["headerFooter"]
        master_cfg = deck_meta["slideMaster"]
        meta_sections = deck_meta.get("sections") or []
        today_str = utc_now_iso()[:10]
        deck_title_str = str(deck.get("title") or "Untitled Deck")

        # Build slideId -> active section title lookup from deck_meta.sections
        section_starts: dict[str, str] = {
            str(sec["startSlideId"]): str(sec["title"])
            for sec in meta_sections
            if isinstance(sec, dict) and sec.get("startSlideId")
        }
        section_by_slide_id: dict[str, str] = {}
        active_sec_title = ""
        for s_item in raw_slides:
            sid = str(s_item.get("id") or "")
            if sid in section_starts:
                active_sec_title = section_starts[sid]
            explicit_sec = str(s_item.get("section_name") or "").strip()
            section_by_slide_id[sid] = explicit_sec or active_sec_title

        def _resolve_local_url_path(asset_url: str) -> Path | None:
            clean_u = _sanitize_local_asset_url(asset_url)
            if clean_u.startswith("/media/"):
                return self._resolve_asset_image(clean_u[len("/media/") :], "media")
            if clean_u.startswith("/gallery/"):
                return self._resolve_asset_image(clean_u[len("/gallery/") :], "gallery")
            return None

        master_logo_path = _resolve_local_url_path(str(master_cfg.get("logo_url") or ""))

        for slide_idx, slide_data in enumerate(slides, start=1):
            slide = prs.slides.add_slide(blank_layout)
            bg_info = slide_data.get("background") or {}
            bg_hex = str(bg_info.get("color") or "").strip()
            fill = slide.background.fill
            fill.solid()
            fill.fore_color.rgb = (
                RGBColor(*_hex_to_rgb_tuple(bg_hex, _hex_to_rgb_tuple(theme["bg"])))
                if bg_hex
                else default_bg_rgb
            )
            bg_img_file = str(bg_info.get("image_filename") or "").strip()
            if bg_img_file:
                bg_path = self._resolve_asset_image(bg_img_file, "gallery") or self._resolve_asset_image(bg_img_file, "media")
                if bg_path is not None:
                    try:
                        slide.shapes.add_picture(str(bg_path), Inches(0), Inches(0), width=Inches(SLIDE_W), height=Inches(SLIDE_H))
                    except Exception:
                        pass

            # Render Slide Master Graphics behind slide elements (unless hidden on this slide)
            if not bool(slide_data.get("hide_master_graphics", False)):
                bar_pos = str(master_cfg.get("accent_bar_position") or "none")
                bar_thick_in = max(0.03, float(master_cfg.get("accent_bar_thickness_px") or 6) / 72.0)
                bar_rgb = (
                    RGBColor(*_hex_to_rgb_tuple(str(master_cfg["accent_bar_color"])))
                    if master_cfg.get("accent_bar_color")
                    else default_accent_rgb
                )
                if bar_pos in ("top", "bottom", "left"):
                    if bar_pos == "top":
                        bx, by, bw, bh = 0.0, 0.0, SLIDE_W, bar_thick_in
                    elif bar_pos == "bottom":
                        bx, by, bw, bh = 0.0, SLIDE_H - bar_thick_in, SLIDE_W, bar_thick_in
                    else:
                        bx, by, bw, bh = 0.0, 0.0, bar_thick_in, SLIDE_H
                    bar_shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(bx), Inches(by), Inches(bw), Inches(bh))
                    bar_shp.fill.solid()
                    bar_shp.fill.fore_color.rgb = bar_rgb
                    bar_shp.line.fill.background()

                if master_logo_path is not None:
                    try:
                        with Image.open(master_logo_path) as im_l:
                            lw, lh = im_l.size
                        if lw > 0 and lh > 0:
                            logo_h_in = max(0.22, min(0.95, float(master_cfg.get("logo_height_px") or 30) / 72.0))
                            logo_w_in = min(2.4, logo_h_in * (lw / lh))
                            lpos = str(master_cfg.get("logo_position") or "top_right")
                            lx = 0.42 if lpos in ("top_left", "bottom_left") else (SLIDE_W - logo_w_in - 0.42)
                            ly = 0.25 if lpos in ("top_left", "top_right") else (SLIDE_H - logo_h_in - 0.25)
                            slide.shapes.add_picture(
                                str(master_logo_path),
                                Inches(lx),
                                Inches(ly),
                                width=Inches(logo_w_in),
                                height=Inches(logo_h_in),
                            )
                    except Exception:
                        pass

            elements = sorted(slide_data.get("elements") or [], key=lambda e: int(e.get("z", 0)))
            for el in elements:
                kind = el.get("kind", "text")
                left, top, width, height = _pct_box(el)
                rotation = float(el.get("rotation") or 0.0)

                if kind == "text":
                    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
                    if rotation:
                        box.rotation = rotation
                    bg_c = str(el.get("bg_color") or "").strip()
                    if bg_c and _HEX_RE.match(bg_c):
                        box.fill.solid()
                        box.fill.fore_color.rgb = RGBColor(*_hex_to_rgb_tuple(bg_c))
                    tf = box.text_frame
                    tf.word_wrap = True
                    bullets = bool(el.get("bullets", False))
                    lines = (str(el.get("text") or "")).splitlines() or [""]
                    role = str(el.get("role") or "")
                    txt_color_hex = str(el.get("color") or "").strip()
                    if txt_color_hex and _HEX_RE.match(txt_color_hex):
                        color_rgb = RGBColor(*_hex_to_rgb_tuple(txt_color_hex))
                    elif role == "subheading":
                        color_rgb = default_accent_rgb if slide_data.get("layout") != "title" else default_muted_rgb
                    else:
                        color_rgb = default_ink_rgb

                    for i, line in enumerate(lines):
                        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                        p.alignment = align_map.get(str(el.get("align", "left")), PP_ALIGN.LEFT)
                        prefix = (
                            "• " if (bullets and line.strip() and not line.strip().startswith(("•", "-"))) else ""
                        )
                        p.text = f"{prefix}{line.strip()}" if bullets else line
                        p.font.size = Pt(int(el.get("font_size", 20)))
                        p.font.bold = bool(el.get("bold", False))
                        p.font.italic = bool(el.get("italic", False))
                        p.font.underline = bool(el.get("underline", False))
                        p.font.name = str(el.get("font_family") or "Segoe UI").split(",")[0].strip(" '\"")
                        p.font.color.rgb = color_rgb
                        p.space_after = Pt(6)

                elif kind == "image":
                    img_path = self._resolve_asset_image(
                        str(el.get("filename", "")), str(el.get("src_kind", "gallery"))
                    )
                    if img_path is not None:
                        cshape = str(el.get("crop_shape") or "rect").lower()
                        cfilt = str(el.get("color_filter") or "none").lower()
                        alt_txt = str(el.get("alt_text") or "").strip()
                        needs_pil = (cshape != "rect") or (cfilt != "none")
                        pic_obj = None
                        if needs_pil:
                            try:
                                from PIL import ImageDraw, ImageEnhance, ImageOps

                                with Image.open(img_path) as im_src:
                                    im_rgba = im_src.convert("RGBA")
                                    iw, ih = im_rgba.size
                                    if cfilt == "grayscale":
                                        g = ImageOps.grayscale(im_rgba.convert("RGB")).convert("RGBA")
                                        g.putalpha(im_rgba.getchannel("A"))
                                        im_rgba = g
                                    elif cfilt == "warm":
                                        rgb = ImageEnhance.Color(im_rgba.convert("RGB")).enhance(1.25)
                                        r_c, g_c, b_c = rgb.split()
                                        r_c = r_c.point(lambda p: min(255, int(p * 1.08)))
                                        b_c = b_c.point(lambda p: int(p * 0.88))
                                        im_rgba = Image.merge("RGBA", (r_c, g_c, b_c, im_rgba.getchannel("A")))
                                    elif cfilt == "high_contrast":
                                        rgb = ImageEnhance.Contrast(im_rgba.convert("RGB")).enhance(1.38)
                                        im_rgba = rgb.convert("RGBA")
                                        im_rgba.putalpha(im_src.convert("RGBA").getchannel("A"))
                                    elif cfilt == "soft_fade":
                                        rgb = ImageEnhance.Contrast(im_rgba.convert("RGB")).enhance(0.84)
                                        rgb = ImageEnhance.Brightness(rgb).enhance(1.08)
                                        im_rgba = rgb.convert("RGBA")
                                        im_rgba.putalpha(im_src.convert("RGBA").getchannel("A"))

                                    if cshape != "rect":
                                        mask = Image.new("L", (iw, ih), 0)
                                        drw = ImageDraw.Draw(mask)
                                        if cshape == "circle":
                                            drw.ellipse((0, 0, iw - 1, ih - 1), fill=255)
                                        elif cshape == "diamond":
                                            drw.polygon([(iw / 2, 0), (iw - 1, ih / 2), (iw / 2, ih - 1), (0, ih / 2)], fill=255)
                                        elif cshape == "hexagon":
                                            drw.polygon(
                                                [(iw * 0.25, 0), (iw * 0.75, 0), (iw - 1, ih / 2), (iw * 0.75, ih - 1), (iw * 0.25, ih - 1), (0, ih / 2)],
                                                fill=255,
                                            )
                                        elif cshape == "triangle":
                                            drw.polygon([(iw / 2, 0), (iw - 1, ih - 1), (0, ih - 1)], fill=255)
                                        elif cshape == "pill":
                                            rad = max(2, min(iw, ih) // 2)
                                            drw.rounded_rectangle((0, 0, iw - 1, ih - 1), radius=rad, fill=255)
                                        elif cshape == "rounded":
                                            rad = max(4, min(iw, ih) // 8)
                                            drw.rounded_rectangle((0, 0, iw - 1, ih - 1), radius=rad, fill=255)
                                        im_rgba.putalpha(mask)
                                    out_buf = io.BytesIO()
                                    im_rgba.save(out_buf, format="PNG")
                                    out_buf.seek(0)
                                    pic_obj = slide.shapes.add_picture(
                                        out_buf,
                                        Inches(left),
                                        Inches(top),
                                        width=Inches(width),
                                        height=Inches(height),
                                    )
                                    if rotation:
                                        pic_obj.rotation = rotation
                            except Exception:
                                pic_obj = None
                        if pic_obj is None:
                            _add_fitted_picture(slide, img_path, left, top, width, height, rotation=rotation)
                            pic_obj = slide.shapes[-1] if len(slide.shapes) > 0 else None
                        if pic_obj is not None and alt_txt:
                            try:
                                pic_obj._element.nvPicPr.cNvPr.set("descr", alt_txt)
                            except Exception:
                                pass

                elif kind == "shape":
                    s_kind = str(el.get("shape_kind", "rounded"))
                    eff_h = 0.06 if s_kind == "line" else height
                    shp = slide.shapes.add_shape(
                        shape_map.get(s_kind, MSO_SHAPE.ROUNDED_RECTANGLE),
                        Inches(left),
                        Inches(top),
                        Inches(width),
                        Inches(eff_h),
                    )
                    if rotation:
                        shp.rotation = rotation
                    fill_hex = str(el.get("fill") or "").strip()
                    if fill_hex and _HEX_RE.match(fill_hex):
                        shp.fill.solid()
                        shp.fill.fore_color.rgb = RGBColor(*_hex_to_rgb_tuple(fill_hex))
                    stroke_hex = str(el.get("stroke") or "").strip()
                    stroke_w = int(el.get("stroke_width", 0))
                    if stroke_w > 0 and _HEX_RE.match(stroke_hex):
                        shp.line.color.rgb = RGBColor(*_hex_to_rgb_tuple(stroke_hex))
                        shp.line.width = Pt(stroke_w)
                    else:
                        shp.line.fill.background()
                    label = str(el.get("text") or "").strip()
                    if label:
                        tf = shp.text_frame
                        tf.word_wrap = True
                        p = tf.paragraphs[0]
                        p.text = label
                        p.alignment = PP_ALIGN.CENTER
                        p.font.size = Pt(int(el.get("font_size", 16)))
                        p.font.color.rgb = RGBColor(
                            *_hex_to_rgb_tuple(str(el.get("text_color") or "#F8FAFC"), (248, 250, 252))
                        )

                elif kind == "table":
                    rows = el.get("rows") or []
                    if not rows:
                        continue
                    nrows = len(rows)
                    ncols = max(1, max(len(r) for r in rows))
                    tbl_shape = slide.shapes.add_table(
                        nrows, ncols, Inches(left), Inches(top), Inches(width), Inches(height)
                    )
                    tbl = tbl_shape.table
                    accent_tuple = _hex_to_rgb_tuple(str(el.get("accent_color") or theme["accent"]))
                    accent_rgb = RGBColor(*accent_tuple)
                    hdr_ink_rgb = (
                        RGBColor(0x0B, 0x0B, 0x0D)
                        if _rgb_luminance(accent_tuple) > 0.45
                        else RGBColor(0xFF, 0xFF, 0xFF)
                    )
                    header_row = bool(el.get("header_row", True))
                    for r_i, row_vals in enumerate(rows):
                        for c_i in range(ncols):
                            cell = tbl.cell(r_i, c_i)
                            cell.text = str(row_vals[c_i]) if c_i < len(row_vals) else ""
                            p = cell.text_frame.paragraphs[0]
                            p.font.size = Pt(13)
                            if r_i == 0 and header_row:
                                cell.fill.solid()
                                cell.fill.fore_color.rgb = accent_rgb
                                p.font.bold = True
                                p.font.color.rgb = hdr_ink_rgb
                            else:
                                p.font.color.rgb = default_ink_rgb

                elif kind == "chart":
                    labels = list(el.get("labels") or ["Q1", "Q2", "Q3", "Q4"])
                    values = [float(v) for v in (el.get("values") or [10, 20, 30, 40])]
                    if len(values) < len(labels):
                        values.extend([0.0] * (len(labels) - len(values)))
                    chart_data = CategoryChartData()
                    chart_data.categories = labels
                    chart_data.add_series(str(el.get("title") or "Series 1"), values[: len(labels)])
                    xl_type = chart_map.get(str(el.get("chart_type", "bar")), XL_CHART_TYPE.COLUMN_CLUSTERED)
                    chart_shape = slide.shapes.add_chart(
                        xl_type, Inches(left), Inches(top), Inches(width), Inches(height), chart_data
                    )
                    chart_obj = chart_shape.chart
                    chart_obj.has_legend = str(el.get("chart_type")) in ("pie", "donut")
                    chart_title = str(el.get("title") or "").strip()
                    if chart_title:
                        chart_obj.has_title = True
                        chart_obj.chart_title.text_frame.text = chart_title

                elif kind == "web_embed":
                    safe_url = _sanitize_web_embed_url(str(el.get("url") or ""))
                    card_title = str(el.get("title") or "").strip() or (urlparse(safe_url).netloc if safe_url else "Live Web Embed")
                    card = slide.shapes.add_shape(
                        MSO_SHAPE.ROUNDED_RECTANGLE,
                        Inches(left),
                        Inches(top),
                        Inches(width),
                        Inches(height),
                    )
                    if rotation:
                        card.rotation = rotation
                    card.fill.solid()
                    card.fill.fore_color.rgb = RGBColor(*_hex_to_rgb_tuple(theme["surface"], (17, 34, 66)))
                    card.line.color.rgb = default_accent_rgb
                    card.line.width = Pt(2)
                    tf = card.text_frame
                    tf.word_wrap = True
                    p0 = tf.paragraphs[0]
                    p0.alignment = PP_ALIGN.CENTER
                    r_badge = p0.add_run()
                    r_badge.text = "LIVE WEB EMBED"
                    r_badge.font.size = Pt(10)
                    r_badge.font.bold = True
                    r_badge.font.color.rgb = default_accent_rgb

                    p1 = tf.add_paragraph()
                    p1.alignment = PP_ALIGN.CENTER
                    p1.space_before = Pt(6)
                    r_title = p1.add_run()
                    r_title.text = card_title
                    r_title.font.size = Pt(18)
                    r_title.font.bold = True
                    r_title.font.color.rgb = default_ink_rgb

                    p2 = tf.add_paragraph()
                    p2.alignment = PP_ALIGN.CENTER
                    p2.space_before = Pt(8)
                    r_link = p2.add_run()
                    r_link.text = safe_url or "No URL configured"
                    r_link.font.size = Pt(12)
                    r_link.font.underline = bool(safe_url)
                    r_link.font.color.rgb = default_accent_rgb
                    if safe_url:
                        r_link.hyperlink.address = safe_url
                        try:
                            card.click_action.hyperlink.address = safe_url
                        except Exception:
                            pass

                elif kind == "equation":
                    eq_str = str(el.get("text") or el.get("formula") or "").strip() or "E = mc²"
                    eq_box = slide.shapes.add_shape(
                        MSO_SHAPE.ROUNDED_RECTANGLE,
                        Inches(left),
                        Inches(top),
                        Inches(width),
                        Inches(height),
                    )
                    if rotation:
                        eq_box.rotation = rotation
                    eq_bg = str(el.get("bg_color") or "").strip()
                    eq_box.fill.solid()
                    eq_box.fill.fore_color.rgb = RGBColor(
                        *_hex_to_rgb_tuple(eq_bg or theme["surface"], (17, 34, 66))
                    )
                    eq_box.line.color.rgb = default_accent_rgb
                    eq_box.line.width = Pt(1.25)
                    tf_eq = eq_box.text_frame
                    tf_eq.word_wrap = True
                    p_eq = tf_eq.paragraphs[0]
                    p_eq.alignment = PP_ALIGN.CENTER
                    r_eq = p_eq.add_run()
                    r_eq.text = eq_str
                    r_eq.font.name = "Cambria Math"
                    r_eq.font.size = Pt(float(el.get("font_size", 26)))
                    eq_col = str(el.get("color") or "").strip()
                    r_eq.font.color.rgb = RGBColor(*_hex_to_rgb_tuple(eq_col, (248, 250, 252))) if eq_col else default_ink_rgb

                elif kind == "media":
                    m_kind = str(el.get("media_kind") or "video").upper()
                    m_title = str(el.get("title") or "Local Media").strip()
                    m_file = str(el.get("filename") or "").strip()
                    m_flags = [f for f, on in (("autoplay", el.get("autoplay")), ("loop", el.get("loop")), ("muted", el.get("muted"))) if on]
                    m_card = slide.shapes.add_shape(
                        MSO_SHAPE.ROUNDED_RECTANGLE,
                        Inches(left),
                        Inches(top),
                        Inches(width),
                        Inches(height),
                    )
                    if rotation:
                        m_card.rotation = rotation
                    m_card.fill.solid()
                    m_card.fill.fore_color.rgb = RGBColor(*_hex_to_rgb_tuple(theme["surface"], (17, 34, 66)))
                    m_card.line.color.rgb = default_accent_rgb
                    m_card.line.width = Pt(1.5)
                    tf_m = m_card.text_frame
                    tf_m.word_wrap = True
                    pm0 = tf_m.paragraphs[0]
                    pm0.alignment = PP_ALIGN.CENTER
                    rm0 = pm0.add_run()
                    rm0.text = f"LOCAL {m_kind}"
                    rm0.font.size = Pt(10)
                    rm0.font.bold = True
                    rm0.font.color.rgb = default_accent_rgb
                    pm1 = tf_m.add_paragraph()
                    pm1.alignment = PP_ALIGN.CENTER
                    rm1 = pm1.add_run()
                    rm1.text = m_title
                    rm1.font.size = Pt(16)
                    rm1.font.bold = True
                    rm1.font.color.rgb = default_ink_rgb
                    if m_file or m_flags:
                        pm2 = tf_m.add_paragraph()
                        pm2.alignment = PP_ALIGN.CENTER
                        rm2 = pm2.add_run()
                        meta_parts = ([f"media/{m_file}"] if m_file else []) + ([" · ".join(m_flags)] if m_flags else [])
                        rm2.text = " — ".join(meta_parts)
                        rm2.font.size = Pt(11)
                        rm2.font.color.rgb = default_muted_rgb

                elif kind == "connector":
                    try:
                        from pptx.enum.shapes import MSO_CONNECTOR
                        from pptx.oxml import parse_xml
                        from pptx.oxml.ns import nsdecls

                        el_by_id = {str(item.get("id") or ""): item for item in elements}

                        def _port_pt(eid: str, port: str, fx: float, fy: float) -> tuple[float, float]:
                            target = el_by_id.get(eid)
                            if not target:
                                return fx, fy
                            tx = float(target.get("x", 0.0))
                            ty = float(target.get("y", 0.0))
                            tw = float(target.get("w", 10.0))
                            th = float(target.get("h", 10.0))
                            if port == "top":
                                return tx + tw / 2.0, ty
                            if port == "bottom":
                                return tx + tw / 2.0, ty + th
                            if port == "left":
                                return tx, ty + th / 2.0
                            return tx + tw, ty + th / 2.0

                        px1, py1 = _port_pt(
                            str(el.get("start_el_id") or ""),
                            str(el.get("start_port") or "right"),
                            float(el.get("x1", 20.0)),
                            float(el.get("y1", 50.0)),
                        )
                        px2, py2 = _port_pt(
                            str(el.get("end_el_id") or ""),
                            str(el.get("end_port") or "left"),
                            float(el.get("x2", 60.0)),
                            float(el.get("y2", 50.0)),
                        )
                        cstyle = str(el.get("connector_style") or "straight").lower()
                        conn_enum = (
                            MSO_CONNECTOR.ELBOW
                            if cstyle == "elbow"
                            else MSO_CONNECTOR.CURVE
                            if cstyle == "curved"
                            else MSO_CONNECTOR.STRAIGHT
                        )
                        conn_shp = slide.shapes.add_connector(
                            conn_enum,
                            Inches((px1 / 100.0) * SLIDE_W),
                            Inches((py1 / 100.0) * SLIDE_H),
                            Inches((px2 / 100.0) * SLIDE_W),
                            Inches((py2 / 100.0) * SLIDE_H),
                        )
                        conn_shp.line.color.rgb = RGBColor(
                            *_hex_to_rgb_tuple(str(el.get("stroke") or theme["accent"]))
                        )
                        conn_shp.line.width = Pt(max(1.0, float(el.get("stroke_width", 3))))
                        ln_el = conn_shp.line._get_or_add_ln()
                        if bool(el.get("arrow_end", True)):
                            ln_el.append(parse_xml(f'<a:tailEnd {nsdecls("a")} type="triangle" w="med" len="med"/>'))
                        if bool(el.get("arrow_start", False)):
                            ln_el.append(parse_xml(f'<a:headEnd {nsdecls("a")} type="triangle" w="med" len="med"/>'))
                    except Exception:
                        pass

                # Preserve optional motion_path metadata on the most recently added shape's cNvPr/@descr
                mp_cfg = el.get("motion_path")
                if isinstance(mp_cfg, dict) and mp_cfg.get("kind") in ("line", "arc", "loop") and len(slide.shapes) > 0:
                    try:
                        last_shp = slide.shapes[-1]
                        c_nv = last_shp._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr")
                        if c_nv is not None:
                            prev_descr = (c_nv.get("descr") or "").strip()
                            mp_tag = f"juno:motionPath={mp_cfg['kind']}:{mp_cfg.get('dxPct', 0)}:{mp_cfg.get('dyPct', 0)}"
                            c_nv.set("descr", f"{prev_descr} {mp_tag}".strip() if prev_descr else mp_tag)
                    except Exception:
                        pass

            # Dynamic PowerPoint-Grade Header, Footer, Date & Slide Number
            ov_hf = slide_data.get("header_footer_override")
            eff_hf = dict(base_hf)
            if isinstance(ov_hf, dict):
                eff_hf.update(ov_hf)

            # Backwards-compatibility with legacy per-slide footer_text / show_slide_number
            legacy_ftr = str(slide_data.get("footer_text") or "").strip()
            legacy_num = bool(slide_data.get("show_slide_number", False))
            has_modern_hf = any(str(eff_hf.get(z) or "").strip() for z in VALID_HF_ZONES) or bool(eff_hf.get("show_date")) or bool(eff_hf.get("show_slide_number"))
            if not has_modern_hf and (legacy_ftr or legacy_num):
                if legacy_ftr:
                    eff_hf["footer_left"] = legacy_ftr
                if legacy_num:
                    eff_hf["show_slide_number"] = True
                eff_hf["dont_show_on_title"] = False

            is_title_slide = (slide_idx == 1) or (str(slide_data.get("layout") or "") == "title")
            suppress_hf = bool(eff_hf.get("dont_show_on_title", True)) and is_title_slide

            if not suppress_hf:
                s_num_start = int(eff_hf.get("slide_num_start") or 1)
                disp_num = s_num_start + (slide_idx - 1)
                disp_total = max(disp_num, s_num_start + len(slides) - 1)
                sec_label = section_by_slide_id.get(str(slide_data.get("id") or ""), "")
                date_val = (
                    str(eff_hf.get("fixed_date") or "").strip() or today_str
                    if eff_hf.get("date_mode") == "fixed"
                    else today_str
                )

                def _expand_slide_hf(raw_txt: str) -> str:
                    if not raw_txt:
                        return ""
                    return (
                        raw_txt.replace("{title}", deck_title_str)
                        .replace("{TITLE}", deck_title_str)
                        .replace("{section}", sec_label)
                        .replace("{SECTION}", sec_label)
                        .replace("{date}", date_val)
                        .replace("{DATE}", date_val)
                        .replace("{slide}", str(disp_num))
                        .replace("{SLIDE}", str(disp_num))
                        .replace("{slides}", str(disp_total))
                        .replace("{SLIDES}", str(disp_total))
                        .strip()
                    )

                zones: dict[str, str] = {z: _expand_slide_hf(str(eff_hf.get(z) or "")) for z in VALID_HF_ZONES}
                raw_all = " ".join(str(eff_hf.get(z) or "") for z in VALID_HF_ZONES).lower()
                if bool(eff_hf.get("show_date")) and "{date}" not in raw_all:
                    dz = str(eff_hf.get("date_zone") or "footer_left")
                    if dz in zones:
                        zones[dz] = f"{zones[dz]}  ·  {date_val}".strip() if zones[dz] else date_val
                if bool(eff_hf.get("show_slide_number")) and "{slide}" not in raw_all:
                    fmt = str(eff_hf.get("slide_num_format") or "slash")
                    if fmt == "plain":
                        pn_str = str(disp_num)
                    elif fmt == "slide_x_of_y":
                        pn_str = f"Slide {disp_num} of {disp_total}"
                    else:
                        pn_str = f"{disp_num} / {disp_total}"
                    sz = str(eff_hf.get("slide_num_zone") or "footer_right")
                    if sz in zones:
                        zones[sz] = f"{zones[sz]}  ·  {pn_str}".strip() if zones[sz] else pn_str

                hf_pt = float(eff_hf.get("font_size") or 11)
                hf_ff = str(eff_hf.get("font_family") or "").strip()
                hf_rgb = (
                    RGBColor(*_hex_to_rgb_tuple(str(eff_hf["color"])))
                    if eff_hf.get("color")
                    else default_muted_rgb
                )
                hdr_y_in = (float(master_cfg.get("header_y_pct") or 2.5) / 100.0) * SLIDE_H
                ftr_y_in = (float(master_cfg.get("footer_y_pct") or 92.5) / 100.0) * SLIDE_H

                def _draw_hf_band(prefix: str, y_in: float, show_div: bool, div_below: bool) -> None:
                    zl, zc, zr = zones[f"{prefix}_left"], zones[f"{prefix}_center"], zones[f"{prefix}_right"]
                    if not (zl or zc or zr):
                        return
                    margin_x = 0.52
                    slot_w = (SLIDE_W - margin_x * 2) / 3.0
                    band_h = 0.34
                    for idx_s, (txt, al) in enumerate(((zl, PP_ALIGN.LEFT), (zc, PP_ALIGN.CENTER), (zr, PP_ALIGN.RIGHT))):
                        if not txt:
                            continue
                        tb = slide.shapes.add_textbox(
                            Inches(margin_x + idx_s * slot_w),
                            Inches(y_in),
                            Inches(slot_w),
                            Inches(band_h),
                        )
                        tf_hf = tb.text_frame
                        tf_hf.word_wrap = False
                        p_hf = tf_hf.paragraphs[0]
                        p_hf.alignment = al
                        r_hf = p_hf.add_run()
                        r_hf.text = txt
                        r_hf.font.size = Pt(hf_pt)
                        r_hf.font.color.rgb = hf_rgb
                        if hf_ff:
                            r_hf.font.name = hf_ff
                    if show_div:
                        dy = (y_in + band_h + 0.02) if div_below else max(0.1, y_in - 0.05)
                        rule_shp = slide.shapes.add_shape(
                            MSO_SHAPE.RECTANGLE,
                            Inches(margin_x),
                            Inches(dy),
                            Inches(SLIDE_W - margin_x * 2),
                            Inches(0.015),
                        )
                        rule_shp.fill.solid()
                        rule_shp.fill.fore_color.rgb = hf_rgb
                        rule_shp.line.fill.background()

                _draw_hf_band("header", hdr_y_in, bool(eff_hf.get("header_divider")), True)
                _draw_hf_band("footer", ftr_y_in, bool(eff_hf.get("footer_divider")), False)

            # Speaker notes
            notes_text = (slide_data.get("notes") or "").strip()
            if notes_text:
                slide.notes_slide.notes_text_frame.text = notes_text

        buf = io.BytesIO()
        prs.save(buf)
        return buf.getvalue(), safe_pptx_filename(str(deck["title"]))

    # ------------------------------------------------------------------
    # Offline `.pptx` Import (`python-pptx` -> Juno Slides Pro elements + `media/`)
    # ------------------------------------------------------------------
    def import_pptx_bytes(
        self,
        raw_bytes: bytes,
        *,
        filename: str = "Imported.pptx",
        dialect: str = "en-US",
    ) -> dict[str, Any]:
        """Parse an uploaded `.pptx` presentation into editable Juno Slides Pro elements."""
        if not raw_bytes:
            raise ValueError("Uploaded .pptx file is empty.")

        from backend.api._uploads import validate_zip_bomb

        validate_zip_bomb(raw_bytes, label="Uploaded .pptx")

        try:
            from pptx import Presentation
            from pptx.enum.shapes import MSO_SHAPE_TYPE
        except ImportError as exc:
            raise RuntimeError("python-pptx is not installed in the local venv.") from exc

        try:
            prs = Presentation(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted .pptx file: {exc}") from exc

        slide_w = float(prs.slide_width or 1)
        slide_h = float(prs.slide_height or 1)
        imported_slides: list[dict[str, Any]] = []
        bg_lums: list[float] = []
        extracted_images = 0
        max_pptx_images = 100
        max_pptx_image_bytes = 15 * 1024 * 1024
        fmt_to_ext = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "GIF": ".gif"}

        for s_idx, ppt_slide in enumerate(prs.slides):
            elements: list[dict[str, Any]] = []
            first_heading = ""
            z_counter = 1
            slide_bg_color = ""
            try:
                if ppt_slide.background and ppt_slide.background.fill and ppt_slide.background.fill.type is not None:
                    bg_rgb = ppt_slide.background.fill.fore_color.rgb
                    if bg_rgb is not None:
                        slide_bg_color = f"#{bg_rgb}"
                        bg_lums.append(_rgb_luminance(_hex_to_rgb_tuple(slide_bg_color)))
            except Exception:
                pass

            for shape in ppt_slide.shapes:
                try:
                    x_pct = round((float(shape.left) / slide_w) * 100.0, 2)
                    y_pct = round((float(shape.top) / slide_h) * 100.0, 2)
                    w_pct = max(4.0, round((float(shape.width) / slide_w) * 100.0, 2))
                    h_pct = max(4.0, round((float(shape.height) / slide_h) * 100.0, 2))
                    rot = float(getattr(shape, "rotation", 0.0) or 0.0)
                except Exception:
                    continue

                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    if extracted_images >= max_pptx_images:
                        continue
                    try:
                        img_blob = shape.image.blob
                        if not img_blob or len(img_blob) > max_pptx_image_bytes:
                            continue
                        from PIL import Image, UnidentifiedImageError

                        try:
                            with Image.open(io.BytesIO(img_blob)) as im_v:
                                im_v.verify()
                            with Image.open(io.BytesIO(img_blob)) as im_f:
                                fmt = (im_f.format or "").upper()
                        except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
                            continue
                        ext = fmt_to_ext.get(fmt)
                        if not ext:
                            continue
                        saved_name = f"slide_{uuid.uuid4().hex[:10]}{ext}"
                        (self.media_dir / saved_name).write_bytes(img_blob)
                        extracted_images += 1
                        elements.append(
                            normalize_element(
                                {
                                    "kind": "image",
                                    "x": x_pct,
                                    "y": y_pct,
                                    "w": w_pct,
                                    "h": h_pct,
                                    "z": z_counter,
                                    "rotation": rot,
                                    "src_kind": "media",
                                    "filename": saved_name,
                                    "fit": "contain",
                                },
                                z_counter,
                            )
                        )
                        z_counter += 1
                    except Exception:
                        continue

                elif shape.has_table:
                    rows = [
                        [cell.text.strip() for cell in row.cells]
                        for row in shape.table.rows
                    ]
                    if rows:
                        elements.append(
                            normalize_element(
                                {
                                    "kind": "table",
                                    "x": x_pct,
                                    "y": y_pct,
                                    "w": w_pct,
                                    "h": h_pct,
                                    "z": z_counter,
                                    "rows": rows,
                                    "header_row": True,
                                },
                                z_counter,
                            )
                        )
                        z_counter += 1

                elif shape.has_chart:
                    try:
                        ch = shape.chart
                        title = ""
                        if ch.has_title:
                            title = ch.chart_title.text_frame.text.strip()
                        labels: list[str] = []
                        values: list[float] = []
                        if ch.plots and ch.plots[0].categories:
                            labels = [str(c) for c in ch.plots[0].categories]
                        if ch.series:
                            values = [float(v or 0.0) for v in ch.series[0].values]
                        if not labels:
                            labels = [f"Item {i + 1}" for i in range(max(1, len(values)))]
                        if not values:
                            values = [10.0 for _ in labels]
                        ctype_name = str(getattr(ch, "chart_type", "")).upper()
                        if "LINE" in ctype_name:
                            resolved_ctype = "line"
                        elif "DOUGHNUT" in ctype_name:
                            resolved_ctype = "donut"
                        elif "PIE" in ctype_name:
                            resolved_ctype = "pie"
                        else:
                            resolved_ctype = "bar"
                        elements.append(
                            normalize_element(
                                {
                                    "kind": "chart",
                                    "x": x_pct,
                                    "y": y_pct,
                                    "w": w_pct,
                                    "h": h_pct,
                                    "z": z_counter,
                                    "chart_type": resolved_ctype,
                                    "title": title or "Imported Chart",
                                    "labels": labels,
                                    "values": values,
                                },
                                z_counter,
                            )
                        )
                        z_counter += 1
                    except Exception:
                        continue

                elif shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
                    fill_hex = ""
                    try:
                        if shape.fill and shape.fill.type is not None and shape.fill.fore_color and shape.fill.fore_color.rgb:
                            fill_hex = f"#{shape.fill.fore_color.rgb}"
                    except Exception:
                        pass
                    shp_text = ""
                    if shape.has_text_frame:
                        shp_text = "\n".join(p.text for p in shape.text_frame.paragraphs).strip()
                    if fill_hex or shp_text:
                        auto_name = str(getattr(shape, "auto_shape_type", "")).upper()
                        skind = (
                            "circle"
                            if "OVAL" in auto_name
                            else (
                                "arrow"
                                if "ARROW" in auto_name
                                else (
                                    "triangle"
                                    if "TRIANGLE" in auto_name
                                    else (
                                        "star"
                                        if "STAR" in auto_name
                                        else (
                                            "diamond"
                                            if "DIAMOND" in auto_name
                                            else ("callout" if "CALLOUT" in auto_name else "rounded")
                                        )
                                    )
                                )
                            )
                        )
                        elements.append(
                            normalize_element(
                                {
                                    "kind": "shape",
                                    "shape_kind": skind,
                                    "x": x_pct,
                                    "y": y_pct,
                                    "w": w_pct,
                                    "h": h_pct,
                                    "z": z_counter,
                                    "rotation": rot,
                                    "fill": fill_hex or "#38BDF8",
                                    "text": shp_text,
                                },
                                z_counter,
                            )
                        )
                        z_counter += 1
                        continue

                elif shape.has_text_frame:
                    text_lines = [p.text for p in shape.text_frame.paragraphs]
                    full_text = "\n".join(text_lines).strip()
                    if not full_text:
                        continue
                    if not first_heading:
                        first_heading = full_text.splitlines()[0][:80]
                    first_p = shape.text_frame.paragraphs[0]
                    font_size = 20
                    bold = False
                    italic = False
                    color_hex = ""
                    if first_p.font.size:
                        font_size = int(round(first_p.font.size.pt))
                    elif first_p.runs and first_p.runs[0].font.size:
                        font_size = int(round(first_p.runs[0].font.size.pt))
                    if first_p.font.bold is not None:
                        bold = bool(first_p.font.bold)
                    elif first_p.runs and first_p.runs[0].font.bold is not None:
                        bold = bool(first_p.runs[0].font.bold)
                    if first_p.font.italic is not None:
                        italic = bool(first_p.font.italic)
                    try:
                        rgb = first_p.font.color.rgb
                        if rgb is not None:
                            color_hex = f"#{rgb}"
                    except Exception:
                        pass

                    elements.append(
                        normalize_element(
                            {
                                "kind": "text",
                                "x": x_pct,
                                "y": y_pct,
                                "w": w_pct,
                                "h": h_pct,
                                "z": z_counter,
                                "rotation": rot,
                                "text": full_text,
                                "font_size": font_size,
                                "bold": bold,
                                "italic": italic,
                                "color": color_hex,
                            },
                            z_counter,
                        )
                    )
                    z_counter += 1

            notes_text = ""
            try:
                if ppt_slide.has_notes_slide:
                    notes_text = ppt_slide.notes_slide.notes_text_frame.text.strip()
            except Exception:
                pass

            imported_slides.append(
                {
                    "id": f"imp_{s_idx + 1}",
                    "layout": "blank" if not elements else "title_body",
                    "heading": first_heading or f"Slide {s_idx + 1}",
                    "notes": notes_text,
                    "background": {"color": slide_bg_color} if slide_bg_color else {},
                    "elements": elements,
                }
            )

        inferred_theme = "juno_night" if (bg_lums and (sum(bg_lums) / len(bg_lums)) < 0.45) else "swiss_white"
        stem = Path(filename or "Imported").stem.strip() or "Imported Deck"
        return self.create_deck(
            title=stem,
            dialect=dialect,
            theme_preset=inferred_theme,
            slides=imported_slides or default_starter_slides(stem),
        )
