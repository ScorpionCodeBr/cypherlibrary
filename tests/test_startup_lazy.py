"""Startup must not compile the book extractors or bundled classics.

Regression: every launch (even ``--version`` and the reader home
page) imported the EPUB/PDF extractors and the megabytes of bundled
classics through the package ``__init__``, the starter shelf, the
full-text module, and the reader, so the single-file app took
several seconds to open. Those load on first actual use now; the
public API surface is unchanged.
"""

import subprocess
import sys


def _run(code: str) -> str:
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def test_importing_package_loads_no_extractors_or_classics():
    out = _run(
        "import cypherlibrary, sys\n"
        "heavy = [m for m in sys.modules if m.endswith("
        "('epub_text', 'pdf_text', 'classics_bundled', 'reader'))]\n"
        "print(heavy)\n"
        "print(cypherlibrary.__version__)\n")
    assert out.splitlines()[0] == "[]"


def test_importing_reader_loads_no_extractors_until_rendering():
    out = _run(
        "import cypherlibrary.reader as reader, sys\n"
        "print([m for m in sys.modules if m.endswith('epub_text')])\n"
        "print(reader._emphasized_html('palavra', set()))\n"
        "print(bool([m for m in sys.modules "
        "if m.endswith('epub_text')]))\n")
    lines = out.splitlines()
    assert lines[0] == "[]"
    assert "palavra" in lines[1]
    assert lines[2] == "True"


def test_public_api_and_starter_still_resolve():
    out = _run(
        "from cypherlibrary import Node, STARTER_WORKS, extract_epub_text\n"
        "print(len(STARTER_WORKS))\n"
        "print(callable(extract_epub_text), Node is not None)\n")
    assert out.splitlines() == ["23", "True True"]
