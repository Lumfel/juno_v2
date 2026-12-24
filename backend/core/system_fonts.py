"""Read-only, 100% offline OS System Font Enumeration for Juno Word & Slides.

- Windows: reads `HKLM` + `HKCU` `SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Fonts`
  via stdlib `winreg`, with `%WINDIR%\\Fonts` filename fallback.
- Linux / macOS: queries `fc-list : family` (`shell=False`, 3s timeout) with
  `/usr/share/fonts`, `/usr/local/share/fonts`, and macOS `Library/Fonts` fallback.
- Returns sorted, deduplicated clean font family names (never executes untrusted files).
"""

from __future__ import annotations

import functools
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

_PARENS_RE = re.compile(r"\s*\([^)]*\)\s*$")
_STYLE_SUFFIX_RE = re.compile(
    r"(?:[\s_-]+(?:regular|normal|roman|book|bold|italic|oblique|slanted|light|extralight|"
    r"ultralight|semilight|medium|semibold|demibold|demi|extrabold|ultrabold|black|heavy|"
    r"thin|hairline|condensed|narrow|compressed|extended|expanded|variable|display|text|"
    r"alt|pro|std|lt|mt|bt|w\d+))+$",
    re.IGNORECASE,
)
_FONT_EXTS = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2"}

# Safe cross-platform starter fallback if OS inspection is completely unavailable
FALLBACK_FONTS: tuple[str, ...] = (
    "Arial",
    "Calibri",
    "Cambria",
    "Consolas",
    "Courier New",
    "Georgia",
    "Inter",
    "Segoe UI",
    "Tahoma",
    "Times New Roman",
    "Trebuchet MS",
    "Verdana",
)


def _clean_font_family_name(raw_name: str) -> list[str]:
    """Normalize a Windows registry / font display entry into clean unique family name(s)."""
    text = (raw_name or "").strip()
    if not text:
        return []
    # Strip trailing `(TrueType)`, `(OpenType)`, `(All res)`, etc.
    while True:
        stripped = _PARENS_RE.sub("", text).strip()
        if stripped == text:
            break
        text = stripped

    # Split TTC combined names (`Cambria & Cambria Math`, `Yu Gothic & Yu Gothic UI`)
    parts = [p.strip() for p in re.split(r"\s*&\s*", text) if p.strip()]
    out: list[str] = []
    for part in parts:
        # Iteratively strip trailing weight/style suffixes while never emptying the name
        fam = part
        for _ in range(3):
            nxt = _STYLE_SUFFIX_RE.sub("", fam).strip(" -_")
            if not nxt or nxt == fam or len(nxt) < 2:
                break
            fam = nxt
        fam = re.sub(r"\s+", " ", fam).strip()
        # Skip icon/bitmap noise or internal `@`-prefixed vertical CJK aliases
        if len(fam) < 2 or fam.startswith("@") or fam.isdigit():
            continue
        out.append(fam)
    return out


def _scan_font_directory(directory: Path) -> set[str]:
    families: set[str] = set()
    if not directory.is_dir():
        return families
    try:
        for entry in directory.rglob("*"):
            if entry.is_file() and entry.suffix.lower() in _FONT_EXTS:
                stem = re.sub(r"[_-]+", " ", entry.stem)
                for fam in _clean_font_family_name(stem):
                    families.add(fam)
    except OSError:
        pass
    return families


def _enumerate_windows_fonts() -> set[str]:
    families: set[str] = set()
    try:
        import winreg  # type: ignore[import-not-found]

        subkey = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    idx = 0
                    while True:
                        try:
                            val_name, _val_data, _val_type = winreg.EnumValue(key, idx)
                            idx += 1
                            for fam in _clean_font_family_name(str(val_name)):
                                families.add(fam)
                        except OSError:
                            break
            except OSError:
                continue
    except Exception:
        pass

    # Fallback scan of %WINDIR%\Fonts if registry returned nothing
    if not families:
        windir_env = os.environ.get("WINDIR")
        if windir_env:
            families |= _scan_font_directory(Path(windir_env) / "Fonts")
    return families


def _enumerate_posix_fonts() -> set[str]:
    families: set[str] = set()
    fc_list = shutil.which("fc-list")
    if fc_list:
        try:
            proc = subprocess.run(
                [fc_list, ":", "family"],
                shell=False,
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                for line in proc.stdout.splitlines():
                    for piece in line.split(","):
                        cleaned = piece.strip()
                        if cleaned and len(cleaned) >= 2 and not cleaned.startswith("@"):
                            families.add(cleaned)
        except Exception:
            pass

    if not families:
        home = Path.home()
        dirs = (
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            home / ".local" / "share" / "fonts",
            home / ".fonts",
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            home / "Library" / "Fonts",
        )
        for d in dirs:
            families |= _scan_font_directory(d)
    return families


@functools.lru_cache(maxsize=1)
def _cached_system_fonts() -> tuple[str, ...]:
    if sys.platform == "win32":
        raw = _enumerate_windows_fonts()
    else:
        raw = _enumerate_posix_fonts()

    # Case-insensitive deduplication preferring the first clean title-cased form
    dedup: dict[str, str] = {}
    for fam in sorted(raw, key=lambda s: (s.lower(), s)):
        key = fam.lower()
        if key not in dedup:
            dedup[key] = fam

    if not dedup:
        return FALLBACK_FONTS
    return tuple(sorted(dedup.values(), key=lambda s: s.lower()))


def list_system_fonts(*, refresh: bool = False) -> dict[str, Any]:
    """Return sorted unique OS-installed font family names (offline, cached)."""
    if refresh:
        _cached_system_fonts.cache_clear()
    fonts = list(_cached_system_fonts())
    return {
        "fonts": fonts,
        "count": len(fonts),
        "platform": sys.platform,
        "used_ai": False,
    }
