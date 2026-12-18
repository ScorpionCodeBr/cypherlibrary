"""An article reads as an article, and your own work enters.

Hidden clients, 2026-12-18, on the exact published artifact: an
article written in the Markdown the Write page promises came back
as one raw ``<pre>`` -- twelve of twelve constructs literal, the
link unclickable, the table not a table, the footnote not a note.
The same visit found the reader's own PDF forbidden by the Add
page's words (and sent there by the oversized-text error), an
imported file unable to be an article at all, a comment error in
English far from the form, ``português brasileiro!!!`` signed as
a language, and a DOCX accepted in silence that never opens here.

These tests pin the repairs: a closed Markdown renderer (every
tag generated, every word of the work escaped, no raw HTML, no
remote image, bounded against pathological input), the same kind
vocabulary in Add as in Write, and the small human words.
"""

import io
import re
import time
import zipfile

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import reader as reader_module
from cypherlibrary.display import DisplaySettings
from cypherlibrary.i18n import normalize_language
from cypherlibrary.markdown import render_markdown
from cypherlibrary.reader import Reader

ALLOWED = {
    "h2", "h3", "h4", "h5", "h6", "p", "a", "strong", "em", "del",
    "code", "pre", "ul", "ol", "li", "blockquote", "hr", "br",
    "table", "thead", "tbody", "tr", "th", "td", "div", "section",
    "sup", "span",
}

ARTICLE = """# A biblioteca que fica

## Por que guardar

Um texto com **negrito importante**, *itálico*, `código inline`,
~~riscado~~ e uma nota.[^1]

- primeiro item
- segundo item
  - subitem

1. um
2. dois

> Uma citação que continua
> na linha seguinte.

Veja [este exemplo](https://example.org/pagina?a=1&b=2) depois.

| Coluna A | Coluna B |
|---|---:|
| alfa | 3 |

---

```python
print("guardado")
```

[^1]: A nota de rodapé, com **ênfase**.
"""


def _reader(language="pt-BR", node=None):
    display = DisplaySettings()
    display.language = language
    return Reader(node or Node(name="md"), display=display)


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_the_twelve_constructs_render():
    out = render_markdown(ARTICLE, notes_label="Notas de rodapé")
    assert '<h2 id="md-a-biblioteca-que-fica">A biblioteca que fica</h2>' in out
    assert '<h3 id="md-por-que-guardar">Por que guardar</h3>' in out
    assert "<strong>negrito importante</strong>" in out
    assert "<em>itálico</em>" in out
    assert "<code>código inline</code>" in out
    assert "<del>riscado</del>" in out
    assert "<ul>" in out and out.count("<ul>") == 2  # the subitem nests
    assert "<ol>" in out
    assert "<blockquote><p>Uma citação que continua na linha seguinte.</p>" in out
    assert ('<a href="https://example.org/pagina?a=1&amp;b=2" '
            'target="_blank" rel="noopener noreferrer">'
            "este exemplo</a>") in out
    assert "<table>" in out and "<th>Coluna A</th>" in out
    assert 'style="text-align:right"' in out
    assert "<hr>" in out
    assert '<pre class="md-code"><code>print(&quot;guardado&quot;)' in out
    assert 'href="#md-note-1"' in out and 'id="md-note-1"' in out
    assert "Notas de rodapé" in out
    assert "A nota de rodapé, com <strong>ênfase</strong>." in out
    for raw in ("# A biblioteca", "**negrito", "[^1]", "|---|---|",
                "```python", "[este exemplo]("):
        assert raw not in out, raw


def test_more_of_the_closed_subset():
    out = render_markdown(
        "Título maior\n============\n\n"
        "3. começa no três\n4. quatro\n\n"
        "- [x] feito\n- [ ] falta\n\n"
        "linha um  \nlinha dois\n\n"
        "***ambos*** e snake_case_fica e [ref][a] e <https://example.org/x> "
        "e https://example.org/direto.\n\n"
        "```\ncódigo cercado <b>\n```\n\n"
        "[a]: https://example.org/ref\n"
        "[voltar](#titulo-maior)\n")
    assert '<h2 id="md-titulo-maior">Título maior</h2>' in out
    assert '<ol start="3">' in out
    assert "☑" in out and "☐" in out
    assert "linha um<br>linha dois" in out
    assert "<strong><em>ambos</em></strong>" in out
    assert "snake_case_fica" in out and "<em>case</em>" not in out
    assert 'href="https://example.org/ref"' in out
    assert 'href="https://example.org/x"' in out
    assert 'href="https://example.org/direto"' in out
    assert "código cercado &lt;b&gt;" in out
    assert 'href="#md-titulo-maior"' in out
    # Emphasis hugs its words: arithmetic is not italics, and a
    # quotation's lazy wrap stays inside the quotation.
    plain = render_markdown(
        "2 * 3 * 4 e palavra * solta\n\n"
        "> citação\ncontinuação preguiçosa\n\nfora\n")
    assert "<em>" not in plain and "2 * 3 * 4" in plain
    assert ("<blockquote><p>citação continuação preguiçosa</p>"
            "</blockquote><p>fora</p>") in plain
    nested = render_markdown("*itálico **negrito** fim*\n")
    assert "<strong>negrito</strong>" in nested


HOSTILE = """# Título <script>alert(1)</script>

<script>alert(1)</script> <img src=x onerror=alert(1)>
<svg onload=alert(1)> <iframe src="https://evil.example"></iframe>
<style>body{display:none}</style> <a href="javascript:alert(1)">x</a>
&lt;script&gt;alert(2)&lt;/script&gt; &#60;script&#62; &amp; fim

[a](javascript:alert(1)) [b](JaVaScRiPt:alert(1))
[c](data:text/html;base64,PHNjcmlwdD4=) [d](vbscript:x)
[e](file:///etc/passwd) [f](//evil.example/x)
[g](https://trusted.example@evil.example/) [h](http://127.0.0.1:8789/)
[i](http://localhost/admin) [j](http://192.168.0.1/) [k](http://[::1]/)
[l](https://example.org"onclick="alert(1)) [m](&#106;avascript:alert(1))
[n](https://example.org/ok "título" onclick=alert(1))

![foto <script>](https://example.org/f.png) ![local](/etc/passwd)

| <script> | b |
|---|---|
| <img onerror=x> | 2 |

`código <script>alert(3)</script>`

```
<script>alert(4)</script>
```

Nota.[^x]

[^x]: <script>alert(5)</script> [z](javascript:alert(6))
"""


def test_no_word_of_the_work_becomes_markup():
    out = render_markdown(HOSTILE)
    tags = set(re.findall(r"</?([a-zA-Z][\w-]*)", out))
    assert tags <= ALLOWED, tags - ALLOWED
    # Every attribute is one this renderer wrote, with a value it
    # vetted: no event handler, no style the source named.
    for name, value in re.findall(r'<[a-z]+[^>]*?\s([\w-]+)="([^"]*)"', out):
        assert name in ("href", "id", "class", "target", "rel",
                        "style", "start", "aria-hidden", "aria-label"), name
        if name == "style":
            assert value in ("text-align:center", "text-align:right")
        if name == "href":
            assert value.startswith(("https://", "http://", "#")), value
            assert "127.0.0.1" not in value and "localhost" not in value
    assert "<script" not in out and "<img" not in out
    assert "&lt;script&gt;" in out  # shown as the words it is
    # The one honest link in the pile still links, title dropped.
    assert 'href="https://example.org/ok"' in out
    # A remote image is never loaded: alternative text, linked.
    assert 'class="md-image"' in out and "Image (not loaded): foto" in out
    assert 'src=' not in re.sub(r"&lt;.*?&gt;", "", out)


def test_malformed_markdown_reads_as_itself():
    for source in (
            "```\nnunca fecha <b>\n",
            "[sem fechar](https://example.org\n",
            "**negrito aberto\n\n| tabela | quebrada |\n| só |\n",
            "nota que não existe[^nada] e [^]\n",
            "> " * 40 + "fundo\n",
            "- " + "\n  - ".join("nível" for _ in range(30)) + "\n",
            "#" * 20 + " muitos\n\n***\n\n\\*literal\\*\n",
            "", "\n\n\n", "\x00\x01controle\x7f\n"):
        out = render_markdown(source)
        assert set(re.findall(r"</?([a-zA-Z][\w-]*)", out)) <= ALLOWED
    assert "[^nada]" in render_markdown("x[^nada]\n")
    assert "*literal*" in render_markdown("\\*literal\\*\n")
    assert "\u202e" not in render_markdown("a\u202eb &#x202e;c\n")


def test_pathological_input_stays_linear():
    cases = [
        "[" * 100_000 + "](https://example.org)",
        ("[" * 400 + "]" * 400) * 200,
        "[x](" * 25_000,
        "*a " * 50_000,
        "**" + "a " * 100_000,
        "`a " * 50_000,
        "&amp; &#x3c; &invalida; " * 15_000,
        "x[^a] " * 25_000 + "\n\n[^a]: nota",
        "- item\n" * 25_000,
        "| a | b |\n|---|---|\n" + "| 1 | 2 |\n" * 10_000,
        "> " * 5_000 + "fim",
        "*a **b " * 5_000, "~~a " * 20_000,
        "- a\n" + "\n" * 16_000 + "  continuação\n",
        ("Um parágrafo comum com **negrito** e palavras. " * 20
         + "\n\n") * 1_000,
    ]
    started = time.monotonic()
    for source in cases:
        assert render_markdown(source)
    # Measured under a second apiece on a loaded machine; the
    # bound here only has to catch a quadratic coming back.
    assert time.monotonic() - started < 30


def test_a_written_article_reads_rendered_and_text_stays_text():
    reader = _reader()
    work_id, _ = reader.publish_text({
        "title": "A biblioteca que fica", "author": "Autora",
        "kind": "legal", "language": "pt", "text": ARTICLE,
        "license_choice": "CC BY 4.0"})
    page = reader.read_page(work_id).decode()
    assert '<article class="markdown"' in page
    assert "<strong>negrito importante</strong>" in page
    assert "<table>" in page and "Notas de rodapé" in page
    assert "# A biblioteca que fica" not in page
    # A searched passage is still found and marked in the showing.
    found = reader.read_page(work_id, find="negrito importante").decode()
    assert "<mark" in found
    # Plain text is plain text: the asterisks are the work's.
    node = Node(name="txt")
    record = node.add_work(
        "# Não é título\n\n**nem negrito**\n".encode(),
        Identity.generate(), title="Texto puro", format="txt",
        license="Public domain")
    plain = _reader(node=node).read_page(record.work_id).decode()
    assert "<pre># Não é título" in plain
    assert "**nem negrito**" in plain
    assert 'class="markdown"' not in plain


def test_a_long_article_reads_in_parts_with_its_anchors(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 600)
    node = Node(name="long-md")
    body = ("# Começo\n\n" + "Palavras do artigo, sem pressa. " * 60
            + "\n\n## O fim\n\nA última frase, com nota.[^1]\n\n"
            "[^1]: A nota final.\n")
    record = node.add_work(body.encode(), Identity.generate(),
                           title="Artigo longo", format="md",
                           kind="academic", license="CC BY 4.0")
    reader = _reader(node=node)
    first = reader.read_page(record.work_id).decode()
    assert "Parte 1 de" in first
    parts = int(re.search(r"Parte 1 de (\d+)", first).group(1))
    last = reader.read_page(record.work_id, part=parts).decode()
    assert "A nota final." in last
    whole = "".join(reader.read_page(record.work_id, part=n).decode()
                    for n in range(1, parts + 1))
    assert "A última frase" in whole and "<h3" in whole


OWN_PDF = (b"%PDF-1.7\n"
           b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
           b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\n"
           b"endobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R "
           b"/MediaBox [0 0 612 792] >>\nendobj\n"
           b"5 0 obj\n<< /Title (Meu artigo juridico) "
           b"/Author (Autora) >>\nendobj\n"
           b"trailer\n<< /Size 6 /Root 1 0 R /Info 5 0 R >>\n%%EOF\n")


def test_an_imported_pdf_can_be_a_legal_article():
    reader = _reader()
    page = reader.add_page().decode()
    assert 'name="kind"' in page
    for words in ("Um livro ou outra obra", "Artigo de opinião",
                  "Artigo jurídico", "Artigo acadêmico"):
        assert words in page
    work_id, already = reader.add_upload(
        {"title": "", "author": "", "kind": "legal",
         "language": "português", "license": "Obra própria, CC BY 4.0",
         "tags": "", "year": ""},
        "meu-artigo.pdf", OWN_PDF)
    assert not already
    record = reader.node.records_for(work_id)[0]
    assert record.kind == "legal" and record.language == "pt"
    assert record.title == "Meu artigo juridico"
    # Its tab, its counters, its comment box, the author's inbox
    # -- the same signed kind a written article carries. No like
    # button for the key that signed it: that like would not be a
    # reader's, and the page says so instead of offering it.
    assert "Meu artigo juridico" in reader.home(kind="legal").decode()
    work = reader.work_page(work_id).decode()
    assert f'action="/like/{work_id}"' not in work
    assert "não há botão de curtir para você" in work
    assert 'class="like-row"' in work
    assert "Comentários" in work
    assert "Meu artigo juridico" in reader.my_articles_page().decode()
    with pytest.raises(ValueError, match="escolha|choose|o que você"):
        reader.add_upload(
            {"title": "X", "kind": "inventado", "license": "Minha"},
            "x.txt", b"texto meu\n")


def test_language_is_a_code_or_a_refusal():
    assert normalize_language("pt") == "pt"
    assert normalize_language("pt-br") == "pt-BR"
    assert normalize_language("PT_BR") == "pt-BR"
    assert normalize_language("português") == "pt"
    assert normalize_language("português brasileiro") == "pt-BR"
    assert normalize_language("por") == "pt"
    assert normalize_language("zh-hans") == "zh-Hans"
    assert normalize_language("en-US") == "en-US"
    assert normalize_language("") == ""
    assert normalize_language("português brasileiro!!!") is None
    assert normalize_language("a língua do meu livro") is None
    assert normalize_language("pt;rm") is None
    reader = _reader()
    # A fresh Write form starts in Portuguese, visible.
    assert re.search(r'name="language"[^>]*value="pt"',
                     reader.write_page().decode())
    with pytest.raises(ValueError, match="esse idioma não serve"):
        reader.add_upload(
            {"title": "Livro", "language": "português brasileiro!!!",
             "license": "Obra própria"},
            "livro.txt", b"palavras\n")
    with pytest.raises(ValueError, match="esse idioma não serve"):
        reader.publish_text({
            "title": "T", "author": "A", "language": "?!",
            "text": "texto", "license_choice": "CC BY 4.0"})
    # Blank in Add invents nothing: no metadata, no relabelling.
    work_id, _ = reader.add_upload(
        {"title": "Sem idioma", "language": "",
         "license": "Obra própria"}, "s.txt", b"outras palavras\n")
    assert reader.node.records_for(work_id)[0].language == ""


def test_the_oversized_error_and_the_add_page_agree():
    reader = _reader()
    with pytest.raises(ValueError) as refused:
        reader.publish_text({
            "title": "Grande", "author": "Autora", "language": "pt",
            "text": "a" * (reader_module.MAX_WRITE_TEXT_CHARS + 1),
            "license_choice": "CC BY 4.0"})
    assert "obra sua entra lá em qualquer formato" in str(refused.value)
    assert "Obra sua, ou de domínio público" in reader.add_page().decode()


def _own_docx():
    """The package a word processor writes, not a ZIP signature:
    the door checks the document is whole before signing it."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.'
            'openxmlformats.org/package/2006/content-types"/>')
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document xmlns:w="http://'
            'schemas.openxmlformats.org/wordprocessingml/2006/'
            'main"><w:body/></w:document>')
    return buffer.getvalue()


def test_a_docx_is_kept_with_its_limits_said():
    reader = _reader()
    assert "ainda não abre aqui dentro" in reader.add_page().decode()
    work_id, _ = reader.add_upload(
        {"title": "Meu artigo no Word", "kind": "legal",
         "language": "pt", "license": "Obra própria"},
        "meu-artigo.docx", _own_docx())
    work = reader.work_page(work_id).decode()
    assert "Guardado, mas ainda não abre aqui dentro." in work
    assert "exporte em PDF ou EPUB" in work
    assert "Ler aqui" not in work


def test_a_comment_error_speaks_portuguese_beside_the_form():
    node = Node(name="notes")
    record = node.add_work(b"# Artigo\n\nTexto.\n", Identity.generate(),
                           title="Artigo", format="md", kind="opinion",
                           license="CC BY 4.0")
    reader = _reader(node=node)
    page = reader.work_page(
        record.work_id, note_error="escreva algo primeiro",
        note_values={"text": "o que eu digitei"}).decode()
    assert "That note did not post" not in page
    assert 'role="alert" id="notes-error"' in page
    assert "Essa nota não foi publicada:" in page
    assert "autofocus" in page
    assert "o que eu digitei" in page  # the words are never eaten
    # Beside the form it belongs to, not above the comment list.
    assert page.index('id="notes-error"') > page.index("comment-box")


def test_the_kind_travels_the_real_add_form(tmp_path):
    """Multipart, token, redirect: the browser's own path, not a
    direct call -- a legal PDF of the reader's own, end to end."""
    import http.client

    from cypherlibrary import serve_reader_in_thread
    from cypherlibrary.work import work_id_for

    node = Node(name="http-kind", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    try:
        def request(method, path, body=None, headers=None):
            conn = http.client.HTTPConnection(
                base.split("://", 1)[1], timeout=10)
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            result = (response.status, dict(response.getheaders()),
                      response.read())
            conn.close()
            return result

        _, _, page = request("GET", "/add")
        token = re.search(rb'name="token" value="([0-9a-f]+)"',
                          page).group(1).decode()
        boundary = "----liv-kind"
        fields = {"token": token, "title": "", "kind": "legal",
                  "author": "", "year": "", "language": "pt-BR",
                  "license": "Obra própria", "tags": ""}
        chunks = [
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="{name}"\r\n\r\n{value}\r\n'.encode()
            for name, value in fields.items()]
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; "
            'name="book"; filename="meu-artigo.pdf"\r\n'
            "Content-Type: application/pdf\r\n\r\n".encode()
            + OWN_PDF + b"\r\n")
        chunks.append(f"--{boundary}--\r\n".encode())
        status, headers, _ = request(
            "POST", "/add", body=b"".join(chunks),
            headers={"Content-Type":
                     f"multipart/form-data; boundary={boundary}"})
        assert status == 303
        record = node.records_for(work_id_for(OWN_PDF))[0]
        assert record.kind == "legal" and record.language == "pt-BR"
        assert record.verify()
        _, _, work = request("GET", headers["Location"])
        # Counters and the reason, never a button to like your own.
        assert b'action="/like/' not in work
        assert "não há botão de curtir para você".encode() in work
    finally:
        server.shutdown()


def test_the_adversarial_repairs():
    """An independent hostile review of this renderer, pinned:
    local addresses in every spelling, a Unicode port that used
    to crash the page, links never nesting, and the legal text
    that must stay sentences."""
    out = render_markdown(
        "[a](http://example.org:²/) [b](http://2130706433:8789/x) "
        "[c](http://0x7f000001/) [d](http://0177.0.0.1/) "
        "[e](http://127.1/) [f](http://localhost./x) "
        "[g](http://printer.local./) [h](http://intranet/) "
        "[i](http://[64:ff9b::7f00:1]/) [j](http://[v1.fe]/) "
        "[k](https://example.org/?a=1&amp;b=2)\n")
    assert out.count("<a ") == 1
    assert 'href="https://example.org/?a=1&amp;b=2"' in out
    nested = render_markdown(
        "[![](https://example.org/f.png)](https://example.org/) "
        "[https://inner.example.org/x](https://outer.example.org/)\n")
    assert nested.count("<a ") == 2 and "</a></a>" not in nested
    legal = render_markdown(
        "O prazo consta do art.\n30. da Lei de Introdução.\n\n"
        "1988. A Constituição foi promulgada.\n\n"
        "    Parágrafo recuado, com **negrito**.\n\n"
        "## Conclusão\n\n[ir](#conclusão) e [voltar](#Conclusao)\n")
    assert "<ol" not in legal and "md-code" not in legal
    assert legal.count('href="#md-conclusao"') == 2
    # A heading cannot steal a footnote's anchor, and a defined
    # note with a typo in its reference still reads.
    notes = render_markdown(
        "# note-1\n\nTexto.[^a] E um erro[^2].\n\n"
        "[^a]: a nota\n[^1]: a nota do erro\n")
    assert notes.count('id="md-note-1"') == 1
    assert "a nota do erro" in notes


def test_parts_keep_numbering_and_table_headers(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 400)
    node = Node(name="parts-md")
    body = ("3. " + "\n".join(
                f"{n}. item numero {n} com palavras bastantes aqui"
                for n in range(4, 30)) + "\n\n"
            "| Coluna | Valor |\n|---|---|\n"
            + "".join(f"| linha {n} com palavras | {n} |\n"
                      for n in range(40))
            + "\nTexto" + "".join(f"[^{n}]" for n in range(1, 10))
            + ".\n\n" + "\n".join(
                f"[^{n}]: nota {n} com palavras bastantes para "
                "ocupar espaço na página de leitura"
                for n in range(1, 10)) + "\n")
    body = "3. item numero 3 com palavras bastantes aqui\n" + body[3:]
    record = node.add_work(body.encode(), Identity.generate(),
                           title="Longo", format="md", kind="legal",
                           license="CC BY 4.0")
    reader = _reader(node=node)
    first = reader.read_page(record.work_id).decode()
    parts = int(re.search(r"Parte 1 de (\d+)", first).group(1))
    pages = [reader.read_page(record.work_id, part=n).decode()
             for n in range(1, parts + 1)]
    whole = "".join(pages)
    # No later part renumbers the list or the footnotes, and no
    # table piece reads headless.
    assert re.search(r'<ol start="(?:[4-9]|\d\d)">', whole)
    for page in pages:
        if "<tbody>" in page:
            assert "<thead>" in page
        for start, first_item in re.findall(
                r'<ol start="(\d+)"><li>(?:<p>)?item numero (\d+)',
                page):
            assert start == first_item
        for start, note in re.findall(
                r'<ol start="(\d+)"><li id="md-note-(\d+)"', page):
            assert start == note
