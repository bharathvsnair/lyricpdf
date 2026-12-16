import subprocess
import sys

import lyricpdf.cli
import lyricpdf.fonts
import lyricpdf.pdf_builder
import lyricpdf.providers
import lyricpdf.romanizer
from lyricpdf.romanizer import interleave_line


def test_modules_import_cleanly() -> None:
    """Ensure all core modules load without ImportError."""
    assert hasattr(lyricpdf.cli, "main")
    assert hasattr(lyricpdf.romanizer, "interleave_line")


def test_cli_help_runs() -> None:
    """Verify the CLI entrypoint launches and prints help."""
    result = subprocess.run(
        [sys.executable, "-m", "lyricpdf.cli", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "--keep-original" in result.stdout


def test_romanizer_skips_english_and_malayalam() -> None:
    _, rom_en = interleave_line("Bohemian Rhapsody")
    _, rom_ml = interleave_line("നിലാവിന്റെ നീലഭസ്മക്കുറിയണിഞ്ഞവളേ")
    assert rom_en is None
    assert rom_ml is None


def test_romanizer_trims_hindi_trailing_schwa() -> None:
    _, rom_hi = interleave_line("तुम ही हो अब दिल")
    assert rom_hi is not None
    assert "tum" in rom_hi.lower()
    assert "dil" in rom_hi.lower()
    assert "tuma" not in rom_hi.lower()