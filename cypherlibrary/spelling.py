"""Old Portuguese spelling, folded in the comparison only.

One light module (only ``re``) holding the single folding
the whole product shares: full-text search folds book
words with it, and catalog search folds record fields and
query tokens with it, so the two can never disagree about
what is the same word. Moved out of ``fulltext`` unchanged
(plus the whole-word entries stated in _OLD_WORDS) so the
catalog, which imports nothing heavy, can use it too.
"""

from __future__ import annotations

import re


# Old Portuguese spelling, folded in the comparison only.
#
# Measured on the bundled shelf before this existed (38 Portuguese
# books, 2,386,818 words): "teoria" found nothing in the book
# printing theoria 20 times, "ele", "janela" and "bela" found
# nothing in Os Maias (elle 1,240, janella 66, bella 81 there),
# "ano" and "ação" nothing in Memórias Póstumas (anno, acção),
# "pai" nothing in Dom Casmurro (pae 74), "Iaiá" nothing in Iaiá
# Garcia itself (Yaya 366). The shelf is old editions; a reader
# typing today's spelling was told, honestly but uselessly, that
# the word is not there. So a folded word (lowercase, no accents,
# see search._fold) is folded once more, the same function on the
# query and on the book's words, so the old spelling typed on
# purpose works too. Nothing stored changes: the persistent index
# holds the extracted text itself, never folded words, so no index
# version moves and no cache is invalidated; snippets, passages,
# and painted words are the edition's own, byte for byte, because
# positions are found through the book's real surface spellings
# (see _scan_tokens). A quoted phrase folds like everything else:
# "teoria do medalhão" in quotes is that phrase, contiguous and in
# order, in whichever spelling the edition prints it -- accents
# already never mattered inside quotes, and a spelling is not a
# different sentence. What quotes still promise is contiguity and
# order, and that is unchanged.
#
# The rules are the ones the shelf itself shows, each kept as
# narrow as the evidence allows, because the same shelf holds
# English, French, and Spanish books and a rule must not merge
# their words either:
#
# - ph -> f (pharmacia, philosophia, sopha), rh -> r (rhetorica,
#   rhythmo), chr -> cr (christo, chronica, sepulchro).
# - th -> t only in a word of six letters or more, with a letter
#   after it and that letter not r (theoria, theatro, thesouro,
#   sympathia, catholico, enthusiasmo, Jacintho). The bounds are
#   what keep English whole: the, that, this, with, then/ten,
#   than/tan, bath/bat, thick/tick are too short or end in th, and
#   three/tree, through/trough, thread/tread, threat/treat are
#   the thr this refuses -- at the price of throno and thema,
#   which stay unfindable by trono and tema.
# - A word-initial sc before e/i loses the s (scena, sciencia,
#   sceptico); medial sc is modern (nascer, consciência) and is
#   never touched.
# - y -> i when no vowel stands before it (typo, mysterio, lyra,
#   Pery); after a vowel it stays, so English day, pay, and they
#   are never dai, pai, or thei.
# - An h between vowels drops (ahi, cahir, sahir, comprehender);
#   an initial h never does (hora is not ora).
# - A silent c, p, or b before t and a vowel drops (facto,
#   projecto, escripto, optimo, subtil), except p after a: apto,
#   rapto, and captar are modern words distinct from ato, rato,
#   and catar, so baptista and captivo stay a declared miss.
# - mn before a vowel -> n (somno, hymno, columna, comnosco), and
#   m before f or t -> n (emfim, comtigo, and, after the silent p
#   goes, assumpto and prompto).
# - A doubled b c d f g l m n p t between letters singles (elle,
#   janella, anno, acção, effeito, commum, apparecer, attencao,
#   abbade, suggestao). rr and ss are NEVER singled: they are
#   modern and meaning-bearing (carro/caro, serra/sera,
#   passo/paso). A double at a word's end is never singled
#   either, which keeps English off/of, inn/in, and all/al apart.
# - A final z -> s (paiz, atraz, quiz, portuguez). A z between
#   vowels stays: doze is not dose and cozer is not coser, so
#   surpreza stays a miss.
# - The endings the shelf prints by the thousand: -ea(s) -> -eia(s)
#   (idéa, aldea, assemblea), -eo(s) -> -eu(s) (ceo, chapeo, seo,
#   respondeo), and a singular -ae -> -ai (pae, vae, sae). The
#   plural -aes is refused: mães and pães must not become mais
#   and pais, so jornaes and taes stay misses, as does heroe
#   (-oe would take põe and perdoe with it).
# - A short whole-word table for the frequent forms no narrow rule
#   reaches (cousa 1,575 and dous 1,318 on the shelf, hontem,
#   hombros, hum, herva, edade, egreja, Yaya, foy, rey, mezes,
#   apezar, azas, Brazil, tam). Whole words only, never a prefix
#   or a stem, and the modern form folds to itself.
#
# Known collisions, chosen with open eyes and small against the
# words recovered: pacto answers pato (4 occurrences on the whole
# shelf; facto and acto alone are 431) and, in a Portuguese
# edition, fato the suit meets facto the fact; área answers areia;
# Bahia answers baía; English lather answers later, rather rater,
# supper super, dinner diner, dye die, style stile, scent cent;
# French salle answers sale, fille file, ville vile, comme come.
# Each is one word in a book of another language or a rare pair,
# never a common word swallowing another, and the passage shown
# always prints the book's own spelling, so a reader sees what
# was actually found. Still unfindable by the modern word, and
# declared rather than guessed at: throno, thema, heroe, jornaes,
# machina and chimica (ch is a modern sound: chuva), echo,
# baptista, asthma. There is still no stemming and no
# typo correction: ressaca does not find ressacas.
_OLD_WORDS = {
    "cousa": "coisa", "cousas": "coisas", "dous": "dois",
    "hontem": "ontem", "hombro": "ombro", "hombros": "ombros",
    "hum": "um", "huma": "uma", "huns": "uns", "humas": "umas",
    "herva": "erva", "hervas": "ervas", "edade": "idade",
    "edades": "idades", "egreja": "igreja", "egrejas": "igrejas",
    "yaya": "iaia", "foy": "foi", "rey": "rei", "mezes": "meses",
    "apezar": "apesar", "azas": "asas", "brazil": "brasil",
    "tam": "tao",
    "inglez": "ingles", "ingleza": "inglesa",
    "inglezes": "ingleses", "inglezas": "inglesas",
    "brazileiro": "brasileiro", "brazileira": "brasileira",
    "brazileiros": "brasileiros",
    "brazileiras": "brasileiras",
}
# One search decides whether a word can change at all: most words
# of any book (casa, de, janela, capitú, ressaca) carry none of
# these and are returned as they are, so the rules below run only
# on the words that might be old.
_OLD_TRIGGER = re.compile(
    r"th|ph|rh|chr|y|mn|mf|mt|ct|pt|bt|^sc[ei]"
    r"|([bcdfglmnpt])\1|[aeiou]h[aeiou]|z$|e[ao]s?$|ae$")
_OLD_TH = re.compile(r"th(?=[a-qs-z])")
_OLD_SC = re.compile(r"^sc(?=[ei])")
_OLD_Y = re.compile(r"(?<![aeiou])y")
_OLD_H = re.compile(r"(?<=[aeiou])h(?=[aeiou])")
_OLD_SILENT = re.compile(r"(?<=[a-z])(?:c|(?<!a)p|b)(?=t[aeiou])")
_OLD_MN = re.compile(r"(?<=[a-z])mn(?=[aeiou])")
_OLD_M = re.compile(r"(?<=[a-z])m(?=[ft][aeiou])")
_OLD_DOUBLE = re.compile(r"(?<=[a-z])([bcdfglmnpt])\1+(?=[a-z])")
_OLD_ENDINGS = (
    (re.compile(r"(?<=[a-z])ea(s?)$"), r"eia\1"),
    (re.compile(r"(?<=[a-z])eo(s?)$"), r"eu\1"),
    (re.compile(r"(?<=[a-z])ae$"), "ai"),
)


def _old_spelling(word: str) -> str:
    """One folded word with old Portuguese spelling folded away,
    for comparison only (the rules and collisions are stated
    above). The same function folds the query and the book, so
    either spelling typed finds either spelling printed. Each
    rule runs only on a word carrying its own letters, checked in
    C first: a search folds the distinct words of whole books,
    and fourteen substitutions on every triggered word cost more
    than the search they serve."""
    word = _OLD_WORDS.get(word, word)
    if len(word) > 128 or not _OLD_TRIGGER.search(word):
        # A word that long is not a spelling, and folding one is
        # how a hostile book turns a search quadratic: a run of a
        # million and a half b's made the doubled-consonant rule
        # backtrack through all of them, at every position. It
        # still answers itself exactly, as it did before.
        return word
    long_enough = len(word) >= 6
    if "ph" in word:
        word = word.replace("ph", "f")
    if "chr" in word:
        word = word.replace("chr", "cr")
    if "rh" in word:
        word = word.replace("rh", "r")
    if long_enough and "th" in word:
        word = _OLD_TH.sub("t", word)
    if word.startswith("sc"):
        word = _OLD_SC.sub("c", word)
    if "y" in word:
        word = _OLD_Y.sub("i", word)
    if "h" in word:
        word = _OLD_H.sub("", word)
    if "ct" in word or "pt" in word or "bt" in word:
        word = _OLD_SILENT.sub("", word)
    if "mn" in word:
        word = _OLD_MN.sub("n", word)
    if "mf" in word or "mt" in word:
        word = _OLD_M.sub("n", word)
    word = _OLD_DOUBLE.sub(r"\1", word)
    if word.endswith("z") and len(word) > 1 and "a" <= word[-2] <= "z":
        word = word[:-1] + "s"
    if word.endswith(("ea", "eas", "eo", "eos", "ae")):
        for pattern, replacement in _OLD_ENDINGS:
            word = pattern.sub(replacement, word)
    return word

_OLD_FORMS: dict[str, list[str]] = {}
for _old, _modern in _OLD_WORDS.items():
    _OLD_FORMS.setdefault(_modern, []).append(_old)
