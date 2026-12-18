"""A Falência enters the shelf (0.4.15): one verified
public-domain work, in the site, the bundled starter shelf and
the signed catalog declarations, with the 1901 spelling said
out loud."""

import hashlib
import json
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "8a63e91cb2f39c0030c466b1ebe51902794686ff78777693282a215f13a1bd6a"


def test_falencia_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "A Falência")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Júlia Lopes de Almeida", 1934, 1901, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "A Falência")
    assert (source.sha256, source.size, source.format) == (
        SHA, 266917, "epub")
    assert "second edition" in source.edition
    assert "1901" in source.edition
    data = (ROOT / "site/books/a-falencia.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 266917


def test_falencia_on_site_with_original_spelling_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "segunda edição de 1901, ortografia original" in html
    assert (html.index(">A Cidade e as Serras<")
            < html.index(">A Falência<")
            < html.index(">A Pata da Gazela<"))
    read = (ROOT / "site/read/a-falencia.html").read_text(
        encoding="utf-8")
    assert "Júlia Lopes de Almeida" in read
    assert "ortografia original" in read
    assert "Fonte e direitos" in read
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "A Falência" and w["sha256"] == SHA
               for w in works)


def test_falencia_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "A Falência")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
