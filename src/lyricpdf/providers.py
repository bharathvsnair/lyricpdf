from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

import requests
import syncedlyrics

TIMESTAMP_RE = re.compile(r"\[(?:\d{1,3}:)?\d{1,2}:\d{2}(?:\.\d{1,3})?\]")
ENHANCED_TAG_RE = re.compile(r"<(?:\d{1,3}:)?\d{1,2}:\d{2}(?:\.\d{1,3})?>")
METADATA_TAG_RE = re.compile(
    r"^\[(?:ar|ti|al|au|by|offset|re|ve|length):.*\]$",
    re.IGNORECASE,
)


@dataclass
class LyricsResult:
    title: str
    artist: str
    provider: str
    lyrics: str


def clean_lyrics(raw: str) -> str:
    """Strip LRC timestamps and metadata tags while preserving stanza breaks."""
    cleaned_lines: list[str] = []
    for line in raw.splitlines():
        stripped = line.strip()
        if METADATA_TAG_RE.match(stripped):
            continue
        no_ts = TIMESTAMP_RE.sub("", line)
        no_ts = ENHANCED_TAG_RE.sub("", no_ts).rstrip()
        cleaned_lines.append(no_ts)

    text = "\n".join(cleaned_lines).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def _fetch_lrclib_direct(title: str, artist: str) -> str | None:
    try:
        resp = requests.get(
            "https://lrclib.net/api/get",
            params={"track_name": title, "artist_name": artist},
            headers={"User-Agent": "lyricpdf/0.1.0"},
            timeout=8,
        )
        if resp.status_code == 200:
            data = resp.json()
            return data.get("plainLyrics") or data.get("syncedLyrics")
    except requests.RequestException:
        return None
    return None


def _fetch_lyrics_ovh(title: str, artist: str) -> str | None:
    try:
        url = (
            f"https://api.lyrics.ovh/v1/"
            f"{requests.utils.quote(artist)}/{requests.utils.quote(title)}"
        )
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200:
            return resp.json().get("lyrics")
    except requests.RequestException:
        return None
    return None


def iter_lyrics_candidates(title: str, artist: str) -> Iterator[LyricsResult]:
    """Yield deduplicated lyrics candidates one provider at a time."""
    query = f"{title} {artist}".strip()
    synced_providers = ["Lrclib", "Musixmatch", "NetEase", "Genius", "Megalobiz"]
    seen_hashes: set[int] = set()

    for provider in synced_providers:
        try:
            raw = syncedlyrics.search(query, providers=[provider])
        except Exception:  # noqa: BLE001
            raw = None

        if raw:
            cleaned = clean_lyrics(raw)
            digest = hash(cleaned)
            if cleaned and digest not in seen_hashes:
                seen_hashes.add(digest)
                yield LyricsResult(
                    title=title,
                    artist=artist,
                    provider=provider,
                    lyrics=cleaned,
                )

    direct_fallbacks = [
        ("LRCLIB API", _fetch_lrclib_direct),
        ("lyrics.ovh", _fetch_lyrics_ovh),
    ]
    for name, fetcher in direct_fallbacks:
        raw = fetcher(title, artist)
        if raw:
            cleaned = clean_lyrics(raw)
            digest = hash(cleaned)
            if cleaned and digest not in seen_hashes:
                seen_hashes.add(digest)
                yield LyricsResult(
                    title=title,
                    artist=artist,
                    provider=name,
                    lyrics=cleaned,
                )