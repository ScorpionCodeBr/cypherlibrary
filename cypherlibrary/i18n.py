"""Reader interface language: Portuguese first, English one toggle away.

The reader's public is Brazilian and non-technical, so its chrome —
navigation, forms, confirmations, friendly errors, the first-run
guide — speaks Brazilian Portuguese by default. English remains
available from the display page; the choice is a local display
setting (``display.json``), never signed, synced, or shared.

This module is the one translation layer. Reader code writes its
chrome in English source strings and passes each through
:func:`translate` (``Reader._t``); the catalog below maps the exact
source string — a label, a sentence, or an HTML fragment — to its
Portuguese. Templates with ``{0}``-style placeholders go through
``Reader._tf``, which translates the template first and formats
second, so word order can differ between languages. A string with
no catalog entry falls back to the English source, which keeps a
missed string readable instead of blank; the test suite asserts the
common path carries no English leftovers.

What is never translated: book content, titles, authors, curator
pseudonyms, note text, and any catalog words a curator wrote
freely. Those are other people's words, shown as written. The one
narrow exception is display of the known: language and format
codes, a human size, and the exact license / provenance / edition
templates LIV itself signs (see the record-display helpers below),
with every signed value kept untouched under "Record details". The CLI
also stays English: it is the operator/developer surface, and its
output is quoted in documentation and scripts.
"""

from __future__ import annotations

import datetime
import re
import unicodedata

DEFAULT_LANGUAGE = "pt-BR"
LANGUAGES = ("pt-BR", "en")


def translate(language: str, source: str) -> str:
    """One chrome string in ``language``; English source as fallback."""
    if language == "pt-BR":
        return _PT_BR.get(source, source)
    return source


_PLURAL = re.compile(r"\[\[(\d+):([^|\]]+)\|([^\]]+)\]\]")


def _count(value: object) -> int | None:
    """The integer a template argument counts, if it counts one.

    Counts arrive either as ints or already written for the reader
    ("1.234" / "1,234"); anything else is not a count.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        digits = value.strip().replace(".", "").replace(",", "")
        if digits.isdigit():
            return int(digits)
    return None


def format_template(language: str, source: str, *args: object) -> str:
    """A chrome template in ``language``, with real plurals.

    Counts agree with their words — never programmer plural like
    "0 obra(s) guardada(s)". A template marks each agreeing stretch
    as ``[[N:singular|plural]]``, where N is the placeholder that
    carries the count: ``"{0} [[0:obra guardada|obras guardadas]]"``
    reads "1 obra guardada", "0 obras guardadas", "2 obras
    guardadas". Nouns, adjectives, and verbs can share one stretch
    or carry their own, in either language, so irregular forms
    (coleção/coleções, shelf/shelves, chegou/chegaram) are written
    out where a reader can see them, not derived by suffix rules.
    A marker whose argument is not a count falls back to the plural,
    the form Portuguese and English both use for an unknown amount.
    """
    template = translate(language, source)

    def agree(match: "re.Match[str]") -> str:
        index = int(match.group(1))
        count = _count(args[index]) if index < len(args) else None
        return match.group(2) if count == 1 else match.group(3)

    return _PLURAL.sub(agree, template).format(*args)


def format_number(language: str, value: int) -> str:
    """A count as the reader's language writes it (1.234 / 1,234)."""
    text = f"{value:,}"
    return text.replace(",", ".") if language == "pt-BR" else text


def format_date(language: str, timestamp: float) -> str:
    """A claimed date as dd/mm/yyyy in Portuguese, ISO in English."""
    moment = datetime.datetime.fromtimestamp(
        timestamp, datetime.timezone.utc)
    if language == "pt-BR":
        return moment.strftime("%d/%m/%Y")
    return moment.strftime("%Y-%m-%d")

# -- a signed record, shown to a person -------------------------
#
# Catalog metadata is a curator's signed claim, so free words are
# never translated, summarised, or hidden. What display may do is
# narrow and known: spell out a language or format code, write a
# size the way a person reads it, and translate the exact
# templates LIV itself signs (the bundled classics' license,
# provenance and edition prose, its own tags, "written in the
# reader"). A template is matched whole or not at all -- a changed
# word makes it somebody else's sentence again, shown as written.
# The work page keeps every signed value untouched under "Record
# details", so translation here is a reading aid, never a new
# claim, and a provenance address stays the true address.

_LANGUAGE_NAMES = {
    "pt-BR": {
        "pt": "português", "pt-br": "português (Brasil)",
        "pt-pt": "português (Portugal)", "en": "inglês",
        "es": "espanhol", "fr": "francês", "de": "alemão",
        "it": "italiano", "ru": "russo", "la": "latim",
        "el": "grego", "nl": "holandês", "ca": "catalão",
        "gl": "galego", "ja": "japonês", "zh": "chinês",
        "ar": "árabe", "he": "hebraico", "pl": "polonês",
        "sv": "sueco", "da": "dinamarquês", "no": "norueguês",
        "fi": "finlandês", "cs": "tcheco", "hu": "húngaro",
        "tr": "turco", "ko": "coreano", "hi": "hindi",
        "uk": "ucraniano", "ro": "romeno", "bg": "búlgaro",
    },
    "en": {
        "pt": "Portuguese", "pt-br": "Portuguese (Brazil)",
        "pt-pt": "Portuguese (Portugal)", "en": "English",
        "es": "Spanish", "fr": "French", "de": "German",
        "it": "Italian", "ru": "Russian", "la": "Latin",
        "el": "Greek", "nl": "Dutch", "ca": "Catalan",
        "gl": "Galician", "ja": "Japanese", "zh": "Chinese",
        "ar": "Arabic", "he": "Hebrew", "pl": "Polish",
        "sv": "Swedish", "da": "Danish", "no": "Norwegian",
        "fi": "Finnish", "cs": "Czech", "hu": "Hungarian",
        "tr": "Turkish", "ko": "Korean", "hi": "Hindi",
        "uk": "Ukrainian", "ro": "Romanian", "bg": "Bulgarian",
    },
}


def display_language(language: str, value: str) -> str:
    """A known language code spelled out; anything else as written."""
    names = _LANGUAGE_NAMES.get(language, _LANGUAGE_NAMES["en"])
    return names.get(value.strip().lower().replace("_", "-"), value)


_BIBLIOGRAPHIC = {
    "por": "pt", "eng": "en", "spa": "es", "fra": "fr", "fre": "fr",
    "deu": "de", "ger": "de", "ita": "it", "rus": "ru", "lat": "la",
    "ell": "el", "gre": "el", "nld": "nl", "dut": "nl", "cat": "ca",
    "glg": "gl", "jpn": "ja", "zho": "zh", "chi": "zh", "ara": "ar",
    "heb": "he", "pol": "pl", "swe": "sv", "dan": "da", "nor": "no",
    "fin": "fi", "ces": "cs", "cze": "cs", "hun": "hu", "tur": "tr",
    "kor": "ko", "hin": "hi", "ukr": "uk", "ron": "ro", "rum": "ro",
    "bul": "bg",
}
_LANGUAGE_CODE = re.compile(
    r"^([A-Za-z]{2,3})(?:[-_]([A-Za-z]{4}))?"
    r"(?:[-_]([A-Za-z]{2}|[0-9]{3}))?$")


def _fold_language_name(value: str) -> str:
    plain = "".join(
        char for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)).casefold()
    return " ".join(plain.split())


def _language_names_in() -> dict:
    names = {}
    for table in _LANGUAGE_NAMES.values():
        for code, name in table.items():
            names.setdefault(_fold_language_name(name), code)
    names.update({
        "portugues brasileiro": "pt-br",
        "portugues do brasil": "pt-br",
        "portugues de portugal": "pt-pt",
        "brazilian portuguese": "pt-br",
        "european portuguese": "pt-pt",
    })
    return names


_LANGUAGE_NAMES_IN = _language_names_in()


def normalize_language(value: str) -> str | None:
    """One typed language as the code the catalog signs, or None.

    A signed language is replicated forever and the language
    filter matches codes, so free inventions must not be signed:
    ``pt``, ``pt-BR``, ``pt_br``, ``por``, ``português`` and
    ``português brasileiro`` all land on the code a filter will
    find, a real code in any alphabet's case is kept canonical
    (``zh-hans`` -> ``zh-Hans``), and anything else -- punctuation,
    a sentence, a joke -- answers ``None`` so the form can explain
    instead of signing dirt. Blank stays blank: no language is
    invented for a work nobody described.
    """
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    named = _LANGUAGE_NAMES_IN.get(_fold_language_name(text))
    if named:
        text = named
    match = _LANGUAGE_CODE.match(text)
    if match is None:
        return None
    primary = _BIBLIOGRAPHIC.get(match.group(1).lower(),
                                 match.group(1).lower())
    parts = [primary]
    if match.group(2):
        parts.append(match.group(2).title())
    if match.group(3):
        parts.append(match.group(3).upper())
    return "-".join(parts)


def display_format(language: str, value: str) -> str:
    """A known format the way its name is written; else as written."""
    known = {"epub": "EPUB", "pdf": "PDF", "mobi": "MOBI",
             "azw3": "AZW3", "html": "HTML", "docx": "DOCX",
             "odt": "ODT", "rtf": "RTF"}
    code = value.strip().lower()
    if code in known:
        return known[code]
    if code == "txt":
        return "texto (TXT)" if language == "pt-BR" else "text (TXT)"
    if code == "md":
        return ("texto Markdown (MD)" if language == "pt-BR"
                else "Markdown text (MD)")
    return value


def display_size(language: str, value: int) -> str:
    """A size a person can read (227,3 KB), decimal units.

    The exact byte count stays in the record details; this is the
    number that answers "is this big?", not an audit figure.
    """
    if value < 1000:
        return f"{value} byte" + ("" if value == 1 else "s")
    amount = float(value)
    for unit in ("KB", "MB", "GB", "TB"):
        amount /= 1000
        if amount < 1000 or unit == "TB":
            text = f"{amount:.1f}"
            if text.endswith(".0"):
                text = text[:-2]
            if language == "pt-BR":
                text = text.replace(".", ",")
            return f"{text} {unit}"
    return f"{value} bytes"  # unreachable; the loop always returns


_OWN_TAGS_PT = {
    "classic": "clássico", "public-domain": "domínio público",
    "starter-commons": "coleção inicial",
    "collection-channel": "canal da coleção",
    "preservation": "preservação", "libraries": "bibliotecas",
    "guide": "guia", "volunteers": "voluntários",
    "fiction": "ficção", "short-story": "conto",
}


# Display-only aliases: the one duplicate LIV itself signed two
# ways.  The starter works carry the signed code
# ``starter-commons``, shown as "coleção inicial", while the
# starter text written for that same collection carries the
# literal "coleção-inicial" -- measured side by side in the tag
# suggestions, two tags for one thing.  This map is deliberately
# that exact signed spelling and nothing else: no folding of
# separators, accents, or case here, so a curator's own
# "história-local" and "história local" stay the two tags they
# wrote.  No signed record is rewritten; the tag filter already
# met both spellings as one value, and the record details still
# show the tags exactly as signed.
_TAG_DISPLAY_ALIASES_PT = {"coleção-inicial": "coleção inicial"}


def display_tag(language: str, tag: str) -> str:
    """One tag as the reader shows it: LIV's own in Portuguese,
    its one signed duplicate under the same words, a curator's
    own exactly as written."""
    if language != "pt-BR":
        return tag
    return _OWN_TAGS_PT.get(
        tag, _TAG_DISPLAY_ALIASES_PT.get(tag, tag))


def display_tags(language: str, tags) -> str:
    """LIV's own tags in Portuguese; a curator's own tags as
    written.  A display word reached twice -- both signed
    spellings of the starter collection on one record -- is
    shown once; the signed tags themselves are untouched."""
    return ", ".join(dict.fromkeys(
        display_tag(language, tag) for tag in tags))


def own_tag_display(tag: str) -> str | None:
    """The Portuguese words LIV shows for one of its own tags, or None.

    Search indexes these words beside the signed code, from this
    one map, so a tag a reader can see (``clássico``) is always a
    tag they can search — the display and the search can never
    drift apart into two vocabularies again."""
    return _OWN_TAGS_PT.get(tag)


def known_license(language: str, value: str) -> str | None:
    """LIV's own license templates in Portuguese, or None.

    None means "not ours to translate": the caller shows the
    curator's words exactly as written.
    """
    if language != "pt-BR":
        return None
    match = re.fullmatch(
        r"Public domain: the author died in ([0-9]{3,4}), so a "
        r"life-plus-70-years term has expired, and the source "
        r"catalog states this copy is public domain in the USA\. "
        r"The operator checks the edition in hand before signing\.",
        value)
    if match:
        return (
            "Domínio público — o autor morreu em "
            f"{match.group(1)}, o prazo de vida + 70 anos já "
            "venceu, e o catálogo de origem declara esta cópia "
            "em domínio público nos Estados Unidos.")
    match = re.fullmatch(
        r"Public domain: the author died in ([0-9]{3,4}) and this "
        r"named English translation is itself in the public "
        r"domain; the source catalog states this copy is public "
        r"domain in the USA\. A modern translation would not be: "
        r"the operator checks the edition in hand before "
        r"signing\.", value)
    if match:
        return (
            "Domínio público — o autor morreu em "
            f"{match.group(1)} e esta tradução para o inglês, "
            "nomeada na ficha, também está em domínio público; "
            "uma tradução moderna não estaria.")
    if value == ("CC0 1.0 (public domain dedication, stated in "
                 "the work)"):
        return ("CC0 1.0 — dedicação ao domínio público, "
                "declarada na própria obra")
    # LIV's own piece-by-piece license for the 1871 comic
    # theatre (source eBook #30461): a custom text, so no
    # template above matches it, and the record showed the
    # new book's license in English only.  Keyed to that one
    # signed text by its opening and its source number; the
    # declared limits travel into Portuguese with it, never
    # dropped in translation.
    if (value.startswith("Public domain, piece by piece "
                         "(source eBook #30461):")):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1890, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), as duas peças, a ADVERTENCIA e "
            "o aviso assinado de 1871 estão em domínio "
            "público desde 1961, e a reserva histórica de "
            "direitos de representação desse aviso venceu com "
            "o prazo do autor; o maestro nomeado na "
            "ADVERTENCIA, Francisco de Sá Noronha (m. 1881), "
            "acabou não colaborando, e nenhuma música ou "
            "partitura dele está na cópia, só títulos de "
            "músicas nas rubricas; as trovas populares e o "
            "auto das aldeias do Minho são, pela declaração "
            "do próprio autor, feitos ou copiados das canções "
            "populares, sem autor nomeado, impressos em 1871 "
            "— mesmo como obra anônima, o prazo (art. 43, 70 "
            "anos da publicação) venceu há muito. Limite "
            "declarado, aqui e não escondido: não se afirma "
            "prova trova a trova de que cada verso popular "
            "copiado era anônimo, e a enumeração das citações "
            "veio de varredura dirigida e amostragem, não de "
            "leitura linha a linha — uma citação curta não "
            "notada foi, de todo modo, impressa em 1871. Sem "
            "edição moderna, tradução, notas nem aparelho "
            "moderno; os créditos de transcrição e a licença "
            "da fonte, nos bytes exatos, são da própria "
            "fonte, e o catálogo de origem declara esta cópia "
            "em domínio público nos Estados Unidos.")
    # LIV's own piece-by-piece license for the 1886 sonnets
    # (source eBook #20142), keyed to that one signed text as
    # above; the declared limits travel into Portuguese with
    # it, never dropped in translation.
    if (value.startswith("Public domain, piece by piece "
                         "(source eBook #20142):")):
        return (
            "Domínio público, peça por peça — o poeta morreu "
            "em 1891, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), os poemas e sonetos estão em "
            "domínio público desde 1962; o prefácio assinado "
            "é de J. P. Oliveira Martins (m. 1894), em "
            "domínio público desde 1965 pelo mesmo artigo, e "
            "cita os versos do próprio poeta e uma pergunta "
            "curta de um amigo sem nome, impressa em 1886; as "
            "duas epígrafes são antigas — um verso de salmo "
            "em latim e “Morrer é ser iniciado”, creditado na "
            "cópia só à Anthologia Grega, sem tradutor "
            "nomeado, como impresso em 1886; as dedicatórias "
            "são só nomes. Limite declarado, aqui e não "
            "escondido: a enumeração das citações veio de "
            "varredura dirigida e amostragem, não de leitura "
            "linha a linha — uma citação curta não notada "
            "foi, de todo modo, impressa em 1886. Sem edição "
            "moderna, tradução, notas nem aparelho moderno; "
            "os créditos de transcrição e a licença da fonte, "
            "nos bytes exatos, são da própria fonte, e o "
            "catálogo de origem declara esta cópia em domínio "
            "público nos Estados Unidos.")
    # LIV's own piece-by-piece license for the 1875 Porto novel
    # (source eBook #16443), keyed to that one signed text as
    # above; the declared limits travel into Portuguese with
    # it, never dropped in translation.
    if (value.startswith("Public domain, piece by piece "
                         "(source eBook #16443):")):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1871, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), o romance está em domínio "
            "público desde 1942; esta terceira edição de 1875 "
            "não traz prefácio, introdução, nota de editor "
            "nem ilustrador — nada editorial a datar além da "
            "própria impressão de 1875, e a única nota é do "
            "próprio autor; as canções e a lenda que ele "
            "traduz dentro do romance são de Mackay (m. "
            "1889), Morris (m. 1864) e Féval (m. 1887), todos "
            "em domínio público pelo mesmo artigo, nas "
            "versões portuguesas do próprio autor, sem música "
            "nem partitura na cópia. Limite declarado, aqui e "
            "não escondido: alguns fragmentos curtos citados, "
            "da época, não têm autor identificado, e a "
            "enumeração veio de blocos em verso e varredura "
            "de citações, não de leitura linha a linha — "
            "tudo, de todo modo, impresso em 1875. Sem edição "
            "moderna, tradução, notas nem aparelho moderno; "
            "os créditos de transcrição e a licença da fonte, "
            "nos bytes exatos, são da própria fonte, e o "
            "catálogo de origem declara esta cópia em domínio "
            "público nos Estados Unidos.")
    # LIV's own piece-by-piece license for the 1871 Porto novel
    # (source eBook #16428), keyed to that one signed text as
    # above; the declared limits travel into Portuguese with
    # it, never dropped in translation.
    if (value.startswith("Public domain, piece by piece "
                         "(source eBook #16428):")):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1871, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), o romance está em domínio "
            "público desde 1942; esta impressão do Porto de "
            "1871, os dois volumes, não traz prefácio, "
            "introdução, nota de editor, notas nem ilustrador "
            "— nada editorial a datar além da própria "
            "impressão de 1871; os versos citados são de "
            "Victor Hugo (m. 1885) e a única frase creditada "
            "é de Almeida Garrett (m. 1854), ambos em domínio "
            "público pelo mesmo artigo. Limite declarado, "
            "aqui e não escondido: a enumeração veio de "
            "blocos indentados e varredura de citações, não "
            "de leitura linha a linha — tudo, de todo modo, "
            "impresso em 1871. Sem edição moderna, tradução, "
            "notas nem aparelho moderno; os créditos de "
            "transcrição e a licença da fonte, nos bytes "
            "exatos, são da própria fonte, e o catálogo de "
            "origem declara esta cópia em domínio público nos "
            "Estados Unidos.")
    # LIV's own piece-by-piece license for the 1900 memoir
    # (source eBook #76030), keyed to that one signed text as
    # above; the declared limits travel into Portuguese with
    # it, never dropped in translation.
    if (value.startswith("Public domain, piece by piece "
                         "(source eBook #76030):")):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1910, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), a memória, o prefácio e as "
            "notas dela estão em domínio público desde 1981; "
            "esta impressão do Rio de Janeiro e Paris de "
            "1900 não traz prefácio nem notas de outra "
            "pessoa nem ilustrador, e a capa tipográfica, o "
            "catálogo da livraria e o colofão são matéria "
            "editorial anônima de 1900, em domínio público "
            "pelo art. 43; as pessoas citadas nela, todas "
            "identificadas, morreram até 1923, as citações "
            "longas até 1898, e o único artigo anônimo de "
            "revista citado é de 1890, art. 43 outra vez. "
            "Limites declarados, aqui e não escondidos: a "
            "enumeração veio de varredura de citações, não "
            "de leitura linha a linha, a fala curta relatada "
            "de contemporâneos sem nome está nas palavras "
            "do próprio autor de 1900, e as datas do "
            "tradutor de Tácito creditado não foram "
            "reconferidas. Sem edição moderna, tradução, "
            "notas nem aparelho moderno; os créditos de "
            "transcrição e a licença da fonte, nos bytes "
            "exatos, são da própria fonte, e o catálogo de "
            "origem declara esta cópia em domínio público "
            "nos Estados Unidos.")
    # The six custom licenses the 0.32.0 hidden clients still
    # found in long English on the main record -- Cantos, Amor
    # de Salvação, Prosas Bárbaras, Como e porque sou
    # romancista, Marilia de Dirceo, Inocência (6 of 51
    # measured) -- while every other classic read in
    # Portuguese.  Each signed text carries no source number
    # in its opening, so each is keyed to its own distinctive
    # opening, name and date included; the declared limits
    # and residual risks travel into Portuguese whole, never
    # dropped in translation.  A census test now holds every
    # curated and starter license to a Portuguese line, so
    # the next custom license cannot leak the same way.
    if value.startswith(
            "Public domain: the author died in 1900 and the "
            "introduction author, Jaime Batalha Reis, in 1935,"):
        return (
            "Domínio público — o autor morreu em 1900 e o autor "
            "da introdução, Jaime Batalha Reis, em 1935, então "
            "os prazos de vida + 70 anos venceram (o da "
            "introdução, no Brasil, desde 2006), e o catálogo "
            "de origem declara esta cópia em domínio público "
            "nos Estados Unidos.")
    if value.startswith(
            "Public domain: the author died in 1899 and the "
            "illustrator Alfredo Norfini in 1944,"):
        return (
            "Domínio público — o autor morreu em 1899 e o "
            "ilustrador Alfredo Norfini em 1944, então os "
            "prazos de vida + 70 anos venceram; o prefácio sem "
            "assinatura, de 1905, publicado em 1906, é anônimo "
            "na face da cópia, então, pelo art. 43 da Lei "
            "9.610/1998 (70 anos de 1º de janeiro do ano "
            "seguinte à primeira publicação), o prazo dele "
            "terminou em 1977. Risco residual declarado, aqui "
            "e não escondido: se um dia se mostrasse que o "
            "autor do prefácio se fez conhecer e morreu depois "
            "de 1955, o parágrafo único desse artigo reabriria "
            "só o prefácio — e nada na cópia nem no catálogo "
            "aponta para isso. O catálogo de origem declara "
            "esta cópia em domínio público nos Estados Unidos.")
    if value.startswith(
            "Public domain, piece by piece: the author died in "
            "1864, Alexandre Herculano,"):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1864, Alexandre Herculano, de quem a edição "
            "traz o artigo de 1847, em 1877, e Carlos Guido, "
            "citado em parte na nota 'Retractação' do próprio "
            "poeta, em 1918, então os prazos de vida + 70 anos "
            "venceram; as epígrafes e as citações das notas "
            "foram todas impressas nesta edição de 1860, com "
            "os autores identificáveis mortos no século XIX (o "
            "mais recente identificado, Zorrilla, em 1893). "
            "Honestidade residual declarada, aqui e não "
            "escondida: duas ou três atribuições abreviadas de "
            "epígrafe não foram identificadas nome a nome — "
            "citações curtas impressas em 1860, de autores já "
            "adultos e publicados então, sem aparelho moderno; "
            "a gravura do retrato é anônima na face da cópia "
            "(só a assinatura em fac-símile do poeta), "
            "publicada em 1860, então, pelo art. 43 da Lei "
            "9.610/1998, o prazo dela terminou em 1931. O "
            "catálogo de origem declara esta cópia em domínio "
            "público nos Estados Unidos.")
    if value.startswith(
            "Public domain, piece by piece: the author died in "
            "1810 (the source catalog's dates),"):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1810 (as datas do catálogo de origem), então o "
            "prazo de vida + 70 anos venceu há muito; toda "
            "outra peça da cópia foi impressa em 1812 ou 1824 "
            "— o 'AO LEITOR.' anônimo do editor de 1812 "
            "(anônimo na face da cópia, prazo do art. 43 da "
            "Lei 9.610/1998 terminado em 1883), a tradução "
            "marcada e qualquer poema da terceira parte de mão "
            "disputada, todos de autores já publicados, no "
            "mais tardar, no começo do século XIX, sem edição "
            "moderna, tradução, notas nem aparelho moderno; os "
            "créditos de transcrição e a licença da fonte, nos "
            "bytes exatos, são da própria fonte, e o catálogo "
            "de origem declara esta cópia em domínio público "
            "nos Estados Unidos.")
    if value.startswith(
            "Public domain, piece by piece: the author died in "
            "1890, so under Brazilian Law 9.610/1998, article "
            "41 (life plus 70 years), his text -- novel, "
            "dedication and OBSERVAÇÃO,"):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1890, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), o texto dele — romance, "
            "dedicatória e OBSERVAÇÃO, numa edição do tempo "
            "dele — está em domínio público desde 1961; as "
            "epígrafes do rosto são de Byron (m. 1824) e "
            "Victor Hugo (m. 1885), e as citações curtas "
            "achadas dentro são de Almeida Garrett (m. 1854) e "
            "António Feliciano de Castilho (m. 1875), todos os "
            "prazos vencidos há muito. Limite declarado, aqui "
            "e não escondido: essa enumeração veio de varredura "
            "dirigida e amostragem, não de leitura linha a "
            "linha — uma citação curta não notada foi, de todo "
            "modo, impressa em 1864. Sem edição moderna, "
            "tradução, notas nem aparelho moderno; os créditos "
            "de transcrição e a licença da fonte, nos bytes "
            "exatos, são da própria fonte, e o catálogo de "
            "origem declara esta cópia em domínio público nos "
            "Estados Unidos.")
    if value.startswith(
            "Public domain, piece by piece: the author died in "
            "1877, so under Brazilian Law 9.610/1998, article "
            "41 (life plus 70 years), his letter"):
        return (
            "Domínio público, peça por peça — o autor morreu "
            "em 1877, então, pela Lei 9.610/1998, art. 41 "
            "(vida + 70 anos), a carta dele e a nota assinada "
            "[1] estão em domínio público desde 1948; a "
            "apresentação de 1893 é de Mário de Alencar, filho "
            "do autor, que morreu em 1925, em domínio público "
            "desde 1996; as notas sem assinatura [2] e [3] "
            "foram impressas nesta edição de 1893 e, mesmo "
            "como obra anônima, o prazo (art. 43, 70 anos da "
            "publicação) venceu há muito; as únicas citações "
            "entre aspas angulares são duas frases de José da "
            "Silva Mendes Leal (m. 1886) e um aviso anônimo de "
            "jornal, de uma frase, todos impressos em 1893. "
            "Limite declarado, aqui e não escondido: essa "
            "enumeração veio de varredura dirigida e "
            "amostragem, não de leitura linha a linha — uma "
            "citação curta não notada foi, de todo modo, "
            "impressa em 1893. Sem edição moderna, tradução, "
            "notas nem aparelho moderno; os créditos de "
            "transcrição e a licença da fonte, nos bytes "
            "exatos, são da própria fonte, e o catálogo de "
            "origem declara esta cópia em domínio público nos "
            "Estados Unidos.")
    if value in ("Public domain", "Public domain."):
        return "Domínio público"
    return None


def known_provenance(language: str, value: str) -> str | None:
    """LIV's own provenance templates in Portuguese, or None.

    An address inside a template is carried over byte for byte;
    translating the sentence never rewrites where a copy came
    from.
    """
    if language != "pt-BR":
        return None
    match = re.fullmatch(
        r"Curated public-domain source copy, source eBook "
        r"#([0-9]+) \(catalog page (https://[^\s)]+)\); fetched "
        r"from the stated address and checked by the operator "
        r"before signing\.", value)
    if match:
        return (
            "cópia de domínio público escolhida para a coleção, "
            f"eBook de origem nº {match.group(1)} — página no "
            f"catálogo de origem: {match.group(2)}")
    match = re.fullmatch(
        r"Curated public-domain source copy: a mechanical scan "
        r"of the ([0-9]{4}) third edition, stated public domain "
        r"in Brazil and the USA on its file page "
        r"(https://[^\s;]+); fetched from the stated address "
        r"and checked by the operator before signing\.", value)
    if match:
        return (
            "cópia de domínio público escolhida para a coleção: "
            f"digitalização da terceira edição, de {match.group(1)}, "
            "declarada em domínio público no Brasil e nos "
            f"Estados Unidos na página do arquivo: {match.group(2)}")
    if value == ("Written for the CypherLibrary starter commons "
                 "and bundled with the software "
                 "(cypherlibrary/starter.py); no third-party text "
                 "is included."):
        return ("escrita para a coleção inicial do LIV e incluída "
                "no próprio software; nenhum texto de terceiros")
    if value == "Written in the LIV reader":
        return "escrito no próprio LIV"
    return None


_EDITION_LANGUAGES_PT = {
    "Portuguese": "português", "Spanish": "espanhol",
    "English": "inglês", "French": "francês",
    "German": "alemão", "Italian": "italiano",
    "Russian": "russo",
}


def known_edition(language: str, value: str) -> str | None:
    """LIV's own edition templates in Portuguese, or None.

    A parenthetical the template carries ("1890 edition with a
    biographical notice") is not half-translated here: the plain
    line says what the copy is, and the exact signed edition,
    parenthetical and all, waits in the record details.
    """
    if language != "pt-BR":
        return None
    names = "|".join(_EDITION_LANGUAGES_PT)
    match = re.fullmatch(
        rf"Original ({names}) text, Tome ([IVX]+) of five, "
        r"source eBook #([0-9]+)", value)
    if match:
        return (
            "texto original em "
            f"{_EDITION_LANGUAGES_PT[match.group(1)]}, tomo "
            f"{match.group(2)} de cinco, eBook de origem "
            f"nº {match.group(3)}")
    match = re.fullmatch(
        rf"Original ({names}) text(?: \(.+\))?, source eBook "
        r"#([0-9]+)", value)
    if match:
        return (
            "texto original em "
            f"{_EDITION_LANGUAGES_PT[match.group(1)]}, eBook de "
            f"origem nº {match.group(2)}")
    if value == ("Original Portuguese text, third corrected "
                 "edition scan (1905)"):
        return ("texto original em português, digitalização da "
                "terceira edição corrigida (1905)")
    match = re.fullmatch(
        r"English translation by (.+?) \(([0-9]{4}(?:-[0-9]{4})?)\), "
        r"itself in the public domain; not the Russian original, "
        r"source eBook #([0-9]+)", value)
    if match:
        return (
            f"tradução para o inglês de {match.group(1)} "
            f"({match.group(2)}), também em domínio público; não "
            "é o original em russo, eBook de origem "
            f"nº {match.group(3)}")
    return None


# The catalog. Keys are the exact English source strings the reader
# passes through Reader._t/_tf, HTML fragments included; values are
# the Brazilian Portuguese a non-technical reader should see, in the
# site's voice ("você", plain words, prateleira for shelf).
_PT_BR: dict[str, str] = {
    # Page chrome (_page)
    "Skip to content": "Pular para o conteúdo",
    "Your catalog file is damaged.":
        "O arquivo do seu catálogo está danificado.",
    "Your catalog file is damaged: {0}.":
        "O arquivo do seu catálogo está danificado: {0}.",
    "That error could not be recorded: the file "
    "reader-errors.log in your shelf folder is full or could "
    "not be written. Whoever helps you will need you to say "
    "what you were doing when this happened.":
        "Esse erro não pôde ser registrado: o arquivo "
        "reader-errors.log na pasta da sua prateleira está "
        "cheio ou não pôde ser escrito. Quem ajudar você vai "
        "precisar que você conte o que estava fazendo quando "
        "isso aconteceu.",
    "Some catalog records could not be read, so this shelf may "
    "look emptier than it is. Your books were not deleted. Make "
    "a safety copy, then ask for help or restore from a safety "
    "copy (Safety copy page).":
        "Algumas fichas do catálogo não puderam ser lidas, então "
        "esta prateleira pode parecer mais vazia do que está. "
        "Seus livros não foram apagados. Faça uma cópia de "
        "segurança e depois peça ajuda ou restaure de uma cópia "
        "de segurança (página Cópia de segurança).",
    "A shelf file is damaged: {0}.":
        "Um arquivo da prateleira está danificado: {0}.",
    "Shelf files are damaged: {0}.":
        "Arquivos da prateleira estão danificados: {0}.",
    "That file could not be read, so this shelf may look emptier "
    "than it is, and a book may look missing when it is not. "
    "Your books were not deleted, and the damaged file was left "
    "untouched. Make a safety copy, then ask for help or restore "
    "from a safety copy (Safety copy page).":
        "Esse arquivo não pôde ser lido, então esta prateleira "
        "pode parecer mais vazia do que está, e um livro pode "
        "parecer que sumiu quando não sumiu. Seus livros não "
        "foram apagados, e o arquivo danificado foi deixado "
        "intocado. Faça uma cópia de segurança e depois peça "
        "ajuda ou restaure de uma cópia de segurança (página "
        "Cópia de segurança).",
    "<h1>Not found</h1><p>The list of this book's pieces could "
    "not be read (the file manifests.json is damaged), so LIV "
    "cannot open it here right now — the book itself was not "
    "removed.</p><p><a href=\"/shelf\">Back to your shelf</a></p>":
        "<h1>Não encontrado</h1><p>A lista dos pedaços deste "
        "livro não pôde ser lida (o arquivo manifests.json está "
        "danificado), então o LIV não consegue abri-lo aqui "
        "agora — o livro em si não foi removido.</p>"
        "<p><a href=\"/shelf\">Voltar para a sua prateleira</a></p>",
    "That error was recorded in the file reader-errors.log in "
    "your shelf folder, so whoever helps you can see what "
    "happened.":
        "Esse erro foi registrado no arquivo reader-errors.log "
        "na pasta da sua prateleira, para quem ajudar você poder "
        "ver o que aconteceu.",
    "A library no one can burn.":
        "Uma biblioteca que ninguém pode queimar.",
    "Library": "Biblioteca",
    "Shelf": "Prateleira",
    "Add a book": "Adicionar um livro",
    "Write": "Escrever",
    # Interactive article library: tabs, kinds, comments, inbox
    "My articles": "Meus artigos",
    "Books": "Livros",
    "Opinion articles": "Artigos de opinião",
    "Legal articles": "Artigos jurídicos",
    "Academic articles": "Artigos acadêmicos",
    "Opinion article": "Artigo de opinião",
    "Legal article": "Artigo jurídico",
    "Academic article": "Artigo acadêmico",
    "Books and articles": "Livros e artigos",
    "All articles": "Todos os artigos",
    "A book or other work": "Um livro ou outra obra",
    "What are you publishing?": "O que você vai publicar?",
    "Block": "Bloquear",
    "[[0:like|likes]]": "[[0:curtida|curtidas]]",
    "[[0:comment|comments]]": "[[0:comentário|comentários]]",
    "Most relevant": "Mais relevantes",
    "newer edition": "edição mais nova",
    "there is a newer edition": "há uma edição mais nova",
    "there may be another edition here": "pode haver outra edição aqui",
    "No signed link — only the same title and author: ": "Sem vínculo assinado — só título e autor iguais: ",
    "more on this work's page": "mais na ficha desta obra",
    "Same title and author": "Título e autor iguais",
    "<p class=\"meta\">This shelf knows other works with the same title and author (accents and capitalization aside). They may be other editions — or different works that share a name. No signed record links them to this one, so nothing was merged: you decide.</p>": "<p class=\"meta\">Esta prateleira conhece outras obras com título e autor iguais (sem contar acentos e maiúsculas). Elas podem ser outras edições — ou obras diferentes com o mesmo nome. Nenhum registro assinado faz essa ligação, então nada foi fundido: você decide.</p>",
    "Showing {0}–{1} of {2} works with the same title and author (page {3} of {4}).": "Mostrando {0}–{1} de {2} obras com título e autor iguais (página {3} de {4}).",
    "go to the first page of the works with the same title and author": "ir para a primeira página das obras com título e autor iguais",

    "<p class=\"meta\">Relevance counts likes and comments this shelf has seen, with curators you follow weighing more, older pieces fading with time; pieces with no likes or comments yet simply come newest first. There is no global ranking: keys are free to mint, so counts can be inflated elsewhere — this order is your shelf's view, not a verdict.</p>":
        "<p class=\"meta\">A relevância conta curtidas e comentários que esta prateleira já viu, com peso maior para curadores que você segue, e textos mais antigos vão perdendo força com o tempo; textos sem curtidas nem comentários ainda vêm simplesmente dos mais novos para os mais velhos. Não há ranking global: chaves são grátis de criar, então contagens podem ser infladas em outro lugar — esta ordem é a visão da sua prateleira, não um veredito.</p>",
    "<p>Removing moves <strong>the copy kept on this computer</strong> to this shelf's local trash and takes the article off your shelf listings.</p>": "<p>Remover leva <strong>a cópia guardada neste computador</strong> para a lixeira local desta prateleira e tira o artigo das listas da sua prateleira.</p>",
    "<p>Removing moves <strong>the copy kept on this computer</strong> to this shelf's local trash and takes the book off your shelf listings.</p>": "<p>Remover leva <strong>a cópia guardada neste computador</strong> para a lixeira local desta prateleira e tira o livro das listas da sua prateleira.</p>",
    "<p>The catalog record stays, so the article is not erased from existence: it does not come back on its own or behind your back, nobody else's shelf is touched, and your reading progress is kept. You can bring it back any time from Books and articles you removed, with its text: the trash copy is on this computer only, never shared, and the space is only freed if you delete it for good there.</p>": "<p>O registro no catálogo fica, então o artigo não deixa de existir: ele não volta sozinho nem escondido, a prateleira de ninguém é tocada, e o seu progresso de leitura fica guardado. Você pode trazer ele de volta quando quiser, em Livros e artigos que você removeu, com o texto dele: a cópia da lixeira fica só neste computador, nunca é compartilhada, e o espaço só é liberado se você apagar ela de vez lá.</p>",
    "<p>The catalog record stays, so the book is not erased from existence: it does not come back on its own or behind your back, nobody else's shelf is touched, and your reading progress is kept. You can bring it back any time from Books and articles you removed. A classic that ships with the LIV returns at once, and a copy that was here returns from the local trash, which is never shared; the space is only freed if you delete it for good there.</p>": "<p>O registro no catálogo fica, então o livro não deixa de existir: ele não volta sozinho nem escondido, a prateleira de ninguém é tocada, e o seu progresso de leitura fica guardado. Você pode trazer ele de volta quando quiser, em Livros e artigos que você removeu. Um clássico que vem com o LIV volta na hora, e uma cópia que estava aqui volta da lixeira local, que nunca é compartilhada; o espaço só é liberado se você apagar ela de vez lá.</p>",
    '<p class="meta">These books and articles are off your shelf, and they do not come back on their own — each one only returns if you ask. A classic that ships with the LIV returns at once; a copy that was here waits in the local trash and returns with its text; anything else is allowed again and needs a source online, or the file again.</p>': '<p class="meta">Estes livros e artigos estão fora da sua prateleira, e eles não voltam sozinhos — cada um só volta se você pedir. Um clássico que vem com o LIV volta na hora; uma cópia que estava aqui espera na lixeira local e volta com o texto dela; o resto volta a ser permitido e precisa de uma fonte online, ou do arquivo de novo.</p>',
    '<p class="meta">Its copy waits in the local trash on this computer, so bringing it back returns the text itself.</p>': '<p class="meta">A cópia dele espera na lixeira local deste computador, então trazer de volta devolve o próprio texto.</p>',
    'Delete the trash copy for good': 'Apagar de vez a cópia da lixeira',
    'Delete this copy for good?': 'Apagar esta cópia de vez?',
    '<h1>Delete this copy for good?</h1>': '<h1>Apagar esta cópia de vez?</h1>',
    '<p>This deletes the only copy kept in the local trash on this computer. It cannot be undone: bringing the work back afterwards would need a source online, or the file again.</p>': '<p>Isto apaga a única cópia guardada na lixeira local deste computador. Não tem volta: trazer a obra de volta depois precisaria de uma fonte online, ou do arquivo de novo.</p>',
    'Yes, delete it for good': 'Sim, apagar de vez',
    'Cancel — keep the trash copy': 'Cancelar — manter a cópia da lixeira',
    'Trash copy: {0} on this computer.': 'Cópia da lixeira: {0} neste computador.',
    "Most recent": "Mais recentes",
    "♥ Like this article": "♥ Curtir este artigo",
    "♥ Liked — undo": "♥ Você curtiu — desfazer",
    "<p class=\"meta\">Relevance counts likes and comments this shelf has seen, with curators you follow weighing more. There is no global ranking: keys are free to mint, so counts can be inflated elsewhere — this order is your shelf's view, not a verdict.</p>":
        "<p class=\"meta\">A relevância conta curtidas e comentários que esta prateleira já viu, com peso maior para curadores que você segue. Não há ranking global: chaves são grátis de criar, então contagens podem ser infladas em outro lugar — esta ordem é a visão da sua prateleira, não um veredito.</p>",
    "<p class=\"meta\">A like is signed with your shelf key, one per key, and travels by gossip like comments. Counts are what this shelf has seen — there is no global ranking.</p>":
        "<p class=\"meta\">A curtida é assinada com a chave da sua prateleira, uma por chave, e viaja de prateleira em prateleira como os comentários. As contagens são o que esta prateleira já viu — não há ranking global.</p>",
    "by ": "por ",
    "available now — held on this shelf":
        "disponível agora — guardado nesta prateleira",
    "in the catalog — download tries the sources online now":
        "no catálogo — o download tenta as fontes online agora",
    "in the catalog, waiting for a source":
        "no catálogo, aguardando uma fonte",
    "<h2>Comments</h2>": "<h2>Comentários</h2>",
    "<h3>Leave a comment</h3>": "<h3>Deixe um comentário</h3>",
    "<p><label>Your comment<br>": "<p><label>Seu comentário<br>",
    "<p><button type=\"submit\">Sign and post comment</button></p></form>":
        "<p><button type=\"submit\">Assinar e publicar o comentário</button></p></form>",
    "<h1>My articles</h1>": "<h1>Meus artigos</h1>",
    "<h2>Comments on my articles</h2>":
        "<h2>Comentários nos meus artigos</h2>",
    "<h2>My published articles</h2>":
        "<h2>Meus artigos publicados</h2>",
    "on ": "em ",
    "{0} [[0:comment|comments]] from readers so far.":
        "{0} [[0:comentário|comentários]] de leitores até agora.",
    "choose what you are publishing: a book, or an opinion, legal, or academic article":
        "escolha o que você vai publicar: um livro, ou um artigo de opinião, jurídico ou acadêmico",
    "<p class=\"meta\">Articles travel like books: the catalog record spreads by gossip so everyone sees the article exists, and the text downloads from whoever is online holding it. If only the author holds it and goes offline, it waits in the catalog until a copy returns — download or follow the author and your shelf becomes a new source.</p>":
        "<p class=\"meta\">Artigos viajam como livros: a ficha no catálogo se espalha de prateleira em prateleira, então todo mundo enxerga que o artigo existe, e o texto baixa de quem estiver online segurando ele. Se só o autor segura e ele sair, o artigo espera no catálogo até uma cópia voltar — baixe ou siga o autor e a sua prateleira vira uma nova fonte.</p>",
    "<p>No articles of this kind on this shelf yet. <a href=\"/write\">Write the first one</a>, or connect to the network and let the catalog bring them.</p>":
        "<p>Ainda não há artigos desse tipo nesta prateleira. <a href=\"/write\">Escreva o primeiro</a>, ou conecte à rede e deixe o catálogo trazer.</p>",
    "<p class=\"meta\">Articles appear under their own tab, with a comment box below them that readers sign with their key. You read the comments on your articles in My articles. The catalog record spreads by gossip; the text downloads from whoever is online holding it, so readers who download become new sources.</p>":
        "<p class=\"meta\">Artigos aparecem na aba deles, com uma caixa de comentários embaixo que os leitores assinam com a chave deles. Você lê os comentários dos seus artigos em Meus artigos. A ficha no catálogo se espalha de prateleira em prateleira; o texto baixa de quem estiver online segurando ele, então quem baixa vira uma nova fonte.</p>",
    "<p class=\"meta\">No comments yet. Yours can be the first — the author reads them in My articles.</p>":
        "<p class=\"meta\">Ainda nenhum comentário. O seu pode ser o primeiro — o autor lê em Meus artigos.</p>",
    "<p class=\"meta\">Everyone who syncs the catalog sees this article exists. The text itself downloads from whoever is online holding it — if only the author holds it and goes offline, it waits here until a copy returns. Downloading it, or following the author, makes your shelf a new source.</p>":
        "<p class=\"meta\">Todo mundo que sincroniza o catálogo enxerga que este artigo existe. O texto em si baixa de quem estiver online segurando ele — se só o autor segura e ele sair, o artigo espera aqui até uma cópia voltar. Baixar o artigo, ou seguir o autor, faz a sua prateleira virar uma nova fonte.</p>",
    "<p class=\"meta\">Articles signed with this shelf's key, and the comments readers left on them. Comments travel by gossip like the catalog, so new ones appear here as shelves meet — there is no account and no server holding them for you.</p>":
        "<p class=\"meta\">Artigos assinados com a chave desta prateleira, e os comentários que os leitores deixaram neles. Comentários viajam de prateleira em prateleira como o catálogo, então os novos aparecem aqui conforme as prateleiras se encontram — não há conta nem servidor guardando eles para você.</p>",
    "<p class=\"meta\">No comments from readers yet. When someone comments and their shelf meets yours through the network, it shows up here.</p>":
        "<p class=\"meta\">Ainda nenhum comentário de leitores. Quando alguém comentar e a prateleira dela encontrar a sua pela rede, aparece aqui.</p>",
    "<p class=\"meta\">You have not published an article yet. <a href=\"/write\">Write one</a> — opinion, legal, or academic — and it appears under its tab for every shelf that syncs the catalog.</p>":
        "<p class=\"meta\">Você ainda não publicou um artigo. <a href=\"/write\">Escreva um</a> — de opinião, jurídico ou acadêmico — e ele aparece na aba dele para toda prateleira que sincronizar o catálogo.</p>",
    "<h1>Showcase</h1>": "<h1>Vitrine</h1>",
    "{0} [[0:work|works]] held here, {1} catalog [[1:record|records]]. Search runs locally; nothing leaves this machine unless you connect to the network.":
        "{0} [[0:obra guardada|obras guardadas]] aqui, {1} [[1:registro|registros]] no catálogo. A busca roda localmente; nada sai desta máquina, a menos que você conecte à rede.",
    "<p class=\"meta\">Open a shelf above: books organised as public-domain classics, your own shelf, and what the network can bring; articles by kind, highlighted by likes and comments. New public-domain books arrive through <a href=\"/channel\">Check for new books</a>; the opt-in network lives on the <a href=\"/network\">network page</a>.</p>":
        "<p class=\"meta\">Abra uma prateleira acima: livros organizados em clássicos de domínio público, a sua prateleira e o que a rede pode trazer; artigos por tipo, em destaque por curtidas e comentários. Livros novos de domínio público chegam por <a href=\"/channel\">Verificar livros novos</a>; a rede opcional fica na <a href=\"/network\">página da rede</a>.</p>",
    "Showcase": "Vitrine",
    "Read now": "Ler agora",
    "Download EPUB": "Baixar EPUB",
    "public domain": "domínio público",
    "Machado de Assis em 1904. Domínio público / Acervo Arquivo Nacional.":
        "Machado de Assis em 1904. Domínio público / Acervo Arquivo Nacional.",
    "<p>Joaquim Maria Machado de Assis (1839–1908) was born poor in Rio de Janeiro, learned languages alone, and became the greatest writer Brazil has produced — the ironic chronicler of a society that smiled while it rotted. He founded the Brazilian Academy of Letters and wrote sentences that still cut like a scalpel wrapped in silk.</p>":
        "<p>Joaquim Maria Machado de Assis (1839–1908) nasceu pobre no Rio de Janeiro, aprendeu línguas sozinho e se tornou o maior escritor que o Brasil já produziu — o cronista irônico de uma sociedade que sorria enquanto apodrecia. Fundou a Academia Brasileira de Letras e escreveu frases que ainda cortam como um bisturi enrolado em seda.</p>",
    "<p><em>Memórias Póstumas de Brás Cubas</em> is told by a dead man. Brás Cubas, having died, decides to narrate his life: the loves that failed, the ambition that shrank, the famous plaster that never cured anything. Chapters last a page, a paragraph, a single line — and the reader is teased, warned and flattered. It is funny, cruel and strangely tender, and it changed Brazilian literature forever.</p>":
        "<p><em>Memórias Póstumas de Brás Cubas</em> é narrado por um defunto. Brás Cubas, já morto, resolve contar a própria vida: os amores que fracassaram, a ambição que encolheu, o famoso emplasto que nunca curou coisa alguma. Há capítulos de uma página, de um parágrafo, de uma única linha — e você, leitor, é provocado, advertido e bajulado. É engraçado, cruel e estranhamente terno, e mudou a literatura brasileira para sempre.</p>",
    "Public-domain classics": "Clássicos de domínio público",
    "My shelf": "Minha prateleira",
    "Available on the network": "Disponíveis na rede",
    "New books": "Livros novos",
    "Check for new books": "Verificar livros novos",
    "<h1>Check for new books</h1>": "<h1>Verificar livros novos</h1>",
    "Save": "Salvar",
    "Download new catalog classics automatically while the network is on":
        "Baixar clássicos novos do catálogo automaticamente enquanto a rede estiver ligada",
    "{0} new [[0:book|books]] in the catalog": "{0} [[0:livro novo|livros novos]] no catálogo",
    "{0} is on your shelf now, verified against the signed catalog.":
        "{0} já está na sua prateleira, conferido contra o catálogo assinado.",
    "<p>Your shelf already holds every book in the signed catalog. Nothing new.</p>":
        "<p>A sua prateleira já guarda todos os livros do catálogo assinado. Nada novo.</p>",
    "<p class=\"meta\">New public-domain books enter a signed catalog published with the site. Checking downloads that one signed file, verifies its signature before trusting it, and shows what is new for your shelf. Each book then downloads only when you confirm, and only if its bytes match the signed hash. There is no account and no central server: the catalog is a signed file any mirror can carry. If you never check, nothing arrives. With the opt-in network on, the catalog is also checked once per sync round and new books are listed here; downloading stays your click unless you switch on automatic download below.</p>":
        "<p class=\"meta\">Livros novos de domínio público entram num catálogo assinado publicado junto do site. Verificar baixa esse único arquivo assinado, confere a assinatura antes de confiar nele e mostra o que há de novo para a sua prateleira. Cada livro só baixa quando você confirma, e só se os bytes baterem com o hash assinado. Não há conta nem servidor central: o catálogo é um arquivo assinado que qualquer espelho pode carregar. Se você nunca verificar, nada chega. Com a rede opcional ligada, o catálogo também é verificado uma vez por rodada de sincronização e os livros novos aparecem aqui; baixar continua sendo o seu clique, a menos que você ligue o download automático abaixo.</p>",
    "Collections": "Coleções",
    "Following": "Seguindo",
    "Display": "Aparência",
    "Help": "Ajuda",
    "LIV keeps, VOX speaks — copies live on volunteers' shelves.":
        "LIV guarda, VOX fala — as cópias vivem nas prateleiras "
        "dos voluntários.",
    # Safety copy (backup and the data folder, in the window)
    '<h2>Your folder and your safety copy</h2><p>Your shelf lives in one folder on this computer — no central server keeps it for you. The <a href="/backup">safety copy page</a> names that folder and downloads one complete backup file, identity included, for changing computers or surviving a dead disk; keep that file like a password.</p>':
        '<h2>A sua pasta e a sua cópia de segurança</h2><p>A sua prateleira mora numa pasta deste computador — nenhum servidor central a guarda por você. A <a href="/backup">página da cópia de segurança</a> mostra onde essa pasta fica e baixa um arquivo completo de cópia, com a sua identidade junto, para trocar de computador ou sobreviver a um disco que morreu; guarde esse arquivo como uma senha.</p>',
    '<h1>Safety copy</h1>':
        '<h1>Cópia de segurança</h1>',
    'Safety copy':
        'Cópia de segurança',
    '<p>Your shelf — your books and articles, your drafts, your reading progress, and the key that signs what you publish — lives in one folder on this computer. No central server keeps it for you, so that folder, or a safety copy of it, is what you take with you when you change computers or a disk dies.</p>':
        '<p>A sua prateleira — os seus livros e artigos, os seus rascunhos, o seu progresso de leitura e a chave que assina o que você publica — mora numa única pasta deste computador. Nenhum servidor central a guarda por você, então essa pasta, ou uma cópia de segurança dela, é o que você leva junto ao trocar de computador ou quando um disco morre.</p>',
    '<p>This shelf is running only in memory, so there is no folder and nothing to copy.</p>':
        '<p>Esta prateleira está rodando só na memória, então não há pasta nem o que copiar.</p>',
    '<h2>Where your shelf lives</h2>':
        '<h2>Onde a sua prateleira mora</h2>',
    '<p>With LIV closed, copying that whole folder copies the whole shelf. The safety copy below is easier to carry: one file, with every file inside checked by hash when it is restored.</p>':
        '<p>Com o LIV fechado, copiar essa pasta inteira copia a prateleira inteira. A cópia de segurança abaixo é mais fácil de carregar: um arquivo só, com cada arquivo de dentro conferido por hash na hora de voltar.</p>',
    '<p>There is nothing on this shelf yet, so there is no safety copy to make. Add a book or write something first; the button appears here.</p>':
        '<p>Ainda não há nada nesta prateleira, então não há cópia de segurança para fazer. Adicione um livro ou escreva alguma coisa primeiro; o botão aparece aqui.</p>',
    '<h2>Download a safety copy</h2>':
        '<h2>Baixar uma cópia de segurança</h2>',
    "<p>One .zip file with the books and articles held here, the catalog, your drafts and reading progress, and your identity. Derived caches and this machine's network settings stay out, so a restored shelf starts with the network off. Making the copy changes nothing on the shelf and dials nobody; a large shelf can take a while, and the download starts when the file is ready.</p>":
        '<p>Um arquivo .zip com os livros e artigos guardados aqui, o catálogo, os seus rascunhos e o seu progresso de leitura, e a sua identidade. Caches derivados e as configurações de rede desta máquina ficam de fora, então uma prateleira restaurada começa com a rede desligada. Fazer a cópia não muda nada na prateleira e não liga para ninguém; uma prateleira grande pode demorar um pouco, e o download começa quando o arquivo fica pronto.</p>',
    '<p><strong>Keep this file like a password.</strong> It contains your private key — the identity of this shelf — and it is not encrypted: anyone holding the file can read your drafts and sign as you, so never share it and never send it to anyone. Keep it somewhere other than this disk, an external drive for example, because a copy on the same disk protects against neither disk failure nor theft.</p>':
        '<p><strong>Guarde este arquivo como uma senha.</strong> Ele contém a sua chave privada — a identidade desta prateleira — e não é criptografado: quem tiver o arquivo pode ler os seus rascunhos e assinar como você, então nunca compartilhe e nunca mande para ninguém. Guarde em outro lugar que não este disco, um disco externo por exemplo, porque uma cópia no mesmo disco não protege nem contra o disco quebrar nem contra roubo.</p>',
    '<p><button class="primary" type="submit">Download the safety copy</button></p></form>':
        '<p><button class="primary" type="submit">Baixar a cópia de segurança</button></p></form>',
    '<h2>Coming back from a safety copy</h2>':
        '<h2>Voltar a partir de uma cópia de segurança</h2>',
    'The safety copy was not made, and nothing on the shelf was changed. The disk may be full, or the shelf changed while it was being copied — wait a moment and try again; if the network is on and syncing, disconnecting first helps.':
        'A cópia de segurança não foi feita, e nada na prateleira foi mudado. O disco pode estar cheio, ou a prateleira mudou enquanto era copiada — espere um momento e tente de novo; se a rede estiver ligada e sincronizando, desconectar antes ajuda.',
    # Search form
    "Search title, author, tags": "Buscar título, autor, etiquetas",
    "Search title, author, tags…": "Buscar título, autor, etiquetas…",
    "Search": "Buscar",
    "Filters": "Filtros",
    "Clear filters": "Limpar filtros",
    "Browse by genre:": "Explorar por gênero:",
    "year range is backwards: year_from is after year_to":
        "os anos estão invertidos: o ano inicial é depois do ano final",
    '<p>No matches with these filters. The filters above may be hiding works this shelf already knows — clear the filters to see everything here. Search only sees what this shelf already knows; new public-domain books arrive through <a href="/channel">New books</a>, so check there first, or <a href="/add">add a book you already have</a>. There is no living network of volunteers yet, so the opt-in <a href="/network">network</a> is not where a missing book comes from today.</p>':
        '<p>Nenhum resultado com esses filtros. Os filtros acima podem estar escondendo obras que esta prateleira já conhece — limpe os filtros para ver tudo o que está aqui. A busca só enxerga o que esta prateleira já conhece; livros novos de domínio público chegam por <a href="/channel">Livros novos</a>, então verifique lá primeiro, ou <a href="/add">adicione um livro que você já tem</a>. Como ainda não existe uma rede viva de voluntários, a <a href="/network">rede</a> opcional não é de onde um livro que falta vem hoje.</p>',
    '<p>The filters above may be hiding works this shelf already knows — clear the filters to see everything here. Search only sees what this shelf already knows; new public-domain books arrive through <a href="/channel">New books</a>, so check there first, or <a href="/add">add a book you already have</a>. There is no living network of volunteers yet, so the opt-in <a href="/network">network</a> is not where a missing book comes from today.</p>':
        '<p>Os filtros acima podem estar escondendo obras que esta prateleira já conhece — limpe os filtros para ver tudo o que está aqui. A busca só enxerga o que esta prateleira já conhece; livros novos de domínio público chegam por <a href="/channel">Livros novos</a>, então verifique lá primeiro, ou <a href="/add">adicione um livro que você já tem</a>. Como ainda não existe uma rede viva de voluntários, a <a href="/network">rede</a> opcional não é de onde um livro que falta vem hoje.</p>',
    '<p>Search only sees what this shelf already knows. New public-domain books arrive through <a href="/channel">New books</a>, so check there first, or <a href="/add">add a book you already have</a>. There is no living network of volunteers yet, so the opt-in <a href="/network">network</a> is not where a missing book comes from today.</p>':
        '<p>A busca só enxerga o que esta prateleira já conhece. Livros novos de domínio público chegam por <a href="/channel">Livros novos</a>, então verifique lá primeiro, ou <a href="/add">adicione um livro que você já tem</a>. Como ainda não existe uma rede viva de voluntários, a <a href="/network">rede</a> opcional não é de onde um livro que falta vem hoje.</p>',
    "inside held works": "dentro dos livros guardados aqui",
    "Narrow by ": "Filtrar por ",
    "language": "idioma",
    "format": "formato",
    "tag": "etiqueta",
    "author": "autor",
    "year from": "ano de",
    "to": "até",
    "only works held here": "só obras guardadas aqui",
    # Catalog lines and badges
    "on your shelf": "na sua prateleira",
    "held here": "guardado aqui",
    "catalog only — the copy is not here yet":
        "só no catálogo — a cópia ainda não está aqui",
    "you removed this book": "você removeu este livro",
    "you removed this article": "você removeu este artigo",
    "ships with the LIV — the copy here is incomplete":
        "vem com o LIV — a cópia aqui está incompleta",
    "ships with the LIV — not on your shelf yet":
        "vem com o LIV — ainda não está na sua prateleira",
    "in {0}": "em {0}",
    "unknown author": "autor desconhecido",
    "catalogued by ": "catalogado por ",
    # Reading progress statuses and display option labels
    "want to read": "quero ler",
    "reading": "lendo",
    "finished": "terminado",
    "Small": "Pequeno",
    "Default": "Padrão",
    "Large": "Grande",
    "Extra large": "Extragrande",
    "Serif": "Serifada",
    "Sans-serif": "Sem serifa",
    "Compact": "Compacto",
    "Relaxed": "Relaxado",
    "System": "Do sistema",
    "Light": "Claro",
    "Dark": "Escuro",
    "Narrow": "Estreita",
    "Wide": "Larga",
    "Left": "À esquerda",
    "Justified": "Justificado",
    'Your progress: {0}, {1}%': 'Seu progresso: {0}, {1}%',
    'Kept only on this machine; never synced.': 'Guardado só nesta máquina; nunca sincronizado.',
    'No progress saved yet. ': 'Nenhum progresso salvo ainda. ',
    'Status': 'Situação',
    'Percent': 'Porcentagem',
    'Bookmark': 'Marcador',
    'chapter 12, page 340…': 'capítulo 12, página 340…',
    'Save progress': 'Salvar progresso',
    'Continue reading': 'Continuar lendo',
    'Want to read': 'Quero ler',
    'Finished': 'Terminados',
    'Your reading': 'Sua leitura',
    'go to the first page of this section': 'ir para a primeira página desta seção',
    "Showing {0}–{1} of {2} works you want to read that are in this shelf's catalog, most recently marked first (page {3} of {4}); entries with no catalog record here are skipped.": 'Mostrando {0}–{1} de {2} obras que você quer ler e estão no catálogo desta prateleira, as marcadas mais recentemente primeiro (página {3} de {4}); registros sem ficha no catálogo daqui são pulados.',
    "Showing {0}–{1} of {2} finished works that are in this shelf's catalog, most recently finished first (page {3} of {4}); entries with no catalog record here are skipped.": 'Mostrando {0}–{1} de {2} obras terminadas que estão no catálogo desta prateleira, as terminadas mais recentemente primeiro (página {3} de {4}); registros sem ficha no catálogo daqui são pulados.',
    'The {0} most recent of {1} works you are reading. ': 'As {0} mais recentes de {1} obras que você está lendo. ',
    'See them all on your shelf': 'Veja todas na sua prateleira',
    'that status does not work: choose want to read, reading, or finished. Nothing was changed.': 'essa situação não funciona: escolha quero ler, lendo ou terminado. Nada foi mudado.',
    'the percent was left blank, so nothing was changed: your saved progress is still {0}%. Type a percent from 0 to 100 — 0 if you really want to start over — or mark the book finished.': 'a porcentagem ficou em branco, então nada foi mudado: o seu progresso salvo continua em {0}%. Digite uma porcentagem de 0 a 100 — 0 se você quer mesmo recomeçar — ou marque o livro como terminado.',
    'that percent does not work: type a number from 0 to 100, like 42, 42,5, or 42%. Nothing was changed.': 'essa porcentagem não funciona: digite um número de 0 a 100, como 42, 42,5 ou 42%. Nada foi mudado.',
    'your progress could not be saved this time. Nothing was changed; try again.': 'o seu progresso não pôde ser salvo desta vez. Nada foi mudado; tente de novo.',
    "that chapter is not in this book's index here, so nothing was changed. Open the book and pick a chapter from its own list.": 'esse capítulo não está no índice deste livro aqui, então nada foi mudado. Abra o livro e escolha um capítulo da lista dele.',
    'That page number does not work: {0}. Nothing was listed here; ': 'Esse número de página não funciona: {0}. Nada foi listado aqui; ',
    'go to the first page of Continue reading': 'ir para a primeira página de Continuar lendo',
    '{0}% read': '{0}% lido',
    "Showing {0}–{1} of {2} works you are reading that are in this shelf's catalog, most recently read first (page {3} of {4}); reading entries with no catalog record here are skipped.": 'Mostrando {0}–{1} de {2} obras que você está lendo e estão no catálogo desta prateleira, as lidas mais recentemente primeiro (página {3} de {4}); registros de leitura sem ficha no catálogo daqui são pulados.',
    'Previous page': 'Página anterior',
    'Next page': 'Próxima página',
    "The examples already carry this shelf's <code>--data</code> folder, so they stock the shelf you are looking at. ": 'Os exemplos já trazem a pasta <code>--data</code> desta prateleira, então eles abastecem a prateleira que você está vendo. ',
    'Run them with the same <code>--data</code> folder this reader was started with. ': 'Rode os comandos com a mesma pasta <code>--data</code> com que este leitor foi iniciado. ',
    '<p>This shelf is empty, and that is expected on a first run: CypherLibrary (LIV) has no central catalogue and no account to sign into, so nothing arrives until you bring works in one of these ways. ': '<p>Esta prateleira está vazia, e isso é esperado na primeira vez: a CypherLibrary (LIV) não tem catálogo central nem conta para entrar, então nada chega até você trazer obras de um destes jeitos. ',
    'so the shelf is no longer empty. ': 'para a prateleira deixar de estar vazia. ',
    '<p>Works arrive on this shelf only when you bring them in: CypherLibrary (LIV) has no central catalogue and no account to sign into, so nothing is added until you use one of these ways. ': '<p>As obras só chegam a esta prateleira quando você as traz: a CypherLibrary (LIV) não tem catálogo central nem conta para entrar, então nada é adicionado até você usar um destes jeitos. ',
    'so they join the works already here. ': 'para elas se juntarem às obras que já estão aqui. ',
    '<h2>Getting your first works</h2>': '<h2>Suas primeiras obras</h2>',
    '<p class="steps"><strong>Step 1 of 2 — stock your shelf.</strong> <strong>Step 2, whenever you want — connect to the network</strong> so works from other shelves appear here. Both are optional and reversible; nothing happens behind your back.</p>': '<p class="steps"><strong>Passo 1 de 2 — abasteça sua prateleira.</strong> <strong>Passo 2, quando você quiser — conecte-se à rede</strong> para obras de outras prateleiras aparecerem aqui. Os dois são opcionais e reversíveis; nada acontece sem você mandar.</p>',
    'LIV — Library': 'LIV — Biblioteca',
    '<p>This shelf is empty, and that is expected on a first run: CypherLibrary (LIV) has no central catalogue and no account to sign into, so nothing arrives until you bring works in one of these ways.</p>': '<p>Esta prateleira está vazia, e isso é esperado na primeira vez: a CypherLibrary (LIV) não tem catálogo central nem conta para entrar, então nada chega até você trazer obras de um destes jeitos.</p>',
    '<p>Works arrive on this shelf only when you bring them in: CypherLibrary (LIV) has no central catalogue and no account to sign into, so nothing is added until you use one of these ways.</p>': '<p>As obras só chegam a esta prateleira quando você as traz: a CypherLibrary (LIV) não tem catálogo central nem conta para entrar, então nada é adicionado até você usar um destes jeitos.</p>',
    '<p><strong>Start with the starter works that come with the LIV</strong> — complete public-domain classics in Portuguese, such as Machado de Assis, Eça de Queirós, and José de Alencar, plus a few short texts written for CypherLibrary and dedicated to the public domain (CC0). Each work states its rights and where its copy came from. Nothing is accessed on the network; one click and they are here, ready to read offline. It is a starter shelf: it grows with the books you bring and the shelves you connect to.</p>': '<p><strong>Comece pelas obras iniciais que já vêm com o LIV</strong> — clássicos completos de domínio público em português, como Machado de Assis, Eça de Queirós e José de Alencar, e mais alguns textos curtos escritos para a CypherLibrary e dedicados ao domínio público (CC0). Cada obra diz os direitos dela e de onde veio a cópia. Nada é acessado na rede; um clique e elas estão aqui, prontas para ler sem internet. É uma prateleira inicial: ela cresce com os livros que você traz e com as prateleiras a que você se conecta.</p>',
    '<p>The starter works are complete public-domain classics in Portuguese — authors such as Machado de Assis, Eça de Queirós, and José de Alencar — plus a few short texts written for CypherLibrary and dedicated to the public domain (CC0). Each work states its rights and where its copy came from. It is a starter shelf: it grows with the books you bring and the shelves you connect to.</p>': '<p>As obras iniciais são clássicos completos de domínio público em português — autores como Machado de Assis, Eça de Queirós e José de Alencar — e mais alguns textos curtos escritos para a CypherLibrary e dedicados ao domínio público (CC0). Cada obra diz os direitos dela e de onde veio a cópia. É uma prateleira inicial: ela cresce com os livros que você traz e com as prateleiras a que você se conecta.</p>',
    '<p><button class="primary" type="submit">Put the starter works on my shelf</button></p></form>': '<p><button class="primary" type="submit">Colocar as obras iniciais na prateleira</button></p></form>',
    '<p><strong>The starter works that come with LIV are not all on your shelf yet.</strong> One click puts the ones still missing here — nothing is downloaded, and anything you removed stays removed.</p>': '<p><strong>As obras iniciais que vêm com o LIV ainda não estão todas na sua prateleira.</strong> Um clique coloca aqui as que ainda faltam — nada é baixado, e o que você removeu continua removido.</p>',
    '<p><strong>The starter works are on your shelf now.</strong> Open one below and read — they are yours to keep, copy, and hand on.</p>': '<p><strong>As obras iniciais já estão na sua prateleira.</strong> Abra uma abaixo e leia — são suas para guardar, copiar e passar adiante.</p>',
    '<h2>For whoever runs a shelf from a terminal</h2><p>Nothing in this section is needed to use the LIV; it is here for operators. Run the commands in a terminal. ': '<h2>Para quem opera uma prateleira pelo terminal</h2><p>Nada nesta seção é necessário para usar o LIV; ela está aqui para quem opera. Rode os comandos num terminal. ',
    'If you run the single-file app, replace <code>cypherlibrary</code> with <code>python3 cypherlibrary.pyz</code>.</p><ul><li>Starter works (the button above does this):<br>': 'Se você usa o aplicativo de arquivo único, troque <code>cypherlibrary</code> por <code>python3 cypherlibrary.pyz</code>.</p><ul><li>Obras iniciais (o botão acima faz isso):<br>',
    '</li><li>Add a book file:<br>': '</li><li>Adicionar um arquivo de livro:<br>',
    '<br>For a PDF use <code>--use-pdf-metadata</code>; for a whole folder, ': '<br>Para um PDF, use <code>--use-pdf-metadata</code>; para uma pasta inteira, ',
    ' shows a plan first and signs nothing until you add <code>--apply</code>.</li><li>Sync from another shelf whose address someone gave you:<br>': ' mostra um plano primeiro e não assina nada até você acrescentar <code>--apply</code>.</li><li>Sincronizar de outra prateleira cujo endereço alguém te deu:<br>',
    '<br>Syncing is always your explicit action — opening this reader never contacts anyone.</li><li>Import a file someone handed you — a catalog bundle or a starter-commons package:<br>': '<br>Sincronizar é sempre uma ação explícita sua — abrir este leitor nunca contata ninguém.</li><li>Importar um arquivo que alguém te entregou — um pacote de catálogo ou um pacote de obras comuns iniciais:<br>',
    '<br>Importing dials nobody; a later sync fetches the works themselves.</li></ul>': '<br>Importar não acessa ninguém; uma sincronização depois busca as obras em si.</li></ul>',
    'Run the commands in a terminal. ': 'Rode os comandos num terminal. ',
    'If you run the single-file app, replace <code>cypherlibrary</code> with <code>python3 cypherlibrary.pyz</code>. Then reload this page.</p><ol><li><strong>Start with the bundled starter works</strong> — the easiest first step, one command and nothing is dialed:<br>': 'Se você usa o aplicativo de arquivo único, troque <code>cypherlibrary</code> por <code>python3 cypherlibrary.pyz</code>. Depois recarregue esta página.</p><ol><li><strong>Comece pelas obras iniciais que já vêm junto</strong> — o primeiro passo mais fácil, um comando e nada é acessado:<br>',
    ' shows a plan first and signs nothing until you add <code>--apply</code>.</li><li><strong>Write your own text</strong> with the <a href="/write">Write</a> button at the top of this page — it is published onto your shelf as a work like any book, signed and ready to replicate.</li><li><strong>Sync from another shelf</strong> whose address someone gave you:<br>': ' mostra um plano primeiro e não assina nada até você acrescentar <code>--apply</code>.</li><li><strong>Escreva seu próprio texto</strong> com o botão <a href="/write">Escrever</a> no topo desta página — ele é publicado na sua prateleira como uma obra, igual a um livro, assinado e pronto para replicar.</li><li><strong>Sincronize de outra prateleira</strong> cujo endereço alguém te deu:<br>',
    '<br>Syncing is always your explicit action — opening this reader never contacts anyone.</li><li><strong>Import a file someone handed you</strong> — a catalog bundle or a starter-commons package:<br>': '<br>Sincronizar é sempre uma ação explícita sua — abrir este leitor nunca contata ninguém.</li><li><strong>Importe um arquivo que alguém te entregou</strong> — um pacote de catálogo ou um pacote de obras comuns iniciais:<br>',
    ' or ': ' ou ',
    '<br>Importing dials nobody; a later sync fetches the works themselves.</li></ol><p>Works marked <em>catalog only</em> are known to this shelf but their bytes are not here yet; works marked <em>on your shelf</em> read offline, with no network at all. More detail on the <a href="/help">help page</a>.</p>': '<br>Importar não acessa ninguém; uma sincronização depois busca as obras em si.</li></ol><p>Obras marcadas <em>só no catálogo</em> são conhecidas por esta prateleira, mas os arquivos delas ainda não estão aqui; obras marcadas <em>na sua prateleira</em> leem offline, sem rede nenhuma. Mais detalhes na <a href="/help">página de ajuda</a>.</p>',
    ' audits this shelf read-only and names any problem with a suggested next step; ': ' audita esta prateleira só para leitura e aponta qualquer problema com um próximo passo sugerido; ',
    ' copies the shelf into one archive first. Neither dials anyone.</p>': ' copia a prateleira inteira para um arquivo primeiro. Nenhum dos dois acessa ninguém.</p>',
    '<h1>Display</h1>': '<h1>Aparência</h1>',
    "<p>Choose the interface language, text size, typeface, line spacing, theme, reading width, text alignment, and paragraph spacing for this shelf's reader. The choice is kept only on this machine and is never synced or shared; it belongs to the shelf, not to a person, because there are no accounts.</p>": '<p>Escolha o idioma da interface, o tamanho do texto, a fonte, o espaçamento entre linhas, o tema, a largura de leitura, o alinhamento do texto e o espaçamento entre parágrafos do leitor desta prateleira. A escolha fica só nesta máquina e nunca é sincronizada nem compartilhada; ela pertence à prateleira, não a uma pessoa, porque não há contas.</p>',
    '<label>Interface language <select name="language">': '<label>Idioma da interface <select name="language">',
    '</select></label> <label>Text size <select name="text_size">': '</select></label> <label>Tamanho do texto <select name="text_size">',
    '</select></label> <label>Typeface <select name="typeface">': '</select></label> <label>Fonte <select name="typeface">',
    '</select></label> <label>Line spacing <select name="line_spacing">': '</select></label> <label>Espaçamento entre linhas <select name="line_spacing">',
    '</select></label> <label>Theme <select name="theme">': '</select></label> <label>Tema <select name="theme">',
    '</select></label> <label>Reading width <select name="width">': '</select></label> <label>Largura de leitura <select name="width">',
    '</select></label> <label>Text alignment <select name="alignment">': '</select></label> <label>Alinhamento do texto <select name="alignment">',
    '</select></label> <label>Paragraph spacing <select name="paragraph_spacing">': '</select></label> <label>Espaçamento entre parágrafos <select name="paragraph_spacing">',
    '</select></label> <button type="submit">Save display settings</button></form>': '</select></label> <button type="submit">Salvar aparência</button></form>',
    '<h2>Start over</h2>': '<h2>Começar de novo</h2>',
    '<p>Chosen a combination that is hard to read? Resetting only puts these display choices on this shelf back to their defaults; it does not change your books, your reading progress, or the interface language.</p>': '<p>Escolheu uma combinação difícil de ler? Voltar ao padrão só desfaz essas escolhas de aparência nesta prateleira; não muda seus livros, seu progresso de leitura nem o idioma da interface.</p>',
    '<button type="submit">Reset to defaults</button></form>': '<button type="submit">Voltar ao padrão</button></form>',
    '<p class="sample">The quick brown fox jumps over the lazy dog and keeps running across the wide open field while the morning light spreads slowly over the quiet hills — a sample at the current size, typeface, line spacing, theme, width, alignment, and paragraph spacing, so saving and reloading shows the change here first.</p>': '<p class="sample">A raposa marrom rápida salta sobre o cachorro preguiçoso e continua correndo pelo campo aberto enquanto a luz da manhã se espalha devagar sobre as colinas quietas — uma amostra no tamanho, fonte, espaçamento entre linhas, tema, largura, alinhamento e espaçamento entre parágrafos atuais, para salvar e recarregar mostrar a mudança aqui primeiro.</p>',
    '<p class="sample">This second sample paragraph sits below the first, so the gap between paragraphs — compact, default, or relaxed — shows here too.</p>': '<p class="sample">Este segundo parágrafo de amostra fica abaixo do primeiro, para o espaço entre parágrafos — compacto, padrão ou relaxado — aparecer aqui também.</p>',
    '<p class="meta">These settings style the reader\'s pages and the text extracted from books. Your alignment, line spacing, paragraph spacing, and reading width win over the ones a book states for its running text, even when the book states them on every paragraph; what the book sets apart stays the book\'s — centered or right-aligned passages, verse and other preserved line breaks, a fresh page\'s gap, a quotation\'s inset, emphasis, and stated colors. Your browser\'s zoom still works on top. Alignment and paragraph spacing apply to the reading text, not the pages around it, and plain-text works stay left-aligned with their own spacing. Paragraph spacing is three fixed steps; the default is the paragraph gap this reader always had. A large or extra-large size also prints larger, and the line spacing, alignment, and paragraph spacing you choose apply when printing too; the theme and reading width do not — printing stays black on white at the paper\'s own width. On a phone every width is the screen.</p>': '<p class="meta">Estas escolhas estilizam as páginas do leitor e o texto extraído dos livros. O alinhamento, o espaçamento entre linhas, o espaçamento entre parágrafos e a largura de leitura que você escolher vencem os que um livro declara para o texto corrido dele, mesmo quando o livro os declara em cada parágrafo; o que o livro destaca continua sendo do livro — trechos centrados ou à direita, versos e outras quebras de linha preservadas, o espaço de uma página nova, o recuo de uma citação, as ênfases e as cores declaradas. O zoom do seu navegador continua funcionando por cima. Alinhamento e espaçamento entre parágrafos valem para o texto de leitura, não para as páginas ao redor, e obras em texto puro continuam alinhadas à esquerda, com o próprio espaçamento. O espaçamento entre parágrafos tem três degraus fixos; o padrão é o espaço entre parágrafos que este leitor sempre teve. Um tamanho grande ou extragrande também imprime maior, e o espaçamento entre linhas, o alinhamento e o espaçamento entre parágrafos que você escolher valem na impressão também; o tema e a largura de leitura não — a impressão continua preto no branco, na largura do próprio papel. Num celular, toda largura é a tela.</p>',
    'That did not work:': 'Não deu certo:',
    'could not reach the catalog; nothing was downloaded — check the connection and try again': 'não deu para alcançar o catálogo; nada foi baixado — confira a conexão e tente de novo',
    'Your text is still below, untouched.': 'Seu texto continua abaixo, intocado.',
    '<h1>Add a book</h1>': '<h1>Adicionar um livro</h1>',
    '<h1>Write</h1>': '<h1>Escrever</h1>',
    'Title': 'Título',
    'Title (blank: read it from the EPUB/PDF)': 'Título (em branco: ler do EPUB/PDF)',
    'Author (blank: read it from the EPUB/PDF)': 'Autor (em branco: ler do EPUB/PDF)',
    'Year': 'Ano',
    'Language (pt, en, es, fr…)': 'Idioma (pt, en, es, fr…)',
    'License / rights': 'Licença / direitos',
    'License / rights (required — your signed claim)': 'Licença / direitos (obrigatório — a sua declaração assinada)',
    '<p><label>License / rights<br>': '<p><label>Licença / direitos<br>',
    '…or state your own license / rights': '…ou declare sua própria licença / direitos',
    'Tags, comma-separated': 'Etiquetas, separadas por vírgula',
    'New edition of (work ID, optional)': 'Nova edição de (ID da obra, opcional)',
    '<p><label>Book file (EPUB, PDF, TXT, MD — any file)<br>': '<p><label>Arquivo do livro (EPUB, PDF, TXT, MD — qualquer arquivo)<br>',
    '<p>Pick a book file from this machine and it goes onto your shelf: stored by its content hash, catalogued with a record signed by your curator key, readable here and ready for other shelves to replicate. Nothing is uploaded to a server — there is none; the file moves from your browser to this shelf on this machine.</p>': '<p>Escolha um arquivo de livro desta máquina e ele vai para a sua prateleira: guardado pela impressão digital do conteúdo, catalogado com uma ficha assinada pela sua chave de curador, legível aqui e pronto para outras prateleiras replicarem. Nada é enviado para um servidor — não há servidor; o arquivo vai do seu navegador para esta prateleira, nesta máquina.</p>',
    '<p class="rights-note"><strong>Your own text is yours to publish.</strong> Write what is yours and state your license below; a third party\'s work belongs here only if it is in the public domain — bring that file through <a href="/add">Add a book</a> instead.</p>': '<p class="rights-note"><strong>O seu texto é seu para publicar.</strong> Escreva o que é seu e declare a sua licença abaixo; obra de terceiro só entra aqui se for de domínio público — esse arquivo você traz por <a href="/add">Adicionar um livro</a>.</p>',
    '<p><button type="submit">Add to my shelf</button></p></form>': '<p><button type="submit">Adicionar à minha prateleira</button></p></form>',
    'Up to {0} MiB per book here; a bigger work can still enter with the ': 'Até {0} MiB por livro aqui; uma obra maior ainda pode entrar com o comando ',
    '<p>Write a text and publish it onto your shelf. It becomes a work like any book here: stored by its content hash, catalogued with a record signed by your curator key, searchable, readable, and ready for other shelves to replicate. This publishes a work into the library — there is no feed, no subscription, and no server it is posted to.</p>': '<p>Escreva um texto e publique na sua prateleira. Ele vira uma obra como qualquer livro aqui: guardado pela impressão digital do conteúdo, catalogado com uma ficha assinada pela sua chave de curador, buscável, legível e pronto para outras prateleiras replicarem. Isso publica uma obra na biblioteca — não há feed, nem assinatura, nem servidor para onde postar.</p>',
    '<p>Published works cannot be edited in place: changing the text makes a new work with a new hash, linked as a new edition of the old one, so every copy anyone already keeps stays exactly what it was.</p>': '<p>Obras publicadas não podem ser editadas no lugar: mudar o texto cria uma obra nova, com uma impressão digital nova, ligada como nova edição da antiga, então cada cópia que alguém já guarda continua exatamente como era.</p>',
    'Your text (plain text or Markdown, up to {0} characters)': 'Seu texto (texto puro ou Markdown, até {0} caracteres)',
    '<p><button type="submit">Publish on my shelf</button></p></form>': '<p><button type="submit">Publicar na minha prateleira</button></p></form>',
    'Publish on my shelf': 'Publicar na minha prateleira',
    '<p class="meta">Pressing Enter in a field keeps a draft — it never publishes. Publishing happens only on the Publish button, and a published work cannot be edited or erased.</p>': '<p class="meta">Apertar Enter num campo guarda um rascunho — nunca publica. Publicar acontece só no botão Publicar, e uma obra publicada não se edita nem se apaga.</p>',
    'Keep a draft on this machine': 'Guardar rascunho nesta máquina',
    'Discard draft': 'Descartar rascunho',
    '<h1>Discard this draft?</h1>': '<h1>Descartar este rascunho?</h1>',
    '<p>This draft is only on this machine and was never published. Discarding it cannot be undone — there is no other copy.</p>': '<p>Este rascunho está só nesta máquina e nunca foi publicado. Descartar não tem volta — não existe outra cópia.</p>',
    'Yes, discard the draft': 'Sim, descartar o rascunho',
    'Keep writing': 'Continuar escrevendo',
    'Draft kept on this machine on {0} — not published yet.': 'Rascunho guardado nesta máquina em {0} — ainda não publicado.',
    '<p><strong>A draft file on this machine could not be read, so this page starts empty.</strong> Your shelf and its books are untouched; keeping a new draft replaces the damaged file.</p>': '<p><strong>Um arquivo de rascunho nesta máquina não pôde ser lido, então esta página começa vazia.</strong> A sua prateleira e os livros dela estão intactos; guardar um rascunho novo substitui o arquivo danificado.</p>',
    'write something first — there is nothing to keep yet': 'escreva algo primeiro — ainda não há nada para guardar',
    'that text is {0} characters; a draft takes up to {1} — nothing was kept': 'esse texto tem {0} caracteres; um rascunho aceita até {1} — nada foi guardado',
    'this machine already keeps {0} drafts — publish or discard one first; nothing was kept': 'esta máquina já guarda {0} rascunhos — publique ou descarte um primeiro; nada foi guardado',
    'one of the short fields is too long — nothing was kept; shorten it and keep the draft again': 'um dos campos curtos está longo demais — nada foi guardado; encurte ele e guarde o rascunho de novo',
    'that edition link is not a work ID; clear it, or paste the work ID from the earlier edition\'s page, and keep the draft again': 'esse vínculo de edição não é um ID de obra; apague ele, ou cole o ID da obra da página da edição anterior, e guarde o rascunho de novo',
    'LIV could not keep the draft on this machine — copy your text somewhere safe and try again': 'o LIV não conseguiu guardar o rascunho nesta máquina — copie o seu texto para um lugar seguro e tente de novo',
    'Your drafts on this machine': 'Seus rascunhos nesta máquina',
    'Untitled draft': 'Rascunho sem título',
    ' (new edition)': ' (nova edição)',
    'Start another text': 'Começar outro texto',
    'Keep as a new draft': 'Guardar como rascunho novo',
    'Preview (also keeps the draft)': 'Pré-visualizar (também guarda o rascunho)',
    '<h2>Preview — this is how it will read</h2>': '<h2>Pré-visualização — é assim que ficará na leitura</h2>',
    '<p class="meta">Kept as a draft on this machine just now; nothing is published yet. Your words are still in the form below, to change or publish.</p>': '<p class="meta">Guardado como rascunho nesta máquina agora mesmo; nada foi publicado ainda. As suas palavras continuam no formulário abaixo, para você mudar ou publicar.</p>',
    '<details><summary>Formatting, if you want it</summary><p class="meta">Plain words are fine. If you want formatting, these are enough: <code>**bold**</code>, <code>*italic*</code>, <code>## A heading</code> on its own line, <code>&gt; a quotation</code>, <code>- a list item</code>, and a blank line between paragraphs. Preview shows exactly how it will read before you publish.</p></details>': '<details><summary>Formatação, se você quiser</summary><p class="meta">Texto puro está ótimo. Se você quiser formatação, isto basta: <code>**negrito**</code>, <code>*itálico*</code>, <code>## Um título</code> numa linha só dele, <code>&gt; uma citação</code>, <code>- um item de lista</code>, e uma linha em branco entre os parágrafos. A pré-visualização mostra exatamente como ficará na leitura, antes de você publicar.</p></details>',
    '<p class="meta">Drafts stay only on this machine — never published, signed, or shared — and publishing clears only the draft you published; there is no autosave while you type: this page runs no script, so words typed since your last Keep or Preview are not on disk yet. Keep or preview whenever you pause.</p>': '<p class="meta">Os rascunhos ficam só nesta máquina — nunca publicados, assinados nem compartilhados — e publicar apaga só o rascunho que você publicou; não há salvamento automático enquanto você digita: esta página não roda script nenhum, então as palavras digitadas depois do seu último Guardar ou Pré-visualizar ainda não estão no disco. Guarde ou pré-visualize sempre que você pausar.</p>',
    '<p>LIV refused this form because it is not one this shelf handed out just now — the page may be old (LIV was closed and reopened since). Nothing was changed, published, or kept. What you had typed is below, whole: copy it, open Write again, and paste it there.</p>': '<p>O LIV recusou este formulário porque ele não é um que esta prateleira entregou agora — a página pode ser velha (o LIV foi fechado e reaberto desde então). Nada foi mudado, publicado nem guardado. O que você tinha digitado está abaixo, inteiro: copie, abra Escrever de novo e cole lá.</p>',
    'Your text, whole': 'Seu texto, inteiro',
    '<h2>No books yet — but this shelf is not empty</h2>': '<h2>Ainda sem livros — mas esta prateleira não está vazia</h2>',
    '<p>What is already here:</p>': '<p>O que já está aqui:</p>',
    '{0} [[0:draft|drafts]] kept on this machine': '{0} [[0:rascunho guardado|rascunhos guardados]] nesta máquina',
    '<p>If you want books too, the starter classics that come with LIV are one click away — complete public-domain works in Portuguese, ready to read offline. Nothing is accessed on the network, and your writing stays exactly as it is.</p>': '<p>Se você quiser livros também, os clássicos iniciais que vêm com o LIV estão a um clique — obras completas de domínio público em português, prontas para ler sem internet. Nada é acessado na rede, e a sua escrita fica exatamente como está.</p>',
    'that file is empty': 'esse arquivo está vazio',
    'that file is larger than {0} MiB; add it with the command line on this machine instead': 'esse arquivo é maior que {0} MiB; adicione ele pela linha de comando nesta máquina',
    'give the work a title — this file does not state one the reader can read': 'dê um título à obra — este arquivo não declara um que o leitor consiga ler',
    'that file is named like an EPUB, but it is not an EPUB LIV can open — nothing was added. Check that you picked the right file; if it is a photo or another kind of file, add it under its real name instead': 'esse arquivo tem nome de EPUB, mas não é um EPUB que o LIV consiga abrir — nada foi adicionado. Confira se você escolheu o arquivo certo; se for uma foto ou outro tipo de arquivo, adicione ele com o nome de verdade',
    'that file is named like a PDF, but it is not a PDF LIV can open — nothing was added. Check that you picked the right file; if it is a photo or another kind of file, add it under its real name instead': 'esse arquivo tem nome de PDF, mas não é um PDF que o LIV consiga abrir — nada foi adicionado. Confira se você escolheu o arquivo certo; se for uma foto ou outro tipo de arquivo, adicione ele com o nome de verdade',
    'that file is named {0}, but inside it is not plain text — it looks like another kind of file with its name changed, and nothing was added. Check that you picked the right file; if it is a photo, a document, or another kind of file, add it under its real name instead': 'esse arquivo tem nome de {0}, mas por dentro não é texto — parece um arquivo de outro tipo com o nome trocado, e nada foi adicionado. Confira se você escolheu o arquivo certo; se for uma foto, um documento ou outro tipo de arquivo, adicione ele com o nome de verdade',
    'give your text a title': 'dê um título ao seu texto',
    "LIV could not bring the earlier edition's text into this form (it is not held here as plain text within the form's size), so the text box starts empty. The kind, author, and license above are the earlier edition's; the earlier edition itself stays exactly as it was.": 'O LIV não conseguiu trazer o texto da edição anterior para este formulário (ele não está nesta prateleira como texto simples dentro do tamanho do formulário), então a caixa de texto começa vazia. O tipo, o autor e a licença acima são os da edição anterior; a edição anterior em si fica exatamente como estava.',
    'write something first — the text is empty': 'escreva algo primeiro — o texto está vazio',
    "that edition link names no work this shelf knows; clear it, or paste the work ID from the earlier edition's page": 'esse vínculo de edição não nomeia nenhuma obra que esta prateleira conhece; apague ele, ou cole o ID da obra da página da edição anterior',
    'choose a license from the list, or state your own': 'escolha uma licença da lista, ou declare a sua própria',
    'that text is identical to the edition it would replace — change something, or publish it without the edition link': 'esse texto é idêntico à edição que ele substituiria — mude algo, ou publique sem o vínculo de edição',
    'the rating must be 1 to 5 stars': 'a nota precisa ser de 1 a 5 estrelas',
    'a newer progress was saved after this page was opened ({0}%), so this older form changed nothing. Your saved progress is still {0}% — reopen the book and save again from the fresh page if you really want to go back.': 'um progresso mais novo foi salvo depois que esta página foi aberta ({0}%), então este formulário antigo não mudou nada. Seu progresso salvo continua {0}% — reabra o livro e salve de novo na página atualizada se você quer mesmo voltar.',
    'you already posted exactly this note about this work, so a second copy was not signed. Change a word if you really mean to post it again.': 'você já publicou exatamente esta nota sobre esta obra, então uma segunda cópia não foi assinada. Mude uma palavra se você quer mesmo publicar de novo.',
    'Follow': 'Seguir',
    'Unfollow': 'Deixar de seguir',
    'curator you follow': 'curador que você segue',
    'Curators you follow': 'Curadores que você segue',
    '<h1>Curators you follow</h1>': '<h1>Curadores que você segue</h1>',
    '<p class="meta">Following is your choice on this shelf only — it is never published, signed, or shared. Notes and collections from curators you follow are shown first on each work and replicate preferentially within the same budgets as everyone else.</p>': '<p class="meta">Seguir é uma escolha sua só nesta prateleira — nunca é publicado, assinado nem compartilhado. Notas e coleções dos curadores que você segue aparecem primeiro em cada obra e replicam preferencialmente, dentro dos mesmos limites de todo mundo.</p>',
    "<p>You do not follow any curator yet. Open a curator's page — from a work's catalog line or a note's byline — and choose Follow.</p>": '<p>Você ainda não segue nenhum curador. Abra a página de um curador — pela linha do catálogo de uma obra ou pela assinatura de uma nota — e escolha Seguir.</p>',
    '<h2>Following</h2>': '<h2>Seguindo</h2>',
    '<h2>Recent notes from curators you follow</h2>': '<h2>Notas recentes dos curadores que você segue</h2>',
    '<p class="meta">No signed notes from them on this shelf yet.</p>': '<p class="meta">Ainda não há notas assinadas deles nesta prateleira.</p>',
    '<h2>Collections from curators you follow</h2>': '<h2>Coleções dos curadores que você segue</h2>',
    '<p class="meta">No current collections from them on this shelf yet.</p>': '<p class="meta">Ainda não há coleções atuais deles nesta prateleira.</p>',
    'undated': 'sem data',
    'Review': 'Resenha',
    'Comment': 'Comentário',
    '(claimed date, signed note) · on ': '(data declarada, nota assinada) · em ',
    '(claimed date, signed note)': '(data declarada, nota assinada)',
    'by': 'por',
    '<h2>Notes from readers</h2>': '<h2>Notas dos leitores</h2>',
    'That note did not post:': 'Essa nota não foi publicada:',
    '<p class="meta">No signed notes about this work on this shelf yet. Yours can be the first.</p>': '<p class="meta">Ainda não há notas assinadas sobre esta obra nesta prateleira. A sua pode ser a primeira.</p>',
    '<option value="">no rating</option>': '<option value="">sem nota</option>',
    '<h3>Write a note</h3>': '<h3>Escrever uma nota</h3>',
    '<p class="meta">Signed with this shelf\'s curator key and replicated to other shelves like the catalog. There is no central moderation: each reader follows and blocks curators for themselves.</p>': '<p class="meta">Assinada com a chave de curador desta prateleira e replicada para outras prateleiras como o catálogo. Não há moderação central: cada leitor segue e bloqueia curadores por si mesmo.</p>',
    'Kind': 'Tipo',
    'Rating': 'Nota',
    '<p><label>Your note<br>': '<p><label>Sua nota<br>',
    '<p><button type="submit">Sign and post note</button></p></form>': '<p><button type="submit">Assinar e publicar a nota</button></p></form>',
    'Your shelf': 'Sua prateleira',
    '<h1>Your shelf</h1>': '<h1>Sua prateleira</h1>',
    '<h1>Search</h1>': '<h1>Buscar</h1>',
    '<h2>Catalog</h2>': '<h2>Catálogo</h2>',
    'That page number does not work: {0}. Nothing was listed; ': 'Esse número de página não funciona: {0}. Nada foi listado; ',
    'go to the first page of the catalog': 'ir para a primeira página do catálogo',
    "Showing {0}–{1} of {2} works in this shelf's catalog, by title (page {3} of {4}).": 'Mostrando {0}–{1} de {2} obras no catálogo desta prateleira, por título (página {3} de {4}).',
    "Showing {0}–{1} of {2} works in this shelf's catalog, grouped by shelf, then by author and title (page {3} of {4}).": 'Mostrando {0}–{1} de {2} obras no catálogo desta prateleira, agrupadas por prateleira, depois por autor e título (página {3} de {4}).',
    "Showing {0}–{1} of {2} works in this shelf's catalog, most relevant first (page {3} of {4}).": 'Mostrando {0}–{1} de {2} obras no catálogo desta prateleira, as mais relevantes primeiro (página {3} de {4}).',
    "Showing {0}–{1} of {2} works in this shelf's catalog, most recent first (page {3} of {4}).": 'Mostrando {0}–{1} de {2} obras no catálogo desta prateleira, as mais recentes primeiro (página {3} de {4}).',
    '<p class="meta">In each group, books are alphabetical by author, then by title.</p>': '<p class="meta">Em cada grupo, os livros estão em ordem alfabética por autor, depois por título.</p>',
    '<p class="meta">Alphabetical by title.</p>': '<p class="meta">Em ordem alfabética por título.</p>',
    '<p class="meta">Most relevant first.</p>': '<p class="meta">As mais relevantes primeiro.</p>',
    '<p class="meta">Most recent first.</p>': '<p class="meta">As mais recentes primeiro.</p>',
    '{0} catalog [[0:record|records]], {1} [[1:work|works]] held here, {2} [[2:collection|collections]]. Search runs locally; nothing leaves this machine.': '{0} [[0:ficha|fichas]] no catálogo, {1} [[1:obra guardada|obras guardadas]] aqui, {2} [[2:coleção|coleções]]. A busca roda localmente; nada sai desta máquina.',
    'That search does not work: {0}. Nothing was searched; fix it and try again.': 'Essa busca não funciona: {0}. Nada foi buscado; corrija e tente de novo.',
    'Showing {0}–{1} of {2} held [[2:work|works]] that [[2:matches|match]] inside [[2:its|their]] text (page {3} of {4})': 'Mostrando {0}–{1} de {2} [[2:obra guardada|obras guardadas]] aqui que [[2:combina|combinam]] dentro do texto (página {3} de {4})',
    '{0} held [[0:work|works]] [[0:matches|match]] inside [[0:its|their]] text': '{0} [[0:obra guardada|obras guardadas]] aqui [[0:combina|combinam]] dentro do texto',
    '{0} held [[0:work|works]] searched': '{0} [[0:obra guardada|obras guardadas]] aqui [[0:buscada|buscadas]]',
    ', {0} skipped (unparseable as claimed, oversized, or unverifiable)': ', {0} [[0:pulada|puladas]] ([[0:ilegível como declarada|ilegíveis como declaradas]], [[0:grande|grandes]] demais ou não [[0:verificável|verificáveis]])',
    '; the scan stopped at its cap, so not every held work was searched': '; a varredura parou no limite, então nem toda obra guardada aqui foi buscada',
    '. Catalog-only works are never fetched to search them.</p>': '. Obras só no catálogo nunca são buscadas em outra prateleira para a pesquisa.</p>',
    '{0} matching [[0:word|words]]': '{0} [[0:palavra|palavras]] combinando',
    '{0} [[0:occurrence|occurrences]]': '{0} [[0:ocorrência|ocorrências]]',
    'the exact phrase appears {0} [[0:time|times]]': 'a frase exata aparece {0} [[0:vez|vezes]]',
    'all the words appear close together in this passage': 'todas as palavras aparecem próximas neste trecho',
    'the words never appear together in one passage': 'as palavras não aparecem juntas num mesmo trecho',
    'Order by:': 'Ordenar por:',
    '<p class="meta">By the year the record states, oldest first; books stating no year come last.</p>': '<p class="meta">Pelo ano que a ficha declara, os mais antigos primeiro; livros sem ano declarado vêm por último.</p>',
    "Showing {0}–{1} of {2} works in this shelf's catalog, by stated year (page {3} of {4}).": 'Mostrando {0}–{1} de {2} obras no catálogo desta prateleira, pelo ano declarado (página {3} de {4}).',
    '<p>Type a word to search — a title, an author, or, inside the books, words you remember from the text.</p>': '<p>Digite uma palavra para buscar — um título, um autor ou, dentro dos livros, palavras que você lembra do texto.</p>',
    'LIV cannot open it here and never runs it; downloading it here brings a plain .bin attachment, never a file that opens by itself. That format is what whoever catalogued it declared, and a declaration can be wrong — this is not a guarantee about what the file really is.': 'O LIV não consegue abrir ele aqui e nunca executa; baixar ele aqui traz um anexo .bin simples, nunca um arquivo que se abre sozinho. Esse formato é o que quem catalogou declarou, e uma declaração pode estar errada — isto não é uma garantia sobre o que o arquivo realmente é.',
    'Quotes find the exact phrase, like “olhos de ressaca”; without quotes, every word must appear as a whole word.': 'Com aspas, você encontra a frase exata, como “olhos de ressaca”; sem aspas, cada palavra precisa aparecer inteira.',
    'and {0} more': 'e mais {0}',
    'Very long books share the search limit, so one giant book never blinds the rest. Searched only in part: {0}.': 'Livros muito longos dividem o limite da busca, para um livro gigante nunca cegar o resto. Buscado só em parte: {0}.',
    'Not searched this time, past the limit of books per search: {0}.': 'Não buscado desta vez, além do limite de livros por busca: {0}.',
    '{0} [[0:passage|passages]] from your search highlighted in this part.': '{0} [[0:trecho|trechos]] da sua busca [[0:destacado|destacados]] nesta parte.',
    'There are further passages in this part beyond these.': 'Há mais trechos nesta parte além destes.',
    'Go to passage:': 'Ir ao trecho:',
    'Search in this book': 'Buscar neste livro',
    'a word, or “an exact phrase” in quotes': 'uma palavra, ou “uma frase exata” entre aspas',
    'This book is longer than one search examines, so this covers only its first part.': 'Este livro é mais longo do que uma busca examina, então isto cobre só a primeira parte dele.',
    'The words of “{0}” never appear close together in this book.': 'As palavras de “{0}” nunca aparecem perto umas das outras neste livro.',
    "“{0}” does not appear in this book's own text.": '“{0}” não aparece no texto deste livro.',
    'You searched for “{0}”.': 'Você buscou “{0}”.',
    "Accents, capitals, and old spelling do not matter — teoria finds theoria, janela finds janella — and the passage shows the edition's own words. Some old forms still slip through (throno, jornaes, machina), so try the edition's spelling if a word should be here.": 'Acento, maiúscula e grafia antiga não importam — teoria acha theoria, janela acha janella — e o trecho mostra as palavras da edição. Algumas formas antigas ainda escapam (throno, jornaes, machina), então tente a grafia da edição se uma palavra deveria estar aqui.',
    'That is more than the list carries: these are the first {0}, in book order. Add a rarer word to reach the rest.': 'Isso é mais do que a lista carrega: estas são as primeiras {0}, na ordem do livro. Acrescente uma palavra mais rara para alcançar o resto.',
    '{0} [[0:place|places]] in this book where all the words appear close together.': '{0} [[0:lugar|lugares]] neste livro onde todas as palavras aparecem perto umas das outras.',
    '{0} [[0:occurrence|occurrences]] in this book.': '{0} [[0:ocorrência|ocorrências]] neste livro.',
    "“{0}” does not appear in what LIV can show of this book.": '“{0}” não aparece no que o LIV consegue mostrar deste livro.',
    'The words of “{0}” never appear close together in what LIV can show of this book.': 'As palavras de “{0}” nunca aparecem perto umas das outras no que o LIV consegue mostrar deste livro.',
    '{0} [[0:occurrence|occurrences]] in the text LIV can show of this book.': '{0} [[0:ocorrência|ocorrências]] no texto que o LIV consegue mostrar deste livro.',
    '{0} [[0:place|places]] in the text LIV can show of this book where all the words appear close together.': '{0} [[0:lugar|lugares]] no texto que o LIV consegue mostrar deste livro onde todas as palavras aparecem perto umas das outras.',
    'All of them in the text shown, in book order — chapter and words': 'Todas as do texto mostrado, na ordem do livro — capítulo e palavras',
    'Chapter {0}': 'Capítulo {0}',
    '{0}% of the text shown': '{0}% do texto mostrado',
    'The search did not read this book whole here; what stayed out of the search: {0}. This speaks only of the text LIV can show, not of the whole book.': 'A busca não leu este livro inteiro aqui; o que ficou fora da busca: {0}. Isto vale só para o texto que o LIV consegue mostrar, não para o livro inteiro.',
    'Download the verified copy to search the full book.': 'Baixe a cópia verificada para procurar no livro completo.',
    '{0} [[0:skipped chapter|skipped chapters]]': '{0} [[0:capítulo pulado|capítulos pulados]]',
    '{0} [[0:page|pages]] that could not be read whole': '{0} [[0:página|páginas]] que não [[0:pôde|puderam]] ser [[0:lida|lidas]] [[0:inteira|inteiras]]',
    'a part cut off at the limit of what is read here': 'uma parte cortada no limite do que é lido aqui',
    'a part this showing notes as not read here': 'uma parte que esta leitura anota como não lida aqui',
    '{0} [[0:place|places]] that could not be read, shown as �': '{0} [[0:lugar|lugares]] que não [[0:pôde|puderam]] ser [[0:lido|lidos]], [[0:mostrado|mostrados]] como �',
    'This book could not be read here, so the search examined no text of it — a word may be in the book and not answer. Download the verified copy to open it in a local reader app.': 'Este livro não pôde ser lido aqui, então a busca não examinou texto nenhum dele — uma palavra pode estar no livro e não responder. Baixe a cópia verificada para abrir num aplicativo leitor local.',
    '{0} held [[0:work|works]] searched whole, {1} only in part': '{0} [[0:obra guardada|obras guardadas]] aqui [[0:buscada|buscadas]] [[0:inteira|inteiras]], {1} só em parte',
    'In part here — a skipped chapter, a cut, or pages that could not be read stayed out, so a word may be in the book and not answer: {0}.': 'Em parte aqui — um capítulo pulado, um corte ou páginas que não puderam ser lidas ficaram fora, então uma palavra pode estar no livro e não responder: {0}.',
    '<p>No matches in the text searched. A work named above that was not searched inside, or was searched only in part, may still carry the word in what stayed out.</p>': '<p>Nenhum resultado no texto buscado. Uma obra nomeada acima que não foi buscada por dentro, ou foi buscada só em parte, ainda pode ter a palavra no que ficou fora.</p>',
    'Kept here, but not searched inside — LIV does not open these formats here yet, so a word may be in them and not answer: {0}. To search one here, export it as EPUB, PDF, or plain text and add that copy.': 'Guardadas aqui, mas não buscadas por dentro — o LIV ainda não abre esses formatos aqui, então uma palavra pode estar nelas e não responder: {0}. Para buscar uma delas aqui, exporte como EPUB, PDF ou texto simples e adicione essa cópia.',
    'Skipped, so not searched inside: {0}.': 'Puladas, então não buscadas por dentro: {0}.',
    '(in the text searched; this book is in part here)': '(no texto buscado; este livro está em parte aqui)',
    'Without quotes a place is where every word appears close together, not necessarily the exact phrase; the exact phrase appears {0} [[0:time|times]] — put it in quotes to list only it.': 'Sem aspas, um lugar é onde todas as palavras aparecem perto, não necessariamente a frase exata; a frase exata aparece {0} [[0:vez|vezes]] — coloque entre aspas para listar só ela.',
    'These words are so common that only the first places the rarest one stands were examined, so there may be further places; add a rarer word for a complete list.': 'Essas palavras são tão comuns que só os primeiros lugares da mais rara foram examinados, então pode haver mais lugares; acrescente uma palavra mais rara para a lista completa.',
    'There are further passages in this part beyond these; the list reaches every one, and opening an occurrence highlights the hundred around it.': 'Há mais trechos nesta parte além destes; a lista alcança todos, e abrir uma ocorrência destaca as cem ao redor dela.',
    '{0}% of the book': '{0}% do livro',
    'Previous occurrences': 'Ocorrências anteriores',
    'Further occurrences': 'Mais ocorrências',
    'List page {0} of {1}.': 'Página {0} de {1} da lista.',
    'All of them, in book order — chapter and words': 'Todas, na ordem do livro — capítulo e palavras',
    "Only this book was searched. LIV's own notes, the folded index, and the source's license are left out; an index printed in the edition itself is book text and can appear.": 'Só este livro foi buscado. Os avisos do próprio LIV, o índice dobrado e a licença da fonte ficam de fora; um índice impresso na própria edição é texto do livro e pode aparecer.',
    '<p>To find a sentence in the book you are reading, use <em>Search in this book</em> at the top of the reading page: it searches only that book and lists every occurrence in book order, with its chapter and its words, each one a click from the passage — a character\'s name included, however often it appears. In quotes, only the exact phrase is listed; without quotes, the places where all the words appear close together, with the exact phrase\'s own count beside them. Accents, capitals, and old spelling do not matter — teoria finds theoria, farmácia finds pharmacia, janela finds janella — inside quotes too, where the words must still stand side by side in order; the passage always shows the edition\'s own words. Some old forms still slip through (throno, jornaes, machina), so try the edition\'s spelling if a word should be there. If the book is shown only in part here — a skipped chapter, a cut — the search says so beside its count or its zero, and speaks only of the text shown, never of the whole book.</p>': '<p>Para achar uma frase no livro que você está lendo, use <em>Buscar neste livro</em> no alto da página de leitura: busca só naquele livro e lista todas as ocorrências na ordem do livro, com o capítulo e as palavras de cada uma, cada uma a um clique do trecho — nome de personagem incluído, por mais que apareça. Entre aspas, só a frase exata entra na lista; sem aspas, os lugares onde todas as palavras aparecem perto, com a contagem da frase exata ao lado. Acento, maiúscula e grafia antiga não importam — teoria acha theoria, farmácia acha pharmacia, janela acha janella — dentro das aspas também, onde as palavras ainda precisam estar uma do lado da outra, na ordem; o trecho sempre mostra as palavras da edição. Algumas formas antigas ainda escapam (throno, jornaes, machina), então tente a grafia da edição se uma palavra deveria estar lá. Se o livro está mostrado só em parte aqui — um capítulo pulado, um corte — a busca diz isso ao lado da contagem ou do zero, e fala só do texto mostrado, nunca do livro inteiro.</p>',
    'Passages also in:': 'Trechos também em:',
    'part {0}': 'parte {0}',
    'No passage from your search in this part.': 'Nenhum trecho da sua busca nesta parte.',
    'I could not highlight the passage in this reading; the book is open normally, and the search result shows the passage itself.': 'Não consegui destacar o trecho nesta leitura; o livro está aberto normalmente, e o resultado da busca mostra o trecho.',
    '<p>No matches inside held works.</p>': '<p>Nenhum resultado dentro das obras guardadas aqui.</p>',
    'Showing {0}–{1} of {2} [[2:work|works]] that [[2:matches|match]] in the local catalog (page {3} of {4}).': 'Mostrando {0}–{1} de {2} [[2:obra encontrada|obras encontradas]] no catálogo local (página {3} de {4}).',
    '{0} [[0:work|works]] [[0:matches|match]] in the local catalog.': '{0} [[0:obra encontrada|obras encontradas]] no catálogo local.',
    '<p>No matches. Search only sees what this shelf already knows. New public-domain books arrive through <a href="/channel">New books</a>, so check there first, or <a href="/add">add a book you already have</a>. There is no living network of volunteers yet, so the opt-in <a href="/network">network</a> is not where a missing book comes from today.</p>': '<p>Nenhum resultado. A busca só enxerga o que esta prateleira já conhece. Livros novos de domínio público chegam por <a href="/channel">Livros novos</a>, então verifique lá primeiro, ou <a href="/add">adicione um livro que você já tem</a>. Como ainda não existe uma rede viva de voluntários, a <a href="/network">rede</a> opcional não é de onde um livro que falta vem hoje.</p>',
    '{0} must be a whole number, 1 or more': '{0} precisa ser um número inteiro, 1 ou mais',
    '{0} must be a year, like 1881 or 44 BC': '{0} precisa ser um ano, como 1881 ou 44 a.C.',
    'Did you mean: {0}?': 'Você quis dizer: {0}?',
    'Also searched for: {0}.': 'Também procurei: {0}.',
    '<h2>Closest on this shelf</h2>': '<h2>O mais perto nesta prateleira</h2>',
    'No work has all those words. Without the word {0}: {1} [[1:work|works]] — this is not the search you asked for, it is the closest this shelf has.': 'Nenhuma obra tem todas essas palavras. Sem a palavra {0}: {1} [[1:obra|obras]] — não é a busca que você pediu, é o mais perto que esta prateleira tem.',
    'No work has all those words. Without the words {0}: {1} [[1:work|works]] — this is not the search you asked for, it is the closest this shelf has.': 'Nenhuma obra tem todas essas palavras. Sem as palavras {0}: {1} [[1:obra|obras]] — não é a busca que você pediu, é o mais perto que esta prateleira tem.',
    'Showing the first {0} of {1} works.': 'Mostrando as primeiras {0} de {1} obras.',
    'Search the catalog for {0} alone': 'Buscar no catálogo só por {0}',
    'Read here': 'Ler aqui',
    'Read here, from the start': 'Ler aqui, do começo',
    'Finished always saves 100% — even if you type another percent; typing 100% also marks the book finished.': 'Terminado guarda sempre 100% — mesmo que você digite outra porcentagem; digitar 100% também marca o livro como terminado.',
    'The tag suggestions are the tags that exist on this shelf; a license code like cc0 also finds works through the license on their record, even with no such tag.': 'As sugestões de etiqueta são as etiquetas que existem nesta prateleira; um código de licença como cc0 também encontra obras pela licença da ficha, mesmo sem essa etiqueta.',
    "LIV is preparing this book for reading. The first opening takes longer; on a slow computer it can take a minute or more -- you do not need to do anything: this page moves on by itself and takes you to the book as soon as it is ready. After that, this book opens right away on this machine.":
        "O LIV está preparando este livro para a leitura. A primeira abertura demora mais; num computador lento, pode levar um minuto ou mais — você não precisa fazer nada: esta página avança sozinha e leva você ao livro assim que ele ficar pronto. Depois disso, este livro abre na hora nesta máquina.",
    "An update alone does not charge this again. A book can be prepared again if the way books are shown changes, if you switch language, or if its kept showing was cleared or made room for other books.":
        "Uma atualização sozinha não cobra isto de novo. Um livro pode ser preparado de novo se o jeito de mostrar os livros mudar, se você trocar de idioma, ou se a exibição guardada dele foi apagada ou deu lugar a outros livros.",
    "LIV is preparing this part for reading. This text is very large, so opening a part of it takes a while -- you do not need to do anything: this page moves on by itself and takes you to the part as soon as it is ready. Each part of a very large text is prepared when you open it, so turning to another part shows this page again while that part is prepared.":
        "O LIV está preparando esta parte para a leitura. Este texto é muito grande, então abrir uma parte dele demora um pouco — você não precisa fazer nada: esta página avança sozinha e leva você à parte assim que ela ficar pronta. Cada parte de um texto muito grande é preparada quando você a abre, então virar para outra parte mostra esta página de novo enquanto aquela parte é preparada.",
    "If you would rather not wait part by part, the verified download on the book's record page is the whole file at once.":
        "Se você preferir não esperar parte por parte, o download verificado na página da ficha do livro é o arquivo inteiro de uma vez.",
    "language filter value is too long": "o valor do filtro de idioma é comprido demais",
    "format filter value is too long": "o valor do filtro de formato é comprido demais",
    "tag filter value is too long": "o valor do filtro de etiqueta é comprido demais",
    "kind filter value is too long": "o valor do filtro de tipo é comprido demais",
    "language filter value must not be empty": "o valor do filtro de idioma não pode ser vazio",
    "format filter value must not be empty": "o valor do filtro de formato não pode ser vazio",
    "tag filter value must not be empty": "o valor do filtro de etiqueta não pode ser vazio",
    "kind filter value must not be empty": "o valor do filtro de tipo não pode ser vazio",
    "language filter values must be text": "os valores do filtro de idioma precisam ser texto",
    "format filter values must be text": "os valores do filtro de formato precisam ser texto",
    "tag filter values must be text": "os valores do filtro de etiqueta precisam ser texto",
    "kind filter values must be text": "os valores do filtro de tipo precisam ser texto",
    "too many language filter values": "valores demais no filtro de idioma",
    "too many format filter values": "valores demais no filtro de formato",
    "too many tag filter values": "valores demais no filtro de etiqueta",
    "too many kind filter values": "valores demais no filtro de tipo",
    "author filter must be short text": "o filtro de autor precisa ser um texto curto",
    "curator filter must be a curator public key or its first 8+ hex characters": "o filtro de curador precisa ser a chave pública de um curador ou seus primeiros 8+ caracteres hexadecimais",
    "kind filter must be book, article, opinion, legal, or academic": "o filtro de tipo precisa ser livro, artigo, opinião, jurídico ou acadêmico",
    "year_from must be a year": "o ano inicial precisa ser um ano",
    "year_to must be a year": "o ano final precisa ser um ano",
    "Open now": "Abrir agora",
    "Putting works on your shelf": "Colocando obras na sua prateleira",
    "<h1>Putting works on your shelf</h1>": "<h1>Colocando obras na sua prateleira</h1>",
    "LIV is putting the starter works on your shelf. The first time can take a minute or more on a slow computer -- you do not need to do anything: this page moves on by itself and takes you to your shelf as soon as they are there.":
        "O LIV está colocando as obras iniciais na sua prateleira. Na primeira vez, num computador lento, isso pode levar um minuto ou mais — você não precisa fazer nada: esta página avança sozinha e leva você à sua prateleira assim que elas estiverem lá.",
    "LIV is putting this book on your shelf. The first time, the starter works come with it; on a slow computer that can take a minute or more -- you do not need to do anything: this page moves on by itself and takes you to the book as soon as it is ready.":
        "O LIV está colocando este livro na sua prateleira. Na primeira vez, as obras iniciais vêm junto; num computador lento, isso pode levar um minuto ou mais — você não precisa fazer nada: esta página avança sozinha e leva você ao livro assim que ele ficar pronto.",
    "LIV is preparing this book for reading. The first opening takes longer -- usually a few seconds; on a slow computer it can take longer. You do not need to do anything: this page moves on by itself and takes you to the book as soon as it is ready. After that, this book opens right away on this machine.":
        "O LIV está preparando este livro para a leitura. A primeira abertura demora mais — geralmente alguns segundos; num computador lento, pode demorar mais — você não precisa fazer nada: esta página avança sozinha e leva você ao livro assim que ele ficar pronto. Depois disso, este livro abre na hora nesta máquina.",
    "LIV is preparing this part for reading. This text is very large, so opening a part of it takes a little longer -- usually a few seconds. You do not need to do anything: this page moves on by itself and takes you to the part as soon as it is ready. Each part of a very large text is prepared when you open it, so turning to another part can show this page again.":
        "O LIV está preparando esta parte para a leitura. Este texto é muito grande, então abrir uma parte dele demora um pouco mais — geralmente alguns segundos — você não precisa fazer nada: esta página avança sozinha e leva você à parte assim que ela ficar pronta. Cada parte de um texto muito grande é preparada quando você a abre, então virar para outra parte pode mostrar esta página de novo.",
    "If you close LIV while this preparation is still running, it starts again next time you open this book -- the book itself stays safe on your shelf either way.":
        "Se você fechar o LIV enquanto esta preparação ainda estiver rodando, ela começa de novo na próxima vez que você abrir este livro — o livro em si continua guardado na sua prateleira, de qualquer jeito.",
    "LIV is putting the starter works on your shelf. The first time usually takes a few seconds; on a slow computer it can take longer -- you do not need to do anything: this page moves on by itself and takes you to your shelf as soon as they are there.":
        "O LIV está colocando as obras iniciais na sua prateleira. Na primeira vez, isso geralmente leva alguns segundos; num computador lento, pode demorar mais — você não precisa fazer nada: esta página avança sozinha e leva você à sua prateleira assim que elas estiverem lá.",
    "LIV is putting this book on your shelf; that usually takes a few seconds, and on a slow computer it can take longer -- you do not need to do anything: this page moves on by itself and takes you to the book as soon as it is ready.":
        "O LIV está colocando este livro na sua prateleira; isso geralmente leva alguns segundos e, num computador lento, pode demorar mais — você não precisa fazer nada: esta página avança sozinha e leva você ao livro assim que ele ficar pronto.",
    "This EPUB has no chapter list LIV can mark by, so LIV puts reading places through the text, at paragraph starts a few pages apart -- nothing in the text is changed. The percent is worked out from the book itself; Continue reading then opens right at that place. Kept only on this machine.":
        "Este EPUB não tem uma lista de capítulos pela qual o LIV possa marcar, então o LIV põe lugares de leitura pelo texto, no começo de parágrafos a algumas páginas de distância — nada no texto é mudado. A porcentagem é calculada a partir do próprio livro; Continuar lendo então abre bem naquele lugar. Guardado só nesta máquina.",
    '<p class="meta">Nothing is downloaded: these works already come with LIV, and they are being checked and kept on this computer. Anything you removed stays removed.</p>': '<p class="meta">Nada é baixado: estas obras já vêm com o LIV, e estão sendo conferidas e guardadas neste computador. Tudo o que você removeu continua removido.</p>',
    '<p class="meta">Nothing is downloaded: these works already come with LIV, and they are being checked and kept on this computer. Every other work you removed stays removed.</p>': '<p class="meta">Nada é baixado: estas obras já vêm com o LIV, e estão sendo conferidas e guardadas neste computador. Toda outra obra que você removeu continua removida.</p>',
    "Continue now": "Continuar agora",
    "{0} of {1} [[1:work ready|works ready]].": "{0} de {1} [[1:obra pronta|obras prontas]].",
    "Now: {0}.": "Agora: {0}.",
    "Finishing the list of starter works.": "Terminando a lista das obras iniciais.",
    "No estimate is promised: the count is the real work already done.": "Nenhuma estimativa é prometida: a contagem é o trabalho real já feito.",
    "This time, it started {0} [[0:second|seconds]] ago.": "Desta vez, começou há {0} [[0:segundo|segundos]].",
    "Each work is kept as soon as it is ready, so closing LIV now loses none of the works already ready; if any are still missing when you reopen, LIV says so and offers to continue from where it stopped.":
        "Cada obra fica guardada assim que fica pronta, então fechar o LIV agora não perde nenhuma das obras já prontas; se alguma ainda faltar quando você reabrir, o LIV diz isso e oferece continuar de onde parou.",
    "Starting -- checking what is already on your shelf.": "Começando — conferindo o que já está na sua prateleira.",
    "This page reloads itself every {0} seconds -- the whole page, so a screen reader starts over: the focus lands on the count each time, but wherever you had tabbed to is lost, and the count can be that old. If that gets in your way, stop the automatic updating and update when you want; the work continues either way. You can use the rest of LIV while this runs -- your shelf shows the way back to this page.":
        "Esta página recarrega sozinha a cada {0} segundos — a página inteira, então um leitor de tela recomeça: o foco pousa na contagem a cada vez, mas o lugar até onde você tinha ido com o teclado se perde, e a contagem pode estar atrasada até isso. Se isso atrapalhar você, pare a atualização automática e atualize quando quiser; o trabalho continua de qualquer jeito. Você pode usar o resto do LIV enquanto isso — a sua prateleira mostra o caminho de volta para esta página.",
    "This page will not reload by itself: update when you want to see the count, and when the work is done, updating takes you on to your shelf or your book. The work continues here meanwhile, and you can use the rest of LIV -- your shelf shows the way back to this page.":
        "Esta página não vai recarregar sozinha: atualize quando você quiser ver a contagem e, quando o trabalho terminar, atualizar leva você à sua prateleira ou ao seu livro. O trabalho continua aqui enquanto isso, e você pode usar o resto do LIV — a sua prateleira mostra o caminho de volta para esta página.",
    "Update now": "Atualizar agora",
    "This book could not be prepared": "Este livro não pôde ser preparado",
    "<h1>This book could not be prepared</h1>": "<h1>Este livro não pôde ser preparado</h1>",
    "Something went wrong while preparing this book for reading, so it did not open -- nothing on your shelf was changed. Try opening it again; the book itself is still there to download from its record page.":
        "Algo deu errado ao preparar este livro para a leitura, então ele não abriu — nada na sua prateleira foi alterado. Tente abrir de novo; o livro em si continua lá para baixar na página da ficha dele.",
    "Try opening it again": "Tentar abrir de novo",
    "Stop updating by itself": "Parar de atualizar sozinha",
    "Go back to updating by itself": "Voltar a atualizar sozinha",
    "How this reading was made": "Como esta leitura foi feita",
    "The starter works are being put on your shelf: {0} of {1} [[1:work ready|works ready]].": "As obras iniciais estão sendo colocadas na sua prateleira: {0} de {1} [[1:obra pronta|obras prontas]].",
    "Another book is being prepared first — yours is waiting its turn. It starts as soon as that one finishes, and this page moves on by itself when your book is ready.": "Outro livro está sendo preparado primeiro — o seu está esperando a vez. Ele começa assim que o outro terminar, e esta página avança sozinha quando o seu livro ficar pronto.",
    "Counting this book's sections — the count appears here as soon as LIV knows it.": "Contando as seções deste livro — a contagem aparece aqui assim que o LIV souber dela.",
    "Counting this book's pages — the count appears here as soon as LIV knows it.": "Contando as páginas deste livro — a contagem aparece aqui assim que o LIV souber dela.",
    "Counting what there is to prepare — the count appears here as soon as LIV knows it.": "Contando o que há para preparar — a contagem aparece aqui assim que o LIV souber dela.",
    "The starter works are being put on your shelf right now: {0} of {1} [[1:work ready|works ready]] so far. This search only sees the works already in place, so a book still on its way in can be missing here for a few more seconds.": "As obras iniciais estão sendo colocadas na sua prateleira agora mesmo: {0} de {1} [[1:obra pronta|obras prontas]] até aqui. Esta busca só vê as obras já colocadas, então um livro que ainda está a caminho pode faltar aqui por mais alguns segundos.",
    "This search only sees the works already in place, so a book still on its way in can be missing here for a few more seconds.": "Esta busca só vê as obras já colocadas, então um livro que ainda está a caminho pode faltar aqui por mais alguns segundos.",
    "Watch the starter works being placed": "Acompanhar a colocação das obras iniciais",
    "The starter works are being put on your shelf.": "As obras iniciais estão sendo colocadas na sua prateleira.",
    "See how it is going": "Ver como está andando",
    "Putting the starter works here was interrupted.": "Colocar as obras iniciais aqui foi interrompido.",
    "Putting this book on your shelf was interrupted.": "Colocar este livro na sua prateleira foi interrompido.",
    "It stopped before the book was ready, so nothing was lost and nothing is half-kept here; reading it now puts just this book on your shelf.": "Ele parou antes de o livro ficar pronto, então nada se perdeu e nada ficou pela metade aqui; ler agora coloca só este livro na sua prateleira.",
    "It stopped before the first work was ready, so nothing was lost and nothing is half-kept here; continuing puts the starter works on your shelf from the beginning.": "Ele parou antes de a primeira obra ficar pronta, então nada se perdeu e nada ficou pela metade aqui; continuar coloca as obras iniciais na sua prateleira desde o começo.",
    "{0} of {1} [[1:work|works]] [[0:is|are]] already on your shelf, kept and readable. The work that was being put here when it stopped may be incomplete; continuing completes it, and nothing needs to start over.":
        "{0} de {1} [[1:obra|obras]] já [[0:está|estão]] na sua prateleira, [[0:guardada|guardadas]] e [[0:legível|legíveis]]. A obra que estava sendo colocada quando parou pode estar incompleta; continuar completa ela, e nada precisa começar de novo.",
    '<p><button class="primary" type="submit">Continue from where it stopped</button></p></form>': '<p><button class="primary" type="submit">Continuar de onde parou</button></p></form>',
    "Your shelf is already stocked": "Sua prateleira já está abastecida",
    "<h1>Your shelf is already stocked</h1>": "<h1>Sua prateleira já está abastecida</h1>",
    "<p>This address belonged to a stocking that already finished, so nothing needed doing now -- the starter works are already on your shelf, kept and readable.</p>": "<p>Este endereço era de um abastecimento que já terminou, então nada precisava ser feito agora — as obras iniciais já estão na sua prateleira, guardadas e legíveis.</p>",
    "This step no longer counts": "Este passo não vale mais",
    "<h1>This step no longer counts</h1>": "<h1>Este passo não vale mais</h1>",
    "<p>It was already used, or it expired, so nothing was done now. Look at your shelf: if the works are not there yet, use the button again.</p>": "<p>Ele já foi usado, ou expirou, então nada foi feito agora. Veja a sua prateleira: se as obras ainda não estiverem lá, use o botão de novo.</p>",
    "the showcase book could not be shelved": "não foi possível colocar o livro da vitrine na prateleira",
    'Download': 'Baixar',
    'See the record': 'Ver a ficha',
    'Language': 'Idioma',
    'Format': 'Formato',
    'Tag': 'Etiqueta',
    'Author': 'Autor',
    'Year from': 'Ano de',
    'Year to': 'Ano até',
    'e.g. pt': 'ex.: pt',
    'e.g. epub, pdf': 'ex.: epub, pdf',
    'e.g. 1900': 'ex.: 1900',
    'e.g. 1950': 'ex.: 1950',
    'Download verified copy': 'Baixar cópia verificada',
    'Publish a new edition': 'Publicar uma nova edição',
    '<p class="meta">Bytes are hash-verified against the work ID before they are handed over.</p>': '<p class="meta">Os bytes são conferidos pela impressão digital contra o ID da obra antes de serem entregues.</p>',
    '<p><span class="badge">catalog only</span> This shelf knows the work but does not hold its copy yet. The copy can arrive from another shelf that holds it when you connect to the network, which stays off unless you switch it on; opening this page never dials anyone.</p>': '<p><span class="badge">só no catálogo</span> Esta prateleira conhece a obra, mas ainda não guarda a cópia dela. A cópia pode chegar de outra prateleira que a guarda quando você conectar à rede, que fica desligada a menos que você ligue; abrir esta página nunca acessa ninguém.</p>',
    '<p><span class="badge">catalog only</span> This shelf knows this book, but its copy is not complete here. This book ships with the LIV itself, so you can bring the whole copy back right now, with no network and nothing to download.</p>': '<p><span class="badge">só no catálogo</span> Esta prateleira conhece este livro, mas a cópia dele não está completa aqui. Este livro vem com o próprio LIV, então você pode trazer a cópia inteira de volta agora, sem rede e sem baixar nada.</p>',
    'Bring it back from the LIV itself': 'Trazer de volta do próprio LIV',
    'Put it on my shelf': 'Colocar na minha prateleira',
    '<p><span class="badge">catalog only</span> This book ships with the LIV itself and is not on your shelf yet. You can put the whole copy on your shelf right now, with no network and nothing to download.</p>': '<p><span class="badge">só no catálogo</span> Este livro vem com o próprio LIV e ainda não está na sua prateleira. Você pode colocar a cópia inteira na sua prateleira agora, sem rede e sem baixar nada.</p>',
    'the books could not be saved on this computer — the disk may be full or not writable. Free some space and try again; a book left incomplete can be brought back from its own page.': 'não deu para guardar os livros neste computador — o disco pode estar cheio ou sem permissão de escrita. Libere espaço e tente de novo; um livro que ficar incompleto pode voltar pela página dele.',
    "go to the first page of this work's catalog records": 'ir para a primeira página das fichas desta obra no catálogo',
    "go to the first page of this work's other editions": 'ir para a primeira página das outras edições desta obra',
    'Showing {0}–{1} of {2} catalog records for this work (page {3} of {4}).': 'Mostrando {0}–{1} de {2} fichas desta obra no catálogo (página {3} de {4}).',
    'Showing {0}–{1} of {2} other editions (page {3} of {4}).': 'Mostrando {0}–{1} de {2} outras edições (página {3} de {4}).',
    '{0} [[0:byte|bytes]]': '{0} [[0:byte|bytes]]',
    '<h2>Your reading</h2>': '<h2>Sua leitura</h2>',
    '<h2>Other editions</h2>': '<h2>Outras edições</h2>',
    'Work ID:': 'ID da obra:',
    'Edition': 'Edição',
    'Provenance': 'Proveniência',
    'Tags': 'Etiquetas',
    'Size': 'Tamanho',
    'Record details': 'Detalhes da ficha',
    'The exact values of the signed record, untranslated. The plain lines above only spell out codes and LIV\'s own templates; this is what the curator actually signed.': 'Os valores exatos da ficha assinada, sem tradução. As linhas simples acima só escrevem por extenso códigos e os modelos do próprio LIV; isto é o que o curador assinou de fato.',
    'About this work': 'Sobre esta obra',
    'Contents': 'Sumário',
    'Book index · {0} [[0:part or chapter|parts and chapters]]': 'Índice do livro · {0} [[0:parte ou capítulo|partes e capítulos]]',
    'Built from the headings this edition carries; some old editions mark only part of the chapters.': 'Montado dos títulos que esta edição traz; algumas edições antigas marcam só parte dos capítulos.',
    'Go to a chapter': 'Ir ao capítulo',
    '55, CXXIX, or part of the title': '55, CXXIX ou parte do título',
    'Go': 'Ir',
    'Which one do you mean? These chapters match “{0}”.': 'Qual deles você quer? Estes capítulos combinam com “{0}”.',
    "No chapter in this book's index matches “{0}”. Try the number, the Roman numeral, or part of the title — some old editions mark only part of the chapters.": 'Nenhum capítulo do índice deste livro combina com “{0}”. Tente o número, o numeral romano ou parte do título — algumas edições antigas marcam só parte dos capítulos.',
    'Back to the book': 'Voltar ao livro',
    'Source and rights': 'Fonte e direitos',
    "The source edition's opening notes and license, moved to the end so the book itself comes first; nothing was removed from the verified copy.": 'As notas de abertura e a licença da edição de origem, movidas para o fim para o livro vir primeiro; nada foi tirado da cópia verificada.',
    'Continue from where you stopped (approximate): {0}': 'Continuar de onde você parou (aproximado): {0}',
    'Continue from where you stopped: {0}': 'Continuar de onde você parou: {0}',
    'That is the chapter you marked; no scroll position is tracked.': 'Esse é o capítulo que você marcou; nenhuma posição de rolagem é acompanhada.',
    'Mark where you stopped': 'Marcar onde você parou',
    'Chapter where you stopped': 'Capítulo onde você parou',
    'Save this place': 'Salvar este lugar',
    'The percent is worked out from the book itself; Continue reading then opens right at this chapter. Kept only on this machine.': 'A porcentagem é calculada do próprio livro; o Continuar lendo então abre bem neste capítulo. Guardado só nesta máquina.',
    'You stopped at: {0}': 'Você parou em: {0}',
    'Continue where you stopped': 'Continuar de onde você parou',
    'The percent is the one you typed, not a tracked scroll position, so this jumps to the last chapter at or before it.': 'A porcentagem é a que você digitou, não uma posição de rolagem acompanhada, então isto pula para o último capítulo nela ou antes dela.',
    'Page {0}': 'Página {0}',
    'page {0}': 'página {0}',
    'Image on page {0} ({1}×{2})': 'Imagem na página {0} ({1}×{2})',
    'Links on this page:': 'Links nesta página:',
    'Part {0} of {1}': 'Parte {0} de {1}',
    'You asked for part {0}, but this book has only {1} [[1:part|parts]] — you are on the last part (part {2}).': 'Você pediu a parte {0}, mas este livro tem só {1} [[1:parte|partes]] — você está na última parte (parte {2}).',
    'You asked for part {0} (shortened), but this book has only {1} [[1:part|parts]] — you are on the last part (part {2}).': 'Você pediu a parte {0} (encurtado), mas este livro tem só {1} [[1:parte|partes]] — você está na última parte (parte {2}).',
    "You asked for part {0}, but a book's parts start at 1 — you are on the first part (part 1 of {1}).": 'Você pediu a parte {0}, mas as partes de um livro começam em 1 — você está na primeira parte (parte 1 de {1}).',
    "You asked for part “{0}”, but a book's parts are numbered from 1 — you are on the first part (part 1 of {1}).": 'Você pediu a parte “{0}”, mas as partes de um livro são numeradas a partir de 1 — você está na primeira parte (parte 1 de {1}).',
    "You asked for part “{0}” (shortened), but a book's parts are numbered from 1 — you are on the first part (part 1 of {1}).": 'Você pediu a parte “{0}” (encurtado), mas as partes de um livro são numeradas a partir de 1 — você está na primeira parte (parte 1 de {1}).',
    '{0} of {1} [[1:section prepared|sections prepared]].': '{0} de {1} [[1:seção preparada|seções preparadas]].',
    '{0} of {1} [[1:page prepared|pages prepared]].': '{0} de {1} [[1:página preparada|páginas preparadas]].',
    'The shelf tab “{0}” does not exist — showing your books.': 'A aba “{0}” não existe — mostrando seus livros.',
    'The order “{0}” does not exist — showing the default order.': 'A ordenação “{0}” não existe — mostrando a ordem padrão.',
    '← Previous part': '← Parte anterior',
    'Next part →': 'Próxima parte →',
    'Parts of this book': 'Partes deste livro',
    'This book is long, so you read it in parts here: the whole book is here, part by part, with nothing cut off at the end. You do not need to download anything to finish it.': 'Este livro é longo, então você lê ele em partes aqui: o livro inteiro está aqui, parte por parte, sem nada cortado no final. Você não precisa baixar nada para terminar.',
    'Read in the part with this passage': 'Ler na parte deste trecho',
    '<p class="meta">Shown in part; download for the full verified text.</p>': '<p class="meta">Mostrado em parte; baixe para o texto verificado completo.</p>',
    '<p class="meta">Shown in part; download for the full verified book.</p>': '<p class="meta">Mostrado em parte; baixe para o livro verificado completo.</p>',
    'This work is catalogued as an EPUB, but its bytes could not be opened as one here — the file may be broken or incomplete, or not an EPUB at all. Nothing on this shelf was changed. Download the verified copy to try a local reader app, or bring another copy of the same work.': 'Esta obra está catalogada como EPUB, mas os bytes dela não puderam ser abertos como EPUB aqui — o arquivo pode estar quebrado ou incompleto, ou nem ser um EPUB. Nada nesta prateleira foi mudado. Baixe a cópia verificada para tentar num aplicativo leitor local, ou traga outra cópia da mesma obra.',
    'This work is catalogued as a PDF, but its bytes could not be opened as one here — the file may be broken or incomplete, or not a PDF at all. Nothing on this shelf was changed. Download the verified copy to try a local reader app, or bring another copy of the same work.': 'Esta obra está catalogada como PDF, mas os bytes dela não puderam ser abertos como PDF aqui — o arquivo pode estar quebrado ou incompleto, ou nem ser um PDF. Nada nesta prateleira foi mudado. Baixe a cópia verificada para tentar num aplicativo leitor local, ou traga outra cópia da mesma obra.',
    '<p class="meta">Read here as text and structure extracted from the EPUB: chapters in reading order, with the book\'s headings, emphasis, and quotations, and the images each chapter embeds shown where the chapter places them, in the appearance you chose. Links inside the book jump to the place they point at; a link whose place this showing does not carry, or that points outside the book, is shown as text only. Download the verified copy for the full book.</p>': '<p class="meta">Leia aqui como texto e estrutura extraídos do EPUB: capítulos em ordem de leitura, com os títulos, as ênfases e as citações do livro e as imagens que cada capítulo embute mostradas onde o capítulo as coloca, na aparência que você escolheu. Links dentro do livro pulam para o lugar para onde apontam; um link cujo lugar esta leitura não traz, ou que aponta para fora do livro, aparece só como texto. Baixe a cópia verificada para o livro completo.</p>',
    '<p>No text or page images could be extracted from this PDF here — its pages may be scanned in an image codec, or use fonts, this reader cannot decode. Download the verified copy to open it in a local reader app.</p>': '<p>Nenhum texto nem imagem de página pôde ser extraído deste PDF aqui — as páginas dele podem estar digitalizadas num codec de imagem, ou usar fontes, que este leitor não consegue decodificar. Baixe a cópia verificada para abrir num aplicativo leitor local.</p>',
    'Read here as plain text extracted from the PDF: pages in reading order, with the raster images each page paints shown where the page paints them, without layout.': 'Leia aqui como texto puro extraído do PDF: páginas em ordem de leitura, com as imagens que cada página pinta mostradas onde a página as pinta, sem o layout.',
    'Read here as plain text extracted from the PDF: pages in reading order, without layout.': 'Leia aqui como texto puro extraído do PDF: páginas em ordem de leitura, sem o layout.',
    '{0} [[0:image|images]] this PDF paints could not be shown here, so the reading below has no pictures from [[0:it|them]]; download the verified copy to see [[0:it|them]].': '{0} [[0:imagem|imagens]] que este PDF pinta não [[0:pôde|puderam]] ser [[0:mostrada|mostradas]] aqui, então a leitura abaixo não tem figuras [[0:dela|delas]]; baixe a cópia verificada para [[0:vê-la|vê-las]].',
    'No text could be extracted from this PDF — it reads here as the page images it paints, without layout.': 'Nenhum texto pôde ser extraído deste PDF — ele lê aqui como as imagens de página que ele pinta, sem o layout.',
    'No text or page images could be extracted from this PDF — only its outline and internal links could be read here.': 'Nenhum texto nem imagem de página pôde ser extraído deste PDF — só o sumário e os links internos dele puderam ser lidos aqui.',
    " The book's outline and the links that jump inside the book lead to the target page; a link annotation carries no text, so a page's links are listed by target page rather than shown where the book places them, and links pointing outside the book are never clickable here.": ' O sumário do livro e os links que pulam dentro do livro levam à página de destino; uma anotação de link não carrega texto, então os links de uma página são listados pela página de destino, em vez de mostrados onde o livro os coloca, e links para fora do livro nunca são clicáveis aqui.',
    'Download the verified copy for the full book.</p>': 'Baixe a cópia verificada para o livro completo.</p>',
    'chapter skipped: it declares XML entities, which are not parsed here': 'capítulo pulado: ele declara entidades XML, que não são interpretadas aqui',
    'chapter skipped: the spine names an item the manifest does not list': 'capítulo pulado: a espinha nomeia um item que o manifesto não lista',
    'chapter skipped: its address does not point inside this EPUB': 'capítulo pulado: o endereço dele não aponta para dentro deste EPUB',
    '<h1>Collections</h1>': '<h1>Coleções</h1>',
    '<h2>Collections</h2>': '<h2>Coleções</h2>',
    '<h1>Collections</h1><p class="meta">Signed reading lists. Following one is your choice; none is canonical.</p>': '<h1>Coleções</h1><p class="meta">Listas de leitura assinadas. Seguir uma é escolha sua; nenhuma é a oficial.</p>',
    '<p>No collections on this shelf yet. Collections arrive with the works — see <a href="/help">help</a> for the ways works get here.</p>': '<p>Ainda não há coleções nesta prateleira. As coleções chegam com as obras — veja a <a href="/help">ajuda</a> para os jeitos de as obras chegarem aqui.</p>',
    'go to the first page of collections': 'ir para a primeira página das coleções',
    'go to the first page of this collection': 'ir para a primeira página desta coleção',
    "go to the first page of this curator's collections": 'ir para a primeira página das coleções deste curador',
    'go to the first page of this curator': 'ir para a primeira página deste curador',
    'Showing {0}–{1} of {2} collections by name (page {3} of {4}).': 'Mostrando {0}–{1} de {2} coleções por nome (página {3} de {4}).',
    'Showing {0}–{1} of {2} works in this collection, in the order the curator listed them (page {3} of {4}).': 'Mostrando {0}–{1} de {2} obras nesta coleção, na ordem em que o curador as listou (página {3} de {4}).',
    'Showing {0}–{1} of {2} works catalogued by this curator, by title (page {3} of {4}).': 'Mostrando {0}–{1} de {2} obras catalogadas por este curador, por título (página {3} de {4}).',
    '{0} [[0:work|works]]': '{0} [[0:obra|obras]]',
    ', version {0}': ', versão {0}',
    ' · version {0}': ' · versão {0}',
    'Version {0}': 'A versão {0}',
    'is current.': 'é a atual.',
    '<p class="meta">This is an older version. ': '<p class="meta">Esta é uma versão antiga. ',
    ' · unversioned (signed before collection updates)': ' · sem versão (assinada antes das atualizações de coleções)',
    ', and {0} more signed at this version': ', e mais {0} [[0:assinada|assinadas]] nesta versão',
    'Showing the first {0} of {1} forked series.': 'Mostrando as primeiras {0} de {1} séries bifurcadas.',
    '{0} forked series [[0:is|are]] listed on the ': '{0} [[0:série bifurcada está listada|séries bifurcadas estão listadas]] na ',
    'first page': 'primeira página',
    '<p class="meta">This list is <strong>forked</strong>: another signed version claims the same newest version, so neither counts as current.</p>': '<p class="meta">Esta lista está <strong>bifurcada</strong>: outra versão assinada alega ser a versão mais nova, então nenhuma das duas conta como atual.</p>',
    'History': 'Histórico',
    'History (latest {0} of {1} versions)': 'Histórico (as {0} mais recentes de {1} versões)',
    'Series:': 'Série:',
    '<span class="badge">not in local catalog</span></div>': '<span class="badge">não está no catálogo local</span></div>',
    '<p class="meta">A pseudonymous curator key. Following a curator means trusting their judgement, not an account or a name.</p>': '<p class="meta">Uma chave de curador pseudônima. Seguir um curador é confiar no julgamento dele, não numa conta nem num nome.</p>',
    'Curator key:': 'Chave do curador:',
    '<p class="meta">Following is local to this shelf and never published.': '<p class="meta">Seguir é local a esta prateleira e nunca é publicado.',
    'This curator key has been <strong>revoked</strong> by a statement signed with the key itself. This shelf refuses and no longer shows anything it signed; treat new material under this key as untrusted.': 'Esta chave de curador foi <strong>revogada</strong> por uma declaração assinada com a própria chave. Esta prateleira recusa e não mostra mais nada que ela assinou; trate material novo sob esta chave como não confiável.',
    'This curator key has <strong>rotated</strong> to a successor. Material it signed before the rotation is shown below; anything dated later is refused by this shelf.': 'Esta chave de curador <strong>girou</strong> para uma sucessora. O material que ela assinou antes da rotação aparece abaixo; qualquer coisa datada depois é recusada por esta prateleira.',
    'Follow instead:': 'Siga em vez disso:',
    'Reason given:': 'Motivo declarado:',
    '<h2>Catalogued works</h2>': '<h2>Obras catalogadas</h2>',
    'Not found': 'Não encontrado',
    'Something went wrong': 'Algo deu errado',
    '<h1>Something went wrong</h1><p>This shelf hit an internal error answering you. Your books are untouched. Please go back and try again; if it keeps happening, closing and reopening LIV is safe.</p>': '<h1>Algo deu errado</h1><p>Esta prateleira encontrou um erro interno ao responder a você. Seus livros não foram tocados. Volte e tente de novo; se continuar acontecendo, você pode fechar e reabrir o LIV sem risco.</p>',
    '<h1>Not found</h1><p>That is not on this shelf. It may have been removed, or the address may be wrong — nothing was changed.</p><p><a href="/shelf">Back to your shelf</a> · <a href="/">Showcase</a> · <a href="/search">Search this shelf</a></p>': '<h1>Não encontrado</h1><p>Isso não está nesta prateleira. Pode ter sido removido, ou o endereço pode estar errado — nada foi alterado.</p><p><a href="/shelf">Voltar para a sua prateleira</a> · <a href="/">Vitrine</a> · <a href="/search">Buscar nesta prateleira</a></p>',
    'forbidden host': 'endereço proibido',
    'bad form token': 'token de formulário inválido',
    'form too large': 'formulário grande demais',
    'note form too large': 'formulário da nota grande demais',
    'invalid display settings': 'configurações de aparência inválidas',
    'invalid progress': 'progresso inválido',
    'could not save display settings': 'não foi possível salvar as configurações de aparência',
    'could not reset display settings': 'não foi possível voltar a aparência ao padrão',
    'unknown follow action': 'ação de seguir desconhecida',
    'reader busy': 'leitor ocupado',
    'that file is too large for this form (over {0} MiB); add it with the command line on this machine instead': 'esse arquivo é grande demais para este formulário (mais de {0} MiB); adicione ele pela linha de comando nesta máquina',
    'that text is too large for this form (over {0} characters); publish it as a file through Add a book instead': 'esse texto é grande demais para este formulário (mais de {0} caracteres); publique ele como arquivo por Adicionar um livro',
    "facet filters narrow the catalog search; 'inside held works' does not take them": "os filtros estreitam a busca no catálogo; 'dentro dos livros guardados aqui' não aceita filtros",
    '<span class="badge">forked</span>': '<span class="badge">bifurcada</span>',
    '<div class="meta">Two different signed versions claim to be the newest; neither is shown as current. ': '<div class="meta">Duas versões assinadas diferentes alegam ser a mais nova; nenhuma é mostrada como atual. ',
    'Added to your shelf. It is stored by its content hash, signed into the catalog, and ready for other shelves to replicate.': 'Adicionado à sua prateleira. Está guardado pela impressão digital do conteúdo, assinado no catálogo e pronto para outras prateleiras replicarem.',
        'Published on your shelf. Your text is now a work like any book: stored by its content hash, signed into the catalog, and ready for other shelves to replicate.': 'Publicado na sua prateleira. Seu texto agora é uma obra como qualquer livro: guardado pela impressão digital do conteúdo, assinado no catálogo e pronto para outras prateleiras replicarem.',
    "Your note was signed with this shelf's curator key and is ready to replicate to other shelves.": 'Sua nota foi assinada com a chave de curador desta prateleira e está pronta para replicar para outras prateleiras.',
    'that upload did not arrive as a form': 'esse envio não chegou como formulário',
    'add one book at a time': 'adicione um livro por vez',
    'one of the fields is too long': 'um dos campos é longo demais',
    'choose the book file first': 'escolha o arquivo do livro primeiro',
    'a note is a comment or a review': 'uma nota é um comentário ou uma resenha',
    'only a review carries a rating': 'só uma resenha carrega nota',
    'write something first — the note is empty': 'escreva algo primeiro — a nota está vazia',
    'that note is longer than {0} characters; shorten it and post again': 'essa nota tem mais de {0} caracteres; encurte e publique de novo',
    'this shelf does not know that work, so it cannot keep a note about it': 'esta prateleira não conhece essa obra, então não pode guardar uma nota sobre ela',
    'the note failed validation (control or direction-override characters in the text?)': 'a nota falhou na validação (caracteres de controle ou de inversão de direção no texto?)',
    'this shelf refused the note (blocked curator key, or the per-work note caps are full)': 'esta prateleira recusou a nota (chave de curador bloqueada, ou os limites de notas por obra estão cheios)',
    'that curator is blocked on this shelf; unblock them before following': 'esse curador está bloqueado nesta prateleira; desbloqueie ele antes de seguir',
    'this shelf already follows {0} curators; unfollow one first': 'esta prateleira já segue {0} curadores; deixe de seguir um primeiro',
    'Network': 'Rede',
    'available on the network — download to read': 'disponível na rede — baixe para ler',
    'never': 'nunca',
    ' Syncing now…': ' Sincronizando agora…',
    'Connected to the network · {0} peer [[0:shelf|shelves]] known · last sync {1} · {2} new [[2:work|works]] from the network on the last sync.': 'Conectado à rede · {0} [[0:prateleira conhecida|prateleiras conhecidas]] · última sincronização {1} · {2} [[2:obra nova|obras novas]] da rede na última sincronização.',
    'Network page': 'Página da rede',
    'The network is switched on but not connected right now.': 'A rede está ligada, mas não conectada agora.',
    'Network off — this shelf is local only, and nothing leaves this machine.': 'Rede desligada — esta prateleira é só local, e nada sai desta máquina.',
    'Connect to the network': 'Conectar à rede',
    '<h1>Network</h1>': '<h1>Rede</h1>',
    '{0} catalog [[0:record|records]], {1} [[1:work|works]] held here, {2} [[2:collection|collections]]. Search runs locally.': '{0} [[0:ficha|fichas]] no catálogo, {1} [[1:obra guardada|obras guardadas]] aqui, {2} [[2:coleção|coleções]]. A busca roda localmente.',
    'Downloaded from the network and verified against its fingerprint. It is on your shelf now and reads offline.': 'Baixado da rede e conferido pela impressão digital. Agora está na sua prateleira e lê offline.',
    'Download from the network and read': 'Baixar da rede e ler',
    'Connect to the network to download it': 'Conecte à rede para baixar',
    '<p><span class="badge">available on the network</span> This shelf knows the work but does not hold its chunks yet. Download it from the shelves serving it; every chunk is checked against its fingerprint, and an interrupted download resumes where it stopped.</p>': '<p><span class="badge">disponível na rede</span> Esta prateleira conhece a obra, mas ainda não guarda os arquivos dela. Baixe das prateleiras que a servem; cada pedaço é conferido pela impressão digital, e um download interrompido continua de onde parou.</p>',
    '<p>Connecting joins this shelf to the other LIV shelves: works other people put on their shelves appear in your catalog for you to download, and your shelf helps keep works alive. It is <strong>off until you switch it on</strong>, and switching it off stops everything.</p><ul><li>Your shelf becomes visible to other nodes, and your IP address is visible to the peers you talk to and to the meeting points that introduce you.</li><li>The catalog synchronizes by itself, again and again while the LIV is open: each round talks to several shelves, and what one shelf learned from another travels onward, so the catalog keeps updating with no central server.</li><li>Your shelf serves its catalog and the works it holds to whoever asks, within limits that protect your connection and your disk.</li><li>Heavy content does not flood in: works download when you click to read or download them, or when they come from curators you follow. Everything downloaded is checked against its fingerprint.</li><li>No account and no personal data: your shelf uses a pseudonym generated on this machine. Your reading progress and display choices never leave it.</li><li>Shelf traffic travels as plain HTTP: peers and the path between you can see the catalog and the works being served. Signatures and fingerprints stop anyone from forging them, not from seeing them. Your system may also ask whether to allow the LIV through its firewall — allowing it is what lets other shelves reach yours.</li></ul>': '<p>Conectar junta esta prateleira às outras prateleiras do LIV: obras que outras pessoas colocam nas prateleiras delas aparecem no seu catálogo para você baixar, e a sua prateleira ajuda a manter as obras vivas. Fica <strong>desligado até você ligar</strong>, e desligar para tudo.</p><ul><li>Sua prateleira fica visível para outros nós, e o seu endereço IP fica visível para os pares com quem você conversa e para os pontos de encontro que apresentam você.</li><li>O catálogo sincroniza sozinho, de novo e de novo enquanto o LIV estiver aberto: cada rodada conversa com várias prateleiras, e o que uma prateleira aprendeu de outra segue adiante, então o catálogo continua atualizando sem servidor central.</li><li>Sua prateleira serve o catálogo e as obras que guarda para quem pedir, dentro de limites que protegem a sua conexão e o seu disco.</li><li>Conteúdo pesado não inunda: as obras baixam quando você clica para ler ou baixar, ou quando vêm de curadores que você segue. Tudo que baixa é conferido pela impressão digital.</li><li>Sem conta e sem dado pessoal: sua prateleira usa um pseudônimo gerado nesta máquina. Seu progresso de leitura e suas escolhas de aparência nunca saem dela.</li><li>O tráfego entre prateleiras viaja em HTTP simples: os pares e o caminho entre vocês podem ver o catálogo e as obras servidas. Assinaturas e impressões digitais impedem falsificar, não ver. Seu sistema também pode perguntar se permite o LIV no firewall — permitir é o que deixa outras prateleiras alcançarem a sua.</li></ul>',
    'Connected to the network.': 'Conectado à rede.',
    '{0} peer [[0:shelf|shelves]] known; the last round reached {1} of {2} tried; last sync {3}; {4} new [[4:work|works]] arrived on the last sync ({5} since you connected).': '{0} [[0:prateleira conhecida|prateleiras conhecidas]]; a última rodada alcançou {1} de {2} [[2:tentada|tentadas]]; última sincronização {3}; {4} [[4:obra nova chegou|obras novas chegaram]] na última sincronização ({5} desde que você conectou).',
    "Your shelf's address, to hand to someone: ": 'Endereço da sua prateleira, para passar a alguém: ',
    'on the internet: ': 'na internet: ',
    'on your local network: ': 'na sua rede local: ',
    'on this machine only (not an address to hand to someone): ': 'só nesta máquina (não é endereço para passar a alguém): ',
    'Sync now': 'Sincronizar agora',
    'Disconnect from the network': 'Desconectar da rede',
    'Switched on, but not connected right now.': 'Ligado, mas não conectado agora.',
    'Try connecting again': 'Tentar conectar de novo',
    'Switch the network off': 'Desligar a rede',
    'Network off.': 'Rede desligada.',
    'This shelf is local only; nothing is announced, served, or synchronized.': 'Esta prateleira é só local; nada é anunciado, servido ou sincronizado.',
    "<h2>Find shelves by hand</h2><p>Shelves also find each other by themselves, through public meeting points that anyone can replace and through introductions from shelves already known. If you know a shelf's address — someone handed it to you — add it here and it is used on every round. A meeting point is a shelf address, or the address of a signed directory file (ending in <code>.json</code>) listing shelves.</p>": '<h2>Encontrar prateleiras na mão</h2><p>As prateleiras também se encontram sozinhas, por pontos de encontro públicos que qualquer pessoa pode substituir e por apresentações de prateleiras já conhecidas. Se você sabe o endereço de uma prateleira — alguém passou para você — adicione aqui e ele é usado em toda rodada. Um ponto de encontro é o endereço de uma prateleira, ou o endereço de um arquivo de diretório assinado (terminando em <code>.json</code>) listando prateleiras.</p>',
    'Peer shelf address': 'Endereço da prateleira parceira',
    'Meeting point address': 'Endereço do ponto de encontro',
    'Remove': 'Remover',
    'Add': 'Adicionar',
    '<h2>Invite file</h2><p>An invite is a small signed file naming your shelf and the shelves it knows. Hand it to someone (message, e-mail, pendrive): they import it here and their shelf can find yours. It carries your shelf\'s addresses, including its local-network address when it has one, so hand it to people you choose. Importing an invite learns addresses only; it downloads nothing by itself.</p>': '<h2>Arquivo de convite</h2><p>Um convite é um arquivo pequeno e assinado que nomeia a sua prateleira e as prateleiras que ela conhece. Passe para alguém (mensagem, e-mail, pendrive): a pessoa importa aqui e a prateleira dela consegue encontrar a sua. Ele carrega os endereços da sua prateleira, incluindo o endereço na rede local quando ela tem um, então passe para pessoas que você escolher. Importar um convite só aprende endereços; não baixa nada sozinho.</p>',
    'Download an invite for my shelf': 'Baixar um convite da minha prateleira',
    '<p class="meta">You can download the invite now, with the network off: it dials nobody and serves nothing. It only finds your shelf after you switch the network on, it carries your local-network address when you have one — not an internet address, which is only known while the network runs — and like every invite it stops counting after a day, or sooner if your address or shelf port changes. For someone far away, connect first and download a fresh invite then.</p>': '<p class="meta">Você pode baixar o convite agora, com a rede desligada: ele não conecta em ninguém e não serve nada. Ele só encontra a sua prateleira depois que você ligar a rede, carrega o seu endereço na rede local quando você tem um — não um endereço de internet, que só é conhecido com a rede ligada — e, como todo convite, deixa de valer depois de um dia, ou antes se o seu endereço ou a porta da prateleira mudar. Para alguém longe, conecte primeiro e baixe um convite novo então.</p>',
    'Invite file': 'Arquivo de convite',
    'Import invite': 'Importar convite',
    '<h2>Options and limits</h2>': '<h2>Opções e limites</h2>',
    'Downloaded from the network so far: {0}, of a {1} limit. Each round also has its own limits — how many new curators, catalog items, and bytes one round may bring — so spam cannot flood your catalog or your disk.': 'Baixado da rede até agora: {0}, de um limite de {1}. Cada rodada também tem limites próprios — quantos curadores novos, itens de catálogo e bytes uma rodada pode trazer — para spam não inundar seu catálogo nem seu disco.',
    'Downloaded from the network so far: {0}, with no cumulative limit. Each round still has its own limits — how many new curators, catalog items, and bytes one round may bring — so spam cannot flood your catalog or your disk.': 'Baixado da rede até agora: {0}, sem limite acumulado. Cada rodada continua tendo limites próprios — quantos curadores novos, itens de catálogo e bytes uma rodada pode trazer — para spam não inundar seu catálogo nem seu disco.',
    'Allow addresses on my local network learned from invites and other shelves (an address you type yourself above is always tried)': 'Permitir endereços da minha rede local aprendidos de convites e de outras prateleiras (um endereço que você mesmo digita acima é sempre tentado)',
    'Ask my router to open the shelf port, so shelves on the internet can reach mine': 'Pedir ao meu roteador para abrir a porta da prateleira, para prateleiras na internet alcançarem a minha',
    'Shelf port': 'Porta da prateleira',
    'Network download limit (GB; 0 means no cumulative limit)': 'Limite de download da rede (GB; 0 significa sem limite acumulado)',
    'A sync is already running; this page shows the result when it finishes.': 'Uma sincronização já está rodando; esta página mostra o resultado quando ela terminar.',
    'a sync is already running; wait for it to finish and try the download again': 'uma sincronização já está rodando; espere ela terminar e tente baixar de novo',
    'Save options': 'Salvar opções',
    '<h2>How the mesh stays up to date</h2><p>While shelves stay connected, the catalog converges: a work put on one shelf reaches the others round by round, even through shelves that only know it from their catalog, and even after the first shelf switches off. The content itself downloads from whoever is online holding it — so a work can be in your catalog, marked available on the network, while its download waits for a holder to come back. If your internet provider puts your home behind its own NAT, other shelves may not reach yours directly; yours still downloads from reachable shelves, and shelves on your local network still sync with it.</p>': '<h2>Como a malha fica atualizada</h2><p>Enquanto as prateleiras ficam conectadas, o catálogo converge: uma obra colocada numa prateleira chega às outras rodada após rodada, mesmo passando por prateleiras que só a conhecem pelo catálogo, e mesmo depois que a primeira prateleira desliga. O conteúdo em si baixa de quem estiver online segurando os pedaços — então uma obra pode estar no seu catálogo, marcada disponível na rede, enquanto o download espera um detentor voltar. Se a sua operadora coloca a sua casa atrás do NAT dela, outras prateleiras podem não alcançar a sua diretamente; a sua continua baixando de prateleiras alcançáveis, e prateleiras na sua rede local continuam sincronizando com ela.</p>',
    'Connected. The first sync is running.': 'Conectado. A primeira sincronização está rodando.',
    'Disconnected. Your shelf is local only again.': 'Desconectado. Sua prateleira é só local de novo.',
    'disconnected and no longer serving, but the preference could not be saved; the network may switch back on at the next start — free some disk space and disconnect again': 'desconectado e não está mais servindo, mas a preferência não pôde ser salva; a rede pode ligar de novo na próxima abertura — libere espaço em disco e desconecte de novo',
    'Sync done: reached {0} [[0:shelf|shelves]], {1} new [[1:work|works]] in the catalog.': 'Sincronização pronta: alcançou {0} [[0:prateleira|prateleiras]], {1} [[1:obra nova|obras novas]] no catálogo.',
    'Peer address saved.': 'Endereço da parceira salvo.',
    'Peer address removed.': 'Endereço da parceira removido.',
    'Meeting point saved.': 'Ponto de encontro salvo.',
    'Meeting point removed.': 'Ponto de encontro removido.',
    'Invite imported: {0} shelf [[0:address|addresses]] learned.': 'Convite importado: {0} [[0:endereço|endereços]] de prateleira [[0:aprendido|aprendidos]].',
    'Options saved.': 'Opções salvas.',
    'could not open the shelf port on this machine; another program may be using it — choose another port on the network page': 'não foi possível abrir a porta da prateleira nesta máquina; outro programa pode estar usando ela — escolha outra porta na página da rede',
    "this shelf's network identity file (node.key) is damaged, so the network was not switched on and nothing is being served; restore that file from a backup, or remove it to start with a new network identity": 'o arquivo de identidade de rede desta prateleira (node.key) está danificado, então a rede não foi ligada e nada está sendo servido; restaure esse arquivo de um backup, ou apague ele para começar com uma identidade de rede nova',
    'the network is off; connect to the network first': 'a rede está desligada; conecte à rede primeiro',
    'the network is off; connect to the network first, then download this work': 'a rede está desligada; conecte à rede primeiro, depois baixe esta obra',
    'this download would pass the network download limit set on the network page; raise the limit there and try again': 'este download passaria do limite de download da rede definido na página da rede; aumente o limite lá e tente de novo',
    'nobody online is serving this work right now; it stays in the catalog and can download when a shelf holding it connects again': 'ninguém online está servindo esta obra agora; ela fica no catálogo e pode baixar quando uma prateleira que a guarda conectar de novo',
    'that is not a shelf address; it should look like http://192.168.0.10:8788 or https://shelf.example': 'isso não é um endereço de prateleira; deve parecer com http://192.168.0.10:8788 ou https://prateleira.exemplo',
    'too many manual peer addresses; remove one first': 'endereços manuais demais; remova um primeiro',
    'too many meeting points; remove one first': 'pontos de encontro demais; remova um primeiro',
    'that invite file is too large': 'esse arquivo de convite é grande demais',
    'that file is not a valid LIV invite or directory; nothing was learned from it': 'esse arquivo não é um convite nem diretório válido do LIV; nada foi aprendido dele',
    "that is your own shelf's address, so nothing was saved — a shelf cannot sync from itself. Add the address of someone else's shelf; two shelves on this machine need different shelf ports": 'esse é o endereço da sua própria prateleira, então nada foi salvo — uma prateleira não sincroniza de si mesma. Adicione o endereço da prateleira de outra pessoa; duas prateleiras nesta máquina precisam de portas diferentes',
    'the shelf port must be a number between 1024 and 65535': 'a porta da prateleira deve ser um número entre 1024 e 65535',
    'that download limit does not work': 'esse limite de download não funciona',
    'choose an invite file first': 'escolha um arquivo de convite primeiro',
    'the port and the download limit must be numbers': 'a porta e o limite de download devem ser números',
    'unknown network action': 'ação de rede desconhecida',
    'the router opened a port, but its outside address is itself behind another NAT (carrier-grade NAT): this shelf can download from reachable peers, but peers cannot reach it directly': 'o roteador abriu uma porta, mas o endereço de fora dele está atrás de outro NAT (NAT da operadora): esta prateleira consegue baixar de pares alcançáveis, mas os pares não alcançam ela diretamente',
    'the router did not open a port (or does not offer that): this shelf can download from reachable peers and sync on the local network, but peers on the internet cannot reach it directly': 'o roteador não abriu uma porta (ou não oferece isso): esta prateleira consegue baixar de pares alcançáveis e sincronizar na rede local, mas prateleiras na internet não alcançam ela diretamente',
    '<p>Or <a href="/network">connect to the network</a>: it is off until you switch it on, and then works other people put on their shelves appear in your catalog to download, while your shelf helps keep works alive.</p>': '<p>Ou <a href="/network">conecte à rede</a>: fica desligado até você ligar, e então obras que outras pessoas colocam nas prateleiras delas aparecem no seu catálogo para baixar, enquanto a sua prateleira ajuda a manter as obras vivas.</p>',
    '<h2>The network</h2><p>The <a href="/network">network page</a> connects this shelf to the other LIV shelves. It is off until you switch it on — off means nothing is announced, served, or synchronized, and an update never switches it on. Connected, the catalog synchronizes by itself every few minutes from several shelves, and what one shelf learned from another travels onward, so works keep arriving with no central server while shelves stay online. Works marked <em>available on the network</em> download when you click, verified chunk by chunk, from whoever is online holding them; if every holder is offline, the work waits in the catalog until one returns. Your shelf serves its catalog and held works within limits, your IP address is visible to peers and meeting points, and there is no account and no personal data. Disconnecting on the same page stops announcing, serving, and syncing.</p>': '<h2>A rede</h2><p>A <a href="/network">página da rede</a> conecta esta prateleira às outras prateleiras do LIV. Fica desligado até você ligar — desligado significa que nada é anunciado, servido ou sincronizado, e uma atualização nunca liga sozinha. Conectado, o catálogo sincroniza sozinho a cada poucos minutos, de várias prateleiras, e o que uma prateleira aprendeu de outra segue adiante, então as obras continuam chegando sem servidor central enquanto houver prateleiras online. Obras marcadas <em>disponível na rede</em> baixam quando você clica, conferidas pedaço a pedaço, de quem estiver online segurando elas; se todo detentor estiver offline, a obra espera no catálogo até um voltar. Sua prateleira serve o catálogo e as obras guardadas dentro de limites, seu endereço IP fica visível para pares e pontos de encontro, e não há conta nem dado pessoal. Desconectar na mesma página para de anunciar, servir e sincronizar.</p>',
    "<br>The reader's network page does this by itself once switched on; the command remains for operators. With the network off, opening this reader contacts no one.</li>": '<br>A página da rede do leitor faz isso sozinha depois de ligada; o comando continua para quem opera. Com a rede desligada, abrir este leitor não contata ninguém.</li>',
    "<br>The reader's network page does this by itself once switched on; the command remains for operators. With the network off, opening this reader contacts no one.</li><li>Import a file someone handed you — a catalog bundle or a starter-commons package:<br>": '<br>A página da rede do leitor faz isso sozinha depois de ligada; o comando continua para quem opera. Com a rede desligada, abrir este leitor não contata ninguém.</li><li>Importar um arquivo que alguém te entregou — um pacote de catálogo ou um pacote de obras comuns iniciais:<br>',
    'Remove from my shelf': 'Remover da minha prateleira',
    '<h2>On your shelf</h2>': '<h2>Na sua prateleira</h2>',
    '<p class="meta">Removing is local and reversible: the next screen says exactly what goes and what stays, before anything happens.</p>': '<p class="meta">Remover é local e tem volta: a próxima tela diz exatamente o que sai e o que fica, antes de qualquer coisa acontecer.</p>',
    '<p><span class="badge">removed</span> You removed this book from your shelf. The catalog record stays, and it does not come back on its own — it only returns if you ask. Everything you removed waits in <a href="/removed">Books and articles you removed</a>.</p>': '<p><span class="badge">removido</span> Você removeu este livro da sua prateleira. O registro no catálogo fica, e ele não volta sozinho — só volta se você pedir. Tudo o que você removeu espera em <a href="/removed">Livros e artigos que você removeu</a>.</p>',
    '<p><span class="badge">removed</span> You removed this article from your shelf. The catalog record stays, and it does not come back on its own — it only returns if you ask. Everything you removed waits in <a href="/removed">Books and articles you removed</a>.</p>': '<p><span class="badge">removido</span> Você removeu este artigo da sua prateleira. O registro no catálogo fica, e ele não volta sozinho — só volta se você pedir. Tudo o que você removeu espera em <a href="/removed">Livros e artigos que você removeu</a>.</p>',
    'Bring it back': 'Trazer de volta',
    'Books and articles you removed': 'Livros e artigos que você removeu',
    'Books and articles you removed ({0})': 'Livros e artigos que você removeu ({0})',
    '{0} [[0:book|books]] you had removed [[0:stays|stay]] removed — removing is your decision, and this button does not undo it. To bring [[0:it|one of them]] back, open ': '{0} [[0:livro|livros]] que você tinha removido [[0:continua|continuam]] [[0:removido|removidos]] — remover é decisão sua, e este botão não desfaz isso. Para trazer [[0:ele|um deles]] de volta, abra ',
    '<h1>Books and articles you removed</h1>': '<h1>Livros e artigos que você removeu</h1>',
    '<h1>Remove this book?</h1>': '<h1>Remover este livro?</h1>',
    'Remove this book?': 'Remover este livro?',
    'Yes, remove it': 'Sim, remover',
    'Cancel — keep this book': 'Cancelar — ficar com este livro',
    '<h1>Remove this article?</h1>': '<h1>Remover este artigo?</h1>',
    'Remove this article?': 'Remover este artigo?',
    'Cancel — keep this article': 'Cancelar — ficar com este artigo',
    '<p>Removing deletes <strong>the copy kept on this computer</strong> and takes the article off your shelf listings.</p>': '<p>Remover apaga <strong>a cópia guardada neste computador</strong> e tira o artigo das listas da sua prateleira.</p>',
    '<p>This article is only in the catalog here — there is no copy on this computer. Removing takes it off your shelf listings.</p>': '<p>Este artigo está só no catálogo aqui — não há cópia neste computador. Remover tira ele das listas da sua prateleira.</p>',
    "<p>The catalog record stays, so the article is not erased from existence: it does not come back on its own or behind your back, nobody else's shelf is touched, and your reading progress is kept. You can bring it back any time from Books and articles you removed; its copy returns from a source online, or the file again.</p>": '<p>O registro no catálogo fica, então o artigo não deixa de existir: ele não volta sozinho nem escondido, a prateleira de ninguém é tocada, e o seu progresso de leitura fica guardado. Você pode trazer ele de volta quando quiser, em Livros e artigos que você removeu; a cópia dele retorna de uma fonte online, ou do arquivo de novo.</p>',
    '<p>This article is covered by a preservation commitment on this shelf, so it cannot be removed while that commitment is active. The protection exists so an article this shelf promised to keep never goes away by accident.</p>': '<p>Este artigo está coberto por um compromisso de preservação nesta prateleira, então não pode ser removido enquanto esse compromisso estiver ativo. A proteção existe para um artigo que esta prateleira prometeu guardar nunca sumir por acidente.</p>',
    'Back to your shelf': 'Voltar à sua prateleira',
    '<p>Removing deletes <strong>the copy kept on this computer</strong> and takes the book off your shelf listings.</p>': '<p>Remover apaga <strong>a cópia guardada neste computador</strong> e tira o livro das listas da sua prateleira.</p>',
    '<p>This book is only in the catalog here — there is no copy on this computer. Removing takes it off your shelf listings.</p>': '<p>Este livro está só no catálogo aqui — não há cópia neste computador. Remover tira ele das listas da sua prateleira.</p>',
    "<p>The catalog record stays, so the book is not erased from existence: it does not come back on its own or behind your back, nobody else's shelf is touched, and your reading progress is kept. You can bring it back any time from Books and articles you removed. A classic that ships with the LIV returns at once; any other book needs a source online, or the file again.</p>": '<p>O registro no catálogo fica, então o livro não deixa de existir: ele não volta sozinho nem escondido, a prateleira de ninguém é tocada, e o seu progresso de leitura fica guardado. Você pode trazer ele de volta quando quiser, em Livros e artigos que você removeu. Um clássico que vem com o LIV volta na hora; qualquer outro livro precisa de uma fonte online, ou do arquivo de novo.</p>',
    '<p>This book is covered by a preservation commitment on this shelf, so it cannot be removed while that commitment is active. The protection exists so a book this shelf promised to keep never goes away by accident.</p>': '<p>Este livro está coberto por um compromisso de preservação nesta prateleira, então não pode ser removido enquanto esse compromisso estiver ativo. A proteção existe para um livro que esta prateleira prometeu guardar nunca sumir por acidente.</p>',
    '<p>You have not removed any book or article. Removing one is local and reversible, and it would wait here to come back.</p>': '<p>Você não removeu nenhum livro nem artigo. Remover é local e tem volta, e o que você remover esperaria aqui para voltar.</p>',
    '<p class="meta">These books and articles are off your shelf, and they do not come back on their own — each one only returns if you ask. A classic that ships with the LIV returns at once; any other book or article is allowed again and its copy returns from a source online, or the file again.</p>': '<p class="meta">Estes livros e artigos estão fora da sua prateleira, e eles não voltam sozinhos — cada um só volta se você pedir. Um clássico que vem com o LIV volta na hora; qualquer outro livro ou artigo volta a ser permitido, e a cópia dele retorna de uma fonte online, ou do arquivo de novo.</p>',
    '<h2>Taking a book off your shelf</h2><p>No delete switch means nobody can erase a book from every shelf — your own shelf is yours. Open the book and choose Remove from my shelf: the copy on this computer goes, the catalog record stays, it does not come back on its own or behind your back, and Books and articles you removed is the way back.</p>': '<h2>Tirar um livro da sua prateleira</h2><p>Não haver botão de apagar significa que ninguém apaga um livro de todas as prateleiras — a sua prateleira é sua. Abra o livro e escolha Remover da minha prateleira: a cópia neste computador sai, o registro no catálogo fica, ele não volta sozinho nem escondido, e Livros e artigos que você removeu é o caminho de volta.</p>',
    # Blocking a curator: confirmation, the blocked list, the way back
    "that is this shelf's own curator key; blocking it would purge your own catalog, so this shelf refuses": 'essa é a chave de curador da sua própria prateleira; bloquear ela expurgaria o seu próprio catálogo, então esta prateleira recusa',
    "that is this shelf's own curator key; you cannot follow yourself": 'essa é a chave de curador da sua própria prateleira; você não pode seguir a si mesmo',
    '<h1>Block this curator?</h1>': '<h1>Bloquear este curador?</h1>',
    'Block this curator?': 'Bloquear este curador?',
    'Back': 'Voltar',
    "<p>That is <strong>this shelf's own curator key</strong> — the key that signs your articles, books and comments here. Blocking it would purge your own catalog, so this shelf refuses, and nothing was changed.</p>": '<p>Essa é <strong>a chave de curador da sua própria prateleira</strong> — a chave que assina os seus artigos, livros e comentários aqui. Bloquear ela expurgaria o seu próprio catálogo, então esta prateleira recusa, e nada foi mudado.</p>',
    '<p>This curator is already blocked on this shelf, so there is nothing new to block. You can see the block — and undo it — in <a href="/blocked">Curators you blocked</a>.</p>': '<p>Este curador já está bloqueado nesta prateleira, então não há nada novo para bloquear. Você pode ver o bloqueio — e desfazer ele — em <a href="/blocked">Curadores que você bloqueou</a>.</p>',
    "Right now, blocking removes from this shelf's catalog {0} [[0:catalog record|catalog records]] signed by this key, {1} [[1:collection|collections]] and {2} [[2:signed note|signed notes]] (comments, reviews and likes, including likes withdrawn). {3} [[3:work|works]] [[3:leaves|leave]] this shelf's catalog, because no other curator's record names [[3:it|them]] here.": 'Agora, bloquear tira do catálogo desta prateleira {0} [[0:registro|registros]] [[0:assinado|assinados]] por esta chave, {1} [[1:coleção|coleções]] e {2} [[2:nota assinada|notas assinadas]] (comentários, resenhas e curtidas, incluindo curtidas desfeitas). {3} [[3:obra|obras]] [[3:sai|saem]] do catálogo desta prateleira, porque nenhum registro de outro curador nomeia [[3:ela|elas]] aqui.',
    '{0} [[0:complete copy|complete copies]] already on this computer [[0:stays|stay]] on the disk — blocking erases no book bytes — but without a catalog record [[0:it does|they do]] not show on your shelf listings.': '{0} [[0:cópia completa|cópias completas]] já neste computador [[0:fica|ficam]] no disco — bloquear não apaga os bytes de nenhum livro — mas, sem registro no catálogo, [[0:ela não aparece|elas não aparecem]] nas listas da sua prateleira.',
    '<p>Blocking erases no complete book copy on this computer.</p>': '<p>Bloquear não apaga nenhuma cópia completa de livro neste computador.</p>',
    '{0} unfinished [[0:download|downloads]] that no remaining record vouches for will be dropped, with the pieces only [[0:it was|they were]] holding.': '{0} [[0:download inacabado|downloads inacabados]] que nenhum registro restante sustenta [[0:será descartado|serão descartados]], com os pedaços que só [[0:ele segurava|eles seguravam]].',
    '<p>You follow this curator; blocking ends that too.</p>': '<p>Você segue este curador; bloquear encerra isso também.</p>',
    "<p>Works another curator also catalogued stay, under that curator's record. This is local to this shelf only: no other shelf is touched, nothing is published, and later syncs and imports here refuse this key's material. It blocks a key, not a person — the same person can mint a new key.</p>": '<p>Obras que outro curador também catalogou ficam, sob o registro desse curador. Isto é só nesta prateleira: nenhuma outra prateleira é tocada, nada é publicado, e sincronizações e importações futuras aqui recusam o material desta chave. Bloqueia uma chave, não uma pessoa — a mesma pessoa pode criar uma chave nova.</p>',
    '<p>You can undo the block any time in <a href="/blocked">Curators you blocked</a>, but unblocking does not bring the removed material back by itself: it only returns if a future sync or import finds a shelf that still has it. With the network off, nothing returns.</p>': '<p>Você pode desfazer o bloqueio quando quiser, em <a href="/blocked">Curadores que você bloqueou</a>, mas desbloquear não traz de volta sozinho o material removido: ele só volta se uma sincronização ou importação futura encontrar uma prateleira que ainda tenha ele. Com a rede desligada, nada volta.</p>',
    'Yes, block this curator': 'Sim, bloquear este curador',
    'Cancel — keep this curator': 'Cancelar — ficar com este curador',
    '<h1>Curators you blocked</h1>': '<h1>Curadores que você bloqueou</h1>',
    'Curators you blocked': 'Curadores que você bloqueou',
    'Curators you blocked ({0})': 'Curadores que você bloqueou ({0})',
    'go to the first page of the blocked curators': 'ir para a primeira página dos curadores bloqueados',
    '<p>You have not blocked any curator. Blocking a curator is local to this shelf — their records, collections and notes leave this catalog, no other shelf is touched — and anyone you block would wait here, where you can undo it.</p>': '<p>Você não bloqueou nenhum curador. Bloquear um curador é só nesta prateleira — os registros, as coleções e as notas dele saem deste catálogo, nenhuma outra prateleira é tocada — e quem você bloquear esperaria aqui, onde você pode desfazer.</p>',
    '<p class="meta">These keys are refused on this shelf: later syncs and imports do not accept their material here, and no other shelf is affected. Unblocking lets this shelf accept a key again, but the material removed when you blocked it does not come back by itself — it only returns if a future sync or import finds a shelf that still has it. With the network off, nothing returns.</p>': '<p class="meta">Estas chaves são recusadas nesta prateleira: sincronizações e importações futuras não aceitam o material delas aqui, e nenhuma outra prateleira é afetada. Desbloquear faz esta prateleira aceitar uma chave de novo, mas o material removido quando você bloqueou não volta sozinho — ele só volta se uma sincronização ou importação futura encontrar uma prateleira que ainda tenha ele. Com a rede desligada, nada volta.</p>',
    'Showing {0}–{1} of {2} blocked [[2:curator|curators]] (page {3} of {4}).': 'Mostrando {0}–{1} de {2} [[2:curador bloqueado|curadores bloqueados]] (página {3} de {4}).',
    "<strong>this shelf's own key</strong> — it should not be blocked; unblock it so this shelf accepts your own material again": '<strong>a chave da sua própria prateleira</strong> — ela não devia estar bloqueada; desbloqueie para esta prateleira aceitar o seu próprio material de novo',
    'Unblock': 'Desbloquear',
    '<p class="meta">This is this shelf\'s own curator key, so there is no Follow or Block here.': '<p class="meta">Esta é a chave de curador da sua própria prateleira, então aqui não há Seguir nem Bloquear.',
    # A non-book file asks first; honest formats; human refusals
    '<p><label>Book file (EPUB, PDF, TXT, MD, or another book or document format)<br>': '<p><label>Arquivo do livro (EPUB, PDF, TXT, MD, ou outro formato de livro ou documento)<br>',
    'Up to {0} MiB per book on this page. A bigger file does not enter here: bring a smaller copy of it (a compressed PDF, for example), and the Help page keeps the path for whoever operates a shelf themselves. A file that is not a known book or document format — a program, an archive — is never taken in silence either: LIV asks you to confirm it separately first. ': 'Até {0} MiB por livro nesta página. Um arquivo maior não entra aqui: traga uma cópia menor dele (um PDF compactado, por exemplo), e a página de Ajuda guarda o caminho de quem opera a própria prateleira. Um arquivo que não é formato conhecido de livro ou documento — um programa, um pacote compactado — também nunca entra em silêncio: o LIV pede para você confirmar separadamente antes. ',
    'that file is larger than {0} MiB, the limit of this page, so nothing was added. Bring a smaller copy of it (a compressed PDF, for example); the Help page keeps the path for whoever operates a shelf themselves': 'esse arquivo é maior que {0} MiB, o limite desta página, então nada foi adicionado. Traga uma cópia menor dele (um PDF compactado, por exemplo); a página de Ajuda guarda o caminho de quem opera a própria prateleira',
    'that file is too large for this page (over {0} MiB), so nothing was added. Bring a smaller copy of it (a compressed PDF, for example); the Help page keeps the path for whoever operates a shelf themselves': 'esse arquivo é grande demais para esta página (mais de {0} MiB), então nada foi adicionado. Traga uma cópia menor dele (um PDF compactado, por exemplo); a página de Ajuda guarda o caminho de quem opera a própria prateleira',
    'no stated format — not a known book format': 'sem formato declarado — não é um formato de livro conhecido',
    '.{0} — not a known book format': '.{0} — não é um formato de livro conhecido',
    'the starting year': 'o ano inicial',
    'the ending year': 'o ano final',
    'page': 'o número da página',
    'reading_page': 'o número da página de continuar lendo',
    'want_page': 'o número da página de quero ler',
    'finished_page': 'o número da página de terminados',
    'editions_page': 'o número da página das edições',
    'similar_page': 'o número da página das obras parecidas',
    'collections_page': 'o número da página das coleções',
    'This is not a book format': 'Isto não é um formato de livro',
    '<h1>This is not a book format — keep it anyway?</h1>': '<h1>Isto não é um formato de livro — guardar mesmo assim?</h1>',
    'This file looks like a program, not a book.': 'Este arquivo parece um programa, não um livro.',
    'This file is an archive (a packed file), not a book.': 'Este arquivo é um pacote compactado, não um livro.',
    'This file is not a known book or document format.': 'Este arquivo não é um formato conhecido de livro ou documento.',
    'Nothing was added yet. LIV cannot open this file here and never runs it; if you keep it, it is signed onto your shelf under its real format, other shelves may replicate it when the network is on, and downloading it brings back a plain .bin attachment, never a file that opens by itself. If you picked the wrong file, go back and pick the book instead — nothing is lost.': 'Nada foi adicionado ainda. O LIV não abre este arquivo aqui e nunca executa ele; se você guardar, ele é assinado na sua prateleira com o formato de verdade, outras prateleiras podem replicar ele quando a rede estiver ligada, e o download traz um anexo .bin simples, nunca um arquivo que se abre sozinho. Se você escolheu o arquivo errado, volte e escolha o livro — nada se perde.',
    '<p class="meta">Everything you typed is above, untouched, and the file itself is kept on this machine for a few minutes so you do not have to pick it again.</p>': '<p class="meta">Tudo o que você digitou está acima, sem tocar, e o arquivo em si fica guardado nesta máquina por alguns minutos, para você não precisar escolher ele de novo.</p>',
    'I know this file is not a known book format and I want to keep it on my shelf anyway': 'Sei que este arquivo não é um formato de livro conhecido e quero guardá-lo na minha prateleira mesmo assim',
    'Keep this file anyway': 'Guardar este arquivo mesmo assim',
    'Cancel — pick another file': 'Cancelar — escolher outro arquivo',
    'the file you picked': 'o arquivo que você escolheu',
    'tick the box if you really want to keep this file — nothing was added': 'marque a caixa se você quer mesmo guardar este arquivo — nada foi adicionado',
    '<p>The file kept for confirmation was already used, or it expired, so nothing was added now. If you still want it on your shelf, pick it again on the Add a book page.</p>': '<p>O arquivo guardado para confirmação já foi usado, ou venceu, então nada foi adicionado agora. Se você ainda quer ele na sua prateleira, escolha ele de novo na página Adicionar um livro.</p>',
    'This form no longer counts': 'Este formulário não vale mais',
    '<h1>This form no longer counts</h1>': '<h1>Este formulário não vale mais</h1>',
    '<p>LIV refused this form because it is not one this shelf handed out just now — the page may be old (LIV was closed and reopened since), or another page tried to send it. Nothing was changed. Open the page again from here and try once more; what you had typed in the old page is not kept.</p>': '<p>O LIV recusou este formulário porque ele não é um que esta prateleira entregou agora — a página pode ser antiga (o LIV foi fechado e reaberto desde então), ou outra página tentou enviar ele. Nada foi mudado. Abra a página de novo a partir daqui e tente outra vez; o que você tinha digitado na página antiga não fica guardado.</p>',
    'This address is not your shelf': 'Este endereço não é a sua prateleira',
    '<h1>This address is not your shelf</h1>': '<h1>Este endereço não é a sua prateleira</h1>',
    '<p>LIV only answers at its own address on this machine, so another site cannot read your shelf through your browser. Nothing was shown and nothing was changed. Open LIV the way you usually do — its own window or icon — and your shelf is there.</p>': '<p>O LIV só responde no endereço dele nesta máquina, para outro site não conseguir ler a sua prateleira pelo seu navegador. Nada foi mostrado e nada foi mudado. Abra o LIV do jeito de sempre — a janela ou o ícone dele — e a sua prateleira está lá.</p>',
    'The local trash holds {0} in all on this computer; that space is only freed by deleting a copy for good.': 'A lixeira local guarda {0} ao todo neste computador; esse espaço só é liberado apagando uma cópia de vez.',
    'Whoever catalogued it declared that format, and a declaration can be wrong — so this is a question before downloading, not a guarantee about what the file really is. LIV cannot open it here and never runs it; downloading brings a plain .bin attachment, never a file that opens by itself. It also never arrives by itself: no automatic sync downloads a declared non-book, not even from a curator you follow. Download it only if you know what it is and want it anyway.': 'Quem catalogou declarou esse formato, e uma declaração pode estar errada — então isto é uma pergunta antes de baixar, não uma garantia sobre o que o arquivo realmente é. O LIV não consegue abrir ele aqui e nunca executa; baixar traz um anexo .bin simples, nunca um arquivo que se abre sozinho. Ele também nunca chega sozinho: nenhuma sincronização automática baixa um não-livro declarado, nem de um curador que você segue. Baixe só se você sabe o que é e quer mesmo assim.',
    'I know this is not a known book format and I want to download it from the network anyway': 'Sei que isto não é um formato de livro conhecido e quero baixar da rede mesmo assim',
    'Download this file anyway': 'Baixar este arquivo mesmo assim',
    'tick the box if you really want to download this file — nothing was downloaded': 'marque a caixa se você quer mesmo baixar este arquivo — nada foi baixado',
    'available on the network — not a book; downloading asks first': 'disponível na rede — não é um livro; baixar pede confirmação antes',
    'Other files (not books)': 'Outros arquivos (não são livros)',
    "<p>With the network on, the signed catalog published with the LIV site is also checked once per sync round, so your IP address also reaches the site's host each round. New books found there are only listed on the channel page; downloading one stays your click, unless you switched on automatic download there.</p>": '<p>Com a rede ligada, o catálogo assinado publicado junto do site do LIV também é verificado uma vez por rodada de sincronização, então o seu endereço IP também chega ao hospedeiro do site a cada rodada. Livros novos encontrados lá só aparecem listados na página do canal; baixar um deles continua sendo o seu clique, a menos que você tenha ligado o download automático lá.</p>',
    '<p><strong>There is no living network of volunteers yet.</strong> The software knows how to find other shelves, but few people may be running one, so you may find nobody at first. That is expected while the network is starting, not a sign that something broke — you may be one of the first shelves. Inviting someone, or adding a shelf address by hand below, is how it starts.</p>': '<p><strong>Ainda não existe uma rede viva de voluntários.</strong> O software sabe encontrar outras prateleiras, mas pode haver pouca gente com uma ligada, então você pode não encontrar ninguém no começo. Isso é esperado enquanto a rede está nascendo, não sinal de que algo quebrou — você pode ser uma das primeiras prateleiras. Convidar alguém, ou adicionar o endereço de uma prateleira na mão aqui embaixo, é como ela começa.</p>',
    '<p>Once you switch it on, it stays on the next times you open the LIV, until you switch it off here. And one thing never downloads by itself: a file declared in a format that is not a known book format — a program, say. Its catalog record may arrive, but its bytes only come after you confirm on its page, even if it comes from a curator you follow.</p>': '<p>Depois que você liga, fica ligado nas próximas vezes que você abrir o LIV, até você desligar aqui. E uma coisa nunca baixa sozinha: um arquivo declarado num formato que não é formato conhecido de livro — um programa, por exemplo. A ficha dele no catálogo pode chegar, mas os arquivos só vêm depois que você confirmar na página dele, mesmo que venha de um curador que você segue.</p>',
    '<p><strong>Nobody found yet.</strong> That is expected while there is no living network of volunteers: this shelf is on and looking, and it will keep looking each round. Invite someone or add a shelf address by hand below to meet a first shelf.</p>': '<p><strong>Ninguém encontrado ainda.</strong> Isso é esperado enquanto ainda não existe uma rede viva de voluntários: esta prateleira está ligada e procurando, e continua procurando a cada rodada. Convide alguém ou adicione o endereço de uma prateleira na mão aqui embaixo para encontrar a primeira.</p>',
    ' Nobody found yet — expected while the network is starting.': ' Ninguém encontrado ainda — esperado enquanto a rede está nascendo.',
    'Downloaded from the network and verified against its fingerprint. It is on your shelf now; LIV never runs it, and downloading it here brings a plain .bin attachment.': 'Baixado da rede e conferido pela impressão digital. Agora está na sua prateleira; o LIV nunca executa, e baixar ele aqui traz um anexo .bin simples.',
    # A work of yours, or one in the public domain; article files;
    # rendered Markdown; human language and document words
    '<p class="rights-note"><strong>A work of yours, or one in the public domain.</strong> Your own book or article belongs here in any format — PDF, EPUB, TXT, or MD — under the license you state below. Someone else\'s work only if it is in the public domain — a modern translation or a modern editor\'s notes can still be protected even when the original work is not. Writing directly, without a file, is on the <a href="/write">Write</a> page. The license you state below is your signed claim about the rights, and other shelves judge it for themselves.</p>': '<p class="rights-note"><strong>Obra sua, ou de domínio público.</strong> O seu próprio livro ou artigo entra aqui em qualquer formato — PDF, EPUB, TXT ou MD — com a licença que você declarar abaixo. Obra de outra pessoa, só se for de domínio público — uma tradução moderna ou as notas de um editor moderno podem continuar protegidas mesmo quando a obra original não está. Escrever direto, sem arquivo, é na página <a href="/write">Escrever</a>. A licença que você declara abaixo é a sua declaração assinada sobre os direitos, e as outras prateleiras julgam por si mesmas.</p>',
    'Add a work of yours, or one in the public domain — the license field is your signed claim about the rights, and other shelves judge it for themselves.</p>': 'Adicione obra sua, ou de domínio público — o campo de licença é a sua declaração assinada sobre os direitos, e as outras prateleiras julgam por si mesmas.</p>',
    '<p class="meta">The license is your signed claim, and other shelves judge it for themselves. Rich formats (EPUB, PDF) enter through Add a book instead — your own work, or one in the public domain, there too.</p>': '<p class="meta">A licença é a sua declaração assinada, e as outras prateleiras julgam por si mesmas. Formatos ricos (EPUB, PDF) entram por Adicionar um livro — lá também, obra sua, ou de domínio público.</p>',
    'state the license / rights before this book is signed onto your shelf — for example, that it is your own work under the license you name, or that it is in the public domain and why. The license you type is your signed claim, so it cannot be left blank; nothing was added.': 'diga a licença / os direitos antes de este livro ser assinado na sua prateleira — por exemplo, que é obra sua com a licença que você nomear, ou que ele está em domínio público e por quê. A licença que você digita é a sua declaração assinada, então ela não pode ficar em branco; nada foi adicionado.',
    'that text is {0} characters; the Write page takes up to {1}. Publish it as a file through Add a book instead — your own work belongs there in any format, as a book or an article': 'esse texto tem {0} caracteres; a página Escrever aceita até {1}. Publique ele como arquivo por Adicionar um livro — obra sua entra lá em qualquer formato, como livro ou como artigo',
    '<p class="meta">An article file lands under its own tab, with likes and a comment box, exactly like one written here. A Word or ODT document (DOCX, ODT) is kept and signed like any work, but it does not open here inside yet — to read it in LIV, export it as PDF or EPUB first.</p>': '<p class="meta">Um artigo em arquivo cai na aba dele, com curtidas e caixa de comentários, igual a um escrito aqui. Um documento do Word ou ODT (DOCX, ODT) fica guardado e assinado como qualquer obra, mas ainda não abre aqui dentro — para ler no LIV, exporte em PDF ou EPUB antes.</p>',
    '<p><strong>Kept, but it does not open here inside yet.</strong> LIV does not read Word or ODT documents in place. Download the verified copy to open it in your word processor, or export it as PDF or EPUB and add that copy to read it here.</p>': '<p><strong>Guardado, mas ainda não abre aqui dentro.</strong> O LIV ainda não lê documentos do Word ou ODT no lugar. Baixe a cópia verificada para abrir no seu editor de texto, ou exporte em PDF ou EPUB e adicione essa cópia para ler aqui.</p>',
    "that language does not work: write a code like pt, pt-BR, en, or es, or the language's name, like português — so the catalog can find the work by language later": 'esse idioma não serve: escreva um código como pt, pt-BR, en ou es, ou o nome do idioma, como português — assim o catálogo acha a obra pelo idioma depois',
    'Image (not loaded)': 'Imagem (não carregada)',
    'Footnotes': 'Notas de rodapé',
    '<p class="meta">This Markdown work is too large to show with formatting here, so it reads as plain text, whole, in parts. The verified download is the exact file.</p>': '<p class="meta">Esta obra em Markdown é grande demais para mostrar com formatação aqui, então ela lê em texto puro, inteira, em partes. O download verificado é o arquivo exato.</p>',
    # Your own collections in the window; a search with no
    # matches leads somewhere instead of ending
    '<h1>Edit your collection</h1>': '<h1>Editar sua coleção</h1>',
    '<h1>Create your collection</h1>': '<h1>Criar sua coleção</h1>',
    'Edit your collection': 'Editar sua coleção',
    'Create your collection': 'Criar sua coleção',
    'Create your own collection': 'Criar uma coleção sua',
    'create your own collection': 'crie uma coleção sua',
    '<h2>Your collections</h2>': '<h2>Suas coleções</h2>',
    'Cancel': 'Cancelar',
    'Collection name': 'Nome da coleção',
    'Description (optional)': 'Descrição (opcional)',
    'Works in this collection': 'Obras nesta coleção',
    'Create the collection': 'Criar a coleção',
    'Save as a new version': 'Salvar como nova versão',
    'Edit this collection': 'Editar esta coleção',
    'Back to the collection': 'Voltar para a coleção',
    'New collection with this work': 'Nova coleção com esta obra',
    'Add to this collection': 'Adicionar a esta coleção',
    'Take it out': 'Tirar dela',
    'this work is in it': 'esta obra está nela',
    'this work is not in it': 'esta obra não está nela',
    'not kept here yet': 'ainda não guardada aqui',
    'yours': 'sua',
    'you follow it': 'você segue',
    'starter, kept by LIV': 'inicial, mantida pelo LIV',
    'Stop following': 'Parar de seguir',
    'Follow and keep this collection': 'Seguir e guardar esta coleção',
    'Search inside the books kept here': 'Buscar dentro dos livros guardados aqui',
    '<p class="meta">A collection is signed with this shelf\'s key. With the network off it stays only here; if you connect, shelves that sync with you may copy it, name and list included — so name it like something you would hand to another reader. Saving an edit signs a new version; older versions stay as history, and a signed list that already travelled cannot be called back, which is why there is no delete button.</p>': '<p class="meta">Uma coleção é assinada com a chave desta prateleira. Com a rede desligada, ela fica só aqui; se você conectar, prateleiras que sincronizarem com você podem copiar ela, nome e lista incluídos — então dê um nome como algo que você entregaria a outro leitor. Salvar uma edição assina uma nova versão; as versões antigas ficam no histórico, e uma lista assinada que já viajou não pode ser chamada de volta, e é por isso que não há botão de excluir.</p>',
    "You follow this collection. When this shelf syncs, it brings and keeps the current version's works, and a followed work cannot be removed here by accident. Following is only on this shelf — never published — and it switches no network on by itself. Stopping deletes nothing already kept.": 'Você segue esta coleção. Quando esta prateleira sincronizar, ela traz e guarda as obras da versão atual, e uma obra seguida não pode ser removida aqui por acidente. Seguir é só nesta prateleira — nunca é publicado — e não liga rede nenhuma sozinho. Parar de seguir não apaga nada já guardado.',
    "Following keeps this list's works here: when this shelf syncs, it brings and keeps the current version's works, updates included, and a followed work cannot be removed here by accident while you follow it. It is only on this shelf, downloads nothing by itself, and switches no network on — with the network off, it simply waits. Space limits and a blocked curator still win.": 'Seguir guarda as obras desta lista aqui: quando esta prateleira sincronizar, ela traz e guarda as obras da versão atual, atualizações incluídas, e uma obra seguida não pode ser removida aqui por acidente enquanto você seguir a coleção. É só nesta prateleira, não baixa nada sozinho e não liga rede nenhuma — com a rede desligada, simplesmente espera. Limites de espaço e um curador bloqueado continuam vencendo.',
    '<p>That commitment is a collection you follow here. To remove this work, first stop following that collection in <a href="/collections">Collections</a> — stopping deletes nothing by itself.</p>': '<p>Esse compromisso é uma coleção que você segue aqui. Para remover esta obra, primeiro pare de seguir essa coleção em <a href="/collections">Coleções</a> — parar de seguir não apaga nada sozinho.</p>',
    "this shelf's signing key was revoked or replaced, so nothing new can be signed with it — nothing was changed": 'a chave de assinatura desta prateleira foi revogada ou substituída, então nada novo pode ser assinado com ela — nada foi mudado',
    'give the collection a name — nothing was signed': 'dê um nome à coleção — nada foi assinado',
    'that name is longer than {0} characters; shorten it — nothing was signed': 'esse nome tem mais de {0} caracteres; encurte ele — nada foi assinado',
    'that is the name of the starter collection LIV itself keeps, so a collection of your own needs another name — nothing was signed': 'esse é o nome da coleção inicial que o próprio LIV mantém, então uma coleção sua precisa de outro nome — nada foi assinado',
    'that description is longer than {0} characters; shorten it — nothing was signed': 'essa descrição tem mais de {0} caracteres; encurte ela — nada foi assinado',
    'this form carries at most {0} works at a time; the rest can join one at a time from their own pages — nothing was signed': 'este formulário leva no máximo {0} obras por vez; o resto pode entrar uma a uma, pelas páginas delas — nada foi assinado',
    'one of those works is not on this shelf, so it cannot enter the collection from here — nothing was signed. Open the form again and pick from the works it lists': 'uma dessas obras não está nesta prateleira, então ela não pode entrar na coleção por aqui — nada foi assinado. Abra o formulário de novo e escolha entre as obras que ele lista',
    'this collection was signed by someone else, so only they can change it. You can follow it, or create a collection of your own — nothing was changed': 'esta coleção foi assinada por outra pessoa, então só ela pode mudar a lista. Você pode seguir a coleção, ou criar uma sua — nada foi mudado',
    'this is the starter collection LIV itself keeps up to date, so it is not edited here — the next stocking would undo the change. Create a collection of your own instead; nothing was changed': 'esta é a coleção inicial que o próprio LIV mantém atualizada, então ela não é editada aqui — o próximo abastecimento desfaria a mudança. Crie uma coleção sua; nada foi mudado',
    'This is the starter collection LIV itself keeps up to date, so it is not edited here. A list of your own is yours to change:': 'Esta é a coleção inicial que o próprio LIV mantém atualizada, então ela não é editada aqui. Uma lista sua é sua para mudar:',
    'this collection is forked: two signed versions claim to be the newest, so no edit can land on top of it. Create a new collection instead — nothing was changed': 'esta coleção está bifurcada: duas versões assinadas dizem ser a mais nova, então nenhuma edição pode entrar por cima dela. Crie uma coleção nova — nada foi mudado',
    'that is an older version of the collection. Edit the current version instead, so nothing newer is quietly undone — nothing was changed': 'essa é uma versão antiga da coleção. Edite a versão atual, para nada mais novo ser desfeito em silêncio — nada foi mudado',
    'unknown collection action': 'ação de coleção desconhecida',
    'this collection is yours, so there is nothing to follow — edit it instead. Nothing was changed': 'esta coleção é sua, então não há o que seguir — edite ela. Nada foi mudado',
    'this collection is forked: two signed versions claim to be the newest, so following it would keep nothing until its curator resolves it — nothing was changed': 'esta coleção está bifurcada: duas versões assinadas dizem ser a mais nova, então seguir ela não guardaria nada até o curador resolver — nada foi mudado',
    'that is an older version of the collection. Follow the current version instead — nothing was changed': 'essa é uma versão antiga da coleção. Siga a versão atual — nada foi mudado',
    'Following is not offered while the list is forked: it would keep nothing until its curator resolves it.': 'Seguir não é oferecido enquanto a lista está bifurcada: não guardaria nada até o curador resolver.',
    '<p class="meta">You have no collection of your own yet. A collection is your signed list of works — favorites, a course, a town\'s banned books.</p>': '<p class="meta">Você ainda não tem uma coleção sua. Uma coleção é a sua lista assinada de obras — favoritos, um curso, os livros proibidos de uma cidade.</p>',
    "<p>This collection is empty for now. Works can join from the edit page or from each work's own page.</p>": '<p>Esta coleção está vazia por enquanto. As obras podem entrar pela página de edição ou pela página de cada obra.</p>',
    '<p>This collection is empty for now.</p>': '<p>Esta coleção está vazia por enquanto.</p>',
    "<p>No books are kept on this shelf yet. You can create the collection empty now and add works later, from each work's own page.</p>": '<p>Nenhum livro está guardado nesta prateleira ainda. Você pode criar a coleção vazia agora e adicionar obras depois, pela página de cada obra.</p>',
    "<p>No books are kept on this shelf yet, and this collection lists none. Works can join later, from each work's own page.</p>": '<p>Nenhum livro está guardado nesta prateleira ainda, e esta coleção não lista nenhum. As obras podem entrar depois, pela página de cada obra.</p>',
    '<p>No collections on this shelf yet. Create one of your own above, or bring works here first — see <a href="/help">help</a> for the ways works get here.</p>': '<p>Ainda não há coleções nesta prateleira. Crie uma sua aqui em cima, ou traga obras para cá primeiro — veja a <a href="/help">ajuda</a> para os jeitos de as obras chegarem aqui.</p>',
    'This collection lists {0} works — too many to tick and untick on one page, so this form changes only the name and the description and keeps every listed work exactly. Works join or leave one at a time from their own pages.': 'Esta coleção lista {0} obras — obras demais para marcar e desmarcar numa página só, então este formulário muda só o nome e a descrição e guarda cada obra listada exatamente. As obras entram ou saem uma a uma, pelas páginas delas.',
    'This collection is yours. Editing signs a new version — emptying it included — and older versions stay as history. There is no delete: a signed list that already travelled to another shelf cannot be called back.': 'Esta coleção é sua. Editar assina uma nova versão — esvaziar ela incluído — e as versões antigas ficam no histórico. Não há excluir: uma lista assinada que já viajou para outra prateleira não pode ser chamada de volta.',
    'Showing the first {0} of your {1} collections, by name.': 'Mostrando as primeiras {0} das suas {1} coleções, por nome.',
    '{0} more [[0:work|works]] kept here [[0:does|do]] not fit on this page; every work already in the collection is shown, and the rest can join one at a time from their own pages.': 'Mais {0} [[0:obra guardada|obras guardadas]] aqui não [[0:cabe|cabem]] nesta página; cada obra que já está na coleção aparece, e o resto pode entrar uma a uma, pelas páginas delas.',
    'Tick what belongs in the list. An empty collection is fine too — works can join later, from their own pages.': 'Marque o que pertence à lista. Uma coleção vazia também serve — as obras podem entrar depois, pelas páginas delas.',
    'that collection is not on this shelf — nothing was changed': 'essa coleção não está nesta prateleira — nada foi mudado',
    'the collection could not be saved on this computer — the disk may be full or not writable. Free some space and try again': 'a coleção não pôde ser salva neste computador — o disco pode estar cheio ou sem permissão de escrita. Libere espaço e tente de novo',
    'That phrase may be inside a book you already keep here — the catalog search above only reads titles, authors, and tags.': 'Essa frase pode estar dentro de um livro que você já guarda aqui — a busca de catálogo aqui em cima só lê títulos, autores e etiquetas.',
    'Those words may be inside a book you already keep here — the catalog search above only reads titles, authors, and tags.': 'Essas palavras podem estar dentro de um livro que você já guarda aqui — a busca de catálogo aqui em cima só lê títulos, autores e etiquetas.',
    'The filters above narrow the catalog only, so they do not travel into the books.': 'Os filtros aqui em cima estreitam só o catálogo, então eles não vão para dentro dos livros.',
    'This shelf keeps no books yet. The starter works already come with LIV — nothing is downloaded — and anything you removed stays removed.': 'Esta prateleira ainda não guarda nenhum livro. As obras iniciais já vêm com o LIV — nada é baixado — e o que você removeu continua removido.',
    "Your collection was signed with this shelf's key and is here. With the network off it stays only on this shelf.": 'Sua coleção foi assinada com a chave desta prateleira e está aqui. Com a rede desligada, ela fica só nesta prateleira.',
    'Saved as the newest signed version. Older versions stay in the history below.': 'Salva como a versão assinada mais nova. As versões antigas ficam no histórico aqui embaixo.',
    'You follow this collection now. Nothing was downloaded and no network was switched on; the next syncs bring and keep its works.': 'Agora você segue esta coleção. Nada foi baixado e rede nenhuma foi ligada; as próximas sincronizações trazem e guardam as obras dela.',
    'You no longer follow this collection. Nothing already kept was deleted.': 'Você não segue mais esta coleção. Nada já guardado foi apagado.',
    'Added to your collection, as its newest signed version.': 'Adicionada à sua coleção, como a versão assinada mais nova dela.',
    'Taken out of your collection, as its newest signed version. The book itself stays on your shelf.': 'Tirada da sua coleção, como a versão assinada mais nova dela. O livro em si continua na sua prateleira.',
    'this shelf refused the collection (blocked curator key, or the fields failed validation)': 'esta prateleira recusou a coleção (chave de curador bloqueada, ou os campos não passaram na validação) — nada foi assinado',
    'this shelf refused the update (blocked curator key, or the fields failed validation)': 'esta prateleira recusou a atualização (chave de curador bloqueada, ou os campos não passaram na validação) — nada foi mudado',
    'too many pledges (cap 1000)': 'esta prateleira já segue coleções demais (limite de 1.000); pare de seguir uma primeiro — nada foi mudado',
    '{0} (continued)': '{0} (continuação)',
    'added': 'adicionado',
    'already here': 'já estava aqui',
    'refused': 'recusado',
    'Your files, one by one': 'Seus arquivos, um a um',
    '<h1>Your files, one by one</h1>': '<h1>Seus arquivos, um a um</h1>',
    'Add these files to my shelf': 'Adicionar estes arquivos à minha prateleira',
    'Add more files': 'Adicionar mais arquivos',
    'choose the book files first': 'escolha os arquivos dos livros primeiro',
    'too many files in one batch: at most {0} at a time, so nothing was added. Bring the rest in another batch': 'arquivos demais num lote só: no máximo {0} por vez, então nada foi adicionado. Traga o resto em outro lote',
    'too many files in one batch: at most 50 at a time, so nothing was added. Bring the rest in another batch': 'arquivos demais num lote só: no máximo 50 por vez, então nada foi adicionado. Traga o resto em outro lote',
    'state the license / rights for the batch before anything is signed — it is your signed claim about every file that enters, so it cannot be left blank; nothing was added': 'declare a licença / os direitos do lote antes de qualquer coisa ser assinada — é a sua declaração assinada sobre cada arquivo que entra, então não pode ficar em branco; nada foi adicionado',
    'tick the box saying the license is your signed claim about every file in the batch — nothing was added. Works under different rights belong in different batches': 'marque a caixa dizendo que a licença é a sua declaração assinada sobre cada arquivo do lote — nada foi adicionado. Obras sob direitos diferentes pertencem a lotes diferentes',
    'only EPUB, PDF, TXT, or MD files enter in a batch; add this one singly, where you can say what it is': 'só arquivos EPUB, PDF, TXT ou MD entram em lote; adicione este sozinho, onde você pode dizer o que ele é',
    'larger than {0} MiB, the limit of this page; bring a smaller copy of it': 'maior que {0} MiB, o limite desta página; traga uma cópia menor dele',
    'the same bytes were already in this batch': 'os mesmos bytes já estavam neste lote',
    'already on this shelf': 'já estava nesta prateleira',
    'title and author from the file itself': 'título e autor do próprio arquivo',
    'title from the filename': 'título do nome do arquivo',
    'it states no title LIV can read, and a batch never guesses one; add it singly with a title you type': 'ele não declara nenhum título que o LIV consiga ler, e um lote nunca chuta um; adicione ele sozinho, com um título que você digite',
    'its filename yields no title; add it singly with a title you type': 'o nome do arquivo não rende título nenhum; adicione ele sozinho, com um título que você digite',
    'inside, it is not a known book format; a batch never confirms that for you — add it singly if you mean it': 'por dentro, ele não é um formato de livro conhecido; um lote nunca confirma isso por você — adicione ele sozinho se é isso mesmo que você quer',
    '{0} [[0:file|files]] added, {1} already here, {2} refused. Nothing refused was signed, and nothing already here was signed again.': '{0} [[0:arquivo adicionado|arquivos adicionados]], {1} [[1:já estava aqui|já estavam aqui]], {2} [[2:recusado|recusados]]. Nada recusado foi assinado, e nada que já estava aqui foi assinado de novo.',
    '<h2>Add several files at once</h2>': '<h2>Adicionar vários arquivos de uma vez</h2>',
    'Pick up to {0} EPUB, PDF, TXT, or MD files and they enter in one pass, with a report file by file at the end: what was added, what was already here, and what was refused and why. One bad file stops no neighbour and signs no junk. An EPUB or PDF is catalogued from the title and author it states itself — one that states no title is refused here, so add it singly above with a title you type. A TXT or MD file carries no such record, so its title is its filename, and the report says so. Any other format — a Word document, a program, an archive — never enters in a batch; add it singly above, where you can say what it is. The whole batch fits the same {1} MiB this page takes, so a very large library comes in a few batches. Nothing is uploaded to a server and no network is switched on: the files move from your browser to this shelf on this machine.': 'Escolha até {0} arquivos EPUB, PDF, TXT ou MD e eles entram numa passagem só, com um relatório arquivo a arquivo no fim: o que foi adicionado, o que já estava aqui e o que foi recusado e por quê. Um arquivo ruim não para nenhum vizinho e não assina lixo. Um EPUB ou PDF é catalogado pelo título e pelo autor que ele mesmo declara — um que não declara título é recusado aqui, então adicione ele sozinho, aqui em cima, com um título que você digite. Um arquivo TXT ou MD não carrega esse registro, então o título dele é o nome do arquivo, e o relatório diz isso. Qualquer outro formato — um documento do Word, um programa, um arquivo compactado — nunca entra em lote; adicione ele sozinho, aqui em cima, onde você pode dizer o que ele é. O lote inteiro cabe nos mesmos {1} MiB que esta página aceita, então uma biblioteca muito grande vem em alguns lotes. Nada é enviado para servidor nenhum e rede nenhuma é ligada: os arquivos vão do seu navegador para esta prateleira, nesta máquina.',
    '<p class="rights-note"><strong>One rights claim for the whole batch.</strong> The license below is signed onto every file that enters, so batch only works it truly covers — your own works under one license, or public-domain works, for example. Works under different rights belong in different batches. Rights a file states about itself are never signed in your name.</p>': '<p class="rights-note"><strong>Uma declaração de direitos para o lote inteiro.</strong> A licença aqui embaixo é assinada em cada arquivo que entra, então junte no lote só as obras que ela cobre de verdade — as suas obras sob uma licença só, ou obras em domínio público, por exemplo. Obras sob direitos diferentes pertencem a lotes diferentes. Os direitos que um arquivo declara sobre si mesmo nunca são assinados no seu nome.</p>',
    '<p><label>Book files (EPUB, PDF, TXT, or MD — pick several)<br>': '<p><label>Arquivos dos livros (EPUB, PDF, TXT ou MD — escolha vários)<br>',
    'Language for files that state none (pt, en, es, fr…)': 'Idioma para os arquivos que não declaram nenhum (pt, en, es, fr…)',
    'The license above is my signed claim about the rights of every file in this batch': 'A licença aqui em cima é a minha declaração assinada sobre os direitos de cada arquivo deste lote',
    'you already have a collection called {0} ({1} [[1:work|works]]). Nothing was signed. Give this one another name, or tick the box in the form if you really want a second collection under the same name': 'você já tem uma coleção chamada {0} ({1} [[1:obra|obras]]). Nada foi assinado. Dê outro nome a esta, ou marque a caixa no formulário se você quer mesmo uma segunda coleção com o mesmo nome',
    'I know I already have a collection called {0} ({1} [[1:work|works]]) and I really want a second one under the same name': 'Eu sei que já tenho uma coleção chamada {0} ({1} [[1:obra|obras]]) e quero mesmo uma segunda com o mesmo nome',
    'this collection was signed by someone else, so only they can continue it. You can create a collection of your own instead — nothing was changed': 'esta coleção foi assinada por outra pessoa, então só ela pode continuar a lista. Você pode criar uma coleção sua — nada foi mudado',
    'this collection is not forked, so it needs no continuation — edit its current version instead. Nothing was changed': 'esta coleção não está bifurcada, então ela não precisa de continuação — edite a versão atual dela. Nada foi mudado',
    'you already have a collection called {0}, and a continuation under the same name would be one more list to tell apart. Choose another name — nothing was signed': 'você já tem uma coleção chamada {0}, e uma continuação com o mesmo nome seria mais uma lista para diferenciar. Escolha outro nome — nada foi assinado',
    'Continue from this version': 'Continuar a partir desta versão',
    'Name of the new collection': 'Nome da coleção nova',
    'following paused': 'seguimento pausado',
    "This collection is yours, and it is forked: two signed versions claim to be the newest, as happens when the same list is edited on a second computer or a restored backup. No edit can land on top of either, and LIV will not pick a winner for you. The way out is to continue from the version you want: a new collection of yours, signed now, with this version's works in the same order and its description. Nothing is erased and the forked history stays exactly as signed; whoever followed the old list keeps what they kept, and can follow the new one if they choose. Each version's own page offers its own continuation, so open the other version from the history above if that is the one you want.": 'Esta coleção é sua, e está bifurcada: duas versões assinadas dizem ser a mais nova, como acontece quando a mesma lista é editada num segundo computador ou num backup restaurado. Nenhuma edição pode entrar por cima de nenhuma das duas, e o LIV não vai escolher uma vencedora por você. A saída é continuar a partir da versão que você quiser: uma coleção nova sua, assinada agora, com as obras desta versão na mesma ordem e a descrição dela. Nada é apagado e o histórico bifurcado fica exatamente como foi assinado; quem seguia a lista antiga guarda o que guardou, e pode seguir a nova se escolher. A página de cada versão oferece a continuação dela, então abra a outra versão pelo histórico aqui em cima se é aquela que você quer.',
    'You follow this collection, and following is paused by the fork.': 'Você segue esta coleção, e o seguimento está pausado pela bifurcação.',
    'Two signed versions claim to be the newest, so this shelf brings nothing new from the list and picks no winner. Everything already kept here stays kept. If its curator continues the list under a new collection, following that one is your choice again; until then you can simply wait, or stop following now.': 'Duas versões assinadas dizem ser a mais nova, então esta prateleira não traz nada novo da lista e não escolhe vencedora nenhuma. Tudo que já está guardado aqui continua guardado. Se o curador continuar a lista numa coleção nova, seguir aquela volta a ser escolha sua; até lá, você pode simplesmente esperar, ou parar de seguir agora.',
    'that file — or that batch together — is too large for this page (over {0} MiB), so nothing was added. Bring a smaller copy, or split the batch in two; the Help page keeps the path for whoever operates a shelf themselves': 'esse arquivo — ou esse lote inteiro — é grande demais para esta página (mais de {0} MiB), então nada foi adicionado. Traga uma cópia menor, ou divida o lote em dois; a página de Ajuda guarda o caminho de quem opera a própria prateleira',
    'this draft changed after you opened it — a newer version is kept on this machine, so nothing was overwritten, published, or discarded': 'este rascunho mudou depois que você abriu ele — uma versão mais nova está guardada nesta máquina, então nada foi sobrescrito, publicado ou descartado',
    'that draft is not on this machine — it may have been discarded or published, or the link may be old. Nothing was kept or published from it; your words are still below, and the next click keeps or publishes them as a new text': 'esse rascunho não está nesta máquina — ele pode ter sido descartado ou publicado, ou o link pode ser velho. Nada foi guardado ou publicado a partir dele; as suas palavras continuam aqui embaixo, e o próximo clique guarda ou publica elas como um texto novo',
    'Two versions, both safe.': 'Duas versões, as duas a salvo.',
    'The newer version, kept on {0}, is untouched. The words you just sent are in the form below, whole. To keep both, choose Keep as a new draft below first; then open whichever you want. Opening the newer version before that leaves the words below unsaved.': 'A versão mais nova, guardada em {0}, está intacta. As palavras que você acabou de enviar estão no formulário aqui embaixo, inteiras. Para guardar as duas, escolha Guardar como rascunho novo aqui embaixo primeiro; depois abra a que você quiser. Abrir a versão mais nova antes disso deixa as palavras aqui embaixo sem salvar.',
    'Open the newer version': 'Abrir a versão mais nova',
    '<p role="alert"><strong>This draft changed after that page was shown, so nothing was discarded.</strong> This is the version kept now — discard it only if it is really the one you mean.</p>': '<p role="alert"><strong>Este rascunho mudou depois que aquela página foi mostrada, então nada foi descartado.</strong> Esta é a versão guardada agora — descarte só se é mesmo esta que você quer descartar.</p>',
    'That draft is not on this machine — it may have been discarded or published, or the link may be old. The form below is a new text; if this machine keeps other drafts, they are listed here.': 'Esse rascunho não está nesta máquina — ele pode ter sido descartado ou publicado, ou o link pode ser velho. O formulário aqui embaixo é um texto novo; se esta máquina guarda outros rascunhos, eles estão listados aqui.',
    'Add several files at once': 'Adicionar vários arquivos de uma vez',
    'Your typed fields are still below. The browser does not keep your selection, so pick up to {0} files again — and tick the rights box again, because the next selection is a different selection from the one you declared.': 'Os campos que você digitou continuam aqui embaixo. O navegador não guarda a sua seleção, então escolha até {0} arquivos de novo — e marque a caixa de direitos de novo, porque a próxima seleção é uma seleção diferente da que você declarou.',
    'Author of all these files (optional)': 'Autor de todos estes arquivos (opcional)',
    'Year of all these files (optional)': 'Ano de todos estes arquivos (opcional)',
    'one of the shared fields is too long — the license, the author, or the tags (at most {0} tags) — so nothing was added. Shorten it and bring the batch again': 'um dos campos comuns é longo demais — a licença, o autor ou as etiquetas (no máximo {0} etiquetas) — então nada foi adicionado. Encurte ele e traga o lote de novo',
    'title and author from the file itself — the batch author did not replace them': 'título e autor do próprio arquivo — o autor do lote não substituiu os dois',
    'title from the file itself; it stated no author, so the batch author you typed was used': 'título do próprio arquivo; ele não declarou autor nenhum, então o autor do lote que você digitou foi usado',
    'title from the file itself; it stated no author': 'título do próprio arquivo; ele não declarou autor nenhum',
    'the year you typed for the batch': 'o ano que você digitou para o lote',
    'title from the filename; the batch author you typed': 'título do nome do arquivo; o autor do lote que você digitou',
    '{0} [[0:file entered|files entered]] without an author, because neither the file nor the batch named one.': '{0} [[0:arquivo entrou|arquivos entraram]] sem autor, porque nem o arquivo nem o lote nomearam um.',
    "A signed record is not edited in place, so next time type the author of all the files in the batch form; for these, publishing a new edition from each work's page is the way to name one.": 'Um registro assinado não é editado no lugar, então da próxima vez digite o autor de todos os arquivos no formulário do lote; para estes, publicar uma nova edição a partir da página de cada obra é o caminho para nomear um.',
    'the catalog fields failed validation (a field is oversized, or the title/author/tags carry control or direction-override characters); fix the fields and add the work again': 'os campos do catálogo não passaram na validação (um campo é grande demais, ou o título/autor/etiquetas carregam caracteres de controle ou de inversão de direção); conserte os campos e adicione a obra de novo',
    'Write — two versions to choose between': 'Escrever — duas versões para você escolher',
    '{0} [[0:word|words]]': '{0} [[0:palavra|palavras]]',
    'Compare the two versions': 'Compare as duas versões',
    'The words you just sent': 'As palavras que você acabou de enviar',
    'The newer version, kept on this machine': 'A versão mais nova, guardada nesta máquina',
    'sent on {0} — not kept yet': 'enviadas em {0} — ainda não guardadas',
    'kept on {0}': 'guardada em {0}',
    'No words yet.': 'Nenhuma palavra ainda.',
    '<p class="meta">Keeping your words as a new draft keeps both versions on this machine, and sending the same words again never makes a second copy. You can change the words or the fields in the form below first. Publishing, keeping over the newer version, and previewing are not offered here, because each of them would only meet this same choice again.</p>': '<p class="meta">Guardar as suas palavras como um rascunho novo guarda as duas versões nesta máquina, e enviar as mesmas palavras de novo nunca faz uma segunda cópia. Você pode mudar as palavras ou os campos no formulário aqui embaixo primeiro. Publicar, guardar por cima da versão mais nova e pré-visualizar não são oferecidos aqui, porque cada um deles só encontraria esta mesma escolha de novo.</p>',
    'Let go of the words you just sent and open the newer version': 'Abrir mão das palavras que você acabou de enviar e abrir a versão mais nova',
    'only the version kept on this machine stays; LIV has no other copy of the words you just sent.': 'só a versão guardada nesta máquina fica; o LIV não tem outra cópia das palavras que você acabou de enviar.',
    '<strong>Several files at once.</strong> The same Add a book page takes up to {0} EPUB, PDF, TXT, or MD files in one batch, and ends with a report file by file: what was added, what was already here, and what was refused and why. One bad file stops no neighbour. If the files share an author or a year — a folder of your own articles, or the works of one writer — type the author of all these files (and the year) in the batch form: it fills in only the files that state none, and what an EPUB or PDF declares about itself always wins. A placeholder declares nothing, though: a file whose author is “Unknown” or “autor desconhecido” — the word a program writes when nobody typed a name — counts as a file without an author, so the author you typed is used, and the report says so; a file called “untitled” is refused in a batch, because a batch never guesses a title, and enters singly with a title you type. The one license you state is signed onto every file that enters, so batch only works it truly covers. If the form refuses the batch, your typed fields stay on the page; only the file selection has to be picked again, because the browser does not keep it.': '<strong>Vários arquivos de uma vez.</strong> A mesma página de Adicionar um livro aceita até {0} arquivos EPUB, PDF, TXT ou MD num lote só, e termina com um relatório arquivo a arquivo: o que foi adicionado, o que já estava aqui e o que foi recusado e por quê. Um arquivo ruim não para nenhum vizinho. Se os arquivos compartilham um autor ou um ano — uma pasta com os seus artigos, ou as obras de um escritor só — digite o autor de todos estes arquivos (e o ano) no formulário do lote: ele preenche só os arquivos que não declaram nenhum, e o que um EPUB ou PDF declara sobre si mesmo sempre vence. Uma palavra de preenchimento não declara nada, porém: um arquivo cujo autor é “Unknown” ou “autor desconhecido” — a palavra que um programa escreve quando ninguém digitou um nome — conta como um arquivo sem autor, então o autor que você digitou é usado, e o relatório diz isso; um arquivo chamado “untitled” é recusado num lote, porque um lote nunca adivinha um título, e entra sozinho, com um título que você digite. A licença única que você declara é assinada em cada arquivo que entra, então junte no lote só as obras que ela cobre de verdade. Se o formulário recusar o lote, os campos que você digitou continuam na página; só a seleção de arquivos precisa ser escolhida de novo, porque o navegador não guarda ela.',
    '<h2>Writing, and when two versions appear</h2><p>On the <a href="/write">Write</a> page, a draft stays only on this machine and is kept when you press Keep or Preview — nothing saves by itself while you type, so keep or preview whenever you pause. If the same draft was changed after you opened it — an old tab, or a second window — LIV stops instead of choosing for you: nothing is overwritten, published, or discarded, the newer version stays untouched, and the words you just sent come back whole in the form. To keep both, choose <em>Keep as a new draft</em> first; then open whichever version you want. Opening the newer version before that leaves the words in the form unsaved.</p>': '<h2>Escrever, e quando duas versões aparecem</h2><p>Na página <a href="/write">Escrever</a>, um rascunho fica só nesta máquina e é guardado quando você aperta Guardar ou Pré-visualizar — nada se salva sozinho enquanto você digita, então guarde ou pré-visualize sempre que você pausar. Se o mesmo rascunho foi mudado depois que você abriu ele — uma aba velha, ou uma segunda janela — o LIV para em vez de escolher por você: nada é sobrescrito, publicado ou descartado, a versão mais nova continua intacta, e as palavras que você acabou de enviar voltam inteiras no formulário. Para guardar as duas, escolha <em>Guardar como rascunho novo</em> primeiro; depois abra a versão que você quiser. Abrir a versão mais nova antes disso deixa as palavras do formulário sem salvar.</p>',
    '<h2>Inside a long book</h2><p>An EPUB with chapters opens with a folded <em>Book index</em> at the top of the reading page: open it and every part and chapter is one click from where it begins, or type a chapter in <em>Go to a chapter</em> — 55, CXXIX, or part of the title. The index is built from the headings that edition itself carries, and some old editions mark only part of their chapters, so an index can be shorter than the book; nothing is invented to fill it. A PDF that carries an outline shows it as its contents, leading to the page.</p>': '<h2>Dentro de um livro longo</h2><p>Um EPUB com capítulos abre com um <em>Índice do livro</em> dobrado no alto da página de leitura: abra ele e cada parte e capítulo está a um clique de onde começa, ou digite um capítulo em <em>Ir ao capítulo</em> — 55, CXXIX, ou parte do título. O índice é montado a partir dos títulos que aquela edição mesma carrega, e algumas edições antigas marcam só parte dos capítulos, então um índice pode ser mais curto que o livro; nada é inventado para preencher ele. Um PDF que carrega um sumário mostra ele como sumário, levando à página.</p>',
    '<h2>Display</h2><p>Text size, typeface, line spacing, theme, reading width, text alignment, and paragraph spacing are set on the <a href="/display">display page</a> and kept only on this machine; if a combination is hard to read, <em>Reset to defaults</em> on that page puts only those choices back. The theme follows your system unless you choose light or dark there. Your choices reach the book itself, not only the pages around it: <em>Extra large</em> makes the book\'s text extra large — chapter titles included, never smaller than the text — and <em>Sans-serif</em> sets the book in a sans-serif typeface, even when the file asked for a small serif of its own. What the book sets apart stays the book\'s: centered passages, verse, a quotation\'s inset, emphasis, and stated colors. Your browser\'s zoom still works on top.</p><h2>If something looks wrong</h2><p>': '<h2>Aparência</h2><p>Tamanho do texto, fonte, espaçamento entre linhas, tema, largura de leitura, alinhamento do texto e espaçamento entre parágrafos são escolhidos na <a href="/display">página de aparência</a> e ficam só nesta máquina; se uma combinação ficar difícil de ler, <em>Voltar ao padrão</em> naquela página desfaz só essas escolhas. O tema segue o seu sistema, a menos que você escolha claro ou escuro lá. As suas escolhas chegam ao livro mesmo, não só às páginas ao redor dele: <em>Extragrande</em> deixa o texto do livro extragrande — os títulos de capítulo incluídos, nunca menores que o texto — e <em>Sem serifa</em> compõe o livro numa fonte sem serifa, mesmo quando o arquivo pediu uma serifa pequena dele mesmo. O que o livro destaca continua sendo do livro: trechos centrados, versos, o recuo de uma citação, as ênfases e as cores declaradas. O zoom do seu navegador continua funcionando por cima.</p><h2>Se algo parecer errado</h2><p>',
    'the author of all these files is too long — at most {0} characters, the same limit the field itself states — so nothing was added. Shorten it and bring the batch again': 'o autor de todos estes arquivos é longo demais — no máximo {0} caracteres, o mesmo limite que o próprio campo declara — então nada foi adicionado. Encurte ele e traga o lote de novo',
    'give the work a title — this file calls itself “{0}”, which is the placeholder a program writes when nobody typed a title, and LIV will not sign that as one. The title you type is the title it gets, even that very word if the work is really called so': 'dê um título à obra — este arquivo se chama “{0}”, que é a palavra que um programa escreve quando ninguém digitou um título, e o LIV não vai assinar isso como título. O título que você digitar é o título que ela ganha, mesmo essa palavra mesma, se a obra se chama assim de verdade',
    'the file calls itself “{0}”, which is the placeholder a program writes when nobody typed a title, not a title — and a batch never guesses one; add it singly with a title you type': 'o arquivo se chama “{0}”, que é a palavra que um programa escreve quando ninguém digitou um título, não um título — e um lote nunca adivinha um; adicione ele sozinho, com um título que você digite',
    'title from the file itself; the file named “{0}” as its author, which is the placeholder a program writes when nobody typed one, so it counted as no author and the batch author you typed was used': 'título do próprio arquivo; o arquivo nomeou “{0}” como autor, que é a palavra que um programa escreve quando ninguém digitou um, então ele contou como sem autor e o autor do lote que você digitou foi usado',
    'title from the file itself; the file named “{0}” as its author, which is the placeholder a program writes when nobody typed one, so it entered without an author': 'título do próprio arquivo; o arquivo nomeou “{0}” como autor, que é a palavra que um programa escreve quando ninguém digitou um, então ele entrou sem autor',
    '<p class="meta">The author and year you type here are for files that state none — every TXT or MD, and an EPUB or PDF that leaves them blank. What an EPUB or PDF declares about itself always wins: the batch never replaces a declared author or year, and the report says, file by file, which one was used and how many entered without an author. A placeholder declares nothing: an author of “Unknown” counts as blank, so the author you typed is used instead.</p>': '<p class="meta">O autor e o ano que você digita aqui são para os arquivos que não declaram nenhum — todo TXT ou MD, e um EPUB ou PDF que deixa os dois em branco. O que um EPUB ou PDF declara sobre si mesmo sempre vence: o lote nunca substitui autor ou ano declarados, e o relatório diz, arquivo a arquivo, qual foi usado e quantos entraram sem autor. Uma palavra de preenchimento não declara nada: um autor “Unknown” conta como branco, então o autor que você digitou é usado no lugar.</p>',
    'you (this shelf)': 'você (esta prateleira)',
    '{0} ({1} of {2} with this name)': '{0} ({1} de {2} com esse nome)',
    '<p class="meta">One honest detail before the click: putting these works here signs their catalog records with this shelf\'s own key — the same key that signs what you publish — even though you did not check these editions yourself; they came with LIV, each stating its rights and where its copy came from. That is why their cards say “catalogued by you (this shelf)”. Nothing leaves this computer unless you switch the network on.</p>': '<p class="meta">Um detalhe honesto antes do clique: colocar estas obras aqui assina os registros delas com a chave desta prateleira — a mesma chave que assina o que você publica — mesmo você não tendo conferido estas edições pessoalmente; elas vieram com o LIV, cada uma dizendo os direitos dela e de onde veio a cópia. É por isso que os cartões dizem “catalogado por você (esta prateleira)”. Nada sai deste computador, a menos que você ligue a rede.</p>',
    '<p class="meta">The first time, this book alone is put on your shelf — signed with this shelf\'s own key, even though you did not check this edition yourself. The other starter works stay one button away, on your shelf.</p>': '<p class="meta">Na primeira vez, só este livro é colocado na sua prateleira — assinado com a chave da própria prateleira, mesmo sem você ter conferido esta edição pessoalmente. As outras obras iniciais ficam a um botão de distância, na sua prateleira.</p>',
    '<p class="meta"><strong>Before you sign:</strong> once this has travelled to another shelf it cannot be called back, so there is no delete or edit button. With the network off it stays only here; if you connect, shelves that sync with you may copy it. Read it once more before posting.</p>': '<p class="meta"><strong>Antes de você assinar:</strong> depois que isto viajou para outra prateleira, não pode ser chamado de volta, e é por isso que não há botão de apagar nem de editar. Com a rede desligada, fica só aqui; se você conectar, prateleiras que sincronizarem com você podem copiar. Leia mais uma vez antes de publicar.</p>',
    'Back to the reading': 'Voltar à leitura',
    'Like and comments are at the end of the reading': 'A curtida e os comentários estão no fim da leitura',
    'How this works': 'Como isto funciona',
    "<p class=\"meta\">Articles travel shelf to shelf, and this order is your shelf's view — there is no global ranking.</p>": '<p class="meta">Artigos viajam de prateleira em prateleira, e esta ordem é a visão da sua prateleira — não há ranking global.</p>',
    "<p class=\"meta\">This article is yours, signed with this shelf's key. Everyone who syncs the catalog sees it exists, and the text itself downloads from whoever is online holding it — while your shelf is the only one holding it, other shelves wait when it goes offline, and every reader who downloads it becomes a new source.</p>": '<p class="meta">Este artigo é seu, assinado com a chave desta prateleira. Todo mundo que sincroniza o catálogo enxerga que ele existe, e o texto em si baixa de quem estiver online segurando ele — enquanto a sua prateleira for a única segurando, as outras esperam quando ela sair, e cada leitor que baixar vira uma nova fonte.</p>',
    'the year must be one year, like 1881 or 44 BC — a range or a circa cannot be signed as an exact year; leave it blank if you do not know the year': 'o ano precisa ser um ano só, como 1881 ou 44 a.C. — um intervalo ou um “por volta de” não pode ser assinado como ano exato; deixe em branco se você não sabe o ano',
    'the year must be between {0} and {1} — there is no year 0; leave it blank if you do not know the year': 'o ano precisa estar entre {0} e {1} — não existe ano 0; deixe em branco se você não sabe o ano',
    'Year (1881, or an ancient year like 44 BC)': 'Ano (1881, ou um ano antigo como 44 a.C.)',
    'Year of all these files (optional, 1881 or 44 BC)': 'Ano de todos estes arquivos (opcional, 1881 ou 44 a.C.)',
    'Author (your pen name — the name readers will see; LIV remembers it from what you publish)': 'Autor (o seu nome de pena — o nome que os leitores vão ver; o LIV lembra dele a partir do que você publica)',
    'say who the author is — a pen name is fine, and it is the name readers will see, but LIV will not sign a work by an unknown author': 'diga quem é o autor — um nome de pena serve, e é o nome que os leitores vão ver, mas o LIV não assina uma obra de autor desconhecido',
    'New public-domain books arrive through <a href="/channel">New books</a>, or <a href="/add">add a book you already have</a>. There is no living network of volunteers yet, so the network is not where a missing book comes from today.': 'Livros novos em domínio público chegam por <a href="/channel">Livros novos</a>, ou <a href="/add">adicione um livro que você já tem</a>. Ainda não existe uma rede viva de voluntários, então a rede não é de onde um livro que falta vem hoje.',
    'This search only reads the works kept here, whole word by whole word — a book this shelf does not keep cannot answer. Accents, capitals, and old spelling do not matter — teoria finds theoria, janela finds janella — but some old forms still slip through (throno, jornaes, machina). Check for a typo, or try fewer words.': 'Esta busca só lê as obras guardadas aqui, palavra inteira por palavra inteira — um livro que esta prateleira não guarda não tem como responder. Acento, maiúscula e grafia antiga não importam — teoria acha theoria, janela acha janella — mas algumas formas antigas ainda escapam (throno, jornaes, machina). Confira se não é um erro de digitação, ou tente com menos palavras.',
    'Search the same words without the quotes': 'Buscar as mesmas palavras sem as aspas',
    ' — they may all be in a book, just not side by side.': ' — elas podem estar todas num livro, só não uma do lado da outra.',
    'Search the catalog with the same words': 'Buscar no catálogo com as mesmas palavras',
    ' — titles, authors, and tags, including works not kept here. ': ' — títulos, autores e etiquetas, incluindo obras que não estão guardadas aqui. ',
    'This window only answers GET, POST, and HEAD for a download. Nothing was shown and nothing was changed.': 'Esta janela só responde a GET, POST e HEAD para um download. Nada foi mostrado e nada foi mudado.',
    '<p><strong>This book is only in the catalog here.</strong> This shelf holds its signed record, but not the book itself, so there is nothing here to read or download yet -- it was not removed; its copy simply never arrived on this shelf. A book arrives when a shelf you sync with has it, or through <a href="/channel">Check for new books</a>; LIV never fetches one behind your back.</p>': '<p><strong>Este livro está só no catálogo aqui.</strong> Esta prateleira guarda a ficha assinada dele, mas não o livro em si, então ainda não há nada aqui para ler ou baixar — ele não foi removido; a cópia dele simplesmente nunca chegou a esta prateleira. Um livro chega quando uma prateleira com a qual você sincroniza o tem, ou por <a href="/channel">Verificar se há livros novos</a>; o LIV nunca busca um pelas suas costas.</p>',
    # Help as the manual, and the discoverable safety copy
    '<h1>Help</h1><p>CypherLibrary (LIV) is a library kept on volunteers\' own shelves. There is no central server, no account, and no delete switch: a work survives while at least one shelf keeps a copy, and every copy is verified against the work\'s content hash before it is read.</p><h2>Finding and reading</h2><p>The search is on the <a href="/shelf">shelf page</a>: it runs only over the catalog this shelf has already seen, on this machine — nothing you search for leaves it. Tick <em>inside held works</em> to search the words inside books held here. Under <em>Filters</em> there, the <em>Tag</em> field narrows the list by tags; tags are words a curator signed onto a catalog record, so the signature says who claimed them, not that LIV checked them. A work marked <em>on your shelf</em> opens in place (TXT, MD, EPUB, and PDF) and reads offline; a work marked <em>catalog only</em> is known by its signed catalog record, but its bytes are not on this shelf yet, so it cannot be opened until you download its copy from another shelf that holds it — the <a href="/network">network page</a> is where you connect, and it stays off unless you switch it on. Printing a page prints the work itself in black on white, without the navigation or forms; open a folded section first if you want it on paper.</p>': '<h1>Ajuda</h1><p>A CypherLibrary (LIV) é uma biblioteca guardada nas prateleiras dos próprios voluntários. Não há servidor central, nem conta, nem botão de apagar: uma obra sobrevive enquanto pelo menos uma prateleira guarda uma cópia, e cada cópia é conferida pela impressão digital do conteúdo antes de ser lida.</p><h2>Encontrar e ler</h2><p>A busca fica na <a href="/shelf">página da prateleira</a>: ela roda só sobre o catálogo que esta prateleira já viu, nesta máquina — nada do que você busca sai dela. Marque <em>dentro dos livros guardados aqui</em> para buscar as palavras dentro dos livros guardados aqui. Lá, em <em>Filtros</em>, o campo <em>Etiqueta</em> estreita a lista pelas etiquetas; as etiquetas são palavras que um curador assinou numa ficha do catálogo, então a assinatura diz quem afirmou elas, não que o LIV conferiu. Uma obra marcada <em>na sua prateleira</em> abre aqui mesmo (TXT, MD, EPUB e PDF) e lê offline; uma obra marcada <em>só no catálogo</em> é conhecida pela ficha assinada no catálogo, mas os arquivos dela ainda não estão nesta prateleira, então ela não abre até você baixar a cópia dela de outra prateleira que a guarda — a <a href="/network">página da rede</a> é onde você conecta, e ela fica desligada a menos que você ligue. Imprimir uma página imprime a obra em si, preto no branco, sem a navegação nem os formulários; abra uma seção dobrada antes se quiser ela no papel.</p>',
    '<h2>Continue reading</h2><p>Nothing here is tracked by itself: opening a book remembers nothing, and no scroll position is followed. <em>Continue reading</em> shows only what you saved by hand. On the reading page, <em>Mark where you stopped</em> and the small <em>Mark here</em> buttons in the text save the exact place — an EPUB\'s chapter, a Markdown work\'s heading, a PDF\'s page, or a reading place LIV puts through a plain text, a few pages apart; a percent typed by hand instead lands at the last place at or before it, said as approximate. Or use the progress form on the work — set the status to <em>reading</em>, type a percent or a bookmark note, and save. What is marked <em>reading</em> then appears under Continue reading on the showcase and on your shelf. Status, percent, and bookmark notes are kept only on this machine and are never synced or shared. Type the percent the way you would write it — 42, 42,5, 42.5, or 42% all work. What is kept is the nearest whole percent, so 42,5 comes back shown as 43%: that is the rounding, not a mistake of yours.</p>': '<h2>Continuar lendo</h2><p>Aqui nada é acompanhado sozinho: abrir um livro não lembra de nada, e nenhuma posição de rolagem é seguida. O <em>Continuar lendo</em> mostra só o que você salvou à mão. Na página de leitura, <em>Marcar onde você parou</em> e os botõezinhos <em>Marcar aqui</em> no texto salvam o lugar exato — o capítulo de um EPUB, o título de uma obra Markdown, a página de um PDF, ou um lugar de leitura que o LIV põe ao longo de um texto puro, de poucas em poucas páginas; uma porcentagem digitada na mão, em vez disso, pousa no último lugar nela ou antes dela, dita como aproximada. Ou use o formulário de progresso da obra — ponha a situação em <em>lendo</em>, digite uma porcentagem ou uma nota de marcador, e salve. O que está marcado como <em>lendo</em> aparece então em Continuar lendo, na vitrine e na sua prateleira. Situação, porcentagem e notas de marcador ficam só nesta máquina e nunca são sincronizados nem compartilhados. Digite a porcentagem do jeito que você escreveria — 42, 42,5, 42.5 ou 42% funcionam todos. O que fica guardado é a porcentagem inteira mais próxima, então 42,5 volta mostrado como 43%: isso é o arredondamento, não um erro seu.</p>',
    "<h2>Comments and likes</h2><p>On a work's record page, an article has comments and a book has notes from readers; either way, what you write is a signed note, signed with this shelf's key, not a message to a server. With the network off it stays here; connected, signed notes travel shelf to shelf like the catalog, so new comments appear as shelves meet. There is no central moderation: this shelf shows what it kept, and curators you block are hidden. A like is an article thing — books do not have one — signed with your shelf key, one per key, and you can undo it on the same button. Like and comment counts are what this shelf has seen; there is no global ranking.</p>": '<h2>Comentários e curtidas</h2><p>Na ficha de uma obra, um artigo tem comentários e um livro tem notas dos leitores; de um jeito ou de outro, o que você escreve é uma nota assinada, assinada com a chave desta prateleira, não uma mensagem para um servidor. Com a rede desligada, ela fica aqui; conectado, as notas assinadas viajam de prateleira em prateleira como o catálogo, então comentários novos aparecem conforme as prateleiras se encontram. Não há moderação central: esta prateleira mostra o que guardou, e curadores que você bloqueia ficam escondidos. A curtida é coisa de artigo — livro não tem —, assinada com a chave da sua prateleira, uma por chave, e você pode desfazer no mesmo botão. As contagens de curtidas e comentários são o que esta prateleira já viu; não há ranking global.</p>',
    '<h2>Collections</h2><p>A collection is a signed reading list: on the <a href="/collections">collections page</a> you can make your own and see the ones this shelf knows. Following someone else\'s collection is a local promise by this shelf — a preservation pledge, unsigned and kept only here — to bring and keep the current version\'s works on the next syncs, and not to remove them by accident. Following downloads nothing by itself and switches no network on: with the network off, nothing arrives until you connect. Stopping following deletes nothing already kept.</p>': '<h2>Coleções</h2><p>Uma coleção é uma lista de leitura assinada: na <a href="/collections">página das coleções</a> você faz as suas e vê as que esta prateleira conhece. Seguir a coleção de outra pessoa é uma promessa local desta prateleira — um compromisso de preservação, sem assinatura e guardado só aqui — de trazer e manter as obras da versão atual nas próximas sincronizações, e de não remover elas sem querer. Seguir não baixa nada sozinho e não liga rede nenhuma: com a rede desligada, nada chega até você conectar. Parar de seguir não apaga nada do que já está guardado.</p>',
    '<h2>New books</h2><p>New public-domain books enter a signed catalog published with the site, and <a href="/channel">New books</a> is where you check for them. Checking downloads that one signed catalog file, verifies its signature before trusting it, and shows what is new for your shelf. Each book then downloads only when you confirm, and only if its bytes match the signed hash — unless you switch on automatic download on that page. With the network off, if you never check, nothing arrives; there is no account and no central server, only a signed file any mirror can carry.</p>': '<h2>Livros novos</h2><p>Livros novos de domínio público entram num catálogo assinado publicado junto do site, e <a href="/channel">Livros novos</a> é onde você verifica se há algum. Verificar baixa esse único arquivo de catálogo assinado, confere a assinatura antes de confiar nele e mostra o que há de novo para a sua prateleira. Cada livro só baixa então quando você confirma, e só se os bytes baterem com o hash assinado — a menos que você ligue o download automático naquela página. Com a rede desligada, se você nunca verificar, nada chega; não há conta nem servidor central, só um arquivo assinado que qualquer espelho pode carregar.</p>',
    '<h2>Bringing works in</h2>': '<h2>Trazendo obras</h2>',
    '<p><strong>Or bring your own — a work of yours, or one in the public domain:</strong> <a href="/add">Add a book</a> you already have (EPUB, PDF, TXT, or MD) — your own book or article, or someone else\'s work in the public domain — pick the file, say what it is, done — or <a href="/write">write your own text</a> and publish it onto your shelf like any book, signed and ready to replicate.</p><p>Works marked <em>catalog only</em> are known to this shelf but their bytes are not here yet; works marked <em>on your shelf</em> read offline, with no network at all.': '<p><strong>Ou traga as suas — obra sua, ou de domínio público:</strong> <a href="/add">adicione um livro</a> que você já tem (EPUB, PDF, TXT ou MD) — o seu próprio livro ou artigo, ou obra de outra pessoa em domínio público — escolha o arquivo, diga o que é, pronto — ou <a href="/write">escreva seu próprio texto</a> e publique na sua prateleira como qualquer livro, assinado e pronto para replicar.</p><p>Obras marcadas <em>só no catálogo</em> são conhecidas por esta prateleira, mas os arquivos delas ainda não estão aqui; obras marcadas <em>na sua prateleira</em> leem offline, sem rede nenhuma.',
    ' More detail on the <a href="/help">help page</a>.': ' Mais detalhes na <a href="/help">página de ajuda</a>.',
    '<p>Honest limit: this version of LIV does not restore from the window yet. Restoring is still a terminal step, and it never overwrites or merges into an existing shelf — it writes only into a new, empty folder, checking every file against its hash first, so the old shelf is never touched. The installed Windows app does not let you choose the folder either: it always opens its own (<code>%LOCALAPPDATA%\\CypherLibrary</code>, unless <code>CYPHERLIBRARY_DATA</code> says otherwise), so a restored shelf is opened by naming its folder in the second command below, not by double-clicking the app. Put the downloaded file in a folder of its own, open a terminal in that folder, and run these two commands exactly as they stand — the first restores into a new folder called <code>restored-shelf</code>, the second opens that restored shelf in your browser:</p>': '<p>Limite honesto: esta versão do LIV ainda não restaura pela janela. Restaurar continua sendo um passo pelo terminal, e nunca sobrescreve nem mistura com uma prateleira existente — escreve só numa pasta nova e vazia, conferindo cada arquivo contra o seu hash antes, então a prateleira antiga nunca é tocada. O aplicativo instalado no Windows também não deixa escolher a pasta: ele abre sempre a pasta dele (<code>%LOCALAPPDATA%\\CypherLibrary</code>, a menos que <code>CYPHERLIBRARY_DATA</code> diga outra), então uma prateleira restaurada se abre nomeando a pasta dela no segundo comando abaixo, não com dois cliques no aplicativo. Ponha o arquivo baixado numa pasta só dele, abra um terminal nessa pasta e rode estes dois comandos exatamente como estão — o primeiro restaura numa pasta nova chamada <code>restored-shelf</code>, o segundo abre essa prateleira restaurada no seu navegador:</p>',
    "<p>If the copy you have carries a different name — an older copy, or one made another day — put that file's real name in the first command instead; restoring does not care what the file is called. If a folder called <code>restored-shelf</code> already exists there and is not empty, choose another new folder name and use it in both commands. If you run the single-file app, replace <code>cypherlibrary</code> with <code>python3 cypherlibrary.pyz</code> in both. The terminal answers in Portuguese first, with technical detail in English after it. The derived caches stay out of the copy, so the first opening of a book after restoring may take a while again while its reading is prepared; the book itself is whole, and later openings are quick.</p><p>Until restoring reaches the window, the file is still worth keeping: it is the whole shelf, checked, and anyone helping you can bring it back with the two commands above.</p>": '<p>Se a cópia que você tem tiver outro nome — uma cópia antiga, ou feita em outro dia — ponha o nome de verdade daquele arquivo no primeiro comando; restaurar não se importa com o nome do arquivo. Se já existir ali uma pasta chamada <code>restored-shelf</code> e ela não estiver vazia, escolha outro nome de pasta nova e use nos dois comandos. Se você roda o aplicativo de arquivo único, troque <code>cypherlibrary</code> por <code>python3 cypherlibrary.pyz</code> nos dois. O terminal responde em português primeiro, com o detalhe técnico em inglês depois. Os caches derivados ficam fora da cópia, então a primeira abertura de um livro depois de restaurar pode demorar de novo, enquanto a leitura dele é preparada; o livro em si está inteiro, e as aberturas seguintes são rápidas.</p><p>Até a restauração chegar à janela, o arquivo continua valendo a pena guardar: é a prateleira inteira, conferida, e qualquer pessoa que ajude você consegue trazê-la de volta com os dois comandos acima.</p>',
    'CC BY 4.0 — others may copy, share, and adapt it, even commercially, crediting you': 'CC BY 4.0 — outros podem copiar, compartilhar e adaptar, até comercialmente, citando você',
    'CC BY-SA 4.0 — others may copy, share, and adapt it, crediting you; adaptations must keep this same license': 'CC BY-SA 4.0 — outros podem copiar, compartilhar e adaptar, citando você; adaptações precisam manter esta mesma licença',
    'CC0 1.0 (public domain) — you give up your rights as far as the law allows: anyone may copy and adapt it without asking permission or crediting you': 'CC0 1.0 (domínio público) — você abre mão dos seus direitos na medida em que a lei permite: qualquer pessoa pode copiar e adaptar sem pedir permissão nem citar você',
    'All rights reserved — you give no permission to copy or adapt it; whoever wants to use it must ask you': 'Todos os direitos reservados — você não dá permissão de copiar nem adaptar; quem quiser usar precisa pedir a você',
    '<p class="meta"><strong>The network is off on this shelf.</strong> Nothing leaves here now: what you publish with it off stays only on this shelf, and today only you see it. There is still no living network of volunteers with readers waiting. If you connect one day, shelves that sync with you may see what you published and copy the text; once a copy has travelled it is signed, with no deleting it or calling it back. Copies that already travelled earlier stay where they are. <a href="/network">Network page</a></p>': '<p class="meta"><strong>Rede desligada nesta prateleira.</strong> Nada sai daqui agora: o que você publica com ela desligada fica só nesta prateleira, e hoje só você vê. Ainda não existe uma rede viva de voluntários com leitores esperando. Se um dia você conectar, prateleiras que sincronizarem com você podem ver o que você publicou e copiar o texto; depois que uma cópia viajou, ela é assinada e não dá para apagar nem chamar de volta. Cópias que já viajaram antes continuam onde estão. <a href="/network">Página da rede</a></p>',
    '<p class="meta"><strong>The network is on on this shelf.</strong> Shelves that sync with you may see what you published and copy the text while a copy is online — but that promises no readers: there is still no living network of volunteers, and nobody may turn up. Once a copy has travelled it is signed, with no deleting it or calling it back. <a href="/network">Network page</a></p>': '<p class="meta"><strong>Rede ligada nesta prateleira.</strong> Prateleiras que sincronizarem com você podem ver o que você publicou e copiar o texto enquanto uma cópia estiver online — mas isso não promete leitores: ainda não existe uma rede viva de voluntários, e pode não aparecer ninguém. Depois que uma cópia viajou, ela é assinada e não dá para apagar nem chamar de volta. <a href="/network">Página da rede</a></p>',
    '<p class="meta"><strong>The network is switched on, but not connected right now.</strong> Nothing leaves here at this moment: what you publish now stays only on this shelf, and today only you see it. There is still no living network of volunteers with readers waiting. If it connects, shelves that sync with you may see what you published and copy the text; once a copy has travelled it is signed, with no deleting it or calling it back. Copies that already travelled earlier stay where they are. <a href="/network">Network page</a></p>': '<p class="meta"><strong>Rede ligada nas configurações, mas não conectada agora.</strong> Nada sai daqui neste momento: o que você publica agora fica só nesta prateleira, e hoje só você vê. Ainda não existe uma rede viva de voluntários com leitores esperando. Se ela conectar, prateleiras que sincronizarem com você podem ver o que você publicou e copiar o texto; depois que uma cópia viajou, ela é assinada e não dá para apagar nem chamar de volta. Cópias que já viajaram antes continuam onde estão. <a href="/network">Página da rede</a></p>',
    '<p class="meta">You have not published an article yet. <a href="/write">Write one</a> — opinion, legal, or academic — and it appears under its tab on this shelf.</p>': '<p class="meta">Você ainda não publicou um artigo. <a href="/write">Escreva um</a> — de opinião, jurídico ou acadêmico — e ele aparece na aba dele nesta prateleira.</p>',
    '<p class="meta">This article is yours, signed with this shelf\'s key.</p>': '<p class="meta">Este artigo é seu, assinado com a chave desta prateleira.</p>',
    '<p class="meta">If you fill in your own license, the field below is what stays signed, instead of the marked option.</p>': '<p class="meta">Se você preencher a sua própria licença, o campo abaixo é o que fica assinado, no lugar da opção marcada.</p>',
    '<p class="meta">This choice is the rights claim signed with your work. A CC or CC0 permission already given to copies that travelled cannot be withdrawn later, and a license is not a technical lock: with the network on, shelves that sync with you can still copy the file — the license says what you allow, not what the software can stop.</p>': '<p class="meta">Esta escolha é a declaração de direitos assinada com a sua obra. Uma permissão CC ou CC0 já dada a cópias que viajaram não pode ser retirada depois, e uma licença não é uma tranca técnica: com a rede ligada, prateleiras que sincronizarem com você ainda podem copiar o arquivo — a licença diz o que você permite, não o que o software consegue impedir.</p>',
    '<p class="meta">On a new form, CC BY comes marked because it lets the text circulate with your name on it; change it if that is not what you want — nothing is signed until you publish.</p>': '<p class="meta">Num formulário novo, a CC BY vem marcada porque deixa o texto circular com o seu nome; troque se não é isso que você quer — nada é assinado até você publicar.</p>',
    '<p class="meta">Articles appear under their own tab, with a comment box below them that readers sign with their key. You read the comments on your articles in My articles.</p>': '<p class="meta">Artigos aparecem na aba deles, com uma caixa de comentários embaixo que os leitores assinam com a chave deles. Você lê os comentários dos seus artigos em Meus artigos.</p>',
    '<h2>The text</h2>': '<h2>O texto</h2>',
    '<h2>The beginning of the text</h2>': '<h2>O começo do texto</h2>',
    'That is only the beginning — this article is long, so its record does not carry it whole.': 'Isto é só o começo — este artigo é longo, então a ficha dele não o carrega inteiro.',
    'Read the whole article here': 'Ler o artigo inteiro aqui',
    '♥ Undo your old like': '♥ Desfazer a sua curtida antiga',
    '<p class="meta">There is no like button for you here: this article was signed with this shelf\'s key, and a like from that key would not be a reader\'s like, so it never counts. The likes above are only readers\'.</p>': '<p class="meta">Aqui não há botão de curtir para você: este artigo foi assinado com a chave desta prateleira, e uma curtida dessa chave não seria curtida de leitor, então ela nunca conta. As curtidas acima são só de leitores.</p>',
    '<p class="meta">A like of yours from before this rule is still signed on this shelf. It is not in the count, and no signed record is rewritten — undoing it above signs the retraction, which is the honest way back.</p>': '<p class="meta">Uma curtida sua, de antes desta regra, continua assinada nesta prateleira. Ela não entra na contagem, e nenhum registro assinado é reescrito — desfazer acima assina a retirada, que é o caminho honesto de volta.</p>',
    "this article was signed with your own key, so your like would not be a reader's like; nothing was signed, and the count stays what readers did": 'este artigo foi assinado com a sua própria chave, então a sua curtida não seria curtida de leitor; nada foi assinado, e a contagem continua sendo o que os leitores fizeram',
    '{0} [[0:comment|comments]] in all: {1} from readers, {2} yours.': '{0} [[0:comentário|comentários]] no total: {1} de leitores, {2} [[2:seu|seus]].',
    # The first screen is a library; identity in Portuguese
    '<p class="meta">Their catalog records are signed with this shelf\'s own key, even though you did not check these editions yourself; nothing leaves this computer unless you switch the network on.</p>': '<p class="meta">Os registros delas são assinados com a chave desta prateleira, mesmo sem você ter conferido estas edições pessoalmente; nada sai deste computador, a menos que você ligue a rede.</p>',
    '<p class="meta">Their catalog records are signed with this shelf\'s own key, even though you did not check these editions yourself — their cards will say you catalogued them; nothing leaves this computer unless you switch the network on.</p>': '<p class="meta">Os registros delas são assinados com a chave desta prateleira, mesmo sem você ter conferido estas edições pessoalmente — as fichas dirão que foi você quem as catalogou; nada sai deste computador, a menos que você ligue a rede.</p>',
    '<p><strong>No matches — this shelf keeps no books yet.</strong></p>': '<p><strong>Nenhum resultado — esta prateleira ainda não guarda nenhum livro.</strong></p>',
    '<p><strong>Complete public-domain classics in Portuguese already come with LIV</strong> — one click puts the starter works on your shelf, ready to read offline.</p>': '<p><strong>Clássicos completos de domínio público em português já vêm com o LIV</strong> — um clique põe as obras iniciais na sua prateleira, prontas para ler sem internet.</p>',
    '<p class="meta">It is optional, and works you do not want can be removed.</p>': '<p class="meta">É opcional, e as obras que você não quiser dá para remover depois.</p>',
    'The honest detail, in full': 'O detalhe honesto, por inteiro',
    '<p><strong>Complete public-domain classics in Portuguese already come with LIV</strong> — one click puts the starter works on your shelf, ready to read offline. It is optional, and works you do not want can be removed.</p>': '<p><strong>Clássicos completos de domínio público em português já vêm com o LIV</strong> — um clique põe as obras iniciais na sua prateleira, prontas para ler sem internet. É opcional, e as obras que você não quiser dá para remover depois.</p>',
    'What comes with LIV, and why nothing arrives by itself': 'O que vem com o LIV, e por que nada chega sozinho',
    '<p><strong>The network is optional, and today there is still no living network of volunteers.</strong> It stays off until you switch it on, and you can switch it off again; connecting now may find nobody, and no book here depends on it. If shelves do meet one day, works other people put on theirs can appear in your catalog to download, while your shelf helps keep works alive. The <a href="/network">network page</a> explains it before any switch; nothing happens behind your back.</p>': '<p><strong>A rede é opcional, e hoje ainda não existe uma rede viva de voluntários.</strong> Ela fica desligada até você ligar, e dá para desligar de novo; conectar agora pode não encontrar ninguém, e nenhum livro daqui depende dela. Se um dia as prateleiras se encontrarem, obras que outras pessoas colocam nas delas podem aparecer no seu catálogo para baixar, enquanto a sua prateleira ajuda a manter as obras vivas. A <a href="/network">página da rede</a> explica tudo antes de qualquer botão; nada acontece sem você mandar.</p>',
    'CypherLibrary Starter Commons': 'Coleção inicial do LIV',
    'The starter shelf: Portuguese-language public-domain classics bundled with the software (Machado de Assis, José de Alencar, Eça de Queirós, Lima Barreto, Coelho Neto, Aluísio Azevedo), plus seed works written for CypherLibrary (LIV) and dedicated to the public domain. Real books to read offline and hand on.': 'A prateleira inicial: clássicos de domínio público em português que vêm com o software (Machado de Assis, José de Alencar, Eça de Queirós, Lima Barreto, Coelho Neto, Aluísio Azevedo), e mais obras iniciais escritas para a CypherLibrary (LIV) e dedicadas ao domínio público. Livros de verdade para ler sem internet e passar adiante.',
    '<p class="meta"><strong>Whose list this is:</strong> it came with LIV and LIV keeps it up to date — you did not put it together. On this shelf the record was signed with this shelf\'s own key (yours), when the starter works were put here, which is why your key stands on it. The signed record itself was not rewritten.</p>': '<p class="meta"><strong>De quem é esta lista:</strong> ela veio com o LIV e é o LIV que mantém ela atualizada — não foi você que montou. Nesta prateleira, o registro foi assinado com a chave desta prateleira (a sua), quando as obras iniciais foram colocadas aqui, e é por isso que a sua chave aparece nele. O registro assinado em si não foi reescrito.</p>',
    'The signed name and description, as signed': 'O nome e a descrição assinados, do jeito que foram assinados',
    ' · it came with LIV, signed on this shelf with your key': ' · veio com o LIV, assinada nesta prateleira com a sua chave',
    'You (this shelf)': 'Você (esta prateleira)',
    '<p class="meta">You, on this shelf. That is the pen name on the texts you wrote here — not an account, and not a verified name: the key below is what signs.</p>': '<p class="meta">Você, nesta prateleira. Esse é o nome de pena dos textos que você escreveu aqui — não é uma conta, nem um nome verificado: quem assina é a chave abaixo.</p>',
    '<p class="meta">This shelf\'s own curator key. When you write here under a pen name, this page takes that name.</p>': '<p class="meta">A chave de curador desta prateleira. Quando você escrever aqui com um nome de pena, esta página passa a ter esse nome.</p>',
    'Technical detail — key code': 'Detalhe técnico — código da chave',
    'LIV does not answer that way': 'O LIV não responde desse jeito',
    '<h1>LIV does not answer that way</h1><p>The request used a way of asking that LIV does not speak, so nothing was opened and nothing was changed. Open LIV the usual way, from its window or its address in your browser.</p>': '<h1>O LIV não responde desse jeito</h1><p>O pedido usou um jeito de perguntar que o LIV não fala, então nada foi aberto e nada foi mudado. Abra o LIV do jeito de sempre, pela janela dele ou pelo endereço dele no seu navegador.</p>',
    'That request\'s headings are too long': 'Os cabeçalhos desse pedido são compridos demais',
    '<h1>That request\'s headings are too long</h1><p>The headings that came with the request are longer than LIV can take, so nothing was opened and nothing was changed. Open LIV the usual way, from its window or its address in your browser, and the shelf will answer as always.</p>': '<h1>Os cabeçalhos desse pedido são compridos demais</h1><p>Os cabeçalhos que vieram com o pedido são mais compridos do que o LIV consegue receber, então nada foi aberto e nada foi mudado. Abra o LIV do jeito de sempre, pela janela dele ou pelo endereço dele no seu navegador, e a prateleira vai responder como sempre.</p>',
    'Your search was longer than {0} characters, so only the first {0} were searched — the rest was not looked for. If the ending mattered, shorten the words and search again.': 'A sua busca tinha mais de {0} caracteres, então só os primeiros {0} foram buscados — o resto não foi procurado. Se o final importava, encurte as palavras e busque de novo.',
    'This address is too long': 'Este endereço é comprido demais',
    '<h1>This address is too long</h1><p>It is longer than LIV can take in one address, so nothing was opened and nothing was changed. If you typed a very long part number, open the book again from your shelf and choose the part there — the parts are numbered from 1, and the book itself says how many it has.</p>': '<h1>Este endereço é comprido demais</h1><p>Ele é mais comprido do que o LIV consegue receber num endereço só, então nada foi aberto e nada foi mudado. Se você digitou um número de parte muito comprido, abra o livro de novo pela sua prateleira e escolha a parte lá — as partes são numeradas a partir de 1, e o próprio livro diz quantas ele tem.</p>',
    # The place in the book is never lost in silence (1112-a)
    'Changing only the bookmark note keeps that exact chapter. If you change the percent or the status, the exact chapter is let go on purpose, and Continue uses the new percent (and the part you are on, when you save from the reading page) instead.': 'Mudar só a nota do marcador mantém esse capítulo exato. Se você mudar a porcentagem ou a situação, o capítulo exato sai de propósito, e o Continuar passa a usar a porcentagem nova (e a parte onde você está, quando você salva da página de leitura).',
    'Continue from where you stopped: part {0} of {1}': 'Continuar de onde você parou: parte {0} de {1}',
    'That is the part you were on when you saved; no scroll position is tracked.': 'Essa é a parte onde você estava quando salvou; nenhuma posição de rolagem é acompanhada.',
    'Continue from where you stopped (approximate): part {0} of {1}': 'Continuar de onde você parou (aproximado): parte {0} de {1}',
    'No part was saved with this progress, so the part comes from the percent you typed, not a tracked scroll position. Saving your progress from the reading page keeps the exact part.': 'Nenhuma parte foi guardada com esse progresso, então a parte vem da porcentagem que você digitou, não de uma posição de rolagem acompanhada. Salvar o progresso da página de leitura guarda a parte exata.',
    'You stopped at part {0} of {1}': 'Você parou na parte {0} de {1}',
    # mark-here-1112-b: the bookmark in the chapter being read
    'Mark here': 'Marcar aqui',
    'Mark here: save your place at {0}': 'Marcar aqui: salvar o seu lugar em {0}',
    'You stopped here — your bookmark is saved at this chapter, only on this machine.': 'Você parou aqui — o seu marcador está salvo neste capítulo, só nesta máquina.',
    'In the text itself, “Mark here” under a chapter saves that chapter, with nothing to pick.': 'No texto em si, “Marcar aqui”, embaixo de um capítulo, salva aquele capítulo, sem você precisar escolher nada.',
    # liv-1112-d: the file named first, one starter tag, own comment
    '<p>Only if you keep it: a file signed onto your shelf still needs the words below, because the record is your signed claim about it. If you picked the wrong file, you owe this page nothing — just go back.</p>': '<p>Só se você guardar: um arquivo assinado na sua prateleira ainda precisa das palavras aqui embaixo, porque a ficha é a sua declaração assinada sobre ele. Se você escolheu o arquivo errado, não deve nada a esta página — é só voltar.</p>',
    'to keep this file, fill in the words below first — nothing was added, and the file is still kept here': 'para guardar este arquivo, preencha primeiro as palavras aqui embaixo — nada foi adicionado, e o arquivo continua guardado aqui',
    '<p class="meta">A comment signed by the key that signed the article still shows and still counts as a comment, but it does not lift the article here — answering your own readers is not evidence readers came. Only signer keys this shelf knows from the signed records can be recognised; a second key is a stranger to it.</p>': '<p class="meta">Um comentário assinado pela chave que assinou o artigo continua aparecendo e continua contando como comentário, mas não levanta o artigo aqui — responder aos seus próprios leitores não é prova de que leitores vieram. Só dá para reconhecer as chaves de quem assinou que esta prateleira conhece pelos registros assinados; uma segunda chave é uma estranha para ela.</p>',
    # liv-1112-e: a broken PDF or DOCX is refused at the door
    'that PDF is broken or incomplete — LIV could not open its pages, so nothing was added. Check that the file opens where you got it; if it does not, bring another copy of the same work instead of this one': 'esse PDF está quebrado ou incompleto — o LIV não conseguiu abrir as páginas dele, então nada foi adicionado. Confira se o arquivo abre onde você pegou ele; se não abrir, traga outra cópia da mesma obra no lugar desta',
    'that file is named like a DOCX, but it is not a DOCX document LIV can check — nothing was added. It may be broken or incomplete, or another kind of file with its name changed. Check that it opens where you got it, and bring another copy, or add it under its real name instead': 'esse arquivo tem nome de DOCX, mas não é um documento DOCX que o LIV consiga conferir — nada foi adicionado. Ele pode estar quebrado ou incompleto, ou ser outro tipo de arquivo com o nome trocado. Confira se ele abre onde você pegou, e traga outra cópia, ou adicione ele com o nome de verdade',
    # liv-1202-a: honest import (damaged text, unreadable formats, blank text, duplicates)
    'That exact file is already on your shelf — same content, same work, nothing duplicated. Nothing you typed this time was applied: the title, kind, and license below stay exactly as they were signed before, even if you typed different ones now. A signed record is not edited by sending the same file again, so check the record below before trusting it as corrected.': 'Esse arquivo exato já está na sua prateleira — mesmo conteúdo, mesma obra, nada duplicado. Nada do que você digitou desta vez foi aplicado: o título, o tipo e a licença aqui embaixo ficam exatamente como foram assinados antes, mesmo se você digitou outros agora. Um registro assinado não se corrige enviando o mesmo arquivo de novo, então confira a ficha aqui embaixo antes de confiar que ela foi corrigida.',
    'already on this shelf — the title, kind, and license of this batch were NOT applied to it; its signed record stays as it was': 'já estava nesta prateleira — o título, o tipo e a licença deste lote NÃO foram aplicados a ele; a ficha assinada fica como estava',
    'that file is named {0}, but it carries no words — only spaces and line breaks, so nothing was added. Bring the copy that has the text in it': 'esse arquivo tem nome de {0}, mas não tem palavra nenhuma — só espaços e quebras de linha, então nada foi adicionado. Traga a cópia que tem o texto dentro',
    'This file has {0} [[0:place|places]] that could not be read, shown as � where they fall. The rest of the text reads as it was saved; the verified download is the exact file, damage included.': 'Este arquivo tem {0} [[0:lugar|lugares]] que não [[0:pôde|puderam]] ser [[0:lido|lidos]], [[0:mostrado|mostrados]] como � onde [[0:cai|caem]]. O resto do texto lê do jeito que foi salvo; o download verificado é o arquivo exato, com o estrago incluído.',
    '<p><strong>Kept, but it does not open here inside yet.</strong> LIV does not read HTML pages in place, and nothing in a saved page — scripts and links included — ever runs here. The verified download arrives as a plain .bin file, so nothing opens by itself; to open it outside, change the ending to .html and open it in your browser, only if you trust where it came from. To read it here, save the book as EPUB, PDF, or plain text and add that copy.</p>': '<p><strong>Guardado, mas ainda não abre aqui dentro.</strong> O LIV ainda não lê páginas HTML no lugar, e nada de uma página salva — scripts e links incluídos — roda aqui, nunca. O download verificado chega como arquivo .bin comum, para nada abrir sozinho; para abrir fora, troque o final para .html e abra no seu navegador, só se você confiar de onde ele veio. Para ler aqui, salve o livro em EPUB, PDF ou texto puro e adicione essa cópia.</p>',
    '<p><strong>Kept, but it does not open here inside yet.</strong> LIV does not read MOBI or AZW e-books in place — the format of a dedicated e-reader. The verified download arrives as a plain .bin file, so nothing opens by itself; to use it outside, change the ending back to .mobi (or .azw3) for your e-reader. To read it here, convert the book to EPUB and add that copy.</p>': '<p><strong>Guardado, mas ainda não abre aqui dentro.</strong> O LIV ainda não lê livros MOBI ou AZW no lugar — o formato de um leitor dedicado. O download verificado chega como arquivo .bin comum, para nada abrir sozinho; para usar fora, volte o final para .mobi (ou .azw3) para o seu leitor. Para ler aqui, converta o livro para EPUB e adicione essa cópia.</p>',
    '<p><strong>Kept, but it does not open here inside yet.</strong> LIV does not read RTF documents in place. The verified download arrives as a plain .bin file, so nothing opens by itself; to open it outside, change the ending to .rtf for your word processor. To read it here, export it as PDF, EPUB, or plain text and add that copy.</p>': '<p><strong>Guardado, mas ainda não abre aqui dentro.</strong> O LIV ainda não lê documentos RTF no lugar. O download verificado chega como arquivo .bin comum, para nada abrir sozinho; para abrir fora, troque o final para .rtf para o seu editor de texto. Para ler aqui, exporte em PDF, EPUB ou texto puro e adicione essa cópia.</p>',
    '<p><strong>Kept, but it does not open here inside yet.</strong> LIV does not read {0} in place. The verified download arrives as a plain .bin file, so nothing opens by itself; to use it outside, change the ending back to .{1}. To read it here, convert the book to EPUB or PDF and add that copy.</p>': '<p><strong>Guardado, mas ainda não abre aqui dentro.</strong> O LIV ainda não lê {0} no lugar. O download verificado chega como arquivo .bin comum, para nada abrir sozinho; para usar fora, volte o final para .{1}. Para ler aqui, converta o livro para EPUB ou PDF e adicione essa cópia.</p>',
    '<p><strong>Kept, but it does not open here inside.</strong> LIV cannot read this file in place and never runs it; the verified download arrives as a plain .bin file, so nothing opens by itself.</p>': '<p><strong>Guardado, mas não abre aqui dentro.</strong> O LIV não consegue ler este arquivo no lugar e nunca executa ele; o download verificado chega como arquivo .bin comum, para nada abrir sozinho.</p>',
    '<p>This work is on this shelf, kept whole — only reading it here inside is missing.</p>': '<p>Esta obra está nesta prateleira, guardada inteira — só falta ler ela aqui dentro.</p>',
    # liv-1252-b: the end of the book says so
    'You have reached the end of {0}': 'Você chegou ao fim de {0}',
    'This is the end of what LIV can show of {0} here': 'Este é o fim do que o LIV consegue mostrar de {0} aqui',
    'This showing is in part — a cut, a skipped chapter, or a page that could not be read whole is noted in the reading above, and the book itself goes on. Download the verified copy for the full book. Marking it finished is your call: it says you finished the book, not that this page showed it whole.': 'Esta leitura está em parte — um corte, um capítulo pulado ou uma página que não pôde ser lida inteira está anotado na leitura acima, e o livro em si continua. Baixe a cópia verificada para o livro completo. Marcar como terminado é decisão sua: isso diz que você terminou o livro, não que esta página mostrou ele inteiro.',
    'You have reached the end of {0}, with places that could not be read': 'Você chegou ao fim de {0}, com lugares que não puderam ser lidos',
    'The places shown as � in the text did not survive in this file, so this was the whole file, damage included — not a promise that every word of the book was here.': 'Os lugares mostrados como � no texto não sobreviveram neste arquivo, então isto foi o arquivo inteiro, com o estrago incluído — não uma promessa de que toda palavra do livro estava aqui.',
    'You already marked this book finished (100%). It waits under Finished on your shelf; marking a place or saving progress below starts it again whenever you want.': 'Você já marcou este livro como terminado (100%). Ele espera em Terminados, na sua prateleira; marcar um lugar ou salvar o progresso aqui embaixo começa ele de novo, quando você quiser.',
    'Your saved progress ({0}%) becomes 100%.': 'O seu progresso salvo ({0}%) passa para 100%.',
    'Marking it finished saves 100%, only on this machine.': 'Marcar como terminado guarda 100%, só nesta máquina.',
    'Your bookmark note stays exactly as it is.': 'A nota do seu marcador fica exatamente como está.',
    'The exact place you marked ({0}) is let go, because the book is over — Continue reading will no longer show this book.': 'O lugar exato que você marcou ({0}) é deixado de lado, porque o livro acabou — o Continuar lendo não vai mais mostrar este livro.',
    'The saved part is let go, because the book is over — Continue reading will no longer show this book.': 'A parte guardada é deixada de lado, porque o livro acabou — o Continuar lendo não vai mais mostrar este livro.',
    'I finished this book': 'Terminei este livro',
    'Read it again from the beginning': 'Reler do começo',
    "<p>When you reach the last part, the book says so: <em>You have reached the end</em>, with one <em>I finished this book</em> button and the way back to your shelf, to the beginning, or to the work's record. Finishing keeps your bookmark note and lets the marked place go, and the page says both before the click. A book LIV could only show in part never pretends to be whole there: its end is named as the end of what could be shown.</p>": '<p>Quando você chega à última parte, o livro diz: <em>Você chegou ao fim</em>, com um botão <em>Terminei este livro</em> e o caminho de volta para a sua prateleira, para o começo ou para a ficha da obra. Terminar mantém a nota do seu marcador e deixa o lugar marcado de lado, e a página diz as duas coisas antes do clique. Um livro que o LIV só conseguiu mostrar em parte nunca finge estar inteiro ali: o fim dele é nomeado como o fim do que deu para mostrar.</p>',
    # liv-1352-a: the copy checks the shelf, restore quarantines rot
    '<p>Before the file is handed to you, every book held here is checked against the hash that names it. If a work is already damaged or incomplete on this disk, this page says which ones first and asks — a safety copy never pretends a damaged shelf is healthy.</p>': '<p>Antes de o arquivo chegar a você, cada livro guardado aqui é conferido contra o hash que dá nome a ele. Se uma obra já estiver danificada ou incompleta neste disco, esta página diz quais são, antes, e pergunta — uma cópia de segurança nunca finge que uma prateleira danificada está saudável.</p>',
    "<p><strong>On Windows, with the installed app, there is no <code>cypherlibrary</code> command</strong> — the installer never created one, so the two commands above would only answer that the command does not exist. The program is already on the machine, though, inside the app's own folder. Put the copy in a folder of its own, open the Terminal (PowerShell) in that folder, and run these two lines exactly as they stand, one at a time. They name the app's usual folder; if you chose another folder when installing, that is the only part to change:</p>": '<p><strong>No Windows, com o aplicativo instalado, não existe um comando <code>cypherlibrary</code></strong> — o instalador nunca criou um, então os dois comandos acima só responderiam que o comando não existe. O programa já está na máquina, porém, dentro da pasta do próprio aplicativo. Ponha a cópia numa pasta só dela, abra o Terminal (PowerShell) nessa pasta e rode estas duas linhas exatamente como estão, uma de cada vez. Elas nomeiam a pasta de sempre do aplicativo; se você escolheu outra pasta ao instalar, essa é a única parte a trocar:</p>',
    '<p>If the copy itself has a rotten stretch — an old external drive, a tired pen drive — one damaged book no longer condemns the rest: everything that checks out comes back, the blocks that do not go to a named <code>quarantine</code> folder inside the restored shelf, with a note saying why each one stayed out, and the final summary in the terminal is in Portuguese, naming by title what came back whole and what did not. Nothing unverified enters as a whole book, and nothing is silently deleted. A copy cut in the middle also gives back what it can prove: new copies keep the catalog at the start and each book together, so the part that is present brings back whole books first; a copy made by an older version and cut before its catalog cannot name its books, and restoring says so in Portuguese instead of pretending. Exit code 3 means it came back incomplete.</p>': '<p>Se a própria cópia tiver um trecho podre — um disco externo velho, um pen drive cansado — um livro danificado não condena mais o resto: tudo o que confere volta, os blocos que não conferem vão para uma pasta nomeada <code>quarantine</code>, dentro da prateleira restaurada, com um bilhete dizendo por que cada um ficou de fora, e o resumo final no terminal é em português, nomeando pelo título o que voltou inteiro e o que não voltou. Nada sem conferência entra como livro íntegro, e nada é apagado em silêncio. Uma cópia cortada no meio também devolve o que dá para provar: as cópias novas guardam o catálogo no começo e cada livro junto, então a parte presente traz primeiro os livros inteiros; uma cópia de versão antiga cortada antes do catálogo não consegue nomear os livros dela, e a restauração diz isso em português em vez de fingir. Código de saída 3 quer dizer que voltou incompleta.</p>',
    'Before you download: {0} [[0:work|works]] on this shelf [[0:is|are]] already damaged or incomplete on this disk.': 'Antes de você baixar: {0} [[0:obra|obras]] desta prateleira já [[0:está|estão]] [[0:danificada|danificadas]] ou [[0:incompleta|incompletas]] neste disco.',
    'Before you download: no work held here is damaged, but some loose blocks on this disk did not check out.': 'Antes de você baixar: nenhuma obra guardada aqui está danificada, mas alguns blocos soltos neste disco não conferiram.',
    '<p>Every book was checked against the hash that names it, and these did not check out:</p>': '<p>Cada livro foi conferido contra o hash que dá nome a ele, e estes não conferiram:</p>',
    '{0} [[0:damaged block|damaged blocks]], {1} missing, of {2}': '{0} [[0:bloco danificado|blocos danificados]], {1} faltando, de {2}',
    'And {0} more [[0:damaged work|damaged works]] not listed here.': 'E mais {0} [[0:obra danificada|obras danificadas]] que não [[0:está|estão]] nesta lista.',
    '{0} [[0:damaged block|damaged blocks]] [[0:belongs|belong]] to no work held here.': '{0} [[0:bloco danificado|blocos danificados]] não [[0:pertence|pertencem]] a nenhuma obra guardada aqui.',
    '<p>The copy is still worth making — every healthy work, your drafts, your progress, and your identity ride it — but it carries this damage exactly as it is; a copy does not repair a book. A book that came with LIV itself can be brought back from its own record page, and a file of yours can be added again if you still have it; fixing first and copying after is the better order when you can. Either way, you now know, instead of finding out on the day you need the copy.</p>': '<p>A cópia continua valendo a pena — cada obra saudável, os seus rascunhos, o seu progresso e a sua identidade vão nela —, mas ela carrega este dano exatamente como ele está; uma cópia não conserta um livro. Um livro que veio com o próprio LIV pode ser trazido de volta pela ficha dele, e um arquivo seu pode ser adicionado de novo, se você ainda tiver ele; consertar antes e copiar depois é a ordem melhor, quando der. De um jeito ou de outro, agora você sabe — em vez de descobrir no dia em que precisar da cópia.</p>',
    '<p><button class="primary" type="submit">Download the copy anyway, damage included</button></p></form>': '<p><button class="primary" type="submit">Baixar a cópia mesmo assim, com o dano incluído</button></p></form>',
    '<p><a href="/backup">Not now — back to the safety copy page</a></p>': '<p><a href="/backup">Agora não — voltar à página da cópia de segurança</a></p>',
    # liv-1352-d: walk the occurrences; a damaged book says so
    'First': 'Primeira',
    'Last': 'Última',
    'Go to page': 'Ir à página',
    'Previous': 'Anterior',
    'Next occurrence': 'Próxima ocorrência',
    'Next place': 'Próximo lugar',
    'Back to the list': 'Voltar à lista',
    'Occurrences of your search': 'Ocorrências da sua busca',
    'Occurrence {0} of {1}': 'Ocorrência {0} de {1}',
    'Place {0} of {1}': 'Lugar {0} de {1}',
    'Occurrence {0} of the first {1} listed': 'Ocorrência {0} das primeiras {1} listadas',
    'Place {0} of the first {1} listed': 'Lugar {0} dos primeiros {1} listados',
    'damaged here': 'danificado aqui',
    '<p><span class="badge">damaged here</span> <strong>This book is on your shelf, but its copy here is damaged.</strong> It was here whole -- this is not a book that never arrived.': '<p><span class="badge">danificado aqui</span> <strong>Este livro está na sua prateleira, mas a cópia dele aqui está danificada.</strong> Ele esteve aqui inteiro — não é um livro que nunca chegou.',
    '{0} of its {1} [[1:piece|pieces]] [[0:is|are]] missing or no longer [[0:checks|check]] out.': '{0} de {1} [[1:pedaço|pedaços]] dele [[0:está|estão]] faltando ou não [[0:confere|conferem]] mais.',
    'At least one piece of it no longer checks out.': 'Pelo menos um pedaço dele não confere mais.',
    'A disk can do this quietly, and LIV only found it because every piece is checked against its fingerprint: it will not show or hand over bytes it cannot verify, so the damaged copy is not served as if it were the book. Nothing else on your shelf is touched by this.</p>': 'Um disco pode fazer isso em silêncio, e o LIV só achou porque cada pedaço é conferido contra a impressão digital dele: ele não mostra nem entrega bytes que não consegue verificar, então a cópia danificada não é servida como se fosse o livro. Nada mais na sua prateleira é tocado por isso.</p>',
    '<p>What you can do, with no network: if you still have the original file, <a href="/add">add it again</a> -- the same bytes are the same work, and adding them repairs this copy. If you made a <a href="/backup">safety copy</a> before the damage, the whole book is in there, and that page says how a shelf comes back from one. The catalog record, your progress, and your notes stay exactly as they are either way.</p>': '<p>O que você pode fazer, sem rede nenhuma: se você ainda tem o arquivo original, <a href="/add">adicione ele de novo</a> — os mesmos bytes são a mesma obra, e adicionar conserta esta cópia. Se você fez uma <a href="/backup">cópia de segurança</a> antes do dano, o livro inteiro está lá dentro, e aquela página diz como uma prateleira volta de uma cópia dessas. A ficha, o seu progresso e as suas notas ficam exatamente como estão, de um jeito ou de outro.</p>',
    'Damaged on this disk': 'Danificados neste disco',
    'damaged on this disk': 'danificado neste disco',
    'See the way back': 'Ver o caminho de volta',
    'It was here whole — this is not a book that never arrived. It ships with the LIV itself, so its record page brings the whole copy back, with no network and nothing to download.': 'Ele esteve aqui inteiro — não é um livro que nunca chegou. Ele vem com o próprio LIV, então a ficha dele traz a cópia inteira de volta, sem rede e sem baixar nada.',
    'It was here whole — this is not a book that never arrived. If you still have the original file, adding it again repairs this copy; a safety copy from before the damage also holds it whole. The record page says how.': 'Ele esteve aqui inteiro — não é um livro que nunca chegou. Se você ainda tem o arquivo original, adicionar ele de novo conserta esta cópia; uma cópia de segurança de antes do dano também guarda ele inteiro. A ficha diz como.',
    'Search matches whole words only: the start of a word finds nothing, so type the word whole.': 'A busca é por palavra inteira: o começo de uma palavra não acha nada, então digite a palavra inteira.',
    'in the text LIV can show': 'no texto que o LIV consegue mostrar',
    'It was here whole; its record page says the way back.': 'Ele esteve aqui inteiro; a ficha dele diz o caminho de volta.',
    '{0} [[0:work|works]] on this shelf [[0:is|are]] damaged on this disk.': '{0} [[0:obra|obras]] desta prateleira [[0:está|estão]] [[0:danificada|danificadas]] neste disco.',
    '<p><span class="badge">damaged on this disk</span> <strong>This book is on your shelf, but its copy here is damaged.</strong> It was here whole. This book ships with the LIV itself, so you can bring the whole copy back right now, with no network and nothing to download.</p>': '<p><span class="badge">danificado neste disco</span> <strong>Este livro está na sua prateleira, mas a cópia dele aqui está danificada.</strong> Ele esteve aqui inteiro. Este livro vem com o próprio LIV, então você pode trazer a cópia inteira de volta agora, sem rede e sem baixar nada.</p>',
    '<p><strong>Do not close LIV yet.</strong> Among the works named above, these are damaged on the disk but still whole in the copy open right now — LIV just checked them against their fingerprints. Download each one now and keep the file somewhere safe: when LIV closes, the memory goes and only the damage remains. With the file kept, reopen LIV and add it again, and the copy here is repaired.</p>': '<p><strong>Não feche o LIV ainda.</strong> Entre as obras nomeadas acima, estas estão danificadas no disco, mas ainda inteiras na cópia aberta agora — o LIV acabou de conferir cada uma contra a impressão digital dela. Baixe cada uma agora e guarde o arquivo num lugar seguro: quando o LIV fechar, a memória some e só resta o dano. Com o arquivo guardado, reabra o LIV e adicione ele de novo, e a cópia daqui se conserta.</p>',
    'download the verified copy now': 'baixe a cópia verificada agora',
    '[[0:It was|They were]] here whole, and [[0:it is|they are]] not counted among the works held here.': '[[0:Ela esteve|Elas estiveram]] aqui [[0:inteira|inteiras]], e não [[0:entra|entram]] na conta das obras guardadas aqui.',
    '[[0:It stands|They stand]] first below, under [[0:its|their]] own heading, each card naming the way back.': '[[0:Ela fica|Elas ficam]] logo abaixo, em primeiro lugar, sob o título [[0:dela|delas]], cada cartão dizendo o caminho de volta.',
    'See [[0:it|them]] on the shelf': 'Veja [[0:ela|elas]] na prateleira',
    '[[0:it stands|they stand]] first there, under [[0:its|their]] own heading, each card naming the way back.': '[[0:ela fica|elas ficam]] em primeiro lugar lá, sob o título [[0:dela|delas]], cada cartão dizendo o caminho de volta.',
    'The shelf': 'A prateleira',
    "damaged books stand first there, and every damaged card, an article's in its own tab included, names the way back.": 'os livros danificados ficam em primeiro lugar lá, e cada cartão danificado, inclusive o de um artigo na aba dele, diz o caminho de volta.',
    'Searching inside your books': 'Buscando dentro dos seus livros',
    '<h1>Searching inside your books</h1>': '<h1>Buscando dentro dos seus livros</h1>',
    'Your search: {0}': 'A sua busca: {0}',
    '{0} of {1} [[1:work|works]] read and checked.': '{0} de {1} [[1:obra lida e conferida|obras lidas e conferidas]].',
    '{0} of {1} [[1:work|works]] searched.': '{0} de {1} [[1:obra buscada|obras buscadas]].',
    'Finishing this pass.': 'Terminando esta passagem.',
    'It started {0} [[0:second|seconds]] ago.': 'Começou há {0} [[0:segundo|segundos]].',
    'No estimate is promised: this page reloads by itself every few seconds, and the time above is the real time this preparation has been running.': 'Nenhuma estimativa é prometida: esta página recarrega sozinha a cada poucos segundos, e o tempo acima é o tempo real que esta preparação já está rodando.',
    'LIV is downloading this book from the signed catalog and checking every byte against the signed hash before it goes on your shelf. A big book on a slow connection can take minutes -- you do not need to do anything, and clicking Download again does not make it faster: this page moves on by itself and shows the book on your shelf as soon as it is ready.': 'O LIV está baixando este livro do catálogo assinado e conferindo cada byte contra o hash assinado antes de ele entrar na sua prateleira. Um livro grande numa conexão lenta pode levar minutos — você não precisa fazer nada, e clicar em Baixar de novo não acelera: esta página avança sozinha e mostra o livro na sua prateleira assim que ele estiver pronto.',
    'No estimate is promised: this page reloads by itself every few seconds, and the time above is the real time this download has been running.': 'Nenhuma estimativa é prometida: esta página recarrega sozinha a cada poucos segundos, e o tempo acima é o tempo real que este download já está rodando.',
    'Back to new books': 'Voltar aos livros novos',
    '{0} was already on your shelf -- an earlier click had already downloaded and verified it, so nothing was downloaded again.': '{0} já estava na sua prateleira — um clique anterior já tinha baixado e conferido o livro, então nada foi baixado de novo.',
    '<h1>This download no longer counts</h1>': '<h1>Este download não conta mais</h1>',
    'This download no longer counts': 'Este download não conta mais',
    'LIV was restarted, or this address is old, so the download it named is over — nothing was removed. Check for new books again and download the book once more if it is not on your shelf.': 'O LIV foi reiniciado, ou este endereço é antigo, então o download que ele nomeava acabou — nada foi removido. Verifique os livros novos de novo e baixe o livro outra vez se ele não estiver na sua prateleira.',
    'If you close LIV while this preparation is still running, the part already prepared is not kept: the preparation starts again from the beginning next time you open this book. The book itself stays safe on your shelf either way -- only the preparation is lost.': 'Se você fechar o LIV enquanto esta preparação ainda estiver rodando, a parte já preparada não é guardada: a preparação começa de novo do início na próxima vez que você abrir este livro. O livro em si continua seguro na sua prateleira de qualquer jeito — só a preparação se perde.',
    'Starting -- checking what is kept on your shelf.': 'Começando — conferindo o que está guardado na sua prateleira.',
    'Another search inside the books is running first. This one starts by itself as soon as that one finishes -- one at a time, so neither slows the other down.': 'Outra busca dentro dos livros está rodando primeiro. Esta começa sozinha assim que aquela terminar — uma de cada vez, para nenhuma deixar a outra lenta.',
    'There are two passes: first every kept work is read and checked against its fingerprint, then the words are searched -- so the count starts over once, and that is progress, not a restart. The first search of a session is the slow one; later searches answer from what this session already read.': 'São duas passagens: primeiro cada obra guardada é lida e conferida contra a impressão digital dela, depois as palavras são buscadas — então a contagem recomeça uma vez, e isso é progresso, não um recomeço. A primeira busca de uma sessão é a lenta; as seguintes respondem a partir do que esta sessão já leu.',
    'Nothing is downloaded and the network stays as you left it: this only reads the works kept on this computer.': 'Nada é baixado e a rede fica como você deixou: isto só lê as obras guardadas neste computador.',
    'This page reloads itself every {0} seconds -- the whole page, so a screen reader starts over: the focus lands on the count each time, but wherever you had tabbed to is lost. If that gets in your way, stop the automatic updating and update when you want; the search continues either way, and you can use the rest of LIV meanwhile.': 'Esta página recarrega sozinha a cada {0} segundos — a página inteira, então um leitor de tela recomeça: o foco pousa na contagem a cada vez, mas o lugar até onde você tinha ido com o teclado se perde. Se isso atrapalhar você, pare a atualização automática e atualize quando quiser; a busca continua de qualquer jeito, e você pode usar o resto do LIV enquanto isso.',
    'This page will not reload by itself: update when you want to see the count, and when the search is done, updating shows the results. The search continues here meanwhile, and you can use the rest of LIV.': 'Esta página não vai recarregar sozinha: atualize quando você quiser ver a contagem e, quando a busca terminar, atualizar mostra os resultados. A busca continua aqui enquanto isso, e você pode usar o resto do LIV.',
    'This search did not finish': 'Esta busca não terminou',
    '<h1>This search did not finish</h1>': '<h1>Esta busca não terminou</h1>',
    'Something went wrong while searching inside your books, so there are no results to show -- nothing on your shelf was changed. Try the same search again; if it keeps happening, the shelf itself is still there to browse.': 'Algo deu errado ao buscar dentro dos seus livros, então não há resultados para mostrar — nada na sua prateleira foi mudado. Tente a mesma busca de novo; se continuar acontecendo, a prateleira em si continua aí para você navegar.',
    'Try this search again': 'Tentar esta busca de novo',
    '{0} searches inside the books are already running or waiting, so this one did not start. Give them a moment and try again -- nothing was searched now.': '{0} buscas dentro dos livros já estão rodando ou esperando, então esta não começou. Dê um momento para elas e tente de novo — nada foi buscado agora.',
    'This preparation no longer counts': 'Esta preparação não vale mais',
    '<h1>This preparation no longer counts</h1>': '<h1>Esta preparação não vale mais</h1>',
    'LIV was restarted, or this address is old, so the preparation it named is over — nothing was removed: the book is still on your shelf. Open it again and LIV prepares it once more.': 'O LIV foi reiniciado, ou este endereço é velho, então a preparação que ele nomeava acabou — nada foi removido: o livro continua na sua prateleira. Abra o livro de novo e o LIV o prepara outra vez.',
    'This search no longer counts': 'Esta busca não vale mais',
    '<h1>This search no longer counts</h1>': '<h1>Esta busca não vale mais</h1>',
    'It expired, or the address is old, so nothing was searched now. Type the words again and LIV searches the shelf as it is.': 'Ela expirou, ou o endereço é velho, então nada foi buscado agora. Digite as palavras de novo e o LIV busca a prateleira como ela está.',
    'Your shelf changed after this search ran, so these results are the shelf as it was searched.': 'A sua prateleira mudou depois que esta busca rodou, então estes resultados são a prateleira como ela foi buscada.',
    'Search the shelf as it is now': 'Buscar a prateleira como ela está agora',
    # reading places in TXT, MD, and PDF (hidden clients 2026-12-18 16:32)
    '{0}% of the book · “{1}”': '{0}% do livro · “{1}”',
    'Place where you stopped': 'Lugar onde você parou',
    'That is the place you marked; no scroll position is tracked.': 'Esse é o lugar que você marcou; nenhuma posição de rolagem é acompanhada.',
    'No exact place was saved with this progress, so this jumps to the last reading place at or before the percent you typed, not a tracked scroll position. “Mark here” in the text keeps the exact place from now on.': 'Nenhum lugar exato foi guardado com esse progresso, então isto pula para o último lugar de leitura na porcentagem que você digitou ou antes dela, não uma posição de rolagem acompanhada. “Marcar aqui”, no texto, guarda o lugar exato daqui em diante.',
    'Continue opens at the beginning (approximate): the percent you typed still falls before the first reading place in this book. “Mark here” in the text keeps the exact place from now on.': 'O Continuar abre no começo (aproximado): a porcentagem que você digitou ainda cai antes do primeiro lugar de leitura deste livro. “Marcar aqui”, no texto, guarda o lugar exato daqui em diante.',
    'This file has no chapters of its own, so LIV puts reading places through the text, at paragraph starts a few pages apart — nothing in the text is changed. The percent is worked out from the book itself; Continue reading then opens right at that place. Kept only on this machine.': 'Este arquivo não tem capítulos próprios, então o LIV põe lugares de leitura ao longo do texto, em começos de parágrafo de poucas em poucas páginas — nada no texto é mudado. A porcentagem é calculada do próprio livro; o Continuar lendo então abre bem nesse lugar. Guardado só nesta máquina.',
    "The places are this work's own headings, with a reading place added where a stretch runs long without one — nothing in the text is changed. The percent is worked out from the book itself; Continue reading then opens right at that place. Kept only on this machine.": 'Os lugares são os títulos da própria obra, com um lugar de leitura a mais onde um trecho corre longo sem nenhum — nada no texto é mudado. A porcentagem é calculada do próprio livro; o Continuar lendo então abre bem nesse lugar. Guardado só nesta máquina.',
    "The places are this PDF's own pages — spaced, in a very long PDF — with a reading place added where a page runs long. The percent is worked out from the book itself; Continue reading then opens right at that place. Kept only on this machine.": 'Os lugares são as páginas do próprio PDF — espaçadas, num PDF muito longo — com um lugar de leitura a mais onde uma página corre longa. A porcentagem é calculada do próprio livro; o Continuar lendo então abre bem nesse lugar. Guardado só nesta máquina.',
    'In the text itself, “Mark here” at a place saves that place, with nothing to pick.': 'No texto em si, “Marcar aqui”, num lugar, salva aquele lugar, sem você precisar escolher nada.',
    'You stopped here — your bookmark is saved at this place, only on this machine.': 'Você parou aqui — o seu marcador está salvo neste lugar, só nesta máquina.',
    'that place is not in this book here, so nothing was changed. Open the book and pick a place from its own list.': 'esse lugar não está neste livro aqui, então nada foi mudado. Abra o livro e escolha um lugar da lista dele.',
    'Changing only the bookmark note keeps that exact place. If you change the percent or the status, the exact place is let go on purpose, and Continue uses the new percent (and the part you are on, when you save from the reading page) instead.': 'Mudar só a nota do marcador mantém esse lugar exato. Se você mudar a porcentagem ou a situação, o lugar exato sai de propósito, e o Continuar passa a usar a porcentagem nova (e a parte onde você está, quando você salva da página de leitura).',
    # liv-1632-d: a damaged reading-progress file is announced
    'Your reading progress file could not be read whole.': 'O arquivo do seu progresso de leitura não pôde ser lido inteiro.',
    'Your books are untouched — this is only where you stopped in each one, with your bookmark notes.': 'Os seus livros estão intactos — isso é só onde você parou em cada um, com as suas notas de marcador.',
    '{0} [[0:saved place came|saved places came]] back complete and checked.': '{0} [[0:lugar salvo voltou|lugares salvos voltaram]] [[0:inteiro e conferido|inteiros e conferidos]].',
    'No saved place could be brought back from it — nothing was invented.': 'Nenhum lugar salvo pôde voltar dele — nada foi inventado.',
    '{0} complete [[0:record|records]] did not pass the same checks a healthy file passes, so [[0:it was|they were]] not brought back.': '{0} [[0:registro completo|registros completos]] não [[0:passou|passaram]] pelas mesmas conferências que um arquivo são passa, então não [[0:voltou|voltaram]].',
    'The rest of the file could not be read, so LIV cannot know how many saved places were in it; only complete, checked records came back, never a guess.': 'O resto do arquivo não pôde ser lido, então o LIV não tem como saber quantos lugares salvos havia nele; só voltaram registros completos e conferidos, nunca um chute.',
    'Everything complete in it came back.': 'Tudo o que estava completo nele voltou.',
    'The damaged original was kept aside, untouched, as {0} in the shelf folder — saving new progress never overwrites it.': 'O original danificado foi guardado de lado, intacto, como {0} na pasta da prateleira — salvar progresso novo nunca sobrescreve ele.',
    'Writing the recovered places back failed this time, so they are here this session only; the kept original still holds them.': 'Gravar os lugares recuperados de volta falhou desta vez, então eles estão aqui só nesta sessão; o original guardado continua com eles.',
    'There are already {0} kept damaged copies in the shelf folder, the most LIV keeps, so nothing was deleted to make room: the damaged file was left exactly where it is, and new progress will not be saved over it. Move or delete an old kept copy (its name starts with reading.json.damaged-) and reopen LIV.': 'Já há {0} cópias danificadas guardadas na pasta da prateleira, o máximo que o LIV guarda, então nada foi apagado para abrir espaço: o arquivo danificado ficou exatamente onde está, e progresso novo não será salvo por cima dele. Mova ou apague uma cópia guardada antiga (o nome dela começa com reading.json.damaged-) e reabra o LIV.',
    'LIV could not move the damaged file aside, so it was left exactly where it is and new progress will not be saved over it. Check the shelf folder can be written, then reopen LIV.': 'O LIV não conseguiu guardar o arquivo danificado de lado, então ele ficou exatamente onde está e progresso novo não será salvo por cima dele. Veja se dá para escrever na pasta da prateleira e reabra o LIV.',
    # restoring in the window (2026-12-18)
    '<h1>What is in this copy</h1>': '<h1>O que há nesta cópia</h1>',
    "<p>What a copy never carries: the network settings (the restored shelf starts with the network off, and restoring dials nobody), the derived caches (a book's first opening may take a while again), and the local trash. If the network is on here now, confirming turns it off first and waits for any round in flight to finish.</p>": '<p>O que uma cópia nunca carrega: as configurações da rede (a prateleira restaurada começa com a rede desligada, e restaurar não liga para ninguém), os caches derivados (a primeira abertura de um livro pode demorar de novo) e a lixeira local. Se a rede estiver ligada aqui agora, confirmar desliga ela primeiro e espera qualquer rodada em andamento terminar.</p>',
    '<h1>Your shelf is back</h1>': '<h1>A sua prateleira voltou</h1>',
    '<p><a href="/shelf">Go to your shelf</a></p>': '<p><a href="/shelf">Ir para a sua prateleira</a></p>',
    '<p><label>Safety copy file (.zip)<br><input type="file" name="copy" accept=".zip,application/zip" required></label></p><p><button class="primary" type="submit">Check this copy and show me what is inside</button></p></form>': '<p><label>Arquivo da cópia de segurança (.zip)<br><input type="file" name="copy" accept=".zip,application/zip" required></label></p><p><button class="primary" type="submit">Conferir esta cópia e me mostrar o que há dentro</button></p></form>',
    'no date stated': 'sem data declarada',
    '<p><strong>This copy was cut short or its tail was damaged.</strong> What is shown above is what could be proved from the part that is present, each file checked exactly as in a whole copy; the rest is not in the file, and nothing was guessed.</p>': '<p><strong>Esta cópia foi cortada ou o fim dela está danificado.</strong> O que está acima é o que pôde ser provado da parte que está presente, cada arquivo conferido exatamente como numa cópia inteira; o resto não está no arquivo, e nada foi chutado.</p>',
    '<p><button type="submit">Not now — throw the checked copy away and change nothing</button></p></form>': '<p><button type="submit">Agora não — jogar a cópia conferida fora e não mudar nada</button></p></form>',
    "You picked {0}. The copy says it was made on {1}. LIV checked every file against its hash and opened the shelf inside; these are that shelf's real counts, not the file's say-so. Nothing has been applied yet — your shelf is exactly as it was.": 'Você escolheu {0}. A cópia diz que foi feita em {1}. O LIV conferiu cada arquivo contra o hash dele e abriu a prateleira de dentro; estas são as contagens reais dessa prateleira, não a palavra do arquivo. Nada foi aplicado ainda — a sua prateleira está exatamente como estava.',
    '{0} [[0:work|works]] whole, of {1} in the copy; {2} [[2:work|works]] in the catalog altogether': '{0} [[0:obra inteira|obras inteiras]], de {1} na cópia; {2} [[2:obra|obras]] no catálogo ao todo',
    '{0} [[0:collection|collections]], {1} [[1:draft|drafts]], {2} [[2:saved reading place|saved reading places]]': '{0} [[0:coleção|coleções]], {1} [[1:rascunho|rascunhos]], {2} [[2:lugar de leitura salvo|lugares de leitura salvos]]',
    '{0} [[0:file|files]], {1} in all': '{0} [[0:arquivo|arquivos]], {1} ao todo',
    '<p>Blocks that did not check out never enter as a whole book; the ones that could be read stay in a named <code>quarantine</code> folder inside the restored shelf, with a note saying why.</p>': '<p>Blocos que não conferiram nunca entram como um livro inteiro; os que puderam ser lidos ficam numa pasta nomeada <code>quarantine</code> dentro da prateleira restaurada, com uma nota dizendo por quê.</p>',
    'If you confirm, this copy becomes the shelf in {0} — the one the icon opens. The shelf that is there now is kept aside whole beside it, under a dated name the next page shows you; nothing is deleted, and restoring the wrong copy can be undone by hand or by restoring another copy.': 'Se você confirmar, esta cópia vira a prateleira em {0} — a que o ícone abre. A prateleira que está lá agora é guardada inteira de lado, ao lado dela, com um nome com data que a próxima página mostra para você; nada é apagado, e restaurar a cópia errada pode ser desfeito à mão ou restaurando outra cópia.',
    'The copy is now the shelf in {0}, open in this window already — no restart, and the icon opens this same shelf from now on. {1} [[1:work|works]] [[1:is|are]] whole here. The network is off; turn it on again yourself if you want it.': 'A cópia agora é a prateleira em {0}, já aberta nesta janela — sem reiniciar, e o ícone abre esta mesma prateleira daqui em diante. {1} [[1:obra está inteira|obras estão inteiras]] aqui. A rede está desligada; ligue de novo você mesmo, se quiser.',
    'These parts of the shelf were missing or did not check out, so they do not come back: {0}.': 'Estas partes da prateleira faltavam ou não conferiram, então elas não voltam: {0}.',
    '{0} [[0:work|works]] in this copy [[0:is|are]] damaged or incomplete:': '{0} [[0:obra|obras]] nesta cópia [[0:está danificada ou incompleta|estão danificadas ou incompletas]]:',
    '<p><label><input type="checkbox" name="confirm" value="1" required> Yes — make this copy my shelf, keeping the current one aside</label></p><p><button class="primary" type="submit">Restore this copy now</button></p></form>': '<p><label><input type="checkbox" name="confirm" value="1" required> Sim — fazer desta cópia a minha prateleira, guardando a atual de lado</label></p><p><button class="primary" type="submit">Restaurar esta cópia agora</button></p></form>',
    'The shelf that was here before was kept whole, untouched, in {0}. LIV never deletes it: keep it until you are sure, then delete that folder yourself if you want the room back.': 'A prateleira que estava aqui antes foi guardada inteira, intacta, em {0}. O LIV nunca apaga ela: guarde até ter certeza, e depois apague aquela pasta você mesmo, se quiser o espaço de volta.',
    '{0} [[0:work|works]] came back damaged or incomplete, named on the page before this one; everything that checked out is whole, and nothing unverified entered as a book.': '{0} [[0:obra voltou|obras voltaram]] [[0:danificada ou incompleta|danificadas ou incompletas]], [[0:nomeada|nomeadas]] na página antes desta; tudo o que conferiu está inteiro, e nada sem conferência entrou como livro.',
    'The window restores a copy of up to {0}, and needs room for it again on this disk while it is checked. A larger copy still restores by the terminal, with the restore command. Only restore a copy that is yours or that you trust: the checks prove the file is consistent and the shelf opens, not whose shelf it was, and a copy made here carries a private key.': 'A janela restaura uma cópia de até {0}, e precisa de espaço para ela de novo neste disco enquanto ela é conferida. Uma cópia maior continua restaurando pelo terminal, com o comando de restauração. Restaure só uma cópia que é sua ou em que você confia: as conferências provam que o arquivo é consistente e que a prateleira abre, não de quem ela era, e uma cópia feita aqui carrega uma chave privada.',
    "<p>If the copy you have carries a different name — an older copy, or one made another day — put that file's real name in the first command instead; restoring does not care what the file is called. If a folder called <code>restored-shelf</code> already exists there and is not empty, choose another new folder name and use it in both commands. If you run the single-file app, replace <code>cypherlibrary</code> with <code>python3 cypherlibrary.pyz</code> in both. The terminal answers in Portuguese first, with technical detail in English after it. The derived caches stay out of the copy, so the first opening of a book after restoring may take a while again while its reading is prepared; the book itself is whole, and later openings are quick.</p>": '<p>Se a cópia que você tem carrega outro nome — uma cópia antiga, ou uma feita outro dia — ponha o nome real daquele arquivo no primeiro comando; restaurar não se importa com o nome do arquivo. Se uma pasta chamada <code>restored-shelf</code> já existir lá e não estiver vazia, escolha outro nome de pasta nova e use ele nos dois comandos. Se você usa o aplicativo de arquivo único, troque <code>cypherlibrary</code> por <code>python3 cypherlibrary.pyz</code> nos dois. O terminal responde em português primeiro, com o detalhe técnico em inglês depois. Os caches derivados ficam fora da cópia, então a primeira abertura de um livro depois de restaurar pode demorar de novo enquanto a leitura dele é preparada; o livro em si está inteiro, e as aberturas seguintes são rápidas.</p>',
    '<p>Pick a safety copy file and LIV checks it whole first — every file against its hash, the shelf inside really opened — and shows you what is in it before anything is applied. Previewing changes nothing. Only if you confirm does the copy become this shelf, in this same folder, so the icon opens the restored shelf; the shelf that is here now is kept aside whole, in a folder the next page names, until you delete it yourself. Nothing is merged, nothing is overwritten, and the network stays off: a copy carries no network settings.</p>': '<p>Escolha um arquivo de cópia de segurança e o LIV confere ele inteiro primeiro — cada arquivo contra o hash dele, a prateleira de dentro realmente aberta — e mostra para você o que há nele antes de qualquer coisa ser aplicada. Ver a prévia não muda nada. Só se você confirmar a cópia vira esta prateleira, nesta mesma pasta, então o ícone abre a prateleira restaurada; a prateleira que está aqui agora é guardada inteira de lado, numa pasta que a próxima página nomeia, até você apagar ela mesmo. Nada é misturado, nada é sobrescrito, e a rede continua desligada: uma cópia não carrega configurações de rede.</p>',
    'That copy is larger than the window restores (over {0}), so nothing was checked or changed. The terminal restore command restores a copy of any size.': 'Essa cópia é maior do que a janela restaura (mais de {0}), então nada foi conferido nem mudado. O comando de restauração no terminal restaura uma cópia de qualquer tamanho.',
    'That checked copy no longer counts — it expired, was already used, or the page is old — so nothing was changed. Pick the file again and LIV checks it anew.': 'Essa cópia conferida não vale mais — ela expirou, já foi usada, ou a página é velha — então nada foi mudado. Escolha o arquivo de novo e o LIV confere ele outra vez.',
    'The checked copy was thrown away and nothing was changed. Your shelf is exactly as it was.': 'A cópia conferida foi jogada fora e nada foi mudado. A sua prateleira está exatamente como estava.',
    'Nothing was restored: the box that says this copy becomes your shelf was not ticked.': 'Nada foi restaurado: a caixa que diz que esta cópia vira a sua prateleira não foi marcada.',
    'LIV is still stocking books or searching inside them, so the shelf was not swapped under that work. Wait for it to finish and confirm again; the checked copy is still here.': 'O LIV ainda está abastecendo livros ou buscando dentro deles, então a prateleira não foi trocada embaixo desse trabalho. Espere ele terminar e confirme de novo; a cópia conferida continua aqui.',
    "<p>The terminal path still exists, for a copy past the window's cap or a shelf folder whose parent cannot be written. It never overwrites or merges into an existing shelf — it writes only into a new, empty folder, checking every file against its hash first, so the old shelf is never touched. The installed Windows app does not let you choose the folder, though: it always opens its own (<code>%LOCALAPPDATA%\\CypherLibrary</code>, unless <code>CYPHERLIBRARY_DATA</code> says otherwise), so a shelf restored this way is opened by naming its folder in the second command below, not by double-clicking the app — that is what restoring in the window above avoids. Put the downloaded file in a folder of its own, open a terminal in that folder, and run these two commands exactly as they stand — the first restores into a new folder called <code>restored-shelf</code>, the second opens that restored shelf in your browser:</p>": '<p>O caminho pelo terminal continua existindo, para uma cópia acima do teto da janela ou uma pasta de prateleira cuja pasta-mãe não pode ser escrita. Ele nunca sobrescreve nem mistura com uma prateleira existente — escreve só numa pasta nova e vazia, conferindo cada arquivo contra o hash dele primeiro, então a prateleira antiga nunca é tocada. O aplicativo instalado no Windows não deixa escolher a pasta, porém: ele abre sempre a pasta dele (<code>%LOCALAPPDATA%\\CypherLibrary</code>, a menos que <code>CYPHERLIBRARY_DATA</code> diga outra), então uma prateleira restaurada desse jeito se abre nomeando a pasta dela no segundo comando abaixo, não com dois cliques no aplicativo — é isso que restaurar na janela, acima, evita. Ponha o arquivo baixado numa pasta só dele, abra um terminal nessa pasta e rode estes dois comandos exatamente como estão — o primeiro restaura numa pasta nova chamada <code>restored-shelf</code>, o segundo abre essa prateleira restaurada no seu navegador:</p>',
    '<h2>Restoring by terminal, if you prefer</h2>': '<h2>Restaurar pelo terminal, se você preferir</h2>',
    'The copy was not checked, and nothing on your shelf was changed.': 'A cópia não foi conferida, e nada na sua prateleira foi mudado.',
    'That file was refused, and nothing on your shelf was changed. A safety copy is the .zip this page downloads; a damaged, cut-without-its-catalog, or hostile file never gets in.': 'Esse arquivo foi recusado, e nada na sua prateleira foi mudado. Uma cópia de segurança é o .zip que esta página baixa; um arquivo danificado, cortado sem o catálogo dele, ou hostil nunca entra.',
    'The restore did not go through, and your shelf was put back as it was. The disk may be full, or a folder could not be renamed — close other programs using the shelf folder and try again.': 'A restauração não foi adiante, e a sua prateleira foi posta de volta como estava. O disco pode estar cheio, ou uma pasta não pôde ser renomeada — feche outros programas usando a pasta da prateleira e tente de novo.',
    'Your identity comes with it: the private key that signs what you publish is in this copy, so the restored shelf is you again.': 'A sua identidade vem com ela: a chave privada que assina o que você publica está nesta cópia, então a prateleira restaurada é você de novo.',
    'No private key is in this copy: the restored shelf holds the books, but it starts as a new pseudonym and cannot sign as the old shelf.': 'Nenhuma chave privada está nesta cópia: a prateleira restaurada guarda os livros, mas começa como um pseudônimo novo e não pode assinar como a prateleira antiga.',
}
