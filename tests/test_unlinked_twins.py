"""Editions nobody signed a link between point at each other,
honestly.

Reproduced before the fix over real HTTP: "Dom Casmurro" (1899)
and "DOM CASMURRO" (1900), same author, no signed ``edition_of``
between them, sat side by side in search with no badge and no
link to each other, and each work page knew nothing of the other
(200 on ``/search?q=Casmurro`` and both ``/work/<id>`` pages,
zero cross links, no resemblance words anywhere). Two printings
of one book, catalogued by different people, looked like a
mistake or a duplicate.

Now a work this shelf knows with the same folded title and
author (accents, case, punctuation, and spacing aside) gets a
"there may be another edition here" badge and a direct link on
list cards, and its own "Same title and author" section on the
work page -- which says plainly that no signed record makes the
link, that they may be different works sharing a name, and that
nothing was merged. An author is required on both sides (a
shared "Poesias" with no author says nothing), a different
author or title never matches, and the signed edition family --
however many hops away, a missing printing included -- is never
repeated as a mere resemblance. The look-alikes page like the
work page's other listings, cards carry at most three links, and
the catalog index answers a card without scanning the shelf.
"""

import http.client

import pytest

from cypherlibrary import serve_reader_in_thread
from cypherlibrary.catalog import CatalogRecord, title_author_key
from cypherlibrary.display import DisplaySettings
from cypherlibrary.node import Node
from cypherlibrary.reader import MAX_RESULTS, Reader, _record_line

CURATOR = "c" * 64


def _wid(number):
    return "cl1-%064x" % number


def _record(node, number, title="Dom Casmurro",
            author="Machado de Assis", **extra):
    record = CatalogRecord(
        work_id=_wid(number), title=title, author=author,
        format=extra.pop("format", "txt"), curator=CURATOR,
        signature="b" * 128, **extra)
    node.records[f"r{number}-{len(node.records)}"] = record
    return record


def _twins(node, record):
    return [twin.work_id
            for twin in node.unlinked_same_title_author([record])]


def _fetch(base, path):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=5)
    conn.request("GET", path)
    response = conn.getresponse()
    body = response.read().decode()
    conn.close()
    return response.status, body


# -- the resemblance key -----------------------------------------

def test_key_folds_accents_case_punctuation_and_spacing():
    assert title_author_key("Memórias  Póstumas!",
                            "MACHADO DE ASSIS") == \
        title_author_key("memorias postumas", "Machado de Assis")
    assert title_author_key("Ação", "Uma Autora") == \
        title_author_key("ACAO", "uma autora")


def test_key_requires_a_title_and_an_author_on_both_sides():
    assert title_author_key("Poesias", "") is None
    assert title_author_key("Poesias", "   ") is None
    assert title_author_key("Poesias", "---") is None
    assert title_author_key("", "Uma Autora") is None
    assert title_author_key("!!!", "Uma Autora") is None
    assert title_author_key(None, "Uma Autora") is None


def test_key_never_guesses_an_inverted_author_or_subtitle():
    # Guessing at these would claim a kinship no record stated.
    assert title_author_key("Dom Casmurro", "Assis, Machado de") != \
        title_author_key("Dom Casmurro", "Machado de Assis")
    assert title_author_key("Dom Casmurro: romance",
                            "Machado de Assis") != \
        title_author_key("Dom Casmurro", "Machado de Assis")


# -- who matches, who never does ---------------------------------

def test_different_author_or_title_never_matches():
    node = Node()
    main = _record(node, 1, title="Poesias", author="Uma Autora")
    _record(node, 2, title="Poesias", author="Outra Autora")
    _record(node, 3, title="Contos", author="Uma Autora")
    assert _twins(node, main) == []
    page = Reader(node).work_page(main.work_id).decode()
    assert "Same title and author" not in page
    assert "there may be another edition" not in \
        _record_line(node, main, "en")


@pytest.mark.parametrize("main_author,twin_author", [
    ("", ""), ("", "Uma Autora"), ("Uma Autora", ""),
])
def test_a_blank_author_on_either_side_never_matches(
        main_author, twin_author):
    node = Node()
    main = _record(node, 1, title="Poesias", author=main_author)
    _record(node, 2, title="Poesias", author=twin_author)
    assert _twins(node, main) == []


def test_the_same_work_under_several_records_is_not_its_twin():
    node = Node()
    main = _record(node, 1)
    _record(node, 1, title="DOM CASMURRO")  # another curator
    assert _twins(node, main) == []
    # And one record per twin work, however many curators it has.
    _record(node, 2)
    _record(node, 2, title="dom casmurro")
    assert _twins(node, main) == [_wid(2)]


def test_a_signed_link_is_never_repeated_as_a_resemblance():
    node = Node()
    main = _record(node, 1, year=1899)
    _record(node, 2, year=1900, edition_of=_wid(1))
    assert _twins(node, main) == []
    page = Reader(node).work_page(main.work_id).decode()
    assert "<h2>Other editions</h2>" in page
    assert "Same title and author" not in page
    card = _record_line(node, main, "en")
    assert "there is a newer edition" in card
    assert "there may be another edition" not in card


def test_a_third_unlinked_work_still_shows_beside_the_family():
    node = Node()
    main = _record(node, 1)
    _record(node, 2, edition_of=_wid(1))       # signed family
    _record(node, 3, title="DOM CASMURRO")     # nobody linked it
    assert _twins(node, main) == [_wid(3)]


def test_the_whole_signed_family_is_left_out_however_far():
    node = Node()
    main = _record(node, 1)
    _record(node, 2, edition_of=_wid(1))
    _record(node, 3, edition_of=_wid(2))  # two hops away
    # Two printings both naming a printing this shelf lacks are
    # one signed family too.
    other = _record(node, 4, title="Contos", edition_of=_wid(99))
    _record(node, 5, title="Contos", edition_of=_wid(99))
    assert _twins(node, main) == []
    assert _twins(node, other) == []


def test_index_follows_replacement_and_deletion():
    node = Node()
    main = _record(node, 1)
    twin = _record(node, 2)
    assert _twins(node, main) == [_wid(2)]
    record_id = next(key for key, value in node.records.items()
                     if value is twin)
    node.records[record_id] = CatalogRecord(
        work_id=_wid(2), title="Quincas Borba",
        author="Machado de Assis", curator=CURATOR,
        signature="b" * 128)
    assert _twins(node, main) == []  # no stale group left behind
    node.records[record_id] = twin
    assert _twins(node, main) == [_wid(2)]
    del node.records[record_id]
    assert _twins(node, main) == []


def test_a_plain_dict_catalog_falls_back_to_one_scan():
    node = Node()
    main = _record(node, 1)
    _record(node, 2, edition_of=_wid(1))
    _record(node, 3, title="DOM CASMURRO")
    node.records = dict(node.records)
    assert _twins(node, main) == [_wid(3)]


def test_a_card_reads_the_index_not_the_whole_catalog(monkeypatch):
    node = Node()
    main = _record(node, 1)
    _record(node, 2, title="DOM CASMURRO")
    for number in range(100, 5100):
        _record(node, number, title=f"Livro {number}",
                author=f"Autora {number}")
    import cypherlibrary.node as node_module
    real = node_module.title_author_key
    calls = []

    def counting(title, author):
        calls.append(title)
        return real(title, author)

    monkeypatch.setattr(node_module, "title_author_key", counting)
    assert _twins(node, main) == [_wid(2)]
    # Only the card's own record is folded; the 5,000 others were
    # indexed when they arrived, so a page of cards is never
    # quadratic in the shelf.
    assert len(calls) == 1


# -- what a reader sees ------------------------------------------

@pytest.fixture()
def served():
    node = Node()
    _record(node, 1, year=1899)
    _record(node, 2, title="DOM CASMURRO",
            author="machado de assis", year=1900, format="epub")
    server, base = serve_reader_in_thread(node)
    yield base
    server.shutdown()
    server.server_close()


def test_list_and_work_pages_point_at_each_other_over_http(served):
    status, listing = _fetch(served, "/search?q=Casmurro")
    assert status == 200
    assert listing.count("there may be another edition here") == 2
    assert listing.count(
        "No signed link — only the same title and author: ") == 2
    # Each card links straight at the other work, named with the
    # year and format that tell the printings apart.
    assert f'<a href="/work/{_wid(2)}">DOM CASMURRO (1900' in listing
    assert f'<a href="/work/{_wid(1)}">Dom Casmurro (1899' in listing
    for number, other in ((1, 2), (2, 1)):
        status, page = _fetch(served, f"/work/{_wid(number)}")
        assert status == 200
        assert '<h2 id="same-title-author">Same title and ' \
               'author</h2>' in page
        assert "They may be other editions — or different works " \
               "that share a name. No signed record links them " \
               "to this one, so nothing was merged: you decide." \
            in page
        assert f'href="/work/{_wid(other)}"' in page
        # Never dressed as the signed thing.
        assert "<h2>Other editions</h2>" not in page


def test_the_hint_speaks_portuguese():
    node = Node()
    main = _record(node, 1, year=1899)
    _record(node, 2, title="DOM CASMURRO", year=1900)
    display = DisplaySettings()
    display.language = "pt-BR"
    reader = Reader(node, display=display)
    card = _record_line(node, main, "pt-BR")
    assert "pode haver outra edição aqui" in card
    assert "Sem vínculo assinado — só título e autor iguais: " in card
    page = reader.work_page(main.work_id).decode()
    assert "Título e autor iguais" in page
    assert "Elas podem ser outras edições — ou obras diferentes " \
           "com o mesmo nome. Nenhum registro assinado faz essa " \
           "ligação, então nada foi fundido: você decide." in page
    assert "there may be" not in page
    assert "Same title" not in page


def test_a_hostile_title_is_escaped_in_badge_links_and_section():
    node = Node()
    hostile = '"><svg onload=alert(1)> Livro'
    main = _record(node, 1, title=hostile, author="Uma <b>Autora</b>")
    _record(node, 2, title=hostile.upper(),
            author="UMA <B>AUTORA</B>", year=1901)
    card = _record_line(node, main, "en")
    page = Reader(node).work_page(main.work_id).decode()
    for html in (card, page):
        assert "<svg onload" not in html
        assert "&lt;svg" in html.lower() or "&lt;SVG" in html
        assert "<b>Autora</b>" not in html


def test_a_card_carries_three_links_and_the_way_to_the_rest():
    node = Node()
    main = _record(node, 1)
    for number in range(2, 8):
        _record(node, number, title="DOM CASMURRO",
                year=1900 + number)
    card = _record_line(node, main, "en")
    assert card.count("DOM CASMURRO (") == 3
    assert (f'<a href="/work/{_wid(1)}#same-title-author">'
            "more on this work's page</a>") in card
    # The work page itself lists every one of them.
    page = Reader(node).work_page(main.work_id).decode()
    for number in range(2, 8):
        assert f'href="/work/{_wid(number)}"' in page


def test_the_section_pages_and_a_bad_number_stays_in_it():
    node = Node()
    main = _record(node, 1)
    for number in range(2, MAX_RESULTS + 7):
        _record(node, number, title="DOM CASMURRO")
    reader = Reader(node)
    first = reader.work_page(main.work_id).decode()
    assert (f"Showing 1–{MAX_RESULTS} of {MAX_RESULTS + 5} works "
            "with the same title and author (page 1 of 2).") in first
    assert f'href="/work/{_wid(1)}?similar_page=2"' in first
    second = reader.work_page(main.work_id, similar_page=2).decode()
    section = second.split('id="same-title-author"')[1]
    assert section.count('class="work work-card"') == 5
    assert f'href="/work/{_wid(MAX_RESULTS + 6)}"' in section
    # Past the end clamps to the last page, like every other
    # listing here (the page as a whole carries fresh form
    # tokens, so the section is what is compared).
    clamped = reader.work_page(
        main.work_id, similar_page=999).decode()
    assert clamped.split('id="same-title-author"')[1] == section
    bad = reader.work_page(
        main.work_id,
        similar_error="similar_page must be a whole number, "
                      "1 or more").decode()
    assert "similar_page must be a whole number" in bad
    assert "go to the first page of the works with the same " \
           "title and author" in bad
    assert "<h2>Your reading</h2>" in bad  # the rest still renders


def test_similar_page_over_http_and_beside_the_other_listings():
    node = Node()
    main = _record(node, 1)
    for number in range(2, MAX_RESULTS + 7):
        _record(node, number, title="DOM CASMURRO")
    server, base = serve_reader_in_thread(node)
    try:
        status, body = _fetch(
            base, f"/work/{main.work_id}?similar_page=2")
        assert status == 200
        assert "(page 2 of 2)" in body
        status, body = _fetch(
            base, f"/work/{main.work_id}?similar_page=abc")
        assert status == 200
        assert "similar_page must be a whole number" in body
        assert "<h2>Your reading</h2>" in body
    finally:
        server.shutdown()
        server.server_close()


def test_curators_who_wrote_the_title_differently_each_match():
    node = Node()
    main = _record(node, 1)
    _record(node, 1, title="Dom Casmurro: romance")
    _record(node, 2, title="DOM CASMURRO")
    _record(node, 3, title="Dom Casmurro — romance")
    page = Reader(node).work_page(main.work_id).decode()
    section = page.split('id="same-title-author"')[1]
    assert f'href="/work/{_wid(2)}"' in section
    assert f'href="/work/{_wid(3)}"' in section
