"""Full-text search inside works this shelf actually holds.

Catalog search finds a work by what a curator said about it. This
searches the words inside held TXT/MD/EPUB/PDF works, reusing the
same bounded plain-text extraction the reader uses — so a hostile
book contributes only inert words, never markup or actions, and
catalog-only works are never fetched to search them. Matching is
accent-insensitive and whole-word -- "Capitú" never matches
CAPITULO, and there is no stemming -- and old Portuguese spelling
is folded in the comparison only, never in the text shown, so
"teoria" finds the theoria an old edition prints and the passage
still shows the edition's own words (see :func:`_old_spelling`
for the measured rules and their known collisions). Every loose
query word must appear, and a quoted phrase must appear
contiguous and in order,
so "where was that sentence?" gets the sentence, with the snippet
taken from the passage itself rather than the first common word
in a license page.

Extracted segments are cached in a persistent local index
(``fulltext_index.json`` beside the node's state) so repeat searches
do not re-parse every EPUB/PDF. The index is derived data only: it is
never signed, synced, gossiped, or bundled, deleting it loses nothing
but speed, and an entry is used only for a work this shelf still
holds whose bytes still verify — a work that leaves the shelf has
its extracted text dropped with it, not kept as a shadow copy. The
scan stays bounded (works, per-work size, total characters) and
reports when it stopped early instead of pretending it searched
everything. A work whose bytes do not parse as their claimed format,
or fail verification, is skipped and counted, never searched as
whatever they happen to be.

The index file itself travels with copied shelves, so its entries
are authenticated, not merely well-shaped: each persisted entry
carries an HMAC under a random local key (``fulltext_index.key``,
owner-only, never backed up or bundled with the index). Re-verifying
the held bytes proves the *book* is intact; it says nothing about
whether cached segments came from that book, and without the MAC a
planted index could attribute invented words to a verified work —
or cache empty segments and hide its real text from search. An
entry whose MAC does not verify (planted, edited, or written before
authentication existed) is dropped and the work re-extracted.
Honest limit: whoever can read the whole shelf directory can read
the key and forge entries, as they can replace any state file; the
MAC stops an index that arrives without this shelf's key — a copied
or restored index, a handed-over starter shelf — from speaking for
books it never read.
"""

from __future__ import annotations

import base64
from bisect import bisect_left
import binascii
from collections import Counter
import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import tempfile
import threading
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from .catalog import CatalogRecord
from .formatcheck import decode_plain_text_report
from .search import _fold, _tokens
from .statefile import read_state_json, write_state_text
from .work import is_valid_work_id

MAX_QUERY_TOKENS = 16
MAX_WORKS_SCANNED = 500
MAX_WORK_BYTES = 64 * 1024 * 1024
MAX_TOTAL_TEXT_CHARS = 20_000_000
MAX_SNIPPET_CHARS = 240
READABLE_FORMATS = ("epub", "pdf", "txt", "md")

# Persistent index bounds. The index holds extracted text, so it gets
# its own disk budget independent of the chunk store: a shelf must not
# quietly double its footprint, and a hostile or corrupt index file
# must not be loaded unbounded. Oldest entries are evicted first.
INDEX_FILENAME = "fulltext_index.json"
INDEX_KEY_FILENAME = "fulltext_index.key"
# /2: TXT/MD now decode in the encoding they were saved in
# (legacy Windows-1252, BOM-marked UTF-16), so entries extracted
# as replacement characters under /1 must not be searched again.
# /3: an EPUB segment is one stated heading's words, not one spine
# file's, so entries cached under /2 label passages with the file's
# first heading (the license, the author) instead of the chapter.
# The index is derived data: an old file loads empty and every
# work simply re-extracts on its next search.
# /4: an entry also carries whether its segments are only part of
# the book (a skipped chapter, a cut, unreadable pages, damage),
# authenticated with them -- /3 entries forgot the cut, so a cached
# book searched as whole and a zero swore about a chapter nobody
# read (hidden clients, 0.27.0). One re-extraction per book is the
# price, paid on the next shelf search.
# /5: each work's segments ride as one compressed, authenticated
# blob, decoded only when that work is searched. The plain /4 file
# capped the whole shelf at 20M characters -- barely past the
# bundled starter -- so a shelf that grew re-extracted the evicted
# books and rewrote ~20 MB of JSON on every single search, forever.
# Compression is what buys the larger shelf honestly, not a bigger
# constant alone: prose shrinks roughly threefold, reopening parses
# and authenticates blobs without decoding a single book, and plain
# text in memory keeps its own declared cap below. A readable /4
# file is migrated in place (its entries re-authenticated under /5,
# nothing re-extracted); an unreadable one loads empty, as always.
# /6: an entry may also carry its word index (build_word_index's
# counts and spellings) as a second compressed, authenticated blob,
# so a new session's first full-text search is a dictionary load,
# not a re-tokenization of the whole shelf (measured 3.5s CPU warm /
# 8.1s cold on the 48-work starter, cycle 2026-12-24 11:22). The
# word blob rides under the same MAC as the text blob: a planted or
# edited word index verifies nowhere, and the work falls back to
# building it from its verified text exactly as before. A readable
# /5 (or /4) file is migrated in place -- entries re-authenticated
# under /6 with no word blob yet, nothing re-extracted; the word
# blob is earned on the next search that builds it.
INDEX_FORMAT = "cypherlibrary-fulltext-index/6"
_V5_INDEX_FORMAT = "cypherlibrary-fulltext-index/5"
_LEGACY_INDEX_FORMAT = "cypherlibrary-fulltext-index/4"
MAX_INDEX_WORKS = 2_000
# Entries scanned on load: far more than MAX_INDEX_WORKS so a file
# padded with junk (or unauthenticated) entries cannot crowd the
# real ones out of the scan, still bounded so load work is finite.
MAX_SCANNED_ENTRIES = 100_000
_ENTRY_FIELDS = frozenset(
    {"work_id", "format", "chars", "blob", "in_part", "mac", "words"})
_V5_ENTRY_FIELDS = frozenset(
    {"work_id", "format", "chars", "blob", "in_part", "mac"})
_LEGACY_ENTRY_FIELDS = frozenset(
    {"work_id", "format", "segments", "in_part", "mac"})
# Declared caps, each bounding a different real cost. Characters:
# 80M is about five and a half bundled starters (14.18M measured),
# so a shelf two to four times the starter stays whole in the
# index. One work keeps the old 20M ceiling: a single giant is
# searched, never cached, exactly as before. Blob characters bound
# the file itself (base64 is ASCII, so this is bytes on disk, well
# under MAX_INDEX_FILE_BYTES even with every entry's overhead) --
# text that will not compress evicts by this cap instead of quietly
# growing a file the next load would refuse whole. Memory bounds
# decoded plain text kept between searches, least recently used
# out first; blobs stay resident compressed, so a weak machine
# never holds the shelf plain. Past any cap the least recently
# used works leave the index and are simply re-extracted when next
# searched -- derived data, counted in ``evictions``, never a book
# lost and never a search refused.
MAX_INDEX_CHARS = 80_000_000
MAX_INDEX_WORK_CHARS = 20_000_000
MAX_INDEX_BLOB_CHARS = 48_000_000
MAX_INDEX_MEMORY_CHARS = 32_000_000
MAX_INDEX_FILE_BYTES = 64 * 1024 * 1024
MAX_SEGMENTS_PER_WORK = 5_000
MAX_LOCATION_CHARS = 500

@dataclass
class FullTextHit:
    record: CatalogRecord
    snippet: str
    location: str = ""  # chapter title or "page N", when known
    occurrences: int = 0
    # How the words met, which is also what ``occurrences`` counts:
    # "occurrences" (a quoted phrase or one loose word, counted
    # exactly), "exact" (unquoted words standing contiguous in the
    # typed order, counted exactly), "near" (every word in one
    # passage; the count is passages found, a ranking tiebreak the
    # reader does not present as a relevance number), or
    # "scattered" (the words are in different places; no count).
    kind: str = "occurrences"
    # Ascending ranking key: adjacency first, never raw word
    # counts, so the book holding the remembered sentence beats a
    # book repeating its common words all over.
    rank: tuple = (9,)


@dataclass
class FullTextReport:
    hits: list[FullTextHit] = field(default_factory=list)
    # Matches found before the caller's limit cut ``hits`` down,
    # so a listing can say "first N of M" instead of presenting
    # the cut as the whole answer.
    total_hits: int = 0
    scanned: int = 0
    skipped: int = 0  # held but unparseable, oversized, or unverifiable
    truncated: bool = False  # a cap cut some work short or out
    # The works a cap actually touched, named, so the reader can
    # say which books were searched in part and which not at all
    # instead of one vague "not everything was searched".
    partial: list[CatalogRecord] = field(default_factory=list)
    unsearched: list[CatalogRecord] = field(default_factory=list)
    # Works whose extracted text is itself only part of the book --
    # a skipped chapter, an extraction cut, pages that could not be
    # read, a scanned PDF with no text, damaged plain text. Searched,
    # but never counted as searched whole: a word may stand in what
    # stayed out and not answer (hidden clients, 0.27.0). Distinct
    # from ``partial``, which is this search's own character budget;
    # a giant cut book can honestly be in both.
    in_part: list[CatalogRecord] = field(default_factory=list)
    # Held works no record describes in a format LIV opens here
    # (a DOCX article, a saved HTML page): kept, catalogued, and
    # never searched inside. Named, because an uncounted silence
    # read as "the word is not in my article" (hidden clients,
    # 2026-12-18). Catalog-only works are never in here -- this
    # shelf kept nothing of them to leave unsearched.
    does_not_open_here: list[CatalogRecord] = field(
        default_factory=list)
    # The skipped works themselves, beside their count above: a
    # number says something stayed out, only a name says what.
    skipped_works: list[CatalogRecord] = field(default_factory=list)


def _clean(value: str) -> str:
    """One printable line: a hostile work must not smuggle terminal
    escapes or layout into a snippet. Replacement characters go
    too: a legacy byte nobody could decode is not a word of the
    book, and a snippet must not end in a row of them."""
    value = value.replace("\ufffd", "")
    return " ".join(
        "".join(ch if ch.isprintable() else " " for ch in value).split()
    )


# The public-domain source edition behind the bundled classics
# wraps every EPUB in its own English header and full license,
# between exact markers. The reading page moves that wrapper to a
# collapsed "Source and rights" fold and its in-book search leaves
# it out (reader._split_source_edition); the shelf search used to
# index it whole, so the source's name answered 42 works at up to
# 99 occurrences a book, an ordinary word's first passage was
# often the header, and the two searches counted different corpora
# for the same word in the same book (hidden clients, 2026-12-18).
# The same strict detection, read off segments instead of blocks:
# the source's own opening note, then its START marker early in
# the book -- a book merely discussing that source, or quoting a
# marker chapters in, keeps every word -- and its END marker when
# there is one, exactly as the reading page trusts them. What
# stands between the markers is the book, its own printed index
# and any editor's note the edition carries included; nothing
# inside is judged furniture here. EPUB only, like the reading
# fold: a TXT or PDF of that edition is still searched whole by
# both searches, wrapper and all -- consistent, and declared
# rather than half-fixed in one search alone.
_SOURCE_OPENING = "This eBook is for the use of anyone"
_SOURCE_START_PREFIX = "*** START OF THE PROJECT GUTENBERG EBOOK "
_SOURCE_END_PREFIX = "*** END OF THE PROJECT GUTENBERG EBOOK "
# How early the START marker must sit, in characters of extracted
# words: the real header (cover words, note, title and credit
# lines) puts it inside the first 1,100 characters of every
# bundled classic, measured, so this is generous for long credits
# without reaching chapters into a book. The reading page bounds
# the same trust in blocks.
_SOURCE_EARLY_CHARS = 20_000
# A marker is its prefix, the book's stated title, and the closing
# stars; the title gets room, never a chapter.
_SOURCE_MARKER_TITLE_CHARS = 320


def _find_in_segments(segments, needle, at=(0, 0)):
    """``(segment, character)`` of ``needle`` at or after ``at``,
    or None. Literal scans only, each segment once: a hostile
    book minting marker prefixes costs a C substring scan a
    segment, never a pattern walked character by character."""
    for index in range(at[0], len(segments)):
        found = segments[index][1].find(
            needle, at[1] if index == at[0] else 0)
        if found >= 0:
            return index, found
    return None


def _source_marker(segments, prefix, at):
    """``(segment, start, end)`` of one whole source marker at or
    after ``at`` -- the prefix with its closing stars a title's
    room away -- or None. A prefix nobody closed is prose, and
    the scan moves past it, as the reading page moves past a
    block that is not the marker."""
    while True:
        found = _find_in_segments(segments, prefix, at)
        if found is None:
            return None
        index, start = found
        title_at = start + len(prefix)
        closing = segments[index][1].find(
            " ***", title_at,
            title_at + _SOURCE_MARKER_TITLE_CHARS)
        if closing > title_at:
            return index, start, closing + len(" ***")
        at = (index, title_at)


def _without_source_wrapper(segments):
    """One EPUB's segments with the source edition's header and
    license left out, or the segments themselves when the strict
    detection does not hold. Book words sharing a segment with a
    marker survive (a prose opening under no heading, a printed
    index in the license file's segment), and an edge segment
    the wrapper labelled with its own heading loses that label,
    never its words: a passage must not stand under the license
    it was cut away from."""
    opening = _find_in_segments(segments, _SOURCE_OPENING)
    if opening is None:
        return segments
    start = _source_marker(
        segments, _SOURCE_START_PREFIX,
        (opening[0], opening[1] + len(_SOURCE_OPENING)))
    if start is None:
        return segments
    before = sum(len(text) for _, text in segments[:start[0]])
    if before + start[1] > _SOURCE_EARLY_CHARS:
        return segments
    end = _source_marker(segments, _SOURCE_END_PREFIX,
                         (start[0], start[2]))
    last = end[0] if end is not None else len(segments) - 1
    kept = []
    for index in range(start[0], last + 1):
        location, text = segments[index]
        low = start[2] if index == start[0] else 0
        high = end[1] if end is not None and index == end[0] \
            else len(text)
        text = text[low:high].strip()
        if not text:
            continue
        if (index == start[0]
                or (end is not None and index == end[0])) \
                and "gutenberg" in location.lower():
            location = ""
        kept.append((location, text))
    return kept


def extract_segments(fmt: str, data: bytes) -> list[tuple[str, str]]:
    """(location, text) segments for one held work. Raises ValueError
    when the bytes do not parse as the claimed format."""
    return extract_segments_report(fmt, data)[0]


def extract_segments_report(
        fmt: str, data: bytes) -> tuple[list[tuple[str, str]], bool]:
    """The segments, and whether they are only part of the book.

    A skipped EPUB chapter or an extraction cap, a PDF page that
    could not be read whole (or no extractable text at all -- a
    scanned book searches as images nobody read), plain text with
    places that did not decode: each makes every count and every
    zero a claim about the text read here, never about the book.
    The segments are exactly :func:`extract_segments`'s.
    """
    if fmt == "epub":
        from .epub_text import EpubTextError, extract_epub_words_report
        try:
            # Words only, under the same hostile-input bounds as the
            # reading showing: building that showing (stylesheet
            # cascade, layout, images, links) for every held book
            # made the first search cost about a minute of CPU on
            # the bundled shelf alone.
            segments, in_part = extract_epub_words_report(data)
            # The book between the source edition's markers, the
            # corpus the in-book search already reads; the wrapper
            # is not the book in part, so the truth beside the
            # segments is extraction's own, unchanged.
            return _without_source_wrapper(segments), in_part
        except EpubTextError as error:
            raise ValueError(str(error)) from error
    if fmt == "pdf":
        from .pdf_text import PdfTextError, extract_pdf_text
        try:
            book = extract_pdf_text(data)
        except PdfTextError as error:
            raise ValueError(str(error)) from error
        return [
            (f"page {page.number}", " ".join(page.lines))
            for page in book.pages if page.lines
        ], bool(book.truncated or book.skipped or not book.has_text)
    if fmt in ("txt", "md"):
        # The same decoding the reading page shows, so a legacy
        # text is found by the words the reader sees in it.
        text, unreadable = decode_plain_text_report(data)
        return [("", text)], bool(unreadable)
    raise ValueError(f"format {fmt!r} has no extractable text here")

# Matching walks a segment in bounded chunks (split at whitespace,
# never inside a word) and counts each chunk's distinct words with
# Counter, whose counting loop runs in C. The naive shape — folding
# every word in Python — made a work inside every stated cap (a
# 32 MiB TXT of small repeated words) cost ~23 seconds per search,
# and a work past the index character cap is never cached, so every
# search paid it again. Per chunk the Python work is proportional
# to the chunk's *distinct* words, and an ASCII chunk containing no
# query token at all is skipped by a C substring scan before any
# splitting. A bounded fold cache covers words repeated across
# chunks; it stops growing at the cap rather than letting a hostile
# vocabulary turn it into a second copy of the book.
_MATCH_CHUNK_CHARS = 1_000_000
_MAX_FOLD_CACHE = 16_384
_MAX_CACHED_WORD_CHARS = 64
# Every character str.split() treats as whitespace, mapped to a
# plain space so a chunk boundary can be found with one rfind.
_WHITESPACE_TABLE = {
    code: " " for code in (
        0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x1C, 0x1D, 0x1E, 0x1F, 0x20,
        0x85, 0xA0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004,
        0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200A, 0x2028,
        0x2029, 0x202F, 0x205F, 0x3000,
    )
}


def _match_chunks(text: str):
    """(offset, chunk) pieces of at most _MATCH_CHUNK_CHARS, cut only
    at whitespace so no word is ever split across chunks. A single
    word longer than the chunk size is yielded whole: it is one
    word however long, and splitting it would invent words."""
    start = 0
    length = len(text)
    while start < length:
        end = min(length, start + _MATCH_CHUNK_CHARS)
        if end < length:
            window = text[start:end].translate(_WHITESPACE_TABLE)
            cut = window.rfind(" ")
            if cut > 0:
                end = start + cut + 1
            else:
                # No whitespace in the window: one word runs past
                # it. Extend to that word's end (a C regex scan).
                boundary = re.search(r"\s", text[end:])
                end = length if boundary is None \
                    else end + boundary.start()
        yield start, text[start:end]
        start = end


def truncate_segments(
    segments: list[tuple[str, str]], budget: int
) -> tuple[list[tuple[str, str]], bool]:
    """Segments cut to at most ``budget`` characters in total, and
    whether anything was cut. The scan budget is a bound on work
    done, so it must bind inside one oversized work too, not only
    between works: a single TXT may carry 64 MiB of text against a
    20M-character scan budget. The cut may land inside a word; the
    partial word is searched as the word it starts, which can only
    match a token fully inside the searched part."""
    kept: list[tuple[str, str]] = []
    remaining = budget
    for location, text in segments:
        if remaining <= 0:
            return kept, True
        if len(text) > remaining:
            kept.append((location, text[:remaining]))
            return kept, True
        kept.append((location, text))
        remaining -= len(text)
    return kept, False


# A word inside a book, for matching: letters/digits (never the
# underscore), keeping any combining marks that belong to them, so
# a decomposed "a\u0301gua" is one word and not two. Query tokens
# come from search._tokens, which folds first and so never carries
# a combining mark; a text word matches a token only when the whole
# folded word equals it -- "Capitú" no longer matches CAPITULO in
# every book on the shelf, and there is no stemming: "ressaca"
# does not find "ressacas", because inventing word families would
# put words in a book that the book does not contain. Folding an
# old spelling (see _old_spelling) is not a word family: theoria
# is the word teoria as an old edition prints it, and the passage
# shown prints it that way still.
_COMBINING = ("\u0300-\u036f\u1ab0-\u1aff\u1dc0-\u1dff"
              "\u20d0-\u20ff\ufe20-\ufe2f")
_TEXT_TOKEN = re.compile(
    rf"[^\W_]+(?:[{_COMBINING}]+[^\W_]*)*")
_TOKEN_CHAR = rf"(?:[^\W_]|[{_COMBINING}])"
# Bounds on the passage machinery, all inside the scan budget: how
# far apart two words of a quoted phrase may sit (punctuation and
# line breaks, not a chapter of dots), how near unquoted words must
# be to count as one passage, how many surface spellings of one
# token a pattern will carry, and how many anchor words a
# co-occurrence walk examines before it settles.
MAX_PHRASE_GAP_CHARS = 120
PASSAGE_WINDOW_CHARS = 500
MAX_SURFACES_PER_TOKEN = 256
MAX_ANCHORS_EXAMINED = 2_000
MAX_QUERY_CHARS = 2_000
# How many pattern characters one alternation of spellings will
# carry. The surface count alone was no bound at all: _fold deletes
# combining marks, so "casa" plus fifteen thousand of them folds
# to casa for every count of marks, and 256 such spellings -- well
# inside every declared cap, the word index's four million surface
# characters included -- compiled for 19.9 seconds of CPU and
# 423 MB, again for every new query shape and every session, with
# no cap at all on the scan path. The origin fix is in
# _alternation: a spelling enters a pattern as its skeleton (the
# characters folding does not delete) plus, per gap, the set of
# deleted marks actually seen there, so mark runs cost a class,
# never their length, and every mark spelling stays findable. This
# cap is the backstop for what skeletons alone can still build (256
# case variants of a 2,000-character query word): spellings past
# it are counted exactly, as spellings past MAX_SURFACES_PER_TOKEN
# already were, but a passage pattern does not carry them. Real
# books come nowhere near it -- on a twelve-book sample of the
# bundled shelf, the most spellings one token held was seven, the
# longest spelling 21 characters.
MAX_PATTERN_CHARS = 32_768


def _vanishing_class() -> str:
    """A compact character class of every character a text token
    can carry that _fold deletes outright.

    A token is word characters plus the combining ranges above.
    Most of those ranges vanish in folding, but not all -- the
    grapheme joiner, enclosing marks, and unassigned points fold
    to themselves, so a pattern treating them as marks would find
    words the scan never counted. Two word characters vanish too
    (the halfwidth katakana voiced marks, whose decomposition is
    a combining mark). Derived by asking _fold itself, so the
    class cannot drift from the folding it serves; the ranges are
    a few hundred points, asked once."""
    points = [point
              for low, high in ((0x0300, 0x036F), (0x1AB0, 0x1AFF),
                                (0x1DC0, 0x1DFF), (0x20D0, 0x20FF),
                                (0xFE20, 0xFE2F), (0xFF9E, 0xFF9F))
              for point in range(low, high + 1)
              if not _fold(chr(point))]
    runs: list[list[int]] = []
    for point in points:
        if runs and point == runs[-1][1] + 1:
            runs[-1][1] = point
        else:
            runs.append([point, point])
    return "".join(chr(low) if low == high else f"{chr(low)}-{chr(high)}"
                   for low, high in runs)


_VANISHING_CLASS = _vanishing_class()
_VANISHING_RUN = re.compile(f"[{_VANISHING_CLASS}]+")


def _skeleton(surface: str) -> str:
    """A spelling without the characters folding deletes. Two
    spellings with one skeleton fold to the same word however
    their marks differ, which is what lets a pattern carry them
    as one."""
    return _VANISHING_RUN.sub("", surface)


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
#   brazileiro and surpreza stay misses.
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
# baptista, brazileiro, asthma. There is still no stemming and no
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


def _chunk_pattern(token: str):
    """A pattern every word folding to ``token`` must match, for
    skipping an ASCII chunk whole.

    The old skip asked whether the token itself stood in the chunk;
    teoria does not stand in a chunk printing theoria, so that
    question would now skip the very books this folding is for.
    Each letter therefore answers for what may have folded into it
    -- t for th, ct, pt, bt, and tt; f for ph and ff; n for mn and,
    before f or t, for m; a single consonant for its double; i for
    y and for the i an old -ea never had; the h an old cahir kept
    between vowels; and the whole-word table's own forms. It is a
    superset on purpose: a chunk it matches is scanned word by
    word and judged exactly, a chunk it does not match cannot hold
    a word that folds to the token. Bounded pieces only, no nested
    quantifier, so a hostile chunk costs one C scan."""
    pieces = []
    for index, char in enumerate(token):
        before = token[index - 1] if index else ""
        after = token[index + 1] if index + 1 < len(token) else ""
        if before in "aeiou" and char in "aeiou":
            pieces.append("h?")
        if char == "t":
            # A silent c, p, or b only drops inside a word, so a
            # token starting in t anchors the scan on t itself.
            piece = r"t[ht]?" if not index else r"[cpb]?t[ht]?"
        elif char == "f":
            piece = r"(?:ph|f{1,8})"
        elif char == "c" and not index and after in "ei":
            piece = r"(?:sc|c{1,8})"
        elif char == "c" and after == "r":
            piece = r"(?:ch|c{1,8})"
        elif char == "r":
            piece = "rh?"
        elif char == "n" and not index:
            piece = "n"
        elif char == "n":
            piece = (r"(?:mn|n{1,8}|m)" if after in "ft"
                     else r"(?:mn|n{1,8})")
        elif char == "i" and before == "e" \
                and token[index + 1:] in ("a", "as"):
            piece = "[iy]?"
        elif char == "i" and before == "a" and not after:
            piece = "[iye]"
        elif char == "i":
            piece = "[iy]"
        elif char == "u" and before == "e" \
                and token[index + 1:] in ("", "s"):
            piece = "[uo]"
        elif char == "s" and not after:
            piece = "[sz]"
        elif char in "bcdfglmp":
            piece = char + "{1,8}"
        else:
            piece = re.escape(char)
        pieces.append(piece)
    forms = ["".join(pieces)] + [re.escape(old) for old in
                                 _OLD_FORMS.get(token, ())]
    # Whole words only, as the matching itself is: the boundaries
    # are also what keep a chunk that is one repeated letter from
    # being retried at every letter of it.
    return re.compile(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])"
                      % "|".join(forms))


@dataclass(frozen=True)
class FullTextQuery:
    """One full-text query: quoted phrases and loose words.

    ``"olhos de ressaca"`` is a phrase -- those words, contiguous,
    in that order; words outside quotes must each appear as a whole
    word somewhere in the work. Nothing is dropped as a stopword:
    searching ``de`` finds ``de``, counted honestly.
    """

    phrases: tuple[tuple[str, ...], ...] = ()
    terms: tuple[str, ...] = ()

    @property
    def tokens(self) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for phrase in self.phrases:
            for token in phrase:
                seen.setdefault(token)
        for token in self.terms:
            seen.setdefault(token)
        return tuple(seen)

    def __bool__(self) -> bool:
        return bool(self.phrases or self.terms)


_QUOTE_PAIRS = {'"': '"', "“": "”", "«": "»"}


def parse_full_text_query(query: str) -> FullTextQuery:
    """Quotes (straight, curly, or guillemets) make a phrase; an
    unclosed quote phrases the rest of the query, because a person
    who typed ``"olhos de ressaca`` meant the phrase, not an error.
    Empty quotes mean nothing. At most MAX_QUERY_TOKENS tokens are
    kept, in typed order, so a hostile query is bounded work."""
    text = query[:MAX_QUERY_CHARS]
    pieces: list[tuple[bool, str]] = []  # (quoted, chunk)
    start = 0
    index = 0
    while index < len(text):
        closer = _QUOTE_PAIRS.get(text[index])
        if closer is None:
            index += 1
            continue
        pieces.append((False, text[start:index]))
        end = text.find(closer, index + 1)
        if end == -1:
            pieces.append((True, text[index + 1:]))
            start = len(text)
            break
        pieces.append((True, text[index + 1:end]))
        index = start = end + 1
    if start < len(text):
        pieces.append((False, text[start:]))
    phrases: list[tuple[str, ...]] = []
    terms: list[str] = []
    budget = MAX_QUERY_TOKENS
    for quoted, chunk in pieces:
        if budget <= 0:
            break
        # Old spelling folds here, in quotes and out of them, so
        # "bela bella" is one word asked once and a quoted phrase
        # is the same sentence in either spelling (see
        # _old_spelling).
        tokens = [_old_spelling(token)
                  for token in _tokens(chunk)[:budget]]
        if not tokens:
            continue
        budget -= len(tokens)
        if quoted:
            phrase = tuple(tokens)
            if phrase not in phrases:
                phrases.append(phrase)
        else:
            for token in tokens:
                if token not in terms:
                    terms.append(token)
    return FullTextQuery(tuple(phrases), tuple(terms))


def _scan_tokens(segments, wanted):
    """(counts, surfaces) for the wanted tokens over ``segments``.

    Counts are whole-word occurrences, exact. Surfaces are the
    spellings the book itself uses for each token ("Capitú",
    "CAPITÚ", "capitu"), which is what lets a plain C regex find
    positions and phrases accent-insensitively afterwards, without
    folding the book word by word in Python. The chunk walk and
    distinct-word counting are the old fast shape, kept: per chunk
    the Python work is proportional to its distinct words, and an
    ASCII chunk holding nothing that could fold to a token is
    skipped whole (see :func:`_chunk_pattern` -- teoria itself
    does not stand in a chunk printing theoria). A word is counted
    once however it is spelled: folding decides which token a
    surface answers, never how many times the book printed it,
    and the surfaces kept are the book's own, so every position,
    snippet, and painted word afterwards is the original text."""
    counts: Counter = Counter()
    surfaces: dict[str, set[str]] = {token: set() for token in wanted}
    cache: dict[str, tuple[tuple[str, str], ...]] = {}
    needles = [(token, _chunk_pattern(token)) for token in wanted]
    # The first letters a word folding to a token can start with:
    # the token's own, p for a ph- the f came from, s for a sc-,
    # y for an i, and the whole-word table's own (hontem, egreja,
    # Yaya). Every other word of the book -- most of them -- is
    # judged by that one letter and never folded at all, which is
    # what keeps this search the speed it was: folding every
    # distinct word of Os Maias cost half as much again.
    starts = set()
    for token in wanted:
        starts.add(token[0])
        if token[0] == "f":
            starts.add("p")
        elif token[0] == "i":
            starts.add("y")
        elif token[0] == "c" and token[1:2] in ("e", "i"):
            starts.add("s")
        starts.update(old[0] for old in _OLD_FORMS.get(token, ()))
    for _location, text in segments:
        for _offset, chunk in _match_chunks(text):
            if chunk.isascii():
                lowered = chunk.lower()
                if not any(token in lowered
                           or pattern.search(lowered)
                           for token, pattern in needles):
                    continue
            for word, count in Counter(chunk.split()).items():
                matched = cache.get(word)
                if matched is None:
                    matched = tuple(
                        (token, surface)
                        for surface in _TEXT_TOKEN.findall(word)
                        if (folded := _fold(surface))
                        and folded[0] in starts
                        and (token := folded if folded in wanted
                             else _old_spelling(folded)) in wanted)
                    if len(word) <= _MAX_CACHED_WORD_CHARS \
                            and len(cache) < _MAX_FOLD_CACHE:
                        cache[word] = matched
                for token, surface in matched:
                    counts[token] += count
                    known = surfaces[token]
                    if len(known) < MAX_SURFACES_PER_TOKEN:
                        known.add(surface)
    return counts, surfaces


# The in-memory word index, one work at a time.
#
# The persistent index caches text, not words, so every search --
# warm or not, found or not -- used to re-split, re-count,
# re-tokenize, and re-fold the whole shelf: measured on the
# bundled shelf, _scan_tokens was 95% of a warm search, and an
# absent word cost what a common one did. This index is that
# scan's own answer kept for the session: folded token ->
# (exact whole-word count, the book's own surface spellings),
# built in the scan's exact order and under its exact surface
# cap, so a dictionary lookup returns what the scan would have
# returned, count for count and spelling for spelling. Memory
# only, never persisted: no index format moves, no file to
# authenticate or invalidate, and the first search of a session
# pays the build instead of pretending otherwise.
#
# Declared caps, because a vocabulary had none: the largest
# bundled book holds about 20,000 tokens, so 120,000 is roughly
# six of it; a work past any cap is simply not indexed and is
# scanned exactly as before, never indexed in part. The total
# cap bounds the session's whole word memory the same way.
MAX_WORD_INDEX_TOKENS_PER_WORK = 120_000
MAX_WORD_INDEX_SURFACES_PER_WORK = 240_000
MAX_WORD_INDEX_RAW_WORDS_PER_WORK = 300_000
MAX_WORD_INDEX_SURFACE_CHARS_PER_WORK = 4_000_000
MAX_WORD_INDEX_TOKENS_TOTAL = 1_000_000


def build_word_index(segments):
    """``{token: (count, surfaces)}`` for one work's whole
    segments, or None when a declared cap says this work is not
    indexed (the caller scans it as before).

    Equivalence with :func:`_scan_tokens` is the whole design.
    Raw words are counted merged over the work in segment and
    chunk order, which is the order the scan first meets them
    (Counter keeps first appearance), so the surface cap keeps
    the same 256 spellings the scan keeps. Every text token
    inside a raw word counts once per printing of that word --
    ``casa-casa`` is two -- folded by the same _fold and
    _old_spelling. A folded word longer than any query can be
    (MAX_QUERY_CHARS) is skipped: no parsed query can ask for
    it, and keeping a megabyte word would be a second copy of
    a hostile book. What is NOT reproduced here is the scan's
    one query-dependent shortcut, counting a surface whose
    folded form equals the token asked even when _old_spelling
    would move it; :func:`word_index_lookup` refuses those
    tokens instead, so they take the scan itself."""
    raw: Counter = Counter()
    for _location, text in segments:
        for _offset, chunk in _match_chunks(text):
            raw.update(chunk.split())
            if len(raw) > MAX_WORD_INDEX_RAW_WORDS_PER_WORK:
                return None
    entries: dict[str, list] = {}
    surfaces_total = 0
    surface_chars = 0
    for word, count in raw.items():
        for surface in _TEXT_TOKEN.findall(word):
            folded = _fold(surface)
            if not folded or len(folded) > MAX_QUERY_CHARS:
                continue
            token = _old_spelling(folded)
            entry = entries.get(token)
            if entry is None:
                if len(entries) >= MAX_WORD_INDEX_TOKENS_PER_WORK:
                    return None
                entry = entries[token] = [0, {}]
            entry[0] += count
            known = entry[1]
            if surface not in known \
                    and len(known) < MAX_SURFACES_PER_TOKEN:
                surfaces_total += 1
                surface_chars += len(surface)
                if surfaces_total > MAX_WORD_INDEX_SURFACES_PER_WORK \
                        or surface_chars \
                        > MAX_WORD_INDEX_SURFACE_CHARS_PER_WORK:
                    return None
                known[surface] = None
    return {token: (count, tuple(known))
            for token, (count, known) in entries.items()}


def word_index_lookup(index, wanted):
    """(counts, surfaces) from a word index, exactly as
    :func:`_scan_tokens` answers, or None when this query must
    take the scan.

    _old_spelling is not idempotent: a query can normalize to
    a token that is not its own fixed point (``condemnnados``
    folds to ``condemnados``, which folds again to
    ``condenados``), and the scan then also counts surfaces
    folding to the token itself, which this index files under
    the further folding. One honest line settles it: a token
    that is not a fixed point is never answered from memory."""
    if any(_old_spelling(token) != token for token in wanted):
        return None
    counts: Counter = Counter()
    surfaces: dict[str, set[str]] = {}
    for token in wanted:
        entry = index.get(token)
        if entry is None:
            surfaces[token] = set()
        else:
            counts[token] = entry[0]
            surfaces[token] = set(entry[1])
    return counts, surfaces


def _alternation(surfaces, budget=MAX_PATTERN_CHARS) -> str:
    """The spellings as one bounded pattern piece.

    Spellings are grouped by skeleton (see _skeleton); a skeleton
    carries, per gap between its characters, the set of folding-
    deleted marks its spellings were actually seen with there, as
    one ``[marks]*`` class. That is exact, not a shortcut: every
    whole word the piece can match has a kept skeleton and only
    deleted marks besides, so it folds to the word that skeleton
    folds to -- never a word the scan did not count -- and every
    kept spelling matches, however long its mark runs, including
    mark spellings the surface cap dropped, which the literal
    alternation silently missed. A skeleton seen only bare stays
    literal, so an ordinary book's pattern is the one it always
    was. A gap seen with most of the mark alphabet carries the
    compact vanishing class instead of spelling the set out. Each
    mark class is followed by a lookahead refusing its own marks,
    so the engine can never hand marks back one by one: without
    it, a quoted phrase after a fifteen-thousand-mark word retried
    the phrase gap -- marks are non-word characters, so the gap
    could eat them -- at every mark, minutes for one book.

    What remains bounded by declaration is skeleton bulk itself:
    pieces are kept shortest first up to MAX_PATTERN_CHARS (the
    shortest always, so a token is never left patternless), and a
    spelling past the cap is counted exactly but not carried,
    exactly as a spelling past MAX_SURFACES_PER_TOKEN already was.
    Every character is escaped: book and query words are data,
    never pattern."""
    groups: dict[str, list[set] | None] = {}
    for surface in surfaces:
        runs = list(_VANISHING_RUN.finditer(surface))
        if not runs:
            groups.setdefault(surface, None)
            continue
        skeleton = _skeleton(surface)
        gaps = groups.get(skeleton)
        if gaps is None:
            gaps = groups[skeleton] = [set()
                                       for _ in range(len(skeleton) + 1)]
        marks_before = 0
        for run in runs:
            known = gaps[run.start() - marks_before]
            marks_before += len(run.group())
            # The distinct marks only, one C sweep each, and none
            # past the point where the compact class stands in:
            # a set update over a fifteen-thousand-mark run was
            # most of the search that remained.
            rest = run.group()
            while rest and len(known) <= 24:
                known.add(rest[0])
                rest = rest.replace(rest[0], "")
    pieces = []
    for skeleton, gaps in groups.items():
        if gaps is None:
            piece = re.escape(skeleton)
        else:
            parts = []
            for index, char in enumerate(skeleton + " "):
                marks = gaps[index]
                if marks:
                    mark_class = _VANISHING_CLASS if len(marks) > 24 \
                        else re.escape("".join(sorted(marks)))
                    parts.append(f"[{mark_class}]*(?![{mark_class}])")
                if index < len(skeleton):
                    parts.append(re.escape(char))
            piece = "".join(parts)
        pieces.append((len(piece), skeleton, piece))
    pieces.sort()
    kept = []
    total = 0
    for length, skeleton, piece in pieces:
        if kept and total + length > budget:
            continue
        kept.append((skeleton, piece))
        total += length + 1
    # Longest skeleton first, so the longer word wins at one place
    # before a boundary has to refuse the shorter.
    kept.sort(key=lambda item: (-len(item[0]), item[0]))
    return "|".join(piece for _skeleton_text, piece in kept)


def _token_pattern(surfaces, budget=MAX_PATTERN_CHARS):
    if not surfaces:
        return None
    body = _alternation(surfaces, budget)
    return re.compile(rf"(?<!{_TOKEN_CHAR})(?:{body})(?!{_TOKEN_CHAR})")


def _phrase_pattern(phrase, surfaces):
    if any(not surfaces.get(token) for token in phrase):
        return None
    gap = rf"[\W_]{{1,{MAX_PHRASE_GAP_CHARS}}}"
    body = gap.join(rf"(?:{_alternation(surfaces[token])})"
                    for token in phrase)
    return re.compile(rf"(?<!{_TOKEN_CHAR})(?:{body})(?!{_TOKEN_CHAR})")


def _spans(pattern, text, limit=None):
    found = []
    if pattern is None:
        return found
    for match in pattern.finditer(text):
        found.append((match.start(), match.end()))
        if limit is not None and len(found) >= limit:
            break
    return found


_TOKEN_CHAR_RE = re.compile(_TOKEN_CHAR)
_WHOLE_TOKEN_RE = re.compile(rf"{_TOKEN_CHAR}+")


def _literal_spellings(surfaces, budget=MAX_PATTERN_CHARS):
    """The spellings themselves when their pattern is exactly
    those literals, else None.

    A pattern with a lookbehind and an alternation gives the
    regular-expression engine no literal to jump to, so it tries
    every character of every segment: measured on the bundled
    shelf, that walk alone was 0.85 seconds of CPU for the anchor
    word of one three-word search and 0.80 more for the exact
    phrase, of 1.95 whole -- a warm search for common words cost
    thirty times a one-word search although the word index had
    already answered where the words are not. When every spelling
    is one whole token carrying no mark folding deletes, and the
    pattern budget keeps them all, the pattern can match nothing
    but those spellings standing as whole words, and ``str.find``
    -- a C search for a literal -- finds them in 0.04 seconds.
    Anything else (deleted marks, a spelling the budget would
    drop, a spelling that is not one token) keeps the pattern
    itself, unchanged, so this is the same answer by a cheaper
    road, never a narrower search. One letter keeps it too: it
    stands inside half the words of a book, so a literal search
    stops in Python at every one of them -- measured slower
    than the pattern for ``a o e`` (4.21 against 3.57 seconds),
    where two letters already win."""
    total = 0
    for surface in surfaces:
        if len(surface) < 2 or _VANISHING_RUN.search(surface) \
                or not _WHOLE_TOKEN_RE.fullmatch(surface):
            return None
        total += len(re.escape(surface)) + 1
    if surfaces and total - 1 > budget:
        return None
    return tuple(surfaces)


def _token_spans(surfaces, text, limit=None,
                 budget=MAX_PATTERN_CHARS):
    """Whole-word occurrences of one token's spellings: exactly
    ``_spans(_token_pattern(...))``, by literal search when the
    spellings allow it (see _literal_spellings). Whole-word
    occurrences of token spellings can never overlap -- the
    character at each edge is no token character, so no second
    occurrence can start inside the first -- which is what lets
    each spelling stop at ``limit`` of its own: past that, a
    spelling's occurrences all stand behind ``limit`` real ones.
    The order is the pattern's own (earliest, then its longest-
    first alternation), kept even where overlap cannot happen,
    so the two roads cannot drift apart quietly."""
    spellings = _literal_spellings(surfaces, budget)
    if spellings is None:
        return _spans(_token_pattern(surfaces, budget), text, limit)
    found = []
    for surface in spellings:
        start = 0
        kept = 0
        while limit is None or kept < limit:
            index = text.find(surface, start)
            if index < 0:
                break
            end = index + len(surface)
            if (index == 0
                    or not _TOKEN_CHAR_RE.match(text[index - 1])) \
                    and (end >= len(text)
                         or not _TOKEN_CHAR_RE.match(text[end])):
                found.append((index, -len(surface), surface, end))
                kept += 1
            start = index + 1
    found.sort()
    spans = []
    for index, _length, _surface, end in found:
        if spans and index < spans[-1][1]:
            continue
        spans.append((index, end))
        if limit is not None and len(spans) >= limit:
            break
    return spans


def _phrase_candidates(pattern, phrase, surfaces, text):
    """Where a phrase could start, or None to walk the pattern.

    A phrase match begins with its first word, with no token
    character before it, so when that word's spellings are
    literals the only places worth asking the pattern about are
    where one of them stands so -- the pattern still decides
    every match, gap, marks, boundaries and all, it is only not
    asked about the other fourteen million characters. What
    follows the first word is deliberately not pre-judged: the
    phrase gap may eat characters a whole-word test would refuse.
    A text dense with the first word (a book that is one repeated
    sentence) hands back None instead: there the pattern's own
    C walk is the cheaper truth, and collecting candidates would
    be the slow road dressed as the fast one."""
    if pattern is None or not phrase:
        return None
    spellings = _literal_spellings(surfaces[phrase[0]])
    if spellings is None:
        return None
    # Real prose stands far under this (the commonest first word
    # measured, ``de``, starts under one character in a hundred);
    # a repeated sentence crosses it early, so refusing costs a
    # small prefix of the text, never the whole collection plus
    # the pattern walk it was trying to save.
    room = max(512, len(text) // 64)
    starts = set()
    for surface in spellings:
        start = 0
        while True:
            index = text.find(surface, start)
            if index < 0:
                break
            if index == 0 \
                    or not _TOKEN_CHAR_RE.match(text[index - 1]):
                starts.add(index)
                if len(starts) > room:
                    return None
            start = index + 1
    return sorted(starts)


def _phrase_spans(pattern, phrase, surfaces, text, limit=None):
    """Phrase occurrences, non-overlapping, in order: the
    pattern's own matches, asked only where they can start."""
    starts = _phrase_candidates(pattern, phrase, surfaces, text)
    if starts is None:
        return _spans(pattern, text, limit)
    spans = []
    end = 0
    for index in starts:
        if index < end:
            continue
        match = pattern.match(text, index)
        if match is None:
            continue
        spans.append((match.start(), match.end()))
        end = match.end()
        if limit is not None and len(spans) >= limit:
            break
    return spans


def _phrase_count(pattern, phrase, surfaces, text):
    """(occurrences, first span or None) for one phrase in one
    text, counted exactly. The dense text keeps the count in C
    (``subn``), as it always was; the ordinary book is asked only
    where the phrase can start, and its occurrences are few
    enough to hold."""
    if pattern is None:
        return 0, None
    starts = _phrase_candidates(pattern, phrase, surfaces, text)
    if starts is None:
        hit = pattern.search(text)
        if hit is None:
            return 0, None
        return pattern.subn("", text)[1], (hit.start(), hit.end())
    count = 0
    first = None
    end = 0
    for index in starts:
        if index < end:
            continue
        match = pattern.match(text, index)
        if match is None:
            continue
        if first is None:
            first = (match.start(), match.end())
        count += 1
        end = match.end()
    return count, first


def _passages(text, parsed, surfaces, counts, limit):
    """Passage spans in one text, in order, at most ``limit``.

    A quoted query's passages are the phrase itself. One loose
    word's are its occurrences. Several loose words' are the
    places they actually meet -- every word within
    PASSAGE_WINDOW_CHARS of the rarest one -- so the passage shown
    is the passage found, not the first "de" in a license page.
    When the words never meet, the rarest word's own places stand
    in, honestly: the work matched, the words are scattered."""
    if parsed.phrases:
        spans = []
        for phrase in parsed.phrases:
            spans.extend(_phrase_spans(
                _phrase_pattern(phrase, surfaces), phrase,
                surfaces, text, limit + 1))
        spans.sort()
        kept = []
        for span in spans:
            if kept and span[0] < kept[-1][1]:
                continue  # overlapping phrases: one passage
            kept.append(span)
            if len(kept) >= limit:
                break
        return kept
    if len(parsed.terms) == 1:
        return _token_spans(surfaces[parsed.terms[0]], text, limit)
    anchor = min(parsed.terms, key=lambda t: counts.get(t, 0))
    others = [(term, _token_pattern(surfaces[term]))
              for term in parsed.terms if term != anchor]
    anchors = _token_spans(surfaces[anchor], text,
                           MAX_ANCHORS_EXAMINED)
    # Sixteen common words pasted without quotes used to cost
    # most of a search here alone: every anchor re-ran every
    # other word's pattern over a fresh thousand-character
    # slice, thousands of anchors a shelf. When the anchors are
    # many against the text, each word's positions are found
    # once and the neighbour is a bisect; when they are few --
    # one rare anchor in a giant segment -- the slice walk is
    # already the cheaper truth and stays. Both answer the
    # same passage, ties included (the earliest of equally
    # near), which the tests hold against the slice walk itself.
    positions = None
    if anchors and len(anchors) * len(others) \
            * 2 * PASSAGE_WINDOW_CHARS >= 2 * len(text):
        # One walk for every word, not one walk each: a surface
        # spelling answers exactly one token (folding decides),
        # whole-word boundaries mean the combined pattern can
        # only match the word standing there, and fifteen walks
        # of every segment was most of the cost left.
        # Owned by skeleton, not spelling: a pattern piece matches
        # a skeleton under any of its deleted marks (see
        # _alternation), so the word standing there may be a mark
        # spelling no surface list kept. One skeleton folds to one
        # word, so it can answer two terms only if something is
        # already inconsistent; then each word walks alone.
        # Literal spellings are found by literal search, a word
        # at a time -- cheaper than one combined pattern walk,
        # and the same occurrences (see _token_spans; each word
        # inside its own pattern budget is what literal means).
        # Marks or a dropped spelling keep the combined walk.
        # Many words, though, are one combined walk against a
        # literal search per spelling -- sixteen stopwords carry
        # some fifty spellings, several one or two letters long,
        # and measured slower literal than combined (5.95 against
        # 5.41 seconds of CPU on the bundled shelf). Few words
        # take the literal road; many keep the one walk.
        literal = len(others) <= 8 and all(
            _literal_spellings(surfaces[term]) is not None
            for term, _pattern in others)
        owner: dict[str, int] = {}
        consistent = not literal
        for number, (term, _pattern) in enumerate(others):
            for surface in surfaces[term]:
                skeleton = _skeleton(surface)
                if owner.setdefault(skeleton, number) != number:
                    consistent = False
        found: list[list] = [
            _token_spans(surfaces[term], text) if literal else []
            for term, _pattern in others]
        combined = _token_pattern(
            {surface for term, _pattern in others
             for surface in surfaces[term]},
            # Each term's own budget, so combining the walks never
            # drops a spelling a lone walk would have carried.
            MAX_PATTERN_CHARS * len(others)) if consistent else None
        if combined is not None:
            for match in combined.finditer(text):
                found[owner[_skeleton(match.group())]].append(
                    (match.start(), match.end()))
        positions = []
        for number, (term, pattern) in enumerate(others):
            spans = found[number] if literal or combined is not None \
                else _spans(pattern, text) if pattern else []
            positions.append((
                pattern, spans, [span[0] for span in spans],
                max((len(s) for s in surfaces[term]), default=0)))
    passages = []
    for start, end in anchors:
        if passages and start < passages[-1][1]:
            continue
        low = max(0, start - PASSAGE_WINDOW_CHARS)
        high = min(len(text), end + PASSAGE_WINDOW_CHARS)
        span = [start, end]
        for number, (term, pattern) in enumerate(others):
            if positions is None:
                near = _token_spans(surfaces[term], text[low:high]) \
                    if pattern else []
                # The occurrence nearest the anchor, not merely
                # first.
                best = min(((low + s[0], low + s[1]) for s in near),
                           key=lambda s: abs(s[0] - start),
                           default=None)
            else:
                best = _nearest_in_window(
                    text, positions[number], low, high, start)
            if best is None:
                break
            span[0] = min(span[0], best[0])
            span[1] = max(span[1], best[1])
        else:
            passages.append(tuple(span))
            if len(passages) >= limit:
                return passages
    return passages or anchors[:limit]



def _nearest_in_window(text, position, low, high, start):
    """The occurrence nearest ``start`` inside ``text[low:high]``,
    from positions found once -- the slice walk's own answer.

    A whole-word occurrence inside the window is a whole-word
    occurrence of the text, except at the two cuts: the slice
    cannot see the letter before ``low`` or after ``high``, so
    a spelling standing exactly at a cut answers there even
    when the text joins it to a longer word. That is what the
    slice walk has always shown, so it is reproduced, not
    quietly repaired here -- checked only when no real
    occurrence is nearer, since a cut is the farthest place a
    window holds. Ties keep the earliest, as ``min`` did."""
    pattern, spans, starts, longest = position
    if pattern is None:
        return None
    first = bisect_left(starts, low)
    around = bisect_left(starts, start)
    best = None
    for index in (around - 2, around - 1, around):
        if first <= index < len(spans) and spans[index][1] <= high:
            if best is None or abs(spans[index][0] - start) \
                    < abs(best[0] - start):
                best = spans[index]
    # The neighbour on the far side of the anchor may sit past
    # an occurrence the window cut: starts are sorted and the
    # spans never overlap, so the two around the anchor are the
    # only real candidates a nearest can be.
    if low and (best is None
                or abs(best[0] - start) >= start - low):
        cut = pattern.match(text[low:min(high, low + longest + 1)])
        if cut is not None:
            best = (low, low + cut.end())
    if high < len(text) and (best is None or abs(best[0] - start)
                             > high - longest - start):
        tail = max(low, high - longest)
        for cut in pattern.finditer(text[tail:high]):
            if tail + cut.end() != high:
                continue
            if cut.start() == 0 and tail > low and _TOKEN_CHAR_RE.match(
                    text[tail - 1]):
                continue  # the slice itself saw that letter
            found = (tail + cut.start(), high)
            if best is None or abs(found[0] - start) \
                    < abs(best[0] - start):
                best = found
    return best


def find_passages(text: str, query: str, limit: int = 200):
    """(spans, more) -- where ``query`` occurs in one plain text,
    under exactly the search's rules, for the reading page to
    highlight. At most ``limit`` spans; ``more`` says the text held
    further passages past them, so a counter never claims the cut
    is the whole answer."""
    parsed = parse_full_text_query(query)
    if not parsed or not text:
        return [], False
    counts, surfaces = _scan_tokens([("", text)], set(parsed.tokens))
    if any(not counts.get(token) for token in parsed.tokens):
        return [], False
    spans = _passages(text, parsed, surfaces, counts, limit + 1)
    return spans[:limit], len(spans) > limit


def occurrences_in_text(text: str, query: str, limit: int):
    """(spans, more, exact, common_capped) for one book's own
    occurrence list, under the search's rules but never lying
    about what a span is.

    A quoted phrase or one word gives its real occurrences.
    Several loose words give only the places they actually meet
    (every word near the rarest one) -- never the rarest word
    standing alone dressed up as a passage -- and ``exact``
    counts how often those words also stand contiguous in the
    typed order, so the reading page can reconcile its number
    with the shelf search's "the exact phrase appears N times"
    instead of showing two unexplained counts. ``exact`` is
    ``None`` when the query is not loose words. ``common_capped``
    says the rarest loose word occurred more often than the
    co-occurrence walk examines, so a count of meetings is a
    floor the caller must declare, not a total. At most ``limit``
    spans; ``more`` says the text held further ones."""
    parsed = parse_full_text_query(query)
    if not parsed or not text or limit <= 0:
        return [], False, None, False
    counts, surfaces = _scan_tokens([("", text)], set(parsed.tokens))
    loose = not parsed.phrases and len(parsed.terms) > 1
    if any(not counts.get(token) for token in parsed.tokens):
        return [], False, (0 if loose else None), False
    spans = _passages(text, parsed, surfaces, counts, limit + 1)
    exact = None
    common_capped = False
    if loose:
        pattern = _phrase_pattern(parsed.terms, surfaces)
        exact = _phrase_count(pattern, parsed.terms, surfaces,
                              text)[0]
        anchor = min(parsed.terms, key=lambda t: counts.get(t, 0))
        common_capped = counts[anchor] > MAX_ANCHORS_EXAMINED
        if spans and not _meets(text, parsed, surfaces, spans[0]):
            spans = []  # the words are scattered; no meeting here
    return spans[:limit], len(spans) > limit, exact, common_capped


def passage_word_spans(text: str, query: str, span) -> list:
    """What to paint inside one passage: the phrase or the word
    itself, or -- for loose words -- each searched word where it
    stands, never the whole stretch between them. Painting the
    stretch yellowed half a paragraph, dialogue included, and
    told the reader nothing about which words matched. Only the
    passage's own characters are scanned, so this stays cheap
    however common the words are in the book."""
    parsed = parse_full_text_query(query)
    if parsed.phrases or len(parsed.terms) <= 1:
        return [span]
    piece = text[span[0]:span[1]]
    _counts, surfaces = _scan_tokens([("", piece)], set(parsed.tokens))
    words = []
    for token in parsed.terms:
        words.extend((span[0] + start, span[0] + end)
                     for start, end in _token_spans(
                         surfaces[token], piece))
    words.sort()
    kept = []
    for word in words:
        if not kept or word[0] >= kept[-1][1]:
            kept.append(word)
    return kept or [span]


def fair_budgets(lengths: list[int], total: int) -> list[int]:
    """``total`` characters shared over works of ``lengths`` by
    water-filling: every work rises to the same level, works
    shorter than the level are searched whole and hand their unused
    share to the longer ones. One 25 MB import can no longer blind
    the classics -- it is searched in part, and named as partial --
    and a lone work still gets the whole budget. The sum never
    passes ``total``; no work is allotted more than it holds."""
    budgets = [0] * len(lengths)
    remaining = max(0, total)
    open_works = [i for i, length in enumerate(lengths) if length > 0]
    while open_works and remaining > 0:
        share = remaining // len(open_works)
        if share == 0:
            for i in open_works[:remaining]:
                budgets[i] += 1
            break
        still_open = []
        for i in open_works:
            room = lengths[i] - budgets[i]
            given = min(room, share)
            budgets[i] += given
            remaining -= given
            if budgets[i] < lengths[i]:
                still_open.append(i)
        if len(still_open) == len(open_works):
            # Nobody finished: the level was the share, and what
            # remains is smaller than one more round.
            for i in still_open[:remaining]:
                budgets[i] += 1
            break
        open_works = still_open
    return budgets


def match_segments(
    segments: list[tuple[str, str]], query: str, word_index=None
) -> tuple[str, str, int, tuple, str] | None:
    """(snippet, location, occurrences, rank, kind) when the work
    matches, else None. Whole words only, accent-insensitive, old
    Portuguese spelling folded in the comparison only (see
    _old_spelling); a quoted phrase must occur contiguous and in
    order inside one segment (a chapter break is a real break);
    loose words must each occur somewhere.

    Ranking is adjacency, never raw counts: a person who remembers
    "conselheiro Vale morreu" without knowing about quotes gets the
    book where those words stand together, not the book repeating
    "vale" and "morreu" for three hundred pages. Unquoted words
    contiguous in the typed order beat words merely near each
    other, the tightest passage beats a looser one, and words
    scattered through the book come last. ``occurrences`` counts
    only what its ``kind`` says (see FullTextHit) -- never the
    common words summed, a number that read as relevance and was
    not. The snippet is the best passage, in the work's own words,
    and holds every query word whenever one passage does."""
    parsed = parse_full_text_query(query)
    if not parsed:
        return None
    # A word index answers only for the whole segments it was
    # built from; the caller never hands one for a work its
    # budget cut, and a token the index must not answer (see
    # word_index_lookup) falls back to the scan itself.
    answered = word_index_lookup(word_index, set(parsed.tokens)) \
        if word_index is not None else None
    counts, surfaces = answered if answered is not None \
        else _scan_tokens(segments, set(parsed.tokens))
    if any(not counts.get(token) for token in parsed.tokens):
        return None
    first = None  # (segment index, start, location, text, end)
    if parsed.phrases:
        occurrences = 0
        for phrase in parsed.phrases:
            pattern = _phrase_pattern(phrase, surfaces)
            found = 0
            for number, (location, text) in enumerate(segments):
                if pattern is None:
                    break
                # Exact either way: a text dense with the phrase
                # is counted in C, an ordinary segment is asked
                # only where the phrase can start (see
                # _phrase_count).
                counted, hit = _phrase_count(pattern, phrase,
                                             surfaces, text)
                if hit is None:
                    continue
                found += counted
                if first is None or (number, hit[0]) < first[:2]:
                    first = (number, hit[0], location, text, hit[1])
            if not found:
                return None
            occurrences += found
        kind, rank = "occurrences", (0, -occurrences)
    elif len(parsed.terms) == 1:
        occurrences = counts[parsed.terms[0]]
        kind, rank = "occurrences", (0, -occurrences)
        for number, (location, text) in enumerate(segments):
            spans = _passages(text, parsed, surfaces, counts, 1)
            if spans:
                first = (number, spans[0][0], location, text,
                         spans[0][1])
                break
    else:
        # The remembered sentence first: the words contiguous, in
        # the typed order, quotes or no quotes.
        pattern = _phrase_pattern(parsed.terms, surfaces)
        exact = 0
        if pattern is not None:
            for number, (location, text) in enumerate(segments):
                counted, hit = _phrase_count(pattern, parsed.terms,
                                             surfaces, text)
                if hit is None:
                    continue
                exact += counted
                if first is None:
                    first = (number, hit[0], location, text, hit[1])
        if exact:
            occurrences, kind = exact, "exact"
            rank = (0, -exact)
        else:
            best = None  # (span length, segment, start, ...)
            meetings = 0
            stand_in = None
            for number, (location, text) in enumerate(segments):
                spans = _passages(text, parsed, surfaces, counts,
                                  MAX_ANCHORS_EXAMINED)
                if not spans:
                    continue
                if stand_in is None:
                    stand_in = (number, spans[0][0], location, text,
                                spans[0][1])
                if not _meets(text, parsed, surfaces, spans[0]):
                    continue  # the anchor alone: no meeting here
                meetings += len(spans)
                for start, finish in spans:
                    candidate = (finish - start, number, start,
                                 location, text, finish)
                    if best is None or candidate[:3] < best[:3]:
                        best = candidate
            if best is not None:
                length, number, start, location, text, finish = best
                first = (number, start, location, text, finish)
                occurrences, kind = meetings, "near"
                rank = (1, length, -meetings)
            else:
                first = stand_in
                occurrences, kind = 0, "scattered"
                # The rarest word leads, so a book where every word
                # is plentiful still beats one holding each once --
                # but only among the scattered, never over a passage.
                rank = (2, -min(counts[t] for t in parsed.terms))
    if first is None:
        return None
    _number, start, location, text, end = first
    return (_snippet(text, start, end, parsed, surfaces),
            _clean(location)[:200], occurrences, rank, kind)


# One word of a book, for display: past this a "word" is a hash, a
# URL, or a letter under fifteen thousand combining marks. A
# snippet cuts it after its opening characters and marks the cut
# with a spaced ellipsis -- an omission the reader can see, never
# a head spliced to a tail and passed off as the book's word, and
# never the whole run carried to the page. No word of the
# bundled sample came near it (longest spelling: 21 characters).
_SNIPPET_WORD = re.compile(rf"{_TOKEN_CHAR}{{65,}}")


def _shown(value: str) -> str:
    return _clean(_SNIPPET_WORD.sub(
        lambda match: match.group()[:32] + " …",
        value))


def _snippet(text, start, end, parsed, surfaces) -> str:
    """The passage in the work's own words, holding every query
    word the passage holds, inside MAX_SNIPPET_CHARS of the book
    (the ellipses that say it was cut may stand outside). A passage
    that fits is shown whole, with a little of what came before
    and more of what follows, never half a word at either edge
    when a space is near. A wide passage -- words near, but
    hundreds of characters apart -- is shown as the words' own
    surroundings joined by ellipses, instead of a blind cut that
    dropped the very word searched for off the end; when even the
    surroundings overflow, the surroundings shrink, never the
    searched words, and a single word past display length (a
    letter under thousands of combining marks measured a 2,005-
    character snippet) is cut after its opening
    characters, the cut marked by a spaced ellipsis. Only a
    query whose
    searched words alone overflow -- sixteen long words -- is cut
    at the cap, with the ellipsis saying so."""
    if end - start > MAX_SNIPPET_CHARS:
        words = []
        for token in parsed.tokens:
            found = _token_spans(surfaces[token],
                                 text[start:end], 1)
            if found:
                words.append((start + found[0][0],
                              start + found[0][1]))
        snippet = ""
        for radius in (55, 32, 16, 0) if words else ():
            windows = sorted(
                (max(start, low - radius), min(end, high + radius),
                 low, high) for low, high in words)
            merged = [list(windows[0])]
            for low, high, word_low, word_high in windows[1:]:
                if low <= merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], high)
                    merged[-1][3] = max(merged[-1][3], word_high)
                else:
                    merged.append([low, high, word_low, word_high])
            pieces = []
            for low, high, word_low, word_high in merged:
                # Whole words at the edges, but never trimming
                # into the searched word itself.
                if low > start:
                    space = text.find(" ", low, word_low)
                    low = space + 1 if space != -1 else low
                if high < end:
                    space = text.rfind(" ", word_high, high)
                    high = space if space != -1 else high
                pieces.append(_shown(text[low:high]))
            snippet = " … ".join(piece for piece in pieces if piece)
            if merged[0][0] > 0:
                snippet = "…" + snippet
            if merged[-1][1] < len(text):
                snippet += "…"
            if len(snippet) <= MAX_SNIPPET_CHARS + 2:
                return snippet
        if snippet:
            return snippet[:MAX_SNIPPET_CHARS + 1] + "…"
    begin = max(0, start - 80)
    if end - start <= MAX_SNIPPET_CHARS:
        # The passage whole, inside the cap: context before it
        # yields, so a 240-character passage is not shown as 320.
        begin = max(begin, end - MAX_SNIPPET_CHARS)
    if begin:
        space = text.find(" ", begin, start)
        if space != -1:
            begin = space + 1
    finish = min(len(text), begin + MAX_SNIPPET_CHARS)
    if finish < len(text) and finish > end:
        space = text.rfind(" ", end, finish)
        if space != -1:
            finish = space
    snippet = _shown(text[begin:finish])
    if begin > 0:
        snippet = "…" + snippet
    if finish < len(text):
        snippet += "…"
    return snippet


def _meets(text, parsed, surfaces, span) -> bool:
    """Whether every loose word occurs inside ``span`` -- a real
    meeting, not the anchor standing alone."""
    piece = text[span[0]:span[1]]
    return all(_token_spans(surfaces[term], piece, 1)
               for term in parsed.terms)



def _sane_segments(raw: object) -> list[tuple[str, str]] | None:
    """Validate persisted segments, or None if any part is malformed.
    One bad entry loses that entry, never the shelf or the search."""
    if not isinstance(raw, list) or len(raw) > MAX_SEGMENTS_PER_WORK:
        return None
    segments: list[tuple[str, str]] = []
    total = 0
    for item in raw:
        if not isinstance(item, list) or len(item) != 2:
            return None
        location, text = item
        if not isinstance(location, str) or not isinstance(text, str):
            return None
        if len(location) > MAX_LOCATION_CHARS:
            return None
        total += len(text)
        if total > MAX_INDEX_WORK_CHARS:
            return None
        segments.append((location, text))
    return segments


def _entry_mac(key: bytes, work_id: str, fmt: str,
               segments: list[tuple[str, str]],
               in_part: bool = False) -> str:
    """The /4 plain-entry MAC, kept only to authenticate a legacy
    file on its way into /5: migration trusts exactly what /4
    trusted, no more."""
    canonical = json.dumps(
        [_LEGACY_INDEX_FORMAT, work_id, fmt,
         [list(s) for s in segments], bool(in_part)],
        ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


def _blob_mac(key: bytes, work_id: str, fmt: str, chars: int,
              blob: str, in_part: bool, words: str = "") -> str:
    """MAC over the compressed blob and every fact claimed beside
    it, so reopening authenticates the shelf without decoding it,
    and a blob replayed under another work, format, size, or cut
    verifies nowhere. Under /6 the word blob is inside the MAC
    too: a word index swapped in from another work, or edited,
    verifies nowhere and is simply rebuilt."""
    canonical = json.dumps(
        [INDEX_FORMAT, work_id, fmt, chars, bool(in_part), blob,
         words],
        ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


def _blob_mac_v5(key: bytes, work_id: str, fmt: str, chars: int,
                 blob: str, in_part: bool) -> str:
    """The /5 blob MAC, kept only to authenticate a /5 file on its
    way into /6: migration trusts exactly what /5 trusted."""
    canonical = json.dumps(
        [_V5_INDEX_FORMAT, work_id, fmt, chars, bool(in_part), blob],
        ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


def _pack_segments(segments: list[tuple[str, str]]) -> str:
    raw = json.dumps([list(s) for s in segments],
                     ensure_ascii=False,
                     separators=(",", ":")).encode("utf-8")
    return base64.b64encode(zlib.compress(raw, 6)).decode("ascii")


def _unpack_segments(blob: str, chars: int):
    """One work's segments back, or None if the blob is not exactly
    what its entry claims. The MAC already vouched for the blob;
    this still bounds the decoding itself (a decompression bomb
    stops at a cap derived from the declared characters, never at
    the machine's memory) and re-judges the segments by the same
    sanity rules as any persisted entry, character count included.
    """
    try:
        packed = base64.b64decode(blob, validate=True)
    except (binascii.Error, ValueError):
        return None
    # Six bytes a character covers JSON's widest escape; the rest
    # covers every allowed location and the structure around them.
    cap = 6 * chars + 16_000_000
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(packed, cap + 1)
    except zlib.error:
        return None
    if len(raw) > cap or decoder.unconsumed_tail \
            or not decoder.eof or decoder.unused_data:
        return None
    try:
        segments = _sane_segments(json.loads(raw.decode("utf-8")))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if segments is None or sum(len(t) for _w, t in segments) != chars:
        return None
    return segments


# Decompressed ceiling for one work's packed word index, derived
# from the word-index caps themselves: every token's JSON row
# carries its spelling surfaces, and the surface-character cap is
# the bulk; the rest is per-row structure at the token cap.
MAX_WORD_BLOB_RAW_CHARS = 6 * MAX_WORD_INDEX_SURFACE_CHARS_PER_WORK \
    + 512 * MAX_WORD_INDEX_TOKENS_PER_WORK


def _pack_word_index(index: dict) -> str:
    raw = json.dumps(
        [[token, count, list(surfaces)]
         for token, (count, surfaces) in index.items()],
        ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(zlib.compress(raw, 6)).decode("ascii")


def _unpack_word_index(blob: str):
    """One work's word index back, or None when the blob is not
    exactly a word index inside the declared caps. The MAC already
    vouched for the blob; this still bounds the decoding itself and
    re-judges every row by the same caps build_word_index declares,
    so a hand-made blob that somehow verified could still never
    hand a search an index the builder would have refused."""
    try:
        packed = base64.b64decode(blob, validate=True)
    except (binascii.Error, ValueError):
        return None
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(packed, MAX_WORD_BLOB_RAW_CHARS + 1)
    except zlib.error:
        return None
    if len(raw) > MAX_WORD_BLOB_RAW_CHARS or decoder.unconsumed_tail \
            or not decoder.eof or decoder.unused_data:
        return None
    try:
        rows = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(rows, list) \
            or len(rows) > MAX_WORD_INDEX_TOKENS_PER_WORK:
        return None
    index: dict[str, tuple] = {}
    surfaces_total = 0
    surface_chars = 0
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            return None
        token, count, surfaces = row
        if not isinstance(token, str) or not token \
                or len(token) > MAX_QUERY_CHARS or token in index:
            return None
        if not isinstance(count, int) or isinstance(count, bool) \
                or not 1 <= count <= MAX_WORD_INDEX_RAW_WORDS_PER_WORK:
            return None
        if not isinstance(surfaces, list) \
                or len(surfaces) > MAX_SURFACES_PER_TOKEN:
            return None
        seen: set[str] = set()
        for surface in surfaces:
            if not isinstance(surface, str) or not surface \
                    or surface in seen:
                return None
            seen.add(surface)
            surfaces_total += 1
            surface_chars += len(surface)
            if surfaces_total > MAX_WORD_INDEX_SURFACES_PER_WORK \
                    or surface_chars \
                    > MAX_WORD_INDEX_SURFACE_CHARS_PER_WORK:
                return None
        index[token] = (count, tuple(surfaces))
    return index


class FullTextIndex:
    """Extracted-text cache for held works, persisted beside the node.

    Keyed by work ID (the content hash) plus the claimed format it was
    extracted as. In memory when the node is. Corrupt or oversized
    files load as an empty index — the worst case is re-extracting,
    never losing books — and malformed or unauthenticated entries are
    dropped one by one: a persisted entry is trusted only when its
    HMAC verifies under this shelf's local index key, so cached text
    is text this shelf extracted, never text a copied index claims.

    What stays resident is metadata and compressed blobs; a work's
    plain segments are decoded when it is searched and kept only
    inside MAX_INDEX_MEMORY_CHARS, least recently used out first.
    Eviction past a declared cap is by real use in this session (a
    search renews the works it reads), not arrival order alone; the
    order reaches disk whenever the index is next saved for a real
    change, never by rewriting the file just to record a reading.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        # Order is use order, least recently used first.
        # work ID -> (format, in_part, chars, blob, mac, words)
        # where words is the packed word index blob or None.
        self.entries: dict[str, tuple] = {}
        # Decoded segments, same order, own memory cap.
        self._plain: dict[str, list] = {}
        # Decoded word indexes, dropped with their entry.
        self._words_plain: dict[str, dict] = {}
        # Works a cap pushed out this session: eviction is a fact
        # the caller can read, not a silence.
        self.evictions = 0
        self._dirty = False
        # A full-text search (reader thread) puts and evicts while
        # a sync's save serializes the same entries (network
        # thread): every method below runs under this lock, except
        # the disk write itself, which works on a snapshot. The
        # generation tells that write whether newer entries landed
        # while it ran, so it never clears their dirty flag.
        self._lock = threading.RLock()
        self._generation = 0
        self._key: bytes | None = None
        if self.path:
            self._load()

    def __len__(self) -> int:
        with self._lock:
            return len(self.entries)

    @property
    def total_chars(self) -> int:
        with self._lock:
            return sum(entry[2] for entry in self.entries.values())

    def _blob_chars(self) -> int:
        return sum(len(entry[3]) + len(entry[5] or "")
                   for entry in self.entries.values())

    def _remember_plain(self, work_id: str, segments: list) -> None:
        """Keep decoded segments inside the memory cap (lock held).
        A work larger than the cap is served and not kept."""
        self._plain.pop(work_id, None)
        if self.entries[work_id][2] > MAX_INDEX_MEMORY_CHARS:
            return
        self._plain[work_id] = segments
        while sum(self.entries[w][2] for w in self._plain) \
                > MAX_INDEX_MEMORY_CHARS:
            del self._plain[next(iter(self._plain))]

    def _file(self) -> Path:
        assert self.path is not None
        return self.path / INDEX_FILENAME

    def _key_file(self) -> Path:
        assert self.path is not None
        return self.path / INDEX_KEY_FILENAME

    def _read_key(self) -> bytes | None:
        """This shelf's index key, or None when there is no usable
        one (absent, a symlink or non-regular file, oversized, or not
        32 bytes of hex). A planted link must not choose the key an
        index is verified under, so links are refused outright."""
        try:
            info = self._key_file().lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                return None
            descriptor = os.open(
                self._key_file(),
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_NONBLOCK", 0))
            try:
                opened = os.fstat(descriptor)
                if not stat.S_ISREG(opened.st_mode) or \
                        opened.st_size > 4096:
                    return None
                with os.fdopen(descriptor, "rb") as handle:
                    descriptor = -1
                    raw = handle.read(4097)
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
        except OSError:
            return None
        try:
            key = bytes.fromhex(raw.decode("ascii").strip())
        except (UnicodeDecodeError, ValueError):
            return None
        return key if len(key) == 32 else None

    def _ensure_key(self) -> bytes:
        """The index key, minting and publishing one if needed.

        Published by hard link from an exclusively created 0600
        temporary file, so nothing existing is ever replaced: if a
        racing first save (or a planted file) got there first, that
        key is read back and used. A key file that exists but is
        unusable is replaced only in memory — entries then fail to
        verify next load and are re-extracted, never trusted."""
        if self._key is not None:
            return self._key
        assert self.path is not None
        self.path.mkdir(parents=True, exist_ok=True)
        existing = self._read_key()
        if existing is not None:
            self._key = existing
            return existing
        key = secrets.token_bytes(32)
        handle, tmp = tempfile.mkstemp(
            dir=self.path, prefix=".fulltext-index-key-", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="ascii") as stream:
                stream.write(key.hex() + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(tmp, self._key_file())
            except FileExistsError:
                raced = self._read_key()
                if raced is not None:
                    key = raced
            except OSError:
                pass  # cannot publish: this run's key still signs
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        self._key = key
        return key

    def _load(self) -> None:
        self._key = self._read_key()
        if self._key is None:
            # No key this shelf minted: nothing in an index file can
            # be authenticated, so nothing in it is trusted. The
            # works re-extract on the next search.
            return
        try:
            data = read_state_json(self._file(), MAX_INDEX_FILE_BYTES)
        except (OSError, ValueError):
            # Absent, oversized, corrupt, or nested past the parser:
            # start empty and re-extract, books unaffected.
            return
        if not isinstance(data, dict) or data.get("format") not in (
                INDEX_FORMAT, _V5_INDEX_FORMAT, _LEGACY_INDEX_FORMAT):
            return
        legacy = data["format"] == _LEGACY_INDEX_FORMAT
        v5 = data["format"] == _V5_INDEX_FORMAT
        raw_entries = data.get("entries")
        if not isinstance(raw_entries, list):
            return
        total = blobs = 0
        for item in raw_entries[:MAX_SCANNED_ENTRIES]:
            if len(self.entries) >= MAX_INDEX_WORKS:
                break
            if not isinstance(item, dict) or set(item) != (
                    _LEGACY_ENTRY_FIELDS if legacy else
                    _V5_ENTRY_FIELDS if v5 else _ENTRY_FIELDS):
                continue
            work_id, fmt = item.get("work_id"), item.get("format")
            if not is_valid_work_id(work_id) or fmt not in READABLE_FORMATS:
                continue
            if work_id in self.entries \
                    or not isinstance(item.get("in_part"), bool):
                continue
            in_part, mac = item["in_part"], item.get("mac")
            words = None
            if legacy:
                segments = _sane_segments(item.get("segments"))
                if segments is None:
                    continue
                expected = _entry_mac(self._key, work_id, fmt,
                                      segments, in_part)
                chars = sum(len(text) for _, text in segments)
                blob = None  # packed only once authenticated
            else:
                chars, blob = item.get("chars"), item.get("blob")
                if not isinstance(chars, int) \
                        or isinstance(chars, bool) \
                        or not 0 <= chars <= MAX_INDEX_WORK_CHARS \
                        or not isinstance(blob, str) \
                        or len(blob) > MAX_INDEX_BLOB_CHARS:
                    continue
                if v5:
                    expected = _blob_mac_v5(self._key, work_id, fmt,
                                            chars, blob, in_part)
                else:
                    words = item.get("words")
                    if words is not None and (
                            not isinstance(words, str)
                            or len(words) > MAX_INDEX_BLOB_CHARS):
                        continue
                    expected = _blob_mac(self._key, work_id, fmt,
                                         chars, blob, in_part,
                                         words or "")
            # Compare as bytes: a planted/corrupt non-ASCII mac
            # must be refused like any other bad entry, not raise
            # TypeError out of compare_digest(str, str) and take
            # the whole node opening down with it.
            if not isinstance(mac, str) or not hmac.compare_digest(
                    mac.encode("utf-8", "surrogatepass"),
                    expected.encode("ascii")):
                # Planted, edited, or pre-authentication entry: the
                # cached words are not proven to be the work's.
                continue
            if legacy or v5:
                # Migration, not re-extraction: the words the old
                # format proved are packed (from /4) and
                # re-authenticated under /6, and the next real save
                # writes the new file. A legacy shelf was capped at
                # 20M characters, so it always fits the caps below
                # unless its text will not compress at all -- then
                # the excess simply re-extracts.
                if legacy:
                    blob = _pack_segments(segments)
                mac = _blob_mac(self._key, work_id, fmt, chars,
                                blob, in_part)
                self._dirty = True
            if total + chars > MAX_INDEX_CHARS \
                    or blobs + len(blob) + len(words or "") \
                    > MAX_INDEX_BLOB_CHARS:
                continue
            total += chars
            blobs += len(blob) + len(words or "")
            self.entries[work_id] = (fmt, in_part, chars, blob, mac,
                                     words)

    def holds(self, work_id: str, fmt: str) -> bool:
        """Whether the index holds this work, without decoding it:
        asking must never cost what reading costs."""
        with self._lock:
            entry = self.entries.get(work_id)
            return entry is not None and entry[0] == fmt

    def get(self, work_id: str, fmt: str) -> list[tuple[str, str]] | None:
        found = self.get_report(work_id, fmt)
        return found[0] if found is not None else None

    def get_report(self, work_id: str, fmt: str):
        """``(segments, in_part)`` for a cached work, or None: the
        cut travels with the words, so a cached book never searches
        as whole again. Decoding happens here, once per work per
        memory-cap stay, outside the lock; a blob that does not
        decode to exactly its claim loses its entry and the work
        re-extracts, never a fatal error."""
        with self._lock:
            entry = self.entries.get(work_id)
            if entry is None or entry[0] != fmt:
                return None
            # Real use renews the work: eviction takes the shelf's
            # neglected books, not the ones read every search.
            self.entries[work_id] = self.entries.pop(work_id)
            plain = self._plain.get(work_id)
            if plain is not None:
                self._plain[work_id] = self._plain.pop(work_id)
                return plain, entry[1]
        segments = _unpack_segments(entry[3], entry[2])
        if segments is not None and fmt == "epub":
            # An entry cached before the source wrapper left the
            # shelf search holds the header and license whole.
            # The cached words are still the book's own extracted
            # words, so the boundary is applied on the way out --
            # no format bump, no shelf re-extracted to stop
            # searching a license, and a new entry, stored already
            # trimmed, simply holds no markers to find.
            segments = _without_source_wrapper(segments)
        with self._lock:
            if self.entries.get(work_id) != entry:
                # Discarded, retained away, or replaced while
                # decoding: a work that left must not resurrect
                # its text through a search already in flight.
                return None
            if segments is None:
                del self.entries[work_id]
                self._plain.pop(work_id, None)
                self._words_plain.pop(work_id, None)
                self._dirty = True
                self._generation += 1
                return None
            self._remember_plain(work_id, segments)
        return segments, entry[1]

    def has_word_index(self, work_id: str, fmt: str) -> bool:
        """Whether a persisted word index rides with this work,
        without decoding it: asking must never cost what reading
        costs."""
        with self._lock:
            entry = self.entries.get(work_id)
            return entry is not None and entry[0] == fmt \
                and entry[5] is not None

    def get_word_index(self, work_id: str, fmt: str):
        """The persisted word index for a cached work, or None.
        Decoding happens outside the lock, once per work per
        session; a blob that does not decode to a word index
        inside the declared caps loses only its word blob -- the
        text entry stays and the index is rebuilt from it, never
        a fatal error and never a trusted answer."""
        with self._lock:
            entry = self.entries.get(work_id)
            if entry is None or entry[0] != fmt or entry[5] is None:
                return None
            known = self._words_plain.get(work_id)
            if known is not None:
                return known
        index = _unpack_word_index(entry[5])
        with self._lock:
            if self.entries.get(work_id) != entry:
                return None
            if index is None:
                fmt0, in_part, chars, blob, mac, _w = entry
                self.entries[work_id] = (
                    fmt0, in_part, chars, blob,
                    _blob_mac(self._key, work_id, fmt0, chars, blob,
                              in_part) if self._key else mac, None)
                self._dirty = True
                self._generation += 1
                return None
            self._words_plain[work_id] = index
        return index

    def put_word_index(self, work_id: str, fmt: str,
                       index: dict) -> bool:
        """Persist one work's built word index beside its text,
        under the entry's MAC, evicting least recently used
        entries if the shared blob cap says so. False when the
        work is not cached, or its word blob alone is past the
        disk cap: the session keeps its in-memory index either
        way, the work is simply rebuilt next session."""
        # Only an index inside the builder's declared caps may be
        # persisted: what build_word_index would have refused is
        # refused here too, never written under the shelf's MAC.
        if len(index) > MAX_WORD_INDEX_TOKENS_PER_WORK:
            return False
        surfaces_total = 0
        surface_chars = 0
        for token, (count, surfaces) in index.items():
            if not isinstance(token, str) or not token \
                    or len(token) > MAX_QUERY_CHARS \
                    or not isinstance(count, int) \
                    or isinstance(count, bool) \
                    or not 1 <= count \
                    <= MAX_WORD_INDEX_RAW_WORDS_PER_WORK \
                    or len(surfaces) > MAX_SURFACES_PER_TOKEN:
                return False
            surfaces_total += len(surfaces)
            surface_chars += sum(len(s) for s in surfaces)
            if surfaces_total > MAX_WORD_INDEX_SURFACES_PER_WORK \
                    or surface_chars \
                    > MAX_WORD_INDEX_SURFACE_CHARS_PER_WORK:
                return False
        packed = _pack_word_index(index)
        if len(packed) > MAX_INDEX_BLOB_CHARS:
            return False
        with self._lock:
            entry = self.entries.get(work_id)
            if entry is None or entry[0] != fmt:
                return False
            fmt0, in_part, chars, blob, _mac, _w = entry
            mac = _blob_mac(self._ensure_key(), work_id, fmt0,
                            chars, blob, in_part, packed) \
                if self.path else ""
            self.entries[work_id] = (fmt0, in_part, chars, blob,
                                     mac, packed)
            self._words_plain[work_id] = index
            while self._blob_chars() > MAX_INDEX_BLOB_CHARS:
                oldest = next(iter(self.entries))
                if oldest == work_id:
                    # Its own word blob fits alone (checked above)
                    # but not beside its text: drop the word blob,
                    # never the book's text entry.
                    bare = _blob_mac(self._ensure_key(), work_id,
                                     fmt0, chars, blob, in_part) \
                        if self.path else ""
                    self.entries[work_id] = (fmt0, in_part, chars,
                                             blob, bare, None)
                    self._words_plain.pop(work_id, None)
                    self._dirty = True
                    self._generation += 1
                    return False
                del self.entries[oldest]
                self._plain.pop(oldest, None)
                self._words_plain.pop(oldest, None)
                self.evictions += 1
            self._dirty = True
            self._generation += 1
            return True

    def put(self, work_id: str, fmt: str,
            segments: list[tuple[str, str]],
            in_part: bool = False) -> bool:
        """Cache one work's segments, evicting least recently used
        entries to stay inside the declared caps, and say whether
        the work was cached. A single work past the per-work ceiling
        (or one whose blob alone past the disk cap) is searched but
        not cached, exactly the old giant's fate."""
        if fmt not in READABLE_FORMATS or not is_valid_work_id(work_id):
            return False
        if len(segments) > MAX_SEGMENTS_PER_WORK:
            return False
        chars = sum(len(text) for _, text in segments)
        if chars > MAX_INDEX_WORK_CHARS:
            return False
        segments = list(segments)
        blob = _pack_segments(segments)
        if len(blob) > MAX_INDEX_BLOB_CHARS:
            return False
        mac = _blob_mac(self._ensure_key(), work_id, fmt, chars,
                        blob, bool(in_part)) if self.path else ""
        with self._lock:
            self.entries.pop(work_id, None)
            self._plain.pop(work_id, None)
            self._words_plain.pop(work_id, None)
            self.entries[work_id] = (fmt, bool(in_part), chars,
                                     blob, mac, None)
            while len(self.entries) > MAX_INDEX_WORKS \
                    or self.total_chars > MAX_INDEX_CHARS \
                    or self._blob_chars() > MAX_INDEX_BLOB_CHARS:
                oldest = next(iter(self.entries))
                if oldest == work_id:
                    break
                del self.entries[oldest]
                self._plain.pop(oldest, None)
                self._words_plain.pop(oldest, None)
                self.evictions += 1
            if work_id in self.entries:
                self._remember_plain(work_id, segments)
            self._dirty = True
            self._generation += 1
            return work_id in self.entries

    def discard(self, work_id: str) -> None:
        with self._lock:
            self._plain.pop(work_id, None)
            self._words_plain.pop(work_id, None)
            if self.entries.pop(work_id, None) is not None:
                self._dirty = True
                self._generation += 1

    def retain(self, held_work_ids: set[str]) -> None:
        """Drop entries for works no longer held: extracted text must
        not outlive the copy it was extracted from."""
        with self._lock:
            stale = [w for w in self.entries
                     if w not in held_work_ids]
            for work_id in stale:
                del self.entries[work_id]
                self._plain.pop(work_id, None)
                self._words_plain.pop(work_id, None)
            if stale:
                self._dirty = True
                self._generation += 1

    def save_if_dirty(self) -> None:
        with self._lock:
            if not self.path or not self._dirty:
                return
            entries = dict(self.entries)
            generation = self._generation
        # Disk work on the snapshot, lock released: a search
        # putting entries meanwhile waits for nothing here. Blobs
        # and their MACs are already made, so saving is writing,
        # never re-encoding the shelf.
        self.path.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({
            "format": INDEX_FORMAT,
            "entries": [
                {"work_id": work_id, "format": fmt, "chars": chars,
                 "blob": blob, "in_part": in_part, "mac": mac,
                 "words": words}
                for work_id, (fmt, in_part, chars, blob, mac, words)
                in entries.items()
            ],
        }, ensure_ascii=False)
        # Write-then-replace through an exclusively created
        # temporary file (statefile.py): a crash mid-save loses at
        # most the cache, never truncates it into nonsense a later
        # load would have to guess at, and a symlink planted at a
        # predictable temporary name is never followed.
        write_state_text(self._file(), payload)
        with self._lock:
            if self._generation == generation:
                self._dirty = False
