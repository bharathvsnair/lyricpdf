# lyricpdf

[![Release](https://img.shields.io/github/v/release/bharathvsnair/lyricpdf?style=flat-square&color=blue)](https://github.com/bharathvsnair/lyricpdf/releases)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/github/license/bharathvsnair/lyricpdf?style=flat-square&color=green)](https://github.com/bharathvsnair/lyricpdf/blob/main/LICENSE)
[![Platform](https://img.shields.io/badge/platform-Linux-FCC624?style=flat-square&logo=linux&logoColor=black)](https://github.com/bharathvsnair/lyricpdf)

A self-contained Linux command-line tool in Python that fetches song lyrics across multiple providers and exports print-ready A4 PDFs (and multi-song songbooks) with automatic Unicode font detection and interleaved romanisation.

## Features

- **Multi-provider fallback:** Queries `syncedlyrics` (LRCLIB, Musixmatch, NetEase, Genius, Megalobiz) plus direct LRCLIB and `lyrics.ovh` fallbacks, stripping LRC timestamps automatically.
- **Interactive preview & retry:** Preview matches in a Rich terminal panel and skip to the next provider if a match is inaccurate.
- **Clean A4 PDF layout:** Powered by `fpdf2` with zero native C/Pango dependencies, stanza-aware pagination, and page-numbered source footers.
- **Unicode & Indic shaping:** Automatically detects system Latin, Indic, and CJK TrueType fonts, with optional HarfBuzz (`uharfbuzz`) complex script shaping.
- **Automatic interleaved romanisation:** Leaves English and Malayalam as-is, while automatically adding singable romanised lines beneath Hindi/other Indic scripts (`indic-transliteration` with Hindi schwa trimming) and global scripts (`uroman`). Disable anytime with `--keep-original`.
- **Batch & Songbook mode:** Queue multiple songs in one session and optionally merge them into a single songbook PDF with a clickable Table of Contents.

## Installation

### 1. Install `pipx` and Unicode Fonts (Recommended)

- **Fedora:**
  ```bash
  sudo dnf install pipx google-noto-sans-fonts google-noto-sans-malayalam-fonts google-noto-sans-devanagari-fonts google-noto-sans-cjk-fonts
  ```
- **Arch Linux:**
  ```bash
  sudo pacman -S python-pipx noto-fonts noto-fonts-cjk noto-fonts-extra
  ```
- **Ubuntu / Debian:**
  ```bash
  sudo apt install pipx fonts-noto-core fonts-noto-cjk fonts-noto-extra
  ```

### 2. Install `lyricpdf`

Install directly from GitHub with Indic shaping enabled:

```bash
pipx ensurepath
pipx install "git+[https://github.com/bharathvsnair/lyricpdf.git#egg=lyricpdf](https://github.com/bharathvsnair/lyricpdf.git#egg=lyricpdf)[shaping]"
```

Or clone and install locally:

```bash
git clone [https://github.com/bharathvsnair/lyricpdf.git](https://github.com/bharathvsnair/lyricpdf.git)
cd lyricpdf
pipx install ".[shaping]"
```

## Usage

```bash
# Interactive mode (prompts for song title, artist, and optional queue)
lyricpdf

# Export a single song directly
lyricpdf -t "Bohemian Rhapsody" -a "Queen"

# Auto-accept the first match and save to a custom directory
lyricpdf -t "Tum Hi Ho" -a "Arijit Singh" -y -o ~/Desktop/Lyrics

# Keep original script only (skip interleaved romanisation)
lyricpdf -t "Tum Hi Ho" -a "Arijit Singh" --keep-original

# Batch queue + merged Songbook PDF with Table of Contents
lyricpdf --batch --songbook "Acoustic Night"
```

### CLI Options

| Flag | Description |
| :--- | :--- |
| `-t`, `--title` | Song title |
| `-a`, `--artist` | Artist name |
| `-b`, `--batch` | Queue multiple songs interactively |
| `-o`, `--output` | Output directory (default: `~/Documents/Lyrics`) |
| `--songbook TITLE` | Merge all fetched songs into a single songbook PDF with ToC |
| `--keep-original` | Disable automatic interleaved romanisation |
| `-y`, `--yes` | Auto-accept the first provider match without preview |

## License

MIT License — see [LICENSE](LICENSE) for details.