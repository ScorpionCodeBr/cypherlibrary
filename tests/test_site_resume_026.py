"""Site, 0.2.6: "Continuar de onde você parou" on the reading
pages, plus the shelf fixes a common reader asked for — Portuguese
names in the classics search, a way in from the top, styled cards
in the explanation sections, and counters that explain themselves.

The JavaScript itself is exercised in Node over the real headings
and cards when this ships; these stdlib tests pin the contract so
it cannot silently regress: nothing leaves the machine, the page
is never scrolled without a click, untrusted text never becomes
HTML, a blocked localStorage never breaks the book, and every
alias and counter matches the real shelf.
"""

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = (SITE / "index.html").read_text(encoding="utf-8")
INDICE = (SITE / "read" / "indice.js").read_text(encoding="utf-8")


def _cards():
    cards = []
    for idioma, body in re.findall(
            r'<article class="book" data-idioma="(\w+)">'
            r"(.*?)</article>", HTML, re.S):
        title = re.sub(r"<[^>]+>", "",
                       re.search(r"<h3>(.*?)</h3>", body).group(1))
        ps = re.findall(r'<p(?: class="meta")?>([^<]+)</p>', body)
        href = re.search(r'<a [^>]*href="([^"]+)"', body).group(1)
        cards.append({"idioma": idioma, "title": title,
                      "ps": ps, "href": href})
    return cards


def _apelidos():
    bloco = re.search(r"const apelidos = \{(.*?)\n  \};",
                      HTML, re.S).group(1)
    return dict(re.findall(r'"([^"]+)": "([^"]+)"', bloco))


def _norm(texto):
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.lower())
        if not unicodedata.combining(c))


def test_resume_is_local_offered_never_imposed():
    # Nothing leaves the machine, and no other code arrives.
    for proibido in ("fetch(", "XMLHttpRequest", "WebSocket",
                     "http://", "https://", "innerHTML",
                     "document.write", "eval("):
        assert proibido not in INDICE, proibido
    # One key per book, from the page path; saved throttled while
    # scrolling and at once when the tab goes away.
    assert '"liv-leitura:" + caminho' in INDICE
    assert "window.location.pathname" in INDICE
    assert "setTimeout(guardarAgora, 500)" in INDICE
    assert '"pagehide"' in INDICE and '"visibilitychange"' in INDICE
    assert '{ passive: true }' in INDICE
    # The strip offers; the click scrolls. Exactly one scrollTo in
    # the file, and it lives inside Continuar's click handler.
    assert INDICE.count("scrollTo") == 1
    clique = INDICE.index('continuar.addEventListener("click"')
    assert clique < INDICE.index("scrollTo") < INDICE.index(
        'dispensar.addEventListener("click"')
    assert "Você parou em “" in INDICE
    assert "Você parou a " in INDICE
    assert "menos de 1% do livro" in INDICE
    assert "Guardado só neste navegador." in INDICE
    assert '"Continuar"' in INDICE and '"Agora não"' in INDICE
    # Real buttons, visible focus, labelled region.
    assert INDICE.count('createElement("button")') == 2
    assert "focus-visible" in INDICE
    assert '"Continuar a leitura"' in INDICE
    # Dismissing closes the notice, never the saved place: the
    # dismiss handler touches no storage at all.
    dispensar = INDICE[INDICE.index('dispensar.addEventListener'):]
    dispensar = dispensar[:dispensar.index("});")]
    assert "localStorage" not in dispensar
    assert "removeItem" not in INDICE
    # A chapter link (#...) is a reader who already chose a place.
    assert "if (window.location.hash) return;" in INDICE
    # The top of the book is not a reading place, either way.
    assert "var MINIMO = 600;" in INDICE
    assert "y <= MINIMO" in INDICE and "p.y <= MINIMO" in INDICE


def test_blocked_or_garbage_storage_never_breaks_the_book():
    # Both storage touches are wrapped; what comes back is
    # validated field by field before anyone trusts it.
    assert INDICE.count("window.localStorage") == 2
    for trecho in re.findall(r"window\.localStorage\.\w+\([^)]*\)",
                             INDICE):
        antes = INDICE[:INDICE.index(trecho)]
        assert antes.rfind("try {") > antes.rfind("function"), trecho
    assert "JSON.parse(bruto)" in INDICE
    assert "isFinite(p.y)" in INDICE and "isFinite(p.fracao)" in INDICE
    assert 'typeof p.capitulo === "string"' in INDICE
    assert "texto.textContent = textoParada(p)" in INDICE
    # Short books keep the resume even without a chapter index.
    assert "if (entradas.length >= 3)" in INDICE
    assert INDICE.index("montarRetomada(entradas, function") > INDICE.index(
        "if (entradas.length >= 3)")
    # Without JavaScript every page is still just the book: the
    # only script remains this local one, deferred.
    for page in sorted((SITE / "read").glob("*.html")):
        scripts = re.findall(
            r"<script[^>]*>",
            page.read_text(encoding="utf-8").lower())
        assert scripts == ['<script src="indice.js" defer>'], page


def test_site_no_longer_claims_it_stores_nothing():
    # The resume point is stored in the reader's own browser, so
    # the honest-limits section must say exactly that.
    assert "o\n  ponto onde você parou em cada livro" in HTML
    assert "Continuar de onde você parou" in HTML
    assert "nada disso sai" in HTML
    assert "não guarda nada no seu\n  aparelho além do que você baixar." \
        not in HTML


def test_portuguese_aliases_match_only_real_cards():
    cards, apelidos = _cards(), _apelidos()
    paginas = {c["href"].split("/").pop().removesuffix(".html")
               for c in cards}
    # No alias invents a book: every key is a card on the shelf,
    # and every foreign-language card has one.
    assert set(apelidos) <= paginas
    estrangeiros = {c["href"].split("/").pop().removesuffix(".html")
                    for c in cards if c["idioma"] != "portugues"}
    assert estrangeiros == set(apelidos)

    def buscar(consulta):
        termos = _norm(consulta).split()
        achados = []
        for card in cards:
            pagina = card["href"].split("/").pop().removesuffix(".html")
            texto = _norm(" ".join([card["title"], *card["ps"]])
                          + " " + apelidos.get(pagina, ""))
            if all(t in texto for t in termos):
                achados.append(card["title"])
        return achados

    esperado = {
        "guerra e paz": ["War and Peace"],
        "crime e castigo": ["Crime and Punishment"],
        "dostoievski": ["Crime and Punishment"],
        "Dostoiévski": ["Crime and Punishment"],
        "tolstoi": ["War and Peace"],
        "dom quixote": ["Don Quijote de la Mancha"],
        "os miseráveis": ["Les Misérables"],
        "miseraveis": ["Les Misérables"],
        "orgulho e preconceito": ["Pride and Prejudice"],
        "aventuras de huckleberry":
            ["Adventures of Huckleberry Finn"],
        "moderno prometeu":
            ["Frankenstein; or, The Modern Prometheus"],
        "príncipe da dinamarca": ["Hamlet"],
        # The edition's own title still works, accents optional,
        # and the Ler/Baixar buttons still match nothing.
        "war and peace": ["War and Peace"],
        "cortico": ["O Cortiço"],
        "dom casmurro": ["Dom Casmurro"],
        "baixar": [],
    }
    for consulta, titulos in esperado.items():
        assert buscar(consulta) == titulos, consulta
    assert len(buscar("machado")) == 9  # Historias sem Data joined
    # The two volumes, plus Alencar's autobiography, whose
    # card names O Guarani among the books it tells of.
    assert len(buscar("guarani")) == 3
    assert 'p:not(.dls)' in HTML  # buttons stay out of the search
    # Aliases are search-only: the card still shows the real
    # edition and language, promising no Portuguese text.
    assert "tradução inglesa em domínio público" in HTML


def test_counters_are_real_and_explained():
    dados = json.loads((SITE / "classics.json").read_text(
        encoding="utf-8"))
    cards = _cards()
    # 53 classics, 58 files (five tomes + two volumes), 54 cards.
    assert dados["classics"] == 53
    assert len(dados["works"]) == 58
    assert len(list((SITE / "books").iterdir())) == 58
    assert len(cards) == 54
    assert sum(1 for c in cards if "Guarani" in c["title"]) == 2
    miseraveis = [c for c in cards if c["title"] == "Les Misérables"]
    assert len(miseraveis) == 1
    assert HTML.count('href="read/les-miserables-tome-') == 5
    assert HTML.count('href="books/les-miserables-tome-') == 5
    for frase in ("<strong>53 clássicos</strong>",
                  "<strong>58 arquivos</strong>",
                  "<strong>54 cartões</strong>",
                  "cinco\n  tomos", "dois volumes",
                  "um cartão por volume"):
        assert frase in HTML, frase
    assert "27 clássicos</strong> em\n  <strong>32 obras" not in HTML


def test_top_cta_and_explanation_cards_are_styled():
    cabecalho = HTML[HTML.index("<header>"):HTML.index("</header>")]
    assert 'href="#classicos">Ler os clássicos</a>' in cabecalho
    assert 'id="classicos"' in HTML
    # The nine explanation cards had classes no CSS knew.
    assert HTML.count('class="card"') == 9
    assert HTML.count('class="grid"') == 2
    css = HTML[HTML.index("<style>"):HTML.index("</style>")]
    assert ".grid{display:grid" in css
    assert "minmax(min(16.5rem,100%),1fr)" in css  # fits a phone
    assert ".step,.book,.card{" in css  # same premium card
    assert ".card h3{" in css and ".card p{" in css
    assert ":focus-visible" in css
    # The palette the owner chose, and none of the one he refused.
    for cor in ("#f5eeda", "#efe3c8", "#e8dcc0", "beige", "cream"):
        assert cor not in css.lower()
