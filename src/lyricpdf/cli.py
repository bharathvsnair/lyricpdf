from __future__ import annotations

import argparse
from pathlib import Path
import queue

from rich.console import Console
from rich.markdown import args
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from .fonts import FontSuite, detect_unicode_fonts
from .pdf_builder import export_single_pdf, export_songbook_pdf
from .providers import LyricsResult, iter_lyrics_candidates
from .romanizer import needs_romanization

console = Console()
DEFAULT_OUTPUT_DIR = Path.home() / "Documents" / "Lyrics"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lyricpdf",
        description="Fetch song lyrics from multiple providers and export formatted A4 PDFs.",
    )
    parser.add_argument("-t", "--title", help="Song title")
    parser.add_argument("-a", "--artist", help="Artist name")
    parser.add_argument(
        "-b",
        "--batch",
        action="store_true",
        help="Queue multiple songs interactively in one session",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--songbook",
        metavar="BOOK_TITLE",
        help="Merge all fetched songs from this session into a single songbook PDF with ToC",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Auto-accept the first provider match without interactive preview",
    )
    parser.add_argument(
        "--keep-original",
        action="store_true",
        help="Keep original script only (skip automatic interleaved romanisation)",
    )
    return parser


def _preview_and_select(title: str, artist: str, auto_accept: bool) -> LyricsResult | None:
    candidates = iter_lyrics_candidates(title, artist)

    while True:
        with console.status(f"[cyan]Searching lyrics for [bold]{title}[/bold] — {artist}..."):
            result = next(candidates, None)

        if result is None:
            console.print(f"[red]No remaining matches found for '{title}' by '{artist}'.[/red]")
            return None

        if auto_accept:
            console.print(
                f"[green]Matched via [bold]{result.provider}[/bold]:[/green] "
                f"{result.artist} - {result.title}"
            )
            return result

        preview_lines = result.lyrics.splitlines()
        snippet = "\n".join(preview_lines[:16])
        if len(preview_lines) > 16:
            snippet += f"\n[dim]... ({len(preview_lines) - 16} more lines)[/dim]"

        console.print(
            Panel(
                snippet,
                title=f"[bold]{result.title}[/bold] — {result.artist}",
                subtitle=f"Provider: [cyan]{result.provider}[/cyan]",
                border_style="blue",
                padding=(1, 2),
            )
        )

        choice = Prompt.ask(
            "Action",
            choices=["a", "n", "f", "s"],
            default="a",
            show_choices=True,
        )
        # a = accept, n = next provider, f = full text preview, s = skip song
        if choice == "a":
            return result
        if choice == "f":
            console.print(
                Panel(
                    result.lyrics,
                    title=f"[bold]{result.title}[/bold] (Full Lyrics)",
                    subtitle=f"Provider: [cyan]{result.provider}[/cyan]",
                    border_style="green",
                )
            )
            if Confirm.ask("Save this match?", default=True):
                return result
        elif choice == "s":
            console.print("[yellow]Skipped.[/yellow]")
            return None
        # 'n' loops to pull the next provider


def _collect_queue(args: argparse.Namespace) -> list[tuple[str, str]]:
    queue: list[tuple[str, str]] = []

    if args.title and args.artist and not args.batch:
        return [(args.title.strip(), args.artist.strip())]

    if args.title and args.artist:
        queue.append((args.title.strip(), args.artist.strip()))

    if args.batch:
        console.print(
            "[bold cyan]Batch Queue Mode[/bold cyan] "
            "[dim](leave Song Title blank to finish queueing)[/dim]"
        )
        while True:
            title = Prompt.ask(f"Song #{len(queue) + 1} Title", default="").strip()
            if not title:
                break
            artist = Prompt.ask(f"Song #{len(queue) + 1} Artist").strip()
            if artist:
                queue.append((title, artist))
        return queue

    # Default interactive mode: one song, with option to keep adding
    while True:
        title = args.title or Prompt.ask("Song Title").strip()
        artist = args.artist or Prompt.ask("Artist Name").strip()
        args.title = None
        args.artist = None

        if title and artist:
            queue.append((title, artist))

        if not Confirm.ask("Add another song to this session?", default=False):
            break

    return queue


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    try:
        font_suite: FontSuite = detect_unicode_fonts()
    except RuntimeError as exc:
        console.print(f"[bold red]Font Error:[/bold red] {exc}")
        raise SystemExit(1)

    console.print(
        f"[dim]Fonts: {font_suite.regular.name} "
        f"(+{len(font_suite.fallbacks)} Unicode fallbacks)[/dim]"
    )

    queue = _collect_queue(args)
    if not queue:
        console.print("[yellow]No songs entered. Exiting.[/yellow]")
        return

    if not args.yes:
        console.print(
            "[dim]Preview controls: [bold]a[/bold]=accept, "
            "[bold]n[/bold]=next provider, [bold]f[/bold]=full view, [bold]s[/bold]=skip[/dim]"
        )

    saved_songs: list[LyricsResult] = []
    exported_files: list[Path] = []
    use_romanize = not args.keep_original

    for title, artist in queue:
        match = _preview_and_select(title, artist, auto_accept=args.yes)
        if match is None:
            continue
        if use_romanize and needs_romanization(match.lyrics):
            console.print("[dim]Generating interleaved romanisation via uroman...[/dim]")
        pdf_path = export_single_pdf(
            match,
            args.output,
            font_suite=font_suite,
            romanize=use_romanize,
        )
        saved_songs.append(match)
        exported_files.append(pdf_path)
        console.print(f"[green]Saved:[/green] {pdf_path}")

    if not saved_songs:
        console.print("[yellow]No PDFs were generated.[/yellow]")
        return

    # Optional songbook creation for multi-song sessions (or explicit --songbook flag)
    songbook_title = args.songbook
    if not songbook_title and len(saved_songs) > 1 and not args.yes:
        if Confirm.ask("Combine all fetched songs into a single Songbook PDF with ToC?", default=True):
            songbook_title = Prompt.ask("Songbook Title", default="My Lyrics Songbook").strip()

    if songbook_title:
        book_path = export_songbook_pdf(
            saved_songs,
            book_title=songbook_title,
            output_dir=args.output,
            font_suite=font_suite,
            romanize=use_romanize
        )
        exported_files.append(book_path)
        console.print(f"[bold green]Songbook created:[/bold green] {book_path}")

    # Final summary table
    table = Table(title="Exported PDFs", show_lines=False)
    table.add_column("File", style="cyan")
    table.add_column("Location", style="dim")
    for path in exported_files:
        table.add_row(path.name, str(path.parent))
    console.print(table)


if __name__ == "__main__":
    main()