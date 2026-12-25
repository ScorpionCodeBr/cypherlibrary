"""Genre and subject tags for the curated classics, in Portuguese.

Measured on the published 0.32.0 shelf (hidden clients,
2026-12-18): every classic carried the same three tags
(``classic``, ``public-domain``, ``starter-commons``), so a
reader who knew what they wanted to read but not a title --
"romance", "poesia", "teatro", "escravidão", "sertão",
"Lisboa", "Rio de Janeiro" -- found nothing at all, and
"ficção" answered with the one short story in English on a
shelf of Portuguese novels and stories.  A library that only
answers people who already know the title is half a library.

This module is that missing curation, and only that: for each
classic in ``classics`` the genre it is and the subject or
place it is established to be about, in the Brazilian
Portuguese a reader types.  The rule that keeps it honest:
a tag here is a settled literary fact about the work, never a
guess, a mood, or a word that merely occurs in the text.
Where only the genre is certain, only the genre is tagged --
``Contos`` and ``Histórias sem Data`` carry no place, because
their stories do not share one; ``Helena`` is not tagged
``escravidão``, because slavery is not what that novel is
about, while ``A Escrava Isaura`` and the ``Pai contra mãe``
of ``Relíquias de Casa Velha`` are; ``A Capital Federal`` is
not tagged ``sertão``, because its sertanejo is in the
capital, and the sertão itself is ``Inocência`` and
``Os Sertões``.  A mixed book says so: ``Relíquias`` is
stories and two comedies, so ``conto`` and ``teatro`` both
answer for it.  ``ficção`` marks invented prose (novels,
novellas, stories, the Fradique letters), never the plays,
the poetry, the chronicles, the autobiography, or
``Os Sertões``.

The tags are signed in Portuguese as written, the way the
starter text written in Portuguese already signs its own,
not as English codes shown in Portuguese: they are a
curator's words about mostly Portuguese-language books, so
search meets them exactly as a reader sees and types them,
prefixes included ("roman" finds the novels), and the record
details show what was signed without a second vocabulary.
The cost, stated: the English interface shows these words in
Portuguese too, because that is what the curator signed.

One map, three doors, so they can never drift apart: the
bundled starter shelf (``starter``), the fetch list an
operator reviews (``classics``), and a channel download,
whose tags are assigned on this machine when the verified
bytes are shelved (``channel``) -- no catalog needs
re-signing for a book downloaded from now on to arrive
tagged.  What this cannot do, honestly: a record already
signed on someone's shelf is theirs.  Nothing here re-signs
behind a reader's back; the starter records are brought up
to date by the stocking click itself, which already repairs
a starter record stating other words, and a channel book
downloaded earlier keeps the tags it arrived with until it
is shelved afresh.

Kept in its own light module on purpose: the reader asks
which genres exist to offer as shortcuts, and no launch
should import the whole classics curation, let alone the
bundled books, to learn eight words.  A census test holds
this map to the classics list, so a classic added without
tags -- or a tag for a book no longer curated -- fails
loudly instead of quietly reopening the closed door.
"""

from __future__ import annotations

# The genres the shelf offers as visible shortcuts, in the
# order a reader meets them -- only the ones really present
# are ever shown, with the count of works carrying the tag.
GENRE_TAGS: tuple[str, ...] = (
    "romance", "conto", "poesia", "teatro", "novela",
    "crônica", "infantil", "cartas", "autobiografia",
    "história",
)

# Record title -> (author, tags).  The author rides along so a
# generic title ("Contos") or a same-titled work by someone
# else never inherits another book's genre: a lookup that
# names an author and meets a different one answers nothing.
# Multi-volume works repeat their tags per volume, because
# each volume is its own signed record and its own door.
_CURATED: dict[str, tuple[str, tuple[str, ...]]] = {
    "Dom Casmurro": ("Machado de Assis", (
        "romance", "ficção", "ciúme", "Rio de Janeiro",
        "realismo")),
    "Iracema": ("José de Alencar", (
        "romance", "ficção", "indianismo", "indígena",
        "Ceará")),
    "Os Sertões": ("Euclides da Cunha", (
        "história", "reportagem", "sertão", "Canudos",
        "Bahia")),
    "Triste Fim de Policarpo Quaresma": ("Lima Barreto", (
        "romance", "ficção", "sátira", "Rio de Janeiro")),
    "Os Maias": ("Eça de Queirós", (
        "romance", "ficção", "Lisboa", "Portugal", "realismo",
        "família")),
    "Memórias Póstumas de Brás Cubas": ("Machado de Assis", (
        "romance", "ficção", "Rio de Janeiro", "realismo")),
    "Papéis Avulsos": ("Machado de Assis", ("conto", "ficção")),
    "Quincas Borba": ("Machado de Assis", (
        "romance", "ficção", "Rio de Janeiro", "realismo")),
    "Memorial de Aires": ("Machado de Assis", (
        "romance", "ficção", "diário", "Rio de Janeiro")),
    "Cinco minutos": ("José de Alencar", (
        "romance", "ficção", "Rio de Janeiro")),
    "O Guarani — volume 1": ("José de Alencar", (
        "romance", "ficção", "indianismo", "indígena",
        "aventura")),
    "O Guarani — volume 2": ("José de Alencar", (
        "romance", "ficção", "indianismo", "indígena",
        "aventura")),
    "A Pata da Gazela": ("José de Alencar", (
        "romance", "ficção", "Rio de Janeiro")),
    "Ubirajara": ("José de Alencar", (
        "romance", "ficção", "indianismo", "indígena")),
    "O Primo Basílio": ("Eça de Queirós", (
        "romance", "ficção", "Lisboa", "Portugal", "adultério",
        "realismo")),
    "A Cidade e as Serras": ("Eça de Queirós", (
        "romance", "ficção", "Paris", "Portugal")),
    "Contos": ("Eça de Queirós", ("conto", "ficção")),
    # A novel (the genre its own bibliography states), not
    # chronicles, and its place is the capital its sertanejo
    # is estranged in -- never the sertão he came from.
    "A Capital Federal": ("Coelho Neto", (
        "romance", "ficção", "Rio de Janeiro")),
    "Mistério do Natal": ("Coelho Neto", (
        "conto", "ficção", "Natal")),
    "O Cortiço": ("Aluísio Azevedo", (
        "romance", "ficção", "Rio de Janeiro", "naturalismo")),
    "O Ateneu": ("Raul Pompeia", (
        "romance", "ficção", "escola", "internato",
        "Rio de Janeiro")),
    "A Falência": ("Júlia Lopes de Almeida", (
        "romance", "ficção", "Rio de Janeiro", "família")),
    "Amor de Perdição": ("Camilo Castelo Branco", (
        "romance", "ficção", "amor", "Portugal")),
    "Era uma vez...": ("Júlia Lopes de Almeida", (
        "infantil", "conto de fadas", "ficção")),
    "A Intrusa": ("Júlia Lopes de Almeida", (
        "romance", "ficção", "família")),
    "A Escrava Isaura": ("Bernardo Guimarães", (
        "romance", "ficção", "escravidão", "abolicionismo",
        "amor")),
    "Helena": ("Machado de Assis", (
        "romance", "ficção", "Rio de Janeiro", "família")),
    "Iaiá Garcia": ("Machado de Assis", (
        "romance", "ficção", "Rio de Janeiro", "família",
        "Guerra do Paraguai")),
    # Stories, two comedies, critical pages, one sonnet: the
    # genres that are really in the book, and the slavery of
    # "Pai contra mãe".  Not "poesia" for one sonnet, and not
    # "ficção" for a book that is part criticism.
    "Relíquias de Casa Velha": ("Machado de Assis", (
        "conto", "teatro", "comédia", "escravidão")),
    "Histórias sem Data": ("Machado de Assis", (
        "conto", "ficção")),
    "O Mandarim": ("Eça de Queirós", (
        "novela", "ficção", "Lisboa", "fantástico")),
    "A Ilustre Casa de Ramires": ("Eça de Queirós", (
        "romance", "ficção", "Portugal", "família")),
    # The 1866-1867 feuilletons and kin texts, gathered after
    # his death: chronicle and prose, not a novel and not
    # stories.
    "Prosas Bárbaras": ("Eça de Queirós", ("crônica", "prosa")),
    "A Brasileira de Prazins": ("Camilo Castelo Branco", (
        "romance", "ficção", "amor", "Minho", "Portugal")),
    "A Correspondência de Fradique Mendes": ("Eça de Queirós", (
        "cartas", "ficção")),
    "A Queda dum Anjo": ("Camilo Castelo Branco", (
        "romance", "ficção", "sátira", "política", "Lisboa",
        "Portugal")),
    "Inocência": ("Visconde de Taunay", (
        "romance", "ficção", "sertão", "Mato Grosso", "amor",
        "regionalismo")),
    "Cantos": ("Antônio Gonçalves Dias", (
        "poesia", "indianismo", "indígena", "romantismo")),
    "Marilia de Dirceo": ("Tomás António Gonzaga", (
        "poesia", "amor", "Inconfidência Mineira", "arcadismo",
        "Minas Gerais")),
    "Amor de Salvação": ("Camilo Castelo Branco", (
        "romance", "ficção", "amor", "Portugal")),
    "Como e porque sou romancista": ("José de Alencar", (
        "autobiografia", "literatura")),
    "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola": (
        "Camilo Castelo Branco", (
            "teatro", "comédia", "Minho", "Portugal")),
    "Os Sonetos Completos": ("Antero de Quental", (
        "poesia", "soneto", "filosofia")),
    "Uma Família Inglesa": ("Júlio Dinis", (
        "romance", "ficção", "Porto", "Portugal", "família")),
    "Os Fidalgos da Casa Mourisca": ("Júlio Dinis", (
        "romance", "ficção", "Portugal", "família")),
    "Minha Formação": ("Joaquim Nabuco", (
        "autobiografia", "abolição", "escravidão", "história")),
    # The non-Portuguese classics, tagged in the same reader's
    # Portuguese: the book's language is on its record, and a
    # reader browsing "teatro" should meet Hamlet too.
    "Don Quijote de la Mancha": ("Miguel de Cervantes", (
        "romance", "ficção", "aventura", "sátira", "Espanha")),
    "Hamlet": ("William Shakespeare", (
        "teatro", "tragédia", "Dinamarca")),
    "Pride and Prejudice": ("Jane Austen", (
        "romance", "ficção", "amor", "comédia", "Inglaterra")),
    "Frankenstein; or, The Modern Prometheus": ("Mary Shelley", (
        "romance", "ficção", "ficção científica", "terror",
        "gótico")),
    "Les Misérables Tome I: Fantine": ("Victor Hugo", (
        "romance", "ficção", "Paris", "França", "pobreza")),
    "Les Misérables Tome II: Cosette": ("Victor Hugo", (
        "romance", "ficção", "Paris", "França", "pobreza")),
    "Les Misérables Tome III: Marius": ("Victor Hugo", (
        "romance", "ficção", "Paris", "França", "pobreza")),
    "Les Misérables Tome IV: L'idylle rue Plumet et "
    "l'épopée rue Saint-Denis": ("Victor Hugo", (
        "romance", "ficção", "Paris", "França", "pobreza")),
    "Les Misérables Tome V: Jean Valjean": ("Victor Hugo", (
        "romance", "ficção", "Paris", "França", "pobreza")),
    "Crime and Punishment": ("Fyodor Dostoevsky", (
        "romance", "ficção", "crime", "São Petersburgo",
        "Rússia")),
    "War and Peace": ("Leo Tolstoy", (
        "romance", "ficção", "guerra", "Rússia")),
    "Adventures of Huckleberry Finn": ("Mark Twain", (
        "romance", "ficção", "aventura", "escravidão")),
}


def curated_tags(title: str, author: str = "") -> tuple[str, ...]:
    """The curated genre/subject tags for one record, or none.

    Exact record title, and the author must be the curated one
    when the caller names one -- a same-titled work by another
    hand is not this classic and inherits nothing.  An unknown
    book answers no tags rather than a guess: the census test,
    not this lookup, is what keeps the curated list complete.
    """
    found = _CURATED.get(title)
    if found is None or (author and author != found[0]):
        return ()
    return found[1]


def curated_titles() -> frozenset[str]:
    """Every record title carrying curated tags (the census)."""
    return frozenset(_CURATED)
