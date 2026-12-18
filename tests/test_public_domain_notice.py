"""A work of yours, or one in the public domain — said out loud.

2026-12-17: the invitation "bring your own" must make the rights
rule impossible to miss. 2026-12-18, hidden clients: the old
wording ("public-domain works only", your own text only through
Write) forbade the reader's own PDF or EPUB on the very page the
oversized-text error sent them to, while the software accepted it
all along. These tests pin the one coherent rule -- your own book
or article in any format, someone else's work only in the public
domain -- on the empty shelf, the Add-a-book page (before the
form, not only in a footer note), the Write page, and the public
site, in Portuguese and in English.
"""

import re
from pathlib import Path

import pytest

from cypherlibrary.display import DisplaySettings
from cypherlibrary.node import Node
from cypherlibrary.reader import Reader

SITE = Path(__file__).resolve().parent.parent / "site" / "index.html"


def _text(page: bytes) -> str:
    html = re.sub(r"<style>.*?</style>", "", page.decode(), flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _reader(language: str) -> Reader:
    display = DisplaySettings()
    display.language = language
    return Reader(Node(name="empty"), display=display)


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_empty_shelf_invitation_says_public_domain_only():
    pt = _text(_reader("pt-BR").home())
    assert "Ou traga as suas — obra sua, ou de domínio público" in pt
    assert "o seu próprio livro ou artigo" in pt
    assert "obra de outra pessoa em domínio público" in pt
    assert "escreva seu próprio texto" in pt
    en = _text(_reader("en").home())
    assert ("Or bring your own — a work of yours, or one in the "
            "public domain") in en
    assert "your own book or article" in en
    assert "write your own text" in en


def test_add_page_warns_before_the_form():
    for language, needle in (
            ("pt-BR", "Obra sua, ou de domínio público."),
            ("en", "A work of yours, or one in the public domain.")):
        page = _reader(language).add_page().decode()
        assert needle in _text(page.encode())
        # The warning is impossible to miss: it sits before the
        # upload form, not only in the small print after it.
        assert page.index("rights-note") < page.index(
            '<form action="/add"')
    pt = _text(_reader("pt-BR").add_page())
    assert "O seu próprio livro ou artigo entra aqui em qualquer formato" in pt
    assert "Obra de outra pessoa, só se for de domínio público" in pt
    assert "declaração assinada sobre os direitos" in pt
    assert "Só obras em domínio público" not in pt
    en = _text(_reader("en").add_page())
    assert "Your own book or article belongs here in any format" in en
    assert "signed claim about the rights" in en
    assert "Public-domain works only" not in en
    # The old, vaguer wording is gone.
    assert "right to share" not in en
    assert "direito de compartilhar" not in pt


def test_write_page_own_text_exception_and_third_party_rule():
    pt_page = _reader("pt-BR").write_page().decode()
    pt = _text(pt_page.encode())
    assert "O seu texto é seu para publicar." in pt
    assert "obra de terceiro só entra aqui se for de domínio público" in pt
    assert pt_page.index("rights-note") < pt_page.index(
        '<form action="/write/draft"')  # Enter keeps a draft
    en = _text(_reader("en").write_page())
    assert "Your own text is yours to publish." in en
    assert ("a third party's work belongs here only if it is in "
            "the public domain") in en


def test_site_says_it_in_the_how_it_works_section():
    site = SITE.read_text(encoding="utf-8")
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", site))
    assert "Ou traga as suas — obra sua, ou de domínio público" in text
    assert "o seu próprio livro ou artigo, em qualquer formato" in text
    assert "escreva seu próprio texto" in text
    assert "Livro de outra pessoa, só em domínio público" in text
    # Visible in the main flow, not buried in a footer.
    assert site.index("Ou traga as suas") < site.index('id="baixar"')
