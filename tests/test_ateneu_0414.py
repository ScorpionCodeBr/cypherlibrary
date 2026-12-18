"""O Ateneu enters the shelf (0.4.14): one verified public-domain
work, in the site, the bundled starter shelf and the signed
catalog declarations, with the 1905 spelling said out loud."""

import hashlib
import json
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "ab11ca06741c73a586d41017176b840da56bd4a73e712828200340200838e6eb"


def test_ateneu_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "O Ateneu")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Raul Pompeia", 1895, 1888, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "O Ateneu")
    assert (source.sha256, source.size, source.format) == (
        SHA, 275672, "epub")
    assert "definitive second edition" in source.edition
    assert "1905" in source.edition
    data = (ROOT / "site/books/o-ateneu.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 275672


def test_ateneu_on_site_with_original_spelling_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição definitiva de 1905, ortografia original" in html
    assert html.index(">O Ateneu<") < html.index(">O Cortiço<")
    read = (ROOT / "site/read/o-ateneu.html").read_text(
        encoding="utf-8")
    assert "Raul Pompeia" in read and "ortografia original" in read
    assert "Fonte e direitos" in read
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "O Ateneu" and w["sha256"] == SHA
               for w in works)


def test_ateneu_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "O Ateneu")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
