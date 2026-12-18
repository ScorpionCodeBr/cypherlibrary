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
        "print(bool(STARTER_WORKS))\n"
        "print(callable(extract_epub_text), Node is not None)\n")
    # The exact starter count is pinned in test_starter.py; pinning
    # it here too made every new classic break a laziness test
    # (found by the full-suite gate on the 0.8.0 tree: 29 != 23).
    assert out.splitlines() == ["True", "True True"]


def test_version_fast_path_loads_no_command_modules():
    out = _run(
        "import sys\n"
        "from cypherlibrary import cli\n"
        "try:\n cli.main(['--version'])\nexcept SystemExit as e:\n assert e.code == 0\n"
        "print(sorted(m for m in sys.modules "
        "if m.startswith('cypherlibrary.')))\n")
    assert out.splitlines()[-1] == "['cypherlibrary.cli']"


def test_cli_helpers_work_without_main_and_keep_substitutions():
    # Module __getattr__ does not resolve internal globals, so a
    # helper called before main() used to die with NameError;
    # cli.webbrowser raised AttributeError; and loading clobbered
    # a name an embedder/test had already substituted.
    out = _run(
        "from cypherlibrary import cli\n"
        "print(cli._reader_url('127.0.0.1', 8789))\n"
        "print(bool(cli.webbrowser))\n")
    assert out.splitlines() == ["http://127.0.0.1:8789", "True"]
    out = _run(
        "from cypherlibrary import cli\n"
        "cli.parse_proxy = lambda spec: 'substituted'\n"
        "print(cli._checked_proxy('anything'))\n")
    assert out == "substituted"


def test_connected_strip_offers_direct_disconnect(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    from cypherlibrary import Node
    from cypherlibrary.reader import Reader
    reader = Reader(Node(name="strip"))
    base = {"running": True, "enabled": True, "syncing": False,
            "peers_known": 2, "last_sync_at": 0, "last_new_works": 0}
    reader.network.status = lambda: dict(base)
    strip = reader._network_strip()
    assert 'action="/network/disconnect"' in strip
    assert reader.form_token in strip  # token-guarded, like the page
    assert "Desconectar da rede" in strip
    reader.network.status = lambda: {**base, "running": False}
    assert "Desligar a rede" in reader._network_strip()
    reader.network.status = lambda: {
        **base, "running": False, "enabled": False}
    assert "/network/disconnect" not in reader._network_strip()
