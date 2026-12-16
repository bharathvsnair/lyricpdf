from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class FontSuite:
    regular: Path
    bold: Path
    italic: Path | None
    fallbacks: list[Path]


LATIN_REGULAR_CANDIDATES = [
    "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

LATIN_BOLD_CANDIDATES = [
    "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

LATIN_ITALIC_CANDIDATES = [
    "/usr/share/fonts/google-noto/NotoSans-Italic.ttf",
    "/usr/share/fonts/noto/NotoSans-Italic.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Italic.ttf",
    "/usr/share/fonts/liberation-sans/LiberationSans-Italic.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Oblique.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
]

# Fontconfig queries targeting Indic, Arabic, and CJK scripts
FALLBACK_FC_QUERIES = [
    "Noto Sans Malayalam:style=Regular",
    "Noto Sans Devanagari:style=Regular",
    "Noto Sans Tamil:style=Regular",
    "Noto Sans Telugu:style=Regular",
    "Noto Sans Kannada:style=Regular",
    "Noto Sans Bengali:style=Regular",
    "Noto Sans Arabic:style=Regular",
    "Noto Sans CJK JP:style=Regular",
    "Noto Sans CJK SC:style=Regular",
    "Noto Sans CJK KR:style=Regular",
    "Noto Sans JP:style=Regular",
    "Noto Sans SC:style=Regular",
    "DejaVu Sans:style=Book",
]


def _fc_match(pattern: str) -> Path | None:
    if not shutil.which("fc-match"):
        return None
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{file}", pattern],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        p = Path(out)
        if p.is_file() and p.suffix.lower() in {".ttf", ".otf"}:
            return p
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def _first_existing(paths: list[str], fc_pattern: str) -> Path | None:
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            return p
    return _fc_match(fc_pattern)


def detect_unicode_fonts() -> FontSuite:
    """Detect primary Latin fonts and multilingual fallback fonts on Linux."""
    regular = _first_existing(LATIN_REGULAR_CANDIDATES, "sans:style=Regular")
    bold = _first_existing(LATIN_BOLD_CANDIDATES, "sans:style=Bold") or regular
    italic = _first_existing(LATIN_ITALIC_CANDIDATES, "sans:style=Italic")

    if regular is None or bold is None:
        raise RuntimeError(
            "No TrueType (.ttf) system fonts found. Install 'google-noto-sans-fonts' "
            "(Fedora), 'noto-fonts' (Arch), or 'fonts-noto-core' (Ubuntu)."
        )

    fallbacks: list[Path] = []
    seen = {regular.resolve(), bold.resolve()}
    if italic:
        seen.add(italic.resolve())

    for query in FALLBACK_FC_QUERIES:
        matched = _fc_match(query)
        if matched and matched.resolve() not in seen:
            seen.add(matched.resolve())
            fallbacks.append(matched)

    # Secondary scan of user/system Noto folders for .ttf files missed by fc-match
    search_roots = [Path("/usr/share/fonts"), Path.home() / ".local/share/fonts"]
    for root in search_roots:
        if not root.exists():
            continue
        for candidate in root.rglob("NotoSans*-Regular.ttf"):
            resolved = candidate.resolve()
            if resolved not in seen and "Mono" not in candidate.name:
                seen.add(resolved)
                fallbacks.append(candidate)

    return FontSuite(regular=regular, bold=bold, italic=italic, fallbacks=fallbacks)