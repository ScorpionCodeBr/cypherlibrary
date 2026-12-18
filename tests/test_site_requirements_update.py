"""Hidden clients on 0.20.0: 959 words to the button, no
requirements, no how-to-update. The download section now answers
those before the button, with only measured claims."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "site"
        / "index.html").read_text(encoding="utf-8")
SECTION = HTML.split('<section id="baixar">', 1)[1]


def test_button_comes_before_the_changelog_wall():
    button = SECTION.index("Baixar o LIV para Windows")
    words = len(re.sub(r"<[^>]+>", " ", SECTION[:button]).split())
    assert words < 350, words
    assert button < SECTION.index("Nesta versão")


def test_requirements_update_and_blue_warning_above_the_button():
    before = SECTION[:SECTION.index("Baixar o LIV para Windows")]
    for phrase in ("64 bits", "34 MB", "Python 3.10",
                   "por cima", "prateleira mora fora",
                   "rodapé de cada página", "Cópia de segurança",
                   "aviso azul", "Mais informações"):
        assert phrase in before, phrase
