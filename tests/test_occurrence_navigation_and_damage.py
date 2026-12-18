"""Walk the occurrences where you landed; a damaged book says so.

Hidden clients on the exact 0.26.0: landing on occurrence 201 of
345 offered no next, no previous, and no way back to the list --
the only search box sat at the top of some 750 KB of book -- and
the list itself walked one page at a time (54 pages for a common
word, 520 in a large book).  Measured before choosing, on the
bundled Dom Casmurro: the reading page is 753,708 B, one list
page of fifty is 17,671 B, so Capitú whole would add some
122 KB and a common word (2,674) close to a megabyte of list
alone, paid on every click.  Fifty a page therefore stays; what
was missing is reaching the middle and walking from the passage.

The same round damaged a book of the reader's own on disk: the
record said the copy had not arrived yet and pointed at a
network that does not exist, and reading or downloading it
answered a false 404.  A held manifest is proof the copy was
here whole once; a chunk missing or failing its hash since is
damage, named in plain words with the ways back that need no
network.  Unverified bytes are still never served.
"""

import http.client
import re
import threading

from cypherlibrary import Identity, Node
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import Reader as _Reader
from cypherlibrary.reader import make_reader_server


def Reader(node):
    display = DisplaySettings()
    display.language = "pt-BR"
    return _Reader(node, display=display)

ROMANCE = "\n\n".join(
    f"Passagem numero {i} com Capitú olhando o mar {i}."
    for i in range(1, 346))


def shelf(text=ROMANCE, title="Romance", fmt="txt"):
    node = Node(name="nav")
    record = node.add_work(
        text.encode(), Identity.generate(), title=title,
        author="Autora Exemplo", language="pt",
        license="Public domain", format=fmt)
    return node, record


def nav(page):
    found = re.search(
        r'<nav class="occurrence-nav".*?</nav>', page, re.S)
    assert found, "no occurrence navigation where the reader landed"
    return found.group(0)


def test_the_landed_occurrence_walks_both_ways_and_back():
    node, record = shelf()
    reader = Reader(node)
    page = reader.read_page(record.work_id, find="Capitú",
                            passage=201).decode()
    # The count the book always had, and where you are in it.
    assert "345 ocorrências neste livro." in page
    bar = nav(page)
    assert "Ocorrência 201 de 345" in bar
    assert "trecho=200#trecho-200" in bar and "Anterior" in bar
    assert "trecho=202#trecho-202" in bar
    assert "Próxima ocorrência" in bar
    # Back to the list page that carries 201 (page 5), open.
    assert "lista=5#ocorrencias" in bar and "Voltar à lista" in bar
    assert "<script" not in page
    back = reader.read_page(record.work_id, find="Capitú",
                            list_page=5).decode()
    assert '<details class="occurrences" id="ocorrencias" open>' in back
    assert "trecho=201" in back
    # Following next really lands on the next passage.
    nxt = reader.read_page(record.work_id, find="Capitú",
                           passage=202).decode()
    assert ('<mark class="trecho" id="trecho-202">Capitú</mark>'
            " olhando o mar 202.") in nxt
    assert "Ocorrência 202 de 345" in nav(nxt)


def test_the_ends_say_so_instead_of_linking_nowhere():
    node, record = shelf()
    reader = Reader(node)
    first = nav(reader.read_page(record.work_id, find="Capitú",
                                 passage=1).decode())
    assert "Ocorrência 1 de 345" in first
    assert "trecho=0" not in first and "Anterior" not in first
    assert "trecho=2#trecho-2" in first
    last = nav(reader.read_page(record.work_id, find="Capitú",
                                passage=345).decode())
    assert "Ocorrência 345 de 345" in last
    assert "trecho=346" not in last
    assert "Próxima ocorrência" not in last
    assert "trecho=344#trecho-344" in last
    assert "lista=7#ocorrencias" in last
    # No occurrence opened, no bar following the reader around.
    plain = reader.read_page(record.work_id, find="Capitú",
                             list_page=1).decode()
    assert '<nav class="occurrence-nav"' not in plain


def test_the_list_reaches_its_middle_and_ends_in_one_step():
    text = "\n\n".join(f"Frase {i} que passa {i}."
                       for i in range(1, 2675))
    node, record = shelf(text)
    reader = Reader(node)
    page = reader.read_page(record.work_id, find="que",
                            list_page=1).decode()
    assert "Página 1 de 54 da lista." in page
    # First/last as links, and any page by number, plain GET.
    assert "lista=54#ocorrencias" in page and "Última" in page
    assert 'name="lista"' in page and "Ir à página" in page
    assert 'name="achar" value="que"' in page
    middle = reader.read_page(record.work_id, find="que",
                               list_page=27).decode()
    assert "Página 27 de 54 da lista." in middle
    assert "lista=1#ocorrencias" in middle and "Primeira" in middle
    assert "trecho=1301" in middle
    end = reader.read_page(record.work_id, find="que",
                           list_page=54).decode()
    assert "trecho=2674" in end


def test_navigation_carries_a_hostile_term_escaped():
    node, record = shelf('Um <b>"alfa"</b> aqui.\n\nOutro alfa lá.\n')
    page = Reader(node).read_page(
        record.work_id, find='alfa"><script>', passage=1)
    # That term is not in the book; the zero names it escaped.
    text = page.decode()
    assert "<script>" not in text
    node, record = shelf("alfa um.\n\nalfa dois.\n\nalfa três.\n")
    page = Reader(node).read_page(record.work_id, find="alfa",
                                  passage=2).decode()
    assert "Ocorrência 2 de 3" in nav(page)
    # Loose words walk places, and say places.
    loose = Reader(node).read_page(record.work_id, find="alfa um",
                                   passage=1).decode()
    assert "Lugar 1 de 1" in nav(loose)


def damaged_shelf():
    text = ("O livro da leitora, inteiro aqui um dia. " * 20000
            + "\n\nFim dela.\n")
    node, record = shelf(text, title="Livro Dela")
    manifest = node.manifests[record.work_id]
    assert len(set(manifest.chunk_ids)) > 1
    # A chunk the disk lost (a tampered one is dropped the same
    # way when the shelf loads: its bytes fail their own name).
    del node.chunks[manifest.chunk_ids[0]]
    return node, record, text


def test_a_damaged_book_of_yours_is_not_catalog_only():
    node, record, _text = damaged_shelf()
    reader = Reader(node)
    page = reader.work_page(record.work_id).decode()
    assert "danificado" in page
    assert "esteve aqui inteiro" in page
    assert "ainda não guarda" not in page
    assert "conectar à rede para baixar" not in page.lower()
    # The ways back that exist with no living network.
    assert 'href="/backup"' in page and 'href="/add"' in page
    assert "arquivo original" in page
    # Nothing unverified is offered as the book.
    assert f"/download/{record.work_id}" not in page
    assert reader.download(record.work_id) is None
    assert not reader.network.running


def test_reading_and_downloading_damage_is_never_a_false_404():
    node, record, _text = damaged_shelf()
    reader = Reader(node)
    reading = reader.read_page(record.work_id)
    assert reading is not None
    text = reading.decode()
    assert "danificado" in text and "Livro Dela" in text
    assert "não está nesta prateleira" not in text
    assert "Fim dela." not in text  # no unverified bytes served
    # Over real HTTP both addresses answer the truth, 200.
    server = make_reader_server(node, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever,
                              daemon=True)
    thread.start()
    try:
        for path in (f"/read/{record.work_id}",
                     f"/download/{record.work_id}"):
            conn = http.client.HTTPConnection(
                "127.0.0.1", server.server_address[1], timeout=10)
            conn.request("GET", path)
            answer = conn.getresponse()
            body = answer.read().decode()
            assert answer.status == 200, path
            assert "damaged" in body, path  # server default tongue
            conn.close()
        # A work that truly is not here still gets its 404.
        conn = http.client.HTTPConnection(
            "127.0.0.1", server.server_address[1], timeout=10)
        conn.request("GET", "/read/cl1-" + "0" * 64)
        assert conn.getresponse().status == 404
        conn.close()
    finally:
        server.shutdown()
        server.server_close()


def test_a_tampered_chunk_in_hand_fails_closed_and_honest():
    node, record = shelf("Palavras dela, guardadas.\n" * 50,
                         title="Dela")
    manifest = node.manifests[record.work_id]
    cid = manifest.chunk_ids[0]
    node.chunks[cid] = b"X" + node.chunks[cid][1:]
    reader = Reader(node)
    text = reader.read_page(record.work_id).decode()
    assert "danificado" in text
    assert "Palavras dela" not in text
    assert reader.download(record.work_id) is None


def test_never_here_and_removed_keep_their_own_words():
    # Catalog only: a record that arrived without a copy.
    origin, record = shelf()
    node = Node(name="elsewhere")
    node.records[record.record_id] = record
    page = Reader(node).work_page(record.work_id).decode()
    assert "danificado" not in page
    assert Reader(node).read_page(record.work_id) is None
    # Removed by the reader is a decision, never damage.
    node, record, _text = damaged_shelf()
    node.declined.add(record.work_id)
    page = Reader(node).work_page(record.work_id).decode()
    assert "danificado" not in page


def test_adding_the_original_file_again_really_repairs_it():
    node, record, text = damaged_shelf()
    assert not node.has_work(record.work_id)
    node.add_work(text.encode(), Identity.generate(),
                  title="Livro Dela", author="Autora Exemplo",
                  language="pt", license="Public domain",
                  format="txt")
    assert node.has_work(record.work_id)
    assert node.get_work(record.work_id) == text.encode()
    page = Reader(node).work_page(record.work_id).decode()
    assert "danificado" not in page


def test_a_capped_list_never_dresses_a_floor_as_a_total(monkeypatch):
    from cypherlibrary import reader as reader_module
    monkeypatch.setattr(reader_module, "MAX_BOOK_OCCURRENCES", 10)
    node, record = shelf()
    page = Reader(node).read_page(record.work_id, find="Capitú",
                                  passage=10).decode()
    assert "Ocorrência 10 das primeiras 10 listadas" in nav(page)
    assert "trecho=11" not in nav(page)


def test_a_printed_index_is_labelled_by_its_own_heading():
    # The datum that exists: the chapter an occurrence stands
    # under, so a printed index reads INDICE in the list and can
    # be skipped by eye.  The source license needs no label --
    # it is chrome, never searched (0.27.0), so no occurrence
    # of it can appear at all.  Nothing here guesses structure
    # the book did not state.
    from test_epub_links import chapter, make_book
    data = make_book([
        ("c1", "cap1.xhtml", chapter(
            "Um", "<h1>CAPITULO I</h1><p>Capitú apareceu.</p>")),
        ("c2", "ind.xhtml", chapter(
            "Indice", "<h1>INDICE</h1><p>Capitú, pagina 9.</p>")),
    ])
    node = Node(name="nav-epub")
    record = node.add_work(
        data, Identity.generate(), title="Livro", author="Ana",
        format="epub", license="Public domain")
    page = Reader(node).read_page(record.work_id, find="capitu",
                                  list_page=1).decode()
    listing = re.search(r'<details class="occurrences".*?</details>',
                        page, re.S).group(0)
    items = re.findall(r"<li>(.*?)</li>", listing, re.S)
    assert len(items) == 2
    assert "INDICE" in items[1]


def test_next_crosses_parts_without_the_reader_thinking():
    filler = "Era uma vez uma biblioteca inteira e calma. " * 100
    text = ("ressaca no comeco.\n\n" + (filler + "\n\n") * 300
            + "ressaca no fim distante.\n")
    node, record = shelf(text, "Longo")
    page = Reader(node).read_page(record.work_id, find="ressaca",
                                  passage=1).decode()
    bar = nav(page)
    assert "Ocorrência 1 de 2" in bar
    assert "parte=2" in bar and "trecho=2#trecho-2" in bar
