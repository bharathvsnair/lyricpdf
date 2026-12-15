from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF

from .fonts import FontSuite, detect_unicode_fonts
from .providers import LyricsResult
from .romanizer import interleave_line

INVALID_FILENAME_CHARS = re.compile(r'[\\/*?:"<>|\x00-\x1f]')


def sanitize_filename(name: str) -> str:
    cleaned = INVALID_FILENAME_CHARS.sub("", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().rstrip(".")
    return cleaned or "Untitled"


def song_filename(artist: str, title: str) -> str:
    return f"{sanitize_filename(artist)} - {sanitize_filename(title)}.pdf"


class LyricsPDF(FPDF):
    def __init__(self, font_suite: FontSuite, footer_source: str = "") -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.footer_source = footer_source
        self.has_italic = font_suite.italic is not None

        self.set_margins(left=22, top=22, right=22)
        self.set_auto_page_break(auto=True, margin=20)
        self.alias_nb_pages()

        # Enable complex script shaping (Indic/Arabic ligatures) if uharfbuzz is installed
        try:
            import uharfbuzz  # noqa: F401

            self.set_text_shaping(True)
        except Exception:
            pass

        self.add_font("BodyFont", style="", fname=str(font_suite.regular))
        self.add_font("BodyFont", style="B", fname=str(font_suite.bold))
        if font_suite.italic:
            self.add_font("BodyFont", style="I", fname=str(font_suite.italic))

        fallback_names: list[str] = []
        for idx, fb_path in enumerate(font_suite.fallbacks):
            fb_name = f"Fallback_{idx}"
            try:
                self.add_font(fb_name, style="", fname=str(fb_path))
                fallback_names.append(fb_name)
            except Exception:
                continue

        if fallback_names:
            self.set_fallback_fonts(fallback_names, exact_match=False)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_draw_color(220, 220, 220)
        self.set_line_width(0.2)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)

        self.set_font("BodyFont", style="", size=8.5)
        self.set_text_color(130, 130, 130)
        if self.footer_source:
            self.cell(0, 5, f"Source: {self.footer_source}", align="L")
        self.set_x(self.l_margin)
        self.cell(0, 5, f"Page {self.page_no()} of {{nb}}", align="R")

    def render_song(
        self,
        item: LyricsResult,
        add_toc_entry: bool = False,
        romanize: bool = True,
    ) -> None:
        self.footer_source = item.provider
        self.add_page()

        if add_toc_entry:
            self.start_section(f"{item.title} — {item.artist}", level=0)

        # Heading: Song Title
        self.set_text_color(20, 20, 20)
        self.set_font("BodyFont", style="B", size=20)
        self.multi_cell(0, 9.5, item.title, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

        # Subtitle: Artist Name
        self.set_text_color(95, 95, 95)
        self.set_font("BodyFont", style="I" if self.has_italic else "", size=12)
        self.multi_cell(0, 6.5, item.artist, new_x="LMARGIN", new_y="NEXT")
        self.ln(4)

        # Subtle horizontal divider
        self.set_draw_color(195, 195, 195)
        self.set_line_width(0.35)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(7)

        # Body: Stanza-by-stanza layout with optional interleaved romanisation
        orig_line_h = 6.0
        rom_line_h = 4.8
        pair_gap = 1.4
        stanza_gap = 4.5
        usable_width = self.epw
        max_page_height = self.page_break_trigger - self.t_margin
        rom_style = "I" if self.has_italic else ""

        stanzas = [s.strip() for s in item.lyrics.split("\n\n") if s.strip()]
        for stanza in stanzas:
            # Precompute (original, romanized) pairs for accurate pagination
            pairs: list[tuple[str, str | None]] = [
                interleave_line(line) if romanize else (line, None)
                for line in stanza.splitlines()
            ]

            # Estimate total stanza height
            stanza_height = 0.0
            for orig, rom in pairs:
                self.set_font("BodyFont", style="", size=11)
                orig_lines = max(1, int(self.get_string_width(orig) // usable_width) + 1)
                stanza_height += orig_lines * orig_line_h

                if rom:
                    self.set_font("BodyFont", style=rom_style, size=9.5)
                    rom_lines = max(1, int(self.get_string_width(rom) // usable_width) + 1)
                    stanza_height += rom_lines * rom_line_h + pair_gap

            remaining_space = self.page_break_trigger - self.get_y()
            if stanza_height > remaining_space and stanza_height < max_page_height:
                self.add_page()

            # Render lines
            for orig, rom in pairs:
                has_malayalam = any(0x0D00 <= ord(ch) <= 0x0D7F for ch in orig)
                active_font = (
                    getattr(self, "malayalam_font", None)
                    if has_malayalam
                    else None
                ) or "BodyFont"

                self.set_text_color(35, 35, 35)
                self.set_font(active_font, style="", size=11)
                self.multi_cell(0, orig_line_h, orig, new_x="LMARGIN", new_y="NEXT")

                if rom:
                    self.set_text_color(115, 115, 115)
                    self.set_font("BodyFont", style=rom_style, size=9.5)
                    self.multi_cell(0, rom_line_h, rom, new_x="LMARGIN", new_y="NEXT")
                    self.ln(pair_gap)

            self.ln(stanza_gap)


def export_single_pdf(
    item: LyricsResult,
    output_dir: Path,
    font_suite: FontSuite | None = None,
    romanize: bool = True,
) -> Path:
    suite = font_suite or detect_unicode_fonts()
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / song_filename(item.artist, item.title)

    pdf = LyricsPDF(font_suite=suite, footer_source=item.provider)
    pdf.render_song(item, add_toc_entry=False, romanize=romanize)
    pdf.output(str(out_path))
    return out_path


def _render_songbook_toc(pdf: FPDF, outline: list) -> None:
    pdf.set_text_color(20, 20, 20)
    pdf.set_font("BodyFont", style="B", size=16)
    pdf.cell(0, 10, "Table of Contents", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(195, 195, 195)
    pdf.set_line_width(0.3)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    pdf.set_font("BodyFont", style="", size=11)
    pdf.set_text_color(40, 40, 40)

    for idx, section in enumerate(outline, start=1):
        link = pdf.add_link(page=section.page_number)
        label = f"{idx}. {section.name}"
        page_str = str(section.page_number)

        page_w = pdf.get_string_width(page_str) + 4
        label_w = pdf.epw - page_w
        pdf.cell(label_w, 7.5, label, link=link)
        pdf.cell(page_w, 7.5, page_str, align="R", link=link, new_x="LMARGIN", new_y="NEXT")


def export_songbook_pdf(
    items: list[LyricsResult],
    book_title: str,
    output_dir: Path,
    font_suite: FontSuite | None = None,
    romanize: bool = True,
) -> Path:
    suite = font_suite or detect_unicode_fonts()
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{sanitize_filename(book_title)} (Songbook).pdf"

    pdf = LyricsPDF(font_suite=suite, footer_source=book_title)

    # Cover Page
    pdf.add_page()
    pdf.ln(65)
    pdf.set_text_color(20, 20, 20)
    pdf.set_font("BodyFont", style="B", size=28)
    pdf.multi_cell(0, 13, book_title, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_text_color(100, 100, 100)
    pdf.set_font("BodyFont", style="", size=12)
    pdf.cell(0, 8, f"{len(items)} Songs", align="C", new_x="LMARGIN", new_y="NEXT")

    # Dynamic Table of Contents page(s)
    pdf.add_page()
    pdf.insert_toc_placeholder(_render_songbook_toc, allow_extra_pages=True)

    # Each song starts cleanly on a new page
    for item in items:
        pdf.render_song(item, add_toc_entry=True, romanize=romanize)

    pdf.output(str(out_path))
    return out_path