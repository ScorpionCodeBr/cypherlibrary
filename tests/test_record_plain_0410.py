"""A book's record page speaks to its reader (0.4.10).

The signed record of a bundled classic is written for curators:
language "pt", format "epub", a size in raw bytes, and the
license, provenance and tags in English template prose. The work
page showed all of it verbatim, so the first book a Brazilian
reader opened greeted them with English bureaucracy. Display now
translates only what is known -- language and format codes, a
human size, LIV's own tags, and the exact license / provenance /
edition templates LIV itself signs -- and keeps the signed values
untouched, one fold away, under "Record details". Words a curator
wrote freely are never translated, summarised, or hidden: an
unknown value appears exactly as written, escaped.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.i18n import (
    display_format, display_language, display_size, known_edition,
    known_license, known_provenance, display_tags)
from cypherlibrary.reader import Reader
from cypherlibrary.starter import seed_starter


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


LICENSE = (
    "Public domain: the author died in 1908, so a "
    "life-plus-70-years term has expired, and the source catalog "
    "states this copy is public domain in the USA. The operator "
    "checks the edition in hand before signing.")
PROVENANCE = (
    "Curated public-domain source copy, source eBook #55752 "
    "(catalog page https://www.gutenberg.org/ebooks/55752); "
    "fetched from the stated address and checked by the operator "
    "before signing.")


def test_codes_and_sizes_read_like_a_person():
    assert display_language("pt-BR", "pt") == "português"
    assert display_language("pt-BR", "pt-BR") == "português (Brasil)"
    assert display_language("pt-BR", "en") == "inglês"
    assert display_language("pt-BR", "fr") == "francês"
    assert display_language("en", "pt") == "Portuguese"
    # Unknown codes and free words are the curator's, as written.
    assert display_language("pt-BR", "xx-klingon") == "xx-klingon"
    assert display_language("pt-BR", "língua do autor") == \
        "língua do autor"
    assert display_format("pt-BR", "epub") == "EPUB"
    assert display_format("pt-BR", "pdf") == "PDF"
    assert display_format("pt-BR", "txt") == "texto (TXT)"
    assert display_format("en", "txt") == "text (TXT)"
    assert display_format("pt-BR", "cbz") == "cbz"
    assert display_size("pt-BR", 227279) == "227,3 KB"
    assert display_size("pt-BR", 16078088) == "16,1 MB"
    assert display_size("en", 227279) == "227.3 KB"
    assert display_size("pt-BR", 1) == "1 byte"
    assert display_size("pt-BR", 512) == "512 bytes"
    assert display_size("pt-BR", 2000) == "2 KB"


def test_only_livs_own_templates_are_translated():
    license_pt = known_license("pt-BR", LICENSE)
    assert license_pt.startswith("Domínio público")
    assert "morreu em 1908" in license_pt
    assert "vida + 70 anos" in license_pt
    provenance_pt = known_provenance("pt-BR", PROVENANCE)
    assert "nº 55752" in provenance_pt
    # The address stays the true address, never rewritten.
    assert "https://www.gutenberg.org/ebooks/55752" in provenance_pt
    assert known_edition(
        "pt-BR", "Original Portuguese text, source eBook #55752"
    ) == "texto original em português, eBook de origem nº 55752"
    assert "tomo III de cinco" in known_edition(
        "pt-BR",
        "Original French text, Tome III of five, source "
        "eBook #17494")
    assert known_provenance("pt-BR", "Written in the LIV reader") \
        == "escrito no próprio LIV"
    assert display_tags(
        "pt-BR", ("classic", "public-domain", "starter-commons",
                  "meu-marcador")
    ) == "clássico, domínio público, coleção inicial, meu-marcador"
    # Anything LIV did not write itself is not guessed at.
    assert known_license("pt-BR", "Public domain, probably") is None
    assert known_license(
        "pt-BR", LICENSE.replace("1908", "long ago")) is None
    assert known_provenance(
        "pt-BR", "Found in a drawer in Lisbon") is None
    assert known_edition("pt-BR", "Third printing, Lisbon") is None
    # The English interface keeps the English originals.
    assert known_license("en", LICENSE) is None
    assert known_provenance("en", PROVENANCE) is None


def test_bundled_classic_page_is_portuguese_with_signed_details(
        tmp_path):
    node = Node(path=tmp_path / "shelf", name="plain-record")
    seed_starter(node, Identity.generate())
    record = next(r for r in node.records.values()
                  if r.title == "Dom Casmurro")
    page = Reader(node).work_page(record.work_id).decode()
    main, _, details = page.partition("<details")
    assert "português" in main
    assert "> pt<" not in main and ": pt" not in main
    assert "EPUB" in main
    assert "227,3 KB" in main
    assert "227.279 bytes" not in main
    assert "Domínio público" in main
    assert "morreu em 1908" in main
    assert "Public domain: the author died" not in main
    assert "Curated public-domain" not in main
    assert "https://www.gutenberg.org/ebooks/55752" in main
    assert "clássico, domínio público, coleção inicial" in main
    assert "classic, public-domain" not in main
    # Nothing signed was lost or altered: the exact record waits
    # in the fold, labelled as the signed values.
    assert "Detalhes da ficha" in page
    assert "227.279 bytes" in details
    assert LICENSE in details
    assert PROVENANCE in details
    assert "classic, public-domain, starter-commons" in details
    # The card a hurried reader meets first agrees.
    card = Reader(node).search("Dom Casmurro").decode()
    assert "· EPUB" in card and "· epub" not in card


def test_unknown_curator_words_appear_exactly_as_written():
    node = Node(name="plain-unknown")
    record = node.add_work(
        "Texto.\n".encode(), Identity.generate(),
        title="Livro Do Leitor", author="Ana Autora", format="txt",
        language="xx-klingon",
        license="All rights reserved <b>by me</b>, ask first",
        provenance="Found in a drawer in Lisbon & scanned",
        edition="Third printing, Lisbon",
        tags=["meu-marcador", "classic"])
    page = Reader(node).work_page(record.work_id).decode()
    main = page.partition("<details")[0]
    assert "xx-klingon" in main
    assert "All rights reserved &lt;b&gt;by me&lt;/b&gt;, ask " \
           "first" in main
    assert "Found in a drawer in Lisbon &amp; scanned" in main
    assert "Third printing, Lisbon" in main
    assert "meu-marcador" in main
    assert "texto (TXT)" in main
    # No invented rights claim anywhere.
    assert "Domínio público" not in page


def test_english_interface_keeps_originals_and_human_size(
        monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    node = Node(name="plain-english")
    record = node.add_work(
        b"x" * 227279, Identity.generate(), title="A Classic",
        author="Machado de Assis", format="epub", language="pt",
        license=LICENSE, provenance=PROVENANCE,
        tags=["classic", "public-domain"])
    page = Reader(node).work_page(record.work_id).decode()
    main = page.partition("<details")[0]
    assert "Portuguese" in main
    assert "227.3 KB" in main
    assert LICENSE in main
    assert "Record details" in page
    assert "227,279 bytes" in page.partition("<details")[2]
