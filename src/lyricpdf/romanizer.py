from __future__ import annotations

import unicodedata
from functools import lru_cache

from indic_transliteration import sanscript
import uroman as ur
import re

# Match a trailing inherent schwa ('a') in OPTITRANS when preceded by
# at least one vowel and one or more consonants (leaves uppercase 'A' intact).
_HINDI_TRAILING_SCHWA_RE = re.compile(r"([aeiouAEIOUR][^aeiouAEIOUR\W\d_]+)a\b")

# Unicode block name prefix -> indic-transliteration sanscript constant
INDIC_SCRIPT_MAP: dict[str, str] = {
    "DEVANAGARI": sanscript.DEVANAGARI,
    "TAMIL": sanscript.TAMIL,
    "TELUGU": sanscript.TELUGU,
    "KANNADA": sanscript.KANNADA,
    "BENGALI": sanscript.BENGALI,
    "GUJARATI": sanscript.GUJARATI,
    "GURMUKHI": sanscript.GURMUKHI,
    "ORIYA": sanscript.ORIYA,
}


@lru_cache(maxsize=1)
def _get_uroman() -> ur.Uroman:
    return ur.Uroman()


def _detect_indic_script(text: str) -> str | None:
    """Return the sanscript constant if text contains a supported non-Malayalam Indic script."""
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        for prefix, scheme in INDIC_SCRIPT_MAP.items():
            if prefix in name:
                return scheme
    return None


def needs_romanization(text: str) -> bool:
    """Return True if text contains any alphabetic character outside Latin and Malayalam."""
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        if "LATIN" in name or "MALAYALAM" in name:
            continue
        return True
    return False


def _romanize_indic(text: str, source_scheme: str, style: str = "lay") -> str:
    """Transliterate an Indic string to readable Latin text."""
    if style == "iast":
        return sanscript.transliterate(text, source_scheme, sanscript.IAST)

    optitrans = sanscript.transliterate(text, source_scheme, sanscript.OPTITRANS)
    if source_scheme == sanscript.DEVANAGARI:
        optitrans = _HINDI_TRAILING_SCHWA_RE.sub(r"\1", optitrans)

    return sanscript.SCHEMES[sanscript.OPTITRANS].to_lay_indian(optitrans)


def interleave_line(line: str, indic_style: str = "lay") -> tuple[str, str | None]:
    """Return (original_line, romanized_line | None) for a single lyric line."""
    stripped = line.strip()
    if not stripped or not needs_romanization(stripped):
        return line, None

    indic_scheme = _detect_indic_script(stripped)
    if indic_scheme:
        romanized = _romanize_indic(stripped, indic_scheme, style=indic_style).strip()
    else:
        romanized = _get_uroman().romanize_string(stripped).strip()

    if not romanized or romanized.lower() == stripped.lower():
        return line, None

    return line, romanized