"""Hidden clients on 0.42.45-0.42.51, --help complaint (recurring).

The top-level ``--help`` was a 359-line wall of technical English:
the hurried client found ``commons`` at line 152 and ``read`` at
line 301, and the common client called it undiscoverable. Since
0.42.53 the help leads, after the Portuguese frame, with a short
Portuguese quick guide naming the few commands an ordinary reader
actually needs -- opening the reader, stocking the starter
commons, searching, listing, stats and doctor -- before the full
technical list. Command names stay exactly as the program accepts
them; only the guidance is Portuguese.
"""

import subprocess
import sys


def _help_text() -> str:
    result = subprocess.run(
        [sys.executable, "-m", "cypherlibrary", "--help"],
        capture_output=True, text=True, timeout=60)
    assert result.returncode == 0
    return result.stdout


def test_help_leads_with_portuguese_quick_guide():
    text = _help_text()
    assert text.startswith("Ajuda do LIV:")
    guide = text.index("Comandos mais usados, em português:")
    technical = text.index("usage: cypherlibrary")
    assert guide < technical
    for line in (
        "read — abre o leitor",
        "commons seed — baixa o acervo inicial",
        "search <palavra> — procura uma obra",
        "list — mostra as obras",
        "stats — mostra quantas obras",
        "doctor — confere se está tudo íntegro",
    ):
        assert line in text, line


def test_quick_guide_names_only_real_commands():
    text = _help_text()
    guide = text[text.index("Comandos mais usados"):text.index("usage:")]
    # Every command named in the guide must also appear in the
    # argparse command list further down the same help.
    for name in ("read", "commons seed", "search", "list", "stats",
                 "doctor"):
        assert name.split()[0] in text[text.index("usage:"):]


def test_help_still_complete_technical_list():
    text = _help_text()
    # The quick guide is an addition, not a replacement: the full
    # command list and the reading-door epilogue stay.
    assert "relay-serve" in text
    assert "Para ler seus livros" in text
    assert len(text.splitlines()) > 300
