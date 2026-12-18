"""LIV's own words are not the book's words.

Reproduced by hidden clients on the exact published 0.26.0: the
folded "how this reading was made" note stood inside the text
"Search in this book" searches, beside a promise that only the
book was searched. In Dom Casmurro "leitura" counted 6, three of
them the note's, and "verificada", "embute", "Baixe", and even
the exact phrase "cópia verificada" each "occurred" once in a
novel that never wrote them. A student counting occurrences, or
anyone checking whether the author wrote a word, got a wrong
number with a seal of honesty beside it -- the same class as the
source's license, which was already left out. Every block LIV
injects into a showing is out now (the note, cut and skipped
notes, the contents list it builds, a PDF's generated page
headings and links notes, the notice for a file that did not
open), and what the edition printed stays, its own index
included. The box and the strip also remember what was searched:
a count, or a zero, that does not name its term cannot be read
by a person returning to the tab, and correcting a word was a
retyping.
"""

import re

from cypherlibrary import Identity, Node
from cypherlibrary.fulltext import occurrences_in_text
from cypherlibrary.reader import Reader, _plain_with_map

from test_epub_links import chapter, make_book


def count(plain, query):
    return len(occurrences_in_text(plain, query, 50_000)[0])


def test_every_injected_block_is_out_and_the_printed_index_stays():
    markup = (
        '<details class="reading-note"><summary>Como esta leitura '
        'foi feita</summary><p class="meta">Baixe a cópia '
        'verificada para o livro completo.</p></details>'
        '<details class="book-index"><summary>Índice</summary>'
        '<ul><li><a href="#titulo-1">Ressacaria</a></li></ul>'
        '</details>'
        '<h2 class="reading-contents">Sumário</h2>'
        '<ol class="reading-contents"><li>'
        '<a href="#chapter-0">Ressacaria</a></li></ol>'
        '<h2 id="chapter-0">Ressacaria</h2>'
        '<p class="meta">capítulo pulado: ele carrega mais de 9 '
        'elementos de marcação</p>'
        '<p>A leitura da carta, e outra leitura lenta.</p>'
        '<h2 id="page-3">Página 3</h2>'
        '<p>Capitú olhando o mar.</p>'
        '<p class="meta">Links nesta página: '
        '<a href="#page-4">página 4</a>.</p>'
        # The edition's own printed index is book text: a plain
        # heading and list, links to chapters included.
        '<h2>INDICE</h2><ol><li><a href="#chapter-0">Capitú, '
        'Ressacaria</a></li></ol>'
        '<section class="md-footnotes"><hr><h2>Notas de rodapé'
        '</h2><ol><li><p>nota da obra</p></li></ol></section>'
        '<p class="meta">Mostrado em parte; baixe o livro '
        'verificado completo.</p>'
        # A collapsible section printed inside the license must
        # not end the exclusion early.
        '<details class="source-rights"><summary>Fonte e direitos'
        '</summary><details><summary>aninhado</summary>'
        '<p>licença</p></details><p>verificada outra vez</p>'
        '</details>')
    plain, _chunks = _plain_with_map(markup)
    for chrome in ("verificada", "Baixe", "Sumário", "pulado",
                   "marcação", "Página", "Links", "rodapé",
                   "Mostrado", "licença", "aninhado", "direitos"):
        assert count(plain, chrome) == 0, chrome
    assert count(plain, '"cópia verificada"') == 0
    # Real words stay, exactly as often as the book wrote them:
    # the chapter title once in the book and once in its printed
    # index, never in LIV's two lists of it.
    assert count(plain, "leitura") == 2
    assert count(plain, "Ressacaria") == 2
    assert count(plain, "Capitú") == 2
    assert count(plain, "INDICE") == 1
    assert count(plain, "obra") == 1


def test_a_notice_for_a_file_that_did_not_open_is_not_the_book():
    plain, _ = _plain_with_map(
        '<div class="reading-chrome"><p>Baixe a cópia verificada.'
        '</p></div>')
    assert count(plain, "verificada") == 0


def _epub_shelf():
    data = make_book([
        ("c1", "cap1.xhtml", chapter(
            "Ressacaria",
            "<p>A leitura da carta, e outra leitura lenta. "
            "Capitú olhando o mar.</p>")),
        ("c2", "cap2.xhtml", chapter(
            "Fim",
            "<h2>INDICE</h2><p>Capitú, Ressacaria.</p>")),
    ])
    node = Node(name="chrome-epub")
    record = node.add_work(
        data, Identity.generate(), title="Livro", author="Ana",
        language="pt", format="epub", license="Public domain")
    return node, record


def test_the_reading_note_never_counts_in_a_real_epub(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)
    node, record = _epub_shelf()
    reader = Reader(node)
    opening = reader.read_page(record.work_id).decode()
    # The note is still on the page, folded -- only the search
    # stops mistaking it for the novel.
    assert "Como esta leitura foi feita" in opening
    assert "cópia verificada" in opening
    page = reader.read_page(record.work_id, find="leitura",
                            list_page=1).decode()
    assert "2 ocorrências neste livro." in page
    assert "Você buscou “leitura”." in page
    assert 'value="leitura"' in page
    assert "Os avisos do próprio LIV" in page
    # The generated contents list does not double the title; the
    # printed index keeps its own mention.
    assert "2 ocorrências neste livro." in reader.read_page(
        record.work_id, find="Ressacaria", list_page=1).decode()
    assert "1 ocorrência neste livro." in reader.read_page(
        record.work_id, find="INDICE", list_page=1).decode()
    for chrome in ("verificada", "embute", "Baixe", "aparência",
                   '"cópia verificada"'):
        zero = reader.read_page(record.work_id, find=chrome).decode()
        assert "ocorrências neste livro" not in zero, chrome
        assert "não aparece no texto deste livro" in zero, chrome
    zero = reader.read_page(record.work_id,
                            find="verificada").decode()
    assert "“verificada” não aparece no texto deste livro." in zero
    assert 'value="verificada"' in zero


def _txt_shelf(text="Capitú e a ressaca do mar.\n"):
    node = Node(name="chrome-txt")
    record = node.add_work(
        text.encode(), Identity.generate(), title="Livro",
        author="Ana", language="pt", format="txt",
        license="Public domain")
    return node, record


def test_the_term_comes_back_escaped_in_box_strip_and_zero():
    node, record = _txt_shelf()
    reader = Reader(node)
    page = reader.read_page(record.work_id, find="ressaca",
                            list_page=1).decode()
    assert 'value="ressaca"' in page
    assert "You searched for “ressaca”." in page
    assert "1 occurrence in this book." in page
    # Loose words that never meet name what never met.
    loose = reader.read_page(
        record.work_id, find="ressaca ausente").decode()
    assert "The words of “ressaca ausente” never appear close " \
        "together" in loose
    hostile = reader.read_page(
        record.work_id,
        find='<img src="x" onerror=alert(1)>').decode()
    assert "<img src=" not in hostile
    assert 'value="&lt;img src=&quot;x&quot; ' \
        'onerror=alert(1)&gt;"' in hostile
    assert "“&lt;img" in hostile  # the zero names it, escaped
    assert "<script" not in hostile


def test_the_element_ceiling_notes_speak_portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)
    reader = Reader(Node(name="chrome-notes"))
    one = reader._note_text(
        "chapter skipped: it carries more than 20000 markup "
        "elements, which is not read here — download the "
        "verified copy to read it in a local reader app")
    assert one == (
        "capítulo pulado: ele carrega mais de 20000 elementos "
        "de marcação, o que não é lido aqui — baixe a cópia "
        "verificada para ler ele num aplicativo leitor local")
    whole = reader._note_text(
        "chapter skipped: this book has already used the 60000 "
        "markup elements read here in all, so this chapter and "
        "the rest are not read here — download the verified copy "
        "to read the full book in a local reader app")
    assert whole == (
        "capítulo pulado: este livro já usou os 60000 elementos "
        "de marcação lidos aqui no total, então este capítulo e o "
        "resto não são lidos aqui — baixe a cópia verificada para "
        "ler o livro completo num aplicativo leitor local")


def test_the_texts_say_old_spelling_folds_without_promising_all(
        monkeypatch):
    node, record = _txt_shelf()
    reader = Reader(node)
    zero = reader.read_page(record.work_id,
                            find="ausente").decode()
    assert "teoria finds theoria, janela finds janella" in zero
    assert "throno, jornaes, machina" in zero
    assert "one different letter" not in zero
    manual = reader.help_page().decode()
    assert "theoria" in manual and "pharmacia" in manual
    assert "inside quotes too" in manual
    assert "side by side in order" in manual
    assert "throno, jornaes, machina" in manual
    shelf_zero = reader.search("ausente", full_text=True).decode()
    assert "teoria finds theoria" in shelf_zero
    assert "one different letter" not in shelf_zero

    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)
    reader = Reader(node)
    zero = reader.read_page(record.work_id,
                            find="ausente").decode()
    assert "teoria acha theoria, janela acha janella" in zero
    assert "o trecho mostra as palavras da edição" in zero
    assert "uma letra diferente é outra palavra" not in zero
    manual = reader.help_page().decode()
    assert "theoria" in manual and "pharmacia" in manual
    assert "dentro das aspas também" in manual
    shelf_zero = reader.search("ausente", full_text=True).decode()
    assert "teoria acha theoria" in shelf_zero
    assert "uma letra diferente é outra palavra" not in shelf_zero
    # No English left standing in the Portuguese strip.
    strip = re.search(r'<p class="reading-strip">(.*?)</p>',
                      zero, re.S).group(1)
    assert "does not appear" not in strip
    assert "Accents" not in strip
    loose = reader.read_page(record.work_id,
                             find="ressaca ausente").decode()
    assert "As palavras de “ressaca ausente” nunca aparecem " \
        "perto" in loose
