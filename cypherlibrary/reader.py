"""The reader: browse and read your own shelf in a browser, locally.

Discovery lets shelves find each other; the reader is what a person
actually opens. It serves the node's *local* catalog — search runs on
this machine, over records this node already holds, so reading works
offline and no search server sees what you look for. TXT works open
in place as plain text and MD works rendered through the closed
Markdown subset in ``markdown.py`` (every tag generated here,
every word of the work escaped, no raw HTML, no remote image),
EPUB works open in place as extracted plain text with the
images their chapters embed (see ``epub_text``: chapters in
spine order, markup parsed only to recover its words, image
references, and internal link targets — no scripts or layout, and
a link pointing outside the book is plain text, never
clickable; raster bytes are served only when their magic bytes
match the claimed type, and an SVG only as a sanitized rebuild), and PDF
works open
in place as the text their pages show plus the raster images each
page paints (see ``pdf_text``: page-tree order, ToUnicode-decoded,
JPEG served as-is and raw/Flate samples re-encoded as PNG, the
document outline as a contents list, and link annotations that
jump inside the book listed by target page — no layout, and a
link pointing outside the book is never clickable, its target
never kept — so a scanned PDF reads as its page
images);
anything else downloads as verified bytes for a local reader app.
Fetching from peers happens only through the network connection
the reader explicitly switches on (the Network page, off by
default — see ``network.py``): then the catalog syncs periodically
from several peers, works other shelves hold appear marked
available on the network, and clicking download fetches that one
work verified. With the network off, nothing here fetches from
peers and opening a page dials nobody.

Two trust rules shape this module:

* **Catalog metadata is untrusted.** Anyone can sign a record with a
  title full of markup, so every field is HTML-escaped, downloads are
  always attachments with ``nosniff`` (a work claiming to be a PDF but
  containing HTML must not execute in the reader's origin), and the
  pages carry a restrictive Content-Security-Policy with no scripts.
* **The reader is for this machine.** It binds loopback by default and,
  when bound to loopback, refuses requests whose ``Host`` header is
  not a loopback name — otherwise any website the operator visits
  could resolve its own hostname to 127.0.0.1 (DNS rebinding) and read
  the shelf. Binding beyond loopback is the operator's explicit
  choice and publishes every held work to whoever can reach the port;
  the CLI warns when asked to do that. Serving peers is ``serve``;
  this is for reading.
"""

from __future__ import annotations

import html
import re
import sys
import secrets
import shlex
import time
import threading
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlencode, urlparse

from . import __version__
from .catalog import (ARTICLE_KINDS, MAX_COLLECTION_DESCRIPTION,
                      MAX_COLLECTION_NAME, MAX_TAG_LENGTH, MAX_TAGS,
                      MAX_TEXT_FIELD, MAX_YEAR, MIN_YEAR,
                      CatalogRecord, Collection,
                      is_valid_collection_id, parse_typed_year,
                      year_words)
from .channel import (DEFAULT_CHANNEL_URL, ChannelError,
                      check_channel, download_book,
                      new_books)
from .display import (
    ALIGNMENTS,
    LINE_SPACINGS,
    PARAGRAPH_SPACINGS,
    READING_WIDTHS,
    TEXT_SIZES,
    THEMES,
    TYPEFACES,
    DisplaySettings,
)
from .drafts import (DRAFT_FIELDS, MAX_DRAFTS, DraftConflict,
                     DraftState, DraftUnknown)
from .i18n import (display_format, display_language, display_size,
                   display_tag, display_tags, format_date,
                   format_number,
                   format_template, known_edition, known_license,
                   known_provenance, normalize_language,
                   translate)
from .markdown import MAX_MARKDOWN_CHARS, render_markdown
from .httpserver import (
    HANDLER_TIMEOUT_SECONDS,
    BoundedThreadingHTTPServer,
    CleanFailure,
    display_url,
)
# The EPUB/PDF text extractors are large (CSS normalization tables);
# importing them at module load made every launch -- even --version
# and the reader home page -- compile them first. They load on
# first actual book rendering instead.
_TEXT_EXTRACTORS_LOADED = False


def _load_text_extractors() -> None:
    global _TEXT_EXTRACTORS_LOADED
    if _TEXT_EXTRACTORS_LOADED:
        return
    from . import epub_text as _epub
    from . import pdf_text as _pdf
    for _name in ('EpubDetails', 'EpubEmphasis', 'EpubFigure', 'EpubLink', 'EpubParagraph', 'EpubRuby', 'EpubTextError', '_link_segments', 'extract_epub_image', 'extract_epub_text', 'normalize_decoration_color', 'normalize_emphasis_color', 'normalize_emphasis_position', 'normalize_emphasis_style', 'normalize_font_variant_alternates', 'normalize_font_variant_ligatures', 'normalize_font_variant_numeric', 'normalize_font_variant_east_asian', 'normalize_font_variant_position', 'normalize_font_kerning', 'normalize_box_decoration_break', 'normalize_hyphenate_character', 'normalize_initial_letter', 'normalize_text_box_trim', 'normalize_text_box_edge', 'normalize_margin_trim', 'normalize_initial_letter_align', 'normalize_font_palette', 'normalize_overflow_anchor', 'normalize_hyphenate_limit_chars', 'normalize_hyphenate_limit_lines', 'normalize_hyphenate_limit_zone', 'normalize_font_optical_sizing', 'normalize_font_variant_emoji', 'normalize_font_synthesis', 'normalize_hanging_punctuation', 'normalize_language_tag', 'normalize_line_break', 'normalize_ruby_align', 'normalize_ruby_merge', 'normalize_ruby_overhang', 'normalize_ruby_position', 'normalize_caption_side', 'normalize_empty_cells', 'normalize_border_collapse', 'normalize_border_spacing', 'normalize_border_radius', 'normalize_box_shadow', 'normalize_text_shadow', 'normalize_filter', 'normalize_transform', 'normalize_mix_blend_mode', 'normalize_background_blend_mode', 'normalize_isolation', 'normalize_overflow', 'normalize_scroll_behavior', 'normalize_overscroll_behavior', 'normalize_scroll_snap_type', 'normalize_scroll_snap_align', 'normalize_scroll_snap_stop', 'normalize_scroll_margin', 'normalize_scroll_padding', 'normalize_scrollbar_width', 'normalize_scrollbar_color', 'normalize_scrollbar_gutter', 'normalize_cursor', 'normalize_user_select', 'normalize_touch_action', 'normalize_font_feature_settings', 'normalize_font_variation_settings', 'normalize_font_language_override', 'normalize_outline', 'normalize_outline_offset', 'normalize_list_style_position', 'normalize_table_layout', 'normalize_text_overflow', 'normalize_font_size_adjust', 'normalize_text_spacing_trim', 'normalize_text_autospace', 'normalize_unicode_bidi', 'normalize_image_rendering', 'normalize_object_fit', 'normalize_object_position', 'normalize_aspect_ratio', 'normalize_image_orientation', 'normalize_box_sizing', 'normalize_text_size_adjust', 'normalize_quotes', 'normalize_forced_color_adjust', 'normalize_print_color_adjust', 'normalize_accent_color', 'normalize_color_scheme', 'normalize_caret_color', 'normalize_max_width', 'normalize_min_width', 'normalize_width', 'normalize_max_height', 'normalize_min_height', 'normalize_height', 'normalize_margin_top', 'normalize_margin_bottom', 'normalize_padding_top', 'normalize_padding_bottom', 'normalize_direction', 'normalize_tab_size', 'normalize_text_color', 'normalize_text_justify', 'normalize_text_rendering', 'normalize_text_wrap', 'normalize_underline_offset', 'normalize_underline_position'):
        globals()[_name] = getattr(_epub, _name)
    for _name in ('PdfTextError', 'extract_pdf_image', 'extract_pdf_text'):
        globals()[_name] = getattr(_pdf, _name)
    _TEXT_EXTRACTORS_LOADED = True
from .identity import (Identity, load_identity_file,
                       load_or_create_identity_file, pseudonym_for)
from .formatcheck import (
    ClaimedFormatError,
    NonBookConfirmationNeeded,
    check_claimed_format,
    decode_plain_text,
    decode_plain_text_report,
    declared_non_book_kind,
    non_book_kind,
)
from .fulltext import (
    MAX_TOTAL_TEXT_CHARS, occurrences_in_text, parse_full_text_query,
    passage_word_spans,
)
from .network import NetworkError, NetworkService
from .node import Node
from .notes import MAX_NOTE_TEXT
from .peers import literal_ip_for_host
from .reading import (MAX_NOTE_LENGTH, MAX_PARTS, STATUSES,
                      ReadingState)
from .rendercache import context_digest
from .starter import (STARTER_COLLECTION_NAME,
                       STARTER_DESCRIPTION,
                       interrupted_stocking,
                       is_bundled_starter_work,
                       restore_starter_work, seed_starter,
                       starter_stocking_needed,
                       starter_work_id_for_title)
from .search import (SearchFilters, _tokens,
                     license_filter_phrases, suggest_query)
from .showcase import (PORTRAIT_CREDIT, SHOWCASE_AUTHOR,
                       SHOWCASE_TITLE, SHOWCASE_YEAR,
                       portrait_bytes)
from .work import IntegrityError, is_hex, is_valid_work_id, work_id_for

MAX_QUERY_LENGTH = 500
MAX_RESULTS = 100
# A stocking step the reader already consented to, waiting for the
# waiting page's refresh to claim it: long enough for a slow disk
# or a person reading the page, short enough that a forgotten step
# does not linger, and few enough that clicks cannot pin memory.
STOCKING_STEP_SECONDS = 600
MAX_STOCKING_STEPS = 8
# How often the stocking state page asks again, and how long a
# finished stocking's landing waits to be claimed: a count a
# person can watch move without hammering a slow disk, and long
# enough to come back from the rest of LIV to the book or shelf
# the click was always headed to.
# Fifteen, not two: with no script, updating the count means
# reloading the whole document, and every reload starts a
# screen reader over and drops keyboard focus (hidden clients,
# 2026-12-18). Fifteen seconds lets a person read the page and
# reach a link; the page itself offers updating now by hand and
# stopping the automatic reloading altogether, which is the
# real fix a meta refresh allows. The count can therefore be up
# to fifteen seconds old on the automatic page -- said on the
# page, never dressed as live.
STOCKING_REFRESH_SECONDS = 15
STOCKING_RESULT_SECONDS = 600
# A file that is not a known book format, waiting for its separate
# confirmation: kept whole in memory on this machine, under a
# strong random name, so confirming never means picking the file
# again or retyping the form. Bounded the stocking steps' way --
# few, expiring, claimed once -- and only a token-guarded form on
# this machine can put one here.
PENDING_UPLOAD_SECONDS = 600
MAX_PENDING_UPLOADS = 4
MAX_FORM_BYTES = 8192
# A signed note is up to MAX_NOTE_TEXT characters; URL-encoding
# can triple non-ASCII bytes, so its form cap is larger.
MAX_NOTE_FORM_BYTES = 64 * 1024
# A collection form: a name, a description, and up to
# MAX_COLLECTION_CHOICES ticked work IDs (about 75 bytes each
# URL-encoded). Past that many works the checklist stops being a
# page a person can use anyway; works beyond it join or leave one
# at a time from their own work page, and an edit that cannot
# show the whole list never guesses at the part it cannot show.
MAX_COLLECTION_CHOICES = 500
MAX_COLLECTION_FORM_BYTES = 256 * 1024
# One uploaded book, whole, in memory: generous for a book
# (the largest starter classic is 16 MiB), bounded so a hostile
# or accidental giant file cannot pin the reader. Bigger works
# still enter through the CLI ``add`` on this machine.
MAX_UPLOAD_BYTES = 128 * 1024 * 1024
MAX_UPLOAD_FORM_BYTES = MAX_UPLOAD_BYTES + 1024 * 1024
# One batch in the window: a person's folder of books in one pass,
# bounded by count as well as by the same whole-form byte cap as a
# single upload, so fifty ordinary EPUBs fit and a hostile or
# accidental thousand-file pick is refused before anything signs.
MAX_BATCH_FILES = 50
# The Add forms' one-line fields: the page says maxlength, and the
# typed batch author is held to the same number on the way in, so a
# crafted or pasted 600-character author is refused at the form
# instead of signed onto fifty records.  What a file declares about
# itself keeps the catalog's wider limit -- a real list of authors
# can be long, and it was not typed into this field.
MAX_ADD_FIELD_CHARS = 500
# A text written in the reader: a whole novel fits, a runaway
# paste does not pin the shelf. URL-encoding can triple
# non-ASCII bytes, so the form cap is larger than the text cap;
# a text merely over the character cap still parses, so the
# writer gets their draft back with the friendly refusal.
MAX_WRITE_TEXT_CHARS = 1_000_000
MAX_WRITE_FORM_BYTES = 4 * 1024 * 1024
WRITE_LICENSES = (
    "CC BY 4.0",
    "CC BY-SA 4.0",
    "CC0 1.0 (public domain dedication)",
    "All rights reserved",
)
# What a person reads before signing one of the values above. The
# signed values never move -- records old and new, and the search
# that knows their codes, keep speaking them -- but nobody should
# sign a rights claim in a language, or a code, they cannot read:
# each label keeps the recognisable code and says the practical
# effect in plain words, translated like the rest of the chrome.
WRITE_LICENSE_LABELS = {
    "CC BY 4.0":
        "CC BY 4.0 — others may copy, share, and adapt it, "
        "even commercially, crediting you",
    "CC BY-SA 4.0":
        "CC BY-SA 4.0 — others may copy, share, and adapt it, "
        "crediting you; adaptations must keep this same license",
    "CC0 1.0 (public domain dedication)":
        "CC0 1.0 (public domain) — you give up your rights as "
        "far as the law allows: anyone may copy and adapt it "
        "without asking permission or crediting you",
    "All rights reserved":
        "All rights reserved — you give no permission to copy "
        "or adapt it; whoever wants to use it must ask you",
}
# In-place reading is for comfort, not bulk transfer: one page
# carries at most this many characters of the book. A longer book
# is read whole, part by part, under the same per-page cap -- the
# cap bounds a page, never the book, so no ending is cut off and
# the download is a choice, not the only way to finish reading.
MAX_READ_CHARS = 1_000_000
# An article this short is read in one sitting: its progress form
# folds away at the end of the reading instead of standing between
# the last line and reacting to it. The bookmark is still there,
# one click open; a longer article keeps its progress open.
SHORT_ARTICLE_BYTES = 32_768
# A long text article on its record page shows its beginning,
# said as a beginning, with the whole reading one link away:
# enough to know what you published or found, never a whole
# long work poured over the metadata, progress, and comments.
RECORD_ARTICLE_EXCERPT_CHARS = 3_000
# The whole showing one book may render before it is split into
# parts: comfortably past the extractors' own text caps (headings
# and notes ride along), still a hard bound on one rendering. A
# book past an extractor's cap keeps its honest "shown in part"
# note at the end of its last part.
MAX_SHOWING_CHARS = 16_000_000

_TAG_MARKUP = re.compile(r"<[^>]+>")
_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr",
                        "img", "input", "link", "meta", "source",
                        "track", "wbr"})


def _visible_chars(markup: str) -> int:
    """Characters a reader sees in this reader's own markup. Every
    word in it was escaped before it arrived, so a raw ``<`` is
    always a tag this reader wrote, never the book's."""
    return len(_TAG_MARKUP.sub("", markup))


def _top_elements(markup: str) -> list[str]:
    """The markup's top-level elements and text runs, in order,
    each element whole. Only this reader's generated markup is
    ever split here: escaped words, balanced tags, void tags
    known by name."""
    pieces: list[str] = []
    depth = 0
    start = 0
    for match in _TAG_MARKUP.finditer(markup):
        tag = match.group()
        name = re.match(r"</?([a-zA-Z][\w-]*)", tag)
        if name is None:
            continue
        if depth == 0 and match.start() > start:
            pieces.append(markup[start:match.start()])
            start = match.start()
        if tag.startswith("</"):
            depth = max(0, depth - 1)
        elif name.group(1).lower() not in _VOID_TAGS \
                and not tag.endswith("/>"):
            depth += 1
        if depth == 0:
            pieces.append(markup[start:match.end()])
            start = match.end()
    if start < len(markup):
        pieces.append(markup[start:])
    return [piece for piece in pieces if piece]


def _split_text(text: str, cap: int) -> list[str]:
    """Plain (or escaped) text in pieces of at most ``cap``
    characters, cut at a paragraph, line, or word boundary when
    one is near, hard only for a single run longer than a page.
    A hard cut never lands inside an escaped entity."""
    if len(text) <= cap:
        return [text] if text else []
    pieces = []
    while len(text) > cap:
        window = text[:cap]
        cut = 0
        for boundary in ("\n\n", "\n", " "):
            found = window.rfind(boundary)
            if found > cap // 2:
                cut = found + len(boundary)
                break
        if not cut:
            cut = cap
            amp = text.rfind("&", 0, cut)
            if amp > cut - 12 and ";" not in text[amp:cut]:
                cut = amp or cap
        pieces.append(text[:cut])
        text = text[cut:]
    if text:
        pieces.append(text)
    return pieces


def _expand_element(element: str, cap: int) -> list[str]:
    """One oversized element as pieces a page can carry: its
    children grouped under the same wrapper (a long table stays
    tables, a long chapter section stays sections; only the
    first piece keeps the element's ``id``, so an anchor names
    one place), or its words split when it holds only words."""
    outer = re.match(
        r"^<([a-zA-Z][\w-]*)((?:\s[^>]*)?)>(.*)</\1>$",
        element, re.DOTALL)
    if outer is None:
        if element.startswith("<"):
            return [element]  # a void tag: one image, however captioned
        return _split_text(element, cap)
    name, attrs, inner = outer.groups()
    children = _top_elements(inner)
    head = ""
    if name == "table" and children \
            and children[0].startswith("<thead"):
        # The header rides every piece: a table's later parts
        # must not read as headless columns, nor its first part
        # as a header alone.
        head, children = children[0], children[1:]
    groups = _group_parts(children, cap)
    if len(groups) <= 1:
        return [element]
    plain_attrs = re.sub(r'\s id="[^"]*"', "", attrs)
    pieces = []
    counted = 0
    for number, group in enumerate(groups):
        piece_attrs = attrs if number == 0 else plain_attrs
        if name == "ol" and number:
            # Numbering is content: the seventh footnote must not
            # read as the first because a part boundary fell here.
            stated = re.search(r'\sstart="(\d+)"', attrs)
            first = int(stated.group(1)) if stated else 1
            piece_attrs = re.sub(
                r'\sstart="\d+"', "", piece_attrs) \
                + f' start="{first + counted}"'
        if name == "ol":
            counted += sum(1 for child in _top_elements(group)
                           if child.startswith("<li"))
        pieces.append(f"<{name}{piece_attrs}>{head}{group}</{name}>")
    return pieces


def _group_parts(elements: list[str], cap: int) -> list[str]:
    """Elements grouped in order into parts of at most ``cap``
    visible characters; an element past the cap on its own is
    expanded first, so no part is a giant page in disguise."""
    parts: list[str] = []
    current: list[str] = []
    used = 0
    for element in elements:
        pieces = ([element] if _visible_chars(element) <= cap
                  else _expand_element(element, cap))
        for piece in pieces:
            size = _visible_chars(piece)
            if current and used + size > cap:
                parts.append("".join(current))
                current, used = [], 0
            current.append(piece)
            used += size
    if current:
        parts.append("".join(current))
    return parts


def _split_showing(markup: str, cap: int) -> list[str]:
    """A whole rendered showing as reading parts. A book that
    fits one page is that page, byte for byte as before."""
    if _visible_chars(markup) <= cap:
        return [markup]
    return _group_parts(_top_elements(markup), cap) or [markup]


def _anchor_parts(parts: list[str]) -> dict[str, int]:
    """Which part (1-based) carries each generated anchor, so an
    index entry, a book's own link, or a saved place can lead to
    the part that really holds it."""
    found: dict[str, int] = {}
    for number, part in enumerate(parts, 1):
        for anchor in re.findall(r' id="([^"]+)"', part):
            found.setdefault(anchor, number)
    return found


def _fold_for_find(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(ch)).lower()


def _part_with_text(parts: list[str], query: str,
                    plain: bool = False) -> int | None:
    """The first part carrying the searched words, accent- and
    case-insensitively, longest word first -- the most specific
    word the reader typed. ``None`` when no part carries any, so
    the caller opens the book normally instead of guessing. The
    query is only ever searched for, never reflected."""
    tokens = sorted(set(re.findall(r"\w+", query)),
                    key=len, reverse=True)
    if not tokens:
        return None
    folded = [_fold_for_find(
        part if plain else html.unescape(_TAG_MARKUP.sub(" ", part)))
        for part in parts]
    for token in tokens:
        wanted = _fold_for_find(token)
        for number, text in enumerate(folded, 1):
            if wanted and wanted in text:
                return number
    return None

# Highlighting a searched passage in the reading page. The showing
# is this reader's own markup over escaped book words, so a passage
# found in the plain text can be marked by inserting <mark> around
# the text runs it covers -- never inside a tag, never unescaping
# anything, no script, the CSP untouched. LIV's own words are
# chrome, not the book, and none of them is searchable or
# counted: the folded index, the source-rights fold, the "how this reading
# was made" note (hidden clients measured "cópia verificada"
# occurring once in a novel that never wrote it, and half of
# the "leitura" count coming from the note, beside a promise
# that only the book was searched), the meta paragraphs a
# showing carries (a skipped chapter or page, the cut note, a
# PDF page's links, a scanned PDF's note -- a book block never
# renders as ``p.meta``), the contents list LIV builds when
# there is no folded index, a PDF's generated page headings,
# the footnotes heading over a Markdown work's own notes, and
# the notice standing in for a file that did not open. What the
# edition printed stays book text, its own index included:
# every pattern here matches markup only this reader generates
# (book words are escaped, and a book heading or paragraph
# never carries these classes or the ``page-`` anchor), never a
# word a book might contain. A showing kept in the render cache
# carries the same markup, so it is corrected here too, except
# a contents list rendered before it was classed.
_CHROME_FOLD_OPEN = re.compile(
    r'<details class="(?:book-index|source-rights|reading-note)">')
_DETAILS_TAG = re.compile(r"</?details\b[^>]*>")
_CHROME_BLOCK = re.compile(
    r'<p class="meta">.*?</p>'
    r'|<h2 class="reading-contents">.*?</h2>'
    r'|<ol class="reading-contents"(?:\s[^>]*)?>.*?</ol>'
    r'|<h2 id="page-[0-9]+">.*?</h2>'
    r'|<section class="md-footnotes"><hr><h2>[^<]*</h2>'
    r'|<div class="reading-chrome">.*?</div>',
    re.DOTALL)


def _chrome_spans(markup: str) -> list[tuple[int, int]]:
    """Where LIV's own words stand in one showing, merged and in
    order. A chrome fold is walked to its own close, so a
    collapsible section the edition printed inside the source's
    license cannot end the exclusion early and hand the rest of
    the license back to the search. Each block pattern closes at
    the first close of its own kind, which is how this reader
    writes them: a meta paragraph holds links at most, and the
    contents list is flat."""
    spans = []
    cursor = 0
    while (opened := _CHROME_FOLD_OPEN.search(markup, cursor)):
        depth = 0
        end = len(markup)
        for tag in _DETAILS_TAG.finditer(markup, opened.start()):
            depth += -1 if tag.group().startswith("</") else 1
            if depth == 0:
                end = tag.end()
                break
        spans.append((opened.start(), end))
        cursor = end
    spans.extend((m.start(), m.end())
                 for m in _CHROME_BLOCK.finditer(markup))
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


_ENTITY = re.compile(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);")
MAX_HIGHLIGHTED_PASSAGES = 100
# The occurrence list reaches the whole book, a page at a time;
# the highlight stays a window of MAX_HIGHLIGHTED_PASSAGES around
# the occurrence asked for, so a common word never turns one
# reading page into ten thousand marks. The list itself is
# bounded too, and says so when the bound bites: a hostile or
# enormous book repeating one word past this is told to add a
# rarer word, never silently cut and never scanned without end.
OCCURRENCES_PER_LIST_PAGE = 50
MAX_BOOK_OCCURRENCES = 50_000


def _numbered_passages(spans):
    """(number, painted spans) per passage. A plain (start, end)
    keeps its place in the sequence; the book search passes
    (book-wide number, [word spans]) so occurrence 201 is
    #trecho-201 in whichever part and window it is shown, and
    loose words paint the words, not the stretch between them."""
    for place, entry in enumerate(spans, 1):
        if isinstance(entry[1], list):
            yield entry[0], entry[1]
        else:
            yield place, [entry]


def _plain_with_map(markup: str):
    """(plain, chunks) for generated markup: the words a reader
    sees, one space where a tag stood, and for each text run
    (plain start, plain end, markup start, markup end, exact) --
    exact when the run maps character for character, which every
    run without an entity does. An entity is its own chunk, so a
    passage covering "&amp;" marks the whole entity and a search
    for "amp" finds no word that is not there."""
    chrome = _chrome_spans(markup)
    chrome_at = 0

    def in_chrome(place: int) -> bool:
        # Runs arrive in order, so one pointer answers every
        # run: a PDF of thousands of pages carries a generated
        # heading and a links note per page, and asking every
        # span about every run would be the search's real cost.
        nonlocal chrome_at
        while (chrome_at < len(chrome)
               and chrome[chrome_at][1] <= place):
            chrome_at += 1
        return (chrome_at < len(chrome)
                and chrome[chrome_at][0] <= place)
    plain: list[str] = []
    chunks: list[tuple[int, int, int, int, bool]] = []
    size = 0

    def add(text: str, start: int, end: int, exact: bool) -> None:
        nonlocal size
        if text:
            chunks.append((size, size + len(text), start, end, exact))
            plain.append(text)
            size += len(text)

    def space() -> None:
        nonlocal size
        plain.append(" ")
        size += 1

    position = 0
    for tag in _TAG_MARKUP.finditer(markup):
        run = (position, tag.start())
        position = tag.end()
        if in_chrome(run[0]):
            space()
            continue
        cursor = run[0]
        for entity in _ENTITY.finditer(markup, run[0], run[1]):
            add(markup[cursor:entity.start()], cursor, entity.start(),
                True)
            add(html.unescape(entity.group()), entity.start(),
                entity.end(), False)
            cursor = entity.end()
        add(markup[cursor:run[1]], cursor, run[1], True)
        space()
    if position < len(markup) and not in_chrome(position):
        add(html.unescape(markup[position:]), position, len(markup),
            "&" not in markup[position:])
    return "".join(plain), chunks


def _mark_html(markup: str, chunks, spans) -> str:
    """The markup with each passage wrapped in <mark>, the first
    text run of passage N carrying id="trecho-N" so a plain
    fragment lands on it, exactly as #continuar lands on a saved
    chapter. A passage crossing inline tags marks each run it
    covers; tags themselves are never touched."""
    inserts: list[tuple[int, int, str]] = []  # (place, order, tag)
    for number, painted in _numbered_passages(spans):
        anchored = False
        for start, end in painted:
            for p_start, p_end, h_start, h_end, exact in chunks:
                if p_end <= start or p_start >= end:
                    continue
                if exact:
                    low = h_start + max(0, start - p_start)
                    high = h_start + min(p_end, end) - p_start
                else:
                    low, high = h_start, h_end
                if low >= high:
                    continue
                anchor = "" if anchored else f' id="trecho-{number}"'
                anchored = True
                inserts.append((low, 1, f'<mark class="trecho"{anchor}>'))
                inserts.append((high, 0, "</mark>"))
    pieces = []
    position = 0
    for place, _order, tag in sorted(inserts, key=lambda i: (i[0], i[1])):
        pieces.append(markup[position:place])
        pieces.append(tag)
        position = place
    pieces.append(markup[position:])
    return "".join(pieces)


def _mark_plain(text: str, spans) -> str:
    """Plain book text, escaped as always, passages in <mark>."""
    pieces = []
    position = 0
    for number, painted in _numbered_passages(spans):
        anchored = False
        for start, end in painted:
            if start < position:
                continue  # a word the passage before already painted
            pieces.append(_esc(text[position:start]))
            anchor = "" if anchored else f' id="trecho-{number}"'
            anchored = True
            pieces.append(f'<mark class="trecho"{anchor}>')
            pieces.append(_esc(text[start:end]))
            pieces.append("</mark>")
            position = end
    pieces.append(_esc(text[position:]))
    return "".join(pieces)


def _chapter_marks(markup: str, chunks, labels) -> list:
    """(plain place, chapter) for the chapters one part opens,
    so an occurrence can be named by its chapter instead of a
    blind number. An EPUB's indexed anchors carry the display
    labels the index itself shows; a showing without an index
    falls back to its own headings. Book words only -- the
    caller escapes them like any other book text."""
    if not chunks:
        return []
    wanted = []
    if labels:
        wanted = [(match.start(), labels[match.group(1)])
                  for match in re.finditer(
                      r' id="(titulo-[0-9]+)"', markup)
                  if match.group(1) in labels]
    if not wanted:
        for match in re.finditer(
                r"<h[2-4][^>]*>(.*?)</h[2-4]>", markup, re.DOTALL):
            label = " ".join(html.unescape(
                _TAG_MARKUP.sub(" ", match.group(1))).split())
            if 0 < len(label) <= 160:
                wanted.append((match.start(), label))
    marks = []
    at = 0
    for place, label in wanted:
        while at < len(chunks) and chunks[at][2] < place:
            at += 1
        marks.append((chunks[at][0] if at < len(chunks)
                      else chunks[-1][1], label))
    return marks


def _occurrence_snippet(text: str, start: int, end: int) -> str:
    """One occurrence in the book's own words, short enough to
    choose by: a little of what came before, the passage (its
    two ends, when loose words stand far apart), and a little
    of what follows, on one line. Plain text; the caller
    escapes it."""
    def clean(piece):
        return " ".join(piece.split())

    before = clean(text[max(0, start - 60):start])
    after = clean(text[end:end + 60])
    if end - start > 180:
        middle = (clean(text[start:start + 90]) + " … "
                  + clean(text[end - 90:end]))
    else:
        middle = clean(text[start:end])
    return (("…" + before + " ") if before else "") + middle \
        + ((" " + after + "…") if after else "")


_READABLE_FORMATS = {"txt", "md", "epub", "pdf"}
# One vocabulary for what a work is, wherever a person says it:
# writing a text and adding a file offer the same kinds in the
# same words, because the signed record carries the same field.
_KIND_CHOICES = (
    ("", "A book or other work"),
    ("opinion", "Opinion article"),
    ("legal", "Legal article"),
    ("academic", "Academic article"))
# Places inside a reading page a link may ask for by name. A
# fragment never reaches the server, so a continue-reading link
# also carries its destination in the query; only these names are
# ever turned back into a fragment, and no query text is reflected
# into a page or a redirect.
_READ_DESTINATIONS = {"continuar": "#continuar"}
_CONTENT_TYPES = {
    "pdf": "application/pdf",
    "epub": "application/epub+zip",
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
}
_PAGE_CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
)

_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="10" fill="#0d5c46"/>'
    '<path d="M18 12h26a4 4 0 0 1 4 4v36H22a4 4 0 0 1-4-4z" '
    'fill="#fdfcf8"/>'
    '<rect x="18" y="12" width="7" height="40" fill="#c9a227"/>'
    '<rect x="31" y="22" width="11" height="3" fill="#0d5c46"/>'
    '<rect x="31" y="29" width="11" height="3" fill="#0d5c46"/>'
    '<rect x="31" y="36" width="8" height="3" fill="#0d5c46"/>'
    "</svg>"
).encode("utf-8")

# The reader's chrome colours are CSS variables on ``body``: the
# light palette is the default, ``theme-dark`` swaps in the dark
# palette whatever the system says, ``theme-light`` keeps the
# light one, and ``theme-system`` swaps only under a dark system
# (the media query below). The dark variable values therefore
# appear twice — once per selector that can select them — while
# every rule that uses them appears once. ``color-scheme`` follows
# the chosen theme so form controls and scrollbars match; the
# forced-colours and print blocks come last and win over any theme.
#
# The reader's display choices win over a book's own running-text
# presentation. Extraction states a block's alignment, leading,
# and margins as inline styles (fixed allowlisted declarations,
# never book CSS text), and an inline style beats an ordinary
# stylesheet rule -- so a classic whose edition justifies every
# paragraph and insets it on both sides used to ignore the
# alignment, spacing, and reading width the reader chose. The
# ``!important`` rules below are scoped to exactly what the
# display page controls and match on those fixed declarations:
# a running alignment (justified, left, start) follows the
# reader, and a running paragraph takes the reader's paragraph
# gap, leading, and column (no side inset or stated measure of
# its own). What a book sets apart is not running text and stays
# the book's: centred or right/end-aligned passages, verse and
# other preserved line breaks (``white-space:pre...``), a fresh
# page's gap, a quotation's inset, headings' leading, emphasis,
# and stated colours. ``start`` under a left choice is kept: it
# is already ragged, and it is the correct side for a
# right-to-left passage. Preformatted text is never justified.
# One refinement, found by the hidden clients: ``pre-line`` is
# not verse -- extraction gives verse ``pre-wrap`` and gives
# ``pre-line`` only to a block whose author broke lines with
# ``<br>``, which in the bundled classics is the whole running
# body, inset 2em on both sides. Exempting it left a 360px
# phone a roughly 198px text column at the extra-large size.
# So a ``pre-line`` paragraph that is not centred or set to the
# right/end also loses its side inset and stated measure; its
# line breaks, gap, and leading stay the book's, and verse
# (``pre-wrap``) keeps everything.
# The inline declarations stay in the page, so the book's stated
# presentation is still there to inspect; only the cascade
# changes, which is why the same cached book HTML serves every
# appearance.
#
# The book's size is relative to the chosen text size, never the
# root: ``article`` is in ``em`` of the body (its plain text and
# headings in ``em`` of it), and the sans-serif choice names the
# article too. In ``rem`` with its own face, the book stayed one
# size in Georgia at every setting while the display sample --
# now a real article itself -- promised otherwise. A test
# resolves the served cascade, so the promise is checked as
# computed sizes, not as strings.
#
# A button is not a field. The dark field rules below named
# ``button`` beside ``input``, and ``body.theme-dark button``
# outranks ``button{background:var(--btn-bg)}`` -- so every real
# button took the near-black field ground while keeping the
# near-black ink meant for gold, 1.07:1, in the dark theme and in
# the default system theme on a dark machine. Links dressed as
# buttons escaped, which is how a glance missed it. The test
# resolves the cascade and measures the contrast it computes.
_STYLE = """
body{--ink:#0c1a14;--paper:#f7f9f8;--link:#0d5c46;--rule:#dbe5df;
--badge:#0d5c46;--muted:#4c5f55;--border:#c8d6ce;--quote-ink:#24382e;
--wash:#eef4f1;--mark-bg:#ffe9a8;--mark-ink:currentColor;
--caption:#42564a;--gold:#b08a2e;--shelf:#ffffff;--field:#ffffff;
--btn-bg:#0d5c46;--btn-ink:#ffffff;--mast:#06231a;--mast-ink:#ffffff;
--mast-muted:#a9c4b6;color-scheme:light;
font-family:ui-sans-serif,system-ui,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
max-width:46rem;margin:0 auto;padding:0 1.1rem 2.5rem;
line-height:1.6;color:var(--ink);background:var(--paper);
overflow-wrap:break-word}
body.theme-light{color-scheme:light}
body.theme-dark{--ink:#eef5f0;--paper:#050f0b;--link:#e6cd8f;
--rule:#27513c;--badge:#b8c9b4;--muted:#b8c9b4;--border:#27513c;
--quote-ink:#d7e4d2;--wash:#123528;--mark-bg:#6b5518;
--mark-ink:#ffffff;--caption:#b8c9b4;--gold:#c9a959;--shelf:#0a1a12;
--field:#0c2117;--btn-bg:#c9a959;--btn-ink:#081a12;--mast:#030a07;
--mast-ink:#ffffff;--mast-muted:#b8c9b4;color-scheme:dark}
body.theme-dark input,body.theme-dark select,
body.theme-dark textarea{background:#0c2117;border:1px solid #27513c}
a{color:var(--link)}
.masthead{background:var(--mast);color:var(--mast-ink);
margin:0 -1.1rem 2rem;padding:1.6rem 1.1rem 1.1rem;
border-bottom:3px solid var(--gold);text-align:center}
.brand{font-size:2.1rem;letter-spacing:.02em;margin:0;line-height:1.1}
.brand a{color:var(--mast-ink);text-decoration:none}
.brand .liv{color:var(--gold);letter-spacing:.24em}
.tagline{color:var(--mast-muted);font-style:italic;
margin:.35rem 0 1.1rem;font-size:1.02rem}
nav{display:flex;flex-wrap:wrap;gap:.35rem;justify-content:center}
nav a{text-decoration:none;font-size:.92rem;letter-spacing:.02em;
color:var(--mast-ink);border:1px solid var(--gold);
border-radius:999px;padding:.55rem .95rem}
nav a:hover{background:var(--gold);color:var(--mast)}
h1{font-size:2.15rem;line-height:1.15;margin:.2rem 0 .8rem;
letter-spacing:.01em}
h2{font-size:1.35rem;letter-spacing:.01em;color:var(--link);
border-bottom:2px solid var(--gold);padding-bottom:.3rem;
margin-top:2.1rem}
h3{font-size:1.12rem;color:var(--link);margin-top:1.6rem}
footer{margin-top:3.2rem;padding-top:.9rem;text-align:center;
color:var(--muted);font-style:italic;font-size:.92rem;
border-top:1px solid var(--rule)}
body.font-sans .brand,body.font-sans h1,body.font-sans h2{
font-family:ui-sans-serif,system-ui,sans-serif}
body.text-small{font-size:.9rem}
body.text-large{font-size:1.15rem}
body.text-extra-large{font-size:1.35rem}
body.font-sans,body.font-sans pre,body.font-sans article{
font-family:ui-sans-serif,system-ui,sans-serif}
body.spacing-compact{line-height:1.35}
body.spacing-relaxed{line-height:1.85}
body.width-narrow{max-width:36rem}
body.width-wide{max-width:60rem}
body.align-left article,body.align-left .sample{text-align:left}
body.align-justified article,body.align-justified .sample{
text-align:justify}
body.align-justified article pre{text-align:left}
body.para-compact article p,body.para-compact .sample{
margin-top:.35em;margin-bottom:.35em}
body.para-default article p,body.para-default .sample{
margin-top:1em;margin-bottom:1em}
body.para-relaxed article p,body.para-relaxed .sample{
margin-top:1.7em;margin-bottom:1.7em}
body.para-compact{--para-gap:.35em}
body.para-default{--para-gap:1em}
body.para-relaxed{--para-gap:1.7em}
body.align-left article :is(p,li,dt,dd,blockquote,pre,
h2,h3,h4,h5,h6)[style*="text-align:justify"]{
text-align:left!important}
body.align-left article :is(p,li,dt,dd,blockquote,
h2,h3,h4,h5,h6)[style*="text-align-last:justify"]{
text-align-last:auto!important}
body.align-justified article :is(p,li,dt,dd,blockquote,
h2,h3,h4,h5,h6):is([style*="text-align:left"],
[style*="text-align:start"]):not([style*="white-space:pre"]){
text-align:justify!important}
article p:not([style*="text-align:center"],
[style*="text-align:right"],[style*="text-align:end"],
[style*="white-space:pre"],[style*="break-before:page"]){
margin-top:var(--para-gap,1em)!important;
margin-bottom:var(--para-gap,1em)!important;
margin-left:0!important;margin-right:0!important;
width:auto!important;max-width:none!important;
min-width:0!important;line-height:inherit!important}
article p[style*="white-space:pre-line"]:not(
[style*="text-align:center"],[style*="text-align:right"],
[style*="text-align:end"]){
margin-left:0!important;margin-right:0!important;
width:auto!important;max-width:none!important;
min-width:0!important}
article :is(li,dt,dd,blockquote):not([style*="white-space:pre"]){
line-height:inherit!important}
.work{background:var(--shelf);border:1px solid var(--rule);
border-radius:.9rem;padding:1rem 1.1rem;margin:.85rem 0;
box-shadow:0 .18rem .7rem rgba(8,26,18,.10)}
.work-card{display:flex;gap:1.05rem;align-items:flex-start}
.cover{flex:0 0 3.4rem;width:3.4rem;height:4.9rem;border-radius:.3rem;
background:var(--mast);color:var(--mast-ink);
border-left:.45rem solid var(--gold);
display:flex;align-items:center;justify-content:center;
font-size:1.35rem;letter-spacing:.05em;text-align:center}
.cover-1{background:#0d5c46}.cover-2{background:#123528}
.cover-3{background:#27513c}
.work-body{flex:1 1 auto;min-width:0}
.work-title{font-size:1.28rem;font-weight:600;line-height:1.3;
margin:0;color:inherit;letter-spacing:normal;border-bottom:0;
padding-bottom:0}
.work-title a{text-decoration:none;color:var(--ink)}
.work-title a:hover{color:var(--link);text-decoration:underline}
.work-author{color:var(--muted);margin:.15rem 0 .45rem}
.work-action{display:inline-block;margin-top:.55rem;
background:var(--btn-bg);color:var(--btn-ink);text-decoration:none;
border-radius:999px;padding:.42rem 1.15rem;font-size:.98rem}
.work-action:hover{text-decoration:underline}
.work-card.article-card .work-title{font-size:1.55rem;
line-height:1.2}
.counters{color:var(--muted);font-size:.95rem;margin-top:.45rem}
.counters strong{color:var(--ink)}
.sort-links{margin:.6rem 0}
.sort-links a{margin-right:.8rem}
.sort-links a.active{font-weight:700;color:var(--ink);
text-decoration:none;border-bottom:3px solid var(--gold)}
.like-row{display:flex;gap:.7rem;align-items:center;margin:.8rem 0}
.kind-tabs{display:flex;flex-wrap:wrap;gap:.45rem;margin:1rem 0 .4rem}
.kind-tabs a{text-decoration:none;color:var(--ink);
border:1px solid var(--rule);border-radius:999px;
padding:.5rem 1rem;background:var(--shelf);font-size:.98rem}
.kind-tabs a:hover{border-color:var(--gold)}
.kind-tabs a.active{background:var(--mast);color:var(--mast-ink);
border-color:var(--mast);font-weight:700;
box-shadow:inset 0 -3px 0 var(--gold)}
.kind-tabs .count{opacity:.75;font-size:.85em;margin-left:.35rem}
.shelf-group{margin:1.6rem 0 .6rem;padding-bottom:.35rem;
border-bottom:2px solid var(--gold);font-size:1.25rem}
.shelf-group .count{opacity:.75;font-size:.8em;margin-left:.4rem}
.showcase{display:flex;gap:1.4rem;flex-wrap:wrap;margin:1.2rem 0;
padding:1.2rem;border:1px solid var(--line);border-top:3px solid var(--gold);
border-radius:.6rem;background:var(--card)}
.showcase img{width:180px;max-width:60vw;height:auto;border-radius:.4rem;
border:1px solid var(--line)}
.showcase .showcase-body{flex:1 1 22rem;min-width:min(22rem,100%)}
.showcase h2{margin:.1rem 0 .3rem;font-size:1.7rem;line-height:1.2}
.showcase .kicker{text-transform:uppercase;letter-spacing:.12em;
font-size:.75rem;color:var(--gold);font-weight:700}
.showcase .credit{font-size:.78rem;opacity:.75}
.showcase .actions{display:flex;gap:.6rem;flex-wrap:wrap;margin-top:.8rem}
.showcase .actions button,.showcase .actions a{font-size:1.05rem;
padding:.55rem 1.1rem}
.kind-badge{font-size:.74rem;text-transform:uppercase;
letter-spacing:.07em;color:var(--mast-ink);background:var(--mast);
border-radius:999px;padding:.14rem .6rem;white-space:nowrap}
.comments{margin-top:2.2rem}
.comment-box{background:var(--shelf);border:1px solid var(--rule);
border-radius:1rem;padding:1.1rem 1.15rem;margin:1rem 0;
box-shadow:0 .18rem .7rem rgba(8,26,18,.08)}
.comment-box textarea{width:100%;box-sizing:border-box}
.badge{font-size:.74rem;text-transform:uppercase;letter-spacing:.07em;
color:var(--badge);border:1px solid var(--badge);
border-radius:999px;padding:.12rem .6rem;white-space:nowrap}
.net-strip{background:var(--wash);border:1px solid var(--rule);
border-radius:.9rem;padding:.75rem 1rem}
.empty-shelf{background:var(--shelf);border:1px solid var(--rule);
border-radius:1rem;padding:1.3rem 1.4rem;margin:1rem 0;
box-shadow:0 .18rem .7rem rgba(8,26,18,.10)}
.rights-note{background:var(--wash);border:1px solid var(--rule);
border-left:3px solid var(--gold);border-radius:.9rem;
padding:.85rem 1.05rem;margin:1rem 0}
button.primary{font-size:1.08rem;padding:.8rem 1.7rem}
.meta{color:var(--muted);font-size:.92rem} pre{white-space:pre-wrap;word-wrap:break-word;
font-family:Georgia,serif;font-size:1.02em}
form[action="/search"]{background:var(--shelf);
border:1px solid var(--rule);border-radius:1rem;
padding:1.1rem 1.15rem;margin:1.1rem 0;
box-shadow:0 .18rem .7rem rgba(8,26,18,.08)}
.search-row{display:flex;gap:.6rem;align-items:stretch}
.search-row input[type=search]{flex:1 1 auto;width:auto;
padding:.65rem .8rem;font-size:1.05rem}
.filters-wrap{margin-top:.7rem}
.filters-wrap summary{cursor:pointer;color:var(--link);
font-size:.95rem;padding:.65rem .2rem}
.filters{display:flex;flex-wrap:wrap;gap:.8rem 1rem;margin-top:.6rem}
.filters label{display:flex;flex-direction:column;gap:.25rem;
font-size:.9rem;color:var(--muted)}
.filters input[type=text]{width:9.5rem}
.filters input[type=checkbox]{width:1.15rem;height:1.15rem}
.search-row button{flex:0 0 auto}
.filters .check{flex-direction:row;align-items:center;
color:var(--ink);font-size:.95rem;padding-top:1.35rem}
button{background:var(--btn-bg);color:var(--btn-ink);
border:1px solid var(--btn-bg);border-radius:999px;
padding:.55rem 1.35rem;letter-spacing:.02em;cursor:pointer;
font-size:1rem}
button:hover{text-decoration:underline}
input,select,textarea{background:var(--field);color:var(--ink);
border:1px solid var(--border);border-radius:.55rem;
padding:.5rem .65rem;max-width:100%;box-sizing:border-box}
article{font-family:Georgia,"Times New Roman",serif;background:var(--shelf);border:1px solid var(--rule);
border-radius:1rem;padding:1.8rem 1.9rem;margin:1.1rem 0;
box-shadow:0 .2rem .8rem rgba(8,26,18,.12);font-size:1.06em}
article h1{font-size:2.03em} article h2{font-size:1.27em}
article h3,article h4,article h5,article h6{font-size:1.06em}
article .meta{font-size:.88em}
article>p:first-of-type::first-letter{font-size:2.7em;float:left;
line-height:.88;padding:.05em .14em 0 0;color:var(--link)}
article>p.meta:first-of-type::first-letter{font-size:inherit;
float:none;line-height:inherit;padding:0;color:inherit}
blockquote{margin:1rem 0 1rem 1rem;padding-left:1rem;
border-left:3px solid var(--gold);color:var(--quote-ink)}
.tablewrap{overflow-x:auto;margin:1rem 0}
table{border-collapse:collapse}
th,td{border:1px solid var(--border);padding:.35rem .6rem;text-align:left;
vertical-align:top}
th{background:var(--wash)}
dt{font-weight:bold;margin-top:.6rem} dd{margin-left:1.5rem}
mark{background:var(--mark-bg);color:var(--mark-ink);padding:0 .1rem}
mark.trecho{outline:1px solid var(--gold);border-radius:.2rem;scroll-margin-top:4.5rem}
details{margin:1rem 0} summary{cursor:pointer}
details.record-details{margin:.7rem 0 0}
details.record-details summary{color:var(--link);font-weight:600}
details.book-index,details.source-rights{background:var(--wash);
border:1px solid var(--rule);border-top:3px solid var(--gold);
border-radius:.9rem;padding:.85rem 1.05rem;margin:1rem 0}
details.book-index summary,details.source-rights summary{
color:var(--link);font-weight:600}
.book-index ul{list-style:none;margin:.4rem 0 0;padding:0;
max-height:60vh;overflow:auto}
.book-index li{margin:.15rem 0}
.book-index li.lvl-2{padding-left:.8rem}
.book-index li.lvl-3{padding-left:1.6rem}
.book-index li.lvl-4{padding-left:2.4rem}
.book-index a{text-decoration:none}
.book-index a:hover{text-decoration:underline}
.mark-here{margin:.15rem 0 1.1rem}
.mark-here button{background:transparent;color:var(--muted);
border:1px solid var(--rule);padding:.2rem .85rem;font-size:.88rem}
.mark-here button:hover{color:var(--link)}
form.book-search{margin:.6rem 0 1rem}
details.occurrences{background:var(--wash);border:1px solid var(--rule);
border-radius:.9rem;padding:.85rem 1.05rem;margin:1rem 0}
details.occurrences summary{color:var(--link);font-weight:600}
details.occurrences ol{margin:.4rem 0;padding-left:2.2rem}
details.occurrences li{margin:.55rem 0}
details.occurrences li a{text-decoration:none}
details.occurrences li a:hover{text-decoration:underline}
nav.occurrence-nav{position:sticky;top:0;z-index:5;display:flex;
flex-wrap:wrap;gap:.4rem 1rem;align-items:center;
background:var(--paper);border:1px solid var(--rule);
border-top:3px solid var(--gold);border-radius:.9rem;
padding:.55rem .9rem;margin:1rem 0}
nav.occurrence-nav strong{color:var(--link)}
form.list-jump{display:inline}
form.list-jump input[type=number]{width:5rem}
p.mark-here{color:var(--muted);font-size:.92rem;
border-left:3px solid var(--gold);padding-left:.7rem}
nav.help-contents{display:block;background:var(--wash);
border:1px solid var(--rule);border-top:3px solid var(--gold);
border-radius:.9rem;padding:.85rem 1.05rem;margin:1rem 0}
.help-contents p{margin:0;color:var(--link)}
.help-contents ul{list-style:none;margin:.4rem 0 0;padding:0;
columns:15rem;column-gap:2rem}
.help-contents li{margin:.1rem 0;break-inside:avoid}
.help-contents a{display:inline-block;padding:.18rem 0;
color:var(--link);border:0;border-radius:0;font-size:1rem;
letter-spacing:normal;text-decoration:none}
.help-contents a:hover{background:transparent;color:var(--link);
text-decoration:underline}
h2.help-section{scroll-margin-top:1.2rem}
h2.help-section:focus{outline:3px solid var(--link);
outline-offset:2px}
p[role="alert"]:focus,#estado:focus{outline:3px solid var(--link);
outline-offset:2px}
.reading-strip{background:var(--wash);border:1px solid var(--rule);
border-left:3px solid var(--gold);border-radius:.9rem;
padding:.75rem 1rem;margin:1rem 0}
.reading-parts{display:flex;flex-wrap:wrap;gap:.4rem 1rem;align-items:center;
background:var(--wash);border:1px solid var(--rule);border-radius:.9rem;
padding:.65rem 1rem;margin:1rem 0}
.reading-parts strong{color:var(--ink)}
.book-end{background:var(--shelf);border:1px solid var(--rule);
border-top:3px solid var(--gold);border-radius:.9rem;
padding:1rem 1.1rem;margin:1.2rem 0}
.book-end h2{margin-top:0}
.reading-parts a{font-weight:600}
progress{width:100%;height:1rem;accent-color:var(--gold)}
figure{margin:1rem 0}
figcaption{color:var(--caption);font-size:.95rem;margin:.4rem 0}
code{font-family:ui-monospace,monospace;font-size:.92em;background:var(--wash);
padding:.05rem .3rem;border-radius:.25rem}
article.markdown li>p{margin-top:.25em!important;margin-bottom:.25em!important}
article.markdown :is(ul,ol){margin:.6em 0;padding-left:1.6em}
article.markdown li{margin:.3em 0}
article.markdown hr{border:0;border-top:2px solid var(--gold);
width:38%;margin:2rem auto}
article.markdown pre.md-code{font-family:ui-monospace,monospace;
font-size:.9em;background:var(--wash);border:1px solid var(--rule);
border-radius:.7rem;padding:1rem 1.1rem;overflow-x:auto;
white-space:pre}
article.markdown pre.md-code code{background:none;padding:0}
article.markdown :is(h2,h3,h4,h5,h6){scroll-margin-top:1.2rem}
article.markdown .md-image{font-style:italic}
article.markdown .md-task{color:var(--link)}
article.markdown .md-note-ref a{text-decoration:none;font-weight:600}
article.markdown .md-footnotes{font-size:.94em;color:var(--quote-ink)}
article.markdown .md-footnotes hr{width:100%;margin:2.2rem 0 0}
article.markdown .md-note-back{text-decoration:none}
img{max-width:100%;height:auto}
input,select,textarea{font:inherit;color:inherit}
button{font:inherit;width:auto}
a:focus-visible,button:focus-visible,input:focus-visible,
select:focus-visible,textarea:focus-visible,summary:focus-visible{
outline:3px solid var(--link);outline-offset:2px}
.masthead a:focus-visible{outline-color:var(--mast-ink)}
.skip{position:absolute;left:-9999px;top:0;background:var(--paper);
color:var(--link);padding:.6rem 1rem;z-index:1}
.skip:focus{left:0}
button,input[type=search]{min-height:2.75rem}
@media (max-width:40rem){.brand{font-size:1.7rem}
.search-row{flex-direction:column}
.filters input[type=text]{width:100%;box-sizing:border-box}
article{padding:1.2rem 1.1rem}}
@media (prefers-color-scheme:dark){
body.theme-system{--ink:#eef5f0;--paper:#050f0b;--link:#e6cd8f;
--rule:#27513c;--badge:#b8c9b4;--muted:#b8c9b4;--border:#27513c;
--quote-ink:#d7e4d2;--wash:#123528;--mark-bg:#6b5518;
--mark-ink:#ffffff;--caption:#b8c9b4;--gold:#c9a959;--shelf:#0a1a12;
--field:#0c2117;--btn-bg:#c9a959;--btn-ink:#081a12;--mast:#030a07;
--mast-ink:#ffffff;--mast-muted:#b8c9b4;color-scheme:dark}
body.theme-system input,
body.theme-system select,body.theme-system textarea{
background:#0c2117;border:1px solid #27513c}
}
@media (forced-colors:active){
body{background:Canvas;color:CanvasText}
a{color:LinkText} mark{background:Highlight;color:HighlightText}
.badge,th,td,blockquote,.work,article,nav,footer,h1,h2,
.cover,.net-strip,.empty-shelf{
border-color:CanvasText}
.brand a,.brand .liv,.tagline,footer,h2{color:CanvasText}
.skip{background:Canvas;color:LinkText}
a:focus-visible,button:focus-visible,input:focus-visible,
select:focus-visible,textarea:focus-visible,summary:focus-visible{
outline-color:Highlight}
.help-contents a{color:LinkText}
h2.help-section:focus{outline-color:Highlight}}
@page{margin:2cm}
@media print{
:root{color-scheme:light}
body.theme-system,body.theme-light,body.theme-dark{color-scheme:light}
body,body.width-narrow,body.width-wide{max-width:none}
body{margin:0;padding:0;font-size:11pt;
color:#000;background:#fff}
body.text-small{font-size:10pt}
body.text-large{font-size:13pt}
body.text-extra-large{font-size:15pt}
*{color:#000!important;background:transparent!important;
box-shadow:none!important;text-shadow:none!important;
filter:none!important;transform:none!important;
mix-blend-mode:normal!important;
background-blend-mode:normal!important;
isolation:auto!important;
overflow:visible!important;
scroll-behavior:auto!important;
overscroll-behavior:auto!important;
scroll-snap-type:none!important;
scroll-snap-align:none!important;
scroll-snap-stop:normal!important;
scroll-margin:0!important;
scroll-padding:auto!important;
scrollbar-width:auto!important;
scrollbar-color:auto!important;
scrollbar-gutter:auto!important;
cursor:auto!important;
user-select:auto!important;
touch-action:auto!important;
font-feature-settings:normal!important;
font-variation-settings:normal!important;
font-language-override:normal!important;
font-kerning:auto!important;
box-decoration-break:slice!important;
hyphenate-character:auto!important;
initial-letter:normal!important;
text-box-trim:none!important;
text-box-edge:auto!important;
margin-trim:none!important;
initial-letter-align:auto!important;
font-palette:normal!important;
overflow-anchor:auto!important;
hyphenate-limit-chars:auto!important;
hyphenate-limit-lines:no-limit!important;
hyphenate-limit-zone:0!important}
header,footer,nav,.skip,form{display:none!important}
.comments,.like-row,.reading-progress,.mark-here{display:none!important}
.book-end{display:none!important}
article,.work{border:none!important;box-shadow:none!important;
padding:0!important}
a{text-decoration:none}
mark{text-decoration:underline}
.meta,figcaption,blockquote{color:#000!important}
.work,.badge,th,td,blockquote{border-color:#999}
.tablewrap{overflow:visible}
img{max-width:100%}
figure,blockquote,tr{break-inside:avoid}
h1,h2,h3,h4,h5,h6{break-after:avoid}
p,li{orphans:3;widows:3}
}
""".strip()


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)




def _emphasized_html(escaped: str, emphasis: object,
                     suppress_language: str = "",
                     suppress_writing_mode: str = "",
                     suppress_text_orientation: str = "",
                     suppress_text_combine: str = "",
                     suppress_ruby_position: bool = False,
                     suppress_ruby_align: bool = False,
                     suppress_ruby_overhang: bool = False,
                     suppress_ruby_merge: bool = False) -> str:
    """Escaped words wrapped in the emphasis/position the book
    stated. Extraction already reduces it to a subset of
    {"em", "strong", "sub", "sup", "code", "small", "s",
    "mark", "q", "abbr", "dfn", "cite", "kbd", "var",
    "ins", "samp", "u", "overline", "upper", "lower", "capitalize",
    "small-caps", "all-small-caps", "spaced",
    "word-spaced", "large", "mono", "rtl", "ltr",
    "float-left", "float-right", "condensed",
    "expanded", "hyphens-auto", "hyphens-none",
    "overflow-wrap-break-word", "overflow-wrap-anywhere",
    "word-break-all", "word-break-keep-all",
    "decoration-double", "decoration-dotted",
    "decoration-dashed", "decoration-wavy",
    "decoration-thickness-004", "decoration-thickness-006",
    "decoration-thickness-009", "decoration-thickness-013",
    "decoration-thickness-019", "decoration-thickness-028",
    "decoration-thickness-from-font",
    "decoration-skip-ink-none",
    "writing-vertical-rl", "writing-vertical-lr",
    "writing-horizontal-tb", "orientation-upright",
    "orientation-mixed", "orientation-sideways",
    "combine-all", "combine-none", "combine-digits-2",
    "combine-digits-3", "combine-digits-4"} plus at
    most one ``lang:<tag>`` stated-language entry and at
    most one ``decoration-color:<colour>`` entry whose
    colour re-validates as canonical, and at most one
    ``decoration-underline-offset:<offset>`` entry whose
    offset re-validates as canonical and bounded, and
    at most one
    ``decoration-underline-position:<position>`` entry
    whose position re-validates as allowlisted, and
    at most one ``emphasis-style:<style>`` entry whose
    style re-validates as allowlisted, and at most one
    ``emphasis-color:<colour>`` entry whose colour
    re-validates as canonical, and at most one
    ``emphasis-position:<position>`` entry whose
    position re-validates as allowlisted, and at most
    one ``text-color:<colour>`` entry whose colour
    re-validates as canonical, and at most one
    ``numeric:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``ligatures:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``variant-position:<position>`` entry whose
    position re-validates as allowlisted, and at most
    one ``east-asian:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``alternates:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``kerning:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``text-justify:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``line-break:<setting>`` entry whose setting
    re-validates as allowlisted, and at most one
    ``hanging-punctuation:<tokens>`` entry whose
    setting re-validates as allowlisted, and at most
    one ``font-synthesis:<tokens>`` entry whose
    setting re-validates as allowlisted, and at
    most one ``text-wrap:<setting>`` entry whose
    setting re-validates as allowlisted, and at
    most one ``font-optical-sizing:<setting>``
    entry whose setting re-validates as
    allowlisted, and at most one
    ``font-variant-emoji:<setting>`` entry whose
    setting re-validates as allowlisted, and at
    most one ``text-rendering:<setting>`` entry
    whose setting re-validates as allowlisted, and
    at most one ``ruby-position:<position>`` entry
    whose position re-validates as allowlisted, and
    at most one ``ruby-align:<alignment>`` entry
    whose alignment re-validates as allowlisted,
    and at most one ``ruby-overhang:<value>``
    entry whose value re-validates as
    allowlisted, and at most one
    ``ruby-merge:<value>`` entry whose value
    re-validates as allowlisted, and at most
    one ``tab-size:<size>`` entry
    whose size re-validates as canonical and
    bounded, at most one
    ``caption-side:<side>`` entry whose side
    re-validates as allowlisted, and at most
    one ``empty-cells:<value>`` entry whose
    value re-validates as allowlisted, and at
    most one ``border-collapse:<value>`` entry
    whose value re-validates as allowlisted, and
    at most one ``table-layout:<value>`` entry
    whose value re-validates as allowlisted,
    and at most one
    ``border-spacing:<value>`` entry whose
    value re-validates as canonical and
    bounded, and at most one
    ``list-style-position:<value>`` entry
    whose value re-validates as allowlisted,
    and at most one
    ``text-overflow:<value>`` entry whose
    value re-validates as allowlisted, and
    at most one
    ``font-size-adjust:<value>`` entry whose
    value re-validates as canonical and
    bounded, and at most one
    ``text-spacing-trim:<value>`` entry
    whose value re-validates as
    allowlisted, and at most one
    ``text-autospace:<value>`` entry
    whose value re-validates as
    allowlisted, and at most one
    ``unicode-bidi:<value>`` entry
    whose value re-validates as
    allowlisted, and at most
    one ``image-rendering:<value>`` entry
    whose value re-validates as
    allowlisted, and at most
    one ``object-fit:<value>`` entry
    whose value re-validates as
    allowlisted, and at most
    one ``object-position:<value>``
    entry whose value re-validates as
    canonical, and at most
    one ``aspect-ratio:<value>``
    entry whose value re-validates as
    canonical, and at most
    one ``image-orientation:<value>``
    entry whose value re-validates as
    allowlisted, and at most
    one ``box-sizing:<value>``
    entry whose value re-validates as
    allowlisted, and at most
    one ``text-size-adjust:<value>``
    entry whose value re-validates as
    canonical and bounded, and at most
    one ``quotes:<value>`` entry whose
    value re-validates as allowlisted,
    and at most one
    ``forced-color-adjust:<value>``
    entry whose value re-validates as
    allowlisted, and at most one
    ``print-color-adjust:<value>``
    entry whose value re-validates as
    allowlisted, and at most one
    ``accent-color:<value>`` entry
    whose value re-validates as
    allowlisted, and at most one
    ``color-scheme:<value>`` entry
    whose value re-validates as
    allowlisted, and at most one
    ``caret-color:<value>`` entry
    whose value re-validates as
    allowlisted;
    this checks again so the tags
    are uninjectable by construction, whatever a hand-built
    segment carries. Wrapping order is fixed (position outermost
    of the pair, so a raised emphasized marker reads as one), and
    a run carrying both ``sub`` and ``sup`` — nested in the book —
    keeps both, stacked as the book nested them in effect."""
    _load_text_extractors()
    kinds = (set(emphasis) & {"em", "strong", "sub", "sup",
                              "code", "small", "s", "mark", "q",
                              "abbr", "dfn", "cite", "kbd", "var", "ins", "samp",
                              "u", "overline",
                              "upper", "lower", "capitalize",
                              "small-caps", "all-small-caps",
                              "spaced", "word-spaced",
                              "large", "mono", "rtl", "ltr",
                              "float-left", "float-right",
                              "condensed", "expanded",
                              "hyphens-auto", "hyphens-none",
                              "overflow-wrap-break-word",
                              "overflow-wrap-anywhere",
                              "word-break-all",
                              "word-break-keep-all",
                              "decoration-double",
                              "decoration-dotted",
                              "decoration-dashed",
                              "decoration-wavy",
                              "decoration-thickness-004",
                              "decoration-thickness-006",
                              "decoration-thickness-009",
                              "decoration-thickness-013",
                              "decoration-thickness-019",
                              "decoration-thickness-028",
                              "decoration-thickness-from-font",
                              "decoration-skip-ink-none",
                              "writing-vertical-rl",
                              "writing-vertical-lr",
                              "writing-horizontal-tb",
                              "orientation-upright",
                              "orientation-mixed",
                              "orientation-sideways",
                              "combine-all", "combine-none",
                              "combine-digits-2",
                              "combine-digits-3",
                              "combine-digits-4"}
             if isinstance(emphasis, (set, frozenset, list, tuple))
             else set())
    if "em" in kinds:
        escaped = f"<em>{escaped}</em>"
    if "strong" in kinds:
        escaped = f"<strong>{escaped}</strong>"
    if "code" in kinds:
        escaped = f"<code>{escaped}</code>"
    if "small" in kinds:
        escaped = f"<small>{escaped}</small>"
    # A stated decoration style, thickness, colour,
    # skip-ink choice, underline offset, and underline
    # position are shown
    # from the fixed
    # declarations they name, on the very elements
    # carrying the lines — none of
    # ``text-decoration-style``,
    # ``text-decoration-thickness``, or
    # ``text-decoration-color`` inherits, so a wrapper
    # around a ``<u>`` would leave its line plain, at the
    # usual weight, and in the usual colour; the
    # skip-ink choice rides the same element, so the
    # line drawn there is the line that does not break
    # around descenders, the underline offset likewise,
    # so the line drawn there sits at the stated
    # distance, and the underline position likewise, so
    # it sits on the stated side of the words.
    # Extraction
    # states at most one of each; a hand-built run
    # carrying several gets the first in these fixed
    # orders (the first usable colour in sorted order).
    # No CSS text from the book reaches the page: the
    # book's stated thickness was bucketed to one of
    # these fixed steps at extraction, and its stated
    # colour is re-validated here to the canonical
    # allowlisted named colour, ``transparent``, or
    # ``#rrggbb`` hex value it names, its stated
    # offset to the canonical bounded em value it
    # names, and its stated position to the allowlisted
    # keyword or keyword pair it names — anything else
    # a hand-built run carries is never emitted.
    decoration_style = next(
        (word for word in ("double", "dotted", "dashed",
                           "wavy")
         if f"decoration-{word}" in kinds), "")
    decoration_thickness = next(
        (shown for code, shown in (
            ("004", "0.04em"), ("006", "0.06em"),
            ("009", "0.09em"), ("013", "0.13em"),
            ("019", "0.19em"), ("028", "0.28em"),
            ("from-font", "from-font"))
         if f"decoration-thickness-{code}" in kinds), "")
    decoration_colors = sorted(
        color for entry in (emphasis
                            if isinstance(
                                emphasis,
                                (set, frozenset, list, tuple))
                            else ())
        if isinstance(entry, str)
        and entry.startswith("decoration-color:")
        for color in [normalize_decoration_color(
            entry[len("decoration-color:"):])]
        if color and color != "currentcolor")
    decoration_color = (decoration_colors[0]
                        if decoration_colors else "")
    # The one skip-ink marker re-validates by exact
    # membership above: only it can produce the fixed
    # declaration, whatever else a hand-built run
    # carries.
    decoration_skip_ink = (
        "none" if "decoration-skip-ink-none" in kinds
        else "")
    underline_offsets = sorted(
        offset for entry in (emphasis
                             if isinstance(
                                 emphasis,
                                 (set, frozenset, list, tuple))
                             else ())
        if isinstance(entry, str)
        and entry.startswith(
            "decoration-underline-offset:")
        for offset in [normalize_underline_offset(
            entry[len("decoration-underline-offset:"):])]
        if offset and offset != "auto")
    underline_offset = (underline_offsets[0]
                        if underline_offsets else "")
    underline_positions = sorted(
        position for entry in (emphasis
                               if isinstance(
                                   emphasis,
                                   (set, frozenset, list,
                                    tuple))
                               else ())
        if isinstance(entry, str)
        and entry.startswith(
            "decoration-underline-position:")
        for position in [normalize_underline_position(
            entry[len(
                "decoration-underline-position:"):])]
        if position and position != "auto")
    underline_position = (underline_positions[0]
                          if underline_positions else "")
    # A stated emphasis-mark style, colour, and
    # position are shown from the fixed declarations
    # they name, on a wrapper around the run: the
    # marks are drawn beside the words themselves,
    # whatever lines the run also carries, and
    # ``text-emphasis-style``,
    # ``text-emphasis-color``, and
    # ``text-emphasis-position`` all inherit, so the
    # wrapper's marks are the run's marks. Extraction
    # states at most one of each; a hand-built run
    # carrying several gets the first usable one in
    # sorted order, re-validated here to the
    # allowlisted fill and/or shape keyword, the
    # canonical colour, and the allowlisted position
    # they name — anything else a hand-built run
    # carries is never emitted, and no CSS text from
    # the book reaches the page. A colour or position
    # stated with no marks of its own is shown the
    # same way, drawing nothing by itself, as the
    # decoration colour is.
    emphasis_styles = sorted(
        style for entry in (emphasis
                            if isinstance(
                                emphasis,
                                (set, frozenset, list,
                                 tuple))
                            else ())
        if isinstance(entry, str)
        and entry.startswith("emphasis-style:")
        for style in [normalize_emphasis_style(
            entry[len("emphasis-style:"):])]
        if style and style != "none")
    emphasis_style = (emphasis_styles[0]
                      if emphasis_styles else "")
    emphasis_colors = sorted(
        color for entry in (emphasis
                            if isinstance(
                                emphasis,
                                (set, frozenset, list,
                                 tuple))
                            else ())
        if isinstance(entry, str)
        and entry.startswith("emphasis-color:")
        for color in [normalize_emphasis_color(
            entry[len("emphasis-color:"):])]
        if color and color != "currentcolor")
    emphasis_color = (emphasis_colors[0]
                      if emphasis_colors else "")
    emphasis_positions = sorted(
        position for entry in (emphasis
                               if isinstance(
                                   emphasis,
                                   (set, frozenset, list,
                                    tuple))
                               else ())
        if isinstance(entry, str)
        and entry.startswith("emphasis-position:")
        for position in [normalize_emphasis_position(
            entry[len("emphasis-position:"):])]
        if position)
    emphasis_position = (emphasis_positions[0]
                         if emphasis_positions else "")
    line_declarations = []
    if decoration_style:
        line_declarations.append(
            f"text-decoration-style: {decoration_style}")
    if decoration_thickness:
        line_declarations.append(
            "text-decoration-thickness: "
            f"{decoration_thickness}")
    if decoration_color:
        line_declarations.append(
            f"text-decoration-color: {decoration_color}")
    if decoration_skip_ink:
        line_declarations.append(
            "text-decoration-skip-ink: "
            f"{decoration_skip_ink}")
    if underline_offset:
        line_declarations.append(
            f"text-underline-offset: {underline_offset}")
    if underline_position:
        line_declarations.append(
            "text-underline-position: "
            f"{underline_position}")
    line_style = (f' style="{"; ".join(line_declarations)}"'
                  if line_declarations else "")
    if "s" in kinds:
        escaped = f"<s{line_style}>{escaped}</s>"
    if "u" in kinds:
        escaped = f"<u{line_style}>{escaped}</u>"
    # A stated overline is shown from one fixed style, in
    # the stated decoration style, at the stated
    # thickness, in the stated colour, with the
    # stated skip-ink choice, at the stated
    # underline offset, and at the stated underline
    # position when the book states them.
    if "overline" in kinds:
        shown = (f"overline {decoration_style}"
                 if decoration_style else "overline")
        declarations = [f"text-decoration: {shown}"]
        if decoration_thickness:
            declarations.append(
                "text-decoration-thickness: "
                f"{decoration_thickness}")
        if decoration_color:
            declarations.append(
                "text-decoration-color: "
                f"{decoration_color}")
        if decoration_skip_ink:
            declarations.append(
                "text-decoration-skip-ink: "
                f"{decoration_skip_ink}")
        if underline_offset:
            declarations.append(
                f"text-underline-offset: {underline_offset}")
        if underline_position:
            declarations.append(
                "text-underline-position: "
                f"{underline_position}")
        escaped = (f'<span style="{"; ".join(declarations)}">'
                   f"{escaped}</span>")
    if line_declarations and not kinds & {"s", "u",
                                          "overline", "ins"}:
        # A style, thickness, colour, skip-ink choice,
        # underline offset, or underline position stated
        # with no line of its
        # own (the line sits on an enclosing element the
        # flat run does not carry, or on the reader's own
        # link underline): shown as the fixed declarations
        # alone, which draw nothing by themselves.
        escaped = (f'<span style="'
                   f'{"; ".join(line_declarations)}">'
                   f"{escaped}</span>")
    emphasis_declarations = []
    if emphasis_style:
        emphasis_declarations.append(
            f"text-emphasis-style: {emphasis_style}")
    if emphasis_color:
        emphasis_declarations.append(
            f"text-emphasis-color: {emphasis_color}")
    if emphasis_position:
        emphasis_declarations.append(
            "text-emphasis-position: "
            f"{emphasis_position}")
    if emphasis_declarations:
        escaped = (f'<span style="'
                   f'{"; ".join(emphasis_declarations)}">'
                   f"{escaped}</span>")
    if "mark" in kinds:
        escaped = f"<mark>{escaped}</mark>"
    if "q" in kinds:
        escaped = f"<q>{escaped}</q>"
    for word in ("abbr", "dfn", "cite", "kbd", "var", "ins",
                 "samp"):
        if word in kinds:
            # ``<ins>`` carries an underline of its own, so
            # it takes the stated decoration style,
            # thickness, colour, skip-ink choice,
            # underline offset, and underline position
            # too.
            attr = line_style if word == "ins" else ""
            escaped = f"<{word}{attr}>{escaped}</{word}>"
    # A stated text colour is shown as the one fixed
    # ``color`` declaration it names, wrapping the run
    # and whatever lines or marks it carries, so a line
    # or mark with no colour of its own is drawn in the
    # words' colour as in a browser, and a link's words
    # keep the book's stated colour inside the reader's
    # anchor, whose underline still marks them as a
    # link. Extraction states at most one; a hand-built
    # run carrying several gets the first usable one in
    # sorted order, re-validated here to the canonical
    # allowlisted named colour or ``#rrggbb`` hex value
    # it names — ``transparent`` and anything else a
    # hand-built run carries is never emitted, so no
    # CSS text from the book reaches the page and
    # stated words cannot be made invisible. The colour
    # is the book's as stated: it may contrast poorly
    # with the reader's theme, display settings are
    # unchanged, and printing still forces black.
    text_colors = sorted(
        color for entry in (emphasis
                            if isinstance(
                                emphasis,
                                (set, frozenset, list,
                                 tuple))
                            else ())
        if isinstance(entry, str)
        and entry.startswith("text-color:")
        for color in [normalize_text_color(
            entry[len("text-color:"):])]
        if color and color != "initial")
    if text_colors:
        escaped = (f'<span style="color: {text_colors[0]}">'
                   f"{escaped}</span>")
    # A stated text-transform is shown, not rewritten: the words
    # keep the author's casing in the page source (and in search)
    # and the browser shows them transformed, from a fixed style
    # per allowlisted word. Extraction states at most one; a
    # hand-built run carrying several gets the first in this
    # fixed order.
    for word, shown in (("upper", "uppercase"),
                        ("lower", "lowercase"),
                        ("capitalize", "capitalize")):
        if word in kinds:
            escaped = (f'<span style="text-transform: {shown}">'
                       f"{escaped}</span>")
            break
    # A stated small caps is shown the same way, from a fixed
    # ``font-variant-caps`` style per allowlisted word — the
    # longhand, so showing it resets nothing else. Extraction
    # states at most one; a hand-built run carrying both gets
    # the first in this fixed order.
    for word in ("small-caps", "all-small-caps"):
        if word in kinds:
            escaped = (f'<span style="font-variant-caps: {word}">'
                       f"{escaped}</span>")
            break
    # A stated numeric setting is shown the same way, as
    # the one fixed ``font-variant-numeric`` declaration
    # it names — the longhand, so showing it resets
    # nothing else, and the small caps above and the
    # figures here compose as the book stated them.
    # Extraction states at most one; a hand-built run
    # carrying several gets the first usable one in
    # sorted order, re-validated here to the allowlisted
    # keywords in canonical form — a conflicting,
    # duplicated, or hostile setting, and the ``normal``
    # reset, are never emitted, so no CSS text from the
    # book reaches the page.
    numeric_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("numeric:")
        for setting in [normalize_font_variant_numeric(
            entry[len("numeric:"):])]
        if setting and setting != "normal")
    if numeric_settings:
        escaped = (
            '<span style="font-variant-numeric: '
            f'{numeric_settings[0]}">{escaped}</span>')
    # A stated ligature setting is shown the same
    # way, as the one fixed
    # ``font-variant-ligatures`` declaration it names
    # — the longhand, so showing it resets nothing
    # else, and the small caps, the figures, and the
    # letter joining compose as the book stated them.
    # Extraction states at most one; a hand-built run
    # carrying several gets the first usable one in
    # sorted order, re-validated here to the
    # allowlisted keywords in canonical form — a
    # conflicting, duplicated, or hostile setting, and
    # the ``normal`` reset, are never emitted, while
    # ``none`` (every ligature off) is emitted as
    # stated, so no CSS text from the book reaches
    # the page.
    ligature_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("ligatures:")
        for setting in [
            normalize_font_variant_ligatures(
                entry[len("ligatures:"):])]
        if setting and setting != "normal")
    if ligature_settings:
        escaped = (
            '<span style="font-variant-ligatures: '
            f'{ligature_settings[0]}">{escaped}</span>')
    # A stated variant position is shown the same
    # way, as the one fixed
    # ``font-variant-position`` declaration it names
    # — the longhand, so showing it resets nothing
    # else, and the small caps, the figures, the
    # letter joining, and the position compose as the
    # book stated them. Extraction states at most
    # one; a hand-built run carrying several gets the
    # first usable one in sorted order, re-validated
    # here to the allowlisted keyword — a multiple,
    # hostile, or reset kind is never emitted, so no
    # CSS text from the book reaches the page.
    variant_positions = sorted(
        position for entry in (emphasis
                               if isinstance(
                                   emphasis,
                                   (set, frozenset, list,
                                    tuple))
                               else ())
        if isinstance(entry, str)
        and entry.startswith("variant-position:")
        for position in [
            normalize_font_variant_position(
                entry[len("variant-position:"):])]
        if position and position != "normal")
    if variant_positions:
        escaped = (
            '<span style="font-variant-position: '
            f'{variant_positions[0]}">{escaped}</span>')
    # A stated east-asian setting is shown the same
    # way, as the one fixed
    # ``font-variant-east-asian`` declaration it names
    # — the longhand, so showing it resets nothing
    # else, and the small caps, the figures, the
    # letter joining, the position, and the East
    # Asian forms compose as the book stated them.
    # Extraction states at most one; a hand-built run
    # carrying several gets the first usable one in
    # sorted order, re-validated here to the
    # allowlisted keywords in canonical form — a
    # conflicting, duplicated, hostile, or reset
    # setting is never emitted, so no CSS text from
    # the book reaches the page.
    east_asian_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("east-asian:")
        for setting in [
            normalize_font_variant_east_asian(
                entry[len("east-asian:"):])]
        if setting and setting != "normal")
    if east_asian_settings:
        escaped = (
            '<span style="font-variant-east-asian: '
            f'{east_asian_settings[0]}">{escaped}</span>')
    # A stated alternates setting is shown the same
    # way, as the one fixed
    # ``font-variant-alternates`` declaration it
    # names — the longhand, so showing it resets
    # nothing else, and the small caps, the figures,
    # the letter joining, the position, the East
    # Asian forms, and the alternate forms compose
    # as the book stated them. Extraction states at
    # most one; a hand-built run carrying several
    # gets the first usable one in sorted order,
    # re-validated here to ``historical-forms`` or
    # the allowlisted functions with strictly
    # bounded identifier names in canonical form —
    # a conflicting, duplicated, hostile, or reset
    # setting is never emitted, so no CSS text from
    # the book reaches the page.
    alternates_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("alternates:")
        for setting in [
            normalize_font_variant_alternates(
                entry[len("alternates:"):])]
        if setting and setting != "normal")
    if alternates_settings:
        escaped = (
            '<span style="font-variant-alternates: '
            f'{alternates_settings[0]}">{escaped}</span>')
    # A stated kerning setting is shown the same
    # way, as the one fixed ``font-kerning``
    # declaration it names, and the small caps, the
    # figures, the letter joining, the position, the
    # East Asian forms, the alternate forms, and the
    # letter-pair spacing compose as the book stated
    # them. Extraction states at most one; a
    # hand-built run carrying several gets the first
    # usable one in sorted order, re-validated here
    # to the allowlisted keyword — a multiple,
    # hostile, or reset kind is never emitted, while
    # ``none`` (kerning stated off) is emitted as
    # stated, so no CSS text from the book reaches
    # the page.
    kerning_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("kerning:")
        for setting in [
            normalize_font_kerning(
                entry[len("kerning:"):])]
        if setting and setting != "auto")
    if kerning_settings:
        escaped = (
            '<span style="font-kerning: '
            f'{kerning_settings[0]}">{escaped}</span>')
    # A stated text-justify setting is shown the
    # same way, as the one fixed ``text-justify``
    # declaration it names, and the small caps, the
    # figures, the letter joining, the position, the
    # East Asian forms, the alternate forms, the
    # letter-pair spacing, and the justified-line
    # spreading compose as the book stated them.
    # Extraction states at most one; a hand-built
    # run carrying several gets the first usable one
    # in sorted order, re-validated here to the
    # allowlisted keyword — a multiple, hostile, or
    # reset kind is never emitted, while ``none``
    # (spreading stated off) is emitted as stated,
    # so no CSS text from the book reaches the page.
    justify_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-justify:")
        for setting in [
            normalize_text_justify(
                entry[len("text-justify:"):])]
        if setting and setting != "auto")
    if justify_settings:
        escaped = (
            '<span style="text-justify: '
            f'{justify_settings[0]}">{escaped}</span>')
    # A stated line-break setting is shown the
    # same way, as the one fixed ``line-break``
    # declaration it names, and the small caps, the
    # figures, the letter joining, the position, the
    # East Asian forms, the alternate forms, the
    # letter-pair spacing, the justified-line
    # spreading, and the CJK line breaking compose
    # as the book stated them. Extraction states at
    # most one; a hand-built run carrying several
    # gets the first usable one in sorted order,
    # re-validated here to the allowlisted keyword
    # — a multiple, hostile, or reset kind is never
    # emitted, while ``normal`` (the usual rules
    # stated against an enclosing loose or strict
    # passage) is emitted as stated, so no CSS text
    # from the book reaches the page.
    breaking_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("line-break:")
        for setting in [
            normalize_line_break(
                entry[len("line-break:"):])]
        if setting and setting != "auto")
    if breaking_settings:
        escaped = (
            '<span style="line-break: '
            f'{breaking_settings[0]}">{escaped}</span>')
    # A stated hanging-punctuation setting is shown
    # the same way, as the one fixed
    # ``hanging-punctuation`` declaration it names,
    # and the small caps, the figures, the letter
    # joining, the position, the East Asian forms,
    # the alternate forms, the letter-pair spacing,
    # the justified-line spreading, the CJK line
    # breaking, and the hanging punctuation compose
    # as the book stated them. Extraction states at
    # most one; a hand-built run carrying several
    # gets the first usable one in sorted order,
    # re-validated here to the allowlisted
    # combination in canonical order — a conflicting,
    # duplicated, hostile, or reset kind is never
    # emitted, so no CSS text from the book reaches
    # the page.
    hanging_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("hanging-punctuation:")
        for setting in [
            normalize_hanging_punctuation(
                entry[len("hanging-punctuation:"):])]
        if setting and setting != "none")
    if hanging_settings:
        escaped = (
            '<span style="hanging-punctuation: '
            f'{hanging_settings[0]}">{escaped}</span>')
    # A stated font-synthesis setting is shown the
    # same way, as the one fixed ``font-synthesis``
    # declaration it names, and the small caps, the
    # figures, the letter joining, the position, the
    # East Asian forms, the alternate forms, the
    # letter-pair spacing, the justified-line
    # spreading, the CJK line breaking, the hanging
    # punctuation, and the faked-face permission
    # compose as the book stated them. Extraction
    # states at most one; a hand-built run carrying
    # several gets the first usable one in sorted
    # order, re-validated here to the allowlisted
    # combination in canonical order — a
    # conflicting, duplicated, hostile, or reset
    # kind is never emitted, while ``none`` (every
    # fake forbidden) is emitted as stated, so no
    # CSS text from the book reaches the page.
    synthesis_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("font-synthesis:")
        for setting in [
            normalize_font_synthesis(
                entry[len("font-synthesis:"):])]
        if setting and setting != "weight style")
    if synthesis_settings:
        escaped = (
            '<span style="font-synthesis: '
            f'{synthesis_settings[0]}">{escaped}</span>')
    # A stated text-wrap setting is shown the
    # same way, as the fixed declaration(s) it
    # names — the one ``text-wrap`` declaration
    # for ``nowrap``/``balance``/``pretty``/
    # ``stable``, the two longhand declarations
    # for a no-wrap mode carrying a stated style
    # under it — and the small caps, the
    # figures, the letter joining, the
    # position, the East Asian forms, the
    # alternate forms, the letter-pair spacing,
    # the justified-line spreading, the CJK line
    # breaking, the hanging punctuation, the
    # faked-face permission, and the line wrapping
    # compose as the book stated them. Extraction
    # states at most one; a hand-built run
    # carrying several gets the first usable one
    # in sorted order, re-validated here to the
    # one allowlisted setting — a combined,
    # duplicated, hostile, or reset kind is never
    # emitted, so no CSS text from the book
    # reaches the page.
    wrap_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-wrap:")
        for setting in [
            normalize_text_wrap(
                entry[len("text-wrap:"):])]
        if setting and setting != "wrap")
    if wrap_settings:
        setting = wrap_settings[0]
        if setting.startswith("nowrap-"):
            declaration = (
                "text-wrap-mode: nowrap; "
                "text-wrap-style: "
                f"{setting[len('nowrap-'):]}")
        else:
            declaration = f"text-wrap: {setting}"
        escaped = (
            f'<span style="{declaration}">'
            f"{escaped}</span>")
    # A stated font-optical-sizing setting is
    # shown the same way, as the one fixed
    # ``font-optical-sizing`` declaration it
    # names, and the small caps, the figures, the
    # letter joining, the position, the East
    # Asian forms, the alternate forms, the
    # letter-pair spacing, the justified-line
    # spreading, the CJK line breaking, the
    # hanging punctuation, the faked-face
    # permission, the line wrapping, and the
    # size-adjusted glyph shapes compose as the
    # book stated them. Extraction states at most
    # one; a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to the allowlisted
    # keyword — a multiple or hostile kind is
    # never emitted, while ``auto`` and ``none``
    # are each emitted as stated (``initial``
    # stating ``auto`` again), so no CSS text
    # from the book reaches the page.
    optical_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("font-optical-sizing:")
        for setting in [
            normalize_font_optical_sizing(
                entry[len("font-optical-sizing:"):])]
        if setting)
    if optical_settings:
        escaped = (
            '<span style="font-optical-sizing: '
            f'{optical_settings[0]}">{escaped}</span>')
    # A stated font-variant-emoji setting is
    # shown the same way, as the one fixed
    # ``font-variant-emoji`` declaration it names,
    # and the small caps, the figures, the letter
    # joining, the position, the East Asian
    # forms, the alternate forms, the letter-pair
    # spacing, the justified-line spreading, the
    # CJK line breaking, the hanging punctuation,
    # the faked-face permission, the line
    # wrapping, the size-adjusted glyph shapes,
    # and the text-or-emoji presentation compose
    # as the book stated them. Extraction states
    # at most one; a hand-built run carrying
    # several gets the first usable one in sorted
    # order, re-validated here to the allowlisted
    # keyword — a multiple or hostile kind is
    # never emitted, while ``normal``, ``text``,
    # ``emoji``, and ``unicode`` are each emitted
    # as stated (``initial`` stating ``normal``
    # again), so no CSS text from the book reaches
    # the page.
    emoji_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("font-variant-emoji:")
        for setting in [
            normalize_font_variant_emoji(
                entry[len("font-variant-emoji:"):])]
        if setting)
    if emoji_settings:
        escaped = (
            '<span style="font-variant-emoji: '
            f'{emoji_settings[0]}">{escaped}</span>')
    # A stated text-rendering setting is shown
    # the same way, as the one fixed
    # ``text-rendering`` declaration it names, and
    # the small caps, the figures, the letter
    # joining, the position, the East Asian
    # forms, the alternate forms, the letter-pair
    # spacing, the justified-line spreading, the
    # CJK line breaking, the hanging punctuation,
    # the faked-face permission, the line
    # wrapping, the size-adjusted glyph shapes,
    # the text-or-emoji presentation, and the
    # speed-or-legibility hint compose as the
    # book stated them. Extraction states at most
    # one; a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to the allowlisted
    # keyword in canonical camelCase however it
    # was cased — a multiple or hostile kind is
    # never emitted, while ``auto`` (the explicit
    # reset), ``optimizeSpeed``,
    # ``optimizeLegibility``, and
    # ``geometricPrecision`` are each emitted as
    # stated, so no CSS text from the book
    # reaches the page.
    rendering_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-rendering:")
        for setting in [
            normalize_text_rendering(
                entry[len("text-rendering:"):])]
        if setting)
    if rendering_settings:
        escaped = (
            '<span style="text-rendering: '
            f'{rendering_settings[0]}">{escaped}</span>')
    # A stated ruby position is shown the same
    # way, as the one fixed ``ruby-position``
    # declaration it names, and the small caps,
    # the figures, the letter joining, the
    # position, the East Asian forms, the
    # alternate forms, the letter-pair spacing,
    # the justified-line spreading, the CJK line
    # breaking, the hanging punctuation, the
    # faked-face permission, the line wrapping,
    # the size-adjusted glyph shapes, the
    # text-or-emoji presentation, the
    # speed-or-legibility hint, and the ruby
    # annotation's place compose as the book
    # stated them. Extraction states at most one;
    # a hand-built run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to the allowlisted
    # keyword or keyword pair in canonical order
    # however it was ordered or cased — a
    # multiple or hostile kind is never emitted,
    # while ``under``, ``inter-character``, and
    # each ``over``/``under`` plus
    # ``left``/``right`` pair are emitted as
    # stated; ``over`` alone is the initial
    # position and needs no declaration, so a
    # forged ``over``/``initial`` marker emits
    # nothing either, and no CSS text from the
    # book reaches the page. Inside a rebuilt
    # ruby group the declaration rides the
    # ``<ruby>`` element itself instead (see
    # ``_segments_html``), where it places the
    # annotation, so the parts suppress theirs.
    if not suppress_ruby_position:
        ruby_settings = sorted(
            setting for entry in (emphasis
                                  if isinstance(
                                      emphasis,
                                      (set, frozenset, list,
                                       tuple))
                                  else ())
            if isinstance(entry, str)
            and entry.startswith("ruby-position:")
            for setting in [
                normalize_ruby_position(
                    entry[len("ruby-position:"):])]
            if setting and setting != "over")
        if ruby_settings:
            escaped = (
                '<span style="ruby-position: '
                f'{ruby_settings[0]}">{escaped}</span>')
    # A stated ruby alignment is shown the same
    # way, as the one fixed ``ruby-align``
    # declaration it names, composing with the
    # ruby position and every other stated
    # setting as the book stated them.
    # Extraction states at most one; a hand-built
    # run carrying several gets the first usable
    # one in sorted order, re-validated here to
    # the allowlisted keyword however it was
    # cased — a multiple or hostile kind is never
    # emitted, while ``start``, ``center``, and
    # ``space-between`` are emitted as stated;
    # ``space-around`` is the initial alignment
    # and needs no declaration, so a forged
    # ``space-around``/``initial`` marker emits
    # nothing either, and no CSS text from the
    # book reaches the page. Inside a rebuilt
    # ruby group the declaration rides the
    # ``<ruby>`` element itself instead (see
    # ``_segments_html``), where it spreads the
    # annotation, so the parts suppress theirs.
    if not suppress_ruby_align:
        ruby_align_settings = sorted(
            setting for entry in (emphasis
                                  if isinstance(
                                      emphasis,
                                      (set, frozenset, list,
                                       tuple))
                                  else ())
            if isinstance(entry, str)
            and entry.startswith("ruby-align:")
            for setting in [
                normalize_ruby_align(
                    entry[len("ruby-align:"):])]
            if setting and setting != "space-around")
        if ruby_align_settings:
            escaped = (
                '<span style="ruby-align: '
                f'{ruby_align_settings[0]}">'
                f'{escaped}</span>')
    # A stated ruby overhang is shown the same
    # way, as the one fixed ``ruby-overhang``
    # declaration it names, composing with the
    # ruby position, the ruby alignment, and
    # every other stated setting as the book
    # stated them. Extraction states at most
    # one; a hand-built run carrying several
    # gets the first usable one in sorted
    # order, re-validated here to the
    # allowlisted keyword however it was cased
    # — a multiple or hostile kind is never
    # emitted, while ``none`` is emitted as
    # stated; ``auto`` is the initial value and
    # needs no declaration, so a forged
    # ``auto``/``initial`` marker emits nothing
    # either, and no CSS text from the book
    # reaches the page. Inside a rebuilt ruby
    # group the declaration rides the
    # ``<ruby>`` element itself instead (see
    # ``_segments_html``), where it bounds the
    # annotation, so the parts suppress theirs.
    if not suppress_ruby_overhang:
        ruby_overhang_settings = sorted(
            setting for entry in (emphasis
                                  if isinstance(
                                      emphasis,
                                      (set, frozenset, list,
                                       tuple))
                                  else ())
            if isinstance(entry, str)
            and entry.startswith("ruby-overhang:")
            for setting in [
                normalize_ruby_overhang(
                    entry[len("ruby-overhang:"):])]
            if setting and setting != "auto")
        if ruby_overhang_settings:
            escaped = (
                '<span style="ruby-overhang: '
                f'{ruby_overhang_settings[0]}">'
                f'{escaped}</span>')
    # A stated ruby merge is shown the same
    # way, as the one fixed ``ruby-merge``
    # declaration it names, composing with the
    # ruby position, the ruby alignment, the
    # ruby overhang, and every other stated
    # setting as the book stated them.
    # Extraction states at most one; a
    # hand-built run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to the allowlisted
    # keyword however it was cased — a
    # multiple or hostile kind is never
    # emitted, while ``separate``/``collapse``
    # are emitted as stated; ``auto`` is the
    # initial value and needs no declaration,
    # so a forged ``auto``/``initial`` marker
    # emits nothing either, and no CSS text
    # from the book reaches the page. Inside a
    # rebuilt ruby group the declaration rides
    # the ``<ruby>`` element itself instead
    # (see ``_segments_html``), where it
    # groups the annotation, so the parts
    # suppress theirs.
    if not suppress_ruby_merge:
        ruby_merge_settings = sorted(
            setting for entry in (emphasis
                                  if isinstance(
                                      emphasis,
                                      (set, frozenset, list,
                                       tuple))
                                  else ())
            if isinstance(entry, str)
            and entry.startswith("ruby-merge:")
            for setting in [
                normalize_ruby_merge(
                    entry[len("ruby-merge:"):])]
            if setting and setting != "auto")
        if ruby_merge_settings:
            escaped = (
                '<span style="ruby-merge: '
                f'{ruby_merge_settings[0]}">'
                f'{escaped}</span>')
    # A stated tab size is shown the same way,
    # as the one fixed ``tab-size`` declaration
    # it names, composing with every other stated
    # setting as the book stated them. Extraction
    # states at most one; a hand-built run
    # carrying several gets the first usable one
    # in sorted order, re-validated here to the
    # canonical bounded number/length however it
    # was cased — a multiple or hostile kind is
    # never emitted, while each bounded size is
    # emitted as stated; ``8`` is the initial
    # size and needs no declaration, so a forged
    # ``8``/``normal``/``initial`` marker emits
    # nothing either, and no CSS text from the
    # book reaches the page. It only widens or
    # narrows tab characters the words carry.
    tab_size_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("tab-size:")
        for setting in [
            normalize_tab_size(
                entry[len("tab-size:"):])]
        if setting and setting != "8")
    if tab_size_settings:
        escaped = (
            '<span style="tab-size: '
            f'{tab_size_settings[0]}">'
            f'{escaped}</span>')
    # A stated caption side is shown the same
    # way, as the one fixed ``caption-side``
    # declaration it names, composing with every
    # other stated setting as the book stated
    # them. Extraction states at most one; a
    # hand-built run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to the allowlisted side
    # however it was cased — a multiple or
    # hostile kind is never emitted; ``top`` is
    # the initial side and needs no declaration,
    # so a forged ``top``/``initial`` marker
    # emits nothing either, and no CSS text from
    # the book reaches the page. It only places a
    # table caption the book states; this reader
    # rebuilds a caption as a paragraph outside
    # the table grid, so the declaration does
    # not move it in the current layout.
    caption_side_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("caption-side:")
        for setting in [
            normalize_caption_side(
                entry[len("caption-side:"):])]
        if setting and setting != "top")
    if caption_side_settings:
        escaped = (
            '<span style="caption-side: '
            f'{caption_side_settings[0]}">'
            f'{escaped}</span>')
    # A stated empty-cells value is shown the
    # same way, as the one fixed ``empty-cells``
    # declaration it names, composing with every
    # other stated setting as the book stated
    # them. Extraction states at most one; a
    # hand-built run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to the allowlisted value
    # however it was cased — a multiple or
    # hostile kind is never emitted; ``show`` is
    # the initial value and needs no declaration,
    # so a forged ``show``/``initial`` marker
    # emits nothing either, and no CSS text from
    # the book reaches the page. It only governs
    # empty table cells the book states; an
    # empty cell carries no run of words for it
    # to ride on, so the declaration does not
    # hide any cell's borders or background in
    # the current layout.
    empty_cells_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("empty-cells:")
        for setting in [
            normalize_empty_cells(
                entry[len("empty-cells:"):])]
        if setting and setting != "show")
    if empty_cells_settings:
        escaped = (
            '<span style="empty-cells: '
            f'{empty_cells_settings[0]}">'
            f'{escaped}</span>')
    # A stated border-collapse value is shown
    # the same way, as the one fixed
    # ``border-collapse`` declaration it names,
    # composing with every other stated setting
    # as the book stated them. Extraction
    # states at most one; a hand-built run
    # carrying several gets the first usable
    # one in sorted order, re-validated here to
    # the allowlisted value however it was
    # cased — a multiple or hostile kind is
    # never emitted; ``separate`` is the
    # initial value and needs no declaration,
    # so a forged ``separate``/``initial``
    # marker emits nothing either, and no CSS
    # text from the book reaches the page. It
    # only governs table cell borders the book
    # states; this reader's own table layout
    # collapses borders by default and the
    # declaration rides on the run's span, so a
    # stated ``separate`` does not separate the
    # table's borders in the current layout.
    border_collapse_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("border-collapse:")
        for setting in [
            normalize_border_collapse(
                entry[len("border-collapse:"):])]
        if setting and setting != "separate")
    if border_collapse_settings:
        escaped = (
            '<span style="border-collapse: '
            f'{border_collapse_settings[0]}">'
            f'{escaped}</span>')
    # A stated table-layout value is shown the
    # same way, as the one fixed
    # ``table-layout`` declaration it names,
    # composing with every other stated setting
    # as the book stated them. Extraction
    # states at most one; a hand-built run
    # carrying several gets the first usable
    # one in sorted order, re-validated here to
    # the allowlisted value however it was
    # cased — a multiple or hostile kind is
    # never emitted; ``auto`` is the initial
    # value and needs no declaration, so a
    # forged ``auto``/``initial`` marker emits
    # nothing either, and no CSS text from the
    # book reaches the page. This reader
    # rebuilds tables in its own grid and the
    # declaration rides on the run's span, so a
    # stated ``fixed`` only governs column
    # sizing where the browser applies it to
    # the rebuilt table, and does not by
    # itself size that table's columns in the
    # current layout.
    table_layout_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("table-layout:")
        for setting in [
            normalize_table_layout(
                entry[len("table-layout:"):])]
        if setting and setting != "auto")
    if table_layout_settings:
        escaped = (
            '<span style="table-layout: '
            f'{table_layout_settings[0]}">'
            f'{escaped}</span>')
    # A stated border spacing is shown the
    # same way, as the one fixed
    # ``border-spacing`` declaration it names,
    # composing with every other stated
    # setting as the book stated them.
    # Extraction states at most one; a
    # hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to the canonical
    # bounded length or pair however it was
    # cased — a multiple or hostile kind is
    # never emitted; ``0`` is the initial
    # value and needs no declaration, so a
    # forged ``0``/``initial`` marker emits
    # nothing either, and no CSS text from
    # the book reaches the page. It only
    # spaces table cell borders the book
    # states; this reader rebuilds tables
    # with ``border-collapse: collapse`` by
    # default, where spacing has no effect,
    # and the declaration rides on the run's
    # span, so it does not space the rebuilt
    # table's cells in the current layout.
    border_spacing_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("border-spacing:")
        for setting in [
            normalize_border_spacing(
                entry[len("border-spacing:"):])]
        if setting and setting != "0")
    if border_spacing_settings:
        escaped = (
            '<span style="border-spacing: '
            f'{border_spacing_settings[0]}">'
            f'{escaped}</span>')
    # A stated list-style-position value is
    # shown the same way, as the one fixed
    # ``list-style-position:inside``
    # declaration — the only value that can
    # ride — composing with every other
    # stated setting as the book stated them.
    # Extraction states at most one; a
    # hand-built run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to the allowlisted
    # value however it was cased — a multiple
    # or hostile kind is never emitted;
    # ``outside`` is the initial value and
    # needs no declaration, so a forged
    # ``outside``/``initial`` marker emits
    # nothing either, and no CSS text from the
    # book reaches the page. It only positions
    # a marker the book states; this reader
    # rebuilds lists in its own markup and the
    # declaration rides on the run's span, so
    # it may not move the rebuilt marker in
    # the current layout.
    list_style_position_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("list-style-position:")
        for setting in [
            normalize_list_style_position(
                entry[len("list-style-position:"):])]
        if setting and setting != "outside")
    if list_style_position_settings:
        escaped = (
            '<span style="list-style-position:inside">'
            f'{escaped}</span>')
    # A stated text-overflow value is shown
    # the same way, as the one fixed
    # ``text-overflow:ellipsis`` declaration
    # — the only value that can ride —
    # composing with every other stated
    # setting as the book stated them.
    # Extraction states at most one; a
    # hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to the allowlisted
    # value however it was cased — a
    # multiple, quoted-string, or hostile
    # kind is never emitted, so the book's
    # own truncation string never reaches
    # the page; ``clip`` is the initial
    # value and needs no declaration, so a
    # forged ``clip``/``initial`` marker
    # emits nothing either, and no CSS text
    # from the book reaches the page. The
    # value only has visual effect when
    # content overflows a non-wrapping box,
    # which this reader's rebuilt wrapping
    # layout generally does not produce, so
    # it may not visibly truncate anything;
    # no truncation is invented.
    text_overflow_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-overflow:")
        for setting in [
            normalize_text_overflow(
                entry[len("text-overflow:"):])]
        if setting and setting != "clip")
    if text_overflow_settings:
        escaped = (
            '<span style="text-overflow:ellipsis">'
            f'{escaped}</span>')
    # A stated font-size-adjust value is
    # shown the same way, as the one fixed
    # ``font-size-adjust`` declaration it
    # names, composing with every other
    # stated setting as the book stated
    # them. Extraction states at most one;
    # a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to the canonical
    # bounded number (0 to 2) or
    # ``from-font`` however it was cased or
    # padded — a multiple, metric-named, or
    # hostile kind is never emitted, while
    # each bounded value is emitted as
    # stated; ``none`` is the initial value
    # and needs no declaration, so a forged
    # ``none``/``initial`` marker emits
    # nothing either, and no CSS text from
    # the book reaches the page. It only
    # scales a fallback font the browser
    # substitutes, so where the browser
    # lacks support for it (``from-font`` is
    # the newer value) or the stated ratio
    # already matches the font in use, it
    # changes nothing shown; no font is
    # invented or kept.
    font_size_adjust_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("font-size-adjust:")
        for setting in [
            normalize_font_size_adjust(
                entry[len("font-size-adjust:"):])]
        if setting and setting != "none")
    if font_size_adjust_settings:
        escaped = (
            '<span style="font-size-adjust: '
            f'{font_size_adjust_settings[0]}">'
            f'{escaped}</span>')
    # A stated text-spacing-trim value is
    # shown the same way, as the one fixed
    # ``text-spacing-trim`` declaration it
    # names, composing with every other
    # stated setting as the book stated
    # them. Extraction states at most one;
    # a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to the one
    # allowlisted keyword, lowercase
    # however it was cased or padded — a
    # multiple or hostile kind is never
    # emitted, while each allowlisted value
    # is emitted as stated; ``normal`` is
    # the initial value and rides as
    # stated, so a forged ``initial``
    # marker emits that same ``normal``,
    # and no CSS text from the book reaches
    # the page. It only governs the spacing
    # around CJK fullwidth punctuation, so
    # elsewhere — and in a browser without
    # support for the property — it changes
    # nothing shown.
    text_spacing_trim_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-spacing-trim:")
        for setting in [
            normalize_text_spacing_trim(
                entry[len("text-spacing-trim:"):])]
        if setting)
    if text_spacing_trim_settings:
        escaped = (
            '<span style="text-spacing-trim: '
            f'{text_spacing_trim_settings[0]}">'
            f'{escaped}</span>')
    # A stated text-autospace value is
    # shown the same way, as the one fixed
    # ``text-autospace`` declaration it
    # names, composing with every other
    # stated setting as the book stated
    # them. Extraction states at most one;
    # a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to ``no-autospace``
    # or the allowlisted tokens in
    # canonical order, lowercase however
    # they were ordered, cased, or padded
    # — a token twice, ``normal`` or
    # ``no-autospace`` beside another
    # token, and a hostile kind are never
    # emitted, while each allowlisted
    # value is emitted as stated;
    # ``normal`` is the initial value and
    # needs no declaration, so a forged
    # ``normal``/``initial`` marker emits
    # nothing either, and no CSS text from
    # the book reaches the page. It only
    # governs the spacing between CJK
    # ideographs and neighbouring Latin
    # letters, digits, or punctuation, so
    # elsewhere — and in a browser without
    # support for the property — it
    # changes nothing shown.
    text_autospace_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-autospace:")
        for setting in [
            normalize_text_autospace(
                entry[len("text-autospace:"):])]
        if setting and setting != "normal")
    if text_autospace_settings:
        escaped = (
            '<span style="text-autospace: '
            f'{text_autospace_settings[0]}">'
            f'{escaped}</span>')
    # A stated unicode-bidi value is
    # shown the same way, as the one fixed
    # ``unicode-bidi`` declaration it
    # names, composing with every other
    # stated setting as the book stated
    # them. Extraction states at most one;
    # a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to one allowlisted
    # keyword, lowercase however it was
    # cased or padded — a keyword beside
    # another, a keyword twice, and a
    # hostile kind are never emitted,
    # while each allowlisted value is
    # emitted as stated; ``normal`` is
    # the initial value and needs no
    # declaration, so a forged
    # ``normal``/``initial``/``unset``
    # marker emits nothing either, and no
    # CSS text from the book reaches the
    # page. It only governs the
    # bidirectional ordering of
    # mixed-direction text, so in
    # single-direction text it changes
    # nothing shown.
    unicode_bidi_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("unicode-bidi:")
        for setting in [
            normalize_unicode_bidi(
                entry[len("unicode-bidi:"):])]
        if setting and setting != "normal")
    if unicode_bidi_settings:
        escaped = (
            '<span style="unicode-bidi: '
            f'{unicode_bidi_settings[0]}">'
            f'{escaped}</span>')
    # A stated image-rendering value is
    # shown the same way, as the one fixed
    # ``image-rendering`` declaration it
    # names, composing with every other
    # stated setting as the book stated
    # them. Extraction states at most one;
    # a hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to one allowlisted
    # keyword, lowercase however it was
    # cased or padded — a keyword beside
    # another, a keyword twice, and a
    # hostile kind are never emitted,
    # while each allowlisted value is
    # emitted as stated, ``auto`` — the
    # initial value a stated ``initial``
    # also states — included, and no CSS
    # text from the book reaches the
    # page. The declaration on the run
    # carries the inherited value; where
    # it takes effect is the image
    # itself, stamped at extraction and
    # emitted on the ``<img>`` (see
    # ``_image_style``). It only governs
    # how the browser scales images the
    # reader already renders — no image
    # is invented or upscaled here — so
    # at an image's own size it changes
    # nothing shown.
    image_rendering_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("image-rendering:")
        for setting in [
            normalize_image_rendering(
                entry[len("image-rendering:"):])]
        if setting)
    if image_rendering_settings:
        escaped = (
            '<span style="image-rendering: '
            f'{image_rendering_settings[0]}">'
            f'{escaped}</span>')
    # A stated object-fit value is shown
    # the same way, as the one fixed
    # ``object-fit`` declaration it names,
    # composing with every other stated
    # setting as the book stated them.
    # Extraction states at most one; a
    # hand-built run carrying several gets
    # the first usable one in sorted order,
    # re-validated here to one allowlisted
    # keyword, lowercase however it was
    # cased or padded — a keyword beside
    # another, a keyword twice, and a
    # hostile kind are never emitted,
    # while each allowlisted value is
    # emitted as stated, ``fill`` — the
    # initial value a stated ``initial``
    # also states — included, and no CSS
    # text from the book reaches the page.
    # The declaration on the run carries
    # the value stated for the passage;
    # where it takes effect is the image
    # itself, stamped at extraction and
    # emitted on the ``<img>`` (see
    # ``_image_style``). It only governs
    # how the browser fits images the
    # reader already renders into their
    # box — no image is invented or
    # cropped here — so where the box
    # follows the image's own size and
    # shape it changes nothing shown.
    object_fit_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("object-fit:")
        for setting in [
            normalize_object_fit(
                entry[len("object-fit:"):])]
        if setting)
    if object_fit_settings:
        escaped = (
            '<span style="object-fit: '
            f'{object_fit_settings[0]}">'
            f'{escaped}</span>')
    # A stated object-position value is
    # shown the same way, as the one
    # fixed ``object-position``
    # declaration it names, composing
    # with every other stated setting as
    # the book stated them. Extraction
    # states at most one; a hand-built
    # run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to its canonical
    # form, lowercase however it was
    # cased or padded — lengths, the
    # offset forms, a keyword twice or
    # beside its opposite, and a hostile
    # kind are never emitted, while each
    # canonical placing is emitted as
    # stated, ``50% 50%`` — the initial
    # value a stated ``initial`` also
    # states — included, and no CSS
    # text from the book reaches the
    # page. The declaration on the run
    # carries the value stated for the
    # passage; where it takes effect is
    # the image itself, stamped at
    # extraction and emitted on the
    # ``<img>`` (see ``_image_style``).
    # It only governs where the browser
    # places images the reader already
    # renders inside their box — it
    # matters when ``object-fit`` crops
    # or letterboxes, and no image is
    # invented or cropped here — so at
    # an image's natural size it may
    # change nothing shown.
    object_position_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("object-position:")
        for setting in [
            normalize_object_position(
                entry[len("object-position:"):])]
        if setting)
    if object_position_settings:
        escaped = (
            '<span style="object-position: '
            f'{object_position_settings[0]}">'
            f'{escaped}</span>')
    # A stated aspect-ratio value is
    # shown the same way, as the one
    # fixed ``aspect-ratio``
    # declaration it names, composing
    # with every other stated setting as
    # the book stated them. Extraction
    # states at most one; a hand-built
    # run carrying several gets the
    # first usable one in sorted order,
    # re-validated here to its canonical
    # form, lowercase however it was
    # cased or padded — a ratio stated
    # twice, ``auto`` twice or beside
    # anything but one ratio, a zero,
    # negative, or out-of-bounds side or
    # quotient, and a hostile kind are
    # never emitted, while each
    # canonical shape is emitted as
    # stated, ``auto`` — the initial
    # value a stated ``initial`` also
    # states — included, and no CSS
    # text from the book reaches the
    # page. The declaration on the run
    # carries the value stated for the
    # passage; where it takes effect is
    # the image itself, stamped at
    # extraction and emitted on the
    # ``<img>`` (see ``_image_style``).
    # It only governs the shape of the
    # box of images and passages the
    # reader already renders — no image
    # is invented or resized here, and
    # the container box itself is not
    # recreated — so where the box
    # follows the image's own size and
    # shape it may change nothing shown.
    aspect_ratio_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("aspect-ratio:")
        for setting in [
            normalize_aspect_ratio(
                entry[len("aspect-ratio:"):])]
        if setting)
    if aspect_ratio_settings:
        escaped = (
            '<span style="aspect-ratio: '
            f'{aspect_ratio_settings[0]}">'
            f'{escaped}</span>')
    # A stated image-orientation value
    # is shown the same way, as the
    # one fixed ``image-orientation``
    # declaration it names, composing
    # with every other stated setting
    # as the book stated them.
    # Extraction states at most one; a
    # hand-built run carrying several
    # gets the first usable one in
    # sorted order, re-validated here
    # to one allowlisted keyword,
    # lowercase however it was cased
    # or padded — the deprecated
    # angle and flip forms, a keyword
    # beside another, a keyword twice,
    # and a hostile kind are never
    # emitted, while each allowlisted
    # value is emitted as stated,
    # ``from-image`` — the initial
    # value a stated ``initial`` also
    # states — included, and no CSS
    # text from the book reaches the
    # page. The declaration on the run
    # carries the value stated for the
    # passage; where it takes effect
    # is the image itself, stamped at
    # extraction and emitted on the
    # ``<img>`` (see ``_image_style``).
    # It only governs whether the
    # browser applies EXIF orientation
    # to images the reader already
    # renders — no image is invented
    # or rotated here — so an image
    # without EXIF orientation
    # metadata is unaffected.
    image_orientation_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("image-orientation:")
        for setting in [
            normalize_image_orientation(
                entry[len("image-orientation:"):])]
        if setting)
    if image_orientation_settings:
        escaped = (
            '<span style="image-orientation: '
            f'{image_orientation_settings[0]}">'
            f'{escaped}</span>')
    # A stated box-sizing value is
    # shown the same way, as the one
    # fixed ``box-sizing`` declaration
    # it names, composing with every
    # other stated setting as the book
    # stated them. Extraction states
    # at most one; a hand-built run
    # carrying several gets the first
    # usable one in sorted order,
    # re-validated here to one
    # allowlisted keyword, lowercase
    # however it was cased or padded —
    # a keyword beside another, a
    # keyword twice, and a hostile
    # kind are never emitted, while
    # each allowlisted value is
    # emitted as stated,
    # ``content-box`` — the initial
    # value a stated ``initial`` also
    # states — included, and no CSS
    # text from the book reaches the
    # page. The declaration on the run
    # carries the value stated for the
    # passage; where it also takes
    # effect is the image itself,
    # stamped at extraction and
    # emitted on the ``<img>`` (see
    # ``_image_style``). It only
    # governs how a stated width or
    # height is counted for boxes the
    # reader already renders with
    # width, border, or padding — no
    # box, width, border, or padding
    # is invented here, and the
    # container box itself is not
    # recreated — so where a box
    # states no width or height, or
    # has no padding or border to
    # count, it may change nothing
    # shown.
    box_sizing_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("box-sizing:")
        for setting in [
            normalize_box_sizing(
                entry[len("box-sizing:"):])]
        if setting)
    if box_sizing_settings:
        escaped = (
            '<span style="box-sizing: '
            f'{box_sizing_settings[0]}">'
            f'{escaped}</span>')
    # A stated text-size-adjust value
    # is shown the same way, as the
    # one fixed ``text-size-adjust``
    # declaration it names, composing
    # with every other stated setting
    # as the book stated them.
    # Extraction states at most one;
    # a hand-built run carrying
    # several gets the first usable
    # one in sorted order,
    # re-validated here to ``none``,
    # ``auto``, or the canonical
    # bounded percentage (0% to
    # 1000%), lowercase however it
    # was cased or padded — a value
    # beside another, a value twice,
    # and a hostile kind are never
    # emitted, while each bounded
    # value is emitted as stated,
    # ``auto`` — the initial value a
    # stated ``initial`` also states —
    # included, and no CSS text from
    # the book reaches the page. It
    # only governs mobile text
    # autosizing — no size is
    # invented here — so on a desktop
    # browser, which may ignore the
    # property, and where no
    # autosizing happens, it changes
    # nothing shown. Only the
    # unprefixed declaration is
    # emitted.
    text_size_adjust_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("text-size-adjust:")
        for setting in [
            normalize_text_size_adjust(
                entry[len("text-size-adjust:"):])]
        if setting)
    if text_size_adjust_settings:
        escaped = (
            '<span style="text-size-adjust: '
            f'{text_size_adjust_settings[0]}">'
            f'{escaped}</span>')
    # A stated quotes value is shown
    # the same way, as the one fixed
    # ``quotes`` declaration its
    # canonical marks name, composing
    # with every other stated setting
    # as the book stated them — the
    # span wraps the run and any
    # ``<q>`` it carries, and
    # ``quotes`` inherits into that
    # ``<q>``, whose marks it sets.
    # Extraction states at most one; a
    # hand-built run carrying several
    # gets the first usable one in
    # sorted order, re-validated here
    # to ``none``, ``auto``, or one to
    # four pairs of marks from the
    # fixed quotation-character set,
    # joined by ``|`` — a mark outside
    # the set, an empty or longer
    # mark, an odd count or a fifth
    # pair, the book's quoted CSS
    # text, and a hostile kind are
    # never emitted, while each
    # allowlisted value is emitted as
    # stated, ``auto`` — the initial
    # value a stated ``initial`` also
    # states — included, and no CSS
    # text from the book reaches the
    # page: the declaration is rebuilt
    # from the marks alone, each mark
    # double-quoted (the delimiters
    # written as ``&quot;`` so they
    # sit inside the style attribute),
    # single-quoted when the mark is
    # itself a straight double quote,
    # and with that quote escaped
    # when a two-character mark holds
    # both straight quotes. It only
    # governs the marks a ``<q>``
    # shows — marks typed into the
    # text itself are the text — so
    # where a passage holds no
    # ``<q>``, it changes nothing
    # shown.
    quotes_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith("quotes:")
        for setting in [
            normalize_quotes(
                entry[len("quotes:"):])]
        if setting)
    if quotes_settings:
        setting = quotes_settings[0]
        if setting in ("none", "auto"):
            shown = setting
        else:
            shown = " ".join(
                f"&quot;{mark}&quot;"
                if '"' not in mark
                else f"'{mark}'"
                if "'" not in mark
                else "&quot;" + mark.replace(
                    '"', "\\&quot;") + "&quot;"
                for mark in setting.split("|"))
        escaped = (
            '<span style="quotes: '
            f'{shown}">'
            f'{escaped}</span>')
    # A stated forced-color-adjust value
    # is shown the same way, as the one
    # fixed ``forced-color-adjust``
    # declaration its allowlisted
    # keyword names, composing with
    # every other stated setting as the
    # book stated them — the span wraps
    # the run, and the property inherits
    # into anything it carries.
    # Extraction states at most one; a
    # hand-built run carrying several
    # gets the first usable one in
    # sorted order, re-validated here to
    # ``auto`` or ``none``, lowercase
    # however it was cased or padded — a
    # keyword beside another, a keyword
    # twice, the newer
    # ``preserve-parent-color`` keyword,
    # and a hostile kind are never
    # emitted, while each allowlisted
    # value is emitted as stated,
    # ``auto`` — the initial value a
    # stated ``initial`` also states —
    # included, and no CSS text from the
    # book reaches the page. It only
    # governs repainting in a forced-
    # colours mode — no colour is
    # invented here beyond what the
    # passage already states — so where
    # no forced-colours mode is active,
    # and in a browser without support
    # for the property, it changes
    # nothing shown.
    forced_color_adjust_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith(
            "forced-color-adjust:")
        for setting in [
            normalize_forced_color_adjust(
                entry[len(
                    "forced-color-adjust:"):])]
        if setting)
    if forced_color_adjust_settings:
        escaped = (
            '<span style="forced-color-adjust: '
            f'{forced_color_adjust_settings[0]}">'
            f'{escaped}</span>')
    # A stated print-color-adjust value
    # is shown the same way, as the one
    # fixed ``print-color-adjust``
    # declaration its allowlisted
    # keyword names, composing with
    # every other stated setting as the
    # book stated them — the span wraps
    # the run, and the property does
    # not inherit, so it governs the
    # run's own box alone.
    # Extraction states at most one; a
    # hand-built run carrying several
    # gets the first usable one in
    # sorted order, re-validated here to
    # ``auto``, ``economy``, or
    # ``exact``, lowercase however it
    # was cased or padded — a keyword
    # beside another, a keyword twice,
    # and a hostile kind are never
    # emitted, while each allowlisted
    # value is emitted as stated,
    # ``auto`` — the initial value a
    # stated ``initial``/``unset`` also
    # states, as the property does not
    # inherit — included, and no CSS
    # text from the book reaches the
    # page. It only governs color
    # adjustment when printing or
    # exporting to PDF — no color is
    # invented here beyond what the
    # passage already states, and the
    # reader's own print rules still
    # force black text on a
    # transparent background, which
    # ``exact`` does not undo — so on
    # screen, and in a browser without
    # support for the property, it
    # changes nothing shown.
    print_color_adjust_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith(
            "print-color-adjust:")
        for setting in [
            normalize_print_color_adjust(
                entry[len(
                    "print-color-adjust:"):])]
        if setting)
    if print_color_adjust_settings:
        escaped = (
            '<span style="print-color-adjust: '
            f'{print_color_adjust_settings[0]}">'
            f'{escaped}</span>')
    # A stated accent-color value is
    # shown the same way, as the one
    # fixed ``accent-color``
    # declaration its allowlisted
    # value names, composing with
    # every other stated setting as
    # the book stated them — the
    # span wraps the run, and the
    # property inherits, so it
    # governs the form controls
    # inside the run. Extraction
    # states at most one; a
    # hand-built run carrying
    # several gets the first usable
    # one in sorted order,
    # re-validated here to ``auto``
    # or one allowlisted colour, an
    # allowlisted named colour,
    # ``currentcolor``, or lowercase
    # ``#rrggbb``, however it was
    # cased or padded — a colour
    # beside another word, a colour
    # twice, ``transparent``, and a
    # hostile kind are never
    # emitted, while each
    # allowlisted value is emitted
    # as stated, ``auto`` — the
    # initial value a stated
    # ``initial`` also states —
    # included, and no CSS text
    # from the book reaches the
    # page. It only colours form
    # controls and progress bars
    # rendered inside the passage —
    # no colour is invented here
    # beyond what the book states,
    # and the reader's own controls
    # outside the passage are
    # unaffected — so where the
    # passage holds no such
    # control, and in a browser
    # without support for the
    # property, it changes nothing
    # shown.
    accent_color_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith(
            "accent-color:")
        for setting in [
            normalize_accent_color(
                entry[len(
                    "accent-color:"):])]
        if setting)
    if accent_color_settings:
        escaped = (
            '<span style="accent-color: '
            f'{accent_color_settings[0]}">'
            f'{escaped}</span>')
    # A stated color-scheme value is
    # shown the same way, as the one
    # fixed ``color-scheme``
    # declaration its allowlisted
    # value names, composing with
    # every other stated setting as
    # the book stated them — the
    # span wraps the run, and the
    # property inherits, so it
    # governs the browser-drawn
    # parts inside the run.
    # Extraction states at most one;
    # a hand-built run carrying
    # several gets the first usable
    # one in sorted order,
    # re-validated here to one
    # allowlisted value, ``normal``,
    # ``light``, ``dark``, ``light
    # dark``, ``dark light``,
    # ``only light``, or ``only
    # dark``, however it was cased
    # or spaced — a custom scheme
    # name, ``only`` alone or beside
    # both schemes, a scheme twice,
    # ``normal`` beside another
    # word, and a hostile kind are
    # never emitted, while each
    # allowlisted value is emitted
    # as stated, ``normal`` — the
    # initial value a stated
    # ``initial`` also states —
    # included, and no CSS text
    # from the book reaches the
    # page. It only tells the
    # browser which scheme to draw
    # the browser-drawn parts
    # inside the passage in — form
    # controls and system colours —
    # it does not itself recolour
    # the book's text or
    # background, no scheme is
    # invented here beyond what the
    # book states, and the reader's
    # own controls and theme
    # outside the passage are
    # unaffected — so where the
    # passage holds no such part,
    # and in a browser without
    # support for the property, it
    # changes nothing shown.
    color_scheme_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith(
            "color-scheme:")
        for setting in [
            normalize_color_scheme(
                entry[len(
                    "color-scheme:"):])]
        if setting)
    if color_scheme_settings:
        escaped = (
            '<span style="color-scheme: '
            f'{color_scheme_settings[0]}">'
            f'{escaped}</span>')
    # A stated caret-color value is
    # shown the same way, as the one
    # fixed ``caret-color``
    # declaration its allowlisted
    # value names, composing with
    # every other stated setting as
    # the book stated them — the
    # span wraps the run, and the
    # property inherits, so it
    # governs the text cursor in
    # the editable fields inside
    # the run. Extraction states
    # at most one; a hand-built run
    # carrying several gets the
    # first usable one in sorted
    # order, re-validated here to
    # ``auto`` or one allowlisted
    # colour, an allowlisted named
    # colour, ``currentcolor``, or
    # lowercase ``#rrggbb``,
    # however it was cased or
    # padded — a colour beside
    # another word, a colour
    # twice, ``transparent``, and a
    # hostile kind are never
    # emitted, while each
    # allowlisted value is emitted
    # as stated, ``auto`` — the
    # initial value a stated
    # ``initial`` also states —
    # included, and no CSS text
    # from the book reaches the
    # page. It only colours the
    # text cursor in editable
    # fields rendered inside the
    # passage — no colour is
    # invented here beyond what
    # the book states, and the
    # reader's own fields outside
    # the passage are unaffected
    # — so where the passage holds
    # no editable field, and in a
    # browser without support for
    # the property, it changes
    # nothing shown.
    caret_color_settings = sorted(
        setting for entry in (emphasis
                              if isinstance(
                                  emphasis,
                                  (set, frozenset, list,
                                   tuple))
                              else ())
        if isinstance(entry, str)
        and entry.startswith(
            "caret-color:")
        for setting in [
            normalize_caret_color(
                entry[len(
                    "caret-color:"):])]
        if setting)
    if caret_color_settings:
        escaped = (
            '<span style="caret-color: '
            f'{caret_color_settings[0]}">'
            f'{escaped}</span>')
    # Stated letter spacing is shown at one fixed spacing: the
    # book's stated length never reaches the page, only that
    # the words are spaced.
    if "spaced" in kinds:
        escaped = (f'<span style="letter-spacing: .15em">'
                   f"{escaped}</span>")
    # Stated word spacing is shown the same way, at one fixed
    # gap between words; the book's stated length never
    # reaches the page.
    if "word-spaced" in kinds:
        escaped = (f'<span style="word-spacing: .35em">'
                   f"{escaped}</span>")
    # A stated larger relative font size is shown at one fixed
    # step up; the book's stated size never reaches the page.
    # (A stated smaller size rides as ``small`` above.)
    if "large" in kinds:
        escaped = (f'<span style="font-size: 1.25em">'
                   f"{escaped}</span>")
    # A stated monospace family is shown at the reader's own
    # monospace; no font name from the book reaches the page.
    if "mono" in kinds:
        escaped = (f'<span style="font-family: monospace">'
                   f"{escaped}</span>")
    # A stated condensed/expanded width is shown at one fixed
    # step each way; the book's stated keyword/percentage
    # never reaches the page. Extraction states at most one;
    # a hand-built run carrying both gets the first here.
    for word in ("condensed", "expanded"):
        if word in kinds:
            escaped = (f'<span style="font-stretch: {word}">'
                       f"{escaped}</span>")
            break
    # A stated hyphenation is shown as the one fixed
    # declaration it names; no CSS text from the book
    # reaches the page. Extraction states at most one; a
    # hand-built run carrying both gets the first here.
    # ``hyphens: auto`` hyphenates only where the browser
    # knows the words' language; the read page states the
    # work's catalog language on the article when the records
    # agree on a usable tag (see ``_work_language``), and a
    # passage stating its own language carries it on the run
    # below, so it hyphenates as itself.
    for word, shown in (("hyphens-auto", "auto"),
                        ("hyphens-none", "none")):
        if word in kinds:
            escaped = (f'<span style="hyphens: {shown}">'
                       f"{escaped}</span>")
            break
    # A stated word breaking is shown as the one fixed
    # declaration each property names, so a long URL or
    # identifier the book set to break stays inside the
    # line on a narrow screen and text it set to keep
    # whole is not broken between characters; no CSS
    # text from the book reaches the page. Extraction
    # states at most one value of each property; a
    # hand-built run carrying both gets the first here.
    # The reader's own prose states no breaking of its
    # own (only ``pre`` breaks long words, in its base
    # style), so an unstated run keeps the usual
    # breaking and a stated ``normal`` needed no word.
    for word, shown in (
            ("overflow-wrap-break-word", "break-word"),
            ("overflow-wrap-anywhere", "anywhere")):
        if word in kinds:
            escaped = (
                f'<span style="overflow-wrap: {shown}">'
                f"{escaped}</span>")
            break
    for word, shown in (("word-break-all", "break-all"),
                        ("word-break-keep-all", "keep-all")):
        if word in kinds:
            escaped = (
                f'<span style="word-break: {shown}">'
                f"{escaped}</span>")
            break
    if "sub" in kinds:
        escaped = f"<sub>{escaped}</sub>"
    if "sup" in kinds:
        escaped = f"<sup>{escaped}</sup>"
    # A stated text direction wraps the whole run in one fixed
    # ``dir`` attribute, so a right-to-left passage (or a
    # left-to-right one nested inside it) is set in the
    # direction the book states; the browser's bidirectional
    # algorithm does the rest. Extraction states at most one;
    # a hand-built run carrying both gets ``rtl``.
    for word in ("rtl", "ltr"):
        if word in kinds:
            escaped = f'<span dir="{word}">{escaped}</span>'
            break
    # A stated language wraps the run in one ``lang``
    # attribute carrying only the normalized tag, so a
    # foreign passage hyphenates and is pronounced as its
    # own language, not the work's. Extraction already
    # reduces the claim to a short well-formed tag; this
    # re-validates it (the shared ``normalize_language_tag``)
    # so the attribute is uninjectable by construction,
    # whatever a hand-built run carries. A run stating the
    # language its block already states needs no wrapper.
    if isinstance(emphasis, (set, frozenset, list, tuple)):
        tags = sorted(
            tag for entry in emphasis
            if isinstance(entry, str)
            and entry.startswith("lang:")
            for tag in [normalize_language_tag(entry[5:])]
            if tag)
        if tags and tags[0] != suppress_language:
            escaped = f'<span lang="{tags[0]}">{escaped}</span>'
    # A stated text orientation sets the run's glyphs
    # in a vertical column upright, mixed, or sideways
    # from the one fixed declaration it names; no CSS
    # text from the book reaches the page. Extraction
    # states at most one; a hand-built run carrying
    # several gets the first in this fixed order. A run
    # stating the orientation its block/cell already
    # states needs no wrapper.
    for word, shown in (
            ("orientation-upright", "upright"),
            ("orientation-mixed", "mixed"),
            ("orientation-sideways", "sideways")):
        if word in kinds:
            if shown != suppress_text_orientation:
                escaped = (
                    '<span style="text-orientation:'
                    f'{shown}">{escaped}</span>')
            break
    # A stated text combine sets the run's short
    # words horizontally inside a vertical column
    # (tate-chu-yoko) from the one fixed declaration
    # it names; no CSS text from the book reaches the
    # page. Extraction states at most one; a
    # hand-built run carrying several gets the first
    # in this fixed order. A run stating the combine
    # its block/cell already states needs no wrapper.
    for word, shown in (
            ("combine-all", "all"),
            ("combine-none", "none"),
            ("combine-digits-2", "digits 2"),
            ("combine-digits-3", "digits 3"),
            ("combine-digits-4", "digits 4")):
        if word in kinds:
            if shown != suppress_text_combine:
                escaped = (
                    '<span style="text-combine-upright:'
                    f'{shown}">{escaped}</span>')
            break
    # A stated writing mode sets the run in vertical
    # columns (or back to horizontal lines inside a
    # vertical block) from the one fixed declaration it
    # names; no CSS text from the book reaches the page.
    # Extraction states at most one; a hand-built run
    # carrying several gets the first in this fixed order.
    # A run stating the mode its block/cell already states
    # needs no wrapper. The vertical declarations bound
    # the strip (see ``_writing_mode_declarations``), and
    # ``display:inline-block`` makes that bound apply to
    # an inline run in every browser, so a long vertical
    # passage wraps into further columns instead of one
    # strip taller than the screen.
    for word, shown in (
            ("writing-vertical-rl", "vertical-rl"),
            ("writing-vertical-lr", "vertical-lr"),
            ("writing-horizontal-tb", "horizontal-tb")):
        if word in kinds:
            if shown != suppress_writing_mode:
                if shown == "horizontal-tb":
                    escaped = (
                        '<span style="writing-mode:'
                        f'horizontal-tb">{escaped}</span>')
                else:
                    escaped = (
                        '<span style="writing-mode:'
                        f'{shown};display:inline-block;'
                        'max-height:70vh;overflow-x:auto">'
                        f"{escaped}</span>")
            break
    # A stated float sets the words apart at that side with
    # the following text wrapping around them — the drop cap,
    # the pull quote — at one fixed width and margin; the
    # book's stated width/margins never reach the page.
    # Extraction states at most one side; a hand-built run
    # carrying both gets the first in this fixed order.
    for word, shown in (
            ("float-left",
             "float:left;max-width:45%;margin:0 1em .5em 0"),
            ("float-right",
             "float:right;max-width:45%;margin:0 0 .5em 1em")):
        if word in kinds:
            escaped = f'<span style="{shown}">{escaped}</span>'
            break
    return escaped


def _link_href(segment: object) -> str:
    """Where one vetted book link clicks, or "" for words only.

    The name is always one this reader generated from a bounded
    integer -- the block a fragment named, or the chapter a
    fragment-less reference aimed at -- never anything the book
    wrote. A link whose place extraction could not know, or the
    display budget did not reach, clicks nowhere: the file's
    start is not a substitute for a place inside it.
    """
    if getattr(segment, "unresolved", False):
        return ""
    anchor = getattr(segment, "anchor", None)
    if isinstance(anchor, int) and not isinstance(anchor, bool) \
            and 0 < anchor <= 100_000:
        return f"#alvo-{anchor}"
    chapter = getattr(segment, "chapter", None)
    if isinstance(chapter, int) and not isinstance(chapter, bool) \
            and 0 <= chapter <= 100_000:
        return f"#chapter-{chapter}"
    return ""


def _segments_html(segments: list, _depth: int = 0,
                   suppress_language: str = "",
                   suppress_writing_mode: str = "",
                   suppress_text_orientation: str = "",
                   suppress_text_combine: str = "",
                   suppress_ruby_position: bool = False,
                   suppress_ruby_align: bool = False,
                   suppress_ruby_overhang: bool = False,
                   suppress_ruby_merge: bool = False) -> str:
    """Segments as HTML: every word escaped, emphasis rebuilt
    from its allowlist, a ruby group rebuilt as a
    ``<ruby>`` with its annotation parts in bare ``<rt>``
    elements (no attribute or style from the book beyond
    the fixed ``ruby-position``/``ruby-align``/
    ``ruby-overhang``/``ruby-merge``
    declarations a stated
    position/alignment/value names,
    re-validated from the base parts' carried settings
    — or the annotation's, for a group with no base —
    so the browser sets, spreads, bounds, and
    groups the annotation where and how the
    book stated it
    instead of at its
    own defaults, and the plain text's
    parentheses are not shown), and a link run clickable only
    when extraction vetted its place in this book — the anchor
    is built from a generated number, never from anything the
    book wrote, and a place that is not knowable is words only.
    A run stating a language carries it as a ``lang`` wrapper (see
    ``_emphasized_html``), except one stating the language
    its block already states (``suppress_language``); a
    stated writing mode likewise, except one stating the
    mode its block/cell already states
    (``suppress_writing_mode``), a stated text
    orientation likewise (``suppress_text_orientation``),
    and a stated text combine likewise
    (``suppress_text_combine``)."""
    _load_text_extractors()
    parts = []
    for segment in segments:
        if isinstance(segment, EpubRuby):
            if _depth >= 8 or not isinstance(
                    segment.parts, (list, tuple)):
                # Extraction never nests a ruby group; a
                # hand-built one past a sane depth (or carrying
                # junk) reads as its plain text, escaped.
                parts.append(_esc(segment.text))
                continue
            inner = []
            annotating = False
            for part in segment.parts:
                if not (isinstance(part, (list, tuple))
                        and len(part) == 2):
                    continue
                role, run = part
                rendered = _segments_html(
                    [run], _depth + 1, suppress_language,
                    suppress_writing_mode,
                    suppress_text_orientation,
                    suppress_text_combine,
                    suppress_ruby_position=True,
                    suppress_ruby_align=True,
                    suppress_ruby_overhang=True,
                    suppress_ruby_merge=True)
                if role == "annotation":
                    # Consecutive annotation parts (an emphasized
                    # syllable inside one reading) are one
                    # annotation over the base, as the plain
                    # text's one pair of parentheses states.
                    if not annotating:
                        inner.append("<rt>")
                        annotating = True
                    inner.append(rendered)
                else:
                    if annotating:
                        inner.append("</rt>")
                        annotating = False
                    inner.append(rendered)
            if annotating:
                inner.append("</rt>")
            # The group's stated ruby position,
            # alignment, overhang, and merge ride
            # the ``<ruby>`` element itself, the
            # element the properties place, spread,
            # bound, and group the annotation for:
            # the base parts carry the container's
            # inherited settings, so theirs are read
            # first, and a group with no base (a
            # stray annotation) falls back to the
            # annotation's. Re-validated here to the
            # allowlisted keywords in canonical
            # order, so a forged marker value never
            # reaches the page, and the initial
            # ``over``/``space-around``/``auto``
            # need no declaration (the merge's
            # initial ``auto`` likewise).
            ruby_declarations = []
            for prop, normalizer, initial in (
                    ("ruby-position",
                     normalize_ruby_position, "over"),
                    ("ruby-align",
                     normalize_ruby_align,
                     "space-around"),
                    ("ruby-overhang",
                     normalize_ruby_overhang,
                     "auto"),
                    ("ruby-merge",
                     normalize_ruby_merge,
                     "auto")):
                ruby_settings = []
                for wanted in ("base", "annotation"):
                    ruby_settings = sorted(
                        setting for part in segment.parts
                        if isinstance(part, (list, tuple))
                        and len(part) == 2
                        and part[0] == wanted
                        for entry in (
                            getattr(part[1], "emphasis", ())
                            if isinstance(
                                getattr(part[1], "emphasis", ()),
                                (set, frozenset, list, tuple))
                            else ())
                        if isinstance(entry, str)
                        and entry.startswith(f"{prop}:")
                        for setting in [
                            normalizer(
                                entry[len(prop) + 1:])]
                        if setting and setting != initial)
                    if ruby_settings:
                        break
                if ruby_settings:
                    ruby_declarations.append(
                        f"{prop}: {ruby_settings[0]}")
            ruby_style = (
                ' style="'
                + "; ".join(ruby_declarations) + '"'
                if ruby_declarations else "")
            parts.append(
                f"<ruby{ruby_style}>{''.join(inner)}</ruby>")
        elif isinstance(segment, EpubLink) and _link_href(segment):
            parts.append(
                f'<a href="{_link_href(segment)}">'
                + _emphasized_html(
                    _esc(segment.text), segment.emphasis,
                    suppress_language, suppress_writing_mode,
                    suppress_text_orientation,
                    suppress_text_combine,
                    suppress_ruby_position,
                    suppress_ruby_align,
                    suppress_ruby_overhang,
                    suppress_ruby_merge)
                + "</a>")
        elif isinstance(segment, (EpubLink, EpubEmphasis)):
            parts.append(_emphasized_html(
                _esc(segment.text), segment.emphasis,
                suppress_language, suppress_writing_mode,
                suppress_text_orientation,
                suppress_text_combine,
                suppress_ruby_position,
                suppress_ruby_align,
                suppress_ruby_overhang,
                suppress_ruby_merge))
        else:
            parts.append(_esc(segment))
    return "".join(parts)


def _image_style(image: object) -> str:
    """The ``style`` attribute for one EPUB image
    the reader already renders: the reader's own
    ``max-width:100%``, plus the one fixed
    ``image-rendering`` declaration the book
    stated for the image (its own stated value,
    or the one inherited from the passage around
    it, stamped at extraction) and the one fixed
    ``object-fit`` declaration it stated (its own
    stated value, or the one carried from the
    passage around it, stamped at extraction),
    and the one fixed ``object-position``
    declaration it stated the same way, and
    the one fixed ``aspect-ratio``
    declaration it stated the same way, and
    the one fixed ``image-orientation``
    declaration it stated the same way, and
    the one fixed ``box-sizing``
    declaration it stated the same way, each
    when that value re-validates here as
    allowlisted or canonical — ``auto``,
    ``fill``, ``50% 50%``, ``auto`` again
    for the shape, and ``from-image``, the
    initial values a stated ``initial``
    also states, included, and
    ``content-box`` likewise, so an image
    stated back to ``auto`` inside a
    container stated ``pixelated``, back to
    ``fill`` inside one stated ``cover``,
    back to ``50% 50%`` inside one stated
    ``left top``, back to ``auto`` inside
    one stated ``4 / 3``, back to
    ``from-image`` inside one stated
    ``none``, or back to
    ``content-box`` inside one stated
    ``border-box``, keeps its own
    scaling, fitting, placing, shape,
    orientation handling, and sizing.
    A hand-built or
    mutated image carrying a keyword beside
    another, a keyword twice, a length or
    offset form, a ratio stated twice, a
    zero, negative, or out-of-bounds side
    or quotient, a deprecated angle or
    flip form, or a hostile value emits no
    such declaration, and no CSS text from
    the book reaches the page. The values
    only govern how the browser scales this
    image when it shows it larger or
    smaller than its own size, how it fits
    the image into its box, where inside
    that box it places it, the shape it
    gives that box, whether it applies
    the image's EXIF orientation metadata,
    and how a stated width or height is
    counted against the padding and
    border of the box it already renders;
    no image is invented, upscaled,
    cropped, resized, or rotated here, the
    container box itself is not recreated,
    and an image without EXIF orientation
    metadata is unaffected."""
    _load_text_extractors()
    declarations = ["max-width:100%"]
    rendering = normalize_image_rendering(
        getattr(image, "image_rendering", ""))
    if rendering:
        declarations.append(
            f"image-rendering: {rendering}")
    fit = normalize_object_fit(
        getattr(image, "object_fit", ""))
    if fit:
        declarations.append(f"object-fit: {fit}")
    position = normalize_object_position(
        getattr(image, "object_position", ""))
    if position:
        declarations.append(
            f"object-position: {position}")
    ratio = normalize_aspect_ratio(
        getattr(image, "aspect_ratio", ""))
    if ratio:
        declarations.append(
            f"aspect-ratio: {ratio}")
    orientation = normalize_image_orientation(
        getattr(image, "image_orientation", ""))
    if orientation:
        declarations.append(
            f"image-orientation: {orientation}")
    sizing = normalize_box_sizing(
        getattr(image, "box_sizing", ""))
    if sizing:
        declarations.append(
            f"box-sizing: {sizing}")
    return ' style="' + ";".join(declarations) + '"'


def _paragraph_html(paragraph: EpubParagraph) -> str:
    # The block states its language, writing mode, text
    # orientation, and text combine once (see
    # ``_stated_lang_attr``/``_align_attr``); its runs
    # stating the same need no wrapper of their own.
    _load_text_extractors()
    return _segments_html(
        paragraph.segments,
        suppress_language=normalize_language_tag(
            getattr(paragraph, "language", "")) or "",
        suppress_writing_mode=(
            getattr(paragraph, "writing_mode", "")
            if getattr(paragraph, "writing_mode", "") in (
                "vertical-rl", "vertical-lr",
                "horizontal-tb") else ""),
        suppress_text_orientation=(
            getattr(paragraph, "text_orientation", "")
            if getattr(paragraph, "text_orientation", "") in (
                "upright", "mixed", "sideways") else ""),
        suppress_text_combine=(
            getattr(paragraph, "text_combine", "")
            if getattr(paragraph, "text_combine", "") in (
                "all", "none", "digits 2", "digits 3",
                "digits 4") else ""))


def _row_html(block: object, inner: str) -> str:
    """One table row: header cells as ``th``, plain cells as
    ``td``, each cell's segments escaped and linked exactly as a
    paragraph's are, with the book's bounded colspan/rowspan
    kept so merged cells stay merged and a stated
    keep-together, line counts, and last-line alignment
    shown on the row and on each cell that states them. A row built by hand
    without cells renders its text as one plain cell."""
    _load_text_extractors()
    cells = getattr(block, "cells", [])
    row_declarations = _break_inside_declarations(block)
    row_declarations.extend(
        _orphans_widows_declarations(block))
    row_declarations.extend(
        _align_last_declarations(block))
    row_style = (' style="' + ";".join(row_declarations) + '"'
                 if row_declarations else "")
    if not cells:
        return f"<tr{row_style}><td>{inner}</td></tr>"
    rendered = []
    for cell in cells:
        tag = "th" if cell.header else "td"
        # Spans render only as bounded integers, whatever a
        # hand-built cell carries: extraction already caps them,
        # and this keeps the attribute uninjectable by construction.
        attrs = ""
        for name, cap in (("colspan", 64), ("rowspan", 1000)):
            try:
                span = int(getattr(cell, name, 1))
            except (TypeError, ValueError):
                span = 1
            if span > 1:
                attrs += f' {name}="{min(cap, span)}"'
        # A cell whose author broke its lines with ``<br>``
        # shows them at one fixed ``white-space:pre-line``
        # around its escaped text, as a paragraph does; a
        # cell stating a keep-together, a writing mode
        # (or a text orientation, or a text combine)
        # shows it from the same fixed declarations a
        # block does.
        declarations = _break_inside_declarations(cell)
        declarations.extend(
            _orphans_widows_declarations(cell))
        declarations.extend(
            _align_last_declarations(cell))
        declarations.extend(_columns_declarations(cell))
        declarations.extend(_writing_mode_declarations(cell))
        declarations.extend(
            _text_orientation_declarations(cell))
        declarations.extend(
            _text_combine_declarations(cell))
        if "\n" in getattr(cell, "text", ""):
            declarations.append("white-space:pre-line")
        style = (' style="' + ";".join(declarations) + '"'
                 if declarations else "")
        rendered.append(
            f"<{tag}{_dir_attr(cell)}{_stated_lang_attr(cell)}"
            f"{attrs}{style}>"
            + _segments_html(
                cell.segments,
                suppress_language=normalize_language_tag(
                    getattr(cell, "language", "")) or "",
                suppress_writing_mode=(
                    getattr(cell, "writing_mode", "")
                    if getattr(cell, "writing_mode", "") in (
                        "vertical-rl", "vertical-lr",
                        "horizontal-tb") else ""),
                suppress_text_orientation=(
                    getattr(cell, "text_orientation", "")
                    if getattr(cell, "text_orientation", "")
                    in ("upright", "mixed", "sideways")
                    else ""),
                suppress_text_combine=(
                    getattr(cell, "text_combine", "")
                    if getattr(cell, "text_combine", "")
                    in ("all", "none", "digits 2",
                        "digits 3", "digits 4")
                    else ""))
            + f"</{tag}>")
    return f"<tr{row_style}>" + "".join(rendered) + "</tr>"


def _indent_declarations(block: object) -> list:
    """The block's stated first-line indent as fixed style
    declarations: "indent" (a stated positive ``text-indent``,
    the classic book paragraph) shows at one fixed indent and
    "hanging" (a stated negative one, the bibliography entry)
    as a fixed hanging indent. Extraction already reduces the
    indent to one of two words and never keeps the stated
    length; this checks again so the declarations are
    uninjectable by construction, whatever a hand-built block
    carries."""
    indent = getattr(block, "indent", "")
    if indent == "indent":
        return ["text-indent:1.5em"]
    if indent == "hanging":
        return ["padding-left:1.5em", "text-indent:-1.5em"]
    return []


def _break_declarations(block: object) -> list:
    """The block's author line breaks as one fixed style
    declaration: a preserved block (verse or code set by
    class) shows at ``white-space:pre-wrap``, so its breaks
    and indentation survive and long lines still wrap to the
    column; a block whose author broke its lines with
    ``<br>`` shows at ``white-space:pre-line``, so the breaks
    survive while space runs still collapse. A ``pre`` block
    needs no declaration, the page's own stylesheet already
    sets it. Extraction already reduces white-space to one of
    four preserved words; this checks again so the declaration
    is uninjectable by construction, whatever a hand-built
    block carries."""
    if getattr(block, "kind", "p") == "pre":
        return []
    if getattr(block, "white_space", "") in (
            "pre", "pre-wrap", "pre-line", "break-spaces"):
        return ["white-space:pre-wrap"]
    if "\n" in str(block):
        return ["white-space:pre-line"]
    return []


def _line_height_declarations(block: object) -> list:
    """The block's stated leading as one fixed style
    declaration: "tight" (verse set close by class) shows at
    one fixed tight leading and "loose" (large-print set open)
    at one fixed loose leading. Extraction already reduces
    the leading to one of two words and never keeps the stated
    value; this checks again so the declaration is
    uninjectable by construction, whatever a hand-built block
    carries."""
    line_height = getattr(block, "line_height", "")
    if line_height == "tight":
        return ["line-height:1.25"]
    if line_height == "loose":
        return ["line-height:1.9"]
    return []


def _inset_declarations(block: object) -> list:
    """The block's stated inset as fixed style declarations:
    a quotation or letter set in from the margin by class
    shows inset at one fixed margin on each side it states.
    Extraction already reduces the inset to one of three words
    and never keeps the stated length; this checks again so
    the declarations are uninjectable by construction,
    whatever a hand-built block carries."""
    inset = getattr(block, "inset", "")
    declarations = []
    if inset in ("left", "both"):
        declarations.append("margin-left:2em")
    if inset in ("right", "both"):
        declarations.append("margin-right:2em")
    return declarations


def _shaded_declarations(block: object) -> list:
    """The block's stated background wash as fixed style
    declarations: a sidebar or pull quote set apart by color
    shows at one fixed shading with padding, so the wash
    reads as a panel. Extraction already reduces the wash to
    one bit and never keeps the stated color; this checks
    again so the declarations are uninjectable by
    construction, whatever a hand-built block carries."""
    if getattr(block, "shaded", False) is True:
        return ["background:#f0ead8", "padding:.5rem .75rem"]
    return []


def _bordered_declarations(block: object) -> list:
    """The block's stated border as fixed style declarations:
    a sidebar or warning box set apart by a rule shows at
    one fixed border with padding, so the rule reads as a
    panel. Extraction already reduces the border to one bit
    and never keeps the stated width, style, color, or side;
    this checks again so the declarations are uninjectable
    by construction, whatever a hand-built block carries.
    A shaded block already carries the same padding."""
    if getattr(block, "bordered", False) is True:
        declarations = ["border:1px solid #b8a888"]
        if getattr(block, "shaded", False) is not True:
            declarations.append("padding:.5rem .75rem")
        return declarations
    return []


def _border_radius_declarations(block: object) -> list:
    """The block's stated corner radius as one fixed
    style declaration: a boxed aside's rounded corners
    round the panel its border or shading already
    shows, instead of flattening to the reader's square
    one. Extraction already reduces the radius to one
    bounded canonical value (each corner clamped to
    0–3em or 0–50% per axis, a container's radius
    already stamped on the blocks inside it); this
    re-checks it with the shared normalizer so the
    declaration is uninjectable by construction,
    whatever a hand-built block carries, and a stated
    zero/reset rides as nothing, leaving square
    corners. On a block with no border or shading the
    declaration rounds nothing visible, as in a
    browser."""
    _load_text_extractors()
    radius = normalize_border_radius(
        getattr(block, "border_radius", ""))
    if radius:
        return [f"border-radius:{radius}"]
    return []


def _box_shadow_declarations(block: object) -> list:
    """The block's stated box shadow as one fixed
    style declaration: a boxed aside's shadow lifts
    the panel its border or shading already shows
    off the page, instead of flattening to the
    reader's flat one. Extraction already reduces the
    shadow to one bounded canonical value (one to
    three shadows, offsets clamped to ±2em, blur to
    0–2em, spread to ±1em, a bounded colour, the
    nearest container's shadow already stamped on
    the blocks inside it); this re-checks it with
    the shared normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    none/reset rides as nothing, leaving the panel
    flat. On a block with no border or shading the
    declaration shadows the block's own box, as in a
    browser."""
    _load_text_extractors()
    shadow = normalize_box_shadow(
        getattr(block, "box_shadow", ""))
    if shadow:
        return [f"box-shadow:{shadow}"]
    return []


def _text_shadow_declarations(block: object) -> list:
    """The block's stated text shadow as one fixed
    style declaration: a display heading's glow or
    drop shadow shows on its words instead of
    flattening to the reader's plain ones.
    Extraction already reduces the shadow to one
    bounded canonical value (one to three shadows,
    offsets clamped to ±2em, blur to 0–2em, no
    spread or inset, a bounded colour, the nearest
    container's shadow already stamped on the
    blocks inside it); this re-checks it with the
    shared normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    none/reset rides as nothing, leaving the words
    plain. The print stylesheet's
    ``text-shadow:none!important`` still wins over
    this declaration, so paper stays shadowless."""
    _load_text_extractors()
    shadow = normalize_text_shadow(
        getattr(block, "text_shadow", ""))
    if shadow:
        return [f"text-shadow:{shadow}"]
    return []


def _filter_declarations(block: object) -> list:
    """The block's stated filter as one fixed style
    declaration: an aged, dimmed, or softened
    passage shows with the treatment the book set
    it apart with instead of flattening to the
    reader's plain words. Extraction already
    reduces the filter to one bounded canonical
    value (one to three functions, each clamped to
    its bound, no ``drop-shadow()`` or ``url()``,
    the nearest container's filter already stamped
    on the blocks inside it); this re-checks it
    with the shared normalizer so the declaration
    is uninjectable by construction, whatever a
    hand-built block carries, and a stated
    none/reset rides as nothing, leaving the words
    plain. The print stylesheet's
    ``filter:none!important`` still wins over this
    declaration, so paper stays unfiltered."""
    _load_text_extractors()
    stated = normalize_filter(
        getattr(block, "filter", ""))
    if stated:
        return [f"filter:{stated}"]
    return []


def _transform_declarations(block: object) -> list:
    """The block's stated transform as one fixed
    style declaration: a tilted callout, a scaled
    display passage, or a nudged aside shows with
    the stance the book set it apart with instead
    of flattening to the reader's plain column.
    Extraction already reduces the transform to one
    bounded canonical value (one to three flat
    functions, each clamped to its bound, no
    ``matrix()`` or three-dimensional function, the
    nearest container's transform already stamped
    on the blocks inside it); this re-checks it
    with the shared normalizer so the declaration
    is uninjectable by construction, whatever a
    hand-built block carries, and a stated
    none/reset rides as nothing, leaving the words
    plain. The print stylesheet's
    ``transform:none!important`` still wins over
    this declaration, so paper stays untilted."""
    _load_text_extractors()
    stated = normalize_transform(
        getattr(block, "transform", ""))
    if stated:
        return [f"transform:{stated}"]
    return []


def _mix_blend_mode_declarations(block: object) -> list:
    """The block's stated blend mode as one fixed
    style declaration: an overprinted note box or
    a display passage laid over a shaded panel
    shows with the blend the book gave it instead
    of flattening to the reader's plain column.
    Extraction already reduces the blend mode to
    one canonical keyword (the nearest container's
    blend mode already stamped on the blocks
    inside it); this re-checks it with the shared
    normalizer so the declaration is uninjectable
    by construction, whatever a hand-built block
    carries, and a stated normal/reset rides as
    nothing, leaving the words plain. The print
    stylesheet's ``mix-blend-mode:normal!important``
    still wins over this declaration, so paper
    stays unblended."""
    _load_text_extractors()
    stated = normalize_mix_blend_mode(
        getattr(block, "mix_blend_mode", ""))
    if stated:
        return [f"mix-blend-mode:{stated}"]
    return []


def _background_blend_mode_declarations(
        block: object) -> list:
    """The block's stated background blend mode as
    one fixed style declaration: a note box's
    layered backgrounds show with the blend the
    book gave them instead of flattening to the
    reader's plain column. Extraction already
    reduces the background blend mode to one
    canonical list (the nearest container's
    background blend mode already stamped on the
    blocks inside it); this re-checks it with the
    shared normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    all-normal/reset rides as nothing, leaving the
    words plain. The print stylesheet's
    ``background-blend-mode:normal!important``
    still wins over this declaration, so paper
    stays unblended."""
    _load_text_extractors()
    stated = normalize_background_blend_mode(
        getattr(block, "background_blend_mode", ""))
    if stated:
        return [f"background-blend-mode:{stated}"]
    return []


def _isolation_declarations(block: object) -> list:
    """The block's stated isolation as one fixed
    style declaration: a blended note box keeps
    the stacking group the book wrapped it in, so
    its descendants blend only with each other
    instead of with the reader's page. Extraction
    already reduces the isolation to the one
    canonical keyword (the nearest container's
    isolation already stamped on the blocks inside
    it); this re-checks it with the shared
    normalizer so the declaration is uninjectable
    by construction, whatever a hand-built block
    carries, and a stated auto/reset rides as
    nothing, leaving the words plain. The print
    stylesheet's ``isolation:auto!important``
    still wins over this declaration, so paper
    stays ungrouped."""
    _load_text_extractors()
    stated = normalize_isolation(
        getattr(block, "isolation", ""))
    if stated:
        return [f"isolation:{stated}"]
    return []


def _overflow_declarations(block: object) -> list:
    """The block's stated overflow as one fixed
    style declaration: a clipped note box or a
    scrolling panel keeps the bounds the book gave
    it instead of spilling into the reader's plain
    column. Extraction already reduces the
    overflow — the shorthand and its
    ``overflow-x``/``overflow-y`` longhands
    resolved axis by axis — to the canonical
    keyword or pair (the nearest container's
    overflow already stamped on the blocks inside
    it); this re-checks it
    with the shared normalizer so the declaration
    is uninjectable by construction, whatever a
    hand-built block carries, and a stated
    all-visible/reset rides as nothing, leaving
    the words plain. A stated ``hidden`` or
    ``clip`` can hide text visually where the box
    bounds it, but the words stay in the page and
    in search, and the print stylesheet's
    ``overflow:visible!important`` still wins over
    this declaration, so paper stays unclipped."""
    _load_text_extractors()
    stated = normalize_overflow(
        getattr(block, "overflow", ""))
    if stated:
        return [f"overflow:{stated}"]
    return []


def _scroll_behavior_declarations(block: object) -> list:
    """The block's stated scroll behaviour as one
    fixed style declaration: a scrolling panel
    glides to a linked passage inside it instead
    of jumping, as the book asked. Extraction
    already reduces the scroll behaviour to the
    one canonical keyword (the nearest
    container's scroll behaviour already stamped
    on the blocks inside it); this re-checks it
    with the shared normalizer so the declaration
    is uninjectable by construction, whatever a
    hand-built block carries, and a stated
    auto/reset rides as nothing, leaving the
    words plain. The glide only shows where the
    block is a scroll container — a stated
    ``overflow: scroll`` or ``auto`` whose
    contents exceed its box — so a plain block
    changes nothing visible, and a reader's
    reduced-motion preference stays the
    browser's and the user's setting, never
    modeled or overridden here. The print
    stylesheet's ``scroll-behavior:auto!important``
    still wins over this declaration, so paper
    stays still."""
    _load_text_extractors()
    stated = normalize_scroll_behavior(
        getattr(block, "scroll_behavior", ""))
    if stated:
        return [f"scroll-behavior:{stated}"]
    return []


def _overscroll_behavior_declarations(
        block: object) -> list:
    """The block's stated overscroll behaviour as
    one fixed style declaration: a scrolling
    panel keeps its scroll to itself at its edge
    instead of chaining the gesture to the page
    around it, as the book asked. Extraction
    already reduces the overscroll behaviour to
    the canonical keyword or pair (the nearest
    container's overscroll behaviour already
    stamped on the blocks inside it); this
    re-checks it with the shared normalizer so
    the declaration is uninjectable by
    construction, whatever a hand-built block
    carries, and a stated auto/reset rides as
    nothing, leaving the words plain. The
    containment only shows where the block is a
    scroll container — a stated ``overflow:
    scroll`` or ``auto`` whose contents exceed
    its box — so a plain block changes nothing
    visible. The print stylesheet's
    ``overscroll-behavior:auto!important`` still
    wins over this declaration, so paper stays
    still."""
    _load_text_extractors()
    stated = normalize_overscroll_behavior(
        getattr(block, "overscroll_behavior", ""))
    if stated:
        return [f"overscroll-behavior:{stated}"]
    return []


def _scroll_snap_type_declarations(
        block: object) -> list:
    """The block's stated scroll snap type as
    one fixed style declaration: a scrolling
    panel or carousel settles on its snap
    positions instead of stopping between them,
    as the book asked. Extraction already
    reduces the scroll snap type to the
    canonical axis-and-strictness pair (the
    nearest container's scroll snap type
    already stamped on the blocks inside it);
    this re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    none/reset rides as nothing, leaving the
    words plain. The snapping only shows where
    the block is a scroll container — a stated
    ``overflow: scroll`` or ``auto`` whose
    contents exceed its box — and where its
    contents state snap positions of their own
    (``scroll-snap-align``,
    ``scroll-snap-stop``, ``scroll-margin``, and
    ``scroll-padding``, carried beside this),
    so a plain
    block changes nothing visible. The print
    stylesheet's
    ``scroll-snap-type:none!important`` still
    wins over this declaration, so paper stays
    still."""
    _load_text_extractors()
    stated = normalize_scroll_snap_type(
        getattr(block, "scroll_snap_type", ""))
    if stated:
        return [f"scroll-snap-type:{stated}"]
    return []


def _scroll_snap_align_declarations(
        block: object) -> list:
    """The block's stated scroll snap alignment
    as one fixed style declaration: a panel or
    page inside a snapping carousel settles at
    its start, its end, or its centre, as the
    book asked. Extraction already reduces the
    alignment to the canonical keyword or keyword
    pair (the nearest container's alignment
    already stamped on the blocks inside it);
    this re-checks it with the shared normalizer
    so the declaration is uninjectable by
    construction, whatever a hand-built block
    carries, and a stated none/reset rides as
    nothing, leaving the words plain. The
    alignment only shows where the block sits
    inside a scroll container that states a
    scroll snap type, so a plain block changes
    nothing visible. The print stylesheet's
    ``scroll-snap-align:none!important`` still
    wins over this declaration, so paper stays
    still."""
    _load_text_extractors()
    stated = normalize_scroll_snap_align(
        getattr(block, "scroll_snap_align", ""))
    if stated:
        return [f"scroll-snap-align:{stated}"]
    return []


def _scroll_snap_stop_declarations(
        block: object) -> list:
    """The block's stated scroll snap stop as one
    fixed style declaration: a fast flick through
    a snapping carousel must stop at this panel
    or page instead of skipping over it, as the
    book asked. Extraction already reduces the
    stop to the canonical keyword (the nearest
    container's stop already stamped on the
    blocks inside it); this re-checks it with the
    shared normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    normal/reset rides as nothing, leaving the
    words plain. The stop only shows where the
    block sits inside a scroll container that
    states a scroll snap type and the block
    states a scroll snap alignment, so a plain
    block changes nothing visible. The print
    stylesheet's
    ``scroll-snap-stop:normal!important`` still
    wins over this declaration, so paper stays
    still."""
    _load_text_extractors()
    stated = normalize_scroll_snap_stop(
        getattr(block, "scroll_snap_stop", ""))
    if stated:
        return [f"scroll-snap-stop:{stated}"]
    return []


def _scroll_margin_declarations(
        block: object) -> list:
    """The block's stated scroll margin as one
    fixed style declaration: the clear space the
    book asked to keep around the block when it
    is scrolled or snapped into view, so it does
    not land flush against the edge of its scroll
    container or under a fixed header.
    Extraction already reduces the margin — the
    shorthand and its longhands alike — to the
    bounded canonical shorthand (the nearest
    container's margin already stamped on the
    blocks inside it); this re-checks it with the
    shared normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    all-zero/reset rides as nothing, leaving the
    words plain. The margin only shows where the
    block is scrolled or snapped into view, so a
    plain block changes nothing visible at rest.
    The print stylesheet's
    ``scroll-margin:0!important`` still wins over
    this declaration, so paper keeps no clear
    space for a scroll that never happens."""
    _load_text_extractors()
    stated = normalize_scroll_margin(
        getattr(block, "scroll_margin", ""))
    if stated:
        return [f"scroll-margin:{stated}"]
    return []


def _scroll_padding_declarations(
        block: object) -> list:
    """The block's stated scroll padding as one
    fixed style declaration: the clear space
    the book asked to keep inside the block's
    own edges when its contents are scrolled or
    snapped into view, so a snapped page does
    not land flush against the edge or under a
    fixed header inside the panel. Extraction
    already reduces the padding — the shorthand
    and its longhands alike — to the bounded
    canonical shorthand (the nearest
    container's padding already stamped on the
    blocks inside it); this re-checks it with
    the shared normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    all-``auto``/all-zero/reset rides as
    nothing, leaving the words plain. The
    padding only shows where the block is
    itself a scroll container and its contents
    are scrolled or snapped into view, so a
    plain block changes nothing visible at
    rest. The print stylesheet's
    ``scroll-padding:auto!important`` still
    wins over this declaration, so paper keeps
    no clear space for a scroll that never
    happens."""
    _load_text_extractors()
    stated = normalize_scroll_padding(
        getattr(block, "scroll_padding", ""))
    if stated:
        return [f"scroll-padding:{stated}"]
    return []


def _scrollbar_width_declarations(
        block: object) -> list:
    """The block's stated scrollbar width as one
    fixed style declaration: the slim or hidden
    bar a scrolling panel or code block asked
    for, as the book stated it. Extraction
    already reduces the width to the canonical
    keyword (the nearest container's width
    already stamped on the blocks inside it);
    this re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    auto/reset rides as nothing, leaving the
    words plain. The width only shows where
    the block is itself a scroll container — a
    stated ``overflow: scroll`` or ``auto``
    whose contents exceed its box — so a plain
    block changes nothing visible, and
    ``none`` hides the bar only there, never
    the words. The print stylesheet's
    ``scrollbar-width:auto!important`` still
    wins over this declaration, so paper keeps
    no bar at all."""
    _load_text_extractors()
    stated = normalize_scrollbar_width(
        getattr(block, "scrollbar_width", ""))
    if stated:
        return [f"scrollbar-width:{stated}"]
    return []


def _scrollbar_color_declarations(
        block: object) -> list:
    """The block's stated scrollbar colours as
    one fixed style declaration: the thumb and
    track colours a scrolling panel or code
    block asked for, as the book stated them.
    Extraction already reduces the pair to two
    canonical colours (the nearest container's
    pair already stamped on the blocks inside
    it); this re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    auto/reset rides as nothing, leaving the
    words plain. The colours only show where
    the block is itself a scroll container, so
    a plain block changes nothing visible and
    the words are never hidden. The print
    stylesheet's
    ``scrollbar-color:auto!important`` still
    wins over this declaration, so paper keeps
    no bar at all."""
    _load_text_extractors()
    stated = normalize_scrollbar_color(
        getattr(block, "scrollbar_color", ""))
    if stated:
        return [f"scrollbar-color:{stated}"]
    return []


def _scrollbar_gutter_declarations(
        block: object) -> list:
    """The block's stated scrollbar gutter as
    one fixed style declaration: the reserved
    scrollbar space a scrolling panel or code
    block asked for, as the book stated it.
    Extraction already reduces the gutter to
    its canonical form (the nearest
    container's gutter already stamped on the
    blocks inside it); this re-checks it with
    the shared normalizer so the declaration
    is uninjectable by construction, whatever
    a hand-built block carries, and a stated
    auto/reset rides as nothing, leaving the
    words plain. The gutter only shows where
    the block is itself a scroll container,
    so a plain block changes nothing visible
    and the words are never hidden. The print
    stylesheet's
    ``scrollbar-gutter:auto!important`` still
    wins over this declaration, so paper
    reserves no space for a bar that never
    shows."""
    _load_text_extractors()
    stated = normalize_scrollbar_gutter(
        getattr(block, "scrollbar_gutter", ""))
    if stated:
        return [f"scrollbar-gutter:{stated}"]
    return []


def _cursor_declarations(block: object) -> list:
    """The block's stated pointer shape as one
    fixed style declaration: the pointing
    hand, magnifier, or question mark an
    interactive panel or figure asked for,
    as the book stated it. Extraction
    already reduces the pointer to its
    canonical keyword (the nearest
    container's pointer already stamped on
    the blocks inside it); this re-checks
    it with the shared normalizer so the
    declaration is uninjectable by
    construction, whatever a hand-built
    block carries, and a stated auto/reset
    rides as nothing, leaving the reader's
    own pointer over the words. The pointer
    only changes its shape over the block;
    the words are never hidden or moved.
    The print stylesheet's
    ``cursor:auto!important`` still wins
    over this declaration, so paper carries
    no pointer at all."""
    _load_text_extractors()
    stated = normalize_cursor(
        getattr(block, "cursor", ""))
    if stated:
        return [f"cursor:{stated}"]
    return []


def _user_select_declarations(block: object) -> list:
    """The block's stated text selection as
    one fixed style declaration: the
    unselectable label, one-click line, or
    contained selection the book asked
    for, as the book stated it. Extraction
    already reduces the selection to its
    canonical keyword (the nearest
    container's selection already stamped
    on the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever
    a hand-built block carries, and a
    stated auto/reset rides as nothing,
    leaving the reader's own selection
    over the words. A stated ``none`` only
    stops the words being selected; they
    stay on the page and the reader's own
    controls outside the block are
    unaffected. The print stylesheet's
    ``user-select:auto!important`` still
    wins over this declaration, so printed
    words stay selectable and copyable."""
    _load_text_extractors()
    stated = normalize_user_select(
        getattr(block, "user_select", ""))
    if stated:
        return [f"user-select:{stated}"]
    return []


def _touch_action_declarations(block: object) -> list:
    """The block's stated touch action as
    one fixed style declaration: the
    gestures the book asked the browser to
    handle itself over the block, or leave
    to the page, as the book stated them.
    Extraction already reduces the touch
    action to its canonical form (the
    nearest container's touch action
    already stamped on the blocks inside
    it); this re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever
    a hand-built block carries, and a
    stated auto/reset rides as nothing,
    leaving the browser's own handling of
    every gesture over the words. A stated
    ``none`` only changes which gestures
    the browser handles over that block;
    the words stay on the page and the
    reader's own controls outside the
    block are unaffected. The print
    stylesheet's
    ``touch-action:auto!important`` still
    wins over this declaration, so paper
    carries no touch action at all."""
    _load_text_extractors()
    stated = normalize_touch_action(
        getattr(block, "touch_action", ""))
    if stated:
        return [f"touch-action:{stated}"]
    return []


def _font_feature_settings_declarations(
        block: object) -> list:
    """The block's stated font feature
    settings as one fixed style declaration:
    the OpenType switches the book asked
    the font to flip for the block's words,
    as the book stated them. Extraction
    already reduces the settings to their
    canonical list (the nearest container's
    settings already stamped on the blocks
    inside it); this re-checks them with
    the shared normalizer so the
    declaration is uninjectable by
    construction, whatever a hand-built
    block carries, and a stated
    normal/reset rides as nothing, leaving
    the font's own default features over
    the words. The settings only change
    which glyphs the font shows; the words
    stay on the page and the reader's own
    controls outside the block are
    unaffected. The print stylesheet's
    ``font-feature-settings:normal!important``
    still wins over this declaration, so
    paper carries the font's defaults."""
    _load_text_extractors()
    stated = normalize_font_feature_settings(
        getattr(block, "font_feature_settings", ""))
    if stated:
        # Single quotes around each tag: the
        # declaration rides inside a
        # double-quoted style attribute, where
        # the canonical form's double quotes
        # would end the attribute and lose the
        # settings.
        return ["font-feature-settings:"
                + stated.replace('"', "'")]
    return []


def _font_variation_settings_declarations(
        block: object) -> list:
    """The block's stated font variation
    settings as one fixed style declaration:
    the variable-font axis positions the
    book asked for the block's words, as the
    book stated them. Extraction already
    reduces the settings to their canonical
    list (the nearest container's settings
    already stamped on the blocks inside
    it); this re-checks them with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    normal/reset rides as nothing, leaving
    the font's own default axis positions
    over the words. The settings only change
    which glyphs the font shows; the words
    stay on the page and the reader's own
    controls outside the block are
    unaffected. The print stylesheet's
    ``font-variation-settings:normal!important``
    still wins over this declaration, so
    paper carries the font's defaults."""
    _load_text_extractors()
    stated = normalize_font_variation_settings(
        getattr(block, "font_variation_settings", ""))
    if stated:
        # Single quotes around each tag, as
        # with the feature settings, and the
        # three characters an axis tag may
        # carry that an attribute value would
        # otherwise read as markup or an entity
        # escaped, so the browser hands the
        # CSS parser the tag as stated.
        emitted = (stated.replace('"', "'")
                   .replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;"))
        return [f"font-variation-settings:{emitted}"]
    return []


def _font_language_override_declarations(
        block: object) -> list:
    """The block's stated font language
    override as one fixed style
    declaration: the OpenType language
    system the book asked the font to use
    for the block's words, as the book
    stated it. Extraction already reduces
    the override to its canonical tag (the
    nearest container's override already
    stamped on the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever
    a hand-built block carries, and a
    stated normal/reset rides as nothing,
    leaving the language system the
    passage's own language picks. The
    override only changes which glyphs the
    font shows; the words stay on the page
    and the reader's own controls outside
    the block are unaffected. The print
    stylesheet's
    ``font-language-override:normal!important``
    still wins over this declaration, so
    paper carries the passage's own
    language system."""
    _load_text_extractors()
    stated = normalize_font_language_override(
        getattr(block, "font_language_override", ""))
    if stated:
        # Single quotes around the tag: the
        # declaration rides inside a
        # double-quoted style attribute,
        # where the canonical form's double
        # quotes would end the attribute and
        # lose the override.
        return ["font-language-override:"
                + stated.replace('"', "'")]
    return []


def _font_kerning_declarations(block: object) -> list:
    """The block's stated font kerning as
    one fixed style declaration: whether
    the font's own kerning pairs shape the
    block's words, as the book stated it.
    Extraction already reduces the kerning
    to its canonical keyword (the nearest
    container's kerning already stamped on
    the blocks inside it); this re-checks
    it with the shared normalizer so the
    declaration is uninjectable by
    construction, whatever a hand-built
    block carries, and a stated auto/reset
    rides as nothing, leaving the reader
    letting the font decide. The kerning
    only changes how closely the font fits
    the block's letters; the words stay on
    the page and the reader's own controls
    outside the block are unaffected. The
    print stylesheet's
    ``font-kerning:auto!important`` still
    wins over this declaration, so paper
    carries the font's own decision."""
    _load_text_extractors()
    stated = normalize_font_kerning(
        getattr(block, "font_kerning", ""))
    if stated in ("normal", "none"):
        return [f"font-kerning:{stated}"]
    return []

def _box_decoration_break_declarations(
        block: object) -> list:
    """The block's stated box decoration
    break as one fixed style
    declaration: whether every fragment
    of the boxed block keeps the full
    border, padding, background, and
    shadow where the box breaks across
    lines or pages, as the book stated
    it. Extraction already reduces the
    break behaviour to the one
    canonical keyword (the nearest
    container's cloning already stamped
    on the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction,
    whatever a hand-built block
    carries, and a stated slice/reset
    rides as nothing, leaving the
    reader cutting the decoration at
    the break. The keyword only shows
    where the block's decoration
    breaks; the words stay on the page
    and the reader's own controls
    outside the block are unaffected.
    The print stylesheet's
    ``box-decoration-break:slice!important``
    still wins over this declaration,
    so paper carries the plain sliced
    decoration."""
    _load_text_extractors()
    stated = normalize_box_decoration_break(
        getattr(block, "box_decoration_break", ""))
    if stated:
        return [f"box-decoration-break:{stated}"]
    return []


def _hyphenate_character_declarations(
        block: object) -> list:
    """The block's stated hyphenation
    character as one fixed style
    declaration: the mark shown where a
    word breaks across lines, as the
    book stated it. Extraction already
    reduces the mark to its canonical
    quoted string (the nearest
    container's mark already stamped on
    the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction,
    whatever a hand-built block
    carries, and a stated auto/reset
    rides as nothing, leaving the
    reader's own mark. The mark only
    shows where a word actually breaks;
    the words stay on the page and the
    reader's own controls outside the
    block are unaffected. The print
    stylesheet's
    ``hyphenate-character:auto!important``
    still wins over this declaration,
    so paper carries the reader's own
    mark."""
    _load_text_extractors()
    stated = normalize_hyphenate_character(
        getattr(block, "hyphenate_character", ""))
    if stated:
        # Single quotes around the mark:
        # the declaration rides inside a
        # double-quoted style attribute,
        # where the canonical form's
        # double quotes would end the
        # attribute and lose the mark.
        return ["hyphenate-character:"
                + stated.replace('"', "'")]
    return []


def _initial_letter_declarations(
        block: object) -> list:
    """The block's stated initial letter
    as one fixed style declaration: how
    many lines the first letter spans
    and how far it sinks, as the book
    stated it. Extraction already
    reduces the size to its canonical
    form (the nearest container's size
    already stamped on the blocks inside
    it); this re-checks it with the
    shared normalizer so the declaration
    is uninjectable by construction,
    whatever a hand-built block carries,
    and a stated normal/reset rides as
    nothing, leaving the first letter at
    the text's own size. The size only
    ever sizes a first letter the book
    itself marks — no letter is
    invented or moved — and where the
    browser does not support the
    property the block reads plain; the
    words stay on the page and the
    reader's own controls outside the
    block are unaffected. The print
    stylesheet's
    ``initial-letter:normal!important``
    still wins over this declaration, so
    paper carries the plain first
    letter."""
    _load_text_extractors()
    stated = normalize_initial_letter(
        getattr(block, "initial_letter", ""))
    if stated:
        return [f"initial-letter:{stated}"]
    return []


def _text_box_trim_declarations(
        block: object) -> list:
    """The block's stated text box trim
    as one fixed style declaration:
    whether the extra leading space
    above its first line, below its
    last, or both is trimmed away, as
    the book stated it. Extraction
    already reduces the trim to the one
    canonical keyword (the nearest
    container's trim already stamped on
    the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction,
    whatever a hand-built block carries,
    and a stated none/reset rides as
    nothing, leaving the block with its
    full leading. The trim only ever
    takes leading space away — no word
    is moved or hidden — and where the
    browser does not support the
    property the block reads with its
    full leading; the words stay on the
    page and the reader's own controls
    outside the block are unaffected.
    The print stylesheet's
    ``text-box-trim:none!important``
    still wins over this declaration, so
    paper carries the full leading."""
    _load_text_extractors()
    stated = normalize_text_box_trim(
        getattr(block, "text_box_trim", ""))
    if stated:
        return [f"text-box-trim:{stated}"]
    return []


def _text_box_edge_declarations(
        block: object) -> list:
    """The block's stated text box edge
    as one fixed style declaration:
    which edge of the text a trim aligns
    the block's box to — the over edge
    then the under, or the one keyword
    naming both — as the book stated it.
    Extraction already reduces the edge
    to its canonical form (the nearest
    container's edge already stamped on
    the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction,
    whatever a hand-built block carries,
    and a stated auto/reset rides as
    nothing, leaving the browser to
    choose the edge. The edge only ever
    chooses where a trim aligns — no
    word is moved or hidden — and where
    the browser does not support the
    property (or no trim is stated) the
    block reads as before; the words
    stay on the page and the reader's
    own controls outside the block are
    unaffected. The print stylesheet's
    ``text-box-edge:auto!important``
    still wins over this declaration, so
    paper carries the browser's edge."""
    _load_text_extractors()
    stated = normalize_text_box_edge(
        getattr(block, "text_box_edge", ""))
    if stated:
        return [f"text-box-edge:{stated}"]
    return []


def _margin_trim_declarations(
        block: object) -> list:
    """The block's stated margin trim as
    one fixed style declaration: which of
    the container's edges its children's
    margins are trimmed at — block-start,
    block-end, inline-start, inline-end,
    in canonical order — as the book
    stated it. Extraction already reduces
    the trim to the canonical combination
    (the nearest container's trim already
    stamped on the blocks inside it); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction, whatever
    a hand-built block carries, and a
    stated none/reset rides as nothing,
    leaving child margins standing. The
    trim only ever takes child margin
    space away at the container's edges —
    no word is moved or hidden — and
    where the browser does not support
    the property the block reads with its
    margins standing; the words stay on
    the page and the reader's own
    controls outside the block are
    unaffected. The print stylesheet's
    ``margin-trim:none!important`` still
    wins over this declaration, so paper
    carries the standing margins."""
    _load_text_extractors()
    stated = normalize_margin_trim(
        getattr(block, "margin_trim", ""))
    if stated:
        return [f"margin-trim:{stated}"]
    return []


def _initial_letter_align_declarations(
        block: object) -> list:
    """The block's stated initial letter
    alignment as one fixed style
    declaration: how the drop cap the
    book set — the first letter sized by
    ``initial-letter`` — aligns against
    the text beside it, alphabetic,
    hanging, or ideographic, as the book
    stated it. Extraction already reduces
    the alignment to the one canonical
    keyword (the nearest container's
    alignment already stamped on the
    blocks inside it); this re-checks it
    with the shared normalizer so the
    declaration is uninjectable by
    construction, whatever a hand-built
    block carries, and a stated
    auto/reset rides as nothing, leaving
    the automatic alignment chosen from
    the letter's own script. The
    alignment only ever aligns a first
    letter the book itself marks — no
    letter is invented or moved — and
    where the browser does not support
    the property the block reads at the
    automatic alignment; the words stay
    on the page and the reader's own
    controls outside the block are
    unaffected. The print stylesheet's
    ``initial-letter-align:auto!important``
    still wins over this declaration, so
    paper carries the automatic
    alignment."""
    _load_text_extractors()
    stated = normalize_initial_letter_align(
        getattr(block, "initial_letter_align", ""))
    if stated:
        return [f"initial-letter-align:{stated}"]
    return []


def _font_palette_declarations(
        block: object) -> list:
    """The block's stated font palette as
    one fixed style declaration: which
    palette of a colour font the text is
    drawn with — the font's own light or
    dark palette, or a custom palette
    name the book states — as the book
    stated it. Extraction already
    reduces the palette to the one
    canonical keyword or bounded custom
    name (the nearest container's
    palette already stamped on the
    blocks inside it, a stated ``normal``
    reset riding as itself); this
    re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction,
    whatever a hand-built block carries.
    The ``@font-palette-values``
    definitions that would define a
    custom name are not read, so the
    browser resolves a stated name only
    if it is defined there, and an
    undefined name leaves the font's own
    palette standing. The palette only
    ever chooses among the colour font's
    own palettes — no colour is invented
    and no word is moved or hidden — and
    where the browser or the font does
    not support the property the block
    reads in the font's own palette; the
    words stay on the page and the
    reader's own controls outside the
    block are unaffected. The print
    stylesheet's
    ``font-palette:normal!important``
    still wins over this declaration, so
    paper carries the font's own
    palette."""
    _load_text_extractors()
    stated = normalize_font_palette(
        getattr(block, "font_palette", ""))
    if stated:
        return [f"font-palette:{stated}"]
    return []


def _overflow_anchor_declarations(
        block: object) -> list:
    """The block's stated scroll
    anchoring as one fixed style
    declaration: whether the browser
    may hold the scroll position
    against this block when content
    above it changes size — a stated
    ``none`` stilling that anchoring,
    as a chat-like or log-like
    passage a book sets so the view
    must not jump — as the book
    stated it. Extraction already
    reduces the anchoring to the one
    canonical keyword (the nearest
    container's ``none`` already
    stamped on the blocks inside it,
    a stated ``auto`` reset riding
    as nothing, leaving the
    browser's own anchoring
    standing); this re-checks it
    with the shared normalizer so
    the declaration is uninjectable
    by construction, whatever a
    hand-built block carries. The
    anchoring only ever tells the
    browser whether it may hold the
    scroll position against this
    block — no word is moved or
    hidden — and where the browser
    does not support the property
    the block anchors as before; the
    words stay on the page and the
    reader's own controls outside
    the block are unaffected. The
    print stylesheet's
    ``overflow-anchor:auto!important``
    still wins over this
    declaration, so paper carries
    the browser's own anchoring."""
    _load_text_extractors()
    stated = normalize_overflow_anchor(
        getattr(block, "overflow_anchor", ""))
    if stated:
        return [f"overflow-anchor:{stated}"]
    return []


def _hyphenate_limit_chars_declarations(
        block: object) -> list:
    """The block's stated hyphenation
    limits as one fixed style
    declaration: how short a word may
    be and still break across lines,
    and how few characters may be left
    before and after the break, as the
    book stated them. Extraction
    already reduces the limits to the
    canonical one to three integers
    (the nearest container's limits
    already stamped on the blocks
    inside it, a stated ``auto`` reset
    riding as nothing, leaving the
    reader's own limits standing);
    this re-checks them with the
    shared normalizer so the
    declaration is uninjectable by
    construction, whatever a
    hand-built block carries. The
    limits only govern where a word
    may break — no word is moved or
    hidden — and where the browser
    does not support the property the
    block breaks by the browser's own
    limits; the words stay on the page
    and the reader's own controls
    outside the block are unaffected.
    The print stylesheet's
    ``hyphenate-limit-chars:auto!important``
    still wins over this declaration,
    so paper carries the reader's own
    limits."""
    _load_text_extractors()
    stated = normalize_hyphenate_limit_chars(
        getattr(block, "hyphenate_limit_chars", ""))
    if stated:
        return [f"hyphenate-limit-chars:{stated}"]
    return []


def _hyphenate_limit_lines_declarations(
        block: object) -> list:
    """The block's stated
    consecutive-hyphenated-line limit
    as one fixed style declaration:
    how many lines in a row may end
    with a hyphen before the next
    line must break whole, as the
    book stated it. Extraction
    already reduces the limit to the
    canonical integer (the nearest
    container's limit already stamped
    on the blocks inside it, a stated
    ``no-limit`` reset riding as
    nothing, leaving no cap standing);
    this re-checks it with the shared
    normalizer so the declaration is
    uninjectable by construction,
    whatever a hand-built block
    carries. The limit only governs
    how many lines in a row may end
    hyphenated — no word is moved or
    hidden — and where the browser
    does not support the property the
    block breaks by the browser's own
    limit; the words stay on the page
    and the reader's own controls
    outside the block are unaffected.
    The print stylesheet's
    ``hyphenate-limit-lines:no-limit!important``
    still wins over this declaration,
    so paper carries no cap."""
    _load_text_extractors()
    stated = normalize_hyphenate_limit_lines(
        getattr(block, "hyphenate_limit_lines", ""))
    if stated:
        return [f"hyphenate-limit-lines:{stated}"]
    return []


def _hyphenate_limit_zone_declarations(
        block: object) -> list:
    """The block's stated
    hyphenation zone as one fixed
    style declaration: the space at
    the end of a line within which
    hyphenation is avoided, as the
    book stated it. Extraction
    already reduces the zone to the
    bounded canonical length or
    percentage (the nearest
    container's zone already
    stamped on the blocks inside
    it, a stated zero reset riding
    as nothing, leaving no zone
    standing); this re-checks it
    with the shared normalizer so
    the declaration is uninjectable
    by construction, whatever a
    hand-built block carries. The
    zone only governs whether a
    word near the line's end may
    break — no word is moved or
    hidden — and where the browser
    does not support the property
    the block breaks by the
    browser's own zone; the words
    stay on the page and the
    reader's own controls outside
    the block are unaffected. The
    print stylesheet's
    ``hyphenate-limit-zone:0!important``
    still wins over this
    declaration, so paper carries
    no zone."""
    _load_text_extractors()
    stated = normalize_hyphenate_limit_zone(
        getattr(block, "hyphenate_limit_zone", ""))
    if stated:
        return [f"hyphenate-limit-zone:{stated}"]
    return []


def _outline_declarations(block: object) -> list:
    """The block's stated outline as fixed style
    declarations: a boxed aside's ring shows around
    the panel its border or shading already shows,
    set off the box by its stated offset where one
    rides with it, instead of flattening to the
    reader's ringless one. Extraction already
    reduces the outline to one bounded canonical
    value (a width clamped to 0–0.5em or a width
    keyword, an allowlisted style, a bounded
    colour, an offset clamped to ±1em, the nearest
    container's outline already stamped on the
    blocks inside it); this re-checks both with the
    shared normalizers so the declarations are
    uninjectable by construction, whatever a
    hand-built block carries, and a stated
    none/reset rides as nothing, leaving no ring.
    An offset stated without a visible outline
    shows nothing and rides as nothing too. On a
    block with no border or shading the ring stands
    around the block's own box, as in a browser."""
    _load_text_extractors()
    outline = normalize_outline(
        getattr(block, "outline", ""))
    if not outline:
        return []
    declarations = [f"outline:{outline}"]
    offset = normalize_outline_offset(
        getattr(block, "outline_offset", ""))
    if offset:
        declarations.append(
            f"outline-offset:{offset}")
    return declarations


def _clear_declarations(block: object) -> list:
    """The block's stated clear as one fixed style
    declaration: the heading after a pull quote starts below
    it instead of wrapping beside it. Extraction already
    reduces the clear to one of three words and never keeps
    any CSS text; this checks again so the declaration is
    uninjectable by construction, whatever a hand-built
    block carries."""
    clear = getattr(block, "clear", "")
    if clear in ("left", "right", "both"):
        return [f"clear:{clear}"]
    return []


def _width_declarations(block: object) -> list:
    """The block's stated width constraints as fixed style
    declarations: a poem set to a narrow measure keeps
    that measure instead of flattening to the reader's
    whole column, and a stanza asking for a least width
    keeps it where the column allows. Extraction already
    reduces each constraint to one bounded canonical
    length (a maximum clamped to 8–60em or 15–100%, a
    minimum to 0–32em or 0–100%; a logical size the book
    stated — ``inline-size`` in horizontal writing,
    ``block-size`` in vertical — already rides here as
    the physical width it names); this re-checks both
    with the shared normalizers so the declarations are
    uninjectable by construction, whatever a hand-built
    block carries. A minimum is further capped at the
    column it sits in — ``min(<value>,100%)`` — so it can
    never force horizontal overflow on a narrow screen,
    where a stated maximum simply gives way to the
    screen the same way."""
    _load_text_extractors()
    declarations = []
    width = normalize_width(
        getattr(block, "width", ""))
    if width:
        declarations.append(
            f"width:min({width},100%)")
    max_width = normalize_max_width(
        getattr(block, "max_width", ""))
    if max_width:
        declarations.append(f"max-width:{max_width}")
    min_width = normalize_min_width(
        getattr(block, "min_width", ""))
    if min_width:
        declarations.append(
            f"min-width:min({min_width},100%)")
    return declarations


def _height_declarations(block: object) -> list:
    """The block's stated height constraints as fixed style
    declarations: a boxed panel keeps the height the book
    states instead of flattening to its words alone.
    Extraction already reduces each constraint to one
    bounded canonical length (an exact height clamped to
    2–40em or 10–100%, a maximum to 6–80em or 15–100%, a
    minimum to 0–24em or 0–100%; a logical size the book
    stated — ``block-size`` in horizontal writing,
    ``inline-size`` in vertical — already rides here as
    the physical height it names); this re-checks each
    with the shared normalizers so the declarations are
    uninjectable by construction, whatever a hand-built
    block carries. A stated exact height is shown as a
    floor — ``min-height`` — never as ``height`` itself,
    so a block whose words need more room grows instead
    of clipping them or spilling them over what follows;
    beside a stated minimum the larger floor stands, as
    in a browser. Either floor is further capped at
    60% of the viewport height, so no book can force a
    screenful of blank space. A stated maximum is
    further capped at 80% of the viewport height and
    shown with ``overflow:auto``, so words past the
    maximum scroll inside the panel instead of spilling
    over what follows or being clipped away."""
    _load_text_extractors()
    declarations = []
    floors = []
    min_height = normalize_min_height(
        getattr(block, "min_height", ""))
    if min_height:
        floors.append(min_height)
    height = normalize_height(
        getattr(block, "height", ""))
    if height:
        floors.append(height)
    if len(floors) == 2:
        declarations.append(
            f"min-height:min(max({floors[0]},"
            f"{floors[1]}),60vh)")
    elif floors:
        declarations.append(
            f"min-height:min({floors[0]},60vh)")
    max_height = normalize_max_height(
        getattr(block, "max_height", ""))
    if max_height:
        declarations.append(
            f"max-height:min({max_height},80vh)")
        declarations.append("overflow:auto")
    return declarations


def _vertical_spacing_declarations(block: object) -> list:
    """The block's stated vertical spacing as fixed
    style declarations: a section set apart by a stated
    gap, a boxed aside's breathing room, keeps it
    instead of flattening to the reader's own paragraph
    spacing. Extraction already reduces each side to
    one bounded canonical length (a margin clamped to
    0–6em or 0–20%, a padding to 0–4em or 0–15%; the
    logical block spellings already ride here as the
    top/bottom they name, a container's spacing already
    stamped on its first/last block); this re-checks
    each with the shared normalizers so the
    declarations are uninjectable by construction,
    whatever a hand-built block carries, and a stated
    zero/reset rides as nothing, leaving the reader's
    own spacing in place. A stated page break's fixed
    gap still stands over a stated top margin (it is
    emitted after this), so a fresh page never starts
    flush in the continuous column."""
    _load_text_extractors()
    declarations = []
    for prop, normalize in (
            ("margin-top", normalize_margin_top),
            ("margin-bottom", normalize_margin_bottom),
            ("padding-top", normalize_padding_top),
            ("padding-bottom", normalize_padding_bottom)):
        value = normalize(getattr(
            block, prop.replace("-", "_"), ""))
        if value:
            declarations.append(f"{prop}:{value}")
    return declarations


def _page_break_declarations(block: object) -> list:
    """The block's stated page break as fixed style
    declarations: the part title the book starts on a
    fresh page stands apart from what precedes it — a real
    page break where the reader is paged or printed, and
    one fixed gap in the continuous column, where
    ``break-before`` alone would show nothing. Extraction
    already reduces the break to one bit and never keeps
    any CSS text; this checks again (the bit itself, not
    mere truthiness) so the declarations are uninjectable
    by construction, whatever a hand-built block carries."""
    if getattr(block, "page_break_before", False) is True:
        return ["break-before:page", "margin-top:3em"]
    return []


# The only multi-column kinds a block or cell may carry,
# mirroring extraction's allowlist: a stated count of
# 2-4, a bucketed stated width, or both, with the
# stated rule between the columns after a colon when
# the book states a visible one and the stated gap
# step after a tilde when it states one other than
# this reader's default — or ``span``, the block the
# book sets across every column, which carries no
# declarations of its own and reads at the full
# width between the column boxes it interrupts.
_COLUMN_RULE_STYLES = (
    "solid", "dotted", "dashed", "double", "groove",
    "ridge", "inset", "outset")
_COLUMN_RULE_WIDTHS = ("thin", "medium", "thick")
_COLUMN_BASE_KINDS = (
    {str(count) for count in (2, 3, 4)}
    | {f"w{step}" for step in (10, 14, 18, 24)}
    | {f"{count}w{step}" for count in (2, 3, 4)
       for step in (10, 14, 18, 24)})
_COLUMN_GAP_STEPS = ("g0", "g05", "g1", "g3", "g4")
_COLUMN_GAP_EM = {"g0": "0", "g05": "0.5", "g1": "1",
                  "g3": "3", "g4": "4"}
_COLUMN_RULED_KINDS = _COLUMN_BASE_KINDS | {
    f"{base}:{style}-{width}"
    for base in _COLUMN_BASE_KINDS
    for style in _COLUMN_RULE_STYLES
    for width in _COLUMN_RULE_WIDTHS}
_COLUMN_FILLS = ("auto", "balance-all")
_COLUMN_GAPPED_KINDS = (_COLUMN_RULED_KINDS
                        | {f"{kind}~{step}"
                           for kind in _COLUMN_RULED_KINDS
                           for step in _COLUMN_GAP_STEPS})
_COLUMN_KINDS = (_COLUMN_GAPPED_KINDS
                 | {f"{kind}={fill}"
                    for kind in _COLUMN_GAPPED_KINDS
                    for fill in _COLUMN_FILLS}
                 | {"span"})


def _columns_kind(block: object) -> str:
    """The block's stated multi-column kind, re-checked
    against the allowlist, or "" — extraction already
    reduces the book's ``column-count``/``column-width``/
    ``columns``, its ``column-rule``/``column-gap``/
    ``column-fill``, and its ``column-span`` to one
    kind and
    never keeps any CSS text; this checks again so the
    declarations below are uninjectable by construction,
    whatever a hand-built block carries."""
    kind = getattr(block, "columns", "")
    return kind if kind in _COLUMN_KINDS else ""


def _columns_declarations(block: object) -> list:
    """The block's (or cell's) stated multi-column
    layout as fixed style declarations: the stated
    count (or, for a width alone, at most four) with
    the stated width step as the least width a column
    may take — 14em when the book stated a count alone
    — so on a narrow screen the columns give way to
    fewer, wider ones instead of squeezing, the
    stated gap at its bucketed step (this reader's
    two-em default when the book states none, or
    states that step), and the stated rule between
    the columns at its bucketed width and style in
    the reader's own text color (the book's stated
    color is never kept) when the kind carries one,
    and the stated fill (``auto`` filling each column
    in turn, ``balance-all`` balancing even across a
    spanner; the initial ``balance`` is this reader's
    own default and rides unstated) when it carries
    one. Only the allowlisted kind is read, so the
    rule, gap, and fill show only where the columns
    themselves
    do, and a ``span`` block — set across the
    columns, not in them — carries none."""
    kind = _columns_kind(block)
    if not kind or kind == "span":
        return []
    kind, _, fill = kind.partition("=")
    kind, _, gap = kind.partition("~")
    gap_em = _COLUMN_GAP_EM.get(gap, "2")
    base, _, rule = kind.partition(":")
    if base.startswith("w"):
        declarations = ["column-count:4",
                        f"column-width:{base[1:]}em",
                        f"column-gap:{gap_em}em"]
    else:
        count, _, width = base.partition("w")
        declarations = [f"column-count:{count}",
                        f"column-width:{width or '14'}em",
                        f"column-gap:{gap_em}em"]
    if rule:
        rule_style, _, rule_width = rule.rpartition("-")
        if (rule_style in _COLUMN_RULE_STYLES
                and rule_width in _COLUMN_RULE_WIDTHS):
            declarations.append(
                f"column-rule:{rule_width} {rule_style} "
                "currentColor")
    if fill in _COLUMN_FILLS:
        declarations.append(f"column-fill:{fill}")
    return declarations


def _break_inside_declarations(block: object) -> list:
    """The block's (or cell's, or group's) stated
    keep-together as one fixed style declaration: the
    stanza, figure, quotation, row, or cell the book
    asks not to split stays whole where the reader is
    paged or printed, instead of breaking across the
    page or column. Extraction already reduces the
    value to one of three words and never keeps any
    CSS text; this checks again so the declaration is
    uninjectable by construction, whatever a hand-built
    block carries."""
    break_inside = getattr(block, "break_inside", "")
    if break_inside in ("avoid", "avoid-page",
                        "avoid-column"):
        return [f"break-inside:{break_inside}"]
    return []


def _orphans_widows_declarations(block: object) -> list:
    """The block's (or cell's, or group's) stated line
    counts as fixed style declarations: the paragraph
    the book asks not to strand one line at a page's
    or column's foot (``orphans``) or head
    (``widows``) keeps the fewest lines it states
    where the reader is paged or printed. Extraction
    already reduces each count to one allowlisted
    integer from 1 to 10 (a stated or inherited 2,
    the initial value, stamps nothing) and never
    keeps any CSS text; this checks again so the
    declarations are uninjectable by construction,
    whatever a hand-built block carries."""
    declarations = []
    for prop in ("orphans", "widows"):
        count = getattr(block, prop, "")
        if count in ("1", "3", "4", "5", "6", "7", "8",
                     "9", "10"):
            declarations.append(f"{prop}:{count}")
    return declarations


def _align_last_declarations(block: object) -> list:
    """The block's (or cell's, or group's) stated
    last-line alignment as one fixed style declaration:
    the justified paragraph whose last line the book
    centres, or the signature block whose last line it
    sets at the end, keeps that last line where the
    book set it instead of flattening to the reader's
    own. Extraction already reduces the value to one
    of six words (a stated or inherited ``auto``, the
    initial value, stamps nothing) and never keeps any
    CSS text; this checks again so the declaration is
    uninjectable by construction, whatever a hand-built
    block carries."""
    align_last = getattr(block, "align_last", "")
    if align_last in ("left", "right", "center",
                      "justify", "start", "end"):
        return [f"text-align-last:{align_last}"]
    return []


def _writing_mode_declarations(block: object) -> list:
    """The block's (or cell's) stated writing mode as fixed
    style declarations: a vertical block shows in
    vertical columns from the one fixed declaration its
    mode names, a stated horizontal block as horizontal
    lines (the reset a vertical container's nested
    passage needs). Extraction already reduces the mode
    to one of three words; this checks again so the
    declarations are uninjectable by construction,
    whatever a hand-built block carries. A vertical
    block also gets one fixed ``max-height`` and
    ``overflow-x:auto``: unbounded, a chapter-long
    vertical paragraph is a single strip taller than the
    screen inside the reader's horizontal column, while
    bounded at most of the viewport height its columns
    wrap sideways and scroll within the column instead
    of widening the page."""
    writing_mode = getattr(block, "writing_mode", "")
    if writing_mode in ("vertical-rl", "vertical-lr"):
        return [f"writing-mode:{writing_mode}",
                "max-height:70vh", "overflow-x:auto"]
    if writing_mode == "horizontal-tb":
        return ["writing-mode:horizontal-tb"]
    return []


def _text_orientation_declarations(block: object) -> list:
    """The block's (or cell's) stated text orientation
    as one fixed style declaration: a vertical block's
    glyphs show upright, mixed, or sideways as the book
    states (``mixed`` the reset a nested passage inside
    an upright or sideways container needs).
    Extraction already reduces the orientation to one
    of three words; this checks again so the
    declaration is uninjectable by construction,
    whatever a hand-built block carries."""
    text_orientation = getattr(block, "text_orientation", "")
    if text_orientation in ("upright", "mixed", "sideways"):
        return [f"text-orientation:{text_orientation}"]
    return []


def _text_combine_declarations(block: object) -> list:
    """The block's (or cell's) stated text combine
    as one fixed style declaration: a vertical
    block's short runs show combined horizontally
    inside the column (tate-chu-yoko) as the book
    states (``none`` the reset a nested passage
    inside a combined container needs).
    Extraction already reduces the combine to one
    of five values; this checks again so the
    declaration is uninjectable by construction,
    whatever a hand-built block carries."""
    text_combine = getattr(block, "text_combine", "")
    if text_combine in ("all", "none", "digits 2",
                        "digits 3", "digits 4"):
        return [f"text-combine-upright:{text_combine}"]
    return []


def _align_attr(block: object) -> str:
    """The block's stated alignment, last-line alignment,
    first-line indent, and preserved line breaks as one
    style attribute, or "".
    Extraction already reduces alignment to one of six words
    (the logical ``start``/``end`` included, set by the
    browser against the block's stated direction), indent to
    one of two, and white-space to one of four preserved
    words; this checks again so the attribute is uninjectable
    by construction, whatever a hand-built block carries; the
    line-break declaration is ``_break_declarations``' fixed
    one around the escaped text."""
    declarations = []
    align = getattr(block, "align", "")
    if align in ("left", "right", "center", "justify",
                 "start", "end"):
        declarations.append(f"text-align:{align}")
    declarations.extend(_align_last_declarations(block))
    declarations.extend(_indent_declarations(block))
    declarations.extend(_line_height_declarations(block))
    declarations.extend(_inset_declarations(block))
    declarations.extend(_shaded_declarations(block))
    declarations.extend(_bordered_declarations(block))
    declarations.extend(
        _border_radius_declarations(block))
    declarations.extend(_box_shadow_declarations(block))
    declarations.extend(_text_shadow_declarations(block))
    declarations.extend(_filter_declarations(block))
    declarations.extend(
        _transform_declarations(block))
    declarations.extend(
        _mix_blend_mode_declarations(block))
    declarations.extend(
        _background_blend_mode_declarations(block))
    declarations.extend(
        _isolation_declarations(block))
    declarations.extend(
        _box_decoration_break_declarations(block))
    declarations.extend(
        _hyphenate_character_declarations(block))
    declarations.extend(
        _initial_letter_declarations(block))
    declarations.extend(
        _text_box_trim_declarations(block))
    declarations.extend(
        _text_box_edge_declarations(block))
    declarations.extend(
        _margin_trim_declarations(block))
    declarations.extend(
        _initial_letter_align_declarations(block))
    declarations.extend(
        _font_palette_declarations(block))
    declarations.extend(
        _overflow_anchor_declarations(block))
    declarations.extend(
        _hyphenate_limit_chars_declarations(block))
    declarations.extend(
        _hyphenate_limit_lines_declarations(block))
    declarations.extend(
        _hyphenate_limit_zone_declarations(block))
    declarations.extend(
        _overflow_declarations(block))
    declarations.extend(
        _scroll_behavior_declarations(block))
    declarations.extend(
        _overscroll_behavior_declarations(block))
    declarations.extend(
        _scroll_snap_type_declarations(block))
    declarations.extend(
        _scroll_snap_align_declarations(block))
    declarations.extend(
        _scroll_snap_stop_declarations(block))
    declarations.extend(
        _scroll_margin_declarations(block))
    declarations.extend(
        _scroll_padding_declarations(block))
    declarations.extend(
        _scrollbar_width_declarations(block))
    declarations.extend(
        _scrollbar_color_declarations(block))
    declarations.extend(
        _scrollbar_gutter_declarations(block))
    declarations.extend(
        _cursor_declarations(block))
    declarations.extend(
        _user_select_declarations(block))
    declarations.extend(
        _touch_action_declarations(block))
    declarations.extend(
        _font_feature_settings_declarations(block))
    declarations.extend(
        _font_variation_settings_declarations(block))
    declarations.extend(
        _font_language_override_declarations(block))
    declarations.extend(
        _font_kerning_declarations(block))
    declarations.extend(_outline_declarations(block))
    declarations.extend(_clear_declarations(block))
    declarations.extend(_width_declarations(block))
    declarations.extend(_height_declarations(block))
    declarations.extend(
        _vertical_spacing_declarations(block))
    declarations.extend(_page_break_declarations(block))
    declarations.extend(_break_inside_declarations(block))
    declarations.extend(_orphans_widows_declarations(block))
    declarations.extend(_writing_mode_declarations(block))
    declarations.extend(
        _text_orientation_declarations(block))
    declarations.extend(
        _text_combine_declarations(block))
    declarations.extend(_break_declarations(block))
    if declarations:
        return ' style="' + ";".join(declarations) + '"'
    return ""


def _dir_attr(block: object) -> str:
    """The block's (or cell's) stated text direction as a
    ``dir`` attribute, or "". Extraction already reduces
    direction to one of two words; this re-checks it with
    the shared ``normalize_direction`` (a forged
    ``initial`` stating ``ltr`` again, ``inherit``/
    ``unset`` and every hostile value stating nothing) so
    the attribute is uninjectable by construction,
    whatever a hand-built block carries."""
    _load_text_extractors()
    direction = normalize_direction(
        getattr(block, "direction", ""))
    if direction:
        return f' dir="{direction}"'
    return ""


def _stated_lang_attr(block: object) -> str:
    """The block's (or cell's) stated language as a
    ``lang`` attribute, or "". Extraction already reduces
    the book's ``lang``/``xml:lang`` claim to a short
    normalized tag; this re-validates it with the shared
    ``normalize_language_tag`` so the attribute is
    uninjectable by construction, whatever a hand-built
    block carries."""
    _load_text_extractors()
    tag = normalize_language_tag(getattr(block, "language", ""))
    return f' lang="{tag}"' if tag else ""


# The public-domain source edition behind the bundled classics
# wraps every book in its own English opening notes and full
# license, between these exact markers, and splits the spine into
# auto-sized chunks. Detection is deliberately strict — the START
# marker as a whole block early in the book, with the source's own
# opening note before it — so a book merely discussing that source,
# or quoting a marker in prose, is never rearranged. Presentation
# only: the verified bytes and the extraction never change, and
# nothing detected here is dropped, only moved to the end.
_SOURCE_START = re.compile(
    r"\*\*\* START OF THE PROJECT GUTENBERG EBOOK .+ \*\*\*")
_SOURCE_END_PREFIX = "*** END OF THE PROJECT GUTENBERG EBOOK "
_SOURCE_OPENING = "This eBook is for the use of anyone"
# How early the START marker must sit, in top-level blocks: the
# real opening (cover, note, title and credit lines) is a dozen or
# so blocks, so this is generous without reaching into a book.
_SOURCE_EARLY_BLOCKS = 80


def _plain_block_text(block: object) -> str | None:
    """One top-level text block's whitespace-folded words, or None
    for an image, a collapsible section, or a figure — the source
    markers are plain paragraphs, never nested furniture."""
    _load_text_extractors()
    if not isinstance(block, str) or isinstance(
            block, (EpubDetails, EpubFigure)):
        return None
    return " ".join(block.split())


def _flow_with_title_heading(chapter) -> list:
    """One chapter's blocks with the heading that became its
    title standing where the edition put it: before the first
    text block, after any image placed before it -- the exact
    place extraction dropped it from. A chapter that dropped
    nothing keeps its own flow object."""
    heading = getattr(chapter, "title_heading", None)
    if not isinstance(heading, str) or not heading:
        return chapter.blocks
    flow = list(chapter.blocks)
    at = next((position for position, block in enumerate(flow)
               if isinstance(block, str)), len(flow))
    flow.insert(at, heading)
    return flow


def _split_source_edition(flows) -> list | None:
    """``[(book blocks, source blocks), ...]`` per chapter flow
    when the book is that source edition, else None. Blocks up to
    and including the START marker, and blocks from the END marker
    onward (when there is one), are the source's; everything between
    is the book, in its original order and chapter grouping, so
    lists, tables, images, and internal links render as before.
    The flows arrive with each file's dropped title heading
    restored, so a heading is sorted by where it stands -- the
    source's own opening heading to the source's words, a chapter
    that opens a chunk to the book -- never by what it says."""
    flat = [(position, block)
            for position, flow in enumerate(flows)
            for block in flow]
    start = None
    opening_seen = False
    for index, (_, block) in enumerate(
            flat[:_SOURCE_EARLY_BLOCKS]):
        text = _plain_block_text(block)
        if text is None:
            continue
        if text.startswith(_SOURCE_OPENING):
            opening_seen = True
        elif opening_seen and _SOURCE_START.fullmatch(text):
            start = index
            break
    if start is None:
        return None
    end = len(flat)
    for index in range(start + 1, len(flat)):
        text = _plain_block_text(flat[index][1])
        if (text is not None
                and text.startswith(_SOURCE_END_PREFIX)
                and " ***" in text):
            end = index
            break
    split = [([], []) for _ in flows]
    for index, (position, block) in enumerate(flat):
        book_blocks, source_blocks = split[position]
        if start < index < end:
            book_blocks.append(block)
        elif index < start and _plain_block_text(block) is None:
            # The cover image sits before the source's notes; it is
            # the book's face, not furniture, so it stays up front.
            book_blocks.append(block)
        else:
            source_blocks.append(block)
    return split


def _fold_heading(text: str) -> str:
    """A heading folded for comparison, as the site's index folds
    it: lowercase, accents off, punctuation to spaces."""
    decomposed = unicodedata.normalize(
        "NFKD", " ".join(text.split()).lower())
    bare = "".join(char for char in decomposed
                   if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", bare).strip()


def _indexable_heading(text: str, book: str, author: str,
                       previous: str) -> bool:
    """Whether a heading says something an index can use — the
    site's ``vale()`` rule: not a line of dots, not the title page's
    "por"/"by", the book's own title, or the author's name, not the
    source's furniture, not a consecutive duplicate, not a paragraph
    wearing a heading's clothes. ``book``, ``author``, and
    ``previous`` arrive already folded."""
    if not text or len(text) > 160:
        return False
    if re.fullmatch(r"[.\s·—–-]+", text):
        return False
    folded = _fold_heading(text)
    if not folded or folded in ("por", "by"):
        return False
    if "project gutenberg" in folded:
        return False
    return folded not in (book, author, previous)


_DECLARATION_KINDS = {
    "capitulo": "chapter", "cap": "chapter", "chapter": "chapter",
    "parte": "part", "part": "part",
    "livro": "book", "book": "book", "tomo": "book",
    "canto": "canto", "secao": "section", "section": "section",
    "volume": "volume", "vol": "volume",
}
_DECLARATION = re.compile(
    r"(capitulo|cap|chapter|parte|part|livro|book|tomo|canto|"
    r"secao|section|volume|vol) ([0-9]{1,4}[oa]?|[ivxlcdm]{1,15})")
_ROMAN = re.compile(
    r"m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})")
_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100,
                 "d": 500, "m": 1000}


def _numeral_value(token: str) -> int | None:
    """One folded numeral as a number: Arabic (an ordinal's
    folded letter allowed) or a well-formed Roman numeral.
    A word that merely uses Roman letters (``civil``) is not
    a numeral, and neither is a malformed one (``ic``)."""
    if re.fullmatch(r"[0-9]{1,4}[oa]?", token):
        return int(re.sub(r"[oa]$", "", token))
    if not token or not _ROMAN.fullmatch(token):
        return None
    total = 0
    for position, letter in enumerate(token):
        value = _ROMAN_VALUES[letter]
        following = (_ROMAN_VALUES[token[position + 1]]
                     if position + 1 < len(token) else 0)
        total += -value if value < following else value
    return total or None


def _bare_numeral(text: str, opening: bool = False) -> int | None:
    """A numeral standing alone, as many editions set a chapter:
    ``I`` in a heading of its own above the title, or opening a
    label (``I — Do titulo.``, ``II REFORMAS RADICAES``). Roman
    numerals must be stated in capitals and well formed, Arabic
    ones short enough not to be a year, and an opening Arabic
    numeral needs its dash -- so ``D. Gloria.``, ``1899``, and
    ``3 dias depois`` state no chapter here."""
    stated = " ".join(text.split())
    if opening:
        match = re.match(
            r"([IVXLCDM]{1,15})(?:\s*[—–-]\s+|\s+)"
            r"|([0-9]{1,3})\s*[—–-]\s+", stated)
        if match is None:
            return None
        token = match.group(1) or match.group(2)
    else:
        match = re.fullmatch(
            r"([IVXLCDM]{1,15}|[0-9]{1,3})(\.?)", stated)
        if match is None or (match.group(2)
                             and len(match.group(1)) == 1
                             and match.group(1) in "DLCM"):
            return None
        token = match.group(1)
    return _numeral_value(token.lower())


def _chapter_declaration(text: str,
                         heading: bool = False,
                         ) -> tuple[str, int] | None:
    """``(kind, number)`` when a block states nothing but a
    division and its numeral -- ``CAPITULO CXXIX``, ``Capítulo
    12``, ``Parte II`` -- read folded, so accents, case, and an
    old edition's punctuation do not matter. Anything more (a
    title carrying its numeral, a sentence about a chapter) is
    not a declaration, and no numeral is ever read out of words
    that do not state one."""
    match = _DECLARATION.fullmatch(_fold_heading(text))
    if match is None:
        # A heading stating only its numeral declares a division
        # of no stated kind; a paragraph doing so may be anything.
        number = _bare_numeral(text) if heading else None
        return ("", number) if number is not None else None
    number = _numeral_value(match.group(2))
    if number is None:
        return None
    return _DECLARATION_KINDS[match.group(1)], number


def _label_declaration(label: str) -> tuple[str, int] | None:
    """The division an index label opens with, if any: a merged
    ``CAPITULO CXXIX — Sem remorsos``, a heading that carried
    its own numeral (``Capítulo 12: A feira``), or a bare
    declaration. Only the opening counts, so a title mentioning
    a chapter later (``Para intercalar no cap. CXXIX``) is not
    that chapter."""
    match = _DECLARATION.match(_fold_heading(label))
    if match is None:
        number = _bare_numeral(label, opening=True)
        if number is None and _bare_numeral(label) is not None:
            number = _bare_numeral(label)
        return ("", number) if number is not None else None
    rest = _fold_heading(label)[match.end():]
    if rest and not rest.startswith(" "):
        return None
    number = _numeral_value(match.group(2))
    if number is None:
        return None
    return _DECLARATION_KINDS[match.group(1)], number


_KINDS_ASKED = ("capitulo|cap|chapter|parte|part|livro|book|tomo|"
                "canto|secao|section|volume|vol")


def _asked_declaration(text: str) -> tuple[str, int] | None:
    """A division as a person asks for it in the chapter form,
    which is looser than a heading may be: ``capítulo 55``,
    ``cap. 55``, ``capítulo nº 55``, ``o capítulo LV``,
    ``ir ao capítulo 55``, ``55º capítulo``, ``capitulo55``.
    Only the asking is loosened, never the indexing -- a heading
    still has to state its division plainly to earn an entry --
    and anything past one division and its numeral (a title, a
    sentence) is no declaration here either, so it still
    searches by words. The caller refuses a signed numeral
    before trusting this: folding erases the sign."""
    folded = _fold_heading(text)
    folded = re.sub(
        r"^(?:ir|va|vai) (?:ao|a|para o|para a|para|pro|pra) ",
        "", folded)
    folded = re.sub(r"^(?:o|a|the) ", "", folded)
    folded = re.sub(rf"^({_KINDS_ASKED})([0-9])", r"\1 \2", folded)
    folded = re.sub(
        rf"^({_KINDS_ASKED}) (?:numero|number|num|n o|no|n) ",
        r"\1 ", folded)
    turned = re.fullmatch(
        rf"([0-9]{{1,4}}[oa]?|[ivxlcdm]{{1,15}}) ({_KINDS_ASKED})",
        folded)
    if turned is not None:
        folded = f"{turned.group(2)} {turned.group(1)}"
    match = _DECLARATION.fullmatch(folded)
    if match is None:
        return None
    number = _numeral_value(match.group(2))
    if number is None:
        return None
    return _DECLARATION_KINDS[match.group(1)], number


def _one_edit_apart(word: str, other: str) -> bool:
    """Whether two words differ by at most one letter, added,
    dropped, or changed -- an old edition's spelling of the
    catalog's word (``posthumas``/``postumas``, ``braz``/
    ``bras``), never a different word of the same shape."""
    if word == other:
        return True
    if abs(len(word) - len(other)) > 1:
        return False
    if len(word) == len(other):
        return sum(a != b for a, b in zip(word, other)) == 1
    short, long = sorted((word, other), key=len)
    return any(long[:at] + long[at + 1:] == short
               for at in range(len(long)))


_TITLE_PAGE_WORDS = frozenset({
    "de", "do", "da", "dos", "das", "e", "o", "a", "os", "as",
    "em", "por", "by", "the", "of", "and", "um", "uma"})


def _title_page_furniture(blocks, book: str, author: str) -> set:
    """The headings of an opening title page, by identity.

    An old edition sets its title across several headings before
    any body text (``MEMORIAS POSTHUMAS`` / ``DE`` / ``BRAZ
    CUBAS`` / ``POR`` / the author), in a spelling the catalog
    does not use, so no one heading equals the title. The rule
    stays narrow: at least three headings standing before the
    first body block, and only a heading whose every word is a
    title-page connective or a word of the catalog's title or
    author, one letter of old spelling allowed. A book opening
    on its first chapter keeps it, a heading saying anything
    else keeps its place, and nothing after the body begins is
    ever furniture -- in doubt, a chapter is kept.
    """
    headings = []
    for block in blocks:
        if not isinstance(block, str):
            continue
        kind = getattr(block, "kind", "p")
        if kind == "hr":
            continue
        if kind not in ("h1", "h2", "h3", "h4", "h5", "h6"):
            break
        headings.append(block)
    if len(headings) < 3:
        return set()
    words = f"{book} {author}".split()
    furniture = set()
    for block in headings:
        stated = _fold_heading(
            _plain_block_text(block) or "").split()
        if stated and all(
                word in _TITLE_PAGE_WORDS or any(
                    word == known
                    or (len(word) >= 4 and len(known) >= 4
                        and _one_edit_apart(word, known))
                    for known in words)
                for word in stated):
            furniture.add(id(block))
    return furniture


def _book_index(split, book: str, author: str):
    """``(entries, total)`` for the book's own index: entries as
    ``(block, label, level, character offset)`` over the book
    blocks of ``split``, and the book's character count.

    A division the body declares in a heading of its own
    (``CAPITULO CXXIX`` set above ``Sem remorsos``, as old
    editions set it, in a heading level the index never read)
    joins the title it introduces, so the index says which
    chapter each title is; the anchor stands on the declaration,
    where the chapter begins. A declaration whose title is no
    title -- a row of dots, a paragraph the edition did not mark
    as a heading -- stands as its own entry instead of leaving
    the chapter unfindable, and a heading stating no numeral
    gains none. The declaration only joins what follows it
    directly (a scene break or an image may stand between); body
    text ends it, so a numeral is never lent to a later heading.
    """
    flows = [book_blocks for book_blocks, _ in split]
    furniture = _title_page_furniture(
        [block for flow in flows for block in flow], book, author)
    found = []
    previous = ""
    offset = 0
    pending = None  # (block, stated, level, offset)

    def settle_pending():
        nonlocal pending, previous
        if pending is not None:
            found.append(pending)
            previous = _fold_heading(pending[1])
            pending = None

    for flow in flows:
        for block in flow:
            if not isinstance(block, str):
                continue
            kind = getattr(block, "kind", "p")
            text = _plain_block_text(block)
            here, offset = offset, offset + len(block)
            if kind == "hr":
                continue
            if text is None:
                settle_pending()  # a section or figure is body
                continue
            heading = kind in ("h1", "h2", "h3", "h4", "h5", "h6")
            level = min(4, int(kind[1])) if heading else 3
            # A bare numeral under a waiting declaration is that
            # chapter's title (a chapter really titled "13"), not
            # a division of its own; a stated one still is.
            if (heading or kind == "p") and _chapter_declaration(
                    text, heading=heading and pending is None) \
                    is not None:
                settle_pending()
                pending = (block, text, level, here)
                continue
            if heading and id(block) not in furniture \
                    and (kind in ("h1", "h2", "h3", "h4")
                         or pending is not None) \
                    and _indexable_heading(
                        text, book, author, previous):
                if pending is not None:
                    found.append((
                        pending[0], f"{pending[1]} — {text}",
                        level, pending[3]))
                    pending = None
                else:
                    found.append((block, text, level, here))
                previous = _fold_heading(text)
                continue
            settle_pending()
    settle_pending()
    return found, offset


def _chapter_display_labels(entries, language: str) -> dict:
    """Index labels a person can tell apart, by anchor.

    An edition in two volumes states ``III`` twice, and one
    real edition states it twice inside one section and once
    again in the next: a choice of three links all called
    ``III``, a chapter selector with the same three, and "you
    stopped at: VI" with no volume. Only a label the index
    really repeats gains anything -- a unique label reads
    exactly as the edition stated it, everywhere. A repeated
    one is prefixed with the heading the edition itself puts
    above its run of chapters (``VOLUME II · III``,
    ``AS CARTAS · III``): the nearest preceding division the
    body declared, or titled heading standing directly above
    a chapter, so title-page furniture and a publisher's line
    never become a section, and only a stated division or
    chapter gains one: a repeated title page ("EÇA DE
    QUEIROZ" opening each volume) must not be dressed in the
    previous volume's name. When even that leaves two entries
    with one name -- the edition's own repeated numeral --
    position among those names tells them apart, in plain
    words, and no chapter is renumbered. The index list carries
    this same naming: hidden clients measured bare repeated
    numerals there, indistinguishable to a screen reader and to
    anyone scanning, while the site promised the section in the
    index too. Nothing here changes
    an anchor, a percent, or which chapter a question finds;
    it only names what was already found.
    """
    counts: dict[str, int] = {}
    for _anchor, heading, _at in entries:
        counts[heading] = counts.get(heading, 0) + 1
    repeated = {label for label, n in counts.items() if n > 1}
    if not repeated:
        return {anchor: heading for anchor, heading, _at in entries}

    def chapter_like(label: str) -> bool:
        declared = _label_declaration(label)
        return declared is not None and declared[0] in (
            "", "chapter", "canto")

    context = ""
    shown = []
    for position, (anchor, heading, _at) in enumerate(entries):
        above = context
        declared = _label_declaration(heading)
        if declared is not None and declared[0] in (
                "part", "book", "section", "volume"):
            context = heading
        elif declared is None and position + 1 < len(entries) \
                and chapter_like(entries[position + 1][1]):
            context = heading
        if heading in repeated and declared is not None \
                and above and above != heading:
            named = above
            if len(named) > 80:
                named = named[:79].rstrip() + "…"
            shown.append((anchor, f"{named} · {heading}"))
        else:
            shown.append((anchor, heading))
    totals: dict[str, int] = {}
    for _anchor, name in shown:
        totals[name] = totals.get(name, 0) + 1
    seen: dict[str, int] = {}
    result = {}
    for anchor, name in shown:
        total = totals[name]
        if total > 1:
            seen[name] = seen.get(name, 0) + 1
            name = format_template(
                language, "{0} ({1} of {2} with this name)",
                name, seen[name], total)
        result[anchor] = name
    return result


def _shown_link_anchors(book, split) -> dict:
    """Generated anchor numbers by block identity, for the places
    the showing actually reaches -- and every link past
    it settled as words only.

    The walk is the rendering's own order and charge: the book
    blocks chapter by chapter, a section's and a figure's inner
    blocks where they stand, then the source's words with
    whatever budget is left. A block starting inside the budget
    is on the page, cut or whole; a link to a block (or a whole
    chapter) starting past it would point at an anchor the page
    does not carry, so it keeps its words and loses its click,
    exactly as a place extraction could not know does.
    """
    _load_text_extractors()
    shown = set()
    chapters = set()
    offset = [0]

    def note(blocks) -> None:
        for block in blocks:
            if isinstance(block, EpubDetails):
                if offset[0] < MAX_SHOWING_CHARS:
                    shown.add(id(block))
                note(block.summary_blocks)
                note(block.blocks)
            elif isinstance(block, EpubFigure):
                if offset[0] < MAX_SHOWING_CHARS:
                    shown.add(id(block))
                note(block.ordered_blocks)
            elif isinstance(block, str):
                if offset[0] < MAX_SHOWING_CHARS:
                    shown.add(id(block))
                offset[0] += len(block)

    for position, (book_blocks, _source) in enumerate(split):
        if offset[0] < MAX_SHOWING_CHARS:
            chapters.add(position)
        note(book_blocks)
    for _book_blocks, source_blocks in split:
        note(source_blocks)
    anchors = {id(block): number
               for number, block in book.link_targets.items()
               if id(block) in shown}
    numbers = set(anchors.values())
    for chapter in book.chapters:
        seen = set()
        for segment in _link_segments(chapter.blocks):
            if id(segment) in seen or not isinstance(
                    segment, EpubLink):
                continue
            seen.add(id(segment))
            if segment.anchor is not None:
                if segment.anchor not in numbers:
                    segment.unresolved = True
            elif segment.chapter is not None \
                    and segment.chapter not in chapters:
                segment.unresolved = True
    return anchors


def _target_span(state: dict, block: object) -> str:
    """The generated anchor one block answers to, or "" -- a name
    built from a bounded integer, never the book's own."""
    number = (state.get("target_anchors") or {}).get(id(block))
    if isinstance(number, int) and not isinstance(number, bool) \
            and 0 < number <= 100_000:
        return f'<span id="alvo-{number}"></span>'
    return ""


def _shown_heading_levels(flows, base: int) -> dict:
    """The edition's heading levels, as this page must show them.

    An edition numbers its headings for its own files, not for
    this page: one bundled classic sets its title page in ``h1``
    and every chapter in ``h4``/``h5``, so merely shifting every
    level down two put the chapters at ``h6`` under an ``h3``
    title page -- heading navigation in a screen reader skipped
    levels, and the deepest levels all flattened onto ``h6``
    (hidden clients, 2026-12-18). So the distinct levels the
    showing actually reaches, in the edition's own order, map to
    consecutive levels from ``base``: ``h2`` when the book's own
    headings are the top divisions under the page's ``h1`` (a
    source edition, whose chunk titles are never printed),
    ``h3`` when a printed chapter title already stands at ``h2``
    above them. Relative order is the edition's; no heading is
    promoted past one the edition put above it, no level is
    skipped, and only an edition using more distinct levels
    than HTML has left below the base shares ``h6`` at the very
    bottom. Headings inside a collapsible section or a figure
    count where they stand; a heading starting past the display
    budget is not on the page and does not bend the levels of
    the ones that are. Anchors are untouched: they are generated
    from the index, never from a level.
    """
    _load_text_extractors()
    found = set()
    offset = [0]

    def note(blocks) -> None:
        for block in blocks:
            if isinstance(block, EpubDetails):
                note(block.summary_blocks)
                note(block.blocks)
            elif isinstance(block, EpubFigure):
                note(block.ordered_blocks)
            elif isinstance(block, str):
                kind = getattr(block, "kind", "p")
                if (offset[0] < MAX_SHOWING_CHARS
                        and kind in ("h1", "h2", "h3", "h4",
                                     "h5", "h6")):
                    found.add(int(kind[1]))
                offset[0] += len(block)

    for flow in flows:
        note(flow)
    return {level: min(6, base + position)
            for position, level in enumerate(sorted(found))}


def _block_html(block: object, inner: str,
                anchor_id: str = "",
                heading_levels: dict | None = None) -> str:
    """One extracted block in the book's own structure: a heading
    below the chapter title's level, a quotation, a preformatted
    block, a scene break, or a plain paragraph, aligned as the
    book states. List items are grouped by the caller. The kind,
    alignment, direction, language, keep-together, writing
    mode, text orientation, and text combine are
    extraction's allowlists, never book markup."""
    kind = getattr(block, "kind", "p")
    if kind == "hr":
        # A scene break is a bare rule: its plain text
        # ("* * *", for search) is not shown, and no attribute
        # or style from the book rides along.
        return "<hr>"
    align = _align_attr(block)
    direction = _dir_attr(block)
    language = _stated_lang_attr(block)
    if kind in ("h1", "h2", "h3", "h4", "h5", "h6"):
        # The book's own map when the caller walked the whole
        # showing (``_shown_heading_levels``); a lone block with
        # no book around it keeps the plain shift below a chapter
        # title. A map entry is re-checked by shape, so no caller
        # can put a second ``h1`` or markup on the page.
        mapped = (heading_levels or {}).get(int(kind[1]))
        level = (mapped if isinstance(mapped, int)
                 and not isinstance(mapped, bool)
                 and 2 <= mapped <= 6
                 else min(6, int(kind[1]) + 2))
        # An index anchor, when this heading earned one: a name
        # this reader generated, re-checked by shape so no caller
        # can smuggle an attribute through it.
        anchor = (f' id="{anchor_id}"' if re.fullmatch(
            r"titulo-[0-9]+", anchor_id or "") else "")
        return (f"<h{level}{anchor}{direction}{language}{align}>"
                f"{inner}</h{level}>")
    if kind == "blockquote":
        return (f"<blockquote{direction}{language}{align}>"
                f"<p>{inner}</p></blockquote>")
    if kind == "pre":
        return f"<pre{direction}{language}{align}>{inner}</pre>"
    # A chapter declaration an edition set as a plain paragraph
    # can earn the index anchor a heading earns, checked by the
    # same shape.
    anchor = (f' id="{anchor_id}"' if re.fullmatch(
        r"titulo-[0-9]+", anchor_id or "") else "")
    return f"<p{anchor}{direction}{language}{align}>{inner}</p>"


FOOTER_LINE = "LIV keeps, VOX speaks — copies live on volunteers' shelves."


def _page(title: str, body: str, body_class: str = "",
          language: str = "pt-BR", refresh_url: str = "",
          refresh_seconds: int = 0) -> bytes:
    t = lambda source: translate(language, source)  # noqa: E731
    # body_class comes only from DisplaySettings.body_class(),
    # built from allowlisted words; escaped anyway so no caller
    # can smuggle an attribute through it.
    class_attr = f' class="{_esc(body_class)}"' if body_class else ""
    return (
        f"<!DOCTYPE html>\n<html lang=\"{language}\"><head>"
        "<meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<meta name=\"color-scheme\" content=\"light dark\">"
        # No script runs in this reader; a preparation page moves
        # on to the book by meta refresh alone. The URL is built by
        # the reader from a validated work ID and an allowlisted
        # destination, and escaped anyway.
        + (f'<meta http-equiv="refresh" content="{int(refresh_seconds)}; '
           f'url={_esc(refresh_url)}">'
           if refresh_url else "")
        # The home page titles itself "LIV — Biblioteca" (the app
        # window's name); every other page names itself first.
        + f"<title>{_esc(title)}"
        f"{'' if title.startswith('LIV — ') else ' — CypherLibrary'}"
        "</title>"
        # The window/taskbar icon, served by this shelf itself:
        # an emerald book with a brass spine, no external request.
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">'
        f"<style>{_STYLE}</style></head>"
        f"<body{class_attr}><a class=\"skip\" href=\"#main\">"
        f"{t('Skip to content')}</a>"
        "<header class=\"masthead\">"
        "<p class=\"brand\"><a href=\"/\">CypherLibrary "
        "<span class=\"liv\">(LIV)</span></a></p>"
        f"<p class=\"tagline\">{t('A library no one can burn.')}</p>"
        f"<nav aria-label=\"{t('Library')}\"><a href=\"/\">{t('Showcase')}</a>"
        f"<a href=\"/shelf\">{t('Shelf')}</a>"
        f"<a href=\"/add\">{t('Add a book')}</a>"
        f"<a href=\"/write\">{t('Write')}</a>"
        f"<a href=\"/my-articles\">{t('My articles')}</a>"
        f"<a href=\"/collections\">{t('Collections')}</a>"
        f"<a href=\"/following\">{t('Following')}</a>"
        f"<a href=\"/network\">{t('Network')}</a>"
        f"<a href=\"/channel\">{t('New books')}</a>"
        # The safety copy is in the main navigation: hidden behind
        # Help and Display, the person who needed it most -- a new
        # computer, a dying disk -- could not find it. The nav
        # wraps (flex-wrap), so twelve items cost a line on a
        # phone, never a clipped link.
        f"<a href=\"/backup\">{t('Safety copy')}</a>"
        f"<a href=\"/display\">{t('Display')}</a>"
        f"<a href=\"/help\">{t('Help')}</a></nav></header>"
        f"<main id=\"main\" tabindex=\"-1\">{body}</main>"
        f"<footer>{t(FOOTER_LINE)}"
        # Which LIV this is, on every page: the download page
        # names the newest version, and a person who installed
        # the program could not say what they were running.
        f" · LIV {__version__}"
        "</footer></body></html>"
    ).encode("utf-8")


def _language_tag(value: object) -> str | None:
    """A catalog language as a browser-usable language tag, or None.

    The catalog field is free text a curator typed ("pt", "pt-BR",
    "Portuguese", or hostile markup), judged by the one shared
    rule (``normalize_language_tag`` in ``epub_text``, which
    also judges a book's per-passage ``lang`` claims): only a
    short well-formed tag is ever stated on a page, normalized
    the usual way (``PT-br`` -> ``pt-BR``); anything else
    states nothing, so no catalog text can ride into an
    attribute.
    """
    _load_text_extractors()
    return normalize_language_tag(value)


def _work_language(records: list) -> str | None:
    """The one language every usable catalog claim agrees on.

    Records for a work come from different curators; when their
    stated tags disagree the reader states none rather than pick
    a winner, and a free-text claim ("Portuguese") is not a tag a
    browser can hyphenate or pronounce by, so it states nothing.
    """
    tags = {_language_tag(r.language) for r in records}
    tags.discard(None)
    return tags.pop() if len(tags) == 1 else None


def _lang_attr(records: list) -> str:
    tag = _work_language(records)
    return f' lang="{tag}"' if tag else ""


KIND_LABELS = {
    "": "Books",
    "opinion": "Opinion articles",
    "legal": "Legal articles",
    "academic": "Academic articles",
}
KIND_SINGULAR = {
    "opinion": "Opinion article",
    "legal": "Legal article",
    "academic": "Academic article",
}
# Tab order the owner asked for: books first, then the three
# article kinds, each tab listing only its own kind.
KIND_TABS = ("", "opinion", "legal", "academic")


def _kind_label(kind: str, language: str = "pt-BR") -> str:
    return translate(language, KIND_LABELS.get(kind, "Books"))


def _kind_tabs(node, active: str = "",
               language: str = "pt-BR") -> str:
    """Visible tabs separating books from each article kind.

    Counts are distinct works in this shelf's catalog, so a tab
    never promises more than this shelf has seen. The active tab
    is unmistakable: filled, bold, brass underline, aria-current.
    """
    t = lambda source: translate(language, source)  # noqa: E731
    counts = {kind: 0 for kind in KIND_TABS}
    seen = set()
    for record in node.records.values():
        if record.work_id in seen or record.work_id in node.declined:
            continue
        seen.add(record.work_id)
        kind = getattr(record, "kind", "") or ""
        if declared_non_book_kind(record.format):
            # Shown under its own labelled group on the shelf, but
            # a program is not a book and never swells this count
            # -- nor an article tab's, whatever kind its record
            # claims: a declared .exe catalogued as a legal
            # article is still a file, not an article.
            continue
        if kind in counts:
            counts[kind] += 1
    parts = [f'<nav class="kind-tabs" aria-label="{t("Kind")}">']
    for kind in KIND_TABS:
        href = "/shelf" if kind == "" else f"/shelf?kind={kind}"
        cls = ' class="active"' if kind == active else ""
        current = ' aria-current="page"' if kind == active else ""
        parts.append(
            f'<a href="{href}"{cls}{current}>'
            f'{_esc(_kind_label(kind, language))}'
            f'<span class="count">{counts[kind]}</span></a>')
    parts.append("</nav>")
    return "".join(parts)


# The tag field's suggestions: bounded every way, because catalog
# metadata is hostile and a synced catalog can be huge. Past the
# scan the suggestions are the common tags of what was scanned,
# never a promise to list every tag that exists.
MAX_TAG_SUGGESTIONS = 60
MAX_TAG_SUGGESTION_SCAN = 10_000
MAX_TAG_SUGGESTION_LENGTH = 80
MAX_TAG_SUGGESTION_KINDS = 1_000


def _tag_suggestions(node, language: str) -> list[str]:
    """Tags really on this shelf, commonest first, for the datalist.

    The filter used to be a blind free-text box: a person had to
    guess ``domínio público`` exactly. LIV's own tags are suggested
    in the words the reader shows, a curator's as written, and the
    license codes the filter answers (``cc0``) only when a license
    here really states one -- nothing invented, no genre a signed
    record never claimed. A tag too long, carrying a comma (the
    filter's own separator), or not printable is skipped rather
    than suggested in a form that could not filter; the caller
    escapes every suggestion, hostile markup included.
    """
    counts: dict[str, int] = {}
    for record in list(node.records.values())[:MAX_TAG_SUGGESTION_SCAN]:
        shown = set()
        for tag in getattr(record, "tags", ()) or ():
            if not isinstance(tag, str):
                continue
            # display_tag, not the raw code: the starter
            # collection's two signed spellings suggest one tag,
            # and a curator's own tag is still as written.
            display = display_tag(language, tag.strip())
            shown.add(display)
        for phrase in license_filter_phrases(
                getattr(record, "license", "") or ""):
            shown.add(phrase)
        for display in shown:
            if (not display or len(display) > MAX_TAG_SUGGESTION_LENGTH
                    or "," in display
                    or not display.isprintable()):
                continue
            if (display not in counts
                    and len(counts) >= MAX_TAG_SUGGESTION_KINDS):
                continue
            counts[display] = counts.get(display, 0) + 1
    return [tag for tag, _ in sorted(
        counts.items(), key=lambda item: (-item[1], item[0].lower()))
    ][:MAX_TAG_SUGGESTIONS]


def _search_form(
    query: str = "", full_text: bool = False,
    filters: SearchFilters | None = None,
    language: str = "pt-BR",
    raw_filters: dict | None = None,
    node=None,
) -> str:
    t = lambda source: translate(language, source)  # noqa: E731
    checked = " checked" if full_text else ""
    f = filters or SearchFilters()
    # On a filter error the typed values come back exactly as
    # typed (they may not form a valid SearchFilters — that is
    # why there is an error), and the fold stays open so the
    # person can see and fix what they wrote.
    raw = raw_filters or {}
    held = " checked" if (f.held_only
                          or raw.get("held") == "1") else ""
    values = {
        "lang": raw.get("lang", ", ".join(f.languages)),
        "format": raw.get("format", ", ".join(f.formats)),
        "tag": raw.get("tag", ", ".join(f.tags)),
        "author": raw.get("author", f.author),
        "year_from": raw.get(
            "year_from",
            "" if f.year_from is None
            else _display_year(language, f.year_from)
            or str(f.year_from)),
        "year_to": raw.get(
            "year_to",
            "" if f.year_to is None
            else _display_year(language, f.year_to)
            or str(f.year_to)),
    }
    active_count = sum(
        1 for value in values.values() if str(value).strip())
    active_count += 1 if held else 0
    narrowing = bool(f.active or full_text or active_count)
    clear = ""
    if narrowing:
        href = "/search" + (
            "?" + urlencode({"q": query}) if query else "")
        clear = (f"<p class=\"meta\"><a href=\"{_esc(href)}\">"
                 f"{t('Clear filters')}</a></p>")

    def field(name: str, label: str, value: object,
              example: str = "", list_name: str = "") -> str:
        placeholder = (f' placeholder="{_esc(example)}"'
                       if example else "")
        listing = f' list="{list_name}"' if list_name else ""
        return (f"<label>{label}<input type=\"text\" "
                f"name=\"{name}\" maxlength=\"200\"{placeholder}"
                f"{listing} "
                f"value=\"{_esc(value)}\"></label>")

    suggestions = _tag_suggestions(node, language) if node else []
    datalist = (
        '<datalist id="liv-tags">'
        + "".join(f'<option value="{_esc(tag)}"></option>'
                  for tag in suggestions)
        + "</datalist>" if suggestions else "")
    tag_note = (
        '<p class="meta">' + t(
            "The tag suggestions are the tags that exist on this "
            "shelf; a license code like cc0 also finds works "
            "through the license on their record, even with no "
            "such tag.")
        + "</p>" if suggestions else "")

    return (
        "<form action=\"/search\" method=\"get\">"
        "<div class=\"search-row\">"
        f"<input type=\"search\" name=\"q\" accesskey=\"/\" "
        f"maxlength=\"{MAX_QUERY_LENGTH}\" "
        f"value=\"{_esc(query)}\" "
        f"aria-label=\"{t('Search title, author, tags')}\" "
        f"placeholder=\"{t('Search title, author, tags…')}\">"
        f"<button type=\"submit\">{t('Search')}</button></div>"
        # Filters start folded away: the books are the first
        # screen, not six empty boxes. They unfold on their own
        # when a filter is actually narrowing the results, so a
        # narrowed search never hides why it is narrow.
        + ("<details class=\"filters-wrap\" open>"
           if narrowing
           else "<details class=\"filters-wrap\">")
        + f"<summary>{t('Filters')}"
        + (f" ({active_count})" if active_count else "")
        + "</summary>"
        "<div class=\"filters\">"
        + field("lang", t("Language"), values["lang"],
                t("e.g. pt"))
        + field("format", t("Format"), values["format"],
                t("e.g. epub, pdf"))
        + field("tag", t("Tag"), values["tag"],
                list_name="liv-tags" if suggestions else "")
        + datalist
        + field("author", t("Author"), values["author"])
        + field("year_from", t("Year from"), values["year_from"],
                t("e.g. 1900"))
        + field("year_to", t("Year to"), values["year_to"],
                t("e.g. 1950"))
        + "<label>" + t("Kind")
        + "<select name=\"kind\">"
        + "".join(
            f"<option value=\"{value}\""
            f"{' selected' if (f.kinds[:1] == (value,)) else ''}>"
            f"{t(label)}</option>"
            for value, label in (
                ("", "Books and articles"),
                ("book", "Books"),
                ("article", "All articles"),
                ("opinion", "Opinion articles"),
                ("legal", "Legal articles"),
                ("academic", "Academic articles")))
        + "</select></label>"
        + f"<label class=\"check\"><input type=\"checkbox\" "
        f"name=\"full\" value=\"1\"{checked}> "
        f"{t('inside held works')}</label>"
        + f"<label class=\"check\"><input type=\"checkbox\" "
        f"name=\"held\" value=\"1\"{held}> "
        f"{t('only works held here')}</label></div>"
        + tag_note + clear + "</details></form>"
    )


def _format_words(language: str, value: str) -> str:
    """A record's format the way a person should meet it.

    A known book or document format is spelled out as always.
    Anything else says what it is and that it is not a known book
    format -- a program someone confirmed onto a shelf must never
    sit on a card dressed as a book, and a file with no stated
    format says that instead of saying nothing. The exact signed
    value still waits untouched in the record details.
    """
    code = (value or "").strip().lower().lstrip(".")
    if not code:
        return translate(
            language,
            "no stated format — not a known book format")
    if non_book_kind(code):
        return format_template(
            language, ".{0} — not a known book format", code)
    return display_format(language, code)


def _non_book_what(kind: str) -> str:
    """What a non-book is, in the words both questions use."""
    return {
        "program": "This file looks like a program, not a book.",
        "archive": "This file is an archive (a packed file), "
                   "not a book.",
    }.get(kind, "This file is not a known book or document "
                "format.")


def _work_non_book_kind(records) -> str:
    """The non-book question a catalogued work must answer, or "".

    Judged on the formats its signed records declare -- claims by
    whoever catalogued it, which may be wrong. A record declaring
    a known book format settles it as a book (a determined
    cataloguer can always lie; this ends the accident, it is not
    a security gate), and no format at all is not judged, so old
    records keep downloading. Otherwise a declared program,
    archive, or other file asks first, here and in the sync
    engine alike.
    """
    kind = ""
    for record in records:
        declared = (record.format or "").strip().lower().lstrip(".")
        if not declared:
            continue
        found = declared_non_book_kind(declared)
        if not found:
            return ""
        kind = kind or found
    return kind


def _page_from_params(params: dict, name: str = "page",
                      language: str = "pt-BR") -> int:
    """Listing page from the query string, 1-based. Absent
    means the first page; anything malformed (not a plain whole
    number, zero, negative) raises ValueError for the page to
    report, like a malformed search filter -- never a silent
    first page that looks like the one asked for. A whole number
    past the last page is not malformed: the listing clamps it to
    the last page, so a bookmark outlives a shrinking shelf. The
    digit count is capped before int() so an absurd digit string
    is just a page far past the end, never a crash. ``name`` is
    the query parameter: a page carrying two paged listings
    gives the second its own parameter ("Continue reading" as
    ``reading_page`` beside the home catalog's ``page``, a
    curator's collections as ``collections_page`` beside their
    works' ``page``, a work's other editions as
    ``editions_page`` beside its catalog records' ``page``)
    instead of colliding with the first, and the error names
    the parameter that was malformed."""
    raw = params.get(name, [""])[0].strip()
    if not raw:
        return 1
    if not (raw.isascii() and raw.isdigit()):
        raise ValueError(translate(language,
            "{0} must be a whole number, 1 or more").format(
                translate(language, name)))
    if len(raw) > 9:
        return 10 ** 9
    page = int(raw)
    if page < 1:
        raise ValueError(translate(language,
            "{0} must be a whole number, 1 or more").format(
                translate(language, name)))
    return page


def _display_year(language: str, year: int | None) -> str:
    """A signed year in the reader's language: 44 a.C., never -44."""
    return year_words(year, "a.C." if language == "pt-BR" else "BC")


def _filters_from_params(params: dict,
                         language: str = "pt-BR") -> SearchFilters:
    """Facet filters from the search form's query string. Comma-
    separated values repeat a facet; anything malformed raises
    ValueError for the page to report, never a silent empty shelf."""
    def values(name: str) -> tuple[str, ...]:
        raw = params.get(name, [""])[0][:500]
        return tuple(v.strip() for v in raw.split(",") if v.strip())

    def year(name: str) -> int | None:
        raw = params.get(name, [""])[0].strip()
        if not raw:
            return None
        # "100 a.C." narrows like -100: the form's identical
        # reading, so an ancient shelf can be filtered in the
        # years its cards display.
        parsed = parse_typed_year(raw)
        if parsed is not None and -10000 <= parsed <= 10000:
            return parsed
        # Out of the filter's range is refused here too, in the
        # reader's language: left to SearchFilters it reached the
        # page as programmer English ("year_from must be a year").
        else:
            # The parameter's own name is programmer English
            # ("year from"); the person is told which year, in
            # their language, with the same example the add form
            # gives -- an ancient year is exactly where a person
            # who typed "circa 44 a.C." needs to see the shape
            # that works.
            label = ("the starting year" if name == "year_from"
                     else "the ending year")
            raise ValueError(translate(
                language,
                "{0} must be a year, like 1881 or 44 BC").format(
                    translate(language, label)))

    try:
        return SearchFilters(
            languages=values("lang"), formats=values("format"),
            tags=values("tag"),
            author=params.get("author", [""])[0][:200],
            year_from=year("year_from"), year_to=year("year_to"),
            kinds=tuple(v for v in
                        (params.get("kind", [""])[0].strip(),) if v),
            held_only=params.get("held", [""])[0] == "1")
    except ValueError as error:
        # SearchFilters speaks English; the reader page must not.
        raise ValueError(
            translate(language, str(error))) from error


SHELF_GROUPS = (
    ("classics", "Public-domain classics"),
    ("mine", "My shelf"),
    ("network", "Available on the network"),
    ("files", "Other files (not books)"),
)


def _shelf_group(node: Node, record: CatalogRecord) -> str:
    """Which labelled shelf a book sits on.

    Classics are recognised by the signed tags every curated
    copy carries; anything else held here is the reader's own
    shelf; catalog-only works are what the network can bring.
    Nothing is mixed without a label.
    """
    if declared_non_book_kind(record.format):
        # Whatever its tags claim: a declared program sits under
        # its own label, never among the classics or the books.
        return "files"
    tags = set(getattr(record, "tags", ()) or ())
    if "classic" in tags and "public-domain" in tags:
        return "classics"
    if node.has_work(record.work_id):
        return "mine"
    return "network"


def _bundled_copy_incomplete(node: Node, work_id: str) -> bool:
    """True only when this shelf can prove a bundled copy is partial.

    A held manifest is written only for a copy that was assembled
    or added here, and a chunk in hand is a piece of a copy; either
    one, with the work not held whole, is a genuinely incomplete
    copy. A record that merely arrived in a catalog -- no held
    manifest, no chunk -- proves nothing about the past: the book
    may never have been placed here, so the page must say only
    that it is not on this shelf yet, never "incomplete" or
    "bring it back".
    """
    manifest = node.manifests.get(work_id)
    if manifest is not None:
        return True
    pending = node.pending.get(work_id)
    return pending is not None and any(
        chunk_id in node.chunks for chunk_id in pending.chunk_ids)


def _copy_damage(node: Node, work_id: str):
    """(pieces missing, pieces in all) for a copy proven damaged.

    A held manifest is written only for a copy assembled or added
    here whole, so a held manifest with a piece missing since --
    a chunk the disk lost, or one tampered with there, which the
    load drops because its bytes fail their own name -- is damage
    to a book that was here, never a book that has not arrived.
    Presence only, so a record page never hashes a whole large
    book to render; a piece present but wrong in hand is caught
    where the bytes are actually asked for, by the same
    verification that has always refused to serve them.  A
    pending partial (a download interrupted) and a work the
    reader removed are not damage and keep their own words.
    """
    manifest = node.manifests.get(work_id)
    if manifest is None or work_id in node.declined:
        return None
    pieces = set(manifest.chunk_ids)
    missing = sum(1 for cid in pieces if cid not in node.chunks)
    return (missing, len(pieces)) if missing else None


def _curator_link_html(curator, pseudonym: str, own_key: str,
                       language: str) -> str:
    """One curator, named as a person can use it.

    This shelf's own key is "you (this shelf)", never the raw
    ``curator-<hash>`` pseudonym: every starter work is signed
    with that key, so the hash stood on dozens of cards looking
    like a stranger who catalogued the reader's whole shelf,
    when it was the reader. Anyone else's key keeps its
    pseudonym -- it is the only name that curator has here --
    and the link still leads to the curator page either way,
    where the full key stands. No key known (a shelf that has
    signed nothing) names nobody "you".
    """
    own = bool(own_key) and isinstance(curator, str) \
        and curator.strip().lower() == own_key.strip().lower()
    label = (translate(language, "you (this shelf)") if own
             else pseudonym)
    return (f'<a href="/curator/{quote(curator)}">'
            f"{_esc(label)}</a>")


def _card_heading_level(level: object) -> int:
    """The heading level a work card may really carry.

    A card's title is a heading now, so a screen reader can jump
    book to book instead of walking every badge and link (hidden
    clients, 2026-12-18) -- but which level is true depends on
    what stands above the list: the page's own title, a section,
    or a labelled shelf. Callers state that level; anything that
    is not a plain level below the page title falls back to the
    section case, so no caller can smuggle a second ``h1`` or
    markup onto a page.
    """
    if isinstance(level, int) and not isinstance(level, bool) \
            and 2 <= level <= 6:
        return level
    return 3


def _action_label_attr(label: str, title: str) -> str:
    """A repeated card action, named for assistive technology.

    A shelf of dozens of works carried dozens of links all
    called only "Read here" (hidden clients, 2026-12-18): a
    screen reader's link list could not tell one book from
    another. The accessible name keeps the visible words first
    -- voice control still matches what the eye sees -- and adds
    the work's own title, escaped like every catalog claim.
    The curator link beside it is deliberately not renamed:
    every "you (this shelf)" leads to the same page, so one
    name for one destination is the truth.
    """
    return f' aria-label="{_esc(label)}: {_esc(title)}"'


def _record_line(node: Node, record: CatalogRecord,
                 language: str = "pt-BR",
                 available_on_network: bool = False,
                 show_similar: bool = True,
                 own_key: str = "",
                 heading_level: int = 3) -> str:
    t = lambda source: translate(language, source)  # noqa: E731
    held = node.has_work(record.work_id)
    kind = getattr(record, "kind", "") or ""
    # A copy the reader removed, and a book that ships with the
    # software left incomplete, are neither "waiting for a source"
    # nor "available on the network": search rightly still finds
    # them, so the card must say what actually happened and point
    # at the record page, where the way back already lives. A held
    # copy wins over both -- removing prunes the bytes, so declined
    # and held only meet in a hand-edited shelf, and reading a copy
    # that is really here must keep working. The bundled lookup is
    # asked only when the copy is missing and was not removed, so a
    # listing of held books never pays for it.
    removed = not held and record.work_id in node.declined
    bundled = (not held and not removed
               and is_bundled_starter_work(record.work_id))
    bundled_incomplete = bundled and _bundled_copy_incomplete(
        node, record.work_id)
    badges = []
    if record.work_id in node.pinned and held:
        badges.append(t("on your shelf"))
    elif held:
        badges.append(t("held here"))
    elif removed:
        badges.append(t(
            "you removed this article" if kind in KIND_SINGULAR
            else "you removed this book"))
    elif bundled:
        badges.append(t(
            "ships with the LIV — the copy here is incomplete"
            if bundled_incomplete else
            "ships with the LIV — not on your shelf yet"))
    elif available_on_network:
        badges.append(t(
            "available on the network — not a book; "
            "downloading asks first"
            if declared_non_book_kind(record.format) else
            "in the catalog — download tries the sources "
            "online now" if kind else
            "available on the network — download to read"))
    else:
        badges.append(t(
            "in the catalog, waiting for a source" if kind else
            "catalog only — the copy is not here yet"))
    shown_year = _display_year(language, record.year)
    year = f" ({shown_year})" if shown_year else ""
    fmt = f" · {_esc(_format_words(language, record.format))}"
    initials = "".join(
        word[0].upper() for word in record.title.split()[:2]
        if word and word[0].isalnum()) or "L"
    cover_class = sum(record.work_id.encode()) % 4
    if held and record.format in _READABLE_FORMATS:
        action_label, action_href = (
            t('Read here'), f"/read/{quote(record.work_id)}")
    elif held:
        action_label, action_href = (
            t('Download verified copy'),
            f"/work/{quote(record.work_id)}")
    elif removed or bundled:
        # Never "Download": a removed work returns only when the
        # reader asks, and a bundled book needs no download at
        # all. Both buttons live on the record page.
        label = ("Bring it back" if removed
                 else "Bring it back from the LIV itself"
                 if bundled_incomplete
                 else "Put it on my shelf")
        action_label, action_href = (
            t(label), f"/work/{quote(record.work_id)}")
    elif available_on_network:
        action_label, action_href = (
            t("See the record"
              if declared_non_book_kind(record.format)
              else "Download"),
            f"/work/{quote(record.work_id)}")
    else:
        action_label, action_href = (
            t('See the record'), f"/work/{quote(record.work_id)}")
    action = (f'<a class="work-action"'
              f'{_action_label_attr(action_label, record.title)} '
              f'href="{action_href}">{action_label}</a>')
    # Twin editions must not look identical in a list: the newer
    # one says so, and the superseded one says a newer exists
    # (likes and comments stay on the edition they were left on).
    edition_badge = ""
    if getattr(record, "edition_of", ""):
        edition_badge = t("newer edition")
    elif any(getattr(other, "edition_of", "") == record.work_id
             for other in node.editions_of(record.work_id)):
        edition_badge = t("there is a newer edition")
    # Editions nobody signed a link between used to sit side by
    # side saying nothing: two printings of one book, catalogued
    # by different people, looked like a mistake or a duplicate.
    # A work this shelf knows with the same title and author
    # (accents and case aside, an author on both sides) now gets
    # an honest hint and a direct link -- never a merge, never a
    # claim that it IS another edition, and never for the signed
    # family above, which already says what it is. At most three
    # links ride a card (a fourth is asked for only to know more
    # wait); the work's own page lists them all, paged. The
    # section that already lists them turns this off, so a card
    # there does not point back at the list it stands in.
    similar_html = ""
    twins = (node.unlinked_same_title_author([record], limit=4)
             if show_similar else [])
    if twins:
        def twin_link(twin):
            details = " · ".join(part for part in (
                _display_year(language, twin.year),
                _format_words(language, twin.format)) if part)
            label = twin.title + (f" ({details})" if details else "")
            return (f"<a href=\"/work/{quote(twin.work_id)}\">"
                    f"{_esc(label)}</a>")
        similar_html = (
            "<div class=\"meta\">"
            + t("No signed link — only the same title and author: ")
            + " · ".join(twin_link(twin) for twin in twins[:3])
            + (f" · <a href=\"/work/{quote(record.work_id)}"
               "#same-title-author\">"
               + t("more on this work's page") + "</a>"
               if len(twins) > 3 else "")
            + "</div>")
    # A work declared in another language says so on its card:
    # starter works in English used to sit beside the Portuguese
    # ones with no label at all. It is the cataloguer's declared
    # language, spelled out, never a guess from the title.
    declared_language = (getattr(record, "language", "") or "").strip()
    language_badge = ""
    if declared_language and declared_language.lower().replace(
            "_", "-").split("-")[0] != language.lower().split("-")[0]:
        spelled = display_language(language, declared_language)
        if spelled == declared_language:
            # "en-US" is still English to a person.
            spelled = display_language(
                language, declared_language.lower().replace(
                    "_", "-").split("-")[0])
        language_badge = format_template(
            language, "in {0}", spelled)
    counters = ""
    if kind in KIND_SINGULAR and not declared_non_book_kind(record.format):
        likes = len(node.likers_for(record.work_id))
        comments = node.comment_count(record.work_id)
        when = ""
        if record.created_at:
            when = " · " + format_date(language, record.created_at)
        counters = (
            f'<div class="counters"><strong>♥ {likes}</strong> '
            f"{format_template(language, '[[0:like|likes]]', likes)}"
            f" · <strong>{comments}</strong> "
            f"{format_template(language, '[[0:comment|comments]]', comments)}"
            f"{when}</div>")
    return (
        "<div class=\"work work-card"
        + (" article-card" if kind in KIND_SINGULAR else "")
        + "\">"
        f"<div class=\"cover cover-{cover_class}\" "
        f"aria-hidden=\"true\">{_esc(initials)}</div>"
        "<div class=\"work-body\">"
        f"<h{_card_heading_level(heading_level)} class=\"work-title\">"
        f"<a href=\"/work/{quote(record.work_id)}\">{_esc(record.title)}</a>"
        f"</h{_card_heading_level(heading_level)}>"
        f"<div class=\"work-author\">"
        f"{_esc(record.author or t('unknown author'))}{year}{fmt}</div>"
        + counters
        + (f"<span class=\"kind-badge\">"
           f"{_esc(translate(language, KIND_SINGULAR[kind]))}</span> "
           if kind in KIND_SINGULAR
           and not declared_non_book_kind(record.format) else "")
        + f"<span class=\"badge\">{_esc(badges[0])}</span>"
        + (f" <span class=\"badge\">{_esc(edition_badge)}</span>"
           if edition_badge else "")
        + (f" <span class=\"badge\">"
           f"{_esc(t('there may be another edition here'))}</span>"
           if twins else "")
        + (f" <span class=\"badge\">{_esc(language_badge)}</span>"
           if language_badge else "")
        + f"<div class=\"meta\">{t('catalogued by ')}"
        + _curator_link_html(record.curator,
                             record.curator_pseudonym,
                             own_key, language)
        + "</div>"
        + similar_html
        + f"{action}</div></div>"
    )


def _dedupe_by_work(records: list[CatalogRecord]) -> list[CatalogRecord]:
    """One line per work on browse/search pages; every record for the
    work is still shown on its own page."""
    seen: dict[str, CatalogRecord] = {}
    for record in records:
        seen.setdefault(record.work_id, record)
    return list(seen.values())


def _slug(title: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    return slug[:80] or "work"


_STATUS_LABELS = {
    "want": "want to read",
    "reading": "reading",
    "finished": "finished",
}

_TEXT_SIZE_LABELS = {
    "small": "Small",
    "default": "Default",
    "large": "Large",
    "extra-large": "Extra large",
}

_TYPEFACE_LABELS = {
    "serif": "Serif",
    "sans": "Sans-serif",
}

_LINE_SPACING_LABELS = {
    "compact": "Compact",
    "default": "Default",
    "relaxed": "Relaxed",
}

_THEME_LABELS = {
    "system": "System",
    "light": "Light",
    "dark": "Dark",
}

_WIDTH_LABELS = {
    "narrow": "Narrow",
    "default": "Default",
    "wide": "Wide",
}

_ALIGNMENT_LABELS = {
    "left": "Left",
    "justified": "Justified",
}

_PARAGRAPH_SPACING_LABELS = {
    "compact": "Compact",
    "default": "Default",
    "relaxed": "Relaxed",
}



class _TooManyUploadFiles(ValueError):
    """More files than the form takes, with the typed fields kept.

    The natural gesture is selecting a whole folder; refusing it
    must not throw away the license, author, and tags typed under
    the file picker, which arrive after the files themselves.
    """

    def __init__(self, message: str, fields: dict) -> None:
        super().__init__(message)
        self.fields = fields


def _parse_multipart_files(content_type: str, body: bytes,
                           max_files: int = 1):
    """``(fields, [(field, filename, data), ...])`` from one body.

    Hand-parsed with hard bounds instead of a general MIME stack:
    text fields capped like every other reader form, at most
    ``max_files`` file parts, and only a handful of parts past
    them. A filename is returned only so its suffix can name the
    format (and, for plain text in a batch, its stem the title the
    report discloses) -- it is never a path. Anything malformed
    raises ValueError for a friendly page.
    """
    match = re.search(r'boundary=(?:"([^"]{1,200})"|([^;\s]{1,200}))',
                      content_type or "")
    if not match:
        raise ValueError("that upload did not arrive as a form")
    boundary = (match.group(1) or match.group(2)).encode("utf-8", "replace")
    parts = body.split(b"--" + boundary)
    # Far past the file cap on purpose: a whole folder selected by
    # mistake is refused by name below, fields kept, not as a
    # malformed form.  The body itself is already size-capped and
    # excess file payloads are never stored.
    if len(parts) < 3 or len(parts) > 1026:
        raise ValueError("that upload did not arrive as a form")
    fields: dict[str, str] = {}
    files: list[tuple[str, str, bytes]] = []
    excess = 0
    for part in parts[1:-1]:
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        head, sep, payload = part.partition(b"\r\n\r\n")
        if not sep or len(head) > 4096:
            raise ValueError("that upload did not arrive as a form")
        disposition = head.decode("utf-8", "replace")
        name_match = re.search(r'name="([^"]{1,64})"', disposition)
        if not name_match:
            continue
        name = name_match.group(1)
        file_match = re.search(r'filename="([^"]*)"', disposition)
        if file_match is not None:
            if len(files) >= max_files:
                excess += 1  # counted, never stored; fields follow
                continue
            files.append((name, file_match.group(1)[:512], payload))
        else:
            if len(payload) > MAX_FORM_BYTES:
                raise ValueError("one of the fields is too long")
            fields[name] = payload.decode("utf-8", "replace")
    if excess:
        raise _TooManyUploadFiles(
            "too many files in one batch: at most 50 at a time, "
            "so nothing was added. Bring the rest in another batch"
            if max_files > 1 else "add one book at a time", fields)
    if not files:
        raise ValueError("choose the book file first")
    return fields, files


def _parse_multipart(content_type: str, body: bytes):
    """``(fields, filename, data)``: exactly one file, as before."""
    fields, files = _parse_multipart_files(content_type, body)
    _field, filename, data = files[0]
    return fields, filename, data


class Reader:
    """Renders pages from one node. Split from the HTTP handler so the
    rendering rules (escaping, held vs catalog-only) are testable
    without sockets.

    Reading progress/bookmarks live in a :class:`ReadingState` beside
    the node (``reading.json``) and display settings (text size,
    typeface, line spacing, theme, reading width, text alignment,
    paragraph spacing) in a :class:`DisplaySettings`
    beside it
    (``display.json``) — personal, local, never synced. The
    state-changing routes (``POST /progress/<work>`` and
    ``POST /display``) require a per-process token embedded in the
    forms: the Host guard stops DNS rebinding, but any website can
    still *post* a form to 127.0.0.1, and it must not be able to
    rewrite someone's place in their books or their settings.
    """

    def __init__(self, node: Node, reading: ReadingState | None = None,
                 display: DisplaySettings | None = None,
                 data_dir: str | None = None,
                 network: NetworkService | None = None) -> None:
        self.node = node
        # The --data value this reader was started with, exactly as
        # typed, so example commands on the empty-shelf/help pages
        # stock this shelf and not the default one.  Falls back to
        # the node's own path; an in-memory node has neither and
        # its examples carry no --data.
        self.data_dir = data_dir if data_dir is not None else (
            str(node.path) if node.path is not None else None)
        self.reading = reading if reading is not None else ReadingState(node.path)
        # Unpublished writing, beside the reading progress and as
        # private: never signed, synced, or searched (drafts.py).
        self.drafts = DraftState(node.path)
        self.display = display if display is not None \
            else DisplaySettings(node.path)
        self.form_token = secrets.token_hex(16)
        self._identity: Identity | None = None
        self._add_lock = threading.Lock()
        # Consented stocking steps not yet claimed, by their
        # one-time name: (what was asked, when it stops counting).
        self._stocking_steps: dict[str, tuple[str, float]] = {}
        # Stockings claimed and running (or finished, their landing
        # not yet claimed), by the same one-time name: the real
        # count so far, never a percent or an estimate.
        self._stocking_jobs: dict[str, dict] = {}
        self._stocking_lock = threading.Lock()
        # Non-book files waiting for their confirmation, by their
        # one-time name: (fields, filename, bytes, kind, expiry).
        self._pending_uploads: dict[str, tuple] = {}
        self._pending_upload_lock = threading.Lock()
        # Collection forms already signed, by the random name each
        # form carried: a double click (or a resent form) lands on
        # the collection it already made instead of signing a
        # second series or a content-free new version. In memory
        # only and bounded, like the stocking steps.
        self._collection_submissions: dict[str, str] = {}
        # The automatic network connection: constructed (reading
        # the persisted choice) but never started here — starting
        # is make_reader_server's job, and only when the reader
        # previously switched it on. Off means zero network.
        self.network = network if network is not None else \
            NetworkService(node, data_dir=self.data_dir)

    @property
    def lang(self) -> str:
        return self.display.language

    def _t(self, source: str) -> str:
        """One chrome string in the reader's language (see i18n)."""
        return translate(self.lang, source)

    def _tf(self, source: str, *args: object) -> str:
        """A chrome template, translated first, plurals agreeing."""
        return format_template(self.lang, source, *args)

    def _num(self, value: int) -> str:
        return format_number(self.lang, value)

    def _kind_select(self, current: str) -> str:
        """What the work is, in the one vocabulary both the Write
        page and Add a book speak: an article file lands under
        its tab with likes and comments, exactly like a written
        one, because both sign the same ``kind`` field."""
        return (
            "<p><label>" + self._t("What are you publishing?")
            + "<br><select name=\"kind\">"
            + "".join(
                f"<option value=\"{value}\""
                f"{' selected' if current == value else ''}>"
                f"{self._t(label)}</option>"
                for value, label in _KIND_CHOICES)
            + "</select></label></p>")

    def _typed_language(self, raw: str) -> str:
        """The language a form signs: a real code, or a refusal a
        person can act on -- never free inventions replicated
        forever where no language filter will find them."""
        language = normalize_language(raw)
        if language is None:
            raise ValueError(self._t(
                "that language does not work: write a code like "
                "pt, pt-BR, en, or es, or the language's name, "
                "like português — so the catalog can find the "
                "work by language later"))
        return language

    def _typed_year(self, raw: str) -> int | None:
        """The year a form signs, or None for a blank field.

        One reading with the terminal (catalog.parse_typed_year)
        and the record's own bounds: the window used to refuse
        "44 a.C." as not a whole number and -44 as outside
        1-2100, so Aristotle could not enter through the window
        of a public-domain library, and arrived another way he
        was displayed "(-44)".  A range or a circa is refused
        with the way out, never signed as an exact year.
        """
        text = (raw or "").strip()
        if not text:
            return None
        year = parse_typed_year(text)
        if year is None:
            raise ValueError(self._t(
                "the year must be one year, like 1881 or 44 BC — "
                "a range or a circa cannot be signed as an exact "
                "year; leave it blank if you do not know the year"))
        if year == 0 or not MIN_YEAR <= year <= MAX_YEAR:
            raise ValueError(self._tf(
                "the year must be between {0} and {1} — there is "
                "no year 0; leave it blank if you do not know "
                "the year",
                _display_year(self.lang, MIN_YEAR), MAX_YEAR))
        return year

    def _date(self, timestamp: float) -> str:
        return format_date(self.lang, timestamp)

    def _note_text(self, note: str) -> str:
        """An extraction note (chapter/page skipped) in the
        reader's language. The extractors state these in English
        with numbers inside; exact catalog entries cover the
        static ones and known fragments cover the rest, so a note
        is never shown half in each language without trying."""
        exact = self._t(note)
        if exact != note or self.lang != "pt-BR":
            return exact
        out = note
        for source, target in (
                ("chapter skipped: its markup nests more than ",
                 "capítulo pulado: a marcação dele aninha mais de "),
                (" elements deep, which is not read here",
                 " elementos de profundidade, o que não é lido aqui"),
                ("chapter skipped: unreadable or larger than ",
                 "capítulo pulado: ilegível ou maior que "),
                ("chapter skipped: it carries more than ",
                 "capítulo pulado: ele carrega mais de "),
                (" markup elements, which is not read here — "
                 "download the verified copy to read it in a "
                 "local reader app",
                 " elementos de marcação, o que não é lido aqui "
                 "— baixe a cópia verificada para ler ele num "
                 "aplicativo leitor local"),
                ("chapter skipped: this book has already used the ",
                 "capítulo pulado: este livro já usou os "),
                (" markup elements read here in all, so this "
                 "chapter and the rest are not read here — "
                 "download the verified copy to read the full "
                 "book in a local reader app",
                 " elementos de marcação lidos aqui no total, "
                 "então este capítulo e o resto não são lidos "
                 "aqui — baixe a cópia verificada para ler o "
                 "livro completo num aplicativo leitor local"),
                (" bytes", " bytes"),
                ("part of this page could not be read: ",
                 "parte desta página não pôde ser lida: "),
                ("a content stream is missing",
                 "falta um fluxo de conteúdo")):
            out = out.replace(source, target)
        return out

    def _chapter_title_shown(self, chapter) -> str:
        """A chapter's title as shown: the edition's own words,
        except LIV's own fallback.

        A chapter extraction could not read carries the fallback
        name the extractor minted ("Chapter 2") and a note saying
        why; in Portuguese that read as the book suddenly speaking
        English in the contents and the reading (hidden clients,
        0.27.0). Only a noted chapter whose whole title is that
        fallback is renamed -- a chapter an edition really titles
        "Chapter 2" and LIV read keeps its own words."""
        match = re.fullmatch(r"Chapter (\d+)", chapter.title or "")
        if chapter.note and match:
            return self._tf("Chapter {0}", match.group(1))
        return chapter.title

    def _friendly(self, error: object) -> str:
        """A refusal reason from deeper layers, in the reader's
        language. Exact catalog entries cover the static reasons;
        the two numeric ones are matched by shape so their counts
        format for the language too."""
        text = str(error)
        exact = self._t(text)
        if exact != text or self.lang != "pt-BR":
            return exact
        match = re.fullmatch(
            r"that note is longer than ([0-9]+) characters; "
            r"shorten it and post again", text)
        if match:
            return self._tf(
                "that note is longer than {0} characters; "
                "shorten it and post again",
                self._num(int(match.group(1))))
        match = re.fullmatch(
            r"this shelf already follows ([0-9]+) curators; "
            r"unfollow one first", text)
        if match:
            return self._tf(
                "this shelf already follows {0} curators; "
                "unfollow one first",
                self._num(int(match.group(1))))
        return text

    def _disk_refusal(self) -> str:
        """A save the disk refused, in plain words.

        No errno, no traceback, and never the generic page's
        "your books are untouched": a save that ran out of disk
        may have left a book incomplete, and the reader is told
        the way back instead.
        """
        return self._t(
            "the books could not be saved on this computer — the "
            "disk may be full or not writable. Free some space "
            "and try again; a book left incomplete can be brought "
            "back from its own page.")

    def _form_error(self, message_html: str,
                    focus: bool = True) -> str:
        """A refused form, announced and landed on, no script.

        The refusal used to be a plain paragraph (hidden clients,
        2026-12-18): whoever hears the page had to sweep it whole
        to learn what failed, on exactly the flows that refuse
        most. Now it is an alert with its own anchor, and plain
        HTML ``autofocus`` on a focusable paragraph puts keyboard
        and screen reader on the refusal itself when the page
        arrives -- the form with everything typed stands right
        below it. A page whose proven flow already focuses
        something safer (the batch file picker, the draft
        conflict's keep-both button) says ``focus=False``: one
        focus per page, never two claims. The message arrives
        already escaped by the caller, like every other claim.
        """
        return ('<p role="alert" id="erro" tabindex="-1"'
                + (" autofocus" if focus else "") + "><strong>"
                + self._t("That did not work:") + "</strong> "
                + message_html + "</p>")

    def _render(self, title: str, body: str,
                refresh_url: str = "",
                refresh_seconds: int = 0) -> bytes:
        return _page(title, body, self.display.body_class(),
                     self.lang, refresh_url=refresh_url,
                     refresh_seconds=refresh_seconds)

    def _progress_form(self, work_id: str, return_to: str = "work",
                       values: dict | None = None,
                       part: int = 0, part_total: int = 0) -> str:
        entry = self.reading.get(work_id)
        saved_status = entry.status if entry else "want"
        saved_percent = entry.percent if entry else 0
        saved_note = entry.note if entry else ""
        # A refused save hands back what was typed, so fixing one
        # field never means retyping the bookmark from memory;
        # the line above the form still states what is saved.
        values = values or {}
        status = (values.get("status") if values.get("status")
                  in STATUSES else saved_status)
        percent = values.get("percent", saved_percent)
        note = values.get("note", saved_note)
        options = "".join(
            f"<option value=\"{s}\"{' selected' if s == status else ''}>"
            f"{self._t(_STATUS_LABELS[s])}</option>"
            for s in STATUSES
        )
        current = (
            "<p class=\"meta\">"
            + self._tf("Your progress: {0}, {1}%",
                       self._t(_STATUS_LABELS[saved_status]),
                       saved_percent)
            + f"{' — ' + _esc(saved_note) if saved_note else ''}. "
            + self._t("Kept only on this machine; never synced.")
            + "</p>"
            if entry else
            "<p class=\"meta\">" + self._t("No progress saved yet. ")
            + self._t("Kept only on this machine; never synced.")
            + "</p>"
        )
        # An exact marked chapter is named here, with what keeps
        # it and what lets it go, before any click: editing only
        # the note used to erase it in silence, and Continue came
        # back a chapter early, labeled approximate, with no
        # word that anything had been lost.
        marked = (
            '<p class="meta">'
            + self._tf("You stopped at: {0}",
                       _esc(entry.place_label)) + ". "
            + self._t(
                "Changing only the bookmark note keeps that exact "
                "chapter. If you change the percent or the status, "
                "the exact chapter is let go on purpose, and "
                "Continue uses the new percent (and the part you "
                "are on, when you save from the reading page) "
                "instead.") + "</p>"
            if entry is not None and entry.place_label else "")
        # The part this form stands on, when the book reads in
        # parts: saving from the reading page keeps that part,
        # so Continue never sends the reader back to part 1.
        where = (
            f'<input type="hidden" name="parte" value="{part}">'
            f'<input type="hidden" name="partes" '
            f'value="{part_total}">'
            if 1 <= part <= part_total and part_total > 1 else "")
        return (
            current + marked
            + f"<form action=\"/progress/{quote(work_id)}\" method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" value=\"{self.form_token}\">"
            f"<input type=\"hidden\" name=\"return_to\" value=\"{_esc(return_to)}\">"
            + where
            + f"<label>{self._t('Status')} <select name=\"status\">{options}</select></label> "
            # Text, not number: a Brazilian types 42,5 or 42%,
            # and a number field would swallow both before the
            # form ever arrived.
            f"<label>{self._t('Percent')} <input type=\"text\" "
            f"inputmode=\"decimal\" name=\"percent\" size=\"6\" "
            f"maxlength=\"10\" value=\"{_esc(str(percent))}\"></label> "
            f"<label>{self._t('Bookmark')} <input type=\"text\" name=\"note\" "
            f"maxlength=\"{MAX_NOTE_LENGTH}\" value=\"{_esc(note)}\" "
            f"placeholder=\"{self._t('chapter 12, page 340…')}\"></label> "
            f"<button type=\"submit\">{self._t('Save progress')}"
            "</button></form>"
            # Finished means 100% in the saved state, so the form
            # says it before the click: marking finished with 12%
            # typed used to become 100% without a word anywhere.
            + '<p class="meta">' + self._t(
                "Finished always saves 100% — even if you type "
                "another percent; typing 100% also marks the "
                "book finished.") + "</p>"
        )

    def progress_error_page(self, work_id: str, message: str,
                            return_to: str = "work",
                            values: dict | None = None,
                            part: int = 0,
                            part_total: int = 0) -> bytes:
        """A refused progress save, as a page a person can use.

        Never a bare status line: what did not work in plain
        words, the form again with what was typed still in it,
        and the way back to the book, its record, and the shelf.
        The saved progress was not touched, and the form's own
        line says what it still is."""
        records = self.node.records_for(work_id)
        title = records[0].title if records else self._t("Your reading")
        # A catalog-only work has progress too, but no book to go
        # back to yet -- never a link into a not-found page.
        readable = (self.node.has_work(work_id) and any(
            r.format in _READABLE_FORMATS for r in records))
        back = (f'<a href="/read/{quote(work_id)}">'
                + self._t("Back to the book") + "</a> · "
                if readable else "")
        body = (
            f"<h1>{_esc(title)}</h1>"
            + self._form_error(_esc(message))
            + self._progress_form(work_id, return_to=return_to,
                                  values=values, part=part,
                                  part_total=part_total)
            + '<p class="meta">' + back
            + f'<a href="/work/{quote(work_id)}">'
            + self._t("About this work") + "</a> · "
            + '<a href="/shelf">' + self._t("Back to your shelf")
            + "</a></p>")
        return self._render(title, body)

    def save_progress(self, work_id: str, status: str,
                      percent_text: str | None, note: str,
                      part: int = 0, part_total: int = 0):
        """Save the manual progress form, or refuse in plain words.

        A blank percent is not a zero: the form arrives prefilled,
        so an emptied field is a slip, and a slip must never erase
        where someone stopped. A save that does not move the
        position -- the same status and percent, the natural
        "let me note where I stopped" -- keeps the exact marked
        chapter and the saved part whole; a real move lets the
        chapter go (the form says so before the click) and keeps
        the part the form stood on, or no part at all when the
        save came from the record, never a stale one. Blank
        with progress saved is
        refused with the saved percent named (typing 0 still
        starts over, on purpose); blank with nothing to lose is
        the zero it looks like, and finished needs no percent at
        all. Anything else out of bounds is refused the same way,
        for the error page to show -- never a bare status line."""
        if status not in STATUSES:
            raise ValueError(self._t(
                "that status does not work: choose want to read, "
                "reading, or finished. Nothing was changed."))
        text = (percent_text or "").strip()
        if not text:
            saved = self.reading.get(work_id)
            if status == "finished":
                percent = 100
            elif saved is not None and saved.percent > 0:
                raise ValueError(self._tf(
                    "the percent was left blank, so nothing was "
                    "changed: your saved progress is still {0}%. "
                    "Type a percent from 0 to 100 — 0 if you "
                    "really want to start over — or mark the book "
                    "finished.", saved.percent))
            else:
                percent = 0
        else:
            # 42, 42,5, 42.5, and 42% are one person saying one
            # thing; the stored percent is the nearest whole.
            match = re.fullmatch(
                r"(\d{1,3})(?:[.,](\d{1,2}))?\s*%?", text)
            percent = -1
            if match:
                typed = int(match.group(1)) + (
                    int((match.group(2) or "0").ljust(2, "0")) / 100)
                if typed <= 100:
                    percent = int(typed + 0.5)
            if not 0 <= percent <= 100:
                raise ValueError(self._t(
                    "that percent does not work: type a number "
                    "from 0 to 100, like 42, 42,5, or 42%. "
                    "Nothing was changed."))
        if not (1 <= part <= part_total <= MAX_PARTS):
            part = part_total = 0
        # The position this save really lands on, normalized the
        # same way the state keeps it, so "unchanged" is judged
        # on what would be stored, not on what was typed.
        landed_status, landed = status, percent
        if landed_status == "finished":
            landed = 100
        elif landed == 100:
            landed_status = "finished"
        elif landed > 0 and landed_status == "want":
            landed_status = "reading"
        saved = self.reading.get(work_id)
        place = place_label = ""
        if saved is not None and saved.status == landed_status \
                and saved.percent == landed:
            # The position did not move: the exact chapter and
            # the saved part stay exactly as they were. A part
            # never saved before (progress from before parts
            # existed, or from the record) is filled in from the
            # reading page the reader is saving from.
            place, place_label = saved.place, saved.place_label
            if saved.part:
                part, part_total = saved.part, saved.part_total
        try:
            return self.reading.set(
                work_id, status, percent, note, place=place,
                place_label=place_label, part=part,
                part_total=part_total)
        except ValueError as error:
            raise ValueError(self._t(
                "your progress could not be saved this time. "
                "Nothing was changed; try again.")) from error

    def finish_reading(self, work_id: str):
        """Mark a book finished from its last part, one click.

        The bookmark note is read back from the saved state here,
        never from the form, so finishing cannot erase or rewrite
        it -- a stale tab included. The exact marked chapter and
        the saved part are let go by the state itself (finished
        keeps no place); the end block says so before the click.
        Local only, like every reading entry."""
        saved = self.reading.get(work_id)
        return self.reading.set(
            work_id, "finished", 100,
            saved.note if saved is not None else "")

    def _showing_end(self, showing: str) -> str:
        """``partial`` when a kept EPUB/PDF showing carries one of
        this reader's own cut or skipped notes, else ``whole``.

        The notes are matched as the exact chrome that wrote them
        (a meta paragraph, in this language), never as loose words a book might contain in its
        own paragraphs. A false ``partial`` only qualifies the
        end; a false ``whole`` would call a cut book complete, so
        every known cut note counts."""
        # A kept showing is keyed by language, so only this
        # language's notes can be in it, and the cut note is
        # appended last: three bounded checks, never five full
        # scans of a sixteen-million-character book per opening.
        if self._t("<p class=\"meta\">Shown in part; "
                   "download for the full verified book.</p>") \
                in showing[-1000:]:
            return "partial"
        markers = (('<p class="meta">capítulo pulado:',
                    '<p class="meta">parte desta página não '
                    'pôde ser lida:')
                   if self.lang == "pt-BR" else
                   ('<p class="meta">chapter skipped:',
                    '<p class="meta">part of this page could not '
                    'be read:'))
        if any(m in showing for m in markers):
            return "partial"
        # A PDF page nobody could read at all carries its raw
        # problem, not the "part of this page" prefix -- a missing
        # content stream used to end as a whole book. The note's
        # exact place (the meta paragraph a page heading opens
        # with, the links line apart) is the chrome that wrote it.
        return "partial" if self._page_notes(showing) else "whole"

    def _page_notes(self, showing: str) -> int:
        """How many PDF pages carry an unreadable note, by the
        note's exact chrome place; 0 for a showing with no pages."""
        if 'id="page-' not in showing:
            return 0
        return len(re.findall(
            r'<h2 id="page-\d+">[^<]*</h2><p class="meta">(?!'
            + re.escape(self._t("Links on this page:")) + ")",
            showing))

    def _left_out_sentence(self, gaps: list[str],
                           download: bool = True) -> str:
        """What a search did not read, said beside its claim.

        Hidden clients on 0.27.0: a word standing in a skipped
        chapter got "does not appear in this book's own text" and
        a readable word "1 occurrence in this book. All of them",
        on a page whose reading admits the cut in so many words.
        A count or a zero over part of a book speaks only of the
        text shown, and names what stayed out -- never a verdict
        about a book LIV knows it did not read whole."""
        said = self._tf(
            "The search did not read this book whole here; what "
            "stayed out of the search: {0}. This speaks only of "
            "the text LIV can show, not of the whole book.",
            ", ".join(gaps))
        if download:
            said += " " + self._t(
                "Download the verified copy to search the full "
                "book.")
        return said

    def _search_left_out(self, showing: str, end: str) -> str:
        """The qualification a search in this showing owes, or ""
        for a book shown whole.

        The gaps are counted from this reader's own chrome notes
        (the same exact markers ``_showing_end`` trusts, never
        loose words a book might print), and only when a search
        asked -- opening a book pays none of it. A file that does
        not read here at all, and a PDF with no extractable text,
        examined no book text, which is said instead of a zero
        dressed as knowledge."""
        if any(self._t(note) in showing[:6000] for note in (
                "No text could be extracted from this PDF — it "
                "reads here as the page images it paints, without "
                "layout.",
                "No text or page images could be extracted from "
                "this PDF — only its outline and internal links "
                "could be read here.")):
            end = ""
        if end == "whole":
            return ""
        skipped = showing.count(
            '<p class="meta">capítulo pulado:'
            if self.lang == "pt-BR"
            else '<p class="meta">chapter skipped:')
        pages = self._page_notes(showing)
        cut = self._t("<p class=\"meta\">Shown in part; "
                      "download for the full verified book.</p>") \
            in showing[-1000:]
        gaps = []
        if skipped:
            gaps.append(self._tf(
                "{0} [[0:skipped chapter|skipped chapters]]",
                self._num(skipped)))
        if pages:
            gaps.append(self._tf(
                "{0} [[0:page|pages]] that could not be read whole",
                self._num(pages)))
        if cut:
            gaps.append(self._t(
                "a part cut off at the limit of what is read here"))
        if gaps:
            return self._left_out_sentence(gaps)
        if end == "partial":
            return self._left_out_sentence([self._t(
                "a part this showing notes as not read here")])
        return self._t(
            "This book could not be read here, so the search "
            "examined no text of it — a word may be in the book "
            "and not answer. Download the verified copy to open "
            "it in a local reader app.")

    def _book_end_html(self, work_id: str, records, chosen: int,
                       total: int, end: str) -> str:
        """The last part says the book ended, and offers the end.

        Only the real last part carries it, and only for a showing
        that really read: a broken or empty file gets no end at
        all, and a cut, skipped, or damaged showing is qualified
        in the heading itself -- never \"the end\" as if the book
        had been shown whole. Finishing is one plain form (no
        script), with what it keeps and what it lets go said
        before the click; a book already finished says so instead
        of offering the same button again."""
        if not end or chosen != total or total < 1:
            return ""
        title = _esc(records[0].title)
        if end == "partial":
            heading = self._tf(
                "This is the end of what LIV can show of {0} here",
                title)
            said = self._t(
                "This showing is in part — a cut, a skipped "
                "chapter, or a page that could not be read whole is "
                "noted in the reading above, and the book itself "
                "goes on. Download the verified copy for the full "
                "book. Marking it finished is your call: it says "
                "you finished the book, not that this page showed "
                "it whole.")
        elif end == "damaged":
            heading = self._tf(
                "You have reached the end of {0}, with places that "
                "could not be read", title)
            said = self._t(
                "The places shown as � in the text did not "
                "survive in this file, so this was the whole file, "
                "damage included — not a promise that every "
                "word of the book was here.")
        else:
            heading = self._tf(
                "You have reached the end of {0}", title)
            said = ""
        entry = self.reading.get(work_id)
        if entry is not None and entry.status == "finished":
            action = ("<p>" + self._t(
                "You already marked this book finished (100%). "
                "It waits under Finished on your shelf; marking a "
                "place or saving progress below starts it again "
                "whenever you want.") + "</p>")
        else:
            keeps = []
            if entry is not None and entry.percent:
                keeps.append(self._tf(
                    "Your saved progress ({0}%) becomes 100%.",
                    entry.percent))
            else:
                keeps.append(self._t(
                    "Marking it finished saves 100%, only on this "
                    "machine."))
            if entry is not None and entry.note:
                keeps.append(self._t(
                    "Your bookmark note stays exactly as it is."))
            if entry is not None and entry.place_label:
                keeps.append(self._tf(
                    "The exact place you marked ({0}) is let go, "
                    "because the book is over — Continue "
                    "reading will no longer show this book.",
                    _esc(entry.place_label)))
            elif entry is not None and entry.part:
                keeps.append(self._t(
                    "The saved part is let go, because the book is "
                    "over — Continue reading will no longer "
                    "show this book."))
            where = (
                f'<input type="hidden" name="parte" value="{chosen}">'
                f'<input type="hidden" name="partes" '
                f'value="{total}">' if total > 1 else "")
            action = (
                '<p class="meta">' + " ".join(keeps) + "</p>"
                + f'<form action="/progress/{quote(work_id)}" '
                'method="post">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                '<input type="hidden" name="return_to" value="read">'
                '<input type="hidden" name="finish" value="1">'
                + where
                + f'<button type="submit">'
                + self._t("I finished this book")
                + "</button></form>")
        links = (
            '<p class="meta">'
            + f'<a href="/shelf">' + self._t("Back to your shelf")
            + "</a> · "
            + f'<a href="/read/{quote(work_id)}?parte=1">'
            + self._t("Read it again from the beginning")
            + "</a> · "
            + f'<a href="/work/{quote(work_id)}">'
            + self._t("About this work") + "</a></p>")
        return ('<section class="book-end">'
                f"<h2>{heading}</h2>"
                + (f"<p>{said}</p>" if said else "")
                + action + links + "</section>")

    def _parts_nav(self, work_id: str, part: int, total: int,
                   opening: bool = False) -> str:
        """Where you are in a long book, and the way on: part
        current/total, previous and next, every part by number.
        A book that fits one page gets no chrome it never had."""
        if total <= 1:
            return ""
        links = []
        if part > 1:
            links.append(
                f'<a href="/read/{quote(work_id)}?parte={part - 1}">'
                + self._t("← Previous part") + "</a>")
        links.append("<strong>"
                     + self._tf("Part {0} of {1}", part, total)
                     + "</strong>")
        if part < total:
            links.append(
                f'<a href="/read/{quote(work_id)}?parte={part + 1}">'
                + self._t("Next part →") + "</a>")
        numbers = " ".join(
            f"<strong>{number}</strong>" if number == part else
            f'<a href="/read/{quote(work_id)}?parte={number}">'
            f"{number}</a>"
            for number in range(1, total + 1))
        note = ('<p class="meta">' + self._t(
            "This book is long, so you read it in parts here: the "
            "whole book is here, part by part, with nothing cut "
            "off at the end. You do not need to download anything "
            "to finish it.") + "</p>" if opening else "")
        return (note + '<nav class="reading-parts" aria-label="'
                + _esc(self._t("Parts of this book")) + '">'
                + " · ".join(links)
                + f'<span class="meta">{numbers}</span></nav>')

    @staticmethod
    def _continue_part(parts: list[str], entry) -> tuple | None:
        """``(part, total, exact)`` for Continue in a book read
        in parts with no chapter anchor to land on, or None.

        The part saved with the progress wins, while this
        showing is split into the same number of parts it was
        saved under -- a different splitting is a different
        numbering, never trusted as the same place. Without a
        saved part (progress from before parts existed, or a
        percent typed on the record), the percent is walked
        over the parts' real lengths and the result is declared
        approximate wherever it is shown. The start of the book
        is never called where someone stopped."""
        if entry is None or len(parts) <= 1 \
                or entry.status != "reading":
            return None
        if entry.part and entry.part_total == len(parts):
            return entry.part, len(parts), True
        if not 0 < entry.percent < 100:
            return None
        lengths = [len(piece) for piece in parts]
        wanted = entry.percent * sum(lengths) / 100
        walked = 0
        for number, length in enumerate(lengths, 1):
            walked += length
            if wanted < walked:
                return number, len(parts), False
        return len(parts), len(parts), False

    @staticmethod
    def _choose_part(parts: list[str], part: int | None,
                     destination: str = "", find: str = "",
                     plain: bool = False,
                     continue_part: int = 0) -> int:
        """The part to open: the one asked for, clamped with
        grace (a part past the end is the last part, never an
        error page); else the part a saved place or a searched
        passage really sits in; else the first."""
        if part is not None:
            return min(max(part, 1), len(parts))
        if destination == "continuar":
            found = _anchor_parts(parts).get("continuar")
            if found:
                return found
            if 1 <= continue_part <= len(parts):
                return continue_part
        if find:
            found = _part_with_text(parts, find, plain=plain)
            if found:
                return found
        return 1

    def _book_search_form(self, work_id: str,
                          find: str = "") -> str:
        """Search inside the book being read, where the reader
        already is: one plain GET form, no script, this book
        only -- never a rescan of the whole shelf to find a
        sentence in the volume open on the screen. The box
        remembers what was searched, so correcting a word is an
        edit and not a retyping (hidden clients): the query
        comes back escaped like any other words on the page,
        inside the labelled field a keyboard and a screen reader
        already meet, and the result strip names it too."""
        return (
            f'<form class="book-search" '
            f'action="/read/{quote(work_id)}" method="get">'
            f"<label>{self._t('Search in this book')} "
            '<input type="text" name="achar" maxlength="500" '
            + (f'value="{_esc(find)}" ' if find else "")
            + 'placeholder="'
            + self._t("a word, or “an exact phrase” in quotes")
            + '"></label>'
            '<input type="hidden" name="lista" value="1"> '
            f"<button type=\"submit\">{self._t('Search')}"
            "</button></form>")

    def _with_passages(self, parts, chosen, find, work_id,
                       plain=False, movable=True, passage=0,
                       list_page=0, chapter_labels=None,
                       left_out=""):
        """(chosen, shown, strip) for a search inside this book.

        Every occurrence in every part is listed, a page at a
        time, with its chapter (or its place in the book) and its
        own words, each one a plain link that lands on it --
        including the 201st Capitú, which the old hundred-mark
        ceiling made unreachable for the most natural search in
        a novel, a character's name. The highlight itself stays
        a window of a hundred around the occurrence asked for,
        so a common word never turns a reading page into ten
        thousand marks; the list is what reaches everything, and
        the two numbers are always said. Loose words list the
        places they meet and paint the words, never the stretch
        between them, and the exact phrase's own count stands
        beside them, so this page and the shelf search never
        show two unexplained numbers for one search. Only this
        book's parts are scanned, inside the search's character
        budget; a bound that bites is declared, never silent.
        No script: fragments do the landing, as #continuar did.
        The query is searched for, carried in links, and named
        in the strip, escaped -- a count or a zero that does not
        say what it counted is a page a person returning to the
        tab cannot read. ``left_out`` is what this showing never
        read (a skipped chapter, a cut, damage -- see
        ``_search_left_out``): with it, or with the search's own
        character budget spent, the zero, the count, and the list
        speak only of the text shown and say what stayed out,
        never "in this book" and never "all of them" unqualified.
        A whole book keeps its full claim."""
        if not find:
            return chosen, (_esc(parts[chosen - 1]) if plain
                            else parts[chosen - 1]), ""
        parsed = parse_full_text_query(find)
        loose = not parsed.phrases and len(parsed.terms) > 1
        texts: dict[int, str] = {}
        chunks_by_part: dict[int, object] = {}
        found: list[tuple] = []  # (part, start, end, chapter, at)
        exact_total = 0
        common_capped = False
        capped = False
        partial = False
        scanned = 0
        chapter = ""
        for number, piece in enumerate(parts, 1):
            if scanned > MAX_TOTAL_TEXT_CHARS:
                partial = True
                break
            text, chunks = ((piece, None) if plain
                            else _plain_with_map(piece))
            texts[number] = text
            chunks_by_part[number] = chunks
            marks = _chapter_marks(piece, chunks, chapter_labels) \
                if chunks else []
            room = MAX_BOOK_OCCURRENCES - len(found)
            spans, more, exact, common = occurrences_in_text(
                text, find, max(room, 0)) if room > 0 else \
                ([], True, 0 if loose else None, False)
            capped = capped or more
            common_capped = common_capped or common
            exact_total += exact or 0
            at = 0
            for start, finish in spans:
                while at < len(marks) and marks[at][0] <= start:
                    chapter = marks[at][1]
                    at += 1
                found.append((number, start, finish, chapter,
                              scanned + start))
            while at < len(marks):
                chapter = marks[at][1]
                at += 1
            scanned += len(text)
        total_chars = max(scanned, 1)
        shown_in_part = bool(left_out) or partial
        notes = ""
        if partial:
            notes += " " + self._t(
                "This book is longer than one search examines, so "
                "this covers only its first part.")
        if left_out:
            notes += " " + left_out
        if not found:
            note = self._tf(
                ("The words of “{0}” never appear close together "
                 "in what LIV can show of this book." if loose else
                 "“{0}” does not appear in what LIV can show of "
                 "this book.") if shown_in_part else
                ("The words of “{0}” never appear close together "
                 "in this book." if loose else
                 "“{0}” does not appear in this book's own text."),
                _esc(find.strip() or find))
            note += " " + self._t(
                "Accents, capitals, and old spelling do not "
                "matter — teoria finds theoria, janela finds "
                "janella — and the passage shows the edition's "
                "own words. Some old forms still slip through "
                "(throno, jornaes, machina), so try the "
                "edition's spelling if a word should be here.")
            return chosen, (_esc(parts[chosen - 1]) if plain
                            else parts[chosen - 1]), \
                f'<p class="reading-strip">{note}{notes}</p>'
        target = passage if 1 <= passage <= len(found) else 0
        if target:
            chosen = found[target - 1][0]
        elif movable:
            chosen = found[0][0]
        in_part = [(place, item) for place, item in
                   enumerate(found, 1) if item[0] == chosen]
        shown = _esc(parts[chosen - 1]) if plain \
            else parts[chosen - 1]
        window: list = []
        if in_part:
            place = next((i for i, (n, _i) in enumerate(in_part)
                          if n == target), 0)
            first = place // MAX_HIGHLIGHTED_PASSAGES \
                * MAX_HIGHLIGHTED_PASSAGES
            window = in_part[first:first + MAX_HIGHLIGHTED_PASSAGES]
            painted = [(n, passage_word_spans(
                texts[chosen], find, (item[1], item[2])))
                for n, item in window]
            shown = (_mark_plain(parts[chosen - 1], painted)
                     if plain else _mark_html(
                         parts[chosen - 1],
                         chunks_by_part[chosen], painted))

        def link(params, fragment=""):
            return (f'/read/{quote(work_id)}?'
                    + _esc(urlencode(params)) + fragment)

        elsewhere = ""
        other_parts = sorted({item[0] for item in found}
                             - {chosen})
        if other_parts:
            first_in = {}
            for n, item in enumerate(found, 1):
                first_in.setdefault(item[0], n)
            elsewhere = (
                " " + self._t("Passages also in:") + " "
                + " · ".join(
                    f'<a href="{link({"parte": n, "achar": find, "trecho": first_in[n]}, f"#trecho-{first_in[n]}")}">'
                    + self._tf("part {0}", n) + "</a>"
                    for n in other_parts) + ".")
        if capped:
            counted = self._tf(
                "That is more than the list carries: these are "
                "the first {0}, in book order. Add a rarer word "
                "to reach the rest.", self._num(len(found)))
        elif loose:
            counted = self._tf(
                "{0} [[0:place|places]] in the text LIV can show "
                "of this book where all the words appear close "
                "together." if shown_in_part else
                "{0} [[0:place|places]] in this book where all "
                "the words appear close together.",
                self._num(len(found)))
        else:
            counted = self._tf(
                "{0} [[0:occurrence|occurrences]] in the text "
                "LIV can show of this book." if shown_in_part else
                "{0} [[0:occurrence|occurrences]] in this book.",
                self._num(len(found)))
        if loose:
            counted += " " + self._tf(
                "Without quotes a place is where every word "
                "appears close together, not necessarily the "
                "exact phrase; the exact phrase appears {0} "
                "[[0:time|times]] — put it in quotes to list "
                "only it.", self._num(exact_total))
        if common_capped:
            counted += " " + self._t(
                "These words are so common that only the first "
                "places the rarest one stands were examined, so "
                "there may be further places; add a rarer word "
                "for a complete list.")
        here = (self._tf(
            "{0} [[0:passage|passages]] from your search "
            "highlighted in this part.", self._num(len(window)))
            if window else self._t(
                "No passage from your search in this part."))
        if len(in_part) > len(window):
            here += " " + self._t(
                "There are further passages in this part beyond "
                "these; the list reaches every one, and opening "
                "an occurrence highlights the hundred around it.")
        pages = (len(found) + OCCURRENCES_PER_LIST_PAGE - 1) \
            // OCCURRENCES_PER_LIST_PAGE
        page = list_page or ((target - 1)
                             // OCCURRENCES_PER_LIST_PAGE + 1
                             if target else 1)
        page = min(max(page, 1), pages)
        low = (page - 1) * OCCURRENCES_PER_LIST_PAGE
        items = ""
        for n, (part, start, finish, label, at) in enumerate(
                found[low:low + OCCURRENCES_PER_LIST_PAGE],
                low + 1):
            where = _esc(label) if label else self._tf(
                "{0}% of the text shown" if shown_in_part
                else "{0}% of the book",
                round(at * 100 / total_chars))
            if len(parts) > 1:
                where += " · " + self._tf("part {0}", part)
            items += (
                f'<li><span class="meta">{where}</span><br>'
                f'<a href="{link({"parte": part, "achar": find, "trecho": n}, f"#trecho-{n}")}">'
                + _esc(_occurrence_snippet(
                    texts[part], start, finish))
                + "</a></li>")
        paging = ""
        if pages > 1:
            # Fifty a page stays, by measurement: on a real
            # classic one list page is some 18 KB of a 754 KB
            # reading page, so a common word whole would add
            # close to a megabyte of list to every click.  What
            # the reader lacked was never a longer list -- it
            # was the middle: first and last in one click, and
            # any page by its number, a plain GET form, so 54
            # pages (or 520) are never walked one at a time.
            steps = []
            if page > 1:
                steps.append(
                    f'<a href="{link({"parte": chosen, "achar": find, "lista": 1}, "#ocorrencias")}">'
                    + self._t("First") + "</a>")
                steps.append(
                    f'<a href="{link({"parte": chosen, "achar": find, "lista": page - 1}, "#ocorrencias")}">'
                    + self._t("Previous occurrences") + "</a>")
            steps.append(self._tf("List page {0} of {1}.",
                                  page, self._num(pages)))
            if page < pages:
                steps.append(
                    f'<a href="{link({"parte": chosen, "achar": find, "lista": page + 1}, "#ocorrencias")}">'
                    + self._t("Further occurrences") + "</a>")
                steps.append(
                    f'<a href="{link({"parte": chosen, "achar": find, "lista": pages}, "#ocorrencias")}">'
                    + self._t("Last") + "</a>")
            paging = (
                '<p class="meta">' + " · ".join(steps) + " "
                f'<form class="list-jump" '
                f'action="/read/{quote(work_id)}#ocorrencias" '
                'method="get">'
                f'<input type="hidden" name="parte" value="{chosen}">'
                '<input type="hidden" name="achar" '
                f'value="{_esc(find)}">'
                f"<label>{self._t('Go to page')} "
                f'<input type="number" name="lista" min="1" '
                f'max="{pages}" value="{page}"></label> '
                f"<button type=\"submit\">{self._t('Go')}"
                "</button></form></p>")
        listing = (
            '<details class="occurrences" id="ocorrencias"'
            + ("" if target else " open") + "><summary>"
            + self._t("All of them in the text shown, in book "
                      "order — chapter and words" if shown_in_part else
                      "All of them, in book order — chapter and "
                      "words")
            + '</summary><p class="meta">'
            + self._t(
                "Only this book was searched. LIV's own notes, "
                "the folded index, and the source's license are "
                "left out; an index printed in the edition "
                "itself is book text and can appear.")
            + f'</p>{paging}<ol start="{low + 1}">{items}</ol>'
            + f"{paging}</details>")
        searched = self._tf("You searched for “{0}”.",
                            _esc(find.strip() or find))
        strip = (f'<p class="reading-strip">{searched} {counted} '
                 f"{here}"
                 f"{elsewhere}{notes}</p>" + listing)
        if target:
            # Walking the occurrences from the passage itself:
            # landing on 201 of 345 used to offer no next, no
            # previous, and no way back to the list, with the
            # only search box at the top of the whole book.  One
            # quiet bar stays with the reading (sticky, server
            # links, no script), says the place plainly, and
            # each step is the same plain link the list carries
            # -- across parts too, since the numbers are the
            # book's.  The ends simply have no link that way,
            # never a link to an occurrence that is not there;
            # a capped list says "of the first N listed", never
            # a total it did not count.  Back to the list opens
            # the page that carries this one.
            place_words = (
                "Place {0} of the first {1} listed" if capped
                and loose else
                "Occurrence {0} of the first {1} listed"
                if capped else
                "Place {0} of {1}" if loose else
                "Occurrence {0} of {1}")
            steps = ["<strong>" + self._tf(
                place_words, self._num(target),
                self._num(len(found))) + "</strong>"]
            if target > 1:
                steps.append(
                    f'<a href="{link({"parte": found[target - 2][0], "achar": find, "trecho": target - 1}, f"#trecho-{target - 1}")}">'
                    + self._t("Previous") + "</a>")
            if target < len(found):
                steps.append(
                    f'<a href="{link({"parte": found[target][0], "achar": find, "trecho": target + 1}, f"#trecho-{target + 1}")}">'
                    + self._t("Next occurrence" if not loose
                              else "Next place") + "</a>")
            steps.append(
                f'<a href="{link({"parte": chosen, "achar": find, "lista": (target - 1) // OCCURRENCES_PER_LIST_PAGE + 1}, "#ocorrencias")}">'
                + self._t("Back to the list") + "</a>")
            strip += ('<nav class="occurrence-nav" aria-label="'
                      + _esc(self._t("Occurrences of your search"))
                      + '">' + " · ".join(steps) + "</nav>")
        return chosen, shown, strip

    @staticmethod
    def _rewrite_anchor_links(markup: str, work_id: str, part: int,
                              anchors: dict[str, int]) -> str:
        """An in-book link leads to the part that carries its
        place: the index, the book's own cross-references, and a
        saved chapter keep working across parts. A link to this
        very part stays a plain fragment; an anchor no part
        carries is left exactly as it was."""
        def lead(match):
            anchor = match.group(1)
            where = anchors.get(anchor)
            if where is None or where == part:
                return match.group(0)
            return (f'href="/read/{quote(work_id)}'
                    f'?parte={where}#{anchor}"')
        return re.sub(r'href="#([^"]+)"', lead, markup)

    def read_part_for_anchor(self, work_id: str,
                             anchor: str) -> int | None:
        """Which reading part carries one indexed anchor, so the
        chapter form's redirect lands in the right part of a
        long book. ``None`` when the book or anchor is not here."""
        records = self.node.records_for(work_id)
        if not any(r.format == "epub" for r in records):
            return None
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError):
            return None
        showing, _entries, _total = self._epub_body(data, work_id)
        return _anchor_parts(
            _split_showing(showing, MAX_READ_CHARS)).get(anchor)

    def _reading_strip(self, entry, target=None, exact=False,
                       part_place=None) -> str:
        """Saved progress at the top of the reading page, where the
        reader lands, instead of only in the form at the bottom of
        a whole book. ``target`` is ``(anchor, heading)`` when the
        book has a heading index and the percent falls inside it:
        the way back in is labeled approximate, because the percent
        is the one the reader typed — no script runs here, no scroll
        is tracked, and nothing new is stored."""
        if entry is None:
            return ""
        strip = (
            ('<p class="reading-strip">' if target is not None
             else '<p class="reading-strip" id="continuar">')
            + self._tf("Your progress: {0}, {1}%",
                       self._t(_STATUS_LABELS[entry.status]),
                       entry.percent)
            + f"{' — ' + _esc(entry.note) if entry.note else ''}. "
            + self._t("Kept only on this machine; never synced."))
        if target is not None:
            anchor, heading = target
            if exact:
                strip += (
                    f' <a href="#{anchor}">'
                    + self._tf("Continue from where you stopped: {0}",
                               _esc(heading))
                    + "</a> " + self._t(
                        "That is the chapter you marked; no scroll "
                        "position is tracked."))
            else:
                strip += (
                    f' <a href="#{anchor}">'
                    + self._tf(
                        "Continue from where you stopped "
                        "(approximate): {0}", _esc(heading))
                    + "</a> "
                    + self._t(
                        "The percent is the one you typed, not a tracked "
                        "scroll position, so this jumps to the last "
                        "chapter at or before it."))
        elif part_place is not None:
            # A book in parts with no chapter to land on: the
            # saved part by name, or the percent's part said as
            # the approximation it is.
            number, total, saved_part = part_place
            link = (f' <a href="/read/{quote(entry.work_id)}'
                    '?to=continuar#continuar">')
            if saved_part:
                strip += (
                    link + self._tf(
                        "Continue from where you stopped: part "
                        "{0} of {1}", number, total)
                    + "</a> " + self._t(
                        "That is the part you were on when you "
                        "saved; no scroll position is tracked."))
            else:
                strip += (
                    link + self._tf(
                        "Continue from where you stopped "
                        "(approximate): part {0} of {1}",
                        number, total)
                    + "</a> " + self._t(
                        "No part was saved with this progress, so "
                        "the part comes from the percent you "
                        "typed, not a tracked scroll position. "
                        "Saving your progress from the reading "
                        "page keeps the exact part."))
        return strip + "</p>"

    def _chapter_mark_form(self, work_id, entries, entry) -> str:
        """Mark the place by chapter name, not by typed percent.

        No script runs in this reader, so nothing can follow the
        scroll; the honest no-script way is one collapsed choice
        of the book's own indexed chapters. The server recomputes
        the percent from the verified book -- the form carries
        only the anchor, never a claim about the book."""
        if not entries:
            return ""
        current = entry.place if entry else ""
        named = _chapter_display_labels(entries, self.lang)
        options = "".join(
            f'<option value="{anchor}"'
            f"{' selected' if anchor == current else ''}>"
            f"{_esc(named[anchor])}</option>"
            for anchor, _heading, _ in entries)
        return (
            '<details class="chapter-mark"><summary>'
            + self._t("Mark where you stopped")
            + "</summary>"
            f'<form action="/progress/{quote(work_id)}" method="post">'
            f'<input type="hidden" name="token" value="{self.form_token}">'
            f"<label>{self._t('Chapter where you stopped')} "
            f'<select name="chapter">{options}</select></label> '
            f"<button type=\"submit\">{self._t('Save this place')}"
            "</button></form><p class=\"meta\">"
            + self._t(
                "The percent is worked out from the book itself; "
                "Continue reading then opens right at this chapter. "
                "Kept only on this machine.")
            + " " + self._t(
                "In the text itself, “Mark here” under a chapter "
                "saves that chapter, with nothing to pick.")
            + "</p></details>")

    def _with_mark_here(self, shown: str, work_id: str, entries,
                        entry) -> str:
        """One small "Mark here" under each indexed chapter of
        the part being read, so the place is saved where the
        person is instead of on an expedition to the top or the
        end of a whole book and a list of every chapter.

        Put on the page as it is assembled, never into the kept
        showing: the form carries this window's token, the
        saved place changes under the same book, and the cached
        rendering (and its renderer stamp) stays the book alone.
        The control is the existing chapter form's own route
        with the one anchor already chosen -- the server still
        recomputes the percent from the verified book, the note
        is kept, and nothing leaves this machine -- so there is
        no second way to save a place and no scroll is tracked.
        It stands after the heading element, never inside it, so
        anchors, the index, and the heading levels are exactly
        what the book made them; a chapter whose anchor is the
        empty span before a printed title carries it under that
        title. The chapter already marked says so instead of
        offering the button again, which is also the answer a
        person lands on right after marking: the route returns
        to the marked chapter. A native button, named for its
        chapter, so the keyboard and a screen reader meet the
        same control the eye does; printing leaves it out."""
        if not entries:
            return shown
        named = _chapter_display_labels(entries, self.lang)
        marked = entry.place if entry else ""

        def control(match):
            anchor = match.group(2) or match.group(3)
            if anchor not in named:
                return match.group(0)
            if anchor == marked:
                return (match.group(0) + '<p class="mark-here">'
                        + self._t(
                            "You stopped here — your bookmark is "
                            "saved at this chapter, only on this "
                            "machine.")
                        + "</p>")
            return (
                match.group(0)
                + f'<form class="mark-here" '
                  f'action="/progress/{quote(work_id)}" '
                  'method="post">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                f'<input type="hidden" name="chapter" '
                f'value="{anchor}">'
                '<button type="submit" aria-label="'
                + self._tf("Mark here: save your place at {0}",
                           _esc(named[anchor]))
                + f'">{self._t("Mark here")}</button></form>')

        # A numeral and the title right under it are one chapter
        # opening (``LV`` / ``Olhos de ressaca``), so the control
        # stands under both, never between them -- unless that
        # next heading is an indexed place of its own, which
        # keeps its own.
        return re.sub(
            r'<(h[1-6]|p) id="(titulo-[0-9]+)"[^>]*>.*?</\1>'
            r'(?:<h[1-6](?![^>]* id="titulo-)[^>]*>.*?</h[1-6]>)?'
            r'|<span id="(titulo-[0-9]+)"></span>'
            r'(?:<h[1-6][^>]*>.*?</h[1-6]>)?',
            control, shown, flags=re.DOTALL)

    def mark_chapter(self, work_id: str, anchor: str):
        """Save an indexed chapter as the reader's place.

        The anchor must be one this book's index really carries
        right now; percent and label come from the verified book,
        the reader's note is kept, and a book with no index (or no
        such chapter) refuses instead of storing a guess."""
        records = self.node.records_for(work_id)
        if not any(r.format == "epub" for r in records):
            raise ValueError("this work has no chapter index here")
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError) as error:
            raise ValueError("this work is not on your shelf") from error
        _, entries, total = self._epub_body(data, work_id)
        named = _chapter_display_labels(entries, self.lang)
        for found, heading, offset in entries:
            if found == anchor:
                percent = (min(99, round(offset * 100 / total))
                           if total > 0 else 0)
                note = self.reading.get(work_id)
                return self.reading.set(
                    work_id, "reading", percent,
                    note.note if note else "",
                    place=anchor, place_label=named[found])
        raise ValueError("that chapter is not in this book's index")

    def chapter_jump(self, work_id: str, query: str):
        """Ask this book's index for a chapter, without script.

        Returns ``(anchor, None)`` for the one chapter asked for,
        ``(None, page)`` when several match (a choice, never a
        guess) or none does (said plainly), and None when the
        work is not a held EPUB. The question may be the number
        (``55``), the Roman numeral the edition stated
        (``CXXIX``), a named division (``parte 12``), or part of
        a title; Roman and Arabic are the same number, whichever
        the body stated, and a bare number means the chapter of
        that number when the book has one. Only an anchor this
        book's index really carries can come back, so the
        redirect built from it never leaves the book, whatever
        the question says. The index is the kept showing's own,
        so asking costs no new extraction of a book already read.
        """
        records = self.node.records_for(work_id)
        if not any(r.format == "epub" for r in records):
            return None
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError):
            return None
        showing, entries, _total = self._epub_body(data, work_id)
        asked = " ".join((query or "").split())[:80]
        folded = _fold_heading(asked)
        declared = _asked_declaration(asked)
        bare = (_numeral_value(folded)
                if re.fullmatch(r"[0-9]{1,4}[oa]?|[ivxlcdm]{1,15}",
                                folded) else None)
        # Folding erases punctuation, the minus sign included, so
        # "-1" used to land silently on chapter I -- a chapter
        # nobody asked for. A signed numeral, alone or after a
        # division word, gets the same plain miss as 999; a title
        # carrying a hyphen is no full match and still searches.
        signed = re.fullmatch(
            r"(?:cap[ií]tulo|cap\.?|chapter|parte|part|livro|book|"
            r"tomo|canto|se[çc][aã]o|section|volume|vol\.?)?\s*"
            r"[-+\u2212]\s*(?:[0-9]{1,4}[oaºª]?|[ivxlcdm]{1,15})",
            asked, re.IGNORECASE)
        if signed or (declared is not None
                      and re.search(r"[-+\u2212]", asked)):
            # The looser asking (``capítulo nº -1``) must not
            # smuggle the sign past the guard above.
            matches = []
        elif declared is not None:
            kind, number = declared
            # An edition that sets its chapters as a bare numeral
            # (``LV — ...``) stated no kind, but a person asking
            # for ``capítulo 55`` plainly means that chapter --
            # the bare number already landed there, so the words
            # must not do worse. A chapter the edition did name
            # wins over a bare numeral of the same number, and
            # every other kind still means only itself, so
            # ``parte 12`` never becomes a chapter.
            kinds = ("chapter", "") if kind == "chapter" else (kind,)
            matches = [entry for entry in entries
                       if (stated := _label_declaration(entry[1]))
                       and stated[0] in kinds
                       and stated[1] == number]
            if kind == "chapter":
                named_kind = [
                    entry for entry in matches
                    if (_label_declaration(entry[1])
                        or ("", None))[0] == "chapter"]
                matches = named_kind or matches
        elif bare is not None:
            matches = [entry for entry in entries
                       if (_label_declaration(entry[1])
                           or ("", None))[1] == bare]
            chapters = [entry for entry in matches
                        if (_label_declaration(entry[1])
                            or ("", None))[0] == "chapter"]
            matches = chapters or matches
        elif folded:
            matches = [entry for entry in entries
                       if folded in _fold_heading(entry[1])]
        else:
            matches = []
        if len(matches) == 1:
            return matches[0][0], None
        title = records[0].title
        anchors = _anchor_parts(
            _split_showing(showing, MAX_READ_CHARS))
        if matches:
            named = _chapter_display_labels(entries, self.lang)
            body = (
                f"<h1>{_esc(title)}</h1><p>"
                + self._tf("Which one do you mean? These chapters "
                           "match “{0}”.", _esc(asked))
                + "</p><ul>"
                + "".join(
                    f'<li><a href="/read/{quote(work_id)}'
                    + (f'?parte={anchors[anchor]}'
                       if anchors.get(anchor, 1) > 1 else "")
                    + f'#{anchor}">'
                    f"{_esc(named[anchor])}</a></li>"
                    for anchor, _heading, _ in matches)
                + "</ul>")
        else:
            body = (
                f"<h1>{_esc(title)}</h1><p>"
                + self._tf(
                    "No chapter in this book's index matches "
                    "“{0}”. Try the number, the Roman numeral, or "
                    "part of the title — some old editions mark "
                    "only part of the chapters.", _esc(asked))
                + "</p>")
        body += (f'<p><a href="/read/{quote(work_id)}">'
                 + self._t("Back to the book") + "</a></p>")
        return None, self._render(title, body)

    def _continue_action(self, entry, record) -> str:
        """One click back into the book, at the saved place.

        The reading page puts ``id="continuar"`` on the marked
        chapter (or the nearest one for a typed percent, or the
        progress strip when the book has no index), so the card
        needs no book extraction on the home page. A work whose
        copy is not here never promises reading."""
        if not (self.node.has_work(entry.work_id)
                and record.format in _READABLE_FORMATS):
            label, href = (self._t('See the record'),
                           f"/work/{quote(entry.work_id)}")
        elif entry.place or entry.part or 0 < entry.percent < 100:
            label, href = (
                self._t('Continue where you stopped'),
                f"/read/{quote(entry.work_id)}?to=continuar#continuar")
        else:
            label, href = (self._t('Read here'),
                           f"/read/{quote(entry.work_id)}")
        return (f'<br><a class="work-action"'
                f'{_action_label_attr(label, record.title)} '
                f'href="{href}">{label}</a>')

    def _stopped_part(self, entry) -> str:
        """The saved part in words, when no chapter names the
        place: a card or record that knows the part says it."""
        if entry is None or entry.place_label or not entry.part:
            return ""
        return self._tf("You stopped at part {0} of {1}",
                        entry.part, entry.part_total)

    def _resolvable_reading(self, status: str) -> list:
        """One status's entries this shelf can name, newest first:
        removed works and entries with no catalog record here are
        skipped before any slicing, so they never eat a slot or
        inflate a denominator."""
        resolvable = []
        for entry in self.reading.by_status(status):
            if entry.work_id in self.node.declined:
                continue
            records = self.node.records_for(entry.work_id)
            if records:
                resolvable.append((entry, records[0]))
        return resolvable

    def _reading_card(self, entry, record) -> str:
        """One work on a reading shelf: the same card whatever the
        status, the badge saying where the reader left it -- a
        percent only while it is being read, never a hollow
        "0% read" on a book not started yet."""
        initials = "".join(
            word[0].upper() for word in record.title.split()[:2]
            if word and word[0].isalnum()) or "L"
        cover_class = sum(entry.work_id.encode()) % 4
        badge = (self._tf('{0}% read', entry.percent)
                 if entry.status == "reading"
                 else self._t(_STATUS_LABELS[entry.status]))
        return (
            "<div class=\"work work-card\">"
            f"<div class=\"cover cover-{cover_class}\" "
            f"aria-hidden=\"true\">{_esc(initials)}</div>"
            "<div class=\"work-body\">"
            f"<h3 class=\"work-title\">"
            f"<a href=\"/work/{quote(entry.work_id)}\">"
            f"{_esc(record.title)}</a></h3>"
            f"<div class=\"work-author\">"
            f"{_esc(record.author or self._t('unknown author'))}</div>"
            f"<span class=\"badge\">{badge}</span>"
            + (f'<div class="meta">'
               + self._tf("You stopped at: {0}",
                          _esc(entry.place_label)) + "</div>"
               if entry.place_label else
               f'<div class="meta">{self._stopped_part(entry)}</div>'
               if self._stopped_part(entry) else "")
            + f"{'<div class=\"meta\">' + _esc(entry.note) + '</div>' if entry.note else ''}"
            + self._continue_action(entry, record)
            + "</div></div>")

    @staticmethod
    def _shelf_href(params: dict) -> str:
        """A shelf address carrying the listings' pages in one
        fixed order, so paging one shelf never resets another."""
        order = ("page", "reading_page", "want_page",
                 "finished_page")
        query = "&amp;".join(f"{name}={params[name]}"
                              for name in order if name in params)
        return f"/shelf?{query}" if query else "/shelf"

    def _status_shelf(self, status: str, page: int = 1,
                      error: str = "",
                      carry: dict | None = None) -> tuple[str, int]:
        """The "Want to read" / "Finished" shelf and its clamped
        page. Marking a book must never make it vanish: the
        status the reader picked is a shelf they can see, paged
        like "Continue reading", most recently marked first,
        with the same honest denominator and the same malformed-
        page report inside the section only."""
        heading, anchor, param, template = {
            "want": (
                "Want to read", "want-to-read", "want_page",
                "Showing {0}–{1} of {2} works you want to read "
                "that are in this shelf's catalog, most recently "
                "marked first (page {3} of {4}); entries with no "
                "catalog record here are skipped."),
            "finished": (
                "Finished", "finished", "finished_page",
                "Showing {0}–{1} of {2} finished works that are "
                "in this shelf's catalog, most recently finished "
                "first (page {3} of {4}); entries with no catalog "
                "record here are skipped."),
        }[status]
        title = f'<h2 id="{anchor}">{self._t(heading)}</h2>'
        carry = {name: value for name, value in (carry or {}).items()
                 if value > 1}
        if error:
            return (
                title + "<p>"
                + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ", _esc(error))
                + f'<a href="{self._shelf_href(carry)}#{anchor}">'
                + self._t("go to the first page of this section")
                + "</a>.</p>"), 1
        resolvable = self._resolvable_reading(status)
        if not resolvable:
            return "", 1
        last_page = max(1, -(-len(resolvable) // MAX_RESULTS))
        page = min(max(page, 1), last_page)
        start = (page - 1) * MAX_RESULTS
        shown = resolvable[start:start + MAX_RESULTS]
        note = ""
        pager = ""
        if last_page > 1:
            note = (
                "<p class=\"meta\">"
                + self._tf(template, self._num(start + 1),
                           self._num(start + len(shown)),
                           self._num(len(resolvable)),
                           page, last_page)
                + "</p>")
            links = []
            for target, label in ((page - 1, "Previous page"),
                                  (page + 1, "Next page")):
                if not 1 <= target <= last_page:
                    continue
                href = (self._shelf_href({**carry, param: target})
                        + f"#{anchor}")
                links.append(f'<a href="{href}">{self._t(label)}</a>')
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        return (title + note
                + "".join(self._reading_card(entry, record)
                          for entry, record in shown)
                + pager), page

    def _continue_reading(
            self, reading_page: int = 1, catalog_page: int = 1,
            error: str = "", limit: int = 0,
            carry: dict | None = None) -> tuple[str, int]:
        """The "Continue reading" section and its clamped page.

        Entries whose work has no record on this shelf are
        skipped before slicing, like duplicate records are
        deduplicated before slicing in the other listings: an
        unresolvable entry never eats a slot, so pages are
        consecutive MAX_RESULTS slices of the resolvable entries
        in the same most-recent-first order, and the honest
        denominator is the resolvable count, not every entry.
        One entry exists per work, so a work catalogued twice is
        still one line and counts once. A page past the end
        clamps to the last page, whose note says which it is.
        Pager links carry the catalog's page when it is not the
        first, so paging this section never resets the catalog
        below it (and the catalog's links do the same in
        return). A malformed ``reading_page`` is reported in
        this section only -- the catalog was asked for correctly
        and still lists -- mirroring the curator page, where a
        malformed ``collections_page`` leaves the header and
        works up (and a malformed works ``page`` leaves the
        collections up).
        """
        if error:
            href = (f"/shelf?page={catalog_page}"
                    if catalog_page > 1 else "/")
            return (
                f"<h2>{self._t('Continue reading')}</h2><p>"
                + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ", _esc(error))
                + f"<a href=\"{href}\">"
                + self._t("go to the first page of Continue reading")
                + "</a>.</p>"), 1
        resolvable = self._resolvable_reading("reading")
        if not resolvable:
            return "", 1
        if limit:
            # The opening screen: the books actually in hand,
            # most recent first, never a hundred cards pushing
            # the showcase off the screen -- and the way to the
            # whole shelf stated when there are more.
            shown = resolvable[:limit]
            note = ""
            if len(resolvable) > limit:
                note = (
                    "<p class=\"meta\">"
                    + self._tf(
                        "The {0} most recent of {1} works you are "
                        "reading. ", self._num(len(shown)),
                        self._num(len(resolvable)))
                    + '<a href="/shelf">'
                    + self._t("See them all on your shelf")
                    + "</a>.</p>")
            return (f"<h2>{self._t('Continue reading')}</h2>" + note
                    + "".join(self._reading_card(entry, record)
                              for entry, record in shown)), 1
        last_page = max(1, -(-len(resolvable) // MAX_RESULTS))
        reading_page = min(max(reading_page, 1), last_page)
        start = (reading_page - 1) * MAX_RESULTS
        shown = resolvable[start:start + MAX_RESULTS]
        parts = [self._reading_card(entry, record)
                 for entry, record in shown]
        note = ""
        pager = ""
        if last_page > 1:
            note = (
                "<p class=\"meta\">"
                + self._tf(
                    "Showing {0}–{1} of {2} works you are reading "
                    "that are in this shelf's catalog, most recently "
                    "read first (page {3} of {4}); reading entries "
                    "with no catalog record here are skipped.",
                    self._num(start + 1),
                    self._num(start + len(shown)),
                    self._num(len(resolvable)),
                    reading_page, last_page)
                + "</p>")
            links = []
            for target, label in (
                    (reading_page - 1, "Previous page"),
                    (reading_page + 1, "Next page")):
                if not 1 <= target <= last_page:
                    continue
                params = {name: value for name, value
                          in (carry or {}).items() if value > 1}
                if catalog_page > 1:
                    params["page"] = catalog_page
                params["reading_page"] = target
                href = self._shelf_href(params)
                links.append(f"<a href=\"{href}\">{self._t(label)}</a>")
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        return (f"<h2>{self._t('Continue reading')}</h2>" + note
                + "".join(parts) + pager), reading_page


    def _command(self, rest: str) -> str:
        """An example CLI command that stocks *this* shelf.

        ``--data`` is a global option, so it goes before the
        subcommand, carrying the exact value this reader was
        started with (shell-quoted, then HTML-escaped like every
        other untrusted string on the page).  Without it, a reader
        started with ``--data ./shelf`` who copies an example
        literally stocks the default shelf instead and reloads to
        the same empty page, with no error anywhere.
        """
        prefix = "cypherlibrary"
        if self.data_dir:
            prefix += f" --data {shlex.quote(self.data_dir)}"
        return f"<code>{_esc(prefix)} {rest}</code>"

    def _starter_form(self, continuing: bool = False) -> str:
        """The one-click starter-works button (form-token guarded).

        This replaces the old first-run instruction to run a
        terminal command: a person who installed the LIV as
        software must never need a terminal to stock the shelf.
        The click is the consent — seeding signs with this shelf's
        curator key, so it never happens silently on first open,
        and a shelf emptied on purpose is never reseeded behind
        the reader's back; the button simply waits to be asked.
        Consent needs the fact stated, though: the page used to
        say the works were checked and kept on this computer and
        never that their records are signed with this shelf's
        key, editions the reader never checked -- so the cards
        then said a stranger-looking hash catalogued everything,
        and switching the network on would publish those
        attestations under the reader's key unannounced. The
        plain sentence rides with the button itself, so every
        door that offers the starter works (first run, help, an
        empty search) says it before the click. What signing
        should mean for works nobody here checked is a deeper
        question this sentence does not decide; it only stops
        hiding the present answer.
        """
        # Order, not hiding (hidden clients, 2026-12-18): the
        # legal-length paragraph used to be the first thing a new
        # reader met, 312 words before the first button. The fact
        # consent needs -- whose key signs, editions unchecked by
        # you, nothing leaves -- now stands in one plain sentence
        # before the click, and the whole detail stays on the
        # page, folded under its own summary, still before the
        # button in the document and one tap from anyone who
        # wants it in full. No truth was removed or softened.
        return (
            '<form action="/starter-works" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            + self._t(
                "<p class=\"meta\">Their catalog records are signed "
                "with this shelf's own key, even though you did "
                "not check these editions yourself; nothing "
                "leaves this computer unless you switch the "
                "network on.</p>")
            + "<details><summary>"
            + self._t("The honest detail, in full")
            + "</summary>"
            + self._t(
                "<p class=\"meta\">One honest detail before the "
                "click: putting these works here signs their "
                "catalog records with this shelf's own key — the "
                "same key that signs what you publish — even "
                "though you did not check these editions "
                "yourself; they came with LIV, each stating its "
                "rights and where its copy came from. That is why "
                "their cards say “catalogued by you (this "
                "shelf)”. Nothing leaves this computer unless "
                "you switch the network on.</p>")
            + "</details>"
            + self._t(
                "<p><button class=\"primary\" type=\"submit\">Continue from "
                "where it stopped</button></p></form>"
                if continuing else
                "<p><button class=\"primary\" type=\"submit\">Put the starter works "
                "on my shelf</button></p></form>")
        )

    def seed_starter_works(self, progress=None) -> dict:
        """Stock this shelf with the bundled starter works.

        The same ``seed_starter`` the CLI's ``commons seed`` runs,
        signed with this shelf's curator key; idempotent, dials
        nobody. A refusal is decided before anything is touched;
        work that really began keeps every finished work and its
        interruption marker, so it can be admitted and continued
        instead of pretending a first run. ``progress`` is told
        the real count as it happens (see ``seed_starter``).
        """
        with self._add_lock:
            report = seed_starter(self.node, self._curator_identity(),
                                  respect_declined=True,
                                  progress=progress)
        self.network.note_local_change()
        return report

    def stocking_page(self, action: str) -> bytes:
        """An honest page at once, when stocking would be slow.

        Stocking a fresh shelf decodes, signs and saves every
        bundled classic -- seconds of real work -- and the click
        used to answer nothing until it was done, so the very
        first screen a new reader met simply sat there. The
        preparation page's pattern cannot be copied as it stands,
        though: opening a book changes nothing, while stocking
        signs with this shelf's key, which is why its button is a
        token-guarded POST. So the consent that POST already proved
        is kept here, on this machine, as one step under a strong
        random name nothing else can guess; this page says in plain
        words what is happening and moves on to that step by meta
        refresh (no script runs here), with a plain link if the
        refresh does not happen. The step is claimed exactly once,
        before any work, and expires -- another website, which can
        neither read our pages nor guess the name, still cannot
        stock someone else's shelf, and a name used, expired or
        invented stocks nothing. No percentage and no exact time
        are promised: this page does not know either. Claiming the
        step no longer blocks on the whole stocking -- it starts
        the work in the background and answers a state page with
        the real count (``stocking_status``), because a still
        screen for a minute is indistinguishable from a stuck one,
        and closing the program was the gesture it invited.
        """
        now = time.monotonic()
        with self._stocking_lock:
            self._stocking_steps = {
                name: step for name, step
                in self._stocking_steps.items() if step[1] > now}
            while len(self._stocking_steps) >= MAX_STOCKING_STEPS:
                oldest = min(self._stocking_steps,
                             key=lambda n: self._stocking_steps[n][1])
                del self._stocking_steps[oldest]
            name = secrets.token_urlsafe(32)
            while name in self._stocking_steps:
                name = secrets.token_urlsafe(32)
            self._stocking_steps[name] = (
                action, now + STOCKING_STEP_SECONDS)
        step = f"/stocking/{name}"
        if action == "showcase":
            doing = self._t(
                "LIV is putting this book on your shelf. The first "
                "time, the starter works come with it; on a slow "
                "computer that can take a minute or more -- you "
                "do not need to do anything: this page moves on "
                "by itself and takes you to the book as soon as "
                "it is ready.")
        else:
            doing = self._t(
                "LIV is putting the starter works on your shelf. "
                "The first time can take a minute or more on a "
                "slow computer -- you do not need to do anything: "
                "this page moves on by itself and takes you to "
                "your shelf as soon as they are there.")
        body = (
            self._t("<h1>Putting works on your shelf</h1>")
            + '<p class="reading-strip">' + doing + "</p>"
            + self._t(
                "<p class=\"meta\">Nothing is downloaded: these "
                "works already come with LIV, and they are being "
                "checked and kept on this computer. Every other "
                "work you removed stays removed.</p>"
                if action == "showcase" else
                "<p class=\"meta\">Nothing is downloaded: these "
                "works already come with LIV, and they are being "
                "checked and kept on this computer. Anything you "
                "removed stays removed.</p>")
            + f'<p><a class="work-action" href="{_esc(step)}">'
            + self._t("Continue now") + "</a></p>")
        return self._render(
            self._t("Putting works on your shelf"), body,
            refresh_url=step)

    def claim_stocking_step(self, name: str) -> str | None:
        """The consented step under this name, exactly once.

        Claimed before any work runs, so the same name can never
        stock twice -- not from a second click, a replay, or two
        requests at the same moment. A name invented, expired, or
        already used all answer the same nothing, so probing
        learns nothing either.
        """
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,64}", name or ""):
            return None
        with self._stocking_lock:
            step = self._stocking_steps.pop(name, None)
        if step is None or step[1] <= time.monotonic():
            return None
        return step[0]

    def run_stocking(self, action: str, progress=None) -> tuple:
        """Do one consented stocking; where it lands, as a result.

        ``("redirect", url)`` to the book, or to the shelf with its
        notice including how many removals were respected, and
        ``("error", plain words)`` for a refusal or a disk that
        said no -- the same endings whether the work ran in the
        background behind a state page or at once because
        everything already looked here.
        """
        if action == "showcase":
            try:
                work_id = self.showcase_read_work_id(progress=progress)
            except ValueError as error:
                return "error", self._friendly(error)
            except OSError:
                return "error", self._disk_refusal()
            return "redirect", f"/read/{quote(work_id)}"
        try:
            report = self.seed_starter_works(progress=progress)
        except ValueError as error:
            return "error", self._friendly(error)
        except OSError:
            return "error", self._disk_refusal()
        skipped = int(report.get("skipped_removed", 0))
        return "redirect", ("/shelf?starter=1"
                            + (f"&kept-removed={skipped}"
                               if skipped > 0 else ""))

    def _prune_stocking_jobs(self, now: float) -> None:
        """Drop landings nobody came back for; caller holds the lock.
        A running stocking is never pruned, however slow the disk."""
        self._stocking_jobs = {
            name: job for name, job in self._stocking_jobs.items()
            if job["result"] is None
            or job["finished"] + STOCKING_RESULT_SECONDS > now}

    def stocking_status(self, name: str,
                        automatic: bool = True) -> tuple | None:
        """The consented step's state: start it, watch it, land it.

        The first claim starts the work in the background -- the
        step was claimed exactly once, before any work, under the
        name only the token-guarded answer carried -- and every
        answer until it finishes is the state page with the real
        count, so closing the tab, using the rest of LIV, or coming
        back changes nothing about the work. The finished landing
        is claimed exactly once too; an invented, expired, or
        already-landed name is the same nothing as before.
        """
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,64}", name or ""):
            return None
        now = time.monotonic()
        with self._stocking_lock:
            self._prune_stocking_jobs(now)
            job = self._stocking_jobs.get(name)
            starting = None
            if job is None:
                step = self._stocking_steps.pop(name, None)
                if step is None or step[1] <= now:
                    return None
                job = {"action": step[0], "started": now, "done": 0,
                       "total": 0, "current": "", "result": None,
                       "finished": 0.0}
                self._stocking_jobs[name] = job
                starting = job
            elif job["result"] is not None:
                del self._stocking_jobs[name]
                return job["result"]
        if starting is not None:
            threading.Thread(
                target=self._stocking_worker, args=(starting,),
                daemon=True, name="liv-stocking").start()
        return "page", self._stocking_state_page(
            name, job, automatic=automatic)

    def _stocking_worker(self, job: dict) -> None:
        def progress(done: int, total: int, current: str) -> None:
            with self._stocking_lock:
                job.update(done=done, total=total, current=current)

        try:
            result = self.run_stocking(job["action"], progress=progress)
        except Exception as error:  # a bug: a plain answer, never stuck
            print(f"stocking failed: {type(error).__name__}: {error}",
                  file=sys.stderr)
            result = ("internal", None)
        with self._stocking_lock:
            job["result"] = result
            job["finished"] = time.monotonic()

    def _stocking_count(self, done: int, total: int) -> str:
        return self._tf(
            "{0} of {1} [[1:work ready|works ready]].",
            self._num(done), self._num(total))

    def _stocking_state_page(self, name: str, job: dict,
                             automatic: bool = True) -> bytes:
        """The stocking as it really stands, updating itself.

        The count of works ready out of the planned total and the
        work being done now -- the numbers ``seed_starter`` itself
        reports, never a percent, never an estimate -- a bar
        proportional to that count, the elapsed time, and plain
        permission to live meanwhile: the rest of LIV answers
        during this (the server always could; no page said so),
        and the shelf carries the way back here.
        """
        with self._stocking_lock:
            done, total, current = (job["done"], job["total"],
                                    job["current"])
            started = job["started"]
        step = f"/stocking/{name}"
        # This run's clock, from its first page: hiding it for the
        # first seconds read as no elapsed time at all, and a
        # resumed stocking must not seem to time the attempt that
        # was interrupted (hidden clients, 2026-12-18).
        elapsed = self._tf(
            "This time, it started {0} [[0:second|seconds]] ago.",
            self._num(int(time.monotonic() - started)))
        if total:
            now = (self._tf("Now: {0}.", _esc(current)) if current
                   else self._t("Finishing the list of starter works."))
            state = (
                '<p class="reading-strip" id="estado" '
                'tabindex="-1" autofocus><strong>'
                + self._stocking_count(done, total)
                + "</strong> " + now + "</p>"
                + f'<p><progress value="{done}" max="{total}">'
                + self._stocking_count(done, total)
                + "</progress></p>"
                + '<p class="meta">'
                + self._t(
                    "No estimate is promised: the count is the real "
                    "work already done.")
                + " " + elapsed
                + "</p>"
                + "<p>" + self._t(
                    "Each work is kept as soon as it is ready, so "
                    "closing LIV now loses none of the works already "
                    "ready; if any are still missing when you reopen, "
                    "LIV says so and offers to continue from where "
                    "it stopped.") + "</p>")
        else:
            state = (
                '<p class="reading-strip" id="estado" '
                'tabindex="-1" autofocus>'
                + self._t(
                    "Starting -- checking what is already on your "
                    "shelf.")
                + "</p>"
                + '<p class="meta">' + elapsed + "</p>")
        # No script runs here, so a fresh count can only be a
        # whole new document -- and a document that replaces
        # itself every two seconds starts a screen reader over
        # and steals keyboard focus each time (hidden clients,
        # 2026-12-18). The honest no-script answer is all three:
        # a reload slow enough to read and act between, updating
        # by hand as the prominent way, and a version of this
        # page that never reloads by itself. ``aria-live`` is
        # deliberately absent: nothing here changes in place, so
        # claiming a live region would be a lie; the native
        # ``<progress>`` and the count in words are what assistive
        # technology really gets -- plus, since the next hidden
        # round, the one honest thing a reload can still do: the
        # count itself takes the focus (plain HTML autofocus, no
        # script), so each arrival lands keyboard and screen
        # reader on the new count instead of at the top of the
        # masthead, and the stop link is a few Tabs away, not a
        # hunt against the clock. Wherever the reader had tabbed
        # to is still lost, and the page says so. The work, the
        # count, and the landing are the same in both versions -- updating a
        # finished stocking by hand claims the same ending the
        # reload would have.
        manual = step + "?manual=1"
        if automatic:
            said = self._tf(
                "This page reloads itself every {0} seconds -- "
                "the whole page, so a screen reader starts over: "
                "the focus lands on the count each time, but "
                "wherever you had tabbed to is lost, and the count "
                "can be that old. If that gets in your way, stop the "
                "automatic updating and update when you want; the "
                "work continues either way. You can use the rest "
                "of LIV while this runs -- your shelf shows the "
                "way back to this page.",
                self._num(STOCKING_REFRESH_SECONDS))
            controls = (
                f'<p><a class="work-action" href="{step}">'
                + self._t("Update now") + "</a> "
                + f'<a href="{manual}">'
                + self._t("Stop updating by itself")
                + "</a></p>")
        else:
            said = self._t(
                "This page will not reload by itself: update when "
                "you want to see the count, and when the work is "
                "done, updating takes you on to your shelf or "
                "your book. The work continues here meanwhile, "
                "and you can use the rest of LIV -- your shelf "
                "shows the way back to this page.")
            controls = (
                f'<p><a class="work-action" href="{manual}">'
                + self._t("Update now") + "</a> "
                + f'<a href="{step}">'
                + self._t("Go back to updating by itself")
                + "</a></p>")
        body = (
            self._t("<h1>Putting works on your shelf</h1>")
            + state + controls
            + "<p>" + said + "</p>"
            + '<p><a href="/shelf">'
            + self._t("Back to your shelf") + "</a></p>")
        return self._render(
            self._t("Putting works on your shelf"), body,
            refresh_url=step if automatic else "",
            refresh_seconds=STOCKING_REFRESH_SECONDS)

    def _running_stocking(self) -> tuple[str, dict] | None:
        with self._stocking_lock:
            self._prune_stocking_jobs(time.monotonic())
            for name, job in self._stocking_jobs.items():
                if job["result"] is None:
                    return name, dict(job)
        return None

    def _stocking_strip(self) -> str:
        """A stocking running, or one that was interrupted, said
        where a person actually lands -- the showcase LIV opens
        on, and the shelf. Running carries the real count and the
        way back to the state page; interrupted admits the real
        held count and offers to continue, never a pretend first
        run over work already kept. Nothing, when neither is true.
        """
        running = self._running_stocking()
        if running is not None:
            name, job = running
            if job["total"]:
                said = self._tf(
                    "The starter works are being put on your shelf: "
                    "{0} of {1} [[1:work ready|works ready]].",
                    self._num(job["done"]), self._num(job["total"]))
            else:
                said = self._t(
                    "The starter works are being put on your shelf.")
            return (
                '<p class="reading-strip">' + said + " "
                + f'<a href="/stocking/{name}">'
                + self._t("See how it is going") + "</a></p>")
        interrupted = interrupted_stocking(self.node)
        if interrupted is None:
            return ""
        held, planned = interrupted
        return (
            '<div class="reading-strip"><p><strong>'
            + self._t(
                "Putting the starter works here was interrupted.")
            + "</strong> "
            + self._tf(
                "{0} of {1} [[1:work|works]] [[0:is|are]] already "
                "on your shelf, kept and readable. The work that was "
                "being put here when it stopped may be incomplete; "
                "continuing completes it, and nothing needs to "
                "start over.",
                self._num(held), self._num(planned))
            + "</p>"
            + self._starter_form(continuing=True)
            + "</div>")

    def stocking_step_gone_page(self) -> bytes:
        """A stocking step that no longer counts, in plain words."""
        body = (
            self._t("<h1>This step no longer counts</h1>")
            + self._t(
                "<p>It was already used, or it expired, so "
                "nothing was done now. Look at your shelf: if the "
                "works are not there yet, use the button again.</p>")
            + '<p><a href="/shelf">'
            + self._t("Back to your shelf") + "</a></p>")
        return self._render(self._t("This step no longer counts"),
                            body)

    def _search_form_if_works(self) -> str:
        """The search box only when there is something to search.

        A virgin shelf used to offer a search and six filters
        over zero works (hidden clients, 2026-12-18) -- controls
        that can only answer nothing, above the books a new
        reader came for. With no catalog record at all the guide
        on the page is the way in, and the box returns by itself
        with the first record, removed works included: search
        rightly still finds those. Asking for the search page by
        address still shows its form; only the showcase and the
        shelf stop offering a search over zero.
        """
        if not self.node.records:
            return ""
        return _search_form(language=self.display.language,
                            node=self.node)

    def _first_run_guide(self, help_link: bool = True) -> str:
        """What an empty shelf shows instead of a dead end.

        No terminal, ever: the starter works are one button, a
        book file is the Add-a-book page, writing is the Write
        page. The equivalent terminal commands live on the help
        page's operator section, off the common path, for whoever
        runs a shelf that way. The reason there is no built-in
        catalogue to browse stays stated plainly: no central
        server holds one.
        """
        shelf_empty = not self.node.records and not self.node.manifests
        if shelf_empty:
            intro = self._t(
                "<p>This shelf is empty, and that is expected on a "
                "first run: CypherLibrary (LIV) has no central "
                "catalogue and no account to sign into, so nothing "
                "arrives until you bring works in one of these ways.</p>")
        else:
            intro = self._t(
                "<p>Works arrive on this shelf only when you bring "
                "them in: CypherLibrary (LIV) has no central "
                "catalogue and no account to sign into, so nothing "
                "is added until you use one of these ways.</p>")
        # The first screen is a library, not a contract (hidden
        # clients, 2026-12-18): one sentence and the button first,
        # the honest detail folded after it, the other doors
        # next, and the network last and named as it is today --
        # optional, off, and still no living network of
        # volunteers, never "step 2" of getting started, as if a
        # crowd were waiting. Every truth the old order stated is
        # still on the page: no central catalogue, no account,
        # what ships with LIV, rights per work, whose key signs
        # (in the form itself), catalog only versus on your
        # shelf, and nothing behind your back.
        return (
            "<div class=\"empty-shelf\">"
            + self._t("<h2>Getting your first works</h2>")
            + self._t(
                "<p><strong>Complete public-domain classics in "
                "Portuguese already come with LIV</strong> — one "
                "click puts the starter works on your shelf, "
                "ready to read offline, with nothing accessed on "
                "the network. It is optional, and works you do "
                "not want can be removed.</p>")
            + self._starter_form()
            + "<details><summary>"
            + self._t("What comes with LIV, and why nothing "
                      "arrives by itself")
            + "</summary>"
            + intro
            + self._t(
                "<p><strong>Start with the starter works that come "
                "with the LIV</strong> — complete public-domain "
                "classics in Portuguese, such as Machado de Assis, "
                "Eça de Queirós, and José de Alencar, plus a few "
                "short texts written for CypherLibrary and "
                "dedicated to the public domain (CC0). Each work "
                "states its rights and where its copy came from. "
                "Nothing is accessed on the network; one click "
                "and they are here, ready to read offline. It is a "
                "starter shelf: it grows with the books you bring "
                "and the shelves you connect to.</p>")
            + "</details>"
            + self._t(
                "<p><strong>Or bring your own — a work of yours, or "
                "one in the public domain:</strong> <a "
                "href=\"/add\">Add a book</a> you already have (EPUB, "
                "PDF, TXT, or MD) — your own book or article, or "
                "someone else's work in the public domain — pick the "
                "file, say what it is, done — or <a "
                "href=\"/write\">write your own text</a> and publish it "
                "onto your shelf like any book, signed and ready to "
                "replicate.</p><p>Works marked <em>catalog only</em> "
                "are known to this shelf but their bytes are not here "
                "yet; works marked <em>on your shelf</em> read "
                "offline, with no network at all.")
            + (self._t(" More detail on the <a href=\"/help\">help page</a>.")
               if help_link else "")
            + "</p>"
            + self._t(
                "<p><strong>The network is optional, and today "
                "there is still no living network of volunteers."
                "</strong> It stays off until you switch it on, "
                "and you can switch it off again; connecting now "
                "may find nobody, and no book "
                "here depends on it. If shelves do meet one day, "
                "works other people put on theirs can appear in "
                "your catalog to download, while your shelf "
                "helps keep works alive. The <a "
                "href=\"/network\">network page</a> explains it "
                "before any switch; nothing happens behind your "
                "back.</p>")
            + "</div>"
        )

    def _no_books_yet(self) -> str:
        """The books tab with no books: onboarding only when true.

        A person who only writes -- articles published, drafts in
        progress, no classics -- used to be greeted with the
        whole empty-shelf guide, as if they had
        never started. What is already here is named and linked
        instead, and the starter classics stay a short invitation.
        The full guide remains for a shelf that really has nothing.
        """
        counts = {kind: 0 for kind in ARTICLE_KINDS}
        seen = set()
        for record in self.node.records.values():
            if record.work_id in seen \
                    or record.work_id in self.node.declined:
                continue
            seen.add(record.work_id)
            kind = getattr(record, "kind", "") or ""
            if kind in counts and not declared_non_book_kind(
                    record.format):
                counts[kind] += 1
        drafts = len(self.drafts.all())
        if not any(counts.values()) and not drafts:
            # A stocking running or interrupted is already said,
            # with its count and its button, above this: the
            # first-run guide under it would pretend a first run
            # over work already done.
            if self._running_stocking() is not None \
                    or interrupted_stocking(self.node) is not None:
                return ""
            return self._first_run_guide()
        here = "".join(
            f'<li><a href="/shelf?kind={kind}">'
            f'{_esc(_kind_label(kind, self.display.language))}</a>'
            f': {self._num(count)}</li>'
            for kind, count in counts.items() if count)
        if drafts:
            here += (
                '<li><a href="/write">'
                + self._tf(
                    "{0} [[0:draft|drafts]] kept on this machine",
                    self._num(drafts))
                + "</a></li>")
        return (
            "<div class=\"empty-shelf\">"
            + self._t(
                "<h2>No books yet — but this shelf is not "
                "empty</h2>")
            + self._t("<p>What is already here:</p>")
            + f"<ul>{here}</ul>"
            + self._t(
                "<p>If you want books too, the starter classics "
                "that come with LIV are one click away — complete "
                "public-domain works in Portuguese, ready to read "
                "offline. Nothing is accessed on the network, "
                "and your writing stays exactly as it is.</p>")
            + self._starter_form()
            + "</div>")

    def _operator_guide(self) -> str:
        """Terminal equivalents, help page only, off the common path.

        Nobody needs these to use the LIV — the button and pages
        above do the same work — but whoever operates a shelf
        from a terminal (syncing, importing, bulk adds) finds the
        exact commands here, carrying this shelf's ``--data``
        folder so they stock the shelf being looked at.
        """
        data_note = (
            self._t("The examples already carry this shelf's "
            "<code>--data</code> folder, so they stock the shelf you "
            "are looking at. ")
            if self.data_dir else
            self._t("Run them with the same <code>--data</code> folder this "
            "reader was started with. ")
        )
        return (
            self._t(
                "<h2>For whoever runs a shelf from a terminal</h2>"
                "<p>Nothing in this section is needed to use the "
                "LIV; it is here for operators. Run the commands "
                "in a terminal. ")
            + data_note
            + self._t(
                "If you run the single-file app, replace "
                "<code>cypherlibrary</code> with "
                "<code>python3 cypherlibrary.pyz</code>.</p><ul>"
                "<li>Starter works (the button above does this):<br>")
            + self._command("commons seed")
            + self._t(
                "</li><li>Add a book file:<br>")
            + self._command("add --use-epub-metadata book.epub")
            + self._t(
                "<br>For a PDF use <code>--use-pdf-metadata</code>; "
                "for a whole folder, ")
            + self._command("add-many folder")
            + self._t(
                " shows a plan first and signs nothing until you "
                "add <code>--apply</code>.</li>"
                "<li>Sync from another shelf whose address someone "
                "gave you:<br>")
            + self._command("sync https://shelf.example")
            + self._t(
                "<br>The reader's network page does this by "
                "itself once switched on; the command remains "
                "for operators. With the network off, opening "
                "this reader contacts no one.</li>"
                "<li>Import a file someone handed you — a catalog "
                "bundle or a starter-commons package:<br>")
            + self._command("import-catalog bundle.json")
            + self._t(" or ")
            + self._command("commons adopt commons.json")
            + self._t(
                "<br>Importing dials nobody; a later sync fetches "
                "the works themselves.</li></ul>")
        )

    # -- network ------------------------------------------------------
    def _datetime(self, timestamp: int) -> str:
        if not timestamp:
            return self._t("never")
        import datetime as _dt
        moment = _dt.datetime.fromtimestamp(timestamp)
        if self.lang == "pt-BR":
            return moment.strftime("%d/%m/%Y às %H:%M")
        return moment.strftime("%Y-%m-%d %H:%M")

    def _published_audience_html(self) -> str:
        """Who can see what this shelf published, as it stands now.

        "Publish" must not promise an audience that does not exist
        (hidden clients, 2026-12-18): the network is off by
        default and there is still no living volunteer network,
        yet an own article's record described everyone who syncs
        seeing it, in the present tense. The comment box already
        said it honestly -- with the network off it stays only
        here -- so the record, the Write form, and My articles
        now say the same, from this shelf's real state: off,
        switched on but not connected, or on with no readers
        promised. The future stays conditional, and a copy that
        travelled being signed and unrecallable is said in every
        state.
        """
        if self.network.running:
            return self._t(
                "<p class=\"meta\"><strong>The network is on on "
                "this shelf.</strong> Shelves that sync with you "
                "may see what you published and copy the text "
                "while a copy is online — but that promises no "
                "readers: there is still no living network of "
                "volunteers, and nobody may turn up. Once a copy "
                "has travelled it is signed, with no deleting it "
                "or calling it back. "
                "<a href=\"/network\">Network page</a></p>")
        if self.network.settings.enabled:
            return self._t(
                "<p class=\"meta\"><strong>The network is "
                "switched on, but not connected right now."
                "</strong> Nothing leaves here at this moment: "
                "what you publish now stays only on this shelf, "
                "and today only you see it. There is still no "
                "living network of volunteers with readers "
                "waiting. If it connects, shelves that sync with "
                "you may see what you published and copy the "
                "text; once a copy has travelled it is signed, "
                "with no deleting it or calling it back. Copies "
                "that already travelled earlier stay where they "
                "are. <a href=\"/network\">Network page</a></p>")
        return self._t(
            "<p class=\"meta\"><strong>The network is off on "
            "this shelf.</strong> Nothing leaves here now: what "
            "you publish with it off stays only on this shelf, "
            "and today only you see it. There is still no living "
            "network of volunteers with readers waiting. If you "
            "connect one day, shelves that sync with you may see "
            "what you published and copy the text; once a copy "
            "has travelled it is signed, with no deleting it or "
            "calling it back. Copies that already travelled "
            "earlier stay where they are. "
            "<a href=\"/network\">Network page</a></p>")

    def _network_strip(self) -> str:
        status = self.network.status()
        if status["running"]:
            syncing = (self._t(" Syncing now…")
                       if status["syncing"] else "")
            if not status["peers_known"]:
                syncing += self._t(
                    " Nobody found yet — expected while the "
                    "network is starting.")
            # Disconnect right here, not only on the network page:
            # switching off must be one click from where the reader
            # sees the shelf is connected. Same token-guarded form.
            return (
                "<div class=\"net-strip\"><p>"
                + self._tf(
                    "Connected to the network · {0} peer [[0:shelf|shelves]] "
                    "known · last sync {1} · {2} new [[2:work|works]] from "
                    "the network on the last sync.",
                    self._num(status["peers_known"]),
                    self._datetime(status["last_sync_at"]),
                    self._num(status["last_new_works"]))
                + syncing
                + " <a href=\"/network\">"
                + self._t("Network page") + "</a></p>"
                + self._network_form(
                    "disconnect", "Disconnect from the network")
                + "</div>")
        if status["enabled"]:
            return (
                "<div class=\"net-strip\"><p>"
                + self._t(
                    "The network is switched on but not connected "
                    "right now.")
                + " <a href=\"/network\">"
                + self._t("Network page") + "</a></p>"
                + self._network_form(
                    "disconnect", "Switch the network off")
                + "</div>")
        return (
            "<p class=\"net-strip\">"
            + self._t(
                "Network off — this shelf is local only, and "
                "nothing leaves this machine.")
            + " <a href=\"/network\">"
            + self._t("Connect to the network") + "</a></p>")

    def _network_form(self, action: str, label: str,
                      extra: str = "") -> str:
        return (
            f"<form action=\"/network/{action}\" method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">{extra}"
            f"<button type=\"submit\""
            f"{' class=\"primary\"' if action in ('connect', 'disconnect', 'sync') else ''}"
            f">{self._t(label)}</button></form>")

    def network_page(self, error: str = "",
                     notice: str = "") -> bytes:
        status = self.network.status()
        parts = [self._t("<h1>Network</h1>")]
        if notice:
            parts.append(
                f"<p><strong>{_esc(self._t(notice))}</strong></p>")
        if error:
            parts.append(
                self._form_error(_esc(self._t(error))))
        # The explanation comes before the switch, always.
        parts.append(self._t(
            "<p>Connecting joins this shelf to the other LIV "
            "shelves: works other people put on their shelves "
            "appear in your catalog for you to download, and your "
            "shelf helps keep works alive. It is <strong>off "
            "until you switch it on</strong>, and switching it "
            "off stops everything.</p>"
            "<ul>"
            "<li>Your shelf becomes visible to other nodes, and "
            "your IP address is visible to the peers you talk to "
            "and to the meeting points that introduce you.</li>"
            "<li>The catalog synchronizes by itself, again and "
            "again while the LIV is open: each round talks to "
            "several shelves, and what one shelf learned from "
            "another travels onward, so the catalog keeps "
            "updating with no central server.</li>"
            "<li>Your shelf serves its catalog and the works it "
            "holds to whoever asks, within limits that protect "
            "your connection and your disk.</li>"
            "<li>Heavy content does not flood in: works download "
            "when you click to read or download them, or when "
            "they come from curators you follow. Everything "
            "downloaded is checked against its fingerprint.</li>"
            "<li>No account and no personal data: your shelf "
            "uses a pseudonym generated on this machine. Your "
            "reading progress and display choices never leave "
            "it.</li>"
            "<li>Shelf traffic travels as plain HTTP: peers and "
            "the path between you can see the catalog and the "
            "works being served. Signatures and fingerprints "
            "stop anyone from forging them, not from seeing "
            "them. Your system may also ask whether to allow "
            "the LIV through its firewall — allowing it is "
            "what lets other shelves reach yours.</li>"
            "</ul>"))
        # The rest of the decision, on the page where it is made:
        # the site catalog checked each round (it used to be
        # declared only on the channel page), no living network
        # yet, staying on across opens, and non-books never
        # downloading by themselves.
        parts.append(self._t(
            "<p>With the network on, the signed catalog published with "
            "the LIV site is also checked once per sync round, so your "
            "IP address also reaches the site's host each round. New "
            "books found there are only listed on the channel page; "
            "downloading one stays your click, unless you switched on "
            "automatic download there.</p>"))
        parts.append(self._t(
            "<p><strong>There is no living network of volunteers "
            "yet.</strong> The software knows how to find other "
            "shelves, but few people may be running one, so you may "
            "find nobody at first. That is expected while the network "
            "is starting, not a sign that something broke — you may be "
            "one of the first shelves. Inviting someone, or adding a "
            "shelf address by hand below, is how it starts.</p>"))
        parts.append(self._t(
            "<p>Once you switch it on, it stays on the next times you "
            "open the LIV, until you switch it off here. And one thing "
            "never downloads by itself: a file declared in a format "
            "that is not a known book format — a program, say. Its "
            "catalog record may arrive, but its bytes only come after "
            "you confirm on its page, even if it comes from a curator "
            "you follow.</p>"))
        if status["running"]:
            parts.append(
                "<p><strong>"
                + self._t("Connected to the network.")
                + "</strong> "
                + self._tf(
                    "{0} peer [[0:shelf|shelves]] known; the last round "
                    "reached {1} of {2} tried; last sync {3}; "
                    "{4} new [[4:work|works]] arrived on the last sync "
                    "({5} since you connected).",
                    self._num(status["peers_known"]),
                    self._num(status["peers_reached_last"]),
                    self._num(status["peers_tried_last"]),
                    self._datetime(status["last_sync_at"]),
                    self._num(status["last_new_works"]),
                    self._num(status["total_new_works"]))
                + (self._t(" Syncing now…")
                   if status["syncing"] else "")
                + "</p>")
            if not status["peers_known"]:
                parts.append(self._t(
                    "<p><strong>Nobody found yet.</strong> That is expected "
                    "while there is no living network of volunteers: this shelf "
                    "is on and looking, and it will keep looking each round. "
                    "Invite someone or add a shelf address by hand below to "
                    "meet a first shelf.</p>"))
            addresses = status["addresses"]
            shown = []
            if addresses.get("public"):
                shown.append(
                    self._t("on the internet: ")
                    + f"<code>{_esc(addresses['public'])}</code>")
            if addresses.get("lan"):
                shown.append(
                    self._t("on your local network: ")
                    + f"<code>{_esc(addresses['lan'])}</code>")
            shown.append(
                self._t("on this machine only (not an address "
                    "to hand to someone): ")
                + f"<code>{_esc(addresses['local'])}</code>")
            parts.append(
                "<p>" + self._t(
                    "Your shelf's address, to hand to someone: ")
                + " · ".join(shown) + "</p>")
            if status["mapping_note"]:
                parts.append(
                    "<p class=\"meta\">"
                    + _esc(self._t(status["mapping_note"]))
                    + "</p>")
            parts.append(self._network_form(
                "sync", "Sync now"))
            parts.append(self._network_form(
                "disconnect", "Disconnect from the network"))
        elif status["enabled"]:
            parts.append(
                "<p><strong>" + self._t(
                    "Switched on, but not connected right now.")
                + "</strong>"
                + ((" " + _esc(self._t(status["last_error"])))
                   if status["last_error"] else "")
                + "</p>")
            parts.append(self._network_form(
                "connect", "Try connecting again"))
            parts.append(self._network_form(
                "disconnect", "Switch the network off"))
        else:
            parts.append(
                "<p><strong>" + self._t("Network off.")
                + "</strong> " + self._t(
                    "This shelf is local only; nothing is "
                    "announced, served, or synchronized.")
                + "</p>")
            parts.append(self._network_form(
                "connect", "Connect to the network"))
        # Manual paths: a peer address, a meeting point, an invite.
        parts.append(self._t(
            "<h2>Find shelves by hand</h2>"
            "<p>Shelves also find each other by themselves, "
            "through public meeting points that anyone can "
            "replace and through introductions from shelves "
            "already known. If you know a shelf's address — "
            "someone handed it to you — add it here and it is "
            "used on every round. A meeting point is a shelf "
            "address, or the address of a signed directory file "
            "(ending in <code>.json</code>) listing shelves.</p>"))
        for kind, label, values in (
                ("peer", "Peer shelf address",
                 status["manual_peers"]),
                ("meeting", "Meeting point address",
                 status["meeting_points"])):
            items = "".join(
                "<li><code>" + _esc(value) + "</code> "
                + self._network_form(
                    f"remove-{kind}", "Remove",
                    f"<input type=\"hidden\" name=\"address\" "
                    f"value=\"{_esc(value)}\">")
                + "</li>"
                for value in values)
            if items:
                parts.append(f"<ul>{items}</ul>")
            parts.append(
                f"<form action=\"/network/add-{kind}\" "
                "method=\"post\">"
                f"<input type=\"hidden\" name=\"token\" "
                f"value=\"{self.form_token}\">"
                f"<label>{self._t(label)} "
                "<input type=\"text\" name=\"address\" size=\"40\" "
                "placeholder=\"http://192.168.0.10:8788\"></label> "
                f"<button type=\"submit\">{self._t('Add')}</button>"
                "</form>")
        parts.append(self._t(
            "<h2>Invite file</h2>"
            "<p>An invite is a small signed file naming your "
            "shelf and the shelves it knows. Hand it to someone "
            "(message, e-mail, pendrive): they import it here "
            "and their shelf can find yours. It carries your "
            "shelf's addresses, including its local-network "
            "address when it has one, so hand it to people you "
            "choose. Importing an invite learns addresses only; "
            "it downloads nothing by itself.</p>"))
        parts.append(
            "<p><a href=\"/network/invite\">"
            + self._t("Download an invite for my shelf")
            + "</a></p>")
        if not status["running"]:
            # Inviting someone must not require switching the
            # network on first -- but an invite made while off is
            # worth less, and the page says exactly how much.
            parts.append(self._t(
                "<p class=\"meta\">You can download the invite now, "
                "with the network off: it dials nobody and serves "
                "nothing. It only finds your shelf after you switch "
                "the network on, it carries your local-network "
                "address when you have one — not an internet "
                "address, which is only known while the network "
                "runs — and like every invite it stops counting "
                "after a day, or sooner if your address or shelf "
                "port changes. For someone far away, connect "
                "first and download a fresh invite then.</p>"))
        parts.append(
            "<form action=\"/network/import\" method=\"post\" "
            "enctype=\"multipart/form-data\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            "<label>" + self._t("Invite file")
            + " <input type=\"file\" name=\"invite\"></label> "
            f"<button type=\"submit\">"
            f"{self._t('Import invite')}</button></form>")
        # Options and limits.
        cap_gb = status["download_cap_bytes"] / 1024**3
        parts.append(self._t("<h2>Options and limits</h2>"))
        # A size a person reads ("0 bytes", "1,9 MB"), never an
        # English decimal of a unit nobody says out loud; a cap
        # of 0 is no cumulative limit, not a limit of nothing.
        parts.append(
            "<p class=\"meta\">"
            + (self._tf(
                "Downloaded from the network so far: {0}, of a "
                "{1} limit. Each round also has its own limits "
                "— how many new curators, catalog items, and bytes "
                "one round may bring — so spam cannot flood your "
                "catalog or your disk.",
                display_size(self.lang, status["downloaded_bytes"]),
                # The field below counts whole GB; a smaller cap
                # set some other way is named by its real size,
                # never rounded down to a limit of nothing.
                f"{self._num(round(cap_gb))} GB"
                if status["download_cap_bytes"] >= 1024**3
                else display_size(
                    self.lang, status["download_cap_bytes"]))
               if status["download_cap_bytes"] else self._tf(
                "Downloaded from the network so far: {0}, with no "
                "cumulative limit. Each round still has its own "
                "limits — how many new curators, catalog items, "
                "and bytes one round may bring — so spam cannot "
                "flood your catalog or your disk.",
                display_size(self.lang,
                             status["downloaded_bytes"])))
            + "</p>")
        parts.append(
            "<form action=\"/network/options\" method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            "<label><input type=\"checkbox\" name=\"allow_lan\" "
            f"value=\"1\"{' checked' if status['allow_lan'] else ''}> "
            + self._t(
                "Allow addresses on my local network learned "
                "from invites and other shelves (an address you "
                "type yourself above is always tried)")
            + "</label><br>"
            "<label><input type=\"checkbox\" "
            "name=\"try_port_mapping\" value=\"1\""
            f"{' checked' if status['try_port_mapping'] else ''}> "
            + self._t(
                "Ask my router to open the shelf port, so "
                "shelves on the internet can reach mine")
            + "</label><br>"
            "<label>" + self._t("Shelf port")
            + " <input type=\"number\" name=\"serve_port\" "
            f"min=\"1024\" max=\"65535\" "
            f"value=\"{status['serve_port']}\"></label> "
            "<label>" + self._t("Network download limit (GB; 0 means no "
                    "cumulative limit)")
            + " <input type=\"number\" name=\"download_cap_gb\" "
            f"min=\"0\" step=\"1\" value=\"{cap_gb:.0f}\"></label> "
            f"<button type=\"submit\">"
            f"{self._t('Save options')}</button></form>")
        parts.append(self._t(
            "<h2>How the mesh stays up to date</h2>"
            "<p>While shelves stay connected, the catalog "
            "converges: a work put on one shelf reaches the "
            "others round by round, even through shelves that "
            "only know it from their catalog, and even after "
            "the first shelf switches off. The content itself "
            "downloads from whoever is online holding it — so "
            "a work can be in your catalog, marked available "
            "on the network, while its download waits for a "
            "holder to come back. If your internet provider "
            "puts your home behind its own NAT, other shelves "
            "may not reach yours directly; yours still "
            "downloads from reachable shelves, and shelves on "
            "your local network still sync with it.</p>"))
        return self._render(self._t("Network"), "".join(parts))

    def network_action(self, action: str, fields: dict,
                       file_data: bytes | None = None) -> str:
        """Run one network-page action; returns a notice source
        string. Raises NetworkError/ValueError with the reason."""
        if action == "connect":
            self.network.set_enabled(True)
            return "Connected. The first sync is running."
        if action == "disconnect":
            try:
                self.network.set_enabled(False)
            except OSError as error:
                # Serving already stopped (off means off); only
                # remembering the preference failed.
                raise NetworkError(
                    "disconnected and no longer serving, but "
                    "the preference could not be saved; the "
                    "network may switch back on at the next "
                    "start — free some disk space and "
                    "disconnect again") from error
            return ("Disconnected. Your shelf is local only "
                    "again.")
        if action == "sync":
            # A round may already be running (connecting and
            # adding a peer both start one). Wait briefly for it
            # instead of queueing a second round behind it or
            # hanging the page on a blackhole peer.
            import time as _time
            deadline = _time.monotonic() + 30
            while self.network.syncing \
                    and _time.monotonic() < deadline:
                _time.sleep(0.2)
            if self.network.syncing:
                return ("A sync is already running; this page "
                        "shows the result when it finishes.")
            report = self.network.sync_now()
            return self._tf(
                "Sync done: reached {0} [[0:shelf|shelves]], {1} new "
                "[[1:work|works]] in the catalog.",
                self._num(report["peers_reached"]),
                self._num(report["new_works"]))
        if action == "add-peer":
            self.network.add_manual_peer(fields.get("address", ""))
            return "Peer address saved."
        if action == "remove-peer":
            self.network.remove_manual_peer(
                fields.get("address", ""))
            return "Peer address removed."
        if action == "add-meeting":
            self.network.add_meeting_point(
                fields.get("address", ""))
            return "Meeting point saved."
        if action == "remove-meeting":
            self.network.remove_meeting_point(
                fields.get("address", ""))
            return "Meeting point removed."
        if action == "import":
            if not file_data:
                raise NetworkError("choose an invite file first")
            report = self.network.import_invite(file_data)
            return self._tf(
                "Invite imported: {0} shelf [[0:address|addresses]] learned.",
                self._num(report["learned"]))
        if action == "options":
            try:
                serve_port = int(fields.get("serve_port", ""))
                cap_gb = float(fields.get("download_cap_gb", ""))
            except ValueError:
                raise NetworkError(
                    "the port and the download limit must be "
                    "numbers") from None
            self.network.update_options(
                allow_lan=fields.get("allow_lan") == "1",
                try_port_mapping=(
                    fields.get("try_port_mapping") == "1"),
                serve_port=serve_port,
                download_cap_gb=cap_gb)
            return "Options saved."
        raise NetworkError("unknown network action")

    @staticmethod
    def _help_section(anchors, fragment: str) -> str:
        """Give one manual section its stable anchor or anchors.

        The anchor lives here, never in a translated string: the
        i18n catalog keys on the exact English fragment, so an
        ``id`` written into the prose would break its Portuguese,
        and an anchor derived from the rendered heading would
        change with the language. Named beside the section it
        belongs to, the same anchor answers in Portuguese and in
        English, so a saved link to a section survives switching
        the reader's language. A fragment carrying two headings
        names both, in order. ``tabindex="-1"`` lets a keyboard or
        screen reader land on the heading itself, not only scroll
        to it. A named anchor with no heading left is a programming
        error in this page, said loudly instead of a contents link
        pointing nowhere.
        """
        if isinstance(anchors, str):
            anchors = (anchors,)
        for anchor in anchors:
            if "<h2>" not in fragment:
                raise ValueError(
                    f"help section {anchor!r} has no heading")
            fragment = fragment.replace(
                "<h2>",
                f'<h2 id="{anchor}" class="help-section" '
                'tabindex="-1">',
                1)
        return fragment

    def _help_with_contents(self, body: str) -> str:
        """The manual with a short clickable contents at the top.

        Hidden clients measured the help at well over two thousand
        words with no way in but scrolling: a manual is consulted,
        not read through. The contents is built from the headings
        actually rendered -- never a second hand-kept list -- so
        its words are the page's own language and it cannot drift
        from the sections below it; a section heading without an
        anchor is refused here rather than silently left out.
        Plain fragment links only: this reader runs no script, so
        the contents works by mouse, touch, and keyboard alike,
        and it carries no heading of its own, leaving the page's
        one H1 and its consecutive H2 sections exactly as they
        were. It stands after the opening paragraph and before
        the first section, and printing drops it with the other
        navigation.
        """
        if "<h2>" in body:
            raise ValueError(
                "a help section heading has no anchor; name it "
                "with _help_section so the contents can reach it")
        headings = re.findall(
            r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', body, re.S)
        if not headings:
            return body
        label = self._t("Contents")
        items = "".join(
            f'<li><a href="#{_esc(anchor)}">'
            + _esc(html.unescape(
                re.sub(r"<[^>]+>", "", text)).strip())
            + "</a></li>"
            for anchor, text in headings)
        contents = (
            f'<nav class="help-contents" aria-label="{_esc(label)}">'
            f"<p><strong>{_esc(label)}</strong></p>"
            f"<ul>{items}</ul></nav>")
        return body.replace("<h2 ", contents + "<h2 ", 1)

    def help_page(self) -> bytes:
        """The manual, in the order a reader needs it.

        Reading first -- finding, continuing, inside a long book,
        comments, collections, new books -- then bringing works
        in, writing, removing, the network, the folder and its
        safety copy, display, and what to do when something
        looks wrong; the terminal section is last, because
        nobody needs it to use the LIV. The page never points at
        a search that is not on it (the search is on the shelf
        page, linked) and never links to itself for more detail:
        this is the detail. A short clickable contents at the top
        reaches every section by its stable anchor, so the manual
        can be consulted instead of only scrolled.
        """
        body = (
            self._help_section("finding-and-reading", self._t(
                "<h1>Help</h1><p>CypherLibrary (LIV) is a library "
                "kept on volunteers' own shelves. There is no central "
                "server, no account, and no delete switch: a work "
                "survives while at least one shelf keeps a copy, and "
                "every copy is verified against the work's content "
                "hash before it is read.</p><h2>Finding and "
                "reading</h2><p>The search is on the <a "
                "href=\"/shelf\">shelf page</a>: it runs only over the "
                "catalog this shelf has already seen, on this machine "
                "— nothing you search for leaves it. Tick <em>inside "
                "held works</em> to search the words inside books "
                "held here. Under <em>Filters</em> there, the "
                "<em>Tag</em> field narrows the list by tags; tags "
                "are words a curator signed onto a catalog record, so "
                "the signature says who claimed them, not that LIV "
                "checked them. A work marked <em>on your shelf</em> "
                "opens in place (TXT, MD, EPUB, and PDF) and reads "
                "offline; a work marked <em>catalog only</em> is "
                "known by its signed catalog record, but its bytes "
                "are not on this shelf yet, so it cannot be opened "
                "until you download its copy from another shelf that "
                "holds it — the <a href=\"/network\">network page</a> "
                "is where you connect, and it stays off unless you "
                "switch it on. Printing a page prints the work itself "
                "in black on white, without the navigation or forms; "
                "open a folded section first if you want it on "
                "paper.</p>"))
            + self._help_section("continue-reading", self._t(
                "<h2>Continue reading</h2><p>Nothing here is tracked "
                "by itself: opening a book remembers nothing, and no "
                "scroll position is followed. <em>Continue "
                "reading</em> shows only what you saved by hand. In "
                "an EPUB with chapters, <em>Mark where you "
                "stopped</em> on the reading page lets you pick the "
                "chapter and save that place; or use the progress "
                "form on the work — set the status to "
                "<em>reading</em>, type a percent or a bookmark note, "
                "and save. What is marked <em>reading</em> then "
                "appears under Continue reading on the showcase and "
                "on your shelf. Status, percent, and bookmark notes "
                "are kept only on this machine and are never synced "
                "or shared. Type the percent the way you would write "
                "it — 42, 42,5, 42.5, or 42% all work. What is kept "
                "is the nearest whole percent, so 42,5 comes back "
                "shown as 43%: that is the rounding, not a mistake of "
                "yours.</p>"))
            + self._help_section("inside-a-long-book", self._t(
                "<h2>Inside a long book</h2>"
                "<p>An EPUB with chapters opens with a folded "
                "<em>Book index</em> at the top of the reading "
                "page: open it and every part and chapter is one "
                "click from where it begins, or type a chapter in "
                "<em>Go to a chapter</em> — 55, CXXIX, or part of "
                "the title. The index is built from the headings "
                "that edition itself carries, and some old "
                "editions mark only part of their chapters, so an "
                "index can be shorter than the book; nothing is "
                "invented to fill it. A PDF that carries an "
                "outline shows it as its contents, leading to "
                "the page.</p>")
                + self._t(
                    "<p>To find a sentence in the book you are "
                    "reading, use <em>Search in this book</em> at "
                    "the top of the reading page: it searches only "
                    "that book and lists every occurrence in book "
                    "order, with its chapter and its words, each "
                    "one a click from the passage — a character's "
                    "name included, however often it appears. In "
                    "quotes, only the exact phrase is listed; "
                    "without quotes, the places where all the "
                    "words appear close together, with the exact "
                    "phrase's own count beside them. Accents, "
                    "capitals, and old spelling do not matter — "
                    "teoria finds theoria, farmácia finds "
                    "pharmacia, janela finds janella — inside "
                    "quotes too, where the words must still stand "
                    "side by side in order; the passage always "
                    "shows the edition's own words. Some old forms "
                    "still slip through (throno, jornaes, "
                    "machina), so try the edition's spelling if a "
                    "word should be there. If the book is shown "
                    "only in part here — a skipped chapter, a cut "
                    "— the search says so beside its count or its "
                    "zero, and speaks only of the text shown, "
                    "never of the whole book.</p>")
                + self._t(
                    "<p>When you reach the last part, the book "
                    "says so: <em>You have reached the end</em>, "
                    "with one <em>I finished this book</em> button "
                    "and the way back to your shelf, to the "
                    "beginning, or to the work's record. Finishing "
                    "keeps your bookmark note and lets the marked "
                    "place go, and the page says both before the "
                    "click. A book LIV could only show in part "
                    "never pretends to be whole there: its end is "
                    "named as the end of what could be shown.</p>"))
            + self._help_section("comments-and-likes", self._t(
                "<h2>Comments and likes</h2><p>On a work's record "
                "page, an article has comments and a book has notes "
                "from readers; either way, what you write is a signed "
                "note, signed with this shelf's key, not a message to "
                "a server. With the network off it stays here; "
                "connected, signed notes travel shelf to shelf like "
                "the catalog, so new comments appear as shelves meet. "
                "There is no central moderation: this shelf shows "
                "what it kept, and curators you block are hidden. A "
                "like is an article thing — books do not have one — "
                "signed with your shelf key, one per key, and you can "
                "undo it on the same button. Like and comment counts "
                "are what this shelf has seen; there is no global "
                "ranking.</p>"))
            + self._help_section("collections", self._t(
                "<h2>Collections</h2><p>A collection is a signed "
                "reading list: on the <a "
                "href=\"/collections\">collections page</a> you can "
                "make your own and see the ones this shelf knows. "
                "Following someone else's collection is a local "
                "promise by this shelf — a preservation pledge, "
                "unsigned and kept only here — to bring and keep the "
                "current version's works on the next syncs, and not "
                "to remove them by accident. Following downloads "
                "nothing by itself and switches no network on: with "
                "the network off, nothing arrives until you connect. "
                "Stopping following deletes nothing already kept.</p>"))
            + self._help_section("new-books", self._t(
                "<h2>New books</h2><p>New public-domain books enter a "
                "signed catalog published with the site, and <a "
                "href=\"/channel\">New books</a> is where you check for "
                "them. Checking downloads that one signed catalog "
                "file, verifies its signature before trusting it, and "
                "shows what is new for your shelf. Each book then "
                "downloads only when you confirm, and only if its "
                "bytes match the signed hash — unless you switch on "
                "automatic download on that page. With the network "
                "off, if you never check, nothing arrives; there is "
                "no account and no central server, only a signed file "
                "any mirror can carry.</p>"))
            + self._help_section("bringing-works-in", self._t(
                "<h2>Bringing works in</h2>")
            + self._first_run_guide(help_link=False).split("</h2>", 1)[1]
            + "<p>" + self._tf(
                "<strong>Several files at once.</strong> The same "
                "Add a book page takes up to {0} EPUB, PDF, TXT, "
                "or MD files in one batch, and ends with a report "
                "file by file: what was added, what was already "
                "here, and what was refused and why. One bad file "
                "stops no neighbour. If the files share an author "
                "or a year — a folder of your own articles, or "
                "the works of one writer — type the author of all "
                "these files (and the year) in the batch form: it "
                "fills in only the files that state none, and "
                "what an EPUB or PDF declares about itself "
                "always wins. A placeholder declares nothing, "
                "though: a file whose author is “Unknown” or "
                "“autor desconhecido” — the word a program writes "
                "when nobody typed a name — counts as a file "
                "without an author, so the author you typed is "
                "used, and the report says so; a file called "
                "“untitled” is refused in a batch, because a "
                "batch never guesses a title, and enters singly "
                "with a title you type. The one license you state "
                "is signed onto every file that enters, so batch "
                "only works it truly covers. If the form refuses "
                "the batch, your typed fields stay on the page; "
                "only the file selection has to be picked again, "
                "because the browser does not keep it.",
                self._num(MAX_BATCH_FILES)) + "</p>")
            + self._help_section("writing", self._t(
                "<h2>Writing, and when two versions appear</h2>"
                "<p>On the <a href=\"/write\">Write</a> page, a "
                "draft stays only on this machine and is kept "
                "when you press Keep or Preview — nothing saves "
                "by itself while you type, so keep or preview "
                "whenever you pause. If the same draft was changed "
                "after you opened it — an old tab, or a second "
                "window — LIV stops instead of choosing for you: "
                "nothing is overwritten, published, or discarded, "
                "the newer version stays untouched, and the words "
                "you just sent come back whole in the form. To "
                "keep both, choose <em>Keep as a new draft</em> "
                "first; then open whichever version you want. "
                "Opening the newer version before that leaves the "
                "words in the form unsaved.</p>"))
            + self._help_section("taking-a-book-off-your-shelf", self._t(
                "<h2>Taking a book off your shelf</h2>"
                "<p>No delete switch means nobody can erase a "
                "book from every shelf — your own shelf is "
                "yours. Open the book and choose Remove from my "
                "shelf: the copy on this computer goes, the "
                "catalog record stays, it does not come back on "
                "its own or behind your back, and Books and "
                "articles you removed is the way back.</p>"))
            + self._help_section("the-network", self._t(
                "<h2>The network</h2>"
                "<p>The <a href=\"/network\">network page</a> "
                "connects this shelf to the other LIV shelves. "
                "It is off until you switch it on — off means "
                "nothing is announced, served, or synchronized, "
                "and an update never switches it on. Connected, "
                "the catalog synchronizes by itself every few "
                "minutes from several shelves, and what one "
                "shelf learned from another travels onward, so "
                "works keep arriving with no central server "
                "while shelves stay online. Works marked "
                "<em>available on the network</em> download "
                "when you click, verified chunk by chunk, from "
                "whoever is online holding them; if every "
                "holder is offline, the work waits in the "
                "catalog until one returns. Your shelf serves "
                "its catalog and held works within limits, your "
                "IP address is visible to peers and meeting "
                "points, and there is no account and no "
                "personal data. Disconnecting on the same page "
                "stops announcing, serving, and syncing.</p>"))
            + self._help_section("your-folder-and-safety-copy", self._t(
                "<h2>Your folder and your safety copy</h2>"
                "<p>Your shelf lives in one folder on this computer "
                "— no central server keeps it for you. The "
                "<a href=\"/backup\">safety copy page</a> names "
                "that folder and downloads one complete backup "
                "file, identity included, for changing computers "
                "or surviving a dead disk; keep that file like a "
                "password.</p>"))
            + self._help_section(("display", "if-something-looks-wrong"), self._t(
                "<h2>Display</h2>"
                "<p>Text size, typeface, line spacing, theme, "
                "reading width, text alignment, and paragraph "
                "spacing are set on the "
                "<a href=\"/display\">display page</a> and kept "
                "only on this machine; if a combination is hard "
                "to read, <em>Reset to defaults</em> on that page "
                "puts only those choices back. The theme follows "
                "your system unless you choose light or dark "
                "there. Your choices reach the book itself, not "
                "only the pages around it: <em>Extra large</em> "
                "makes the book's text extra large — chapter "
                "titles included, never smaller than the text — "
                "and <em>Sans-serif</em> sets the book in a "
                "sans-serif typeface, even when the file asked "
                "for a small serif of its own. What the book sets "
                "apart stays the book's: centered passages, "
                "verse, a quotation's inset, emphasis, and stated "
                "colors. Your browser's zoom still works on "
                "top.</p>"
                "<h2>If something looks wrong</h2>"
                "<p>") + self._command("doctor") + self._t(" audits this shelf "
            "read-only and names any problem with a suggested next "
            "step; ") + self._command("backup backup.zip")
            + self._t(" copies the shelf into one archive first. Neither "
            "dials anyone.</p>"))
            + self._help_section("terminal", self._operator_guide())
        )
        return self._render(
            self._t("Help"), self._help_with_contents(body))

    def display_page(self) -> bytes:
        def options(values, labels, current):
            return "".join(
                f"<option value=\"{v}\"{' selected' if v == current else ''}>"
                f"{self._t(labels[v])}</option>"
                for v in values
            )

        language_options = "".join(
            f"<option value=\"{v}\""
            f"{' selected' if v == self.lang else ''}>{label}</option>"
            for v, label in (("pt-BR", "Português (Brasil)"),
                             ("en", "English"))
        )
        body = (
            self._t("<h1>Display</h1>")
            + self._t(
                "<p>Choose the interface language, text size, "
                "typeface, line spacing, theme, reading width, text "
                "alignment, and paragraph spacing for this shelf's "
                "reader. The choice is kept only on this machine and "
                "is never synced or shared; it belongs to the shelf, "
                "not to a person, because there are no accounts.</p>")
            + "<form action=\"/display\" method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            + self._t("<label>Interface language "
                      "<select name=\"language\">")
            + language_options
            + self._t("</select></label> <label>Text size "
                      "<select name=\"text_size\">")
            + options(TEXT_SIZES, _TEXT_SIZE_LABELS,
                      self.display.text_size)
            + self._t("</select></label> <label>Typeface "
                      "<select name=\"typeface\">")
            + options(TYPEFACES, _TYPEFACE_LABELS,
                      self.display.typeface)
            + self._t("</select></label> <label>Line spacing "
                      "<select name=\"line_spacing\">")
            + options(LINE_SPACINGS, _LINE_SPACING_LABELS,
                      self.display.line_spacing)
            + self._t("</select></label> <label>Theme "
                      "<select name=\"theme\">")
            + options(THEMES, _THEME_LABELS, self.display.theme)
            + self._t("</select></label> <label>Reading width "
                      "<select name=\"width\">")
            + options(READING_WIDTHS, _WIDTH_LABELS,
                      self.display.width)
            + self._t("</select></label> <label>Text alignment "
                      "<select name=\"alignment\">")
            + options(ALIGNMENTS, _ALIGNMENT_LABELS,
                      self.display.alignment)
            + self._t("</select></label> <label>Paragraph spacing "
                      "<select name=\"paragraph_spacing\">")
            + options(PARAGRAPH_SPACINGS,
                      _PARAGRAPH_SPACING_LABELS,
                      self.display.paragraph_spacing)
            + self._t("</select></label> <button type=\"submit\">"
                      "Save display settings</button></form>")
            + self._t("<h2>Start over</h2>")
            + self._t(
                "<p>Chosen a combination that is hard to read? "
                "Resetting only puts these display choices on this "
                "shelf back to their defaults; it does not change "
                "your books, your reading progress, or the "
                "interface language.</p>")
            + "<form action=\"/display\" method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            "<input type=\"hidden\" name=\"action\" value=\"reset\">"
            + self._t("<button type=\"submit\">Reset to defaults"
                      "</button></form>")
            # The sample is a real article, not loose paragraphs:
            # the book's own rules (size relative to the chosen
            # text size, the chosen typeface) are what it shows,
            # so it can never promise a change the book ignores.
            + "<article>"
            + self._t(
                "<p class=\"sample\">The quick brown fox jumps over "
                "the lazy dog and keeps running across the wide open "
                "field while the morning light spreads slowly over "
                "the quiet hills — a sample at the current size, "
                "typeface, line spacing, theme, width, alignment, "
                "and paragraph spacing, so saving and reloading "
                "shows the change here first.</p>")
            + self._t(
                "<p class=\"sample\">This second sample paragraph "
                "sits below the first, so the gap between "
                "paragraphs — compact, default, or relaxed — shows "
                "here too.</p>")
            + "</article>"
            + self._t(
                "<p class=\"meta\">These settings style the "
                "reader's pages and the text extracted from books. "
                "Your alignment, line spacing, paragraph spacing, "
                "and reading width win over the ones a book states "
                "for its running text, even when the book states "
                "them on every paragraph; what the book sets apart "
                "stays the book's — centered or right-aligned "
                "passages, verse and other preserved line breaks, "
                "a fresh page's gap, a quotation's inset, "
                "emphasis, and stated colors. Your browser's zoom "
                "still works on top. Alignment and paragraph spacing apply to the "
                "reading text, not the pages around it, and "
                "plain-text works stay left-aligned with their own "
                "spacing. Paragraph spacing is three fixed steps; "
                "the default is the paragraph gap this reader "
                "always had. A large or extra-large size also "
                "prints larger, and the line spacing, alignment, "
                "and paragraph spacing you choose apply when "
                "printing too; the theme and reading width do "
                "not — printing stays black on white at the "
                "paper's own width. On a phone every width is "
                "the screen.</p>")
        )
        body += (
             self._t(
                "<h2>Your folder and your safety copy</h2>"
                "<p>Your shelf lives in one folder on this computer "
                "— no central server keeps it for you. The "
                "<a href=\"/backup\">safety copy page</a> names "
                "that folder and downloads one complete backup "
                "file, identity included, for changing computers "
                "or surviving a dead disk; keep that file like a "
                "password.</p>"))
        return self._render(self._t("Display"), body)

    def _shelf_has_state(self) -> bool:
        """Whether this shelf's folder holds anything to copy.

        A folder LIV created but never stocked has no state files,
        and the backup engine rightly refuses it; the page says so
        instead of offering a button that can only fail."""
        from .backup import STATE_FILES
        path = self.node.path
        return bool(path is not None and path.is_dir() and any(
            (path / name).is_file() for name in STATE_FILES))

    def backup_page(self, error: str = "") -> bytes:
        """Where the shelf lives, and one complete safety copy.

        The engine was terminal-only, which left the person who
        installed LIV as software -- no terminal, by design --
        with no way to protect their own books, articles, and key
        and no page naming the folder the uninstaller promises to
        keep. The archive itself is never this GET: it takes the
        form token on a POST, so a link, a prefetcher, or another
        site can never pull a file that carries the private key.
        Restoring stays a terminal step in this version, said here
        plainly rather than dressed up as a button."""
        body = (
            self._t("<h1>Safety copy</h1>")
            + self._t(
                "<p>Your shelf — your books and articles, your "
                "drafts, your reading progress, and the key that "
                "signs what you publish — lives in one folder on "
                "this computer. No central server keeps it for "
                "you, so that folder, or a safety copy of it, is "
                "what you take with you when you change computers "
                "or a disk dies.</p>"))
        if error:
            body += (f'<p role="alert"><strong>{_esc(error)}'
                     "</strong></p>")
        if self.node.path is None:
            body += self._t(
                "<p>This shelf is running only in memory, so "
                "there is no folder and nothing to copy.</p>")
            return self._render(self._t("Safety copy"), body)
        body += (
            self._t("<h2>Where your shelf lives</h2>")
            + f"<p><code>{_esc(str(self.node.path))}</code></p>"
            + self._t(
                "<p>With LIV closed, copying that whole folder "
                "copies the whole shelf. The safety copy below is "
                "easier to carry: one file, with every file inside "
                "checked by hash when it is restored.</p>"))
        if not self._shelf_has_state():
            body += self._t(
                "<p>There is nothing on this shelf yet, so there "
                "is no safety copy to make. Add a book or write "
                "something first; the button appears here.</p>")
            return self._render(self._t("Safety copy"), body)
        # One name, made now and carried through the page: the
        # hidden field, the file that arrives, and the restore
        # command below all name the same file, time included, so
        # two copies made on one day never share a name and the
        # command never carries an ellipsis.
        filename = self._new_backup_filename()
        body += (
            self._t("<h2>Download a safety copy</h2>")
            + self._t(
                "<p>One .zip file with the books and articles "
                "held here, the catalog, your drafts and reading "
                "progress, and your identity. Derived caches and "
                "this machine's network settings stay out, so a "
                "restored shelf starts with the network off. "
                "Making the copy changes nothing on the shelf and "
                "dials nobody; a large shelf can take a while, and "
                "the download starts when the file is ready.</p>")
            + self._t(
                "<p>Before the file is handed to you, every book "
                "held here is checked against the hash that names "
                "it. If a work is already damaged or incomplete on "
                "this disk, this page says which ones first and "
                "asks — a safety copy never pretends a damaged "
                "shelf is healthy.</p>")
            + self._t(
                "<p><strong>Keep this file like a password."
                "</strong> It contains your private key — the "
                "identity of this shelf — and it is not encrypted: "
                "anyone holding the file can read your drafts and "
                "sign as you, so never share it and never send it "
                "to anyone. Keep it somewhere other than this "
                "disk, an external drive for example, because a "
                "copy on the same disk protects against neither "
                "disk failure nor theft.</p>")
            + '<form action="/backup" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            f'<input type="hidden" name="filename" '
            f'value="{filename}">'
            + self._t(
                '<p><button class="primary" type="submit">'
                "Download the safety copy</button></p></form>")
            + self._t("<h2>Coming back from a safety copy</h2>")
            + self._t(
                "<p>Honest limit: this version of LIV does not "
                "restore from the window yet. Restoring is still a "
                "terminal step, and it never overwrites or merges "
                "into an existing shelf — it writes only into a new, "
                "empty folder, checking every file against its hash "
                "first, so the old shelf is never touched. The "
                "installed Windows app does not let you choose the "
                "folder either: it always opens its own "
                "(<code>%LOCALAPPDATA%\\CypherLibrary</code>, unless "
                "<code>CYPHERLIBRARY_DATA</code> says otherwise), so "
                "a restored shelf is opened by naming its folder in "
                "the second command below, not by double-clicking the "
                "app. Put the downloaded file in a folder of its own, "
                "open a terminal in that folder, and run these two "
                "commands exactly as they stand — the first restores "
                "into a new folder called "
                "<code>restored-shelf</code>, the second opens that "
                "restored shelf in your browser:</p>")
            + "<p><code>cypherlibrary --data restored-shelf "
              f"restore {filename}</code></p>"
            + "<p><code>cypherlibrary --data restored-shelf "
              "read --open</code></p>"
            + self._t(
                "<p>If the copy you have carries a different name — "
                "an older copy, or one made another day — put that "
                "file's real name in the first command instead; "
                "restoring does not care what the file is called. If "
                "a folder called <code>restored-shelf</code> already "
                "exists there and is not empty, choose another new "
                "folder name and use it in both commands. If you run "
                "the single-file app, replace "
                "<code>cypherlibrary</code> with <code>python3 "
                "cypherlibrary.pyz</code> in both. The terminal "
                "answers in English, even when this window speaks "
                "Portuguese. The derived caches stay out of the copy, "
                "so the first opening of a book after restoring may "
                "take a while again while its reading is prepared; "
                "the book itself is whole, and later openings are "
                "quick.</p><p>Until restoring reaches the window, the "
                "file is still worth keeping: it is the whole shelf, "
                "checked, and anyone helping you can bring it back "
                "with the two commands above.</p>")
            + self._t(
                "<p><strong>On Windows, with the installed app, "
                "there is no <code>cypherlibrary</code> command</strong> "
                "— the installer never created one, so the two "
                "commands above would only answer that the command "
                "does not exist. The program is already on the "
                "machine, though, inside the app's own folder. Put "
                "the copy in a folder of its own, open the Terminal "
                "(PowerShell) in that folder, and run these two "
                "lines exactly as they stand, one at a time. They "
                "name the app's usual folder; if you chose another "
                "folder when installing, that is the only part to "
                "change:</p>")
            + '<p><code>&amp; "$env:LOCALAPPDATA\\Programs'
              '\\CypherLibrary\\python\\python.exe" '
              '"$env:LOCALAPPDATA\\Programs\\CypherLibrary'
              '\\cypherlibrary.pyz" --data restored-shelf '
              f"restore {filename}</code></p>"
            + '<p><code>&amp; "$env:LOCALAPPDATA\\Programs'
              '\\CypherLibrary\\python\\python.exe" '
              '"$env:LOCALAPPDATA\\Programs\\CypherLibrary'
              '\\cypherlibrary.pyz" --data restored-shelf '
              "read --open</code></p>"
            + self._t(
                "<p>If the copy itself has a rotten stretch — an "
                "old external drive, a tired pen drive — one "
                "damaged book no longer condemns the rest: "
                "everything that checks out comes back, the blocks "
                "that do not go to a named <code>quarantine</code> "
                "folder inside the restored shelf, with a note "
                "saying why each one stayed out, and the final "
                "summary in the terminal is in Portuguese, naming "
                "by title what came back whole and what did not. "
                "Nothing unverified enters as a whole book, and "
                "nothing is silently deleted.</p>"))
        return self._render(self._t("Safety copy"), body)

    def backup_damage_page(self, report, filename: str) -> bytes:
        """The copy was checked and the shelf is already damaged.

        Shown instead of the download, once, with the way onward in
        the same page: fix first, or take the copy anyway with the
        damage named. One flipped byte used to ride a silent copy
        whose manifest hashed the rotten bytes, so months of
        disciplined copies could all carry the same dead book
        (hidden clients 2026-12-18). The archive made for this
        check is discarded; confirming makes it again, so what
        downloads is the shelf as it stands then.
        """
        body = (
            self._t("<h1>Safety copy</h1>")
            + '<p role="alert"><strong>'
            + (self._tf(
                "Before you download: {0} [[0:work|works]] on this "
                "shelf [[0:is|are]] already damaged or incomplete "
                "on this disk.",
                report.damaged_works_total)
               if report.damaged_works_total else self._t(
                "Before you download: no work held here is "
                "damaged, but some loose blocks on this disk did "
                "not check out."))
            + "</strong></p>"
            + self._t(
                "<p>Every book was checked against the hash that "
                "names it, and these did not check out:</p>")
            + "<ul>")
        for work in report.damaged_works:
            body += (
                f"<li><strong>{_esc(work.title or work.work_id)}"
                "</strong> — "
                + self._tf(
                    "{0} [[0:damaged block|damaged blocks]], {1} "
                    "missing, of {2}",
                    work.corrupt_chunks, work.missing_chunks,
                    work.total_chunks)
                + "</li>")
        body += "</ul>"
        if report.damaged_works_total > len(report.damaged_works):
            body += "<p>" + self._tf(
                "And {0} more [[0:damaged work|damaged works]] "
                "not listed here.",
                report.damaged_works_total
                - len(report.damaged_works)) + "</p>"
        if report.unreferenced_corrupt_chunks:
            body += "<p>" + self._tf(
                "{0} [[0:damaged block|damaged blocks]] "
                "[[0:belongs|belong]] to no work held here.",
                report.unreferenced_corrupt_chunks) + "</p>"
        body += (
            self._t(
                "<p>The copy is still worth making — every healthy "
                "work, your drafts, your progress, and your "
                "identity ride it — but it carries this damage "
                "exactly as it is; a copy does not repair a book. "
                "A book that came with LIV itself can be brought "
                "back from its own record page, and a file of yours "
                "can be added again if you still have it; fixing "
                "first and copying after is the better order when "
                "you can. Either way, you now know, instead of "
                "finding out on the day you need the copy.</p>")
            + '<form action="/backup" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            f'<input type="hidden" name="filename" '
            f'value="{filename}">'
            '<input type="hidden" name="confirm_damage" value="1">'
            + self._t(
                '<p><button class="primary" type="submit">'
                "Download the copy anyway, damage included"
                "</button></p></form>")
            + self._t(
                '<p><a href="/backup">Not now — back to the safety '
                "copy page</a></p>"))
        return self._render(self._t("Safety copy"), body)

    @staticmethod
    def _new_backup_filename() -> str:
        """A safety copy's name: the day and the time it was made.

        Date alone made two copies on one day share one name, so
        the second download landed beside the first as a browser
        invention and nobody could say which shelf either held.
        """
        import datetime
        return ("liv-backup-"
                + datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")
                + ".zip")

    @classmethod
    def _backup_filename(cls, claimed: object) -> str:
        """The page's own name back, or a fresh one of ours.

        The download must be the file the restore command on the
        page names, even if the page sat open across a minute, so
        the name rides the form -- but a form field is hostile
        input: only the exact shape this reader mints, naming a
        real moment, is ever used as a path or a header. Anything
        absent or tampered falls back to a name made here.
        """
        import datetime
        if isinstance(claimed, str) and re.fullmatch(
                r"liv-backup-\d{4}-\d{2}-\d{2}-\d{6}\.zip", claimed):
            try:
                datetime.datetime.strptime(
                    claimed, "liv-backup-%Y-%m-%d-%H%M%S.zip")
            except ValueError:
                pass
            else:
                return claimed
        return cls._new_backup_filename()

    def make_backup_archive(self, claimed_filename: object = None):
        """One complete archive in a private temporary folder.

        Returns ``(temporary_directory, path, filename, report)``;
        the report names damage already on disk, and the
        caller streams the file and cleans the directory up. The
        identity rides along on purpose -- a copy that quietly
        dropped the key would restore a stranger who cannot sign
        as this shelf again -- which is why the page warns before
        the button and the route demands the form token. The add
        lock serializes the copy against this window's own writes;
        a file changed under the engine anyway (a sync landing
        mid-copy) refuses the archive whole, never half of it."""
        import tempfile
        from pathlib import Path

        from .backup import create_backup
        filename = self._backup_filename(claimed_filename)
        folder = tempfile.TemporaryDirectory(prefix="liv-backup-")
        try:
            with self._add_lock:
                report = create_backup(self.node.path,
                                       Path(folder.name) / filename,
                                       include_keys=True)
        except BaseException:
            folder.cleanup()
            raise
        return folder, Path(folder.name) / filename, filename, report

    def add_page(self, error: str = "",
                 values: dict | None = None,
                 batch_error: str = "",
                 batch_values: dict | None = None) -> bytes:
        """The Add a book form: pick a file, say what it is, done.

        The same signed catalog record the CLI ``add`` writes, made
        here so a non-technical owner never needs a terminal. Title
        and author may be left blank for an EPUB/PDF that states
        them; what the person types always wins.
        """
        v = values or {}
        # The two forms keep their own words: a refused batch comes
        # back in the batch form, never smeared over the single
        # book above it (or the other way round).
        bv = batch_values or {}

        def field(name, label, size=40, kind="text", extra="",
                  kept=None):
            kept = v if kept is None else kept
            return (
                f"<p><label>{label}<br>"
                f"<input type=\"{kind}\" name=\"{name}\" size=\"{size}\" "
                f"maxlength=\"{MAX_ADD_FIELD_CHARS}\" "
                f"value=\"{_esc(kept.get(name, ''))}\"{extra}>"
                "</label></p>")

        body = (
            self._t("<h1>Add a book</h1>")
            + (self._form_error(_esc(error),
                                focus=not batch_error)
               if error else "")
            + self._t(
                "<p>Pick a book file from this machine and it goes "
                "onto your shelf: stored by its content hash, "
                "catalogued with a record signed by your curator "
                "key, readable here and ready for other shelves to "
                "replicate. Nothing is uploaded to a server — there "
                "is none; the file moves from your browser to this "
                "shelf on this machine.</p>")
            + self._t(
                "<p class=\"rights-note\"><strong>A work of yours, "
                "or one in the public domain.</strong> Your own "
                "book or article belongs here in any format — PDF, "
                "EPUB, TXT, or MD — under the license you state "
                "below. Someone else's work only if it is in the "
                "public domain — a modern translation or a modern "
                "editor's notes can still be protected even when "
                "the original work is not. Writing directly, "
                "without a file, is on the "
                "<a href=\"/write\">Write</a> page. The license "
                "you state below is your signed claim about the "
                "rights, and other shelves judge it for "
                "themselves.</p>")
            + "<form action=\"/add\" method=\"post\" "
            "enctype=\"multipart/form-data\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            + self._t("<p><label>Book file (EPUB, PDF, TXT, MD, "
                      "or another book or document format)<br>")
            + "<input type=\"file\" name=\"book\" required>"
            "</label></p>"
            + field("title", self._t("Title (blank: read it from the EPUB/PDF)"))
            + self._kind_select(v.get("kind", ""))
            + self._t(
                "<p class=\"meta\">An article file lands under its "
                "own tab, with likes and a comment box, exactly "
                "like one written here. A Word or ODT document "
                "(DOCX, ODT) is kept and signed like any work, "
                "but it does not open here inside yet — to read "
                "it in LIV, export it as PDF or EPUB first.</p>")
            + field("author", self._t("Author (blank: read it from the EPUB/PDF)"))
            + field("year", self._t(
                "Year (1881, or an ancient year like 44 BC)"),
                size=12)
            + field("language", self._t("Language (pt, en, es, fr…)"), size=12)
            + field("license", self._t(
                "License / rights (required — your signed claim)"),
                extra=" required")
            + field("tags", self._t("Tags, comma-separated"))
            + self._t("<p><button type=\"submit\">Add to my shelf"
                      "</button></p></form>")
            + "<p class=\"meta\">"
            + self._tf(
                "Up to {0} MiB per book on this page. A bigger "
                "file does not enter here: bring a smaller copy "
                "of it (a compressed PDF, for example), and the "
                "Help page keeps the path for whoever operates "
                "a shelf themselves. A file that is not a known "
                "book or document format — a program, an archive "
                "— is never taken in silence either: LIV asks you "
                "to confirm it separately first. ",
                MAX_UPLOAD_BYTES // (1024 * 1024))
            + self._t("Add a work of yours, or one in the public "
            "domain — the license field is your signed claim "
            "about the rights, and other shelves judge it for "
            "themselves.</p>")
            + '<h2 id="batch">'
            + self._t("Add several files at once") + "</h2>"
            + ((f"<p role=\"alert\"><strong>"
                f"{self._t('That did not work:')}</strong> "
                f"{_esc(batch_error)} "
                + self._tf(
                    "Your typed fields are still below. The "
                    "browser does not keep your selection, so pick "
                    "up to {0} files again — and tick the rights "
                    "box again, because the next selection is a "
                    "different selection from the one you declared.",
                    self._num(MAX_BATCH_FILES))
                + "</p>") if batch_error else "")
            + "<p>" + self._tf(
                "Pick up to {0} EPUB, PDF, TXT, or MD files and "
                "they enter in one pass, with a report file by "
                "file at the end: what was added, what was already "
                "here, and what was refused and why. One bad file "
                "stops no neighbour and signs no junk. An EPUB or "
                "PDF is catalogued from the title and author it "
                "states itself — one that states no title is "
                "refused here, so add it singly above with a title "
                "you type. A TXT or MD file carries no such record, "
                "so its title is its filename, and the report says "
                "so. Any other format — a Word document, a program, "
                "an archive — never enters in a batch; add it "
                "singly above, where you can say what it is. The "
                "whole batch fits the same {1} MiB this page takes, "
                "so a very large library comes in a few batches. "
                "Nothing is uploaded to a server and no network is "
                "switched on: the files move from your browser to "
                "this shelf on this machine.",
                self._num(MAX_BATCH_FILES),
                MAX_UPLOAD_BYTES // (1024 * 1024)) + "</p>"
            + self._t(
                "<p class=\"rights-note\"><strong>One rights claim "
                "for the whole batch.</strong> The license below is "
                "signed onto every file that enters, so batch only "
                "works it truly covers — your own works under one "
                "license, or public-domain works, for example. "
                "Works under different rights belong in different "
                "batches. Rights a file states about itself are "
                "never signed in your name.</p>")
            + "<form action=\"/add\" method=\"post\" "
            "enctype=\"multipart/form-data\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            '<input type="hidden" name="batch" value="1">'
            + self._t("<p><label>Book files (EPUB, PDF, TXT, or MD "
                      "— pick several)<br>")
            + '<input type="file" name="books" multiple required '
            'accept=".epub,.pdf,.txt,.md"'
            + (" autofocus" if batch_error else "") + "></label></p>"
            + self._kind_select(bv.get("kind", ""))
            + field("author", self._t(
                "Author of all these files (optional)"), kept=bv)
            + field("year", self._t(
                "Year of all these files (optional, 1881 or "
                "44 BC)"), size=12, kept=bv)
            + self._t(
                "<p class=\"meta\">The author and year you type here "
                "are for files that state none — every TXT or MD, "
                "and an EPUB or PDF that leaves them blank. What "
                "an EPUB or PDF declares about itself always "
                "wins: the batch never replaces a declared author "
                "or year, and the report says, file by file, "
                "which one was used and how many entered without "
                "an author. A placeholder declares nothing: an "
                "author of “Unknown” counts as blank, so the "
                "author you typed is used instead.</p>")
            + field("license", self._t(
                "License / rights (required — your signed claim)"),
                extra=" required", kept=bv)
            + field("language", self._t(
                "Language for files that state none (pt, en, es, fr…)"),
                size=12, kept=bv)
            + field("tags", self._t("Tags, comma-separated"), kept=bv)
            + '<p><label><input type="checkbox" '
            'name="confirm_shared_license" value="1" required> '
            + self._t(
                "The license above is my signed claim about the "
                "rights of every file in this batch")
            + "</label></p>"
            + "<p><button type=\"submit\">"
            + self._t("Add these files to my shelf")
            + "</button></p></form>"
        )
        return self._render(self._t("Add a book"), body)

    def _curator_identity(self) -> Identity:
        if self._identity is None:
            if self.node.path is not None:
                identity, _created = load_or_create_identity_file(
                    self.node.path / "curator.key")
                self._identity = identity
            else:
                self._identity = Identity.generate()
        return self._identity

    def _own_curator_key(self) -> str:
        """This shelf's own curator key, or "" when none is known.

        Asking never mints one: a shelf that has signed nothing
        has no own content to protect, and rendering a page must
        not create a key file behind the reader's back. A key
        already loaded (or found on disk, then kept) answers at
        once; a present-but-unusable key file names no key this
        shelf could compare against — the same answer the CLI
        gives — and must not take every page down with it."""
        if self._identity is None and self.node.path is not None:
            try:
                self._identity = load_identity_file(
                    self.node.path / "curator.key")
            except (OSError, ValueError):
                return ""
        return (self._identity.public_key_hex
                if self._identity is not None else "")

    def _is_own_key(self, curator: object) -> bool:
        own = self._own_curator_key()
        return bool(own) and isinstance(curator, str) \
            and curator.strip().lower() == own

    def _pen_name(self) -> str:
        """The name this shelf already writes under, or "".

        Read from the newest work this shelf itself wrote here --
        never from a classic it merely catalogued, whose author
        is not the reader, and never the raw curator-<hash> an
        older prefill signed when a person just clicked.  Asking
        mints no key: a shelf that has signed nothing has no pen
        name yet, and the form simply asks.
        """
        own = self._own_curator_key()
        if not own:
            return ""
        written = [
            record for record in self.node.records.values()
            if record.curator == own
            and record.provenance == "Written in the LIV reader"
            and record.author.strip()
            and record.author.strip() != pseudonym_for(own)]
        if not written:
            return ""
        return max(written,
                   key=lambda r: (r.created_at, r.work_id)
                   ).author.strip()

    def _wrong_file_words(self, error: ClaimedFormatError,
                          filename: str = "") -> str:
        """A refused file, in the reader's language and plain words:
        which file, what happened, that nothing was added, and what
        to do. The gate's English operator detail stays out of the
        page.  A batch row already names its file, so only the
        single form -- whose file picker comes back empty -- passes
        the name in."""
        words = self._wrong_file_sentence(error)
        shown = "".join(
            char for char in filename.replace("\\", "/")
            .rsplit("/", 1)[-1][:200] if char.isprintable())
        return f"“{shown}”: {words}" if shown else words

    def _wrong_file_sentence(self, error: ClaimedFormatError) -> str:
        if error.claim == "epub":
            return self._t(
                "that file is named like an EPUB, but it is not an "
                "EPUB LIV can open — nothing was added. Check that "
                "you picked the right file; if it is a photo or "
                "another kind of file, add it under its real name "
                "instead")
        if error.claim == "pdf" and error.broken:
            # Not another kind of file under a changed name: it
            # starts as a PDF and is not whole, so the way back is
            # another copy, never these bytes under a real name.
            return self._t(
                "that PDF is broken or incomplete — LIV could not "
                "open its pages, so nothing was added. Check that "
                "the file opens where you got it; if it does not, "
                "bring another copy of the same work instead of "
                "this one")
        if error.claim == "pdf":
            return self._t(
                "that file is named like a PDF, but it is not a PDF "
                "LIV can open — nothing was added. Check that you "
                "picked the right file; if it is a photo or another "
                "kind of file, add it under its real name instead")
        if error.claim == "docx":
            return self._t(
                "that file is named like a DOCX, but it is not a "
                "DOCX document LIV can check — nothing was added. "
                "It may be broken or incomplete, or another kind "
                "of file with its name changed. Check that it opens "
                "where you got it, and bring another copy, or add "
                "it under its real name instead")
        if error.blank:
            return self._tf(
                "that file is named {0}, but it carries no words "
                "— only spaces and line breaks, so nothing was "
                "added. Bring the copy that has the text in it",
                "." + error.claim)
        return self._tf(
            "that file is named {0}, but inside it is not plain "
            "text — it looks like another kind of file with its "
            "name changed, and nothing was added. Check that you "
            "picked the right file; if it is a photo, a document, "
            "or another kind of file, add it under its real name "
            "instead", "." + error.claim)

    def add_upload(self, fields: dict, filename: str,
                   data: bytes,
                   confirmed_non_book: bool = False
                   ) -> tuple[str, bool]:
        """Add one uploaded work; ``(work_id, already_held)``.

        The identical path the CLI ``add`` takes -- ``node.add_work``
        with this shelf's curator key -- so the work is the same
        content-addressed, signed, replicable object either way.
        The uploaded filename contributes only its suffix, as the
        format; it never touches the filesystem.
        """
        if not data:
            raise ValueError(self._t("that file is empty"))
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError(self._tf(
                "that file is larger than {0} MiB, the limit of "
                "this page, so nothing was added. Bring a smaller "
                "copy of it (a compressed PDF, for example); the "
                "Help page keeps the path for whoever operates a "
                "shelf themselves",
                MAX_UPLOAD_BYTES // (1024 * 1024)))
        suffix = ""
        if "." in filename:
            tail = filename.rsplit(".", 1)[1].lower()
            if tail.isalnum() and len(tail) <= 10:
                suffix = "." + tail
        title = fields.get("title", "").strip()
        author = fields.get("author", "").strip()
        # Typed, the language must be a code the catalog can
        # filter by; blank still means "read it from the file",
        # so a foreign book is never relabelled by a default.
        language = self._typed_language(fields.get("language", ""))
        work_kind = fields.get("kind", "").strip()
        if work_kind not in ("",) + ARTICLE_KINDS:
            raise ValueError(self._t(
                "choose what you are publishing: a book, or an "
                "opinion, legal, or academic article"))
        license_text = fields.get("license", "").strip()
        tags = [t.strip() for t in fields.get("tags", "").split(",")
                if t.strip()]
        year = self._typed_year(fields.get("year", ""))
        # The name is a claim, checked before anything is signed,
        # title typed or not: a photo renamed .epub used to enter
        # whenever a title was typed, and never open again, and so
        # did a PDF header with garbage after it and a DOCX that
        # was not even a package. Only a false or provably broken
        # EPUB/PDF/TXT/MD/DOCX claim is refused -- any other file
        # still enters under its real name -- and the metadata read
        # on the way through is the prefill, never a second read.
        try:
            found = check_claimed_format(suffix, data)
        except ClaimedFormatError as error:
            raise ValueError(
                self._wrong_file_words(error, filename)) from error
        if found is not None and not (title and author):
            title = title or found.title
            author = author or found.author
            year = year if year is not None else found.year
            # A file may state anything; only a real code is
            # signed, and an unusable one blocks no import.
            language = language or (
                normalize_language(found.language) or "")
            # Never the license: rights a file states about
            # itself are not the reader's declaration, and the
            # record is signed with the reader's key.
            tags = tags or found.tags
        if not confirmed_non_book:
            kind = non_book_kind(suffix, data)
            if kind:
                # Named before anything is demanded of the person:
                # measured, a photo or a program sent with no title
                # first heard "give the work a title", and only
                # after inventing one (and a license) was it told
                # the file is not a book at all.  The file is what
                # is wrong here, so the file is named first; the
                # confirmation page asks for whatever is still
                # missing only from whoever decides to keep it.
                # An exact duplicate signs nothing new, so it still
                # needs no confirmation and no title.
                with self._add_lock:
                    held_id = work_id_for(data)
                    if self.node.has_work(held_id) \
                            and self.node.records_for(held_id):
                        return held_id, True
                raise NonBookConfirmationNeeded(kind, suffix)
        if not title:
            if found is not None and found.junk_title:
                # "untitled" is a program's blank, not a title --
                # but only the file's word is judged.  Typed, the
                # very same word is the person's claim and stands.
                raise ValueError(self._tf(
                    "give the work a title — this file calls "
                    "itself “{0}”, which is the placeholder a "
                    "program writes when nobody typed a title, "
                    "and LIV will not sign that as one. The title "
                    "you type is the title it gets, even that very "
                    "word if the work is really called so",
                    found.junk_title))
            raise ValueError(self._t(
                "give the work a title — this file does not state "
                "one the reader can read"))
        with self._add_lock:
            work_id = work_id_for(data)
            if self.node.has_work(work_id) \
                    and self.node.records_for(work_id):
                return work_id, True
            if not license_text:
                # The page says the license is the reader's signed
                # claim about the rights; a
                # blank field used to sign that claim with no
                # declaration at all. An exact duplicate above
                # signs nothing new, so it needs none.
                raise ValueError(self._t(
                    "state the license / rights before this book "
                    "is signed onto your shelf — for example, that "
                    "it is your own work under the license you "
                    "name, or that it is in the public domain and "
                    "why. The license you type is your signed "
                    "claim, so it cannot be left blank; nothing "
                    "was added."))
            try:
                record = self.node.add_work(
                    data, self._curator_identity(), title=title,
                    author=author, year=year, language=language,
                    license=license_text, tags=tags, format=suffix,
                    kind=work_kind)
            except (OSError, ValueError) as error:
                raise ValueError(self._friendly(error)) from error
        self.network.note_local_change()
        return record.work_id, False

    def add_many_uploads(self, fields: dict,
                         files: list) -> list:
        """Add a batch picked in the window; one report row a file.

        The CLI ``add-many`` conventions, for the person who never
        opens a terminal: EPUB/PDF fields from each file's own
        metadata (no stated title, no guess -- refused, to be
        added singly), TXT/MD titled from the filename and
        disclosed as such, duplicates skipped, every other format
        refused so a program or archive can never ride in inside a
        folder of books. Each file that enters goes through the
        identical ``add_upload`` gate a single book takes, so the
        format claim is checked the same way and the signed record
        is the same object. What differs from the terminal bulk is
        the rights: the one license the person typed and ticked is
        signed onto every file, never the rights a file states
        about itself -- the record is signed with the reader's key.

        One optional author and year may ride with the batch --
        the folder of one's own articles, or fifty texts by one
        author -- for files that state none: every TXT/MD, and an
        EPUB/PDF that leaves them blank.  What a file declares
        always wins, never replaced in silence, and each row says
        which was used; the report counts who entered unnamed.
        The batch-wide checks (count, the ticked shared claim, a
        real language code, a known kind, shared fields the
        catalog can hold) all run before anything
        signs; after that one bad file is one refused row, never a
        failed batch and never signed junk. Nothing here dials
        anyone: the bytes arrived from this machine's browser.
        """
        picked = [(name, data) for name, data in files
                  if name or data]
        if not picked:
            raise ValueError(self._t("choose the book files first"))
        if len(picked) > MAX_BATCH_FILES:
            raise ValueError(self._tf(
                "too many files in one batch: at most {0} at a "
                "time, so nothing was added. Bring the rest in "
                "another batch", self._num(MAX_BATCH_FILES)))
        license_text = fields.get("license", "").strip()
        if not license_text:
            raise ValueError(self._t(
                "state the license / rights for the batch before "
                "anything is signed — it is your signed claim "
                "about every file that enters, so it cannot be "
                "left blank; nothing was added"))
        if fields.get("confirm_shared_license") != "1":
            raise ValueError(self._t(
                "tick the box saying the license is your signed "
                "claim about every file in the batch — nothing "
                "was added. Works under different rights belong "
                "in different batches"))
        shared_language = self._typed_language(
            fields.get("language", ""))
        work_kind = fields.get("kind", "").strip()
        if work_kind not in ("",) + ARTICLE_KINDS:
            raise ValueError(self._t(
                "choose what you are publishing: a book, or an "
                "opinion, legal, or academic article"))
        shared_tags = [tag.strip() for tag
                       in fields.get("tags", "").split(",")
                       if tag.strip()]
        shared_author = fields.get("author", "").strip()
        shared_year = self._typed_year(fields.get("year", ""))
        if len(shared_author) > MAX_ADD_FIELD_CHARS:
            raise ValueError(self._tf(
                "the author of all these files is too long — at "
                "most {0} characters, the same limit the field "
                "itself states — so nothing was added. Shorten "
                "it and bring the batch again",
                self._num(MAX_ADD_FIELD_CHARS)))
        # The shared fields are judged once, at the form: a license
        # or tag list the catalog cannot hold used to come back as
        # the core's English, repeated on every refused file.
        if (len(license_text) > MAX_TEXT_FIELD
                or len(shared_author) > MAX_TEXT_FIELD
                or len(shared_tags) > MAX_TAGS
                or any(len(tag) > MAX_TAG_LENGTH
                       for tag in shared_tags)):
            raise ValueError(self._tf(
                "one of the shared fields is too long — the "
                "license, the author, or the tags (at most {0} "
                "tags) — so nothing was added. Shorten it and "
                "bring the batch again", self._num(MAX_TAGS)))
        report = []
        seen: set = set()
        for filename, data in picked:
            shown = "".join(
                char for char in filename.replace("\\", "/")
                .rsplit("/", 1)[-1][:200] if char.isprintable()) \
                or self._t("the file you picked")
            row = {"filename": shown, "status": "refused",
                   "reason": "", "work_id": "", "title": "",
                   "author": ""}
            report.append(row)
            suffix = ""
            if "." in shown:
                tail = shown.rsplit(".", 1)[1].lower()
                if tail.isalnum() and len(tail) <= 10:
                    suffix = "." + tail
            if suffix not in (".epub", ".pdf", ".txt", ".md"):
                row["reason"] = self._t(
                    "only EPUB, PDF, TXT, or MD files enter in a "
                    "batch; add this one singly, where you can say "
                    "what it is")
                if suffix == ".docx" and data:
                    # Unless it is not a DOCX at all: sending the
                    # person to the single form for a file that
                    # form refuses is how a broken PDF used to be
                    # signed, and the row can say so here.
                    try:
                        check_claimed_format(suffix, data)
                    except ClaimedFormatError as error:
                        row["reason"] = self._wrong_file_words(error)
                continue
            if not data:
                row["reason"] = self._t("that file is empty")
                continue
            if len(data) > MAX_UPLOAD_BYTES:
                row["reason"] = self._tf(
                    "larger than {0} MiB, the limit of this page; "
                    "bring a smaller copy of it",
                    MAX_UPLOAD_BYTES // (1024 * 1024))
                continue
            work_id = work_id_for(data)
            if work_id in seen:
                row["status"] = "already"
                row["work_id"] = work_id
                row["reason"] = self._t(
                    "the same bytes were already in this batch")
                continue
            seen.add(work_id)
            if self.node.has_work(work_id) \
                    and self.node.records_for(work_id):
                row["status"] = "already"
                row["work_id"] = work_id
                row["title"] = self.node.records_for(work_id)[0].title
                row["reason"] = self._t(
                    "already on this shelf — the title, kind, "
                    "and license of this batch were NOT applied "
                    "to it; its signed record stays as it was")
                continue
            try:
                found = check_claimed_format(suffix, data)
            except ClaimedFormatError as error:
                row["reason"] = self._wrong_file_words(error)
                continue
            one = {"license": license_text, "kind": work_kind,
                   "language": shared_language,
                   "tags": ", ".join(shared_tags)}
            if suffix in (".epub", ".pdf"):
                if found is None or not found.title.strip():
                    if found is not None and found.junk_title:
                        row["reason"] = self._tf(
                            "the file calls itself “{0}”, which is "
                            "the placeholder a program writes when "
                            "nobody typed a title, not a title — and "
                            "a batch never guesses one; add it "
                            "singly with a title you type",
                            found.junk_title)
                    else:
                        row["reason"] = self._t(
                            "it states no title LIV can read, and a "
                            "batch never guesses one; add it singly "
                            "with a title you type")
                    continue
                # Declared wins, the batch only fills a blank --
                # and the row says which, so a shared author typed
                # for the TXT files never quietly re-authors a
                # classic that named its own.
                declared = (found.author or "").strip()
                one["title"] = found.title
                one["author"] = declared or shared_author
                year = found.year if found.year is not None \
                    else shared_year
                one["year"] = str(year) if year is not None else ""
                one["language"] = (
                    normalize_language(found.language)
                    or shared_language)
                tags = list(dict.fromkeys(
                    [*found.tags, *shared_tags]))
                one["tags"] = ", ".join(tags[:32])
                if declared and shared_author \
                        and shared_author != declared:
                    source = self._t(
                        "title and author from the file itself — "
                        "the batch author did not replace them")
                elif declared:
                    source = self._t(
                        "title and author from the file itself")
                elif found.junk_author and shared_author:
                    # "Unknown" used to beat the typed author and be
                    # signed.  It is a blank, and the row says so
                    # rather than letting the person wonder which
                    # name their shelf now carries.
                    source = self._tf(
                        "title from the file itself; the file "
                        "named “{0}” as its author, which is the "
                        "placeholder a program writes when nobody "
                        "typed one, so it counted as no author and "
                        "the batch author you typed was used",
                        found.junk_author)
                elif found.junk_author:
                    source = self._tf(
                        "title from the file itself; the file "
                        "named “{0}” as its author, which is the "
                        "placeholder a program writes when nobody "
                        "typed one, so it entered without an author",
                        found.junk_author)
                elif shared_author:
                    source = self._t(
                        "title from the file itself; it stated no "
                        "author, so the batch author you typed "
                        "was used")
                else:
                    source = self._t(
                        "title from the file itself; it stated no "
                        "author")
                if found.year is None and shared_year is not None:
                    source += "; " + self._t(
                        "the year you typed for the batch")
            else:
                stem = shown.rsplit(".", 1)[0]
                title = " ".join(
                    re.sub(r"[_-]+", " ", stem).split())[:300].strip()
                if not title:
                    row["reason"] = self._t(
                        "its filename yields no title; add it "
                        "singly with a title you type")
                    continue
                one["title"] = title
                # Plain text states nothing, so the typed author
                # and year are the whole record -- the folder of
                # one's own articles no longer signs as unknown.
                one["author"] = shared_author
                one["year"] = (str(shared_year)
                               if shared_year is not None else "")
                source = self._t(
                    "title from the filename; the batch author "
                    "you typed" if shared_author
                    else "title from the filename")
                if shared_year is not None:
                    source += "; " + self._t(
                        "the year you typed for the batch")
            row["title"] = one["title"]
            row["author"] = one.get("author", "")
            try:
                added_id, already = self.add_upload(one, shown, data)
            except NonBookConfirmationNeeded:
                row["reason"] = self._t(
                    "inside, it is not a known book format; a "
                    "batch never confirms that for you — add it "
                    "singly if you mean it")
                continue
            except ValueError as error:
                row["reason"] = str(error)
                continue
            row["work_id"] = added_id
            row["status"] = "already" if already else "added"
            row["reason"] = (self._t(
                    "already on this shelf — the title, kind, "
                    "and license of this batch were NOT applied "
                    "to it; its signed record stays as it was")
                             if already else source)
        return report

    def batch_report_page(self, report: list) -> bytes:
        """What the batch did, file by file: added (and where the
        title came from), already here, or refused and why. The
        counts lead, so fifty files need no counting by eye."""
        counts = {status: sum(1 for row in report
                              if row["status"] == status)
                  for status in ("added", "already", "refused")}
        unnamed = sum(1 for row in report
                      if row["status"] == "added"
                      and not row.get("author", "").strip())
        words = {"added": self._t("added"),
                 "already": self._t("already here"),
                 "refused": self._t("refused")}
        rows = []
        for row in report:
            title = ""
            if row["title"] and row["work_id"]:
                title = (f' — <a href="/work/{quote(row["work_id"])}">'
                         f'{_esc(row["title"])}</a>')
            elif row["title"]:
                title = " — " + _esc(row["title"])
            rows.append(
                '<div class="work"><strong>'
                + _esc(row["filename"]) + "</strong> "
                + f'<span class="badge">{words[row["status"]]}</span>'
                + title
                + f'<div class="meta">{_esc(row["reason"])}</div></div>')
        body = (
            self._t("<h1>Your files, one by one</h1>")
            + "<p>" + self._tf(
                "{0} [[0:file|files]] added, {1} already here, "
                "{2} refused. Nothing refused was signed, and "
                "nothing already here was signed again.",
                self._num(counts["added"]),
                self._num(counts["already"]),
                self._num(counts["refused"])) + "</p>"
            + (("<p><strong>" + self._tf(
                    "{0} [[0:file entered|files entered]] without "
                    "an author, because neither the file nor the "
                    "batch named one.",
                    self._num(unnamed)) + "</strong> "
                + self._t(
                    "A signed record is not edited in place, so "
                    "next time type the author of all the files in "
                    "the batch form; for these, publishing a new "
                    "edition from each work's page is the way to "
                    "name one.") + "</p>") if unnamed else "")
            + "".join(rows)
            + '<p><a href="/shelf">' + self._t("Back to your shelf")
            + '</a> · <a href="/add">' + self._t("Add more files")
            + "</a></p>")
        return self._render(self._t("Your files, one by one"), body)

    def stash_pending_upload(self, fields: dict, filename: str,
                             data: bytes, kind: str) -> str:
        """Keep one non-book file for its confirmation, by a
        strong random name nothing else can guess -- the stocking
        steps' pattern. The typed fields ride with the bytes, so
        confirming loses neither the form nor the file; the store
        is few and expiring, and only the token-guarded Add form
        on this machine can put anything in it."""
        now = time.monotonic()
        with self._pending_upload_lock:
            self._pending_uploads = {
                name: kept for name, kept
                in self._pending_uploads.items() if kept[4] > now}
            while len(self._pending_uploads) >= MAX_PENDING_UPLOADS:
                oldest = min(self._pending_uploads,
                             key=lambda n: self._pending_uploads[n][4])
                del self._pending_uploads[oldest]
            name = secrets.token_urlsafe(32)
            while name in self._pending_uploads:
                name = secrets.token_urlsafe(32)
            self._pending_uploads[name] = (
                dict(fields), filename, data, kind,
                now + PENDING_UPLOAD_SECONDS)
        return name

    def _pending_upload(self, name: str, claim: bool = False):
        """One kept upload, or None. Claiming pops it before any
        work runs, so the same name can never add twice -- not
        from a second click, a replay, or two requests at the
        same moment. A name invented, expired, or already used
        all answer the same nothing."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,64}", name or ""):
            return None
        with self._pending_upload_lock:
            kept = (self._pending_uploads.pop(name, None) if claim
                    else self._pending_uploads.get(name))
            if kept is not None and kept[4] <= time.monotonic():
                self._pending_uploads.pop(name, None)
                return None
        return kept

    def non_book_confirmation_page(self, name: str,
                                   error: str = "") -> bytes | None:
        """The separate question a non-book file must answer.

        Nothing was added yet, and this page says so: what the
        file is (a program, an archive, another kind of file),
        that LIV cannot open it here and never runs it, that a
        download comes back as a plain ``.bin`` attachment, and
        that confirming signs it onto the shelf where other
        shelves may replicate it. Everything typed is shown back
        untouched, and only the ticked box -- not the button
        alone -- is the confirmation."""
        kept = self._pending_upload(name)
        if kept is None:
            return None
        fields, filename, data, kind, _expiry = kept
        suffix = ""
        if "." in filename:
            tail = filename.rsplit(".", 1)[1].lower()
            if tail.isalnum() and len(tail) <= 10:
                suffix = tail
        what = _non_book_what(kind)
        shown_name = "".join(
            char for char in filename[:200]
            if char.isprintable()) or self._t("the file you picked")
        rows = "".join(
            f"<div><strong>{_esc(self._t(label))}:</strong> "
            f"{_esc(fields.get(field, '').strip())}</div>"
            for field, label in (
                ("title", "Title"), ("author", "Author"),
                ("year", "Year"), ("language", "Language"),
                ("license", "License / rights"),
                ("tags", "Tags"))
            if fields.get(field, "").strip())
        # The file was named before a title was demanded, so
        # whoever still wants it may arrive here without one --
        # or without the license.  What is missing is asked on
        # this page, beside the file already kept, never by
        # sending the person back to pick the same file again.
        # What was typed is shown above and never re-asked.
        missing = "".join(
            f'<p><label>{_esc(self._t(label))}<br>'
            f'<input type="text" name="{field}" '
            f'maxlength="{MAX_TEXT_FIELD}" required></label></p>'
            for field, label in (
                ("title", "Title"),
                ("license", "License / rights"))
            if not fields.get(field, "").strip())
        if missing:
            missing = (
                self._t(
                    "<p>Only if you keep it: a file signed onto "
                    "your shelf still needs the words below, "
                    "because the record is your signed claim "
                    "about it. If you picked the wrong file, you "
                    "owe this page nothing — just go back.</p>")
                + missing)
        chosen_kind = dict(_KIND_CHOICES).get(
            fields.get("kind", "").strip(), "")
        if chosen_kind and fields.get("kind", "").strip():
            rows += (f"<div><strong>{_esc(self._t('Kind'))}:</strong> "
                     f"{_esc(self._t(chosen_kind))}</div>")
        body = (
            self._t("<h1>This is not a book format — keep it "
                    "anyway?</h1>")
            + (self._form_error(_esc(error)) if error else "")
            + "<p><strong>" + self._t(what) + "</strong> "
            + self._t(
                "Nothing was added yet. LIV cannot open this file "
                "here and never runs it; if you keep it, it is "
                "signed onto your shelf under its real format, "
                "other shelves may replicate it when the network "
                "is on, and downloading it brings back a plain "
                ".bin attachment, never a file that opens by "
                "itself. If you picked the wrong file, go back "
                "and pick the book instead — nothing is lost.")
            + "</p>"
            + '<div class="work"><div class="work-body">'
            + f'<div class="work-title">{_esc(shown_name)}</div>'
            + '<div class="meta">'
            + _esc(_format_words(self.lang, suffix))
            + " · " + _esc(display_size(self.lang, len(data)))
            + "</div>" + rows + "</div></div>"
            + self._t(
                "<p class=\"meta\">Everything you typed is above, "
                "untouched, and the file itself is kept on this "
                "machine for a few minutes so you do not have to "
                "pick it again.</p>")
            + '<form action="/add/confirm" method="post">'
            + f'<input type="hidden" name="token" '
              f'value="{self.form_token}">'
            + f'<input type="hidden" name="pending" '
              f'value="{_esc(name)}">'
            + missing
            + '<p><label><input type="checkbox" '
              'name="confirm_non_book" value="1" required> '
            + self._t(
                "I know this file is not a known book format and "
                "I want to keep it on my shelf anyway")
            + "</label></p>"
            + "<p><button type=\"submit\">"
            + self._t("Keep this file anyway")
            + "</button></p></form>"
            + '<p><a href="/add">'
            + self._t("Cancel — pick another file")
            + "</a></p>")
        return self._render(
            self._t("This is not a book format"), body)

    def pending_upload_gone_page(self) -> bytes:
        """A confirmation that no longer counts, in plain words."""
        body = (
            self._t("<h1>This step no longer counts</h1>")
            + self._t(
                "<p>The file kept for confirmation was already "
                "used, or it expired, so nothing was added now. "
                "If you still want it on your shelf, pick it "
                "again on the Add a book page.</p>")
            + '<p><a href="/add">'
            + self._t("Add a book") + "</a> · "
            + '<a href="/shelf">'
            + self._t("Back to your shelf") + "</a></p>")
        return self._render(self._t("This step no longer counts"),
                            body)

    def edition_form_values(self, work_id: str) -> tuple[dict, str]:
        """What the Write form starts from for a new edition.

        A revision starts from the work itself, never from a blank
        book: title, author, language, tags, the article kind, and
        the stated license all come over, and so does the current
        text when this shelf holds it as plain text or Markdown
        within the form's cap -- revising an article must not
        silently turn it into a book written from nothing, or
        restate its rights under the form's default license. When
        the text cannot come (another format, not held here, past
        the cap, or not readable as text), the kind and record
        still come and a plain notice says the box starts empty.
        The record chosen is this shelf's own when it signed one,
        else an article record over a book one, else the first.
        """
        records = self.node.records_for(work_id)
        if not records:
            return {}, ""
        own = self._curator_identity().public_key_hex
        record = next(
            (r for r in records if r.curator == own), None) or next(
            (r for r in records if getattr(r, "is_article", False)),
            records[0])
        values = {
            "title": record.title, "author": record.author,
            "language": record.language,
            "tags": ", ".join(record.tags),
            "kind": record.kind if record.kind in ARTICLE_KINDS else "",
            "edition_of": work_id,
        }
        if record.license in WRITE_LICENSES:
            values["license_choice"] = record.license
        elif record.license:
            values["license_custom"] = record.license
        text = ""
        if (record.format or "").lstrip(".").lower() in ("md", "txt") \
                and self.node.has_work(work_id):
            try:
                text = self.node.get_work(work_id).decode("utf-8")
            except (KeyError, IntegrityError, UnicodeDecodeError):
                text = ""
            if len(text) > MAX_WRITE_TEXT_CHARS:
                text = ""
        if text:
            values["text"] = text
            return values, ""
        return values, self._t(
            "LIV could not bring the earlier edition's text into "
            "this form (it is not held here as plain text within "
            "the form's size), so the text box starts empty. The "
            "kind, author, and license above are the earlier "
            "edition's; the earlier edition itself stays exactly "
            "as it was.")

    def write_page(self, error: str = "",
                   values: dict | None = None,
                   notice: str = "",
                   draft_saved_at: int = 0,
                   draft_corrupt: bool = False,
                   preview_html: str = "",
                   conflict=None) -> bytes:
        """The Write form: publish your own text as a work.

        Stage 3 of the writing space the owner asked for: the text
        becomes a real work through the identical ``add_work``
        path an uploaded book takes. A validation failure
        redisplays the form with the draft intact -- the reader
        never eats someone's writing. Publishing is not the only
        exit: a second button keeps a draft on this machine only
        (see drafts.py), reopening this page brings it back with
        the day it was kept, and discarding it asks first. Many
        named drafts coexist, previewing renders the identical
        safe Markdown a reader will see and keeps the draft as
        the same checkpoint, and no script runs here -- so there
        is honestly no autosave while typing, and the page says
        so instead of implying one.
        """
        v = dict(values or {})
        if not v.get("draft_stamp") and v.get("draft_id"):
            # A caller handing back exactly the kept draft (no
            # stamp of its own) opens that version; anything else
            # keeps its blank stamp and cannot overwrite unseen.
            kept = self.drafts.by_id(str(v["draft_id"]))
            if kept is not None and all(
                    v.get(name, "") == kept.values.get(name, "")
                    for name in DRAFT_FIELDS):
                v["draft_stamp"] = kept.stamp
        # The field is named "author" in every language; looking
        # it up translated left the Portuguese form blank.  A fresh
        # form carries the pen name this shelf already writes
        # under, or nothing: it used to prefill the raw
        # curator-<hash> pseudonym (minting a key on a mere page
        # view, besides), so whoever just clicked Publish was
        # signed onto every card as a hash.  "You (this shelf)" is
        # no byline either -- the record travels, and those words
        # mean nobody on another shelf.  A draft, an edition, or a
        # refused form keeps what it carried, blank included.
        if "author" not in v:
            v["author"] = self._pen_name()
        if "language" not in v:
            # A fresh form in a Portuguese interface starts in
            # Portuguese, visible and editable; a draft, an
            # edition, or a refused form keeps what it carried,
            # blank included.
            v["language"] = "pt" if self.lang == "pt-BR" else "en"
        license_choice = v.get("license_choice", "")
        # A new form marks CC BY and says why below; a kept draft
        # or edition keeps its own choice, and words of its own
        # preselect no list license the work never had.
        license_defaulted = (
            license_choice not in WRITE_LICENSES
            and not str(v.get("license_custom", "")).strip())
        if license_defaulted:
            license_choice = WRITE_LICENSES[0]
        license_options = "".join(
            "<p><label>"
            f"<input type=\"radio\" name=\"license_choice\" "
            f"value=\"{_esc(name)}\""
            f"{' checked' if name == license_choice else ''}> "
            f"{_esc(self._t(WRITE_LICENSE_LABELS[name]))}"
            "</label></p>"
            for name in WRITE_LICENSES)

        def field(name, label, size=40):
            return (
                f"<p><label>{label}<br>"
                f"<input type=\"text\" name=\"{name}\" size=\"{size}\" "
                f"maxlength=\"500\" value=\"{_esc(v.get(name, ''))}\">"
                "</label></p>")

        body = (
            self._t("<h1>Write</h1>")
            + (self._form_error(
                   f"{_esc(error)} "
                   + self._t("Your text is still below, untouched."),
                   focus=conflict is None)
               if error else "")
            + (f"<p>{_esc(notice)}</p>" if notice else "")
            + (self._t(
                "<p><strong>A draft file on this machine could not "
                "be read, so this page starts empty.</strong> Your "
                "shelf and its books are untouched; keeping a new "
                "draft replaces the damaged file.</p>")
               if draft_corrupt else "")
            + (self._conflict_choice(conflict, v)
               if conflict is not None else "")
            + ((
                "<p><strong>"
                + self._tf(
                    "Draft kept on this machine on {0} — not "
                    "published yet.", self._datetime(draft_saved_at))
                + "</strong> "
                + self._t("Kept only on this machine; never synced.")
                + "</p>"
                "<form action=\"/write/draft-discard\" "
                "method=\"post\">"
                f"<input type=\"hidden\" name=\"token\" "
                f"value=\"{self.form_token}\">"
                f"<input type=\"hidden\" name=\"edition_of\" "
                f"value=\"{_esc(v.get('edition_of', ''))}\">"
                f"<input type=\"hidden\" name=\"draft_id\" "
                f"value=\"{_esc(v.get('draft_id', ''))}\">"
                f"<input type=\"hidden\" name=\"draft_stamp\" "
                f"value=\"{_esc(v.get('draft_stamp', ''))}\">"
                "<p><button type=\"submit\">"
                + self._t("Discard draft")
                + "</button></p></form>")
               if draft_saved_at and conflict is None else "")
            + (self._drafts_list() if conflict is None else "")
            + ((self._t(
                    "<h2>Preview — this is how it will read</h2>")
                + self._t(
                    "<p class=\"meta\">Kept as a draft on this "
                    "machine just now; nothing is published yet. "
                    "Your words are still in the form below, to "
                    "change or publish.</p>")
                + (f"<h3>{_esc(v.get('title', '').strip())}</h3>"
                   if str(v.get("title", "")).strip() else "")
                + f'<article class="markdown">{preview_html}'
                  "</article>")
               if preview_html and conflict is None else "")
            + ("" if conflict is not None else self._t(
                "<p>Write a text and publish it onto your shelf. It "
                "becomes a work like any book here: stored by its "
                "content hash, catalogued with a record signed by "
                "your curator key, searchable, readable, and ready "
                "for other shelves to replicate. This publishes a "
                "work into the library — there is no feed, no "
                "subscription, and no server it is posted to.</p>")
            + self._t(
                "<p>Published works cannot be edited in place: "
                "changing the text makes a new work with a new "
                "hash, linked as a new edition of the old one, so "
                "every copy anyone already keeps stays exactly "
                "what it was.</p>")
            + self._t(
                "<p class=\"rights-note\"><strong>Your own text "
                "is yours to publish.</strong> Write what is yours "
                "and state your license below; a third party's "
                "work belongs here only if it is in the public "
                "domain — bring that file through "
                "<a href=\"/add\">Add a book</a> instead.</p>"))
            # Enter in a field must never publish: a published work
            # cannot be edited or erased, and Enter is the most
            # ordinary form gesture (hidden clients 0.21.0, where
            # it published a signed article by accident). The form
            # itself and its first button keep a draft; publishing
            # is one explicit click on its own button. In a
            # conflict the same form rescues the words as a new
            # draft instead of meeting the same 409.
            + ('<form id="write-form" action="/write/draft" '
               'method="post">'
               '<input type="hidden" name="draft_mode" value="new">'
               if conflict is not None else
               "<form action=\"/write/draft\" method=\"post\">")
            + f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            f"<input type=\"hidden\" name=\"draft_id\" "
            f"value=\"{_esc(v.get('draft_id', ''))}\">"
            f"<input type=\"hidden\" name=\"draft_stamp\" "
            f"value=\"{_esc(v.get('draft_stamp', ''))}\">"
            + field("title", self._t("Title"))
            + self._kind_select(v.get("kind", ""))
            + self._t(
                "<p class=\"meta\">Articles appear under their "
                "own tab, with a comment box below them that "
                "readers sign with their key. You read the "
                "comments on your articles in My articles.</p>")
            + self._published_audience_html()
            + field("author", self._t(
                "Author (your pen name — the name readers will "
                "see; LIV remembers it from what you publish)"))
            + field("language", self._t("Language (pt, en, es, fr…)"), size=12)
            + "<fieldset><legend>" + self._t("License / rights")
            + "</legend>"
            + (self._t(
                "<p class=\"meta\">On a new form, CC BY comes "
                "marked because it lets the text circulate with "
                "your name on it; change it if that is not what "
                "you want — nothing is signed until you "
                "publish.</p>") if license_defaulted else "")
            + license_options
            + self._t(
                "<p class=\"meta\">This choice is the rights "
                "claim signed with your work. A CC or CC0 "
                "permission already given to copies that "
                "travelled cannot be withdrawn later, and a "
                "license is not a technical lock: with the "
                "network on, shelves that sync with you can "
                "still copy the file — the license says what you "
                "allow, not what the software can stop.</p>")
            + self._t(
                "<p class=\"meta\">If you fill in your own "
                "license, the field below is what stays signed, "
                "instead of the marked option.</p>")
            + field("license_custom",
                    self._t("…or state your own license / rights"))
            + "</fieldset>"
            + field("tags", self._t("Tags, comma-separated"))
            + field("edition_of",
                    self._t("New edition of (work ID, optional)"), size=60)
            + "<p><label>"
            + self._tf(
                "Your text (plain text or Markdown, up to {0} "
                "characters)", self._num(MAX_WRITE_TEXT_CHARS))
            + "<br><textarea name=\"text\" rows=\"24\" cols=\"72\">"
            f"{_esc(v.get('text', ''))}</textarea></label></p>"
            + ("" if conflict is not None else self._t(
                "<details><summary>Formatting, if you want it"
                "</summary><p class=\"meta\">Plain words are "
                "fine. If you want formatting, these are enough: "
                "<code>**bold**</code>, <code>*italic*</code>, "
                "<code>## A heading</code> on its own line, "
                "<code>&gt; a quotation</code>, "
                "<code>- a list item</code>, and a blank line "
                "between paragraphs. Preview shows exactly how "
                "it will read before you publish.</p></details>"))
            # Only buttons that can work: in a conflict, publishing,
            # keeping over the newer version, and previewing would
            # each meet the same 409 again, so they are not offered
            # at all -- the rescue stands here too, for whoever
            # changed the words below before choosing.
            + (("<p>" + self._keep_as_new_button() + "</p>")
               if conflict is not None else
               ("<p><button type=\"submit\" "
                "formaction=\"/write/draft\">"
                + self._t("Keep a draft on this machine")
                + "</button> "
                "<button type=\"submit\" formaction=\"/write\">"
                + self._t("Publish on my shelf")
                + "</button> "
                "<button type=\"submit\" "
                "formaction=\"/write/preview\">"
                + self._t("Preview (also keeps the draft)")
                + "</button>"
                + ((" <button type=\"submit\" name=\"draft_mode\" "
                    "value=\"new\" formaction=\"/write/draft\">"
                    + self._t("Keep as a new draft") + "</button>")
                   if v.get("draft_id") else "")
                + "</p>"))
            + "</form>"
            + ("" if conflict is not None else self._t(
                "<p class=\"meta\">Pressing Enter in a field "
                "keeps a draft — it never publishes. Publishing "
                "happens only on the Publish button, and a "
                "published work cannot be edited or erased.</p>"))
            + ("" if conflict is not None else self._t(
                "<p class=\"meta\">Drafts stay only on this "
                "machine — never published, signed, or shared — "
                "and publishing clears only the draft you "
                "published; there is no autosave while you type: "
                "this page runs no script, so words typed since "
                "your last Keep or Preview are not on disk yet. "
                "Keep or preview whenever you pause.</p>")
            + self._t(
                "<p class=\"meta\">The license is your signed "
                "claim, and other shelves judge it for themselves. "
                "Rich formats (EPUB, PDF) enter through Add a book "
                "instead — your own work, or one in the public "
                "domain, there too.</p>"))
        )
        return self._render(
            self._t("Write — two versions to choose between")
            if conflict is not None else self._t("Write"), body)

    def _draft_moment(self, timestamp: int) -> str:
        """A draft's moment, seconds and all: the two versions of
        a conflict are often kept inside one minute, and a minute
        alone tells nobody which came when."""
        if not timestamp:
            return self._t("never")
        import datetime as _dt
        moment = _dt.datetime.fromtimestamp(timestamp)
        if self.lang == "pt-BR":
            return moment.strftime("%d/%m/%Y às %H:%M:%S")
        return moment.strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _draft_excerpt(text: object) -> tuple[str, int]:
        """How a draft starts and ends, and how many words it has.

        Both ends, because two versions of one text usually share
        their opening and part company later; the middle is never
        poured onto a page that only has to tell drafts apart.
        Control and direction-override characters are left out of
        the excerpt -- someone's words do not get to rearrange
        LIV's own page -- while the form keeps the words whole.
        The caller escapes; an excerpt is words, never markup.
        """
        words = str(text).split()
        flat = " ".join(words)
        if len(flat) > 230:
            flat = flat[:150].rstrip() + " … " + flat[-75:].lstrip()
        flat = "".join(
            char for char in flat
            if unicodedata.category(char)
            not in ("Cc", "Cf", "Zl", "Zp"))
        return flat, len(words)

    def _word_count(self, count: int) -> str:
        return self._tf("{0} [[0:word|words]]", self._num(count))

    def _keep_as_new_button(self, at_top: bool = False) -> str:
        """The conflict's one safe action, highlighted.

        At the top it names the form below as its own (plain HTML,
        no script), so the choice can be made where it is read,
        with whatever the form carries by then; it takes the
        focus, because an accidental Enter on it keeps both
        versions and loses nothing.
        """
        return (
            '<button class="primary" type="submit" '
            + ('form="write-form" ' if at_top else "")
            + 'name="draft_mode" value="new" '
              'formaction="/write/draft"'
            + (" autofocus" if at_top else "") + ">"
            + self._t("Keep as a new draft") + "</button>")

    def _conflict_choice(self, conflict, v: dict) -> str:
        """Two versions side by side, and only what can work.

        The page used to keep the stale stamp and offer Publish,
        Keep, and Preview before the rescue -- three buttons that
        could only answer the same 409, so a hurried person looped
        -- and showed nothing to choose by but a minute.  Now the
        submitted words and the kept version each stand with their
        title, moment, word count, and excerpt, keeping both is
        the highlighted action, and letting go of the submitted
        words is a link that says what it costs.  Nothing here
        overwrites anything; the form below still carries the
        submitted words and fields whole.
        """
        def version(heading: str, values: dict, moment: str) -> str:
            excerpt, count = self._draft_excerpt(
                values.get("text", ""))
            title = str(values.get("title", "")).strip() \
                or self._t("Untitled draft")
            return (
                f"<h3>{heading}</h3>"
                f"<p><strong>{_esc(title)}</strong> "
                f'<span class="meta">{_esc(moment)} · '
                f"{self._word_count(count)}</span></p>"
                + "<p>" + (_esc(excerpt) if excerpt
                           else self._t("No words yet.")) + "</p>")

        return (
            "<p role=\"alert\"><strong>"
            + self._t("Two versions, both safe.") + "</strong> "
            + self._tf(
                "The newer version, kept on {0}, is untouched. "
                "The words you just sent are in the form below, "
                "whole. To keep both, choose Keep as a new "
                "draft below first; then open whichever you "
                "want. Opening the newer version before that "
                "leaves the words below unsaved.",
                self._draft_moment(conflict.saved_at))
            + "</p>"
            + "<h2>" + self._t("Compare the two versions") + "</h2>"
            + version(
                self._t("The words you just sent"), v,
                self._tf("sent on {0} — not kept yet",
                         self._draft_moment(int(time.time()))))
            + version(
                self._t("The newer version, kept on this machine"),
                conflict.values,
                self._tf("kept on {0}",
                         self._draft_moment(conflict.saved_at)))
            + "<p>" + self._keep_as_new_button(at_top=True) + "</p>"
            + self._t(
                "<p class=\"meta\">Keeping your words as a new "
                "draft keeps both versions on this machine, and "
                "sending the same words again never makes a second "
                "copy. You can change the words or the fields in "
                "the form below first. Publishing, keeping over "
                "the newer version, and previewing are not offered "
                "here, because each of them would only meet this "
                "same choice again.</p>")
            + f'<p><a href="/write?draft={conflict.draft_id}">'
            + self._t("Let go of the words you just sent and open "
                      "the newer version")
            + "</a> — "
            + self._t("only the version kept on this machine stays; "
                      "LIV has no other copy of the words you just "
                      "sent.")
            + "</p>")

    def _drafts_list(self) -> str:
        """Every text in progress, one click away, tellable apart.

        Title and minute alone left same-titled drafts
        indistinguishable -- exactly the drafts a rescue makes --
        so each line also carries its word count and a short
        excerpt of how it starts and ends.  These are the writer's
        own drafts on their own machine, shown on this page only:
        still never signed, synced, bundled, gossiped, or searched.
        """
        drafts = self.drafts.all()
        if not drafts:
            return ""
        items = ""
        for draft in drafts:
            title = draft.values.get("title", "").strip() \
                or self._t("Untitled draft")
            excerpt, count = self._draft_excerpt(
                draft.values.get("text", ""))
            items += (
                f'<li><a href="/write?draft={draft.draft_id}">'
                f"{_esc(title)}</a>"
                + (self._t(" (new edition)") if draft.context
                   else "")
                + f' <span class="meta">'
                  f"{_esc(self._datetime(draft.saved_at))} · "
                  f"{self._word_count(count)}</span><br>"
                + (_esc(excerpt) if excerpt
                   else self._t("No words yet."))
                + "</li>")
        return (
            "<h2>" + self._t("Your drafts on this machine")
            + "</h2><ul>" + items + "</ul>"
            + '<p><a href="/write?new=1">'
            + self._t("Start another text") + "</a></p>")

    def _conflict(self, error: DraftConflict) -> DraftConflict:
        """One stale-tab refusal, in the reader's language."""
        return DraftConflict(self._t(
            "this draft changed after you opened it — a newer "
            "version is kept on this machine, so nothing was "
            "overwritten, published, or discarded"), error.draft)

    def _unknown_draft(self) -> DraftUnknown:
        return DraftUnknown(self._t(
            "that draft is not on this machine — it may have been "
            "discarded or published, or the link may be old. "
            "Nothing was kept or published from it; your words "
            "are still below, and the next click keeps or "
            "publishes them as a new text"))

    def write_refusal(self, error: ValueError,
                      fields: dict) -> tuple[bytes, int]:
        """A refused Write form, words whole, with its way on.

        A conflict is a 409 naming the newer draft beside the
        submitted words; an unknown identity comes back cleared,
        so the next click is visibly a new text instead of the
        same refusal forever.
        """
        if isinstance(error, DraftConflict):
            return self.write_page(
                error=str(error), values=fields,
                conflict=error.draft), 409
        if isinstance(error, DraftUnknown):
            fields = dict(fields, draft_id="", draft_stamp="")
        return self.write_page(error=str(error), values=fields), 400

    def save_draft(self, fields: dict):
        """Keep the Write form as a local draft (see drafts.py).

        A draft needs no title and passes no publication check --
        that is the point of it -- but the form's size caps still
        bind, and past one nothing is kept and nothing is cut:
        the writer gets the reason and their words back. Raises
        ValueError with a friendly reason, OSError when the disk
        refuses.
        """
        values = dict(fields)
        # The same line endings publication would store, so a
        # restored draft publishes as the text that was kept.
        values["text"] = values.get("text", "").replace(
            "\r\n", "\n").replace("\r", "\n")
        if not values["text"].strip() \
                and not values.get("title", "").strip():
            raise ValueError(self._t(
                "write something first — there is nothing to keep "
                "yet"))
        if len(values["text"]) > MAX_WRITE_TEXT_CHARS:
            raise ValueError(self._tf(
                "that text is {0} characters; a draft takes up to "
                "{1} — nothing was kept",
                self._num(len(values["text"])),
                self._num(MAX_WRITE_TEXT_CHARS)))
        if values.get("kind", "").strip() not in \
                ("",) + ARTICLE_KINDS:
            raise ValueError(self._t(
                "choose what you are publishing: a book, or an "
                "opinion, legal, or academic article"))
        values["kind"] = values.get("kind", "").strip()
        try:
            # "As a new draft" names no draft to update -- and gets
            # no pass around the exact-duplicate guard either, so
            # the rescue sent twice is one draft (see drafts.py).
            return self.drafts.save(
                values,
                "" if fields.get("draft_mode") == "new"
                else str(fields.get("draft_id", "")),
                expected_stamp=str(fields.get("draft_stamp", "")))
        except DraftConflict as error:
            raise self._conflict(error) from error
        except DraftUnknown as error:
            raise self._unknown_draft() from error
        except ValueError as error:
            if str(error) == "too many drafts":
                raise ValueError(self._tf(
                    "this machine already keeps {0} drafts — "
                    "publish or discard one first; nothing was "
                    "kept", self._num(MAX_DRAFTS))) from error
            if str(error) in ("draft text over the cap",
                              "draft fields over the cap"):
                raise ValueError(self._t(
                    "one of the short fields is too long — nothing "
                    "was kept; shorten it and keep the draft "
                    "again")) from error
            raise ValueError(self._t(str(error))) from error

    def discard_draft_page(self, context: str,
                           draft_id: str = "",
                           changed: bool = False) -> bytes | None:
        """Confirmation before a draft goes: it is the only copy.

        A published work can be brought back; unpublished words
        kept on one machine cannot, so discarding is never the
        one click beside the form -- this page shows what would
        go, and only its own button discards.
        """
        draft = self.drafts.by_id(draft_id) or (
            None if draft_id else self.drafts.get(context))
        if draft is None:
            return None
        context = draft.context
        title = draft.values.get("title", "").strip()
        preview = draft.values.get("text", "")[:300]
        body = (
            self._t("<h1>Discard this draft?</h1>")
            + (self._t(
                "<p role=\"alert\"><strong>This draft changed after "
                "that page was shown, so nothing was discarded."
                "</strong> This is the version kept now — discard "
                "it only if it is really the one you mean.</p>")
               if changed else "")
            + "<p><strong>"
            + self._tf(
                "Draft kept on this machine on {0} — not "
                "published yet.", self._datetime(draft.saved_at))
            + "</strong></p>"
            + (f"<p><strong>{_esc(title)}</strong></p>"
               if title else "")
            + (f"<p>{_esc(preview)}</p>" if preview else "")
            + self._t(
                "<p>This draft is only on this machine and was "
                "never published. Discarding it cannot be undone "
                "— there is no other copy.</p>")
            + "<form action=\"/write/draft-discard\" "
            "method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            f"<input type=\"hidden\" name=\"edition_of\" "
            f"value=\"{_esc(context)}\">"
            f"<input type=\"hidden\" name=\"draft_id\" "
            f"value=\"{draft.draft_id}\">"
            f"<input type=\"hidden\" name=\"draft_stamp\" "
            f"value=\"{draft.stamp}\">"
            "<input type=\"hidden\" name=\"confirm\" value=\"1\">"
            "<p><button type=\"submit\">"
            + self._t("Yes, discard the draft")
            + "</button></p></form>"
            + "<p><a href=\"/write"
            + (f"?edition_of={quote(context)}" if context else "")
            + "\">" + self._t("Keep writing") + "</a></p>"
        )
        return self._render(self._t("Discard draft"), body)

    def _clear_draft(self, context: str, text: str = "",
                     draft_id: str = "",
                     draft_stamp: str = "") -> None:
        """Publishing clears the draft that was published, and no
        other, best-effort: the work is already on the shelf, so
        a disk refusing the tidy-up must not turn a publication
        into a failure -- the draft simply shows again, to
        discard by hand."""
        try:
            self.drafts.discard_published(context, text, draft_id,
                                          draft_stamp)
        except OSError:
            pass

    def publish_text(self, fields: dict) -> tuple[str, bool]:
        """Publish a written text; ``(work_id, already_held)``.

        The identical ``node.add_work`` path the CLI ``add`` and
        the upload form take, with the text stored as Markdown so
        first-class reading and full-text search apply. Raises
        ValueError with a friendly reason; the caller redisplays
        the draft.
        """
        title = fields.get("title", "").strip()
        if not title:
            raise ValueError(self._t("give your text a title"))
        author = fields.get("author", "").strip()
        if not author:
            raise ValueError(self._t(
                "say who the author is — a pen name is fine, and "
                "it is the name readers will see, but LIV will "
                "not sign a work by an unknown author"))
        # Browsers submit textarea lines as CRLF; the work is the
        # text with plain LF lines, so the same writing hashes
        # the same from any browser.
        text = fields.get("text", "").replace("\r\n", "\n") \
            .replace("\r", "\n")
        if not text.strip():
            raise ValueError(self._t("write something first — the text is empty"))
        if len(text) > MAX_WRITE_TEXT_CHARS:
            raise ValueError(self._tf(
                "that text is {0} characters; the Write page "
                "takes up to {1}. Publish it as a file through "
                "Add a book instead — your own work belongs "
                "there in any format, as a book or an article",
                self._num(len(text)),
                self._num(MAX_WRITE_TEXT_CHARS)))
        edition_of = fields.get("edition_of", "").strip()
        if edition_of:
            if not is_valid_work_id(edition_of) or (
                    not self.node.records_for(edition_of)
                    and edition_of not in self.node.manifests):
                raise ValueError(self._t(
                    "that edition link names no work this shelf "
                    "knows; clear it, or paste the work ID from the "
                    "earlier edition's page"))
        kind = fields.get("kind", "").strip()
        if kind not in ("",) + ARTICLE_KINDS:
            raise ValueError(self._t(
                "choose what you are publishing: a book, or an "
                "opinion, legal, or academic article"))
        license_text = fields.get("license_custom", "").strip() or \
            fields.get("license_choice", "").strip()
        if license_text and license_text not in WRITE_LICENSES \
                and not fields.get("license_custom", "").strip():
            raise ValueError(self._t(
                "choose a license from the list, or state your own"))
        language = self._typed_language(fields.get("language", ""))
        # The stale tab is refused here too: publishing its old
        # words would sign the wrong text and clear the newer
        # draft.  Exactly the kept words are a refresh and pass.
        try:
            self.drafts.check_open(
                str(fields.get("draft_id", "")),
                str(fields.get("draft_stamp", "")),
                dict(fields, text=text, kind=kind,
                     edition_of=edition_of))
        except DraftConflict as error:
            raise self._conflict(error) from error
        except DraftUnknown as error:
            raise self._unknown_draft() from error
        data = text.encode("utf-8")
        with self._add_lock:
            work_id = work_id_for(data)
            if work_id == edition_of:
                raise ValueError(self._t(
                    "that text is identical to the edition it would "
                    "replace — change something, or publish it "
                    "without the edition link"))
            if self.node.has_work(work_id) \
                    and self.node.records_for(work_id):
                self._clear_draft(
                    edition_of, text,
                    str(fields.get("draft_id", "")),
                    str(fields.get("draft_stamp", "")))
                return work_id, True
            try:
                record = self.node.add_work(
                    data, self._curator_identity(), title=title,
                    author=author,
                    year=time.gmtime().tm_year,
                    language=language,
                    license=license_text,
                    tags=[t.strip() for t in
                          fields.get("tags", "").split(",")
                          if t.strip()],
                    format=".md", edition_of=edition_of, kind=kind,
                    provenance="Written in the LIV reader")
            except (OSError, ValueError) as error:
                raise ValueError(self._friendly(error)) from error
        self._clear_draft(edition_of, text,
                          str(fields.get("draft_id", "")),
                          str(fields.get("draft_stamp", "")))
        self.network.note_local_change()
        return record.work_id, False

    def add_note(self, work_id: str, fields: dict) -> None:
        """Sign a comment/review about a work with this shelf's
        curator key and keep it, ready to replicate. Raises
        ValueError with a friendly reason."""
        kind = fields.get("kind", "comment").strip() or "comment"
        rating_text = fields.get("rating", "").strip()
        if any(getattr(r, "is_article", False)
               for r in self.node.records_for(work_id)):
            # An article takes comments, not reviews with stars --
            # that is book vocabulary, and the form no longer asks.
            # A kind or rating that still arrives (an old tab, a
            # forged form) is dropped, never signed, and never a
            # refusal of words a person meant to post.
            kind, rating_text = "comment", ""
        rating = None
        if rating_text:
            try:
                rating = int(rating_text)
            except ValueError:
                raise ValueError(self._t("the rating must be 1 to 5 stars"))
            if not 1 <= rating <= 5:
                raise ValueError(self._t("the rating must be 1 to 5 stars"))
            kind = "review"
        with self._add_lock:
            self.node.publish_note(
                self._curator_identity(), work_id,
                fields.get("text", ""), kind=kind, rating=rating,
                submission_id=fields.get("submission_id", ""))

    def _follow_form(self, curator: str, return_to: str) -> str:
        """Follow/unfollow button for one curator key. Following
        is a local reader choice only — never published.

        This shelf's own key gets no Follow button anywhere this
        form appears (a note's byline, an article's byline, the
        curator page, the following list): you cannot follow
        yourself, and the server refuses it too. The one thing
        the own key may still show is Unfollow, so a self-follow
        stored before that guard existed can be undone here
        instead of being stuck forever."""
        following = self.node.is_following(curator)
        if self._is_own_key(curator) and not following:
            return ""
        action = "unfollow" if following else "follow"
        label = self._t("Unfollow") if following else self._t("Follow")
        badge = (" <strong>" + self._t("curator you follow") + "</strong>"
                 if following else "")
        return (
            f"{badge} <form action=\"/follow/{quote(curator)}\" "
            f"method=\"post\" style=\"display:inline\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            f"<input type=\"hidden\" name=\"action\" "
            f"value=\"{action}\">"
            f"<input type=\"hidden\" name=\"return_to\" "
            f"value=\"{_esc(return_to)}\">"
            f"<button type=\"submit\">{label}</button></form>")

    def my_articles_page(self) -> bytes:
        """The author's inbox: my articles and their comments.

        Built only from this shelf's key and what gossip has
        brought: articles this key signed, and signed comments
        other keys left on them, newest first, each linking
        back to its article. No account, no server, no feed --
        comments arrive when shelves meet, and this page shows
        what has arrived so far.
        """
        identity = self._curator_identity()
        articles = self.node.articles_by(identity.public_key_hex)
        comments = self.node.notes_on_articles_by(
            identity.public_key_hex)
        parts = [self._t("<h1>My articles</h1>"),
                 self._t(
                     "<p class=\"meta\">Articles signed with "
                     "this shelf's key, and the comments readers "
                     "left on them. Comments travel by gossip "
                     "like the catalog, so new ones appear here "
                     "as shelves meet — there is no account and "
                     "no server holding them for you.</p>"),
                 self._published_audience_html()]
        parts.append(self._t("<h2>Comments on my articles</h2>"))
        if not comments:
            parts.append(self._t(
                "<p class=\"meta\">No comments from readers "
                "yet. When someone comments and their shelf "
                "meets yours through the network, it shows up "
                "here.</p>"))
        titles = {}
        for record in articles:
            titles.setdefault(record.work_id, record.title)
        for note in comments:
            when = self._date(note.created_at) \
                if note.created_at else self._t("undated")
            label = (self._t("Review") if note.kind == "review"
                     else self._t("Comment"))
            stars = ""
            if note.rating:
                stars = " " + "★" * note.rating + "☆" * (5 - note.rating)
            paragraphs = "".join(
                f"<p>{_esc(block).replace(chr(10), '<br>')}</p>"
                for block in note.text.split("\n\n")
                if block.strip())
            parts.append(
                '<div class="work">'
                f'<div class="meta">{label}{stars} · '
                + _curator_link_html(
                    note.curator, note.curator_pseudonym,
                    self._own_curator_key(), self.lang)
                + f" · {when} "
                + self._t("on ")
                + f'<a href="/work/{quote(note.work_id)}#notes">'
                f"{_esc(titles.get(note.work_id, note.work_id))}"
                "</a>"
                + self._block_link(note.curator, note.work_id)
                + f"</div>{paragraphs}</div>")
        parts.append(self._t("<h2>My published articles</h2>"))
        if not articles:
            parts.append(self._t(
                "<p class=\"meta\">You have not published an "
                "article yet. <a href=\"/write\">Write one</a> "
                "— opinion, legal, or academic — and it appears "
                "under its tab on this shelf.</p>"))
        seen = set()
        for record in articles:
            if record.work_id in seen:
                continue
            seen.add(record.work_id)
            count = sum(1 for n in comments
                        if n.work_id == record.work_id)
            # The card above counts every comment, yours included;
            # this line used to count readers only, so one screen
            # said "1 comment" over "0 comments from readers" --
            # both true, together a riddle. When some are yours,
            # the line reconciles the card's total instead.
            total = self.node.comment_count(record.work_id)
            yours = max(0, total - count)
            line = (
                self._tf(
                    "{0} [[0:comment|comments]] in all: "
                    "{1} from readers, {2} yours.",
                    self._num(total), self._num(count),
                    self._num(yours))
                if yours else
                self._tf("{0} [[0:comment|comments]] from readers so far.",
                         self._num(count)))
            parts.append(
                _record_line(
                    self.node, record, self.lang,
                    available_on_network=self.network.running,
                    own_key=self._own_curator_key())
                + '<p class="meta">' + line + "</p>")
        return self._render(self._t("My articles"), "".join(parts))

    def following_page(self) -> bytes:
        """Curators you follow, their recent signed notes across
        works, and their current collections. Chronological by
        claimed date; no ranking, no engagement metrics."""
        import time as _time

        followed = sorted(self.node.followed_curators)
        parts = [self._t("<h1>Curators you follow</h1>"),
                 self._t("<p class=\"meta\">Following is your choice on this "
                 "shelf only — it is never published, signed, or "
                 "shared. Notes and collections from curators you "
                 "follow are shown first on each work and replicate "
                 "preferentially within the same budgets as "
                 "everyone else.</p>")]
        # The way back from a block lives one tap from here,
        # whether or not anyone is followed: a block with no
        # visible undo is how the old one-click block stranded
        # people.
        parts.append(
            '<p class="meta"><a href="/blocked">'
            + self._tf("Curators you blocked ({0})",
                       self._num(len(self.node.trust_list.blocked)))
            + "</a></p>")
        if not followed:
            parts.append(
                self._t("<p>You do not follow any curator yet. Open a "
                "curator's page — from a work's catalog line or a "
                "note's byline — and choose Follow.</p>"))
            return self._render(self._t("Curators you follow"), "".join(parts))
        parts.append(self._t("<h2>Following</h2>"))
        for key in followed:
            parts.append(
                "<div class=\"work\"><div class=\"meta\">"
                f"<a href=\"/curator/{quote(key)}\">"
                f"{_esc(pseudonym_for(key))}</a>"
                + self._follow_form(key, "/following")
                + "</div></div>")
        notes = self.node.followed_notes()
        parts.append(self._t("<h2>Recent notes from curators you follow</h2>"))
        if not notes:
            parts.append(self._t("<p class=\"meta\">No signed notes from "
                         "them on this shelf yet.</p>"))
        for note in notes:
            when = self._date(note.created_at) \
                if note.created_at else self._t("undated")
            records = self.node.records_for(note.work_id)
            title = records[0].title if records else note.work_id
            label = self._t("Review") if note.kind == "review" else self._t("Comment")
            stars = ""
            if note.rating:
                stars = " " + "★" * note.rating + "☆" * (5 - note.rating)
            paragraphs = "".join(
                f"<p>{_esc(block).replace(chr(10), '<br>')}</p>"
                for block in note.text.split("\n\n") if block.strip())
            parts.append(
                "<div class=\"work\">"
                f"<div class=\"meta\">{label}{stars} · "
                f"<a href=\"/curator/{quote(note.curator)}\">"
                f"{_esc(note.curator_pseudonym)}</a> · {when} "
                "" + self._t("(claimed date, signed note) · on ") + ""
                f"<a href=\"/work/{quote(note.work_id)}\">"
                f"{_esc(title)}</a></div>"
                f"{paragraphs}</div>")
        collections = self.node.followed_collections()
        parts.append(self._t("<h2>Collections from curators you follow</h2>"))
        if not collections:
            parts.append(self._t("<p class=\"meta\">No current collections "
                         "from them on this shelf yet.</p>"))
        for collection_id, collection in collections:
            parts.append(
                "<div class=\"work\">"
                f"<div class=\"meta\"><a href=\"/collection/"
                f"{quote(collection_id)}\">"
                f"{_esc(collection.name)}</a> · " + self._t("by") + " "
                f"<a href=\"/curator/{quote(collection.curator)}\">"
                f"{_esc(collection.curator_pseudonym)}</a></div></div>")
        return self._render(self._t("Curators you follow"), "".join(parts))

    def _like_html(self, work_id: str, return_to: str = "work",
                   return_part: int = 1) -> str:
        """The article like row, one rendering for the record page
        and the end of the reading alike: the same signed like, the
        same form token, one submission identity per rendering, and
        a return target the server allowlists (``work`` or
        ``read``), so reacting where you finished reading lands you
        back where you were."""
        likers = self.node.likers_for(work_id)
        # Asking never mints a key: reading an article must not
        # create one behind the reader's back (liking will).
        mine = self._own_curator_key()
        liked = bool(mine) and mine in likers
        # Your own article offers no like button, because the
        # server would only refuse it: a like from the key that
        # signed the article is not a reader's like and never
        # counts. The counters stay, with the reason in plain
        # words; the one button an own article may still show
        # undoes a self-like signed before that rule, so it is
        # never stranded.
        own = bool(mine) and mine in \
            self.node.article_signer_keys(work_id)
        old_own_like = own and self.node.signed_like(work_id, mine)
        form = ""
        if not own or old_own_like:
            form = (
                f'<form action="/like/{quote(work_id)}" '
                'method="post">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                f'<input type="hidden" name="liked" '
                f'value="{"0" if liked or old_own_like else "1"}">'
                f'<input type="hidden" name="submission_id" '
                f'value="{secrets.token_hex(16)}">'
                f'<input type="hidden" name="return_to" '
                f'value="{_esc(return_to)}">'
                f'<input type="hidden" name="return_part" '
                f'value="{return_part}">'
                '<button type="submit">'
                + self._t("♥ Undo your old like" if old_own_like
                          else "♥ Liked — undo" if liked
                          else "♥ Like this article")
                + "</button></form>")
        own_note = ""
        if own:
            own_note = self._t(
                "<p class=\"meta\">There is no like button for "
                "you here: this article was signed with this "
                "shelf's key, and a like from that key would not "
                "be a reader's like, so it never counts. "
                "The likes above are only readers'.</p>")
            if old_own_like:
                own_note += self._t(
                    "<p class=\"meta\">A like of yours from "
                    "before this rule is still signed on this "
                    "shelf. It is not in the count, and no signed "
                    "record is rewritten — undoing it above signs "
                    "the retraction, which is the honest way "
                    "back.</p>")
        return (
            '<div class="like-row">'
            + form
            + f'<span class="counters"><strong>{len(likers)}'
            "</strong> "
            + self._tf("[[0:like|likes]]", len(likers))
            + f" · <strong>{self.node.comment_count(work_id)}"
            + "</strong> "
            + self._tf("[[0:comment|comments]]",
                       self.node.comment_count(work_id))
            + "</span></div>"
            + own_note
            + self._t(
                "<p class=\"meta\">A like is signed with "
                "your shelf key, one per key, and travels by "
                "gossip like comments. Counts are what this "
                "shelf has seen — there is no global "
                "ranking.</p>"))

    def _notes_html(self, work_id: str, error: str = "",
                    values: dict | None = None,
                    return_to: str = "work", return_part: int = 1,
                    form_only: bool = False) -> str:
        """Signed comments/reviews about this work, and the form
        to write one. Notes are signed records replicated between
        shelves; there is no central moderation — this shelf shows
        what it kept, and curators you block are hidden."""
        import time as _time

        v = values or {}
        # ``form_only`` is the refused-comment page: the error and
        # the form are the page, not the tail of a long list.
        notes = [] if form_only else self.node.notes_for(work_id)
        is_article = any(
            getattr(r, "is_article", False)
            for r in self.node.records_for(work_id))
        parts = ['<section class="comments" id="notes">',
                 self._t("<h2>Comments</h2>" if is_article
                         else "<h2>Notes from readers</h2>")]
        # The error itself rides beside the form below, where the
        # person who just sent it is looking -- translated, an
        # alert, and the box focused again -- not at the top of a
        # long comment list they would have to hunt through.
        if not notes and not form_only:
            parts.append(
                self._t("<p class=\"meta\">No comments yet. "
                        "Yours can be the first — the author reads "
                        "them in My articles.</p>" if is_article else
                        "<p class=\"meta\">No signed notes about this work "
                        "on this shelf yet. Yours can be the first.</p>"))
        for note in notes:
            when = self._date(note.created_at) \
                if note.created_at else self._t("undated")
            label = self._t("Review") if note.kind == "review" else self._t("Comment")
            stars = ""
            if note.rating:
                stars = " " + "★" * note.rating + "☆" * (5 - note.rating)
            paragraphs = "".join(
                f"<p>{_esc(block).replace(chr(10), '<br>')}</p>"
                for block in note.text.split("\n\n") if block.strip())
            parts.append(
                "<div class=\"work\">"
                f"<div class=\"meta\">{label}{stars} · "
                + _curator_link_html(
                    note.curator, note.curator_pseudonym,
                    self._own_curator_key(), self.lang)
                + f" · {when} "
                "" + self._t("(claimed date, signed note)") + ""
                + self._follow_form(note.curator,
                                    f"/work/{work_id}")
                + self._block_link(note.curator, work_id)
                + "</div>"
                f"{paragraphs}</div>")
        kind = v.get("kind", "comment")
        rating = v.get("rating", "")
        kind_options = "".join(
            f"<option value=\"{k}\""
            f"{' selected' if kind == k else ''}>"
            f"{self._t(k.capitalize())}</option>"
            for k in ("comment", "review"))
        rating_options = self._t("<option value=\"\">no rating</option>") + "".join(
            f"<option value=\"{r}\""
            f"{' selected' if rating == str(r) else ''}>"
            f"{'★' * r}</option>"
            for r in range(1, 6))
        parts.append(
            '<div class="comment-box">'
            + self._t("<h3>Leave a comment</h3>" if is_article
                      else "<h3>Write a note</h3>")
            + self._t(
                "<p class=\"meta\">Signed with this shelf's "
                "curator key and replicated to other shelves like "
                "the catalog. There is no central moderation: each "
                "reader follows and blocks curators for "
                "themselves.</p>")
            + self._t(
                "<p class=\"meta\"><strong>Before you sign:</strong> "
                "once this has travelled to another shelf it cannot "
                "be called back, so there is no delete or edit "
                "button. With the network off it stays only here; "
                "if you connect, shelves that sync with you may "
                "copy it. Read it once more before posting.</p>")
            + (f'<p role="alert" id="notes-error"><strong>'
               f"{self._t('That note did not post:')}</strong> "
               f"{_esc(error)}</p>" if error else "")
            + f"<form action=\"/note/{quote(work_id)}\" "
            "method=\"post\">"
            f"<input type=\"hidden\" name=\"token\" "
            f"value=\"{self.form_token}\">"
            # One identity per rendering of this form: a double
            # click or a resend carries the same one, and the
            # server signs the submission once (node.py).
            f"<input type=\"hidden\" name=\"submission_id\" "
            f"value=\"{secrets.token_hex(16)}\">"
            f"<input type=\"hidden\" name=\"return_to\" "
            f"value=\"{_esc(return_to)}\">"
            f"<input type=\"hidden\" name=\"return_part\" "
            f"value=\"{return_part}\">"
            # An article comment is text and a button: kind, review
            # and stars are book vocabulary, and they stay on books
            # (the server drops them on an article either way).
            + ("" if is_article else
               f"<p><label>{self._t('Kind')} "
               f"<select name=\"kind\">{kind_options}"
               "</select></label> "
               f"<label>{self._t('Rating')} "
               f"<select name=\"rating\">"
               f"{rating_options}</select></label></p>")
            + self._t("<p><label>Your comment<br>" if is_article
                      else "<p><label>Your note<br>")
            + f"<textarea name=\"text\" rows=\"6\" cols=\"60\" "
            f"maxlength=\"{MAX_NOTE_TEXT}\" required"
            + (' autofocus aria-describedby="notes-error"'
               if error else "") + ">"
            f"{_esc(v.get('text', ''))}</textarea></label></p>"
            + self._t("<p><button type=\"submit\">Sign and post "
                      "comment</button></p></form>" if is_article else
                      "<p><button type=\"submit\">Sign and post "
                      "note</button></p></form>")
            + "</div></section>")
        return "".join(parts)

    def note_error_page(self, work_id: str, message: str,
                        values: dict | None = None,
                        return_to: str = "work",
                        return_part: int = 1) -> bytes:
        """A refused comment, as a page a person can use.

        The error used to ride at the very end of the whole record
        page -- record, progress, collections, every comment -- so
        the person who just sent an empty comment landed at the top
        of a long page with nothing saying what happened. Here the
        error and its own form, words still in it, are the page,
        with the way back beside them. Nothing was signed."""
        records = self.node.records_for(work_id)
        title = records[0].title if records else work_id
        readable = (self.node.has_work(work_id) and any(
            r.format in _READABLE_FORMATS for r in records))
        back = (f'<a href="/read/{quote(work_id)}">'
                + self._t("Back to the reading") + "</a> · "
                if readable else "")
        body = (
            f"<h1>{_esc(title)}</h1>"
            + self._notes_html(work_id, message, values,
                               return_to=return_to,
                               return_part=return_part,
                               form_only=True)
            + '<p class="meta">' + back
            + f'<a href="/work/{quote(work_id)}">'
            + self._t("About this work") + "</a> · "
            + '<a href="/shelf">' + self._t("Back to your shelf")
            + "</a></p>")
        return self._render(title, body)

    def _block_link(self, curator: str, work_id: str) -> str:
        """The way to block one commenter's key, never the block
        itself.

        Local moderation: their records, collections and notes
        are purged here and refused on future syncs; other
        shelves decide for themselves. Never published. This used
        to be a one-click POST beside every comment — including
        the reader's own, where one click purged their whole
        signed catalog with no confirmation and no way back in
        the interface. Now this shelf's own key gets no link at
        all, and everyone else's leads to a confirmation screen
        that says exactly what leaves, before anything happens."""
        if self._is_own_key(curator):
            return ""
        return (
            f' <a href="/block/{quote(curator)}'
            f'?work={quote(work_id)}">'
            f'{self._t("Block")}</a>')

    @staticmethod
    def _block_return(work_id: str) -> str:
        """Where blocking came from: one work this shelf knows how
        to name, or the following page. Never query text trusted
        as a path."""
        return (f"/work/{quote(work_id)}"
                if is_valid_work_id(work_id) else "/following")

    def block_page(self, curator: str, work_id: str = "",
                   error: str = "") -> bytes:
        """The confirmation step: who would be blocked, exactly
        what leaves this shelf and what stays, and how to undo
        it, before anything happens. Looking at this page blocks
        nothing; only the token-guarded, confirmed POST does.
        This shelf's own key is explained, never offered, and a
        key already blocked points at the way back instead."""
        key = curator.strip().lower()
        pseudonym = pseudonym_for(key)
        back = self._block_return(work_id)
        parts = [self._t("<h1>Block this curator?</h1>"),
                 f"<p><strong>{_esc(pseudonym)}</strong></p>",
                 f"<p class=\"meta\">{self._t('Curator key:')} "
                 f"<code>{_esc(key)}</code></p>"]
        if self._is_own_key(key):
            parts.append(self._t(
                "<p>That is <strong>this shelf's own curator "
                "key</strong> — the key that signs your articles, "
                "books and comments here. Blocking it would purge "
                "your own catalog, so this shelf refuses, and "
                "nothing was changed.</p>"))
            parts.append(f'<p><a href="{back}">'
                         + self._t("Back") + "</a></p>")
            return self._render(self._t("Block this curator?"),
                                "".join(parts))
        preview = self.node.block_curator_preview(key)
        if preview["blocked"]:
            parts.append(self._t(
                "<p>This curator is already blocked on this "
                "shelf, so there is nothing new to block. You can "
                "see the block — and undo it — in "
                "<a href=\"/blocked\">Curators you blocked</a>.</p>"))
            parts.append(f'<p><a href="{back}">'
                         + self._t("Back") + "</a></p>")
            return self._render(self._t("Block this curator?"),
                                "".join(parts))
        if error:
            parts.append(f"<p><strong>{_esc(error)}</strong></p>")
        parts.append(
            "<p>" + self._tf(
                "Right now, blocking removes from this shelf's "
                "catalog {0} [[0:catalog record|catalog records]] "
                "signed by this key, {1} "
                "[[1:collection|collections]] and {2} "
                "[[2:signed note|signed notes]] (comments, "
                "reviews and likes, including likes withdrawn). "
                "{3} [[3:work|works]] [[3:leaves|leave]] this "
                "shelf's catalog, because no other curator's "
                "record names [[3:it|them]] here.",
                self._num(preview["records"]),
                self._num(preview["collections"]),
                self._num(preview["notes"]),
                self._num(preview["works_leaving"]))
            + "</p>")
        if preview["copies_kept"]:
            parts.append(
                "<p>" + self._tf(
                    "{0} [[0:complete copy|complete copies]] "
                    "already on this computer [[0:stays|stay]] on "
                    "the disk — blocking erases no book bytes — "
                    "but without a catalog record "
                    "[[0:it does|they do]] not show on your shelf "
                    "listings.",
                    self._num(preview["copies_kept"]))
                + "</p>")
        else:
            parts.append(self._t(
                "<p>Blocking erases no complete book copy on "
                "this computer.</p>"))
        if preview["pending_dropped"]:
            parts.append(
                "<p>" + self._tf(
                    "{0} unfinished [[0:download|downloads]] "
                    "that no remaining record vouches for will be "
                    "dropped, with the pieces only "
                    "[[0:it was|they were]] holding.",
                    self._num(preview["pending_dropped"]))
                + "</p>")
        if preview["following"]:
            parts.append(self._t(
                "<p>You follow this curator; blocking ends that "
                "too.</p>"))
        parts.append(self._t(
            "<p>Works another curator also catalogued stay, "
            "under that curator's record. This is local to this "
            "shelf only: no other shelf is touched, nothing is "
            "published, and later syncs and imports here refuse "
            "this key's material. It blocks a key, not a person "
            "— the same person can mint a new key.</p>"))
        parts.append(self._t(
            "<p>You can undo the block any time in "
            "<a href=\"/blocked\">Curators you blocked</a>, but "
            "unblocking does not bring the removed material back "
            "by itself: it only returns if a future sync or "
            "import finds a shelf that still has it. With the "
            "network off, nothing returns.</p>"))
        parts.append(
            f'<form action="/block/{quote(key)}" '
            'method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            '<input type="hidden" name="confirmed" value="1">'
            f'<input type="hidden" name="return_to" '
            f'value="{_esc(back)}">'
            '<button type="submit">'
            + self._t("Yes, block this curator")
            + "</button></form>")
        parts.append(
            f'<p><a href="{back}">'
            + self._t("Cancel — keep this curator") + "</a></p>")
        return self._render(self._t("Block this curator?"),
                            "".join(parts))

    def blocked_page(self, page: int = 1,
                     error: str = "") -> bytes:
        """Every curator blocked here, each with its way back.

        Paged like every other listing — a trust list can hold
        10,000 keys. This shelf's own key, blocked before the
        reader learned to refuse that, is named as its own and
        offered the same Unblock: the victim of the old one-click
        block recovers here, in the interface, with no terminal.
        What unblocking does not do is said plainly: purged
        material returns only from a future sync or import that
        finds it somewhere, never by itself."""
        parts = [self._t("<h1>Curators you blocked</h1>")]
        if error:
            parts.append(
                "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed; ", _esc(error))
                + "<a href=\"/blocked\">"
                + self._t(
                    "go to the first page of the blocked curators")
                + "</a>.</p>")
            return self._render(self._t("Curators you blocked"),
                                "".join(parts))
        blocked = sorted(self.node.trust_list.blocked)
        if not blocked:
            parts.append(self._t(
                "<p>You have not blocked any curator. Blocking a "
                "curator is local to this shelf — their records, "
                "collections and notes leave this catalog, no "
                "other shelf is touched — and anyone you block "
                "would wait here, where you can undo it.</p>"))
        else:
            parts.append(self._t(
                "<p class=\"meta\">These keys are refused on this "
                "shelf: later syncs and imports do not accept "
                "their material here, and no other shelf is "
                "affected. Unblocking lets this shelf accept a "
                "key again, but the material removed when you "
                "blocked it does not come back by itself — it "
                "only returns if a future sync or import finds a "
                "shelf that still has it. With the network off, "
                "nothing returns.</p>"))
            last_page = max(1, -(-len(blocked) // MAX_RESULTS))
            page = min(max(page, 1), last_page)
            start = (page - 1) * MAX_RESULTS
            shown = blocked[start:start + MAX_RESULTS]
            pager = ""
            if last_page > 1:
                parts.append(
                    "<p class=\"meta\">" + self._tf(
                        "Showing {0}–{1} of {2} blocked "
                        "[[2:curator|curators]] (page {3} of {4}).",
                        self._num(start + 1),
                        self._num(start + len(shown)),
                        self._num(len(blocked)), page, last_page)
                    + "</p>")
                links = []
                if page > 1:
                    links.append(
                        f"<a href=\"/blocked?page={page - 1}\">"
                        + self._t("Previous page") + "</a>")
                if page < last_page:
                    links.append(
                        f"<a href=\"/blocked?page={page + 1}\">"
                        + self._t("Next page") + "</a>")
                pager = ("<p class=\"meta\">"
                         + " · ".join(links) + "</p>")
            for key in shown:
                own = (
                    " · " + self._t(
                        "<strong>this shelf's own key</strong> — "
                        "it should not be blocked; unblock it so "
                        "this shelf accepts your own material "
                        "again")
                    if self._is_own_key(key) else "")
                parts.append(
                    '<div class="work"><div class="meta">'
                    f"<strong>{_esc(pseudonym_for(key))}</strong>"
                    f"{own}<br><code>{_esc(key)}</code></div>"
                    f'<form action="/unblock/{quote(key)}" '
                    'method="post">'
                    f'<input type="hidden" name="token" '
                    f'value="{self.form_token}">'
                    f'<input type="hidden" name="page" '
                    f'value="{page}">'
                    '<button type="submit">'
                    + self._t("Unblock")
                    + "</button></form></div>")
            parts.append(pager)
        parts.append('<p><a href="/following">'
                     + self._t("Curators you follow") + "</a></p>")
        return self._render(self._t("Curators you blocked"),
                            "".join(parts))

    def _grouped_books(self, catalog, records) -> str:
        """Book cards under labelled shelf headings with counts."""
        if not records:
            return ""
        totals = {}
        for record in catalog:
            group = _shelf_group(self.node, record)
            totals[group] = totals.get(group, 0) + 1
        labels = dict(SHELF_GROUPS)
        parts = []
        current = None
        for record in records:
            group = _shelf_group(self.node, record)
            if group != current:
                current = group
                parts.append(
                    f'<h3 class="shelf-group">'
                    f'{_esc(self._t(labels[group]))}'
                    f'<span class="count">'
                    f'{self._num(totals[group])}</span></h3>')
            parts.append(_record_line(
                self.node, record, self.display.language,
                available_on_network=self.network.running,
                own_key=self._own_curator_key(),
                # Under the labelled shelf's own heading.
                heading_level=4))
        return "".join(parts)

    # -- showcase (vitrine) --------------------------------------
    def vitrine_page(self) -> bytes:
        """The home screen: the showcase first, shelves one tap away.

        The software always opens here. The featured book leads,
        then obvious navigation to the labelled shelves and the
        article tabs, with counts this shelf can honestly state.
        """
        stats = self.node.stats()
        stocking = self._stocking_strip()
        body = (
            self._t("<h1>Showcase</h1>")
            + "<p class=\"meta\">"
            + self._tf(
                "{0} [[0:work|works]] held here, {1} catalog [[1:record|records]]. "
                "Search runs locally; nothing leaves this "
                "machine unless you connect to the network.",
                self._num(stats["works_held"]),
                self._num(stats["records"]))
            + "</p>"
            + self._network_strip()
            + stocking
            + (self._first_run_guide()
               if not self.node.manifests and not stocking else "")
            # A book in hand beats the showcase: opening the LIV
            # mid-novel lands one click from the saved chapter,
            # not on a hunt through the shelf. Nothing in
            # progress, nothing shown.
            + self._continue_reading(limit=5)[0]
            + self._showcase_html()
            + self._search_form_if_works()
            + _kind_tabs(self.node, "", self.display.language)
            + self._t(
                "<p class=\"meta\">Open a shelf above: books "
                "organised as public-domain classics, your own "
                "shelf, and what the network can bring; articles "
                "by kind, highlighted by likes and comments. "
                "New public-domain books arrive through "
                "<a href=\"/channel\">Check for new books</a>; "
                "the opt-in network lives on the "
                "<a href=\"/network\">network page</a>.</p>"))
        return self._render(self._t("LIV — Library"), body)

    def _showcase_html(self) -> str:
        consent = ""
        held = None
        for record in self.node.records.values():
            if record.title == SHOWCASE_TITLE and \
                    self.node.has_work(record.work_id):
                held = record
                break
        if held is not None:
            read = (f'<a class="work-action" '
                    f'href="/read/{quote(held.work_id)}">'
                    f'{self._t("Read now")}</a>')
        else:
            read = (
                '<form action="/showcase/read" method="post">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                f'<button type="submit">{self._t("Read now")}'
                "</button></form>")
            # This click stocks the starter works too, signed
            # with this shelf's key like the button that says so
            # at length; a shorter door is no excuse for silence
            # about whose key signs. And the words stand BEFORE
            # the button in the document, not after it: whoever
            # walks by Tab or screen reader used to meet -- and
            # could press -- "Read now" before ever hearing what
            # the first press signs (hidden clients, 2026-12-18).
            consent = self._t(
                "<p class=\"meta\">The first time, the starter "
                "works come with it — signed with this shelf's "
                "own key, even though you did not check these "
                "editions yourself.</p>")
        return (
            '<section class="showcase">'
            '<figure style="margin:0">'
            f'<img src="/showcase/machado.jpg" '
            f'alt="{_esc(SHOWCASE_AUTHOR)}">'
            f'<figcaption class="credit">'
            f'{_esc(self._t(PORTRAIT_CREDIT))}</figcaption>'
            "</figure>"
            '<div class="showcase-body">'
            f'<p class="kicker">{self._t("Showcase")}</p>'
            f"<h2>{_esc(SHOWCASE_TITLE)}</h2>"
            f'<p class="meta">{_esc(SHOWCASE_AUTHOR)} · '
            f"{SHOWCASE_YEAR} · "
            f'{self._t("public domain")}</p>'
            + self._t(
                "<p>Joaquim Maria Machado de Assis (1839–1908) "
                "was born poor in Rio de Janeiro, learned "
                "languages almost alone, and became the greatest "
                "writer Brazil has produced — the quiet, ironic "
                "chronicler of a society that smiled while it "
                "rotted. He founded the Brazilian Academy of "
                "Letters and wrote sentences that still cut "
                "like a scalpel wrapped in silk.</p>")
            + self._t(
                "<p><em>Memórias Póstumas de Brás Cubas</em> is "
                "told by a dead man. Brás Cubas, having died, "
                "decides to narrate his life with nothing left "
                "to lose: the loves that failed, the ambition "
                "that shrank, the famous plaster that never "
                "cured anything. Chapters last a page, a "
                "paragraph, a single line — and the reader is "
                "teased, warned and flattered by name. It is "
                "funny, cruel and strangely tender, and it "
                "changed Brazilian literature forever.</p>")
            + consent
            + '<div class="actions">' + read
            + f'<a class="work-action" href="/showcase/book.epub" '
              f'download>{self._t("Download EPUB")}</a>'
            + "</div></div></section>")

    def held_showcase_work_id(self) -> str | None:
        """The showcase book already here, or nothing. Looking
        only, so a click with no work to do is never shown a wait
        that is not happening."""
        for record in self.node.records.values():
            if record.title == SHOWCASE_TITLE and \
                    self.node.has_work(record.work_id):
                return record.work_id
        return None

    def showcase_read_work_id(self, progress=None) -> str:
        """Shelve the bundled showcase book if needed; its ID."""
        held = self.held_showcase_work_id()
        if held is not None:
            return held
        # A removed showcase book comes back alone: clicking Read
        # on the showcase must not reseed every classic the reader
        # took off the shelf on purpose.
        for record in self.node.records.values():
            if record.title == SHOWCASE_TITLE and \
                    restore_starter_work(self.node, record.work_id):
                self.network.note_local_change()
                return record.work_id
        # Clicking Read is consent for this one book, even when
        # its removal outlived its catalog record (so the restore
        # above had nothing to restore under); every other removed
        # classic stays removed.
        showcase_id = starter_work_id_for_title(SHOWCASE_TITLE)
        if showcase_id:
            self.node.declined.discard(showcase_id)
        self.seed_starter_works(progress=progress)
        for record in self.node.records.values():
            if record.title == SHOWCASE_TITLE and \
                    self.node.has_work(record.work_id):
                return record.work_id
        raise ValueError("the showcase book could not be shelved")

    # -- collection channel --------------------------------------
    def channel_page(self, error: str = "",
                     notice: str = "") -> bytes:
        books = getattr(self, "_channel_books", None)
        auto = bool(getattr(self.network.settings,
                            "channel_auto", False))
        parts = [self._t("<h1>Check for new books</h1>")]
        parts.append(self._t(
            "<p class=\"meta\">New public-domain books enter a "
            "signed catalog published with the site. Checking "
            "downloads that one signed file, verifies its "
            "signature before trusting it, and shows what is new "
            "for your shelf. Each book then downloads only when "
            "you confirm, and only if its bytes match the signed "
            "hash. There is no account and no central server: "
            "the catalog is a signed file any mirror can carry. "
            "If you never check, nothing arrives. With the "
            "opt-in network on, the catalog is also checked once "
            "per sync round and new books are listed here; "
            "downloading stays your click unless you switch on "
            "automatic download below.</p>"))
        if error:
            parts.append(self._form_error(_esc(error)))
        if notice:
            parts.append("<p><strong>" + _esc(notice) + "</strong></p>")
        parts.append(
            '<form action="/channel/check" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            f'<p><button type="submit">'
            f'{self._t("Check for new books")}</button></p></form>')
        parts.append(
            '<form action="/channel/options" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            f'<p><label><input type="checkbox" name="channel_auto" '
            f'value="1"{" checked" if auto else ""}> '
            + self._t("Download new catalog classics automatically "
                      "while the network is on")
            + '</label></p>'
            f'<p><button type="submit">{self._t("Save")}</button>'
            "</p></form>")
        if books is not None:
            fresh = new_books(self.node, books)
            if not fresh:
                parts.append(self._t(
                    "<p>Your shelf already holds every book in "
                    "the signed catalog. Nothing new.</p>"))
            else:
                parts.append(
                    "<h2>" + self._tf(
                        "{0} new [[0:book|books]] in the catalog",
                        self._num(len(fresh))) + "</h2>")
                for book in fresh:
                    # The one size formatter, so a book is not
                    # 1900 KB here and 1,9 MB on its own page.
                    size = display_size(self.lang, book.size)
                    parts.append(
                        '<div class="work work-card"><div '
                        'class="work-body">'
                        f'<h3 class="work-title">'
                        f'{_esc(book.title)}</h3>'
                        '<div class="meta">'
                        + _esc(" · ".join(part for part in (
                            book.author,
                            _display_year(self.lang, book.year),
                            size, book.format) if part))
                        + '</div>'
                        '<form action="/channel/download" '
                        'method="post">'
                        f'<input type="hidden" name="token" '
                        f'value="{self.form_token}">'
                        f'<input type="hidden" name="sha256" '
                        f'value="{_esc(book.sha256)}">'
                        f'<button type="submit">'
                        f'{self._t("Download verified copy")}'
                        "</button></form></div></div>")
        return self._render(self._t("New books"), "".join(parts))

    def channel_check(self) -> list:
        # A mirror address may be configured by environment;
        # the signature pin is the same either way.
        import os
        url = os.environ.get("CYPHERLIBRARY_CHANNEL_URL",
                             DEFAULT_CHANNEL_URL)
        self._channel_url = url
        books = check_channel(url)
        self._channel_books = books
        return books

    def channel_download(self, sha256: str) -> dict:
        books = getattr(self, "_channel_books", None)
        if books is None:
            books = self.channel_check()
        for book in books:
            if book.sha256 == sha256:
                with self._add_lock:
                    report = download_book(
                        self.node, self._curator_identity(), book,
                        getattr(self, "_channel_url",
                                DEFAULT_CHANNEL_URL))
                self.network.note_local_change()
                return report
        raise ChannelError(
            "that book is not in the signed catalog this shelf "
            "checked; check again and pick from the list")

    def _article_tab_theory(self, sort: str) -> str:
        """One line on an article tab, the theory folded under it.

        The tab used to open with two long paragraphs -- relevance,
        free keys, how articles travel -- before the first card or
        even the "none yet", with one article or with none. Honest,
        but a manual where a shelf should be: the same words stay,
        whole, one click open, and the line above them still says
        the one thing a hurried reader needs."""
        return (
            self._t("<p class=\"meta\">Articles travel shelf to "
                    "shelf, and this order is your shelf's view — "
                    "there is no global ranking.</p>")
            + "<details><summary>" + self._t("How this works")
            + "</summary>"
            + (self._t(
                "<p class=\"meta\">Relevance counts likes "
                "and comments this shelf has seen, with "
                "curators you follow weighing more, older "
                "pieces fading with time; pieces with no "
                "likes or comments yet simply come newest "
                "first. There is no global ranking: keys "
                "are free to mint, so counts can be inflated "
                "elsewhere — this order is your shelf's "
                "view, not a verdict.</p>")
               if sort == "relevance" else "")
            + (self._t(
                "<p class=\"meta\">A comment signed by the key "
                "that signed the article still shows and still "
                "counts as a comment, but it does not lift the "
                "article here — answering your own readers is "
                "not evidence readers came. Only signer keys this "
                "shelf knows from the signed records can be "
                "recognised; a second key is a stranger to it.</p>")
               if sort == "relevance" else "")
            + self._t(
                "<p class=\"meta\">Articles travel like books: "
                "the catalog record spreads by gossip so everyone "
                "sees the article exists, and the text downloads "
                "from whoever is online holding it. If only the "
                "author holds it and goes offline, it waits in "
                "the catalog until a copy returns — download or "
                "follow the author and your shelf becomes a new "
                "source.</p>")
            + "</details>")

    def home(self, page: int = 1, error: str = "",
             reading_page: int = 1,
             reading_error: str = "",
             starter_notice: bool = False,
             starter_skipped_removed: int = 0,
             starter_error: str = "",
             kind: str = "", sort: str = "",
             want_page: int = 1, want_error: str = "",
             finished_page: int = 1,
             finished_error: str = "") -> bytes:
        if kind not in KIND_TABS:
            kind = ""
        # Article tabs highlight by relevance by default (likes
        # and comments, decayed); books stay alphabetical, and
        # either can be flipped explicitly.
        # Books can be ordered by the person, not only by address:
        # author (the grouped shelf, the default), title, the
        # year the record states, or newest in the catalog -- so a
        # book just imported is findable instead of lost among
        # thirty classics. Relevance stays reachable by address.
        if sort not in (("relevance", "recent", "title") if kind
                        else ("author", "title", "year", "recent",
                              "relevance")):
            sort = "relevance" if kind else "author"
        if error:
            body = (self._t("<h1>Your shelf</h1>")
                    + self._search_form_if_works()
                    + "<p>" + self._tf(
                        "That page number does not work: {0}. "
                        "Nothing was listed; ", _esc(error))
                    + "<a href=\"/shelf\">"
                    + self._t("go to the first page of the catalog")
                    + "</a>.</p>")
            return self._render(self._t("LIV — Library"), body)
        # One line per distinct work, a page of MAX_RESULTS at a
        # time in the same title order the capped listing always
        # showed, so pages are consecutive slices with no gaps or
        # repeats; the header counts records, so the note counts
        # distinct works -- the denominator of what is listed. A
        # page past the end clamps to the last page (the note
        # says which page this is), never an empty catalog that
        # looks like an empty shelf.
        catalog = _dedupe_by_work(list(
            r for r in self.node.records.values()
            if r.work_id not in self.node.declined
            and (not kind if declared_non_book_kind(r.format)
                 else (getattr(r, "kind", "") or "") == kind)))
        # A declared non-book lists only under its own labelled
        # group on the books shelf, whatever article kind its
        # record claims -- findable, never dressed as an article.
        if sort == "relevance":
            catalog.sort(key=lambda r: (
                -self.node.article_relevance(r), -r.created_at,
                _fold_for_find(r.title)))
        elif sort == "recent":
            catalog.sort(key=lambda r: (
                -r.created_at, _fold_for_find(r.title)))
        elif sort == "title":
            catalog.sort(key=lambda r: _fold_for_find(r.title))
        elif sort == "year":
            # The year the signed record states, oldest first; a
            # record stating none goes last, never year zero.
            catalog.sort(key=lambda r: (
                r.year is None, r.year or 0, _fold_for_find(r.title)))
        else:
            # Books sit on labelled shelves — public-domain
            # classics, my shelf, available on the network —
            # alphabetical by author, then title, inside each.
            order = {name: i for i, (name, _label)
                     in enumerate(SHELF_GROUPS)}
            catalog.sort(key=lambda r: (
                order[_shelf_group(self.node, r)],
                _fold_for_find(r.author or ""),
                _fold_for_find(r.title)))
        last_page = max(1, -(-len(catalog) // MAX_RESULTS))
        page = min(max(page, 1), last_page)
        start = (page - 1) * MAX_RESULTS
        records = catalog[start:start + MAX_RESULTS]
        # "Continue reading" pages independently above the
        # catalog (reading_page beside page); each listing's
        # pager carries the other's clamped page when it is not
        # the first, so paging one never resets the other. With
        # no reading paging in play the catalog hrefs are exactly
        # what they always were.
        continue_reading, reading_page = self._continue_reading(
            reading_page, catalog_page=page, error=reading_error,
            carry={"want_page": want_page,
                   "finished_page": finished_page})
        # The other two statuses are shelves too, not a mark that
        # makes a book vanish: want-to-read beside what is in
        # hand, finished after the catalog, where a long reading
        # life never pushes the books off the screen. A page
        # carried before its section clamps it lands on the same
        # last page either way.
        want_shelf, want_page = self._status_shelf(
            "want", want_page, want_error,
            carry={"page": page, "reading_page": reading_page,
                   "finished_page": finished_page})
        finished_shelf, finished_page = self._status_shelf(
            "finished", finished_page, finished_error,
            carry={"page": page, "reading_page": reading_page,
                   "want_page": want_page})
        # The order is stated where it is seen, and only as it
        # really is: books sit in their labelled groups,
        # alphabetical by author then title inside each -- never
        # "by title", which the pager used to claim for every
        # order there was. Article tabs already label relevance
        # and recent with the active link; a title order asked for
        # by address has no link, so it is named here too.
        if sort == "relevance":
            order_note = ("" if kind else self._t(
                "<p class=\"meta\">Most relevant first.</p>"))
            pager_template = (
                "Showing {0}–{1} of {2} works in this shelf's "
                "catalog, most relevant first "
                "(page {3} of {4}).")
        elif sort == "recent":
            order_note = ("" if kind else self._t(
                "<p class=\"meta\">Most recent first.</p>"))
            pager_template = (
                "Showing {0}–{1} of {2} works in this shelf's "
                "catalog, most recent first (page {3} of {4}).")
        elif sort == "title":
            order_note = self._t(
                "<p class=\"meta\">Alphabetical by title.</p>")
            pager_template = (
                "Showing {0}–{1} of {2} works in this shelf's "
                "catalog, by title (page {3} of {4}).")
        elif sort == "year":
            order_note = self._t(
                "<p class=\"meta\">By the year the record states, "
                "oldest first; books stating no year come last.</p>")
            pager_template = (
                "Showing {0}–{1} of {2} works in this shelf's "
                "catalog, by stated year (page {3} of {4}).")
        else:
            order_note = self._t(
                "<p class=\"meta\">In each group, books are "
                "alphabetical by author, then by title.</p>")
            pager_template = (
                "Showing {0}–{1} of {2} works in this shelf's "
                "catalog, grouped by shelf, then by author and "
                "title (page {3} of {4}).")
        if not catalog:
            order_note = ""
        note = ""
        pager = ""
        if last_page > 1:
            note = (
                "<p class=\"meta\">"
                + self._tf(
                    pager_template,
                    self._num(start + 1),
                    self._num(start + len(records)),
                    self._num(len(catalog)), page, last_page)
                + "</p>")
            suffix = (f"&amp;reading_page={reading_page}"
                      if reading_page > 1 else "")
            suffix += (f"&amp;want_page={want_page}"
                       if want_page > 1 else "")
            suffix += (f"&amp;finished_page={finished_page}"
                       if finished_page > 1 else "")
            if kind:
                suffix += f"&amp;kind={kind}"
            # Paging keeps the order it is paging: dropping it
            # sent page two of the most recent back to the
            # default order, under a note naming neither.
            if sort != ("relevance" if kind else "author"):
                suffix += f"&amp;sort={sort}"
            links = []
            if page > 1:
                links.append(
                    f"<a href=\"/shelf?page={page - 1}{suffix}\">"
                    + self._t("Previous page") + "</a>")
            if page < last_page:
                links.append(
                    f"<a href=\"/shelf?page={page + 1}{suffix}\">"
                    + self._t("Next page") + "</a>")
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        stats = self.node.stats()
        stocking = self._stocking_strip()
        body = (
            self._t("<h1>Your shelf</h1>")
            + "<p class=\"meta\">"
            + self._tf(
                "{0} catalog [[0:record|records]], {1} [[1:work|works]] held here, "
                "{2} [[2:collection|collections]]. Search runs locally; nothing "
                "leaves this machine."
                if not self.network.running else
                "{0} catalog [[0:record|records]], {1} [[1:work|works]] held here, "
                "{2} [[2:collection|collections]]. Search runs locally.",
                self._num(stats["records"]),
                self._num(stats["works_held"]),
                self._num(stats["collections"]))
            + "</p>"
            + self._network_strip()
            + self._search_form_if_works()
            + (self._t(
                "<p><strong>The starter works are on your shelf "
                "now.</strong> Open one below and read — they are "
                "yours to keep, copy, and hand on.</p>")
               if starter_notice else "")
            + (("<p>" + self._tf(
                    "{0} [[0:book|books]] you had removed "
                    "[[0:stays|stay]] removed — removing is your "
                    "decision, and this button does not undo it. "
                    "To bring [[0:it|one of them]] back, open ",
                    self._num(starter_skipped_removed))
                + '<a href="/removed">'
                + self._t("Books and articles you removed")
                + "</a>.</p>")
               if starter_notice and starter_skipped_removed > 0
               else "")
            + (self._form_error(_esc(starter_error))
               if starter_error else "")
            + stocking
            + continue_reading
            + want_shelf
            + _kind_tabs(self.node, kind, self.display.language)
            + f"<h2>{_esc(_kind_label(kind, self.display.language))}</h2>"
            + (("<p class=\"sort-links\">"
                + "".join(
                    f'<a href="/shelf?kind={kind}&amp;sort={value}"'
                    + (' class="active"' if sort == value else "")
                    + f">{self._t(label)}</a>"
                    for value, label in (
                        ("relevance", "Most relevant"),
                        ("recent", "Most recent")))
                + "</p>")
                if kind else
                (("<p class=\"sort-links\">"
                  + self._t("Order by:") + " "
                  + "".join(
                      f'<a href="/shelf?sort={value}"'
                      + (' class="active"' if sort == value else "")
                      + f">{self._t(label)}</a>"
                      for value, label in (
                          ("author", "Author"), ("title", "Title"),
                          ("year", "Year"),
                          ("recent", "Most recent")))
                  + "</p>") if catalog else ""))
            + (self._article_tab_theory(sort) if kind else "")
            + order_note
            + note
            # Shelf headings only make sense in the grouped
            # order itself: most-recent or most-relevant books
            # interleave the groups, and headings there repeated
            # with a whole-group count over a single book.
            + ((self._grouped_books(catalog, records)
                if not kind and sort == "author"
                else "".join(_record_line(
                    self.node, r, self.display.language,
                    available_on_network=self.network.running,
                    own_key=self._own_curator_key())
                    for r in records))
               or (self._t(
                   "<p>No articles of this kind on this shelf "
                   "yet. <a href=\"/write\">Write the first "
                   "one</a>, or connect to the network and let "
                   "the catalog bring them.</p>")
                   if kind else self._no_books_yet()))
            + pager
            + finished_shelf
            + self._removed_link()
        )
        return self._render(self._t("LIV — Library"), body)

    def search(
        self, query: str, full_text: bool = False,
        filters: SearchFilters | None = None, error: str = "",
        page: int = 1, raw_filters: dict | None = None,
    ) -> bytes:
        query = query[:MAX_QUERY_LENGTH]
        if error:
            # The error may name a filter or the page number, so
            # the wording stays neutral about which it was. What
            # was typed comes back, open, so it can be fixed
            # instead of retyped from memory.
            body = (self._t("<h1>Search</h1>")
                    + _search_form(query, full_text=full_text,
                                   filters=filters,
                                   language=self.lang,
                                   raw_filters=raw_filters, node=self.node)
                    + "<p>" + self._tf(
                        "That search does not work: {0}. Nothing "
                        "was searched; fix it and try again.",
                        _esc(error)) + "</p>")
            return self._render(self._t("Search"), body)
        if not _tokens(query) and not (
                filters and filters.active and not full_text):
            # Nothing typed is not "0 works match": an empty box,
            # spaces, or punctuation alone gets asked for a word,
            # and no held shelf is scanned to answer nothing.
            # Filters alone still browse their slice, as before.
            body = (self._t("<h1>Search</h1>")
                    + _search_form(query, full_text=full_text,
                                   filters=filters,
                                   language=self.lang,
                                   raw_filters=raw_filters, node=self.node)
                    + self._t(
                        "<p>Type a word to search — a title, an "
                        "author, or, inside the books, words you "
                        "remember from the text.</p>"))
            return self._render(self._t("Search"), body)
        if full_text:
            # The bounded scan already collects and ranks every
            # hit before its limit cuts the list, so asking for
            # all of them costs no extra scan and lets the pages
            # walk the hits in ranked order, like catalog search
            # below. Hits cannot outnumber held works, which
            # cannot outnumber manifests. A page past the end
            # clamps to the last page, like the other listings.
            report = self.node.search_full_text(
                query,
                limit=max(len(self.node.manifests), MAX_RESULTS))
            total = report.total_hits
            last_page = max(1, -(-total // MAX_RESULTS))
            page = min(max(page, 1), last_page)
            start = (page - 1) * MAX_RESULTS
            hits = report.hits[start:start + MAX_RESULTS]
            matched = (
                self._tf(
                    "Showing {0}–{1} of {2} held [[2:work|works]] that "
                    "[[2:matches|match]] inside [[2:its|their]] text (page {3} of {4})",
                    self._num(start + 1),
                    self._num(start + len(hits)),
                    self._num(total), page, last_page)
                if last_page > 1 else
                self._tf("{0} held [[0:work|works]] [[0:matches|match]] inside [[0:its|their]] text",
                         self._num(len(hits))))
            # Whole and in part, counted apart: a book with a
            # skipped chapter used to swell "47 held works
            # searched" unqualified, and its zero swore about a
            # word standing in that chapter (hidden clients,
            # 0.27.0). The budget's giants and the books read in
            # part are one set here -- a cut giant is one book,
            # not two -- and each kind is named below.
            part_ids = {r.work_id for r in
                        report.partial + report.in_part}
            searched = (
                self._tf("{0} held [[0:work|works]] searched "
                         "whole, {1} only in part",
                         self._num(report.scanned - len(part_ids)),
                         self._num(len(part_ids)))
                if part_ids else
                self._tf("{0} held [[0:work|works]] searched",
                         self._num(report.scanned)))
            parts = [
                self._t("<h1>Search</h1>")
                + _search_form(query, full_text=True,
                               language=self.lang, node=self.node),
                f"<p class=\"meta\">{matched}; " + searched
                + (self._tf(
                    ", {0} skipped (unparseable as claimed, "
                    "oversized, or unverifiable)",
                    self._num(report.skipped))
                   if report.skipped else "")
                + self._t(". Catalog-only works are never fetched "
                          "to search them.</p>"),
                '<p class="meta">' + self._t(
                    "Quotes find the exact phrase, like "
                    "\u201colhos de ressaca\u201d; without quotes, "
                    "every word must appear as a whole word.") + "</p>",
            ]
            def named(records):
                titles = ", ".join(_esc(r.title) for r in records[:5])
                if len(records) > 5:
                    titles += " " + self._tf(
                        "and {0} more", self._num(len(records) - 5))
                return titles
            if report.partial:
                parts.append(
                    '<p class="meta">' + self._tf(
                        "Very long books share the search limit, so "
                        "one giant book never blinds the rest. "
                        "Searched only in part: {0}.",
                        named(report.partial)) + "</p>")
            if report.in_part:
                parts.append(
                    '<p class="meta">' + self._tf(
                        "In part here — a skipped chapter, a cut, "
                        "or pages that could not be read stayed "
                        "out, so a word may be in the book and not "
                        "answer: {0}.",
                        named(report.in_part)) + "</p>")
            if report.unsearched:
                parts.append(
                    '<p class="meta">' + self._tf(
                        "Not searched this time, past the limit of "
                        "books per search: {0}.",
                        named(report.unsearched)) + "</p>")
            for hit in hits:
                where = f" · {_esc(hit.location)}" if hit.location else ""
                # What the number is, or no number: common words
                # summed read as relevance and were not, so only an
                # exactly counted thing carries a count here.
                how = {
                    "exact": self._tf(
                        "the exact phrase appears {0} "
                        "[[0:time|times]]",
                        self._num(hit.occurrences)),
                    "near": self._t(
                        "all the words appear close together "
                        "in this passage"),
                    "scattered": self._t(
                        "the words never appear together in "
                        "one passage"),
                }.get(hit.kind) or self._tf(
                    "{0} [[0:occurrence|occurrences]]",
                    self._num(hit.occurrences))
                if hit.record.work_id in part_ids:
                    # The count itself carries its limit, where the
                    # number is read -- not only in a note above.
                    how += " " + self._t(
                        "(in the text searched; this book is in "
                        "part here)")
                parts.append(
                    _record_line(self.node, hit.record, self.display.language,
                             available_on_network=self.network.running,
                             own_key=self._own_curator_key(),
                             heading_level=2)
                    + "<div class=\"meta\">" + how
                    + f"{where}</div><div>{_esc(hit.snippet)}</div>"
                    + f'<div><a href="/read/'
                      f'{quote(hit.record.work_id)}?'
                      + _esc(urlencode({"achar": query}))
                      + '#trecho-1">' + self._t(
                          "Read in the part with this passage")
                      + "</a></div>"
                )
            if not hits:
                # Zero inside the text is never a dead end either.
                # The catalog zero was given its next steps and this
                # one was forgotten: a person whose words are in a
                # book this shelf does not keep, or one letter off,
                # or inside quotes the text never joins, was left
                # with a full stop.  Nothing is searched, stocked,
                # or downloaded until they click.
                parts.append(self._t(
                    "<p>No matches in the text searched. A work "
                    "searched only in part may still carry the "
                    "word in what stayed out.</p>"
                    if part_ids or report.unsearched else
                    "<p>No matches inside held works.</p>"))
                where_books_come_from = self._t(
                    "New public-domain books arrive through "
                    "<a href=\"/channel\">New books</a>, or "
                    "<a href=\"/add\">add a book you already "
                    "have</a>. There is no living network of "
                    "volunteers yet, so the network is not where "
                    "a missing book comes from today.")
                if not any(self.node.has_work(work_id)
                           for work_id in self.node.manifests):
                    parts.append(
                        "<p><strong>" + self._t(
                            "This shelf keeps no books yet. The "
                            "starter works already come with LIV — "
                            "nothing is downloaded — and anything "
                            "you removed stays removed.")
                        + "</strong></p>" + self._starter_form()
                        + "<p>" + where_books_come_from + "</p>")
                else:
                    parts.append("<p>" + self._t(
                        "This search only reads the works kept "
                        "here, whole word by whole word — a book "
                        "this shelf does not keep cannot answer. "
                        "Accents, capitals, and old spelling do "
                        "not matter — teoria finds theoria, janela "
                        "finds janella — but some old forms still "
                        "slip through (throno, jornaes, machina). "
                        "Check for a typo, or try fewer words.")
                        + "</p>")
                    unquoted = " ".join(
                        query.translate(
                            {ord(mark): " "
                             for mark in '\"“”«»'}).split())
                    if unquoted and unquoted != query.strip():
                        parts.append(
                            '<p><a href="/search?'
                            + _esc(urlencode(
                                {"q": unquoted, "full": "1"}))
                            + '">' + self._t(
                                "Search the same words without "
                                "the quotes") + "</a>"
                            + self._t(
                                " — they may all be in a book, "
                                "just not side by side.") + "</p>")
                    parts.append(
                        '<p><a href="/search?'
                        + _esc(urlencode({"q": query}))
                        + '">' + self._t(
                            "Search the catalog with the same "
                            "words") + "</a>"
                        + self._t(
                            " — titles, authors, and tags, "
                            "including works not kept here. ")
                        + where_books_come_from + "</p>")
            if last_page > 1:
                links = []
                if page > 1:
                    links.append(
                        "<a href=\"/search?"
                        + _esc(urlencode(
                            {"q": query, "full": "1",
                             "page": page - 1}))
                        + "\">" + self._t("Previous page") + "</a>")
                if page < last_page:
                    links.append(
                        "<a href=\"/search?"
                        + _esc(urlencode(
                            {"q": query, "full": "1",
                             "page": page + 1}))
                        + "\">" + self._t("Next page") + "</a>")
                parts.append(
                    "<p class=\"meta\">" + " · ".join(links) + "</p>")
            return self._render(self._t("Search"), "".join(parts))
        # The search already scores every record before its
        # limit cuts the list, so asking for all matches costs
        # no extra scan and lets the pages walk distinct
        # matching works in ranked order -- deduplicated before
        # slicing, so a work catalogued twice never eats two
        # slots or straddles a page boundary. A page past the
        # end clamps to the last page, like the other listings.
        matches = self.node.search(
            query, limit=max(len(self.node.records), MAX_RESULTS),
            filters=filters)
        works = _dedupe_by_work(matches)
        total = len(works)
        last_page = max(1, -(-total // MAX_RESULTS))
        page = min(max(page, 1), last_page)
        start = (page - 1) * MAX_RESULTS
        results = works[start:start + MAX_RESULTS]
        if last_page > 1:
            header = self._tf(
                "Showing {0}–{1} of {2} [[2:work|works]] that [[2:matches|match]] in the "
                "local catalog (page {3} of {4}).",
                self._num(start + 1),
                self._num(start + len(results)),
                self._num(total), page, last_page)
        else:
            header = self._tf(
                "{0} [[0:work|works]] [[0:matches|match]] in the local catalog.",
                self._num(total))
        # The query and its filters as an address, built once:
        # the pager and the "did you mean" link below carry
        # exactly the same search, never two copies to split.
        f = filters or SearchFilters()
        params = {"q": query}
        if f.languages:
            params["lang"] = ", ".join(f.languages)
        if f.formats:
            params["format"] = ", ".join(f.formats)
        if f.tags:
            params["tag"] = ", ".join(f.tags)
        if f.author:
            params["author"] = f.author
        if f.year_from is not None:
            params["year_from"] = f.year_from
        if f.year_to is not None:
            params["year_to"] = f.year_to
        if f.kinds:
            params["kind"] = f.kinds[0]
        if f.held_only:
            params["held"] = "1"
        pager = ""
        if last_page > 1:
            links = []
            if page > 1:
                links.append(
                    "<a href=\"/search?"
                    + _esc(urlencode({**params, "page": page - 1}))
                    + "\">" + self._t("Previous page") + "</a>")
            if page < last_page:
                links.append(
                    "<a href=\"/search?"
                    + _esc(urlencode({**params, "page": page + 1}))
                    + "\">" + self._t("Next page") + "</a>")
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        # Zero in the catalog is never a dead end. Words (above
        # all a quoted phrase) may live inside a book already
        # held here, where the catalog search never looks, so the
        # same query is offered one click away inside the held
        # books; a shelf holding nothing yet is offered the
        # starter works that ship with LIV instead of being sent
        # to the network first. Nothing is searched or stocked
        # until the reader clicks: the full-text scan can take
        # seconds, and stocking signs with this shelf's key.
        next_steps = ""
        did_you_mean = ""
        if total == 0:
            held_any = any(self.node.has_work(work_id)
                           for work_id in self.node.manifests)
            # One letter off is not an empty library. The nearest
            # real words of this shelf, under these same filters,
            # verified to find something before they are offered
            # (search.suggest_query); nothing close, no offer, and
            # nothing is searched until the reader clicks. Only on
            # zero: a search that found works already answered
            # every word typed, so there is no typo to correct.
            suggestion = suggest_query(
                list(self.node.records.values()), query,
                filters=filters,
                held_work_ids=frozenset(
                    work_id for work_id in self.node.manifests
                    if self.node.has_work(work_id))
                if f.held_only else None)
            if suggestion:
                did_you_mean = (
                    "<p><strong>" + self._tf(
                        "Did you mean: {0}?",
                        '<a href="/search?'
                        + _esc(urlencode(
                            {**params, "q": suggestion}))
                        + '">' + _esc(suggestion) + "</a>")
                    + "</strong></p>")
            if held_any and _tokens(query):
                quoted = any(mark in query
                             for mark in ('"', "“", "”", "«", "»"))
                next_steps = (
                    "<p><strong>" + self._t(
                        "That phrase may be inside a book you "
                        "already keep here — the catalog search "
                        "above only reads titles, authors, and "
                        "tags." if quoted else
                        "Those words may be inside a book you "
                        "already keep here — the catalog search "
                        "above only reads titles, authors, and "
                        "tags.") + "</strong></p>"
                    + '<p><a class="work-action" href="/search?'
                    + _esc(urlencode({"q": query, "full": "1"}))
                    + '">' + self._t(
                        "Search inside the books kept here")
                    + "</a></p>"
                    + ('<p class="meta">' + self._t(
                        "The filters above narrow the catalog "
                        "only, so they do not travel into the "
                        "books.") + "</p>"
                       if filters is not None and filters.active
                       else ""))
            elif not held_any:
                next_steps = (
                    "<p><strong>" + self._t(
                        "This shelf keeps no books yet. The "
                        "starter works already come with LIV — "
                        "nothing is downloaded — and anything "
                        "you removed stays removed.")
                    + "</strong></p>" + self._starter_form())
        body = (
            self._t("<h1>Search</h1>")
            + _search_form(query, filters=filters,
                           language=self.lang, node=self.node)
            + f"<p class=\"meta\">{header}</p>"
            + did_you_mean
            + next_steps
            + ("".join(_record_line(self.node, r, self.lang,
                             available_on_network=self.network.running,
                             own_key=self._own_curator_key(),
                             heading_level=2)
                       for r in results)
               or self._t(
                   "<p>No matches with these filters. The filters "
                   "above may be hiding works this shelf already "
                   "knows — clear the filters to see everything "
                   "here. Search only sees what this shelf already "
                   "knows; new public-domain books arrive through "
                   "<a href=\"/channel\">New books</a>, so check "
                   "there first, or <a href=\"/add\">add a book "
                   "you already have</a>. There is no living "
                   "network of volunteers yet, so the opt-in "
                   "<a href=\"/network\">network</a> is not where "
                   "a missing book comes from today.</p>"
                   if filters is not None and filters.active else
                   "<p>No matches. Search only sees what this shelf "
                   "already knows. New public-domain books arrive "
                   "through <a href=\"/channel\">New books</a>, "
                   "so check there first, or "
                   "<a href=\"/add\">add a book you already "
                   "have</a>. There is no living network of "
                   "volunteers yet, so the opt-in "
                   "<a href=\"/network\">network</a> is not where "
                   "a missing book comes from today.</p>"))
            + pager
        )
        return self._render(self._t("Search"), body)

    def _article_record_text_html(self, work_id: str,
                                  records) -> str:
        """The article itself on its record page, when that is
        honest and cheap.

        Whoever just published a 75-byte article used to land on
        metadata, progress, and comments, with their own words
        only behind Read here. A held text article (Markdown or
        plain text, the formats writing here makes) now reads
        where it lands: whole while it is short
        (``SHORT_ARTICLE_BYTES``), and past that its beginning,
        said as a beginning, with the whole reading one link
        away. Markdown goes through the same closed renderer as
        the reading -- every tag generated here, every word
        escaped, no raw HTML, no remote image -- and plain text
        is escaped in a ``pre``, so the page's escaping and CSP
        are exactly what they were. Bytes come from ``get_work``,
        hash-verified, and a copy that does not verify shows no
        text here rather than breaking the record.

        Nothing else is poured onto a record: a book, however
        short, keeps its reading in Read here; an EPUB or PDF
        article keeps the preparation its opening needs instead
        of charging seconds of extraction to every record visit;
        a catalog-only or removed article has no copy here, so
        no text is invented for it; a work whose records claim
        an EPUB or PDF beside the text is read as that format,
        so this page never shows a second, different reading.
        """
        if not any(getattr(r, "is_article", False) for r in records):
            return ""
        formats = {r.format for r in records}
        if formats & {"epub", "pdf"} or not formats & {"md", "txt"}:
            return ""
        if not self.node.has_work(work_id) \
                or work_id in self.node.declined:
            return ""
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError):
            return ""
        text = decode_plain_text(data)
        if not text.strip():
            return ""
        whole = len(data) <= SHORT_ARTICLE_BYTES
        shown = text
        if not whole:
            cut = text[:RECORD_ARTICLE_EXCERPT_CHARS]
            # End at a paragraph when one is near, else at a word:
            # a beginning cut mid-word reads as damage, not as a
            # beginning. One unbroken word past the cap is still
            # cut at the cap, so the bound always holds.
            paragraph = cut.rfind("\n\n")
            if paragraph >= RECORD_ARTICLE_EXCERPT_CHARS // 3:
                cut = cut[:paragraph]
            else:
                space = max(cut.rfind(" "), cut.rfind("\n"))
                if space > 0:
                    cut = cut[:space]
            shown = cut.rstrip()
        lang = _lang_attr(records)
        if "md" in formats and len(shown) <= MAX_MARKDOWN_CHARS:
            body = (f'<article class="markdown"{lang}>'
                    + render_markdown(
                        shown,
                        image_label=self._t("Image (not loaded)"),
                        notes_label=self._t("Footnotes"))
                    + "</article>")
            if not whole:
                # A heading link in the beginning may point past
                # the cut: it leads into the whole reading, where
                # its anchor lives, never to a dead place here.
                # Only the renderer's own hrefs can match; the
                # article's words arrived escaped.
                body = body.replace(
                    'href="#', f'href="/read/{quote(work_id)}#')
        else:
            body = f"<article{lang}><pre>{_esc(shown)}</pre></article>"
        note = ""
        if not whole:
            note = (
                '<p class="meta">'
                + self._t(
                    "That is only the beginning — this article is "
                    "long, so its record does not carry it whole.")
                + f' <a href="/read/{quote(work_id)}">'
                + self._t("Read the whole article here")
                + "</a>.</p>")
        return ('<section class="article-record-text">'
                + self._t("<h2>The text</h2>" if whole
                          else "<h2>The beginning of the text</h2>")
                + body + note + "</section>")

    def work_page(self, work_id: str, page: int = 1,
                  error: str = "", editions_page: int = 1,
                  editions_error: str = "",
                  similar_page: int = 1,
                  similar_error: str = "",
                  notice: str = "", note_error: str = "",
                  note_values: dict | None = None,
                  network_error: str = "") -> bytes | None:
        records = self.node.records_for(work_id)
        if not records and work_id not in self.node.manifests:
            return None
        held = self.node.has_work(work_id)
        title = records[0].title if records else work_id
        # Both listings' clamped pages are settled before either
        # section renders: the catalog records page as ``page``
        # and the other editions independently below them
        # (``editions_page`` beside ``page``, mirroring a curator
        # page's collections beside their works), and each
        # section's pager carries the other's clamped page when
        # it is not the first, so paging one never resets the
        # other. A malformed page carries nothing into the other
        # section's links (page 1 here), and the other listing
        # still lists -- paged, if its own parameter was good --
        # beside its error; both malformed report both errors,
        # each in its own section, under the header. Editions
        # are deduplicated by work before slicing, as the capped
        # listing always did, so several records for one edition
        # never eat several slots.
        editions = _dedupe_by_work(self.node.editions_of(work_id))
        records_last_page = max(
            1, -(-len(records) // MAX_RESULTS))
        page = 1 if error else min(
            max(page, 1), records_last_page)
        editions_last_page = max(
            1, -(-len(editions) // MAX_RESULTS))
        editions_page = 1 if editions_error else min(
            max(editions_page, 1), editions_last_page)
        # The unlinked look-alikes page the same independent way
        # again (``similar_page``): works with the same title and
        # author that no signed record joins to this one, gathered
        # over every record of this work -- curators who wrote the
        # title differently each bring their own matches -- and
        # never the signed family above.
        similar = (self.node.unlinked_same_title_author(records)
                   if records else [])
        similar_last_page = max(
            1, -(-len(similar) // MAX_RESULTS))
        similar_page = 1 if similar_error else min(
            max(similar_page, 1), similar_last_page)

        def work_href(page_value=None, editions_value=None,
                      similar_value=None):
            """This page carrying exactly the listings named, in
            the order the links always carried them; a listing
            left out (its first page, or a malformed number that
            must carry nothing) stays out of the address."""
            query = "&amp;".join(
                f"{name}={value}" for name, value in (
                    ("page", page_value),
                    ("editions_page", editions_value),
                    ("similar_page", similar_value))
                if value is not None)
            return (f"/work/{quote(work_id)}"
                    + (f"?{query}" if query else ""))
        parts = [f"<h1{_lang_attr(records)}>{_esc(title)}</h1>"]
        article = next(
            (r for r in records
             if getattr(r, "is_article", False)), None)
        if article is not None:
            when = self._date(article.created_at) \
                if article.created_at else self._t("undated")
            # A removed article is not waiting for a source and
            # offers no download: the removed notice below is the
            # one truth on this page, so the header carries no
            # state badge and no how-articles-travel paragraph
            # contradicting it.
            removed = work_id in self.node.declined and not held
            state = (
                "" if removed else
                self._t("available now — held on this shelf")
                if held else
                self._t("damaged here")
                if _copy_damage(self.node, work_id) else
                self._t("in the catalog — download tries the "
                        "sources online now")
                if self.network.running else
                self._t("in the catalog, waiting for a source"))
            # Your own article speaks to you, not about you in the
            # third person: no "follow the author" on the page of
            # the person who just published it, and the byline says
            # whose key signed it even when a name was typed.
            own_article = self._is_own_key(article.curator)
            byline = (
                _curator_link_html(article.curator,
                                   article.curator_pseudonym,
                                   self._own_curator_key(), self.lang)
                if own_article and not article.author else
                f'<a href="/curator/{quote(article.curator)}">'
                f"{_esc(article.author or article.curator_pseudonym)}"
                "</a>"
                + (f" · {_esc(self._t('you (this shelf)'))}"
                   if own_article else ""))
            parts.append(
                "<p>"
                f'<span class="kind-badge">'
                f"{_esc(self._t(KIND_SINGULAR[article.kind]))}"
                "</span>"
                + (f' <span class="badge">{_esc(state)}</span>'
                   if state else "")
                + "</p>"
                f'<p class="meta">{self._t("by ")}'
                + byline + f" · {when}"
                + self._follow_form(article.curator,
                                    f"/work/{work_id}")
                + "</p>"
                + ("" if removed else
                   (self._t(
                       "<p class=\"meta\">This article is yours, "
                       "signed with this shelf's key.</p>")
                    + self._published_audience_html())
                   if own_article else self._t(
                       "<p class=\"meta\">Everyone who syncs the "
                       "catalog sees this article exists. The text "
                       "itself downloads from whoever is online "
                       "holding it — if only the author holds it and "
                       "goes offline, it waits here until a copy "
                       "returns. Downloading it, or following the "
                       "author, makes your shelf a new source.</p>")))
            parts.append(self._like_html(work_id))
        if notice:
            parts.append(f"<p><strong>{_esc(self._t(notice))}</strong></p>")
        if network_error:
            parts.append(
                self._form_error(_esc(self._t(network_error))))
        # A declared non-book says so on its page in every state,
        # not only while the network fetch question is up: whoever
        # received a program, or meets it offline, gets the same
        # words the importer got. The fetch branch below states it
        # at length with its checkbox, so it is not repeated there.
        non_book = _work_non_book_kind(records)
        non_book_notice = (
            "<p><strong>" + self._t(_non_book_what(non_book))
            + "</strong> " + self._t(
                "LIV cannot open it here and never runs it; "
                "downloading it here brings a plain .bin "
                "attachment, never a file that opens by itself. "
                "That format is what whoever catalogued it "
                "declared, and a declaration can be wrong — this "
                "is not a guarantee about what the file really is.")
            + "</p>" if non_book else "")
        if work_id in self.node.declined and not held:
            parts.append(self._t(
                "<p><span class=\"badge\">removed</span> You "
                "removed this article from your shelf. The "
                "catalog record stays, and it does not come back "
                "on its own — it only returns if you ask. "
                "Everything you removed waits in "
                "<a href=\"/removed\">Books and articles you "
                "removed</a>.</p>"
                if article is not None else
                "<p><span class=\"badge\">removed</span> You "
                "removed this book from your shelf. The catalog "
                "record stays, and it does not come back on its "
                "own — it only returns if you ask. Everything you "
                "removed waits in "
                "<a href=\"/removed\">Books and articles you "
                "removed</a>.</p>")
                + self._restore_form(work_id))
            parts.append(non_book_notice)
        elif held:
            readable = any(r.format in _READABLE_FORMATS for r in records)
            # The record remembers where you stopped: whoever
            # arrives here mid-book gets the same exact anchor
            # Continue reading carries, percent and chapter named,
            # beside reading from the start. No saved place (never
            # started, want-to-read, finished), no ghost button.
            entry = self.reading.get(work_id)
            resuming = (readable and entry is not None
                        and entry.status == "reading"
                        and (entry.place or entry.part
                             or 0 < entry.percent < 100))
            if resuming:
                parts.append(
                    "<p><strong>"
                    f'<a href="/read/{quote(work_id)}'
                    '?to=continuar#continuar">'
                    + self._t("Continue reading") + "</a></strong> · "
                    + self._tf("{0}% read", entry.percent)
                    + (" · " + self._tf(
                        "You stopped at: {0}",
                        _esc(entry.place_label))
                       if entry.place_label else
                       " · " + self._stopped_part(entry)
                       if self._stopped_part(entry) else "")
                    + "</p>"
                    f"<p><a href=\"/read/{quote(work_id)}\">"
                    f"{self._t('Read here, from the start')}</a> · ")
            elif readable:
                parts.append(f"<p><a href=\"/read/{quote(work_id)}\">{self._t('Read here')}</a> · ")
            else:
                parts.append("<p>")
            parts.append(
                f"<a href=\"/download/{quote(work_id)}\">{self._t('Download verified copy')}</a> · "
                f"<a href=\"/write?edition_of={quote(work_id)}\">{self._t('Publish a new edition')}</a></p>"
                + self._t(
                    "<p class=\"meta\">Bytes are hash-verified "
                    "against the work ID before they are handed "
                    "over.</p>"))
            parts.append(non_book_notice)
            if not readable and not non_book:
                # Kept is not readable, and the page says which,
                # with the way out: HTML, MOBI, and RTF used to
                # land here with no "Read here" and no word why,
                # while a DOCX explained itself.
                parts.append(self._does_not_open_here(records))
        elif records and is_bundled_starter_work(work_id):
            # A book that ships with the software: the exact bytes
            # are already on this computer, so placing it is one
            # click -- never a terminal command, never the
            # network. The words follow what this shelf can prove:
            # "not complete / bring it back" only for a copy
            # proven partial here (a chunk deleted, a disk that
            # filled during a save); a record that only arrived in
            # a catalog may never have been placed, so it is
            # simply not on this shelf yet. A book the reader
            # removed never reaches this branch; removal stays
            # the reader's decision, undone only by the reader's
            # own explicit Bring it back.
            if _bundled_copy_incomplete(self.node, work_id):
                parts.append(self._t(
                    "<p><span class=\"badge\">catalog only</span> This "
                    "shelf knows this book, but its copy is not complete "
                    "here. This book ships with the LIV itself, so you "
                    "can bring the whole copy back right now, with no "
                    "network and nothing to download.</p>"))
                parts.append(self._restore_form(
                    work_id, "Bring it back from the LIV itself"))
            else:
                parts.append(self._t(
                    "<p><span class=\"badge\">catalog only</span> This "
                    "book ships with the LIV itself and is not on your "
                    "shelf yet. You can put the whole copy on your "
                    "shelf right now, with no network and nothing to "
                    "download.</p>"))
                parts.append(self._restore_form(
                    work_id, "Put it on my shelf"))
        elif _copy_damage(self.node, work_id):
            # Before the network, running or not: this copy was
            # here whole and the disk hurt it, so "not here yet"
            # and a network door would both be false.  A book
            # that ships with LIV kept its own better branch
            # above, where the exact bytes are already here.
            parts.append(self._damaged_copy_html(
                work_id, _copy_damage(self.node, work_id)))
            parts.append(non_book_notice)
        elif self.network.running:
            parts.append(self._t(
                "<p><span class=\"badge\">available on the "
                "network</span> This shelf knows the work but "
                "does not hold its chunks yet. Download it from "
                "the shelves serving it; every chunk is checked "
                "against its fingerprint, and an interrupted "
                "download resumes where it stopped.</p>"))
            if non_book:
                # The person receiving a program from a stranger
                # gets the same separate question the importer
                # got -- ticked box, not the button alone -- and
                # never "download and read" for a file LIV cannot
                # open. The sync engine refuses the bytes without
                # this confirmation, so the box is the gate, not
                # decoration.
                parts.append(
                    "<p><strong>"
                    + self._t(_non_book_what(non_book))
                    + "</strong> "
                    + self._t(
                        "Whoever catalogued it declared that format, and a "
                        "declaration can be wrong — so this is a question before "
                        "downloading, not a guarantee about what the file really "
                        "is. LIV cannot open it here and never runs it; downloading "
                        "brings a plain .bin attachment, never a file that opens by "
                        "itself. It also never arrives by itself: no automatic sync "
                        "downloads a declared non-book, not even from a curator you "
                        "follow. Download it only if you know what it is and want "
                        "it anyway.")
                    + "</p>")
                parts.append(
                    f"<form action=\"/network/fetch/{quote(work_id)}\" "
                    "method=\"post\">"
                    f"<input type=\"hidden\" name=\"token\" "
                    f"value=\"{self.form_token}\">"
                    "<p><label><input type=\"checkbox\" "
                    "name=\"confirm_non_book\" value=\"1\" required> "
                    + self._t(
                        "I know this is not a known book format and I want to "
                        "download it from the network anyway")
                    + "</label></p>"
                    "<p><button type=\"submit\">"
                    + self._t("Download this file anyway")
                    + "</button></p></form>")
            else:
                parts.append(
                    f"<form action=\"/network/fetch/{quote(work_id)}\" "
                    "method=\"post\">"
                    f"<input type=\"hidden\" name=\"token\" "
                    f"value=\"{self.form_token}\">"
                    "<button type=\"submit\">"
                    + self._t("Download from the network and read")
                    + "</button></form>")
        else:
            parts.append(self._t(
                "<p><span class=\"badge\">catalog only</span> This "
                "shelf knows the work but does not hold its copy yet. "
                "The copy can arrive from another shelf that holds "
                "it when you connect to the network, which stays off "
                "unless you switch it on; opening this page never "
                "dials anyone.</p>"))
            parts.append(non_book_notice)
            parts.append(
                "<p><a href=\"/network\">"
                + self._t("Connect to the network to download it")
                + "</a></p>")
        # The words before the paperwork: a held text article
        # reads here (whole while short, its beginning when
        # long), above the catalog records and progress.
        parts.append(self._article_record_text_html(work_id, records))
        # Paged like every other listing: anyone can sign a record
        # for the same work, and rendering each full metadata block
        # made this page megabytes on every reload, so pages are
        # consecutive MAX_RESULTS slices of the catalog order the
        # capped listing always showed; a page past the end clamps
        # to the last page, whose note says which it is (the clamp
        # happened above, before either section rendered). Title/
        # readable above still consider every record. A malformed
        # ``page`` is reported in this section only -- the header,
        # held/catalog-only state, progress form, and editions
        # were asked for correctly and still render -- even when
        # there are no records at all (a manifest-only work).
        if error:
            href = work_href(
                editions_value=editions_page if editions_page > 1 else None,
                similar_value=similar_page if similar_page > 1 else None)
            parts.append(
                "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ", _esc(error))
                + f"<a href=\"{href}\">"
                + self._t("go to the first page of this work's "
                          "catalog records")
                + "</a>.</p>")
        else:
            start = (page - 1) * MAX_RESULTS
            shown = records[start:start + MAX_RESULTS]
            if records_last_page > 1:
                parts.append(
                    "<p class=\"meta\">"
                    + self._tf(
                        "Showing {0}–{1} of {2} catalog records "
                        "for this work (page {3} of {4}).",
                        self._num(start + 1),
                        self._num(start + len(shown)),
                        self._num(len(records)), page,
                        records_last_page)
                    + "</p>")
            for record in shown:
                # A person first, the audit one fold away: codes
                # spelled out, a readable size, and LIV's own
                # signed templates in the reader's language --
                # while words a curator wrote freely appear
                # exactly as written, and every signed value a
                # plain line stood in for (plus ISBN/DOI and the
                # exact byte count) waits untouched in the record
                # details. Translation is a reading aid here,
                # never a new claim about rights or origin.
                edition_plain = known_edition(
                    self.lang, record.edition or "")
                license_plain = known_license(
                    self.lang, record.license or "")
                provenance_plain = known_provenance(
                    self.lang, record.provenance or "")
                language_plain = display_language(
                    self.lang, record.language or "")
                format_plain = _format_words(
                    self.lang, record.format or "")
                tags_plain = display_tags(self.lang, record.tags)
                rows = [
                    ("Author", record.author),
                    ("Year", _display_year(self.lang, record.year)),
                    ("Language", language_plain),
                    ("Edition", edition_plain or record.edition),
                    ("Format", format_plain),
                    ("License / rights",
                     license_plain or record.license),
                    ("Provenance",
                     provenance_plain or record.provenance),
                    ("Tags", tags_plain),
                    ("Size", display_size(self.lang, record.size)
                     if record.size else ""),
                ]
                detail_rows = [
                    # An ancient year spelled out above; the exact
                    # signed integer waits here, untouched.
                    ("Year", record.year
                     if record.year and record.year < 0 else ""),
                    ("Language", record.language
                     if language_plain != record.language else ""),
                    ("Edition", record.edition if edition_plain
                     else ""),
                    ("Format", record.format
                     if format_plain != record.format else ""),
                    ("ISBN", record.isbn), ("DOI", record.doi),
                    ("License / rights", record.license
                     if license_plain else ""),
                    ("Provenance", record.provenance
                     if provenance_plain else ""),
                    ("Tags", ", ".join(record.tags)
                     if tags_plain != ", ".join(record.tags)
                     else ""),
                    ("Size", self._tf("{0} [[0:byte|bytes]]",
                                      self._num(record.size))
                     if record.size else ""),
                ]
                details = ""
                if any(v not in ("", None) for _, v in detail_rows):
                    details = (
                        '<details class="record-details"><summary>'
                        + _esc(self._t("Record details"))
                        + '</summary><p class="meta">'
                        + _esc(self._t(
                            "The exact values of the signed record, "
                            "untranslated. The plain lines above "
                            "only spell out codes and LIV's own "
                            "templates; this is what the curator "
                            "actually signed."))
                        + "</p>" + "".join(
                            f"<div><strong>{_esc(self._t(k))}:"
                            f"</strong> {_esc(v)}</div>"
                            for k, v in detail_rows
                            if v not in ("", None))
                        + "</details>")
                parts.append("<div class=\"work\">" + "".join(
                    f"<div><strong>{_esc(self._t(k))}:</strong> "
                    f"{_esc(v)}</div>"
                    for k, v in rows if v not in ("", None)
                ) + details)
                parts.append(
                    f"<div class=\"meta\">{self._t('catalogued by ')}"
                    + _curator_link_html(
                        record.curator, record.curator_pseudonym,
                        self._own_curator_key(), self.lang)
                    + "</div></div>"
                )
            if records_last_page > 1:
                links = []
                for target, label in ((page - 1, "Previous page"),
                                      (page + 1, "Next page")):
                    if not 1 <= target <= records_last_page:
                        continue
                    href = work_href(
                        page_value=target,
                        editions_value=(editions_page
                                        if editions_page > 1 else None),
                        similar_value=(similar_page
                                       if similar_page > 1 else None))
                    links.append(
                        f"<a href=\"{href}\">"
                        + self._t(label) + "</a>")
                parts.append(
                    "<p class=\"meta\">" + " · ".join(links)
                    + "</p>")
        if not non_book:
            # No "want to read / 45% read" for a program: progress
            # is for books, and an entry saved before this rule is
            # the person's own and is not deleted here.
            parts.append(self._t("<h2>Your reading</h2>")
                         + self._progress_form(work_id))
        parts.append(self._work_collections_html(work_id))
        parts.append(self._notes_html(work_id, note_error, note_values))
        # The editions page the same way, in the order the capped
        # listing always showed; a malformed ``editions_page`` is
        # reported under its heading only, even when there are no
        # other editions to list, and its recovery link keeps the
        # records page.
        if editions_error:
            href = work_href(
                page_value=page if page > 1 else None,
                similar_value=similar_page if similar_page > 1 else None)
            parts.append(
                self._t("<h2>Other editions</h2>")
                + "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ",
                    _esc(editions_error))
                + f"<a href=\"{href}\">"
                + self._t("go to the first page of this work's "
                          "other editions")
                + "</a>.</p>")
        elif editions:
            start = (editions_page - 1) * MAX_RESULTS
            shown = editions[start:start + MAX_RESULTS]
            note = ""
            pager = ""
            if editions_last_page > 1:
                note = (
                    "<p class=\"meta\">"
                    + self._tf(
                        "Showing {0}–{1} of {2} other editions "
                        "(page {3} of {4}).",
                        self._num(start + 1),
                        self._num(start + len(shown)),
                        self._num(len(editions)), editions_page,
                        editions_last_page)
                    + "</p>")
                links = []
                for target, label in (
                        (editions_page - 1, "Previous page"),
                        (editions_page + 1, "Next page")):
                    if not 1 <= target <= editions_last_page:
                        continue
                    href = work_href(
                        page_value=page if page > 1 else None,
                        editions_value=target,
                        similar_value=(similar_page
                                       if similar_page > 1 else None))
                    links.append(
                        f"<a href=\"{href}\">{self._t(label)}</a>")
                pager = ("<p class=\"meta\">"
                         + " · ".join(links) + "</p>")
            parts.append(self._t("<h2>Other editions</h2>") + note
                         + "".join(
                             _record_line(self.node, r, self.lang,
                             available_on_network=self.network.running,
                             own_key=self._own_curator_key())
                             for r in shown)
                         + pager)
        # The look-alikes, under their own heading and in plain
        # words about what is and is not known: a resemblance a
        # reader can check, never an edition claim, never merged
        # into the signed editions above. Paged like the other
        # listings, a malformed ``similar_page`` reported here
        # only, even when there is nothing to list.
        if similar_error:
            href = work_href(
                page_value=page if page > 1 else None,
                editions_value=(editions_page
                                if editions_page > 1 else None))
            parts.append(
                '<h2 id="same-title-author">'
                + _esc(self._t("Same title and author")) + "</h2>"
                + "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ",
                    _esc(similar_error))
                + f"<a href=\"{href}\">"
                + self._t("go to the first page of the works "
                          "with the same title and author")
                + "</a>.</p>")
        elif similar:
            start = (similar_page - 1) * MAX_RESULTS
            shown = similar[start:start + MAX_RESULTS]
            note = ""
            pager = ""
            if similar_last_page > 1:
                note = (
                    "<p class=\"meta\">"
                    + self._tf(
                        "Showing {0}–{1} of {2} works with the "
                        "same title and author (page {3} of {4}).",
                        self._num(start + 1),
                        self._num(start + len(shown)),
                        self._num(len(similar)), similar_page,
                        similar_last_page)
                    + "</p>")
                links = []
                for target, label in (
                        (similar_page - 1, "Previous page"),
                        (similar_page + 1, "Next page")):
                    if not 1 <= target <= similar_last_page:
                        continue
                    href = work_href(
                        page_value=page if page > 1 else None,
                        editions_value=(editions_page
                                        if editions_page > 1 else None),
                        similar_value=target)
                    links.append(
                        f"<a href=\"{href}\">{self._t(label)}</a>")
                pager = ("<p class=\"meta\">"
                         + " · ".join(links) + "</p>")
            parts.append(
                '<h2 id="same-title-author">'
                + _esc(self._t("Same title and author")) + "</h2>"
                + self._t(
                    "<p class=\"meta\">This shelf knows other "
                    "works with the same title and author (accents "
                    "and capitalization aside). They may be other "
                    "editions — or different works that share a "
                    "name. No signed record links them to this "
                    "one, so nothing was merged: you decide.</p>")
                + note
                + "".join(
                    _record_line(self.node, r, self.lang,
                    available_on_network=self.network.running,
                    show_similar=False,
                    own_key=self._own_curator_key())
                    for r in shown)
                + pager)
        if work_id not in self.node.declined or held:
            parts.append(
                self._t("<h2>On your shelf</h2>")
                + f'<p><a href="/remove/{quote(work_id)}">'
                + self._t("Remove from my shelf") + "</a></p>"
                + self._t(
                    "<p class=\"meta\">Removing is local and "
                    "reversible: the next screen says exactly "
                    "what goes and what stays, before anything "
                    "happens.</p>"))
        parts.append(
            f"<p class=\"meta\">{self._t('Work ID:')} "
            f"<code>{_esc(work_id)}</code></p>")
        return self._render(title, "".join(parts))

    # -- removing a book, and the way back -----------------------
    def _removed_link(self) -> str:
        count = len(self.node.declined)
        if not count:
            return ""
        return ('<p class="meta"><a href="/removed">'
                + self._tf("Books and articles you removed ({0})",
                           self._num(count))
                + "</a></p>")

    def _restore_form(self, work_id: str,
                      label: str = "Bring it back") -> str:
        return (
            f'<form action="/restore/{quote(work_id)}" '
            'method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            '<button type="submit">'
            + self._t(label) + "</button></form>")

    def remove_work(self, work_id: str) -> dict:
        """Remove from the shelf, trash first.

        A held copy is stashed verified in the local trash before
        anything is pruned, so "bring it back" returns the text
        itself -- above all for an article written here, whose
        only copy may be this one. If the trash copy cannot be
        written the OSError propagates and nothing is removed.
        The terminal ``unpin`` keeps its old meaning (prune and
        free the space); this is the app's reversible removal."""
        self.node.stash_in_trash(work_id)
        return self.node.unpin(work_id)

    def restore_work(self, work_id: str) -> bool:
        """Undo a removal. A bundled starter classic returns at
        once from the bytes that ship with the software, under
        the record already here; any other book is simply allowed
        again -- this fetches nothing, and its bytes return only
        from a source online or the file again. Returns whether
        the bytes are back now."""
        if self.node.restore_from_trash(work_id):
            self.network.note_local_change()
            return True
        if restore_starter_work(self.node, work_id):
            self.network.note_local_change()
            return True
        self.node.allow_work(work_id)
        self.network.note_local_change()
        return self.node.has_work(work_id)

    def remove_page(self, work_id: str,
                    error: str = "") -> bytes | None:
        """The confirmation step: what removal does and does not
        do, in plain words, before anything happens. Looking at
        this page removes nothing; only the token-guarded POST
        does. A pledged work is explained, never offered."""
        records = self.node.records_for(work_id)
        if not records and work_id not in self.node.manifests:
            return None
        title = records[0].title if records else work_id
        held = self.node.has_work(work_id)
        # An article is called an article here too: the page it
        # waits in learned that in this release, and the question
        # that sends it there says the same word.
        article = bool(records and
                       (getattr(records[0], "kind", "") or ""))
        parts = [self._t("<h1>Remove this article?</h1>"
                         if article else
                         "<h1>Remove this book?</h1>"),
                 f"<p><strong>{_esc(title)}</strong></p>"]
        if error:
            parts.append(f"<p><strong>{_esc(error)}</strong></p>")
        if self.node.is_pledged(work_id):
            parts.append(self._t(
                "<p>This article is covered by a preservation "
                "commitment on this shelf, so it cannot be "
                "removed while that commitment is active. The "
                "protection exists so an article this shelf "
                "promised to keep never goes away by accident.</p>"
                if article else
                "<p>This book is covered by a preservation "
                "commitment on this shelf, so it cannot be "
                "removed while that commitment is active. The "
                "protection exists so a book this shelf promised "
                "to keep never goes away by accident.</p>"))
            parts.append(self._t(
                "<p>That commitment is a collection you follow "
                "here. To remove this work, first stop following "
                "that collection in "
                "<a href=\"/collections\">Collections</a> — "
                "stopping deletes nothing by itself.</p>"))
        else:
            if article:
                parts.append(self._t(
                    "<p>Removing moves <strong>the copy kept on "
                    "this computer</strong> to this shelf's local "
                    "trash and takes the article "
                    "off your shelf listings.</p>" if held else
                    "<p>This article is only in the catalog here "
                    "— there is no copy on this computer. "
                    "Removing takes it off your shelf "
                    "listings.</p>"))
                parts.append(self._t(
                    "<p>The catalog record stays, so the article "
                    "is not erased from existence: it does not "
                    "come back on its own or behind your back, "
                    "nobody else's shelf is touched, and your "
                    "reading progress is kept. You can bring it "
                    "back any time from Books and articles you "
                    "removed, with its text: the trash copy is "
                    "on this computer only, never shared, and "
                    "the space is only freed if you delete it "
                    "for good there.</p>"))
            else:
                parts.append(self._t(
                    "<p>Removing moves <strong>the copy kept on "
                    "this computer</strong> to this shelf's local "
                    "trash and takes the book off "
                    "your shelf listings.</p>") if held else self._t(
                    "<p>This book is only in the catalog here — "
                    "there is no copy on this computer. Removing "
                    "takes it off your shelf listings.</p>"))
                parts.append(self._t(
                    "<p>The catalog record stays, so the book is not "
                    "erased from existence: it does not come back on "
                    "its own or behind your back, nobody else's shelf "
                    "is "
                    "touched, and your reading progress is kept. "
                    "You can bring it back any time from Books and "
                    "articles you removed. A classic that ships "
                    "with the LIV "
                    "returns at once, and a copy that was here "
                    "returns from the local trash, which is "
                    "never shared; the space is only freed if "
                    "you delete it for good there.</p>"))
            parts.append(
                f'<form action="/remove/{quote(work_id)}" '
                'method="post">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                '<button type="submit">'
                + self._t("Yes, remove it") + "</button></form>")
        parts.append(
            f'<p><a href="/work/{quote(work_id)}">'
            + self._t("Cancel — keep this article" if article
                      else "Cancel — keep this book")
            + "</a></p>")
        return self._render(
            self._t("Remove this article?" if article
                    else "Remove this book?"),
            "".join(parts))


    def trash_delete_page(self, work_id: str) -> bytes | None:
        """Confirmation before the irreversible act: looking at
        this page deletes nothing; only the token-guarded POST
        does."""
        if not self.node.in_trash(work_id):
            return None
        records = self.node.records_for(work_id)
        title = records[0].title if records else work_id
        parts = [self._t("<h1>Delete this copy for good?</h1>"),
                 f"<p><strong>{_esc(title)}</strong></p>",
                 '<p class="meta">'
                 + self._tf("Trash copy: {0} on this computer.",
                            display_size(self.lang,
                                         self.node.trash_size(work_id)))
                 + "</p>",
                 self._t("<p>This deletes the only copy kept in the "
                         "local trash on this computer. It cannot "
                         "be undone: bringing the work back "
                         "afterwards would need a source online, "
                         "or the file again.</p>"),
                 f'<form action="/trash-delete/{quote(work_id)}" '
                 'method="post">'
                 f'<input type="hidden" name="token" '
                 f'value="{self.form_token}">'
                 '<button type="submit">'
                 + self._t("Yes, delete it for good")
                 + "</button></form>",
                 '<p><a href="/removed">'
                 + self._t("Cancel — keep the trash copy")
                 + "</a></p>"]
        return self._render(self._t("Delete this copy for good?"),
                            "".join(parts))

    def removed_page(self) -> bytes:
        """Every book and article removed here, each with its way
        back. The catalog record stayed, so titles are real; a
        removal with no record (an operator unpin) shows its ID.
        Named for everything it holds: an article waiting here
        under a books-only name reads as lost."""
        parts = [self._t(
            "<h1>Books and articles you removed</h1>")]
        removed = sorted(self.node.declined)
        if not removed:
            parts.append(self._t(
                "<p>You have not removed any book or article. "
                "Removing one is local and reversible, and it "
                "would wait here to come back.</p>"))
        else:
            parts.append(self._t(
                "<p class=\"meta\">These books and articles are "
                "off your shelf, and they do not come back on "
                "their own — each one only returns if you ask. A "
                "classic that ships with the LIV returns at once; "
                "a copy that was here waits in the local trash "
                "and returns with its text; anything else is "
                "allowed again and needs a source online, or "
                "the file again.</p>"))
            trash_total = sum(
                self.node.trash_size(work_id) for work_id in removed
                if self.node.in_trash(work_id))
            if trash_total:
                # Each copy already states its own size; the total
                # is the number that answers "how much is the
                # trash holding on this computer?".
                parts.append(
                    '<p class="meta">' + self._tf(
                        "The local trash holds {0} in all on this "
                        "computer; that space is only freed by "
                        "deleting a copy for good.",
                        display_size(self.lang, trash_total))
                    + "</p>")
            rows = []
            for work_id in removed:
                records = self.node.records_for(work_id)
                title = (records[0].title if records
                         else work_id)
                author = (records[0].author if records else "")
                rows.append((_fold_for_find(title), work_id, title,
                             author, bool(records)))
            for _, work_id, title, author, known in sorted(rows):
                label = (f'<a href="/work/{quote(work_id)}">'
                         f"{_esc(title)}</a>" if known
                         else f"<code>{_esc(title)}</code>")
                parts.append(
                    '<div class="work"><div class="work-body">'
                    f'<h2 class="work-title">{label}</h2>'
                    + (f'<div class="work-author">{_esc(author)}'
                       "</div>" if author else "")
                    + self._restore_form(work_id)
                    + (self._t(
                        "<p class=\"meta\">Its copy waits in the "
                        "local trash on this computer, so bringing "
                        "it back returns the text itself.</p>")
                       + '<p class="meta">'
                       + self._tf("Trash copy: {0} on this computer.",
                                  display_size(
                                      self.lang,
                                      self.node.trash_size(work_id)))
                       + "</p>"
                       + f'<p><a href="/trash-delete/'
                       f'{quote(work_id)}">'
                       + self._t("Delete the trash copy for good")
                       + "</a></p>"
                       if self.node.in_trash(work_id) else "")
                    + "</div></div>")
        parts.append('<p><a href="/shelf">'
                     + self._t("Back to your shelf") + "</a></p>")
        return self._render(self._t("Books and articles you removed"),
                            "".join(parts))

    def _showing_context(self, work_id: str, kind: str,
                         records=None) -> str:
        """The record context a kept showing is keyed by.

        The one truth for ``_epub_body``, ``_pdf_body``, and the
        preparation check: an EPUB showing depends on the first
        record's title and author (the heading index skips them),
        a PDF showing on the bytes and the language alone."""
        if kind != "epub":
            return ""
        if records is None:
            records = self.node.records_for(work_id)
        return context_digest(
            records[0].title if records else "",
            records[0].author if records else "")

    @staticmethod
    def _showing_kind(records) -> str:
        """Which showing ``read_page`` would build, if any: EPUB
        before PDF, exactly as it chooses; text needs none."""
        if any(r.format == "epub" for r in records):
            return "epub"
        if any(r.format == "pdf" for r in records):
            return "pdf"
        return ""

    def preparation_page(self, work_id: str,
                         destination: str = "",
                         part: int | None = None,
                         find: str = "", passage: int = 0,
                         list_page: int = 0) -> bytes | None:
        """An honest page at once, when opening would be slow.

        A first opening rebuilds a whole EPUB/PDF showing --
        seconds of work on a real classic -- and the reader used
        to answer nothing until the book was ready, so the screen
        simply sat there. When no showing is kept for a held
        EPUB/PDF, this page says in plain words what is happening
        and moves on to the real opening by meta refresh (no
        script runs here); the browser keeps this page on screen
        while the book is prepared, and a plain link is there if
        the refresh does not happen. ``None`` when there is
        nothing to prepare: a kept showing, plain text, or a work
        not held here all go straight to ``read_page``, whose
        honest answers stay the only ones. The extractor never
        runs here, and the kept showing is looked up under the
        same key the bodies use. ``destination`` is a name from
        ``_READ_DESTINATIONS`` or nothing -- never query text."""
        records = self.node.records_for(work_id)
        kind = self._showing_kind(records)
        if not kind or not self.node.has_work(work_id):
            return None
        if self.node.render_cache.get(
                work_id, kind, self.lang,
                self._showing_context(work_id, kind, records)) \
                is not None:
            return None
        fragment = _READ_DESTINATIONS.get(destination, "")
        if find and not fragment:
            fragment = (f"#trecho-{passage}" if passage else
                        "#ocorrencias" if list_page else "#trecho-1")
        # The real opening keeps the ask whole -- the saved place,
        # the part, or the searched passage -- so preparing a long
        # book never drops the reader back at its first page. The
        # passage rides URL-encoded and is only searched for.
        ask = {"open": "1"}
        if destination in _READ_DESTINATIONS:
            ask["to"] = destination
        if part is not None:
            ask["parte"] = str(part)
        if find:
            ask["achar"] = find[:MAX_QUERY_LENGTH]
            if passage:
                ask["trecho"] = str(passage)
            if list_page:
                ask["lista"] = str(list_page)
        opening = (f"/read/{quote(work_id)}?"
                   + urlencode(ask) + fragment)
        title = records[0].title
        body = (
            f"<h1>{_esc(title)}</h1>"
            '<p class="reading-strip">'
            + self._t(
                "LIV is preparing this book for reading. The first "
                "opening takes longer; on a slow computer it can "
                "take a minute or more -- you do not need to do "
                "anything: this page moves on by itself and takes "
                "you to the book as soon as it is ready. After "
                "that, this book opens right away on this "
                "machine.")
            + "</p>"
            '<p class="meta">'
            + self._t(
                "An update alone does not charge this again. A "
                "book can be prepared again if the way books are "
                "shown changes, if you switch language, or if its "
                "kept showing was cleared or made room for other "
                "books.")
            + "</p>"
            f'<p><a class="work-action" href="{_esc(opening)}">'
            + self._t("Open now") + "</a></p>")
        return self._render(title, body, refresh_url=opening)

    def _reading_footer(self, work_id: str, records, size: int,
                        chosen: int, total: int,
                        extra: str = "", end: str = "") -> str:
        """The end of a reading: progress, and for an article the
        reaction itself.

        Finishing an article and reacting to it is one gesture, so
        the last part carries the same like row and the same
        comments as the record page -- one rendering each, the same
        tokens and submission identities, returning here -- instead
        of sending the reader to discover that the social half
        lives under "About this work". An earlier part only points
        to the end, so a long article never repeats a comment list
        per part. A short article's progress folds to one line (the
        bookmark one click open, never lost); a long one, and every
        book, keeps it open exactly as before. Books gain no social
        block here: a book page can be a megabyte already, and its
        notes keep their home on the record."""
        progress = extra + self._progress_form(
            work_id, return_to="read", part=chosen,
            part_total=total)
        article = any(getattr(r, "is_article", False)
                      for r in records)
        if article and total == 1 and size <= SHORT_ARTICLE_BYTES:
            foot = ('<details class="reading-progress"><summary>'
                    + self._t("Your reading")
                    + "</summary>" + progress + "</details>")
        else:
            foot = self._t("<h2>Your reading</h2>") + progress
        if not article:
            # The book says it ended before the manual form asks
            # for a percent: the end block is the gesture, the
            # form below stays for every other correction.
            return (self._book_end_html(work_id, records, chosen,
                                        total, end) + foot)
        if chosen < total:
            return (foot + '<p class="meta">'
                    f'<a href="/read/{quote(work_id)}'
                    f'?parte={total}#notes">'
                    + self._t("Like and comments are at the end of "
                              "the reading")
                    + "</a></p>")
        return (foot
                + self._like_html(work_id, return_to="read",
                                  return_part=chosen)
                + self._notes_html(work_id, return_to="read",
                                   return_part=chosen))

    def _does_not_open_here(self, records) -> str:
        """Why a kept work has no reading here, and the way out.

        One wording for the record page and the reading address,
        by the format the signed records declare -- a claim, which
        is why no sentence promises what the bytes really are.
        The download of anything LIV does not read arrives as a
        plain ``.bin`` attachment, so the path out says that too:
        renaming the ending is the step nobody guesses. ``""``
        when no record declares a known book format (a non-book
        already carries its own notice; a blank format claims
        nothing to explain).
        """
        formats = {(r.format or "").strip().lower().lstrip(".")
                   for r in records}
        if formats & {"docx", "odt", "doc"}:
            return self._t(
                "<p><strong>Kept, but it does not open here "
                "inside yet.</strong> LIV does not read Word "
                "or ODT documents in place. Download the "
                "verified copy to open it in your word "
                "processor, or export it as PDF or EPUB and "
                "add that copy to read it here.</p>")
        if formats & {"html", "htm"}:
            return self._t(
                "<p><strong>Kept, but it does not open here "
                "inside yet.</strong> LIV does not read HTML "
                "pages in place, and nothing in a saved page — "
                "scripts and links included — ever runs here. "
                "The verified download arrives as a plain .bin "
                "file, so nothing opens by itself; to open it "
                "outside, change the ending to .html and open "
                "it in your browser, only if you trust where it "
                "came from. To read it here, save the book as "
                "EPUB, PDF, or plain text and add that copy.</p>")
        if formats & {"mobi", "azw", "azw3"}:
            return self._t(
                "<p><strong>Kept, but it does not open here "
                "inside yet.</strong> LIV does not read MOBI or "
                "AZW e-books in place — the format of a dedicated "
                "e-reader. The verified download arrives as a "
                "plain .bin file, so nothing opens by itself; to "
                "use it outside, change the ending back to .mobi "
                "(or .azw3) for your e-reader. To read it here, "
                "convert the book to EPUB and add that copy.</p>")
        if "rtf" in formats:
            return self._t(
                "<p><strong>Kept, but it does not open here "
                "inside yet.</strong> LIV does not read RTF "
                "documents in place. The verified download "
                "arrives as a plain .bin file, so nothing opens "
                "by itself; to open it outside, change the "
                "ending to .rtf for your word processor. To read "
                "it here, export it as PDF, EPUB, or plain text "
                "and add that copy.</p>")
        known = sorted(formats & {"fb2", "djvu", "cbz", "cbr",
                                   "chm", "tex"})
        if known:
            return self._tf(
                "<p><strong>Kept, but it does not open here "
                "inside yet.</strong> LIV does not read {0} in "
                "place. The verified download arrives as a plain "
                ".bin file, so nothing opens by itself; to use it "
                "outside, change the ending back to .{1}. To read "
                "it here, convert the book to EPUB or PDF and add "
                "that copy.</p>",
                _esc(known[0].upper()), _esc(known[0]))
        return ""

    def _damaged_copy_html(self, work_id: str, damage) -> str:
        """The truth about a damaged copy, and the ways back.

        Hidden clients damaged a book of the reader's own on
        disk and were told the copy had not arrived yet, with a
        network that does not exist as the only door.  The book
        was here whole; a piece of it is gone or no longer
        checks out, so LIV will not hand over bytes it cannot
        verify -- and the repairs that exist today are named:
        the safety copy, or the original file added again,
        which really does repair it, because the same bytes
        are the same work.  ``damage`` is the counted pieces
        when they can be counted cheaply, else ``None`` for a
        copy whose pieces are present but failed verification
        when asked for."""
        counted = (" " + self._tf(
            "{0} of its {1} [[1:piece|pieces]] "
            "[[0:is|are]] missing or no longer "
            "[[0:checks|check]] out.",
            self._num(damage[0]), self._num(damage[1]))
            if damage else " " + self._t(
                "At least one piece of it no longer checks out."))
        return (
            self._t(
                "<p><span class=\"badge\">damaged here</span> "
                "<strong>This book is on your shelf, but its copy "
                "here is damaged.</strong> It was here whole -- "
                "this is not a book that never arrived.")
            + counted + " " + self._t(
                "A disk can do this quietly, and LIV only found "
                "it because every piece is checked against its "
                "fingerprint: it will not show or hand over bytes "
                "it cannot verify, so the damaged copy is not "
                "served as if it were the book. Nothing else on "
                "your shelf is touched by this.</p>")
            + self._t(
                "<p>What you can do, with no network: if you "
                "still have the original file, "
                "<a href=\"/add\">add it again</a> -- the same "
                "bytes are the same work, and adding them repairs "
                "this copy. If you made a "
                "<a href=\"/backup\">safety copy</a> before the "
                "damage, the whole book is in there, and that "
                "page says how a shelf comes back from one. The "
                "catalog record, your progress, and your notes "
                "stay exactly as they are either way.</p>"))

    def damaged_page(self, work_id: str,
                     failed: bool = False) -> bytes | None:
        """The damaged-copy page, or ``None`` when that is not
        what happened.  ``failed`` says the bytes were asked for
        and verification refused them, which with a held
        manifest is damage even when every piece is present.
        A work that truly is not here stays ``None``, and keeps
        its honest 404."""
        damage = _copy_damage(self.node, work_id)
        if damage is None and not (
                failed and work_id in self.node.manifests
                and work_id not in self.node.declined):
            return None
        records = self.node.records_for(work_id)
        title = records[0].title if records else work_id
        return self._render(
            title,
            f"<h1{_lang_attr(records)}>{_esc(title)}</h1>"
            + self._damaged_copy_html(work_id, damage)
            + f"<p><a href=\"/work/{quote(work_id)}\">"
            + self._t("About this work") + "</a></p>")

    def read_page(self, work_id: str, part: int | None = None,
                  destination: str = "", find: str = "",
                  passage: int = 0,
                  list_page: int = 0) -> bytes | None:
        """TXT in place as plain text, MD rendered through the closed
        subset in ``markdown.py``, EPUB/PDF in place as extracted
        plain text. Returns None when the work is not held or no
        record claims a readable format. A work claimed as EPUB or
        PDF whose bytes do not parse as one gets an honest page and
        the download, never a rendering of whatever the bytes
        actually are.

        A book longer than one page is read whole in parts, each
        part under the same per-page character cap, with plain
        previous/next navigation: the cap bounds a page, never the
        book. ``part`` clamps with grace; without it, a saved place
        (``destination``) or a searched passage (``find``, searched
        for and echoed back escaped) opens the part that carries
        it. A book that fits one page renders exactly as it always did.
        The kept showing is the whole book, split here, so progress,
        the chapter index, and the book's own links keep their
        anchors and simply lead to the right part."""
        records = self.node.records_for(work_id)
        if not any(r.format in _READABLE_FORMATS for r in records):
            # Held here and simply not readable here is not "not
            # on this shelf": a MOBI followed to its reading
            # address used to meet that false 404. Only a work
            # this shelf does not hold (or cannot verify) is None.
            if not records:
                return None
            if not self.node.has_work(work_id):
                return self.damaged_page(work_id)
            notice = self._does_not_open_here(records) or self._t(
                "<p><strong>Kept, but it does not open here "
                "inside.</strong> LIV cannot read this file in "
                "place and never runs it; the verified download "
                "arrives as a plain .bin file, so nothing opens "
                "by itself.</p>")
            return self._render(
                records[0].title,
                f"<h1{_lang_attr(records)}>"
                f"{_esc(records[0].title)}</h1>"
                + self._t(
                    "<p>This work is on this shelf, kept whole — "
                    "only reading it here inside is missing.</p>")
                + notice
                + f"<p><a href=\"/work/{quote(work_id)}\">"
                + self._t("About this work") + "</a> · "
                + f"<a href=\"/download/{quote(work_id)}\">"
                + self._t("Download verified copy") + "</a></p>")
        try:
            data = self.node.get_work(work_id)
        except KeyError:
            return None
        except IntegrityError:
            # Here once, damaged since: the truth, never the
            # false 404 of a book that is not on this shelf.
            return self.damaged_page(work_id, failed=True)
        title = records[0].title
        lang = _lang_attr(records)
        header = (
            f"<h1{lang}>{_esc(title)}</h1>"
            f"<p class=\"meta\"><a href=\"/work/{quote(work_id)}\">{self._t('About this work')}</a> · "
            f"<a href=\"/download/{quote(work_id)}\">{self._t('Download verified copy')}</a></p>"

            + self._book_search_form(work_id, find)
        )
        def footer(chosen, total, extra="", end=""):
            return self._reading_footer(
                work_id, records, len(data), chosen, total, extra,
                end=end)
        entry = self.reading.get(work_id)
        if any(r.format == "epub" for r in records):
            epub, entries, total = self._epub_body(data, work_id)
            # No characters read is no book read (broken or empty):
            # that page explains itself and gets no end block.
            epub_end = self._showing_end(epub) if total > 0 else ""
            named = _chapter_display_labels(entries, self.lang)
            target = None
            exact = False
            if entry is not None and entry.place:
                for anchor, heading, _ in entries:
                    if anchor == entry.place:
                        target, exact = (anchor, named[anchor]), True
                        break
            # A part really saved from the reading page beats
            # the percent's approximate chapter: the chapter at
            # or before a typed percent can sit parts away from
            # where the reader actually was.
            if (target is None and entry is not None
                    and not entry.part
                    and 0 < entry.percent < 100
                    and entries and total > 0):
                # The last indexed heading at or before the typed
                # percent of the book's characters; none, when the
                # percent still falls before the first heading.
                place = entry.percent * total / 100
                for anchor, heading, offset in entries:
                    if offset > place:
                        break
                    target = (anchor, named[anchor])
            if target is not None:
                # The Continue-reading card lands here without the
                # home page ever opening the book. An ordinary
                # chapter's anchor is the empty span before its
                # printed title, not the heading itself; leaving
                # the span out sent Continue back to the top.
                epub = re.sub(
                    rf'(<(?:h[1-6]|p|span) id="{re.escape(target[0])}")',
                    r'<span id="continuar"></span>\1', epub, count=1)
            parts = _split_showing(epub, MAX_READ_CHARS)
            part_place = (None if target is not None
                          else self._continue_part(parts, entry))
            chosen = self._choose_part(
                parts, part, destination,
                continue_part=part_place[0] if part_place else 0)
            chosen, shown, passage_strip = self._with_passages(
                parts, chosen, find, work_id,
                movable=part is None and destination != "continuar",
                passage=passage, list_page=list_page,
                chapter_labels=named,
                left_out=(self._search_left_out(epub, epub_end)
                          if find else ""))
            anchors = _anchor_parts(parts)
            strip = self._rewrite_anchor_links(
                self._reading_strip(entry, target, exact,
                                    part_place=part_place),
                work_id, chosen, anchors)
            return self._render(
                title, header + strip + passage_strip
                + self._chapter_mark_form(work_id, entries, entry)
                + self._parts_nav(work_id, chosen, len(parts),
                                  opening=True)
                + f"<article{lang}>"
                + self._with_mark_here(
                    self._rewrite_anchor_links(
                        shown, work_id, chosen, anchors),
                    work_id, entries, entry)
                + "</article>"
                + self._parts_nav(work_id, chosen, len(parts))
                # Marking the place where the reading actually
                # stops -- at the end -- not only back at the top
                # of a whole book. The same form, the same
                # server-side percent; no script either way.
                + footer(chosen, len(parts),
                         self._chapter_mark_form(
                             work_id, entries, entry),
                         end=epub_end))
        if any(r.format == "pdf" for r in records):
            # A PDF already reads page by page inside the showing;
            # a long one now also splits into reading parts at its
            # own page boundaries, outline and page links leading
            # to the part that carries their page.
            showing = self._pdf_body(data, work_id)
            # A PDF with no page shown, or only its outline, was
            # not read here; its own note is the whole answer.
            pdf_end = (self._showing_end(showing)
                       if 'id="page-' in showing and self._t(
                           "No text or page images could be "
                           "extracted from this PDF — only its "
                           "outline and internal links could be "
                           "read here.") not in showing else "")
            parts = _split_showing(showing, MAX_READ_CHARS)
            part_place = self._continue_part(parts, entry)
            chosen = self._choose_part(
                parts, part, destination,
                continue_part=part_place[0] if part_place else 0)
            chosen, shown, passage_strip = self._with_passages(
                parts, chosen, find, work_id,
                movable=part is None and destination != "continuar",
                passage=passage, list_page=list_page,
                left_out=(self._search_left_out(showing, pdf_end)
                          if find else ""))
            return self._render(
                title, header
                + self._reading_strip(entry, part_place=part_place)
                + passage_strip
                + self._parts_nav(work_id, chosen, len(parts),
                                  opening=True)
                + f"<article{lang}>"
                + self._rewrite_anchor_links(
                    shown, work_id, chosen, _anchor_parts(parts))
                + "</article>"
                + self._parts_nav(work_id, chosen, len(parts))
                + footer(chosen, len(parts), end=pdf_end))
        # In the encoding it was saved in: a legacy Windows-1252
        # or BOM-marked UTF-16 text reads as its words, not as
        # replacement characters. Text keeps no kept showing, so
        # no cache holds the old decoding either.
        text, unreadable = decode_plain_text_report(data)
        # A damaged passage is named, never silently spread: the
        # accents that survived read correctly, and the places
        # that did not show as the replacement character.
        damage = (("<p class=\"meta\">" + self._tf(
            "This file has {0} [[0:place|places]] that could not "
            "be read, shown as � where they fall. The rest of the "
            "text reads as it was saved; the verified download "
            "is the exact file, damage included.",
            self._num(unreadable)) + "</p>")
            if unreadable else "")
        # An empty file was not read; a damaged one ends damaged.
        text_end = ("" if not text.strip()
                    else "damaged" if unreadable else "whole")
        # Damage is a cut of its own kind: the places shown as �
        # were not read, so a search over them swears nothing
        # about the whole file. No download promise -- the exact
        # file carries the same damage, as the note above says.
        text_left_out = (self._left_out_sentence([self._tf(
            "{0} [[0:place|places]] that could not be read, "
            "shown as �", self._num(unreadable))], download=False)
            if unreadable and find else "")
        if any(r.format == "md" for r in records) \
                and len(text) <= MAX_MARKDOWN_CHARS:
            # Markdown reads as the article it is -- headings,
            # emphasis, lists, tables, footnotes -- through the
            # closed renderer in markdown.py: every tag generated
            # here, every word of the work escaped, no raw HTML,
            # no remote image ever loaded. Split, searched, and
            # anchored exactly like the other showings, so a long
            # article reads in parts and its footnotes and
            # headings lead to the part that carries them.
            showing = render_markdown(
                text,
                image_label=self._t("Image (not loaded)"),
                notes_label=self._t("Footnotes"))
            parts = _split_showing(showing, MAX_READ_CHARS) or [""]
            part_place = self._continue_part(parts, entry)
            chosen = self._choose_part(
                parts, part, destination,
                continue_part=part_place[0] if part_place else 0)
            chosen, shown, passage_strip = self._with_passages(
                parts, chosen, find, work_id,
                movable=part is None and destination != "continuar",
                passage=passage, list_page=list_page,
                left_out=text_left_out)
            return self._render(
                title, header + damage
                + self._reading_strip(entry, part_place=part_place)
                + passage_strip
                + self._parts_nav(work_id, chosen, len(parts),
                                  opening=True)
                + f'<article class="markdown"{lang}>'
                + self._rewrite_anchor_links(
                    shown, work_id, chosen, _anchor_parts(parts))
                + "</article>"
                + self._parts_nav(work_id, chosen, len(parts))
                + footer(chosen, len(parts), end=text_end))
        oversized = ""
        if any(r.format == "md" for r in records):
            oversized = self._t(
                "<p class=\"meta\">This Markdown work is too "
                "large to show with formatting here, so it reads "
                "as plain text, whole, in parts. The verified "
                "download is the exact file.</p>")
        parts = _split_text(text, MAX_READ_CHARS) or [""]
        part_place = self._continue_part(parts, entry)
        chosen = self._choose_part(
            parts, part, destination, plain=True,
            continue_part=part_place[0] if part_place else 0)
        chosen, shown, passage_strip = self._with_passages(
            parts, chosen, find, work_id, plain=True,
            movable=part is None and destination != "continuar",
            passage=passage, list_page=list_page,
            left_out=text_left_out)
        body = (
            header + damage
            + self._reading_strip(entry, part_place=part_place)
            + oversized
            + passage_strip
            + self._parts_nav(work_id, chosen, len(parts),
                              opening=True)
            + f"<article{lang}><pre>{shown}</pre></article>"
            + self._parts_nav(work_id, chosen, len(parts))
            + footer(chosen, len(parts), end=text_end)
        )
        return self._render(title, body)

    def _summary_html(self, blocks, work_id: str,
                      state: dict, depth: int) -> str:
        """A section's label inside its ``<summary>``: the
        summary blocks' escaped segments in order (emphasis
        and vetted internal links as elsewhere), an image
        stated on the label shown on it, a nested section
        rebuilt inside it. No paragraph wrapper and no
        attribute or style from the book, beyond the
        label's stated language, keep-together, writing
        mode, text orientation, and text combine on one
        span —
        the label has no block element to carry them."""
        _load_text_extractors()
        pieces = []
        for block in blocks:
            if isinstance(block, EpubDetails):
                pieces.append(self._details_html(
                    block, work_id, state, depth + 1))
            elif isinstance(block, EpubFigure):
                pieces.append(self._figure_html(
                    block, work_id, state, depth + 1))
            elif isinstance(block, str):
                if state["budget"] <= 0:
                    state["truncated"] = True
                    state["cut"] = True
                    break
                if (isinstance(block, EpubParagraph)
                        and len(block) <= state["budget"]
                        and getattr(block, "kind", "p") != "hr"):
                    piece = _paragraph_html(block)
                    language = _stated_lang_attr(block)
                    writing = _break_inside_declarations(block)
                    writing.extend(
                        _orphans_widows_declarations(block))
                    writing.extend(
                        _writing_mode_declarations(block))
                    writing.extend(
                        _text_orientation_declarations(block))
                    writing.extend(
                        _text_combine_declarations(block))
                    if language or writing:
                        style = (
                            ' style="' + ";".join(writing) + '"'
                            if writing else "")
                        piece = (f"<span{language}{style}>"
                                 f"{piece}</span>")
                    pieces.append(_target_span(state, block) + piece)
                else:
                    pieces.append(
                        _esc(block[:state["budget"]]))
                if len(block) > state["budget"]:
                    state["truncated"] = True
                    state["cut"] = True
                    state["budget"] = 0
                    break
                state["budget"] -= len(block)
            else:
                pieces.append(
                    f'<img src="/image/{quote(work_id)}/'
                    f'{block.index}" alt="{_esc(block.alt)}" '
                    f'loading="lazy"{_image_style(block)}>')
        return " ".join(piece for piece in pieces if piece)

    def _details_html(self, block: EpubDetails, work_id: str,
                      state: dict, depth: int = 0) -> str:
        """One collapsible section rebuilt bare: a
        ``<details>`` carrying only the book's stated
        ``open`` (present only when the book stated it)
        and stated keep-together, line counts, and
        last-line alignment as the fixed declarations
        they name, a
        bare ``<summary>`` around the escaped label when the
        book stated one (without one, the browser supplies
        its own default label), and the content blocks
        rendered as at chapter level. No other attribute or
        style from the book is read, and no script is needed:
        the browser's own disclosure folds the content, at
        the reader's own styling. The display budget counts
        the section's plain text, summary and content alike."""
        _load_text_extractors()
        summary_blocks = getattr(block, "summary_blocks", [])
        content = getattr(block, "blocks", [])
        if not isinstance(summary_blocks, list):
            summary_blocks = []
        if not isinstance(content, list):
            content = []
        if not summary_blocks and not content:
            return ""
        if depth >= 16:
            # Extraction caps nesting far below this; a
            # hand-built section past it reads as its plain
            # text, escaped.
            shown = _esc(str(block)[:state["budget"]])
            if len(block) > state["budget"]:
                state["truncated"] = True
                state["cut"] = True
                state["budget"] = 0
            else:
                state["budget"] -= len(block)
            return f"<p>{shown}</p>" if shown else ""
        if state["budget"] <= 0 and len(block) > 0:
            state["truncated"] = True
            state["cut"] = True
            return ""
        budget_before = state["budget"]
        declarations = _break_inside_declarations(block)
        declarations.extend(
            _orphans_widows_declarations(block))
        declarations.extend(
            _align_last_declarations(block))
        style = (' style="' + ";".join(declarations) + '"'
                 if declarations else "")
        parts = [f"<details open{style}>"
                 if block.is_open is True
                 else f"<details{style}>"]
        if summary_blocks:
            # The label's own stated last-line alignment
            # rides the <summary> itself — a block
            # container, where the property applies; the
            # section's declaration above is inherited by
            # it where the label states none nearer, as
            # the summary block already carries the
            # effective value either way.
            summary_declarations = []
            for summary_block in summary_blocks:
                if isinstance(summary_block, EpubParagraph):
                    summary_declarations = (
                        _align_last_declarations(
                            summary_block))
                    break
            summary_style = (
                ' style="'
                + ";".join(summary_declarations) + '"'
                if summary_declarations else "")
            parts.append(
                f"<summary{summary_style}>"
                + self._summary_html(
                    summary_blocks, work_id, state, depth)
                + "</summary>")
        if not state["cut"]:
            parts.append(self._epub_blocks_html(
                content, work_id, state, depth + 1))
        parts.append("</details>")
        if len(block) > budget_before:
            state["truncated"] = True
            state["cut"] = True
            state["budget"] = 0
        elif not state["cut"]:
            state["budget"] = budget_before - len(block)
        return "".join(parts)

    def _figure_html(self, block: EpubFigure, work_id: str,
                     state: dict, depth: int = 0) -> str:
        """One captioned figure rebuilt bare: a ``<figure>``
        around the content blocks rendered as at chapter
        level, with a bare ``<figcaption>`` around the
        escaped caption where the book places it — before
        the content, after it, or between blocks,
        carrying the book's stated keep-together as the
        one fixed declaration it names and no other
        attribute or style. An
        image directly in the figure or its caption shows
        its alternative text only as alternative text: the
        book stated its caption, so none is invented from
        the alternative text beside it. A stated but empty
        or hidden caption renders no ``<figcaption>``. The
        display budget counts the figure's plain text,
        caption and content alike."""
        _load_text_extractors()
        caption_blocks = getattr(block, "caption_blocks", [])
        content = getattr(block, "blocks", [])
        if not isinstance(caption_blocks, list):
            caption_blocks = []
        if not isinstance(content, list):
            content = []
        if not caption_blocks and not content:
            return ""
        caption_at = getattr(block, "caption_at", len(content))
        if (not isinstance(caption_at, int)
                or isinstance(caption_at, bool)):
            caption_at = len(content)
        caption_at = max(0, min(caption_at, len(content)))
        if depth >= 16:
            # Extraction caps nesting far below this; a
            # hand-built figure past it reads as its plain
            # text, escaped.
            shown = _esc(str(block)[:state["budget"]])
            if len(block) > state["budget"]:
                state["truncated"] = True
                state["cut"] = True
                state["budget"] = 0
            else:
                state["budget"] -= len(block)
            return f"<p>{shown}</p>" if shown else ""
        if state["budget"] <= 0 and len(block) > 0:
            state["truncated"] = True
            state["cut"] = True
            return ""
        budget_before = state["budget"]
        declarations = _break_inside_declarations(block)
        declarations.extend(
            _orphans_widows_declarations(block))
        declarations.extend(
            _align_last_declarations(block))
        style = (' style="' + ";".join(declarations) + '"'
                 if declarations else "")
        parts = [f"<figure{style}>"]
        parts.append(self._epub_blocks_html(
            content[:caption_at], work_id, state, depth + 1,
            in_figure=True))
        if caption_blocks and not state["cut"]:
            parts.append(
                "<figcaption>"
                + self._epub_blocks_html(
                    caption_blocks, work_id, state, depth + 1,
                    in_figure=True)
                + "</figcaption>")
        if not state["cut"]:
            parts.append(self._epub_blocks_html(
                content[caption_at:], work_id, state,
                depth + 1, in_figure=True))
        parts.append("</figure>")
        if len(block) > budget_before:
            state["truncated"] = True
            state["cut"] = True
            state["budget"] = 0
        elif not state["cut"]:
            state["budget"] = budget_before - len(block)
        return "".join(parts)

    def _epub_blocks_html(self, blocks, work_id: str,
                          state: dict, depth: int = 0,
                          in_figure: bool = False) -> str:
        """One block flow as HTML — a chapter's, a
        collapsible section's content, or a captioned
        figure's content or caption — with lists, tables,
        and definition lists grouped where they run together
        and consecutive blocks of one stated multi-column
        kind inside one fixed multi-column box.
        ``state`` carries the display budget across chapters
        and groups: text past it and everything placed
        after it stays out, and the cut is reported there.
        ``in_figure`` marks a figure's own blocks: an image
        there is shown bare, its alternative text staying
        alternative text beside the book's own caption,
        instead of gaining an invented one."""
        _load_text_extractors()
        parts = []
        in_list = ""  # "ul"/"ol" while a list is open
        list_numbered = False  # an item carried its number
        in_table = False
        in_dl = False
        in_columns = ""  # the open multi-column kind, if any
        for block in blocks:
            is_item = (isinstance(block, str)
                       and getattr(block, "kind", "p") == "li")
            is_row = (isinstance(block, str)
                      and getattr(block, "kind", "p") == "tr")
            is_definition = (isinstance(block, str) and getattr(
                block, "kind", "p") in ("dt", "dd"))
            # Consecutive blocks stamped with one stated
            # multi-column kind read inside one fixed
            # multi-column box, balancing across its
            # columns as the book set them; a block of
            # another kind (or none) closes the box, the
            # list/table/definition list inside it first.
            # A ``span`` block — the heading or figure
            # the book sets across every column — is no
            # box of its own: it closes the columns,
            # reads at the full width, and the blocks
            # after it reopen their box.
            columns_kind = _columns_kind(block)
            if columns_kind == "span":
                columns_kind = ""
            if columns_kind != in_columns:
                if in_list:
                    parts.append(f"</{in_list}>")
                    in_list = ""
                    list_numbered = False
                if in_table:
                    parts.append("</table></div>")
                    in_table = False
                if in_dl:
                    parts.append("</dl>")
                    in_dl = False
                if in_columns:
                    parts.append("</div>")
                    in_columns = ""
                if columns_kind:
                    declarations = _columns_declarations(block)
                    parts.append(
                        '<div style="'
                        + ";".join(declarations) + '">')
                    in_columns = columns_kind
            if in_list and not is_item:
                parts.append(f"</{in_list}>")
                in_list = ""
                list_numbered = False
            if in_table and not is_row:
                parts.append("</table></div>")
                in_table = False
            if in_dl and not is_definition:
                parts.append("</dl>")
                in_dl = False
            # The place a vetted link names, under the generated
            # name the link clicks. A group answers before itself;
            # a text block carries it inside, below.
            target = _target_span(state, block)
            if target and isinstance(
                    block, (EpubDetails, EpubFigure)):
                parts.append(target)
                target = ""
            if isinstance(block, EpubDetails):
                parts.append(self._details_html(
                    block, work_id, state, depth))
                if state["cut"]:
                    break
            elif isinstance(block, EpubFigure):
                parts.append(self._figure_html(
                    block, work_id, state, depth))
                if state["cut"]:
                    break
            elif isinstance(block, str):
                if state["budget"] <= 0:
                    if in_table:
                        parts.append("</table></div>")
                        in_table = False
                    if in_dl:
                        parts.append("</dl>")
                        in_dl = False
                    state["truncated"] = True
                    state["cut"] = True
                    break
                if (isinstance(block, EpubParagraph)
                        and len(block) <= state["budget"]):
                    inner = _paragraph_html(block)
                else:
                    inner = _esc(block[:state["budget"]])
                if target and getattr(block, "kind", "p") == "hr":
                    parts.append(target)  # a bare rule holds nothing
                    target = ""
                elif target and not (
                        is_row and len(block) <= state["budget"]):
                    inner = target + inner
                    target = ""
                if is_row and len(block) <= state["budget"]:
                    if target:
                        # A row a link names answers just before its
                        # table, never as a span inside the grid.
                        if in_table:
                            parts.append("</table></div>")
                            in_table = False
                        parts.append(target)
                        target = ""
                    # Consecutive rows are one table, wrapped
                    # so a wide one scrolls sideways on a
                    # small screen instead of breaking the page.
                    if not in_table:
                        parts.append(
                            '<div class="tablewrap"><table>')
                        in_table = True
                    parts.append(_row_html(block, inner))
                elif is_item:
                    # An ordered list keeps its numbers: the
                    # extraction counted each item (start,
                    # value, reversed), and the value rides
                    # here so a screen reader announces the
                    # book's own numbering. A continuation
                    # paragraph of a numbered item reads as a
                    # paragraph, never as a renumbered item.
                    list_kind = getattr(block, "list_kind", "")
                    if list_kind not in ("ul", "ol"):
                        list_kind = "ul"
                    value = getattr(block, "list_value", None)
                    if not isinstance(value, int) or isinstance(
                            value, bool):
                        value = None
                    if (list_kind == "ol" and value is None
                            and in_list == "ol" and list_numbered):
                        parts.append("</ol>")
                        in_list = ""
                        list_numbered = False
                        parts.append(
                            f"<p{_dir_attr(block)}{_stated_lang_attr(block)}"
                            f"{_align_attr(block)}>{inner}</p>")
                    else:
                        if in_list and (in_list != list_kind
                                        or getattr(block,
                                                   "list_new",
                                                   False)):
                            parts.append(f"</{in_list}>")
                            in_list = ""
                            list_numbered = False
                        if not in_list:
                            parts.append(f"<{list_kind}>")
                            in_list = list_kind
                        marker = (f' value="{value}"'
                                  if list_kind == "ol"
                                  and value is not None else "")
                        if value is not None:
                            list_numbered = True
                        # The book's marker style (letters,
                        # roman numerals, a bullet shape),
                        # re-checked against the allowlist so
                        # no book CSS text reaches the page;
                        # combined with any stated alignment
                        # in one style attribute.
                        declarations = []
                        align = getattr(block, "align", "")
                        if align in ("left", "right", "center",
                                     "justify", "start",
                                     "end"):
                            declarations.append(
                                f"text-align:{align}")
                        declarations.extend(
                            _align_last_declarations(block))
                        declarations.extend(
                            _indent_declarations(block))
                        declarations.extend(
                            _line_height_declarations(block))
                        declarations.extend(
                            _inset_declarations(block))
                        declarations.extend(
                            _shaded_declarations(block))
                        declarations.extend(
                            _bordered_declarations(block))
                        declarations.extend(
                            _border_radius_declarations(
                                block))
                        declarations.extend(
                            _box_shadow_declarations(
                                block))
                        declarations.extend(
                            _text_shadow_declarations(
                                block))
                        declarations.extend(
                            _filter_declarations(
                                block))
                        declarations.extend(
                            _transform_declarations(
                                block))
                        declarations.extend(
                            _mix_blend_mode_declarations(
                                block))
                        declarations.extend(
                            _background_blend_mode_declarations(
                                block))
                        declarations.extend(
                            _isolation_declarations(
                                block))
                        declarations.extend(
                            _box_decoration_break_declarations(
                                block))
                        declarations.extend(
                            _hyphenate_character_declarations(
                                block))
                        declarations.extend(
                            _initial_letter_declarations(
                                block))
                        declarations.extend(
                            _text_box_trim_declarations(
                                block))
                        declarations.extend(
                            _text_box_edge_declarations(
                                block))
                        declarations.extend(
                            _margin_trim_declarations(
                                block))
                        declarations.extend(
                            _initial_letter_align_declarations(
                                block))
                        declarations.extend(
                            _font_palette_declarations(
                                block))
                        declarations.extend(
                            _overflow_anchor_declarations(
                                block))
                        declarations.extend(
                            _hyphenate_limit_chars_declarations(
                                block))
                        declarations.extend(
                            _hyphenate_limit_lines_declarations(
                                block))
                        declarations.extend(
                            _hyphenate_limit_zone_declarations(
                                block))
                        declarations.extend(
                            _overflow_declarations(
                                block))
                        declarations.extend(
                            _scroll_behavior_declarations(
                                block))
                        declarations.extend(
                            _overscroll_behavior_declarations(
                                block))
                        declarations.extend(
                            _scroll_snap_type_declarations(
                                block))
                        declarations.extend(
                            _scroll_snap_align_declarations(
                                block))
                        declarations.extend(
                            _scroll_snap_stop_declarations(
                                block))
                        declarations.extend(
                            _scroll_margin_declarations(
                                block))
                        declarations.extend(
                            _scroll_padding_declarations(
                                block))
                        declarations.extend(
                            _scrollbar_width_declarations(
                                block))
                        declarations.extend(
                            _scrollbar_color_declarations(
                                block))
                        declarations.extend(
                            _scrollbar_gutter_declarations(
                                block))
                        declarations.extend(
                            _cursor_declarations(block))
                        declarations.extend(
                            _user_select_declarations(block))
                        declarations.extend(
                            _touch_action_declarations(
                                block))
                        declarations.extend(
                            _font_feature_settings_declarations(
                                block))
                        declarations.extend(
                            _font_variation_settings_declarations(
                                block))
                        declarations.extend(
                            _font_language_override_declarations(
                                block))
                        declarations.extend(
                            _font_kerning_declarations(
                                block))
                        declarations.extend(
                            _outline_declarations(
                                block))
                        declarations.extend(
                            _clear_declarations(block))
                        declarations.extend(
                            _width_declarations(block))
                        declarations.extend(
                            _height_declarations(block))
                        declarations.extend(
                            _vertical_spacing_declarations(
                                block))
                        declarations.extend(
                            _page_break_declarations(block))
                        declarations.extend(
                            _break_inside_declarations(block))
                        declarations.extend(
                            _orphans_widows_declarations(
                                block))
                        declarations.extend(
                            _writing_mode_declarations(block))
                        declarations.extend(
                            _text_orientation_declarations(
                                block))
                        declarations.extend(
                            _text_combine_declarations(
                                block))
                        declarations.extend(
                            _break_declarations(block))
                        list_style = getattr(
                            block, "list_style", "")
                        if list_style in (
                                "decimal",
                                "decimal-leading-zero",
                                "lower-alpha", "upper-alpha",
                                "lower-roman", "upper-roman",
                                "disc", "circle", "square",
                                "none"):
                            declarations.append(
                                "list-style-type:" + list_style)
                        style = (' style="' + ";".join(declarations)
                                 + '"' if declarations else "")
                        parts.append(
                            f"<li{marker}{_dir_attr(block)}"
                            f"{_stated_lang_attr(block)}"
                            f"{style}>{inner}</li>")
                elif is_definition:
                    # A glossary keeps its term/definition
                    # pairing: consecutive terms and
                    # descriptions are one definition list, so
                    # a screen reader announces which
                    # definition belongs to which term. The
                    # kind is extraction's allowlist (dt/dd),
                    # never book markup.
                    if not in_dl:
                        parts.append("<dl>")
                        in_dl = True
                    kind = block.kind
                    parts.append(
                        f"<{kind}{_dir_attr(block)}{_stated_lang_attr(block)}"
                        f"{_align_attr(block)}>"
                        f"{inner}</{kind}>")
                else:
                    # A row the state["budget"] cuts mid-way reads as
                    # its escaped plain text, never as half a
                    # table row.
                    if in_table:
                        parts.append("</table></div>")
                        in_table = False
                    parts.append(_block_html(
                        block, inner,
                        (state.get("heading_ids") or {}).get(
                            id(block), ""),
                        state.get("heading_levels")))
                if len(block) > state["budget"]:
                    state["truncated"] = True
                    state["cut"] = True
                    state["budget"] = 0
                    break
                state["budget"] -= len(block)
            else:
                image = block
                img = (
                    f'<img src="/image/{quote(work_id)}/'
                    f'{image.index}" alt="{_esc(image.alt)}" '
                    f'loading="lazy"{_image_style(image)}>')
                if in_figure:
                    # The book's own caption stands beside
                    # it; the alternative text is not shown
                    # again as an invented caption.
                    parts.append(img)
                else:
                    caption = (
                        f"<figcaption>{_esc(image.alt)}"
                        "</figcaption>" if image.alt else ""
                    )
                    parts.append(
                        f"<figure>{img}{caption}</figure>")

        if in_list:
            parts.append(f"</{in_list}>")
        if in_table:
            parts.append("</table></div>")
        if in_dl:
            parts.append("</dl>")
        if in_columns:
            parts.append("</div>")
        return "".join(parts)


    def _keep_showing(self, work_id, kind, context, html,
                      entries, total) -> None:
        """Keep one rendered showing for the next opening. The
        cache is speed only: a full or read-only disk must never
        turn a book that just rendered into an error page."""
        try:
            self.node.render_cache.put(
                work_id, kind, self.lang, context, html, entries,
                total)
            self.node.render_cache.save_if_dirty()
        except OSError:
            pass

    def _epub_body(self, data: bytes, work_id: str):
        """Chapters as escaped plain text, with the images
        each chapter embeds shown where the chapter places them in
        reading order, collapsible sections rebuilt as bare
        ``<details>``/``<summary>`` the browser folds without
        script, captioned figures rebuilt as bare
        ``<figure>``/``<figcaption>`` with the book's own
        caption attached, and the book's internal
        links (a contents page, footnotes, cross-references)
        jumping to the block each fragment names, under a name
        this reader generated; a place that is not knowable, or
        past the display budget, is words only, never the file's
        start standing in for it. The book's markup was parsed
        only to recover its
        words, image references, and link targets (``epub_text``);
        script, style, and layout never reach this page, a
        link pointing outside the book is plain text here, and an
        image is addressed by its index in the book, never by a
        path the book or the requester chooses.

        The book comes first. A strictly detected source edition
        (``_split_source_edition``) has its opening notes and
        license moved whole to a collapsed "Source and rights"
        section at the end and its auto-split chunk titles dropped
        — their chapter anchors stay, so internal links still land,
        and the heading a chunk was cut at stands in the book again
        instead of vanishing with the title it became — and a book
        carrying at least three real headings gets an
        index built from those headings instead of the spine list,
        each chapter carrying the numeral the body states for it
        and a plain form to ask for one by number or title
        (``_book_index``, ``chapter_jump``).
        Too few headings in an ordinary book keeps the plain spine
        contents; too few in a source edition gets no list at all,
        never the artifact titles back, and never a fake index.
        Returns ``(html, entries, total)``: the index entries as
        ``(anchor, heading, character offset)`` — empty when no
        index is shown — and the book's character count, so the
        caller can offer an honestly approximate way back in.

        The caller re-verified every chunk hash (``get_work``)
        before handing the bytes here, so a kept showing keyed by
        this work ID, language, and record context is a showing of
        exactly these bytes -- served without rebuilding the
        cascade, or even loading the extractors (``rendercache``).
        A book that does not open as an EPUB is never kept."""
        records = self.node.records_for(work_id)
        context = self._showing_context(work_id, "epub", records)
        kept = self.node.render_cache.get(
            work_id, "epub", self.lang, context)
        if kept is not None:
            return kept
        _load_text_extractors()
        try:
            book = extract_epub_text(data)
        except EpubTextError:
            # The extractor's English operator detail stays out
            # of the page, exactly as at the add door: the person
            # hears what happened and what to do, in their words.
            return (
                '<div class="reading-chrome"><p>' + self._t(
                    "This work is catalogued as an EPUB, but its "
                    "bytes could not be opened as one here — the "
                    "file may be broken or incomplete, or not an "
                    "EPUB at all. Nothing on this shelf was "
                    "changed. Download the verified copy to try "
                    "a local reader app, or bring another copy "
                    "of the same work.") + "</p></div>"), [], 0
        # The heading a file opens with became that file's title
        # and left the flow, so a chapter an auto-splitter cut a
        # file at was in neither the reading nor the index --
        # Os Maias read I, II, IV with III simply absent, and
        # five of the second volume's eight chapters missing.
        # The index always reads the restored flows, under the
        # same heading rule as every other heading. The reading
        # does too in a source edition, whose chunk titles are
        # never printed; an ordinary book already prints the
        # title above each chapter, so there the heading only
        # lends the index its entry and its anchor, and the words
        # stand once.
        flows = [_flow_with_title_heading(chapter)
                 for chapter in book.chapters]
        split = _split_source_edition(flows)
        source_edition = split is not None
        if split is None:
            split = [(chapter.blocks, [])
                     for chapter in book.chapters]
            indexed = [(flow, []) for flow in flows]
        else:
            indexed = split
        folded_title = _fold_heading(
            records[0].title if records else "")
        folded_author = _fold_heading(
            records[0].author if records else "")
        found, total = _book_index(
            indexed, folded_title, folded_author)
        target_anchors = _shown_link_anchors(book, split)
        # The index promises every heading the showing reaches:
        # the whole book renders here and is split into reading
        # parts by the caller, so a late chapter is in the index
        # and its entry leads to its part.
        shown = [entry for entry in found
                 if entry[3] < MAX_SHOWING_CHARS]
        entries = shown if len(shown) >= 3 else []
        heading_ids = {id(entry[0]): f"titulo-{number}"
                       for number, entry in enumerate(entries, 1)}
        # Folded, not removed: the truth about the extraction
        # stays on the page, but a technical paragraph no longer
        # stands between a person and the book every single time
        # (hidden clients, 2026-12-18).
        parts = ['<details class="reading-note"><summary>'
                 + self._t("How this reading was made")
                 + "</summary>" + self._t(
            "<p class=\"meta\">Read here as text and structure "
            "extracted from the EPUB: chapters in reading order, "
            "with the book's headings, emphasis, and quotations, "
            "and the images each chapter embeds shown where the "
            "chapter places them, in the appearance you chose. Links inside the book jump to the "
            "place they point at; a link whose place this showing "
            "does not carry, or that points outside the book, is "
            "shown as text only. Download the verified copy for "
            "the full book.</p>") + "</details>"]
        if entries:
            # The index itself carries the same naming as the
            # selector and the saved place: a repeated numeral
            # gains the section above it here too (hidden clients
            # measured bare "III" links in the index while the
            # site promised the section in the index as well).
            # A unique label is the edition's words alone, and
            # the anchors never move.
            index_labels = _chapter_display_labels(
                [(heading_ids[id(block)], heading, at)
                 for block, heading, _, at in entries], self.lang)
            items = "".join(
                f'<li class="lvl-{level}">'
                f'<a href="#{heading_ids[id(block)]}">'
                f"{_esc(index_labels[heading_ids[id(block)]])}"
                "</a></li>"
                for block, heading, level, _ in entries
            )
            parts.append(
                '<details class="book-index"><summary>'
                + self._tf("Book index · {0} [[0:part or chapter|parts and chapters]]",
                           self._num(len(entries)))
                + "</summary><p class=\"meta\">"
                + self._t(
                    "Built from the headings this edition carries; "
                    "some old editions mark only part of the "
                    "chapters.")
                + "</p>"
                + f'<form action="/read/{quote(work_id)}/chapter" '
                  'method="get">'
                + f"<label>{self._t('Go to a chapter')} "
                  '<input type="text" name="capitulo" '
                  'maxlength="80" placeholder="'
                + self._t("55, CXXIX, or part of the title")
                + '"></label> '
                + f"<button type=\"submit\">{self._t('Go')}"
                  "</button></form>"
                + f"<ul>{items}</ul></details>")
        elif len(book.chapters) > 1 and not source_edition:
            items = "".join(
                f'<li><a href="#chapter-{position}">'
                f"{_esc(self._chapter_title_shown(chapter))}</a></li>"
                for position, chapter in enumerate(book.chapters)
            )
            parts.append(
                f'<h2 class="reading-contents">'
                f"{self._t('Contents')}</h2>"
                f'<ol class="reading-contents">{items}</ol>')
        state = {"budget": MAX_SHOWING_CHARS,
                 "truncated": book.truncated, "cut": False,
                 "heading_ids": heading_ids,
                 "heading_levels": _shown_heading_levels(
                     [book_blocks for book_blocks, _ in split],
                     2 if source_edition else 3),
                 "target_anchors": target_anchors}
        for position, (chapter, (book_blocks, _)) in enumerate(
                zip(book.chapters, split)):
            if state["budget"] <= 0:
                state["truncated"] = True
                break
            if source_edition:
                # The chunk title is an auto-split artifact ("Cover",
                # a random mid-book line, the license); the anchor
                # is not — the book's internal links depend on it.
                parts.append(f'<span id="chapter-{position}"></span>')
            else:
                # An index entry born from the heading that became
                # this title lands here, on the title itself: the
                # heading is not printed a second time to carry
                # its own anchor.
                landed = heading_ids.get(
                    id(getattr(chapter, "title_heading", None)), "")
                if landed:
                    parts.append(f'<span id="{landed}"></span>')
                parts.append(
                    f'<h2 id="chapter-{position}">'
                    f"{_esc(self._chapter_title_shown(chapter))}</h2>")
            if chapter.note:
                parts.append(f"<p class=\"meta\">{_esc(self._note_text(chapter.note))}</p>")
            # The flow in order: figures where the chapter places
            # them. The display budget cuts the flow the same way
            # the extraction cap does — text past the budget and
            # everything placed after it stays out.
            parts.append(self._epub_blocks_html(
                book_blocks, work_id, state))
            if state["cut"]:
                break
        source_segments = [segment for _, segment in split if segment]
        if source_segments:
            # Book first, then the source's own words with whatever
            # budget is left, through the same block renderer and
            # escaping; a cut here is reported below, not hidden.
            state["cut"] = False
            # The source's words get their own levels, below the
            # book: a license heading must neither bend the
            # chapters' levels nor stand beside them.
            state["heading_levels"] = _shown_heading_levels(
                source_segments, 3)
            rendered = []
            for segment in source_segments:
                if state["budget"] <= 0:
                    state["truncated"] = True
                    break
                rendered.append(self._epub_blocks_html(
                    segment, work_id, state))
                if state["cut"]:
                    break
            parts.append(
                '<details class="source-rights"><summary>'
                + self._t("Source and rights")
                + "</summary><p class=\"meta\">"
                + self._t(
                    "The source edition's opening notes and license, "
                    "moved to the end so the book itself comes "
                    "first; nothing was removed from the verified "
                    "copy.")
                + "</p>" + "".join(rendered) + "</details>")
        if state["truncated"]:
            parts.append(
                self._t("<p class=\"meta\">Shown in part; "
                        "download for the full verified book.</p>")
            )
        showing = ("".join(parts),
                   [(heading_ids[id(block)], heading, at)
                    for block, heading, _, at in entries],
                   total)
        self._keep_showing(work_id, "epub", context, *showing)
        return showing

    def _pdf_body(self, data: bytes, work_id: str) -> str:
        """Pages as escaped plain text with the raster images each
        page paints shown where the page paints them, in
        content-stream order, a contents list from the document
        outline, and each page's internal links listed by target
        page. Only the strings and pictures the pages show, the
        outline titles, and vetted in-book jump targets were
        recovered (``pdf_text``): layout and actions never reach
        this page, an anchor is built from the vetted page number
        alone (a link pointing outside the book was dropped with
        its target, so there is nothing here to render clickable),
        outline titles are escaped like catalog metadata, and an
        image is addressed by its index in the book. A scanned PDF
        has no shown text but reads as its page images; one with
        neither text, images, outline, nor internal links says so
        instead of pretending."""
        # Same kept showing as EPUB: the caller re-verified the
        # bytes, and a PDF showing depends on them and the language
        # alone. Errors and empty extractions are never kept.
        kept = self.node.render_cache.get(
            work_id, "pdf", self.lang,
            self._showing_context(work_id, "pdf"))
        if kept is not None:
            return kept[0]
        _load_text_extractors()
        try:
            book = extract_pdf_text(data)
        except PdfTextError:
            # As with EPUB above: no English operator detail on
            # the page, only what happened and what to do.
            return (
                '<div class="reading-chrome"><p>' + self._t(
                    "This work is catalogued as a PDF, but its "
                    "bytes could not be opened as one here — the "
                    "file may be broken or incomplete, or not a "
                    "PDF at all. Nothing on this shelf was "
                    "changed. Download the verified copy to try "
                    "a local reader app, or bring another copy "
                    "of the same work.") + "</p></div>")
        if not book.has_text and not book.images and not book.outline \
                and not any(page.links for page in book.pages):
            return ('<div class="reading-chrome">' + self._t(
                "<p>No text or page images could be extracted "
                "from this PDF here — its pages may be scanned in "
                "an image codec, or use fonts, this reader cannot "
                "decode. Download the verified copy to open it in "
                "a local reader app.</p>") + "</div>")
        if book.has_text:
            intro = self._t(
                "Read here as plain text extracted from the PDF: "
                "pages in reading order, with the raster images each "
                "page paints shown where the page paints them, "
                "without layout."
            )
        elif book.images:
            intro = self._t(
                "No text could be extracted from this PDF — it reads "
                "here as the page images it paints, without layout."
            )
        else:
            intro = self._t(
                "No text or page images could be extracted from "
                "this PDF — only its outline and internal links "
                "could be read here."
            )
        intro += self._t(
            " The book's outline and the links that jump inside "
            "the book lead to the target page; a link annotation "
            "carries no text, so a page's links are listed by "
            "target page rather than shown where the book places "
            "them, and links pointing outside the book are never "
            "clickable here.")
        note = (f"<p class=\"meta\">{intro} "
                + self._t("Download the verified copy for the "
                          "full book.</p>"))
        # The same fold as the EPUB reading -- but only when the
        # PDF really reads as text. A scanned PDF's note explains
        # why there are only images, and that is the first thing
        # the person needs, never folded away.
        parts = [('<details class="reading-note"><summary>'
                  + self._t("How this reading was made")
                  + "</summary>" + note + "</details>")
                 if book.has_text else note]
        if book.outline:
            items = "".join(
                f'<li style="margin-left:{entry.depth * 1.5:g}em">'
                f'<a href="#page-{entry.page}">'
                f"{_esc(entry.title)}</a></li>"
                for entry in book.outline
            )
            parts.append(
                f'<h2 class="reading-contents">'
                f"{self._t('Contents')}</h2>"
                f'<ol class="reading-contents">{items}</ol>')
        budget = MAX_SHOWING_CHARS
        shown_truncated = book.truncated
        for page in book.pages:
            if budget <= 0:
                shown_truncated = True
                break
            parts.append(
                f'<h2 id="page-{page.number}">'
                f"{self._tf('Page {0}', page.number)}</h2>")
            if page.note:
                parts.append(f"<p class=\"meta\">{_esc(self._note_text(page.note))}</p>")
            # The flow in order: figures where the page paints
            # them. The display budget cuts the flow the same way
            # the EPUB reader's does — text past the budget and
            # everything painted after it stays out.
            cut = False
            for block in page.blocks:
                if isinstance(block, str):
                    if budget <= 0:
                        shown_truncated = True
                        cut = True
                        break
                    parts.append(f"<p>{_esc(block[:budget])}</p>")
                    if len(block) > budget:
                        shown_truncated = True
                        cut = True
                        budget = 0
                        break
                    budget -= len(block)
                else:
                    image = block
                    alt = self._tf(
                        "Image on page {0} ({1}×{2})",
                        page.number, image.width, image.height)
                    parts.append(
                        f'<figure><img src="/image/{quote(work_id)}/'
                        f'{image.index}" alt="{_esc(alt)}" '
                        'loading="lazy" style="max-width:100%">'
                        "</figure>"
                    )
            if page.links:
                targets = ", ".join(
                    f'<a href="#page-{link.target_page}">'
                    f"{self._tf('page {0}', link.target_page)}</a>"
                    for link in page.links
                )
                parts.append(
                    f"<p class=\"meta\">{self._t('Links on this page:')} "
                    f"{targets}.</p>")
            if cut:
                break
        if shown_truncated:
            parts.append(
                self._t("<p class=\"meta\">Shown in part; "
                        "download for the full verified book.</p>")
            )
        showing = "".join(parts)
        self._keep_showing(work_id, "pdf",
                           self._showing_context(work_id, "pdf"),
                           showing, [], 0)
        return showing

    def download(self, work_id: str) -> tuple[bytes, str, str] | None:
        """(verified bytes, content type, filename) or None. The
        filename and type come from a whitelist, never raw metadata:
        a hostile title must not become a path or a header."""
        records = self.node.records_for(work_id)
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError):
            return None
        fmt = next((r.format for r in records if r.format in _CONTENT_TYPES), "")
        title = records[0].title if records else "work"
        return data, _CONTENT_TYPES.get(fmt, "application/octet-stream"), \
            f"{_slug(title)}.{fmt or 'bin'}"

    def epub_image(
        self, work_id: str, index: int
    ) -> tuple[bytes, str] | None:
        """One embedded image of a held EPUB work, verified
        like the work itself (``get_work`` re-checks the chunks) and
        vetted in ``extract_epub_image`` (magic bytes for raster
        types, sanitized rebuild for SVG). None
        when the work is not held, not catalogued as EPUB, or the
        index names no vetted image."""
        _load_text_extractors()
        records = self.node.records_for(work_id)
        if not any(r.format == "epub" for r in records):
            return None
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError):
            return None
        return extract_epub_image(data, index)

    def pdf_image(
        self, work_id: str, index: int
    ) -> tuple[bytes, str] | None:
        """One painted raster image of a held PDF work, verified
        like the work itself and decoded under dimension/pixel/
        size caps in ``extract_pdf_image``. None when the work is
        not held, not catalogued as PDF, or the index names no
        listed image."""
        _load_text_extractors()
        records = self.node.records_for(work_id)
        if not any(r.format == "pdf" for r in records):
            return None
        try:
            data = self.node.get_work(work_id)
        except (KeyError, IntegrityError):
            return None
        return extract_pdf_image(data, index)

    # -- your own collections, in the window ---------------------
    #
    # The signed, versioned collections the CLI already had,
    # brought to the person who never opens a terminal: create a
    # list from the works kept here, edit it (each save signs the
    # next version of the same series; the old ones stay as
    # history), add or remove one work from its own page, and
    # follow someone else's list for real. Following is the
    # node's preservation pledge, not a new local flag: the next
    # syncs bring and keep the listed works, current version
    # tracked by series and curator key, and a followed work
    # cannot be removed by accident while the follow stands.
    # The pinning policy's collection filter is deliberately not
    # used here -- it narrows a shelf to the lists it names, so
    # "follow" through it would quietly stop keeping everything
    # else. There is no delete: a signed list may already have
    # travelled, and pretending otherwise would be a lie; editing
    # (emptying included) signs the newest version instead.
    #
    # One list is protected: the starter collection ships under
    # this shelf's own key, and the starter button maintains it by
    # name -- renaming it here would make that button refuse, and
    # editing its works would be silently reverted by the next
    # stocking. So the window says the program keeps that one and
    # offers a collection of your own instead; the same name is
    # refused for a new collection, for the same reason.

    def _collection_state(self, collection_id: str,
                          collection: Collection):
        """(state, current item or None) for one held collection:
        ``legacy`` (unversioned), ``current``, ``old``, or
        ``forked`` -- the same answer the collection page shows,
        asked once so forms never offer what the page refuses."""
        if not collection.series:
            return "legacy", (collection_id, collection)
        history = self.node.collection_history_items(
            collection.curator, collection.series)
        leaders = [item for item in history
                   if item[1].version == history[-1][1].version]
        if len(leaders) != 1:
            return "forked", None
        current = leaders[0]
        return ("current" if current[0] == collection_id else "old",
                current)

    def _is_starter_collection(self, collection: Collection) -> bool:
        return (self._is_own_key(collection.curator)
                and collection.name == STARTER_COLLECTION_NAME)

    def _collection_display_name(self, collection: Collection) -> str:
        """A collection's name as the window shows it.

        Only the one known starter collection -- this shelf's own
        key, the exact name LIV itself signs -- is shown in the
        reader's language (hidden clients, 2026-12-18: the only
        collection a new reader had was an English title over an
        English description). Display only: the signed record is
        never rewritten, its signed words stay on the collection
        page under their own summary, and anyone else's list,
        even one copied under the same name, keeps its curator's
        words exactly as signed.
        """
        if self._is_starter_collection(collection):
            return self._t(STARTER_COLLECTION_NAME)
        return collection.name

    def _collection_display_description(
            self, collection: Collection) -> str:
        """The starter description in the reader's language, but
        only when the signed words are exactly the ones LIV signs
        today: a different signed description -- older, edited
        by hand, whatever it is -- is shown as signed, never
        replaced by a translation of words it does not say."""
        if (self._is_starter_collection(collection)
                and collection.description == STARTER_DESCRIPTION):
            return self._t(STARTER_DESCRIPTION)
        return collection.description

    def _starter_collection_words(
            self, collection: Collection) -> str:
        """Whose the starter list is, and the signed words in full.

        "Starter, kept by LIV" beside "by you (this shelf)" read
        as two authors at once. Both halves are true and neither
        was explained: LIV put the list together and keeps it up
        to date, and this shelf's key signed the record here when
        the starter works were put on it. Said once, in plain
        words; and when the window shows the name or description
        in another language, the signed original stands folded
        below, verbatim, so display never passes for the record.
        """
        parts = [self._t(
            "<p class=\"meta\"><strong>Whose list this is:</strong> "
            "it came with LIV and LIV keeps it up to date — you "
            "did not put it together. On this shelf the record "
            "was signed with this shelf's own key (yours), when "
            "the starter works were put here, which is why your "
            "key stands on it. The signed record itself was not "
            "rewritten.</p>")]
        if (self._collection_display_name(collection)
                != collection.name
                or self._collection_display_description(collection)
                != collection.description):
            parts.append(
                "<details><summary>"
                + self._t("The signed name and description, as "
                          "signed")
                + "</summary>"
                + f"<p><strong>{_esc(collection.name)}</strong></p>"
                + ("<p>" + _esc(collection.description)
                   .replace("\n", "<br>") + "</p>"
                   if collection.description else "")
                + "</details>")
        return "".join(parts)

    def _own_current_collections(self) -> list:
        own = self._own_curator_key()
        if not own:
            return []
        return sorted(
            self.node.current_collection_items_for_curator(own),
            key=lambda item: item[1].name.lower())

    def _editable_collections(self) -> list:
        return [(cid, c) for cid, c in self._own_current_collections()
                if not self._is_starter_collection(c)]

    @staticmethod
    def _normalized_collection_name(name: str) -> str:
        """A name as a person compares it: case, accents, and
        spacing do not make two lists different, so "Clássicos",
        "classicos", and "  CLÁSSICOS " are one name here."""
        plain = "".join(
            char for char in unicodedata.normalize("NFKD", name)
            if not unicodedata.combining(char))
        return " ".join(plain.casefold().split())

    def _own_collection_named(self, name: str,
                              exclude: str = ""):
        """A current list of your own already using this name."""
        wanted = self._normalized_collection_name(name)
        for cid, collection in self._own_current_collections():
            if cid != exclude and self._normalized_collection_name(
                    collection.name) == wanted:
                return cid, collection
        return None

    def _check_duplicate_collection_name(self, fields: dict,
                                         name: str,
                                         exclude: str = "") -> None:
        """A twin name asks first, never enters in silence. The
        form handed back carries the ticked confirmation; a
        person who truly wants two lists under one name can have
        them, told apart by their counts and descriptions."""
        twin = self._own_collection_named(name, exclude=exclude)
        if twin is not None and fields.get(
                "confirm_duplicate_name") != "1":
            _cid, collection = twin
            raise ValueError(self._tf(
                "you already have a collection called {0} "
                "({1} [[1:work|works]]). Nothing was signed. "
                "Give this one another name, or tick the box in "
                "the form if you really want a second collection "
                "under the same name",
                collection.name,
                self._num(len(collection.work_ids))))

    def _active_pledge_targets(self) -> set:
        now = int(time.time())
        return {p.target for p in self.node.pledges.values()
                if p.is_active(now)}

    def _collection_follow_targets(self, collection_id: str,
                                   collection: Collection) -> tuple:
        """The pledge targets that mean following this list: its
        follow ID (the series, current version tracked) and this
        exact version, which a terminal pledge may have named."""
        targets = [collection_id]
        if collection.follow_id:
            targets.insert(0, collection.follow_id)
        return tuple(targets)

    def _collection_refusal(self, error: ValueError) -> ValueError:
        """A backend refusal in words a person can act on."""
        text = str(error)
        if "refusing to sign" in text:
            return ValueError(self._t(
                "this shelf's signing key was revoked or replaced, "
                "so nothing new can be signed with it — nothing "
                "was changed"))
        return ValueError(self._friendly(error))

    def _checked_collection_fields(self, fields: dict,
                                   work_ids: list,
                                   already_listed: tuple = ()):
        """Name, description, and works a form may sign, or a
        friendly refusal. A work must be one this shelf knows (a
        catalog record or a copy), or one the signed list already
        named -- an edit never has to drop a work just because
        its record has not reached this shelf, and a made-up ID
        never enters a signed list from this window."""
        name = " ".join(str(fields.get("name", "")).split())
        if not name:
            raise ValueError(self._t(
                "give the collection a name — nothing was signed"))
        if len(name) > MAX_COLLECTION_NAME:
            raise ValueError(self._tf(
                "that name is longer than {0} characters; shorten "
                "it — nothing was signed",
                self._num(MAX_COLLECTION_NAME)))
        if self._normalized_collection_name(name) == \
                self._normalized_collection_name(
                    STARTER_COLLECTION_NAME):
            raise ValueError(self._t(
                "that is the name of the starter collection LIV "
                "itself keeps, so a collection of your own needs "
                "another name — nothing was signed"))
        description = str(fields.get("description", "")) \
            .replace("\r\n", "\n").replace("\r", "\n").strip()
        if len(description) > MAX_COLLECTION_DESCRIPTION:
            raise ValueError(self._tf(
                "that description is longer than {0} characters; "
                "shorten it — nothing was signed",
                self._num(MAX_COLLECTION_DESCRIPTION)))
        chosen = list(dict.fromkeys(work_ids))
        if len(chosen) > MAX_COLLECTION_CHOICES:
            raise ValueError(self._tf(
                "this form carries at most {0} works at a time; "
                "the rest can join one at a time from their own "
                "pages — nothing was signed",
                self._num(MAX_COLLECTION_CHOICES)))
        for work_id in chosen:
            if not is_valid_work_id(work_id) or not (
                    work_id in already_listed
                    or self.node.records_for(work_id)
                    or work_id in self.node.manifests):
                raise ValueError(self._t(
                    "one of those works is not on this shelf, so "
                    "it cannot enter the collection from here — "
                    "nothing was signed. Open the form again and "
                    "pick from the works it lists"))
        return name, description, chosen

    def _remember_collection_submission(self, fields: dict,
                                        collection_id: str) -> None:
        submission = str(fields.get("submission_id", ""))
        if is_hex(submission, 32):
            while len(self._collection_submissions) >= 64:
                self._collection_submissions.pop(
                    next(iter(self._collection_submissions)))
            self._collection_submissions[submission] = collection_id

    def _collection_submission_done(self, fields: dict) -> str:
        submission = str(fields.get("submission_id", ""))
        done = (self._collection_submissions.get(submission, "")
                if is_hex(submission, 32) else "")
        return done if done in self.node.collections else ""

    def create_collection(self, fields: dict, work_ids: list) -> str:
        """Sign version 1 of a collection of your own. An empty
        collection is allowed on purpose: name the list now, add
        works from their pages later."""
        with self._add_lock:
            done = self._collection_submission_done(fields)
            if done:
                return done
            name, description, chosen = \
                self._checked_collection_fields(fields, work_ids)
            self._check_duplicate_collection_name(fields, name)
            try:
                collection = self.node.publish_collection(
                    self._curator_identity(), name, chosen,
                    description=description)
            except ValueError as error:
                raise self._collection_refusal(error) from error
            self._remember_collection_submission(
                fields, collection.collection_id)
        self.network.note_local_change()
        return collection.collection_id

    def _editable_collection(self, collection_id: str):
        """The collection an edit may sign over, or a refusal a
        person can act on (someone else's list, the starter list,
        an old version, a fork)."""
        collection = self.node.collections.get(collection_id)
        if collection is None:
            raise KeyError(collection_id)
        if not self._is_own_key(collection.curator):
            raise ValueError(self._t(
                "this collection was signed by someone else, so "
                "only they can change it. You can follow it, or "
                "create a collection of your own — nothing was "
                "changed"))
        if self._is_starter_collection(collection):
            raise ValueError(self._t(
                "this is the starter collection LIV itself keeps "
                "up to date, so it is not edited here — the next "
                "stocking would undo the change. Create a "
                "collection of your own instead; nothing was "
                "changed"))
        state, _current = self._collection_state(
            collection_id, collection)
        if state == "forked":
            raise ValueError(self._t(
                "this collection is forked: two signed versions "
                "claim to be the newest, so no edit can land on "
                "top of it. Create a new collection instead — "
                "nothing was changed"))
        if state == "old":
            raise ValueError(self._t(
                "that is an older version of the collection. "
                "Edit the current version instead, so nothing "
                "newer is quietly undone — nothing was changed"))
        return collection

    def edit_collection(self, collection_id: str, fields: dict,
                        work_ids: list,
                        works_unchanged: bool = False) -> str:
        """Sign the next version of your own collection. Works
        kept keep the order they had; works newly ticked join at
        the end, in the order the form showed them."""
        with self._add_lock:
            done = self._collection_submission_done(fields)
            if done:
                return done
            base = self._editable_collection(collection_id)
            if works_unchanged:
                # The list was too large to show whole, so the
                # form carried no checklist at all: name and
                # description may change, the works are exactly
                # the signed ones, never a guessed part of them.
                name, description, _chosen = \
                    self._checked_collection_fields(fields, [])
                works = list(base.work_ids)
            else:
                name, description, chosen = \
                    self._checked_collection_fields(
                        fields, work_ids,
                        already_listed=tuple(base.work_ids))
                works = ([w for w in base.work_ids if w in chosen]
                         + [w for w in chosen
                            if w not in base.work_ids])
            if self._normalized_collection_name(name) != \
                    self._normalized_collection_name(base.name):
                self._check_duplicate_collection_name(
                    fields, name, exclude=collection_id)
            if (name == base.name
                    and description == base.description
                    and works == list(base.work_ids)):
                # Saving what is already signed signs no
                # content-free new version.
                self._remember_collection_submission(
                    fields, collection_id)
                return collection_id
            try:
                updated = self.node.update_collection(
                    self._curator_identity(), collection_id,
                    work_ids=works, name=name,
                    description=description)
            except ValueError as error:
                raise self._collection_refusal(error) from error
            self._remember_collection_submission(
                fields, updated.collection_id)
        self.network.note_local_change()
        return updated.collection_id

    def change_work_collection(self, work_id: str,
                               collection_id: str,
                               action: str) -> str:
        """Add one work to your collection, or take it out, from
        the work's own page. Already so is already so: no new
        version is signed for a change that changes nothing."""
        if action not in ("add", "remove"):
            raise ValueError(self._t("unknown collection action"))
        if not (self.node.records_for(work_id)
                or work_id in self.node.manifests):
            raise KeyError(work_id)
        with self._add_lock:
            held = self.node.collections.get(collection_id)
            if held is not None and self._is_own_key(held.curator) \
                    and not self._is_starter_collection(held):
                state, current = self._collection_state(
                    collection_id, held)
                if state == "old" and current is not None and \
                        (work_id in current[1].work_ids) == \
                        (action == "add"):
                    # A double click, or the same form resent: the
                    # current list already says exactly what this
                    # form asked, so it is success, not an error
                    # after the success. A stale tab whose wish the
                    # current list does not say still meets the
                    # older-version refusal below -- nothing newer
                    # is quietly undone.
                    return current[0]
            base = self._editable_collection(collection_id)
            listed = work_id in base.work_ids
            if listed == (action == "add"):
                return collection_id
            try:
                updated = self.node.update_collection(
                    self._curator_identity(), collection_id,
                    add=[work_id] if action == "add" else None,
                    remove=[work_id] if action == "remove" else None)
            except ValueError as error:
                raise self._collection_refusal(error) from error
        self.network.note_local_change()
        return updated.collection_id

    def _continued_collection_name(self, collection) -> str:
        """The name a continuation starts with: the list's own,
        marked as continued, and numbered past any list of yours
        already using it. Editable in the form, never imposed."""
        base = self._tf("{0} (continued)", collection.name)
        base = base[:MAX_COLLECTION_NAME].strip()
        name, number = base, 2
        while self._own_collection_named(name) is not None:
            suffix = f" {number}"
            name = base[:MAX_COLLECTION_NAME - len(suffix)] \
                .strip() + suffix
            number += 1
        return name

    def continue_collection(self, collection_id: str,
                            fields: dict) -> str:
        """Continue a forked list of your own from one version.

        Two signed versions claim to be the newest -- the same key
        edited on a second computer, a restored backup -- and no
        edit can honestly land on top of either. The way out is a
        new signed series copied from the version the person
        picks: same works in the same order, same description, a
        name they can change. Nothing is erased, no winner is
        forged, and the forked history stays exactly as signed;
        whoever followed the old list keeps what they kept and can
        follow the new one if they choose. Works are copied whole,
        past the checklist cap and including works this shelf does
        not know yet, because the signed list already named them.
        """
        with self._add_lock:
            done = self._collection_submission_done(fields)
            if done:
                return done
            collection = self.node.collections.get(collection_id)
            if collection is None:
                raise KeyError(collection_id)
            if not self._is_own_key(collection.curator):
                raise ValueError(self._t(
                    "this collection was signed by someone else, "
                    "so only they can continue it. You can create "
                    "a collection of your own instead — nothing "
                    "was changed"))
            state, _current = self._collection_state(
                collection_id, collection)
            if state != "forked":
                raise ValueError(self._t(
                    "this collection is not forked, so it needs "
                    "no continuation — edit its current version "
                    "instead. Nothing was changed"))
            name, _description, _chosen = \
                self._checked_collection_fields(
                    {"name": fields.get("name", ""),
                     "description": collection.description}, [])
            if self._own_collection_named(name) is not None:
                raise ValueError(self._tf(
                    "you already have a collection called {0}, "
                    "and a continuation under the same name would "
                    "be one more list to tell apart. Choose "
                    "another name — nothing was signed", name))
            try:
                continued = self.node.publish_collection(
                    self._curator_identity(), name,
                    list(collection.work_ids),
                    description=collection.description)
            except ValueError as error:
                raise self._collection_refusal(error) from error
            self._remember_collection_submission(
                fields, continued.collection_id)
        self.network.note_local_change()
        return continued.collection_id

    def follow_collection(self, collection_id: str,
                          action: str) -> None:
        """Follow someone else's collection for real, or stop.

        Following is this shelf's preservation pledge on the
        list's follow ID: local and unsigned, it binds the next
        syncs to bring and keep the current version's works and
        refuses removing them by accident. It downloads nothing
        by itself and switches no network on. Stopping deletes
        nothing already kept."""
        collection = self.node.collections.get(collection_id)
        if collection is None:
            raise KeyError(collection_id)
        targets = self._collection_follow_targets(
            collection_id, collection)
        if action == "unfollow":
            for target in targets:
                self.node.remove_pledge(target)
            return
        if action != "follow":
            raise ValueError(self._t("unknown collection action"))
        if self._is_own_key(collection.curator):
            raise ValueError(self._t(
                "this collection is yours, so there is nothing "
                "to follow — edit it instead. Nothing was "
                "changed"))
        state, _current = self._collection_state(
            collection_id, collection)
        if state == "forked":
            raise ValueError(self._t(
                "this collection is forked: two signed versions "
                "claim to be the newest, so following it would "
                "keep nothing until its curator resolves it — "
                "nothing was changed"))
        if state == "old":
            raise ValueError(self._t(
                "that is an older version of the collection. "
                "Follow the current version instead — nothing "
                "was changed"))
        try:
            self.node.pledge_collection(targets[0])
        except ValueError as error:
            raise self._collection_refusal(error) from error

    def _collection_candidates(self, selected: list) -> list:
        """Works a collection form may tick: everything kept
        here, plus anything already selected (a listed work this
        shelf does not hold, or does not even know yet, stays
        tickable instead of being dropped by an edit)."""
        work_ids = [work_id for work_id in self.node.manifests
                    if self.node.has_work(work_id)]
        work_ids += [w for w in selected if w not in work_ids]
        records = {}
        for work_id in work_ids:
            found = self.node.records_for(work_id)
            if found:
                records[work_id] = found[0]

        def order(work_id):
            record = records.get(work_id)
            return (0, record.title.lower(), work_id) if record \
                else (1, "", work_id)

        return [(work_id, records.get(work_id),
                 self.node.has_work(work_id))
                for work_id in sorted(work_ids, key=order)]

    def collection_form_page(self, collection_id: str = "",
                             error: str = "",
                             values: dict | None = None) -> bytes | None:
        """Create a collection of your own, or edit one.

        A refused save hands back everything typed and ticked.
        The checklist always carries every work already listed
        (a list too large to show whole gets no checklist at
        all, never a part of one); works kept here past the cap
        join one at a time from their own pages, and the page
        says so."""
        base = None
        if collection_id:
            base = self.node.collections.get(collection_id)
            if base is None:
                return None
            try:
                self._editable_collection(collection_id)
            except ValueError as refusal:
                body = (
                    f"<h1>{_esc(base.name)}</h1>"
                    + f"<p><strong>{_esc(str(refusal))}</strong></p>"
                    + f'<p><a href="/collection/'
                      f'{quote(collection_id)}">'
                    + self._t("Back to the collection") + "</a> · "
                    + '<a href="/collections/new">'
                    + self._t("Create your own collection")
                    + "</a></p>")
                return self._render(base.name, body)
        values = values or {}
        name = values.get("name", base.name if base else "")
        description = values.get(
            "description", base.description if base else "")
        selected = list(values.get(
            "work_ids", list(base.work_ids) if base else []))
        candidates = self._collection_candidates(selected)
        too_large = len(selected) > MAX_COLLECTION_CHOICES
        shown, truncated = [], 0
        if not too_large:
            picked = [item for item in candidates
                      if item[0] in selected]
            rest = [item for item in candidates
                    if item[0] not in selected]
            shown = picked + rest[:MAX_COLLECTION_CHOICES
                                  - len(picked)]
            truncated = len(candidates) - len(shown)
            shown.sort(key=lambda item: (
                0, item[1].title.lower(), item[0]) if item[1]
                else (1, "", item[0]))
        parts = [self._t("<h1>Edit your collection</h1>" if base
                         else "<h1>Create your collection</h1>")]
        parts.append(self._t(
            "<p class=\"meta\">A collection is signed with this "
            "shelf's key. With the network off it stays only here; "
            "if you connect, shelves that sync with you may copy "
            "it, name and list included — so name it like "
            "something you would hand to another reader. Saving "
            "an edit signs a new version; older versions stay as "
            "history, and a signed list that already travelled "
            "cannot be called back, which is why there is no "
            "delete button.</p>"))
        if error:
            parts.append(self._form_error(_esc(error)))
        action = (f"/collections/edit/{quote(collection_id)}"
                  if base else "/collections/new")
        parts.append(
            f'<form action="{action}" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            f'<input type="hidden" name="submission_id" '
            f'value="{secrets.token_hex(16)}">'
            "<p><label>" + self._t("Collection name")
            + f'<br><input type="text" name="name" size="48" '
              f'maxlength="{MAX_COLLECTION_NAME}" required '
              f'value="{_esc(name)}"></label></p>'
            "<p><label>" + self._t("Description (optional)")
            + f'<br><textarea name="description" rows="4" '
              f'cols="48" maxlength="'
              f'{MAX_COLLECTION_DESCRIPTION}">'
            + _esc(description) + "</textarea></label></p>")
        twin = (self._own_collection_named(
                    name, exclude=collection_id)
                if name.strip() and (base is None or
                    self._normalized_collection_name(name) !=
                    self._normalized_collection_name(base.name))
                else None)
        if twin is not None:
            parts.append(
                '<p><label><input type="checkbox" '
                'name="confirm_duplicate_name" value="1"> '
                + self._tf(
                    "I know I already have a collection called "
                    "{0} ({1} [[1:work|works]]) and I really want "
                    "a second one under the same name",
                    _esc(twin[1].name),
                    self._num(len(twin[1].work_ids)))
                + "</label></p>")
        if too_large:
            parts.append(
                '<input type="hidden" name="works_unchanged" '
                'value="1"><p>'
                + self._tf(
                    "This collection lists {0} works — too many "
                    "to tick and untick on one page, so this form "
                    "changes only the name and the description "
                    "and keeps every listed work exactly. Works "
                    "join or leave one at a time from their own "
                    "pages.", self._num(len(selected)))
                + "</p>")
        elif not shown:
            parts.append(self._t(
                "<p>No books are kept on this shelf yet. You can "
                "create the collection empty now and add works "
                "later, from each work's own page.</p>"
                if not base else
                "<p>No books are kept on this shelf yet, and "
                "this collection lists none. Works can join "
                "later, from each work's own page.</p>"))
        else:
            boxes = []
            for work_id, record, held in shown:
                if record is not None:
                    label = _esc(record.title)
                    if record.author:
                        label += " — " + _esc(record.author)
                else:
                    label = f"<code>{_esc(work_id)}</code>"
                if not held:
                    label += (' <span class="meta">('
                              + self._t("not kept here yet")
                              + ")</span>")
                boxes.append(
                    "<p><label>"
                    f'<input type="checkbox" name="work" '
                    f'value="{_esc(work_id)}"'
                    + (" checked" if work_id in selected else "")
                    + f"> {label}</label></p>")
            parts.append(
                "<fieldset><legend>"
                + self._t("Works in this collection")
                + "</legend>"
                + '<p class="meta">' + self._t(
                    "Tick what belongs in the list. An empty "
                    "collection is fine too — works can join "
                    "later, from their own pages.") + "</p>"
                + "".join(boxes) + "</fieldset>")
            if truncated:
                parts.append(
                    '<p class="meta">' + self._tf(
                        "{0} more [[0:work|works]] kept here "
                        "[[0:does|do]] not fit on this page; every work already "
                        "in the collection is shown, and the rest "
                        "can join one at a time from their own "
                        "pages.", self._num(truncated)) + "</p>")
        parts.append(
            '<p><button class="primary" type="submit">'
            + self._t("Save as a new version" if base
                      else "Create the collection")
            + "</button></p></form>"
            + '<p><a href="'
            + (f"/collection/{quote(collection_id)}" if base
               else "/collections") + '">'
            + self._t("Cancel") + "</a></p>")
        return self._render(
            self._t("Edit your collection" if base
                    else "Create your collection"),
            "".join(parts))

    def _collection_actions_html(self, collection_id: str,
                                 collection: Collection) -> str:
        """What a person can do with this list: edit their own,
        follow someone else's for real, or hear plainly why
        neither is offered (the starter list, a fork, an old
        version)."""
        state, _current = self._collection_state(
            collection_id, collection)
        if self._is_starter_collection(collection):
            return (
                '<p class="meta">' + self._t(
                    "This is the starter collection LIV itself "
                    "keeps up to date, so it is not edited here. "
                    "A list of your own is yours to change:")
                + ' <a href="/collections/new">'
                + self._t("create your own collection")
                + "</a>.</p>")
        if state == "forked" and self._is_own_key(collection.curator):
            return (
                '<p class="meta">' + self._t(
                    "This collection is yours, and it is forked: "
                    "two signed versions claim to be the newest, "
                    "as happens when the same list is edited on a "
                    "second computer or a restored backup. No edit "
                    "can land on top of either, and LIV will not "
                    "pick a winner for you. The way out is to "
                    "continue from the version you want: a new "
                    "collection of yours, signed now, with this "
                    "version's works in the same order and its "
                    "description. Nothing is erased and the "
                    "forked history stays exactly as signed; "
                    "whoever followed the old list keeps what they "
                    "kept, and can follow the new one if they "
                    "choose. Each version's own page offers its "
                    "own continuation, so open the other version "
                    "from the history above if that is the one you "
                    "want.") + "</p>"
                + f'<form action="/collections/continue/'
                  f'{quote(collection_id)}" method="post">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                f'<input type="hidden" name="submission_id" '
                f'value="{secrets.token_hex(16)}">'
                "<p><label>" + self._t("Name of the new collection")
                + f'<br><input type="text" name="name" size="48" '
                  f'maxlength="{MAX_COLLECTION_NAME}" required '
                  f'value="{_esc(self._continued_collection_name(collection))}">'
                  "</label></p>"
                + '<p><button class="primary" type="submit">'
                + self._t("Continue from this version")
                + "</button></p></form>")
        if self._is_own_key(collection.curator):
            if state in ("current", "legacy"):
                return (
                    '<p><a class="work-action" '
                    f'href="/collections/edit/'
                    f'{quote(collection_id)}">'
                    + self._t("Edit this collection")
                    + "</a></p>"
                    + '<p class="meta">' + self._t(
                        "This collection is yours. Editing signs "
                        "a new version — emptying it included — "
                        "and older versions stay as history. "
                        "There is no delete: a signed list that "
                        "already travelled to another shelf "
                        "cannot be called back.") + "</p>")
            return ""
        if state == "forked":
            targets = self._collection_follow_targets(
                collection_id, collection)
            if set(targets) & self._active_pledge_targets():
                return (
                    '<p class="meta"><strong>' + self._t(
                        "You follow this collection, and following "
                        "is paused by the fork.") + "</strong> "
                    + self._t(
                        "Two signed versions claim to be the "
                        "newest, so this shelf brings nothing new "
                        "from the list and picks no winner. "
                        "Everything already kept here stays kept. "
                        "If its curator continues the list under a "
                        "new collection, following that one is your "
                        "choice again; until then you can simply "
                        "wait, or stop following now.") + "</p>"
                    + f'<form action="/collections/follow/'
                      f'{quote(collection_id)}" method="post">'
                    f'<input type="hidden" name="token" '
                    f'value="{self.form_token}">'
                    '<input type="hidden" name="action" '
                    'value="unfollow">'
                    '<button type="submit">'
                    + self._t("Stop following")
                    + "</button></form>")
            return ('<p class="meta">' + self._t(
                "Following is not offered while the list is "
                "forked: it would keep nothing until its curator "
                "resolves it.") + "</p>")
        if state == "old":
            return ""
        targets = self._collection_follow_targets(
            collection_id, collection)
        following = bool(set(targets)
                         & self._active_pledge_targets())
        if following:
            words = self._t(
                "You follow this collection. When this shelf "
                "syncs, it brings and keeps the current version's "
                "works, and a followed work cannot be removed "
                "here by accident. Following is only on this "
                "shelf — never published — and it switches no "
                "network on by itself. Stopping deletes nothing "
                "already kept.")
            label, action = self._t("Stop following"), "unfollow"
        else:
            words = self._t(
                "Following keeps this list's works here: when "
                "this shelf syncs, it brings and keeps the "
                "current version's works, updates included, and "
                "a followed work cannot be removed here by "
                "accident while you follow it. It is only on "
                "this shelf, downloads nothing by itself, and "
                "switches no network on — with the network off, "
                "it simply waits. Space limits and a blocked "
                "curator still win.")
            label = self._t("Follow and keep this collection")
            action = "follow"
        return (
            f'<p class="meta">{words}</p>'
            f'<form action="/collections/follow/'
            f'{quote(collection_id)}" method="post">'
            f'<input type="hidden" name="token" '
            f'value="{self.form_token}">'
            f'<input type="hidden" name="action" value="{action}">'
            f'<button type="submit">{label}</button></form>')

    def _work_collections_html(self, work_id: str) -> str:
        """Your collections on a work's page: in or out, one
        button each, plus a new list starting with this work."""
        parts = [self._t("<h2>Your collections</h2>")]
        editable = self._editable_collections()
        for cid, collection in editable[:MAX_RESULTS]:
            listed = work_id in collection.work_ids
            about = " ".join(collection.description.split())
            if len(about) > 80:
                about = about[:79].rstrip() + "…"
            parts.append(
                '<div class="work">'
                f'<a href="/collection/{quote(cid)}">'
                f"{_esc(collection.name)}</a> "
                '<span class="meta">'
                + self._tf("{0} [[0:work|works]]",
                           self._num(len(collection.work_ids)))
                + (f" · {_esc(about)}" if about else "")
                + " · "
                + self._t("this work is in it" if listed
                          else "this work is not in it")
                + "</span> "
                f'<form action="/collections/work/'
                f'{quote(work_id)}" method="post" '
                'style="display:inline">'
                f'<input type="hidden" name="token" '
                f'value="{self.form_token}">'
                f'<input type="hidden" name="collection" '
                f'value="{_esc(cid)}">'
                '<input type="hidden" name="action" value="'
                + ("remove" if listed else "add") + '">'
                '<button type="submit">'
                + self._t("Take it out" if listed
                          else "Add to this collection")
                + "</button></form></div>")
        if len(editable) > MAX_RESULTS:
            parts.append(
                '<p class="meta">' + self._tf(
                    "Showing the first {0} of your {1} "
                    "collections, by name.",
                    self._num(MAX_RESULTS),
                    self._num(len(editable))) + "</p>")
        if not editable:
            parts.append(self._t(
                "<p class=\"meta\">You have no collection of "
                "your own yet. A collection is your signed list "
                "of works — favorites, a course, a town's "
                "banned books.</p>"))
        parts.append(
            '<p><a class="work-action" href="/collections/new?'
            + _esc(urlencode({"work": work_id})) + '">'
            + self._t("New collection with this work")
            + "</a></p>")
        return "".join(parts)

    def collections_page(self, page: int = 1,
                         error: str = "") -> bytes:
        if error:
            body = (self._t("<h1>Collections</h1>")
                    + "<p>" + self._tf(
                        "That page number does not work: {0}. "
                        "Nothing was listed; ", _esc(error))
                    + "<a href=\"/collections\">"
                    + self._t("go to the first page of collections")
                    + "</a>.</p>")
            return self._render(self._t("Collections"), body)
        # Current version of each series only: older versions are
        # history on the collection's own page, not rival lists.
        # IDs come from the node's dict keys, never re-hashed from
        # each shown collection's whole work list (see Node).
        # Pages are consecutive MAX_RESULTS slices of the same
        # name order, like the home catalog; a page past the end
        # clamps to the last page, whose note says which it is.
        current = sorted(
            self.node.current_collection_items(),
            key=lambda item: item[1].name.lower())
        last_page = max(1, -(-len(current) // MAX_RESULTS))
        page = min(max(page, 1), last_page)
        start = (page - 1) * MAX_RESULTS
        collections = current[start:start + MAX_RESULTS]
        items = ""
        pager = ""
        if last_page > 1:
            items = (
                "<p class=\"meta\">"
                + self._tf(
                    "Showing {0}–{1} of {2} collections by name "
                    "(page {3} of {4}).",
                    self._num(start + 1),
                    self._num(start + len(collections)),
                    self._num(len(current)), page, last_page)
                + "</p>")
            links = []
            if page > 1:
                links.append(
                    f"<a href=\"/collections?page={page - 1}\">"
                    "" + self._t("Previous page") + "</a>")
            if page < last_page:
                links.append(
                    f"<a href=\"/collections?page={page + 1}\">"
                    "" + self._t("Next page") + "</a>")
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        own_key = self._own_curator_key()
        followed = self._active_pledge_targets()

        def badge(cid, c):
            if own_key and c.curator == own_key:
                return (' <span class="badge">'
                        + self._t("starter, kept by LIV"
                                  if c.name
                                  == STARTER_COLLECTION_NAME
                                  else "yours") + "</span>")
            if set(self._collection_follow_targets(cid, c)) \
                    & followed:
                return (' <span class="badge">'
                        + self._t("you follow it") + "</span>")
            return ""

        items += "".join(
            "<div class=\"work\">"
            f"<a href=\"/collection/{quote(cid)}\">"
            f"{_esc(self._collection_display_name(c))}</a>"
            + badge(cid, c)
            + f" <span class=\"meta\">"
            + self._tf("{0} [[0:work|works]]", self._num(len(c.work_ids)))
            + (self._tf(", version {0}", c.version)
               if c.series else "")
            + (self._t(" · it came with LIV, signed on this "
                       "shelf with your key")
               if self._is_starter_collection(c) else
               ", " + self._t("by") + " "
               + _curator_link_html(c.curator, c.curator_pseudonym,
                                    own_key, self.lang))
            + "</span>"
            f"{'<div>' + _esc(self._collection_display_description(c)) + '</div>' if c.description else ''}</div>"
            for cid, c in collections
        )
        # Forked series are capped like every other listing: a
        # hostile curator can fork thousands of series (and sign
        # thousands of leaders at one version), and rendering
        # them all made this page megabytes on every reload.
        # Forked series are not part of the paged current list;
        # they stay on the first page so paging the current
        # collections never repeats them, and later pages say
        # where they are instead of hiding them silently.
        forks = self.node.collection_fork_items()
        for leaders in (forks[:MAX_RESULTS] if page == 1 else []):
            links = ", ".join(
                f"<a href=\"/collection/{quote(cid)}\">"
                f"v{c.version} ("
                + self._tf("{0} [[0:work|works]]",
                           self._num(len(c.work_ids)))
                + ")</a>"
                for cid, c in leaders[:MAX_RESULTS]
            )
            if len(leaders) > MAX_RESULTS:
                links += self._tf(
                    ", and {0} more signed at this version",
                    self._num(len(leaders) - MAX_RESULTS))
            fork_badge = ""
            if own_key and leaders[0][1].curator == own_key:
                fork_badge = (' <span class="badge">'
                              + self._t("yours") + "</span>")
            elif any(set(self._collection_follow_targets(cid, c))
                     & followed for cid, c in leaders):
                # A follow the fork paused must not vanish from
                # the list that used to say "you follow it".
                fork_badge = (' <span class="badge">'
                              + self._t("following paused")
                              + "</span>")
            items += (
                "<div class=\"work\">"
                f"{_esc(self._collection_display_name(leaders[0][1]))} "
                + self._t("<span class=\"badge\">forked</span>")
                + fork_badge
                + self._t(
                    "<div class=\"meta\">Two different signed "
                    "versions claim to be the newest; neither is "
                    "shown as current. ")
                + f"{links}</div></div>"
            )
        if page == 1 and len(forks) > MAX_RESULTS:
            items += (
                "<p class=\"meta\">"
                + self._tf(
                    "Showing the first {0} of {1} forked series.",
                    self._num(MAX_RESULTS),
                    self._num(len(forks)))
                + "</p>")
        if page > 1 and forks:
            items += (
                "<p class=\"meta\">"
                + self._tf("{0} forked series [[0:is|are]] listed on the ",
                           self._num(len(forks)))
                + "<a href=\"/collections\">"
                + self._t("first page") + "</a>.</p>")
        items += pager
        return self._render(self._t("Collections"),
                     self._t("<h1>Collections</h1><p class=\"meta\">Signed reading lists. "
                     "Following one is your choice; none is canonical.</p>")
                     + '<p><a class="work-action" '
                       'href="/collections/new">'
                     + self._t("Create your own collection")
                     + "</a></p>"
                     + (items or self._t(
                         "<p>No collections on this shelf yet. "
                         "Create one of your own above, or bring "
                         "works here first — see "
                         "<a href=\"/help\">help</a> for the ways "
                         "works get here.</p>")))

    def collection_page(self, collection_id: str, page: int = 1,
                        error: str = "", notice: str = "",
                        action_error: str = "") -> bytes | None:
        collection: Collection | None = self.node.collections.get(collection_id)
        if collection is None:
            return None
        shown_name = self._collection_display_name(collection)
        parts = [f"<h1>{_esc(shown_name)}</h1>"]
        if notice:
            parts.append(
                f"<p><strong>{_esc(self._t(notice))}</strong></p>")
        if action_error:
            parts.append(
                self._form_error(_esc(action_error)))
        if collection.description:
            parts.append(
                "<p>"
                + _esc(self._collection_display_description(
                    collection)).replace("\n", "<br>")
                + "</p>")
        if self._is_starter_collection(collection):
            parts.append(self._starter_collection_words(collection))
        version = (
            self._tf(" · version {0}", collection.version)
            if collection.series
            else self._t(" · unversioned (signed before collection updates)")
        )
        parts.append(
            "<p class=\"meta\">"
            + (self._t("starter, kept by LIV")
               if self._is_starter_collection(collection) else
               f"{self._t('by')} "
               + _curator_link_html(
                   collection.curator,
                   collection.curator_pseudonym,
                   self._own_curator_key(), self.lang))
            + " · "
            + self._tf("{0} [[0:work|works]]",
                       self._num(len(collection.work_ids)))
            + f"{version}</p>"
        )
        if collection.series:
            history = self.node.collection_history_items(
                collection.curator, collection.series)
            leaders = [
                item for item in history
                if item[1].version == history[-1][1].version
            ]
            current = leaders[0] if len(leaders) == 1 else None
            if current is None:
                parts.append(
                    self._t("<p class=\"meta\">This list is <strong>forked</strong>: "
                    "another signed version claims the same newest "
                    "version, so neither counts as current.</p>"))
            elif current[0] != collection_id:
                parts.append(
                    self._t("<p class=\"meta\">This is an older "
                            "version. ")
                    + f"<a href=\"/collection/{quote(current[0])}\">"
                    + self._tf("Version {0}", current[1].version)
                    + "</a> " + self._t("is current.") + "</p>")
            if len(history) > 1:
                # Latest versions only past the cap: a series can
                # accumulate unbounded signed versions, and linking
                # every one made this page grow without bound.
                shown = history[-MAX_RESULTS:]
                links = ", ".join(
                    f"<a href=\"/collection/{quote(cid)}\">"
                    f"v{c.version}</a>"
                    for cid, c in shown
                )
                label = (
                    self._tf(
                        "History (latest {0} of {1} versions)",
                        self._num(len(shown)),
                        self._num(len(history)))
                    if len(history) > MAX_RESULTS
                    else self._t("History"))
                parts.append(
                    f"<p class=\"meta\">{label}: {links}. "
                    f"{self._t('Series:')} "
                    f"<code>{_esc(collection.series)}</code></p>")
        parts.append(self._collection_actions_html(
            collection_id, collection))
        if error:
            parts.append(
                "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed; ", _esc(error))
                + f"<a href=\"/collection/{quote(collection_id)}\">"
                + self._t("go to the first page of this collection")
                + "</a>.</p>")
            return self._render(shown_name, "".join(parts))
        # Pages are consecutive MAX_RESULTS slices of the order
        # the curator listed the works in, like the home catalog
        # and the collections list; a page past the end clamps to
        # the last page, whose note says which it is. The total
        # counts every listed entry, works with no local catalog
        # record included: they are listed too, as not in the
        # local catalog, so the denominator is what is listed.
        last_page = max(
            1, -(-len(collection.work_ids) // MAX_RESULTS))
        page = min(max(page, 1), last_page)
        start = (page - 1) * MAX_RESULTS
        work_ids = collection.work_ids[start:start + MAX_RESULTS]
        pager = ""
        if last_page > 1:
            parts.append(
                "<p class=\"meta\">"
                + self._tf(
                    "Showing {0}–{1} of {2} works in this "
                    "collection, in the order the curator listed "
                    "them (page {3} of {4}).",
                    self._num(start + 1),
                    self._num(start + len(work_ids)),
                    self._num(len(collection.work_ids)), page,
                    last_page)
                + "</p>")
            links = []
            if page > 1:
                links.append(
                    f"<a href=\"/collection/{quote(collection_id)}"
                    f"?page={page - 1}\">"
                    "" + self._t("Previous page") + "</a>")
            if page < last_page:
                links.append(
                    f"<a href=\"/collection/{quote(collection_id)}"
                    f"?page={page + 1}\">"
                    "" + self._t("Next page") + "</a>")
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        if not collection.work_ids:
            parts.append(self._t(
                "<p>This collection is empty for now. Works can "
                "join from the edit page or from each work's own "
                "page.</p>"
                if self._is_own_key(collection.curator)
                and not self._is_starter_collection(collection)
                else "<p>This collection is empty for now.</p>"))
        for work_id in work_ids:
            records = self.node.records_for(work_id)
            if records:
                parts.append(_record_line(self.node, records[0], self.lang,
                                       available_on_network=self.network.running,
                                       own_key=self._own_curator_key(),
                                       heading_level=2))
            else:
                parts.append(
                    f"<div class=\"work\"><code>{_esc(work_id)}</code> "
                    + self._t("<span class=\"badge\">not in local "
                            "catalog</span></div>")
                )
        if pager:
            parts.append(pager)
        return self._render(shown_name, "".join(parts))

    def _curator_collections(
            self, curator: str, collections: list,
            collections_page: int = 1, works_page: int = 1,
            error: str = "") -> tuple[str, int]:
        """The curator page's "Collections" section and its
        clamped page.

        Pages are consecutive MAX_RESULTS slices of the same
        name order the capped listing always showed, so no
        collection is skipped or repeated between pages, and
        the note counts every collection this curator has
        current here. A page past the end clamps to the last
        page, whose note says which it is. Pager links carry
        the works listing's page when it is not the first, so
        paging the collections never resets the works below
        them (and the works links do the same in return); with
        no works paging in play the hrefs carry only
        ``collections_page``. A malformed ``collections_page``
        is reported in this section only -- the header, key
        statement, and works were asked for correctly and
        still list -- mirroring "Continue reading" on the home
        page. ``works_page`` is the works listing's clamped
        page, or 1 when its own parameter was malformed, so a
        bad works page is never carried into these links.
        """
        if error:
            href = f"/curator/{quote(curator)}"
            if works_page > 1:
                href += f"?page={works_page}"
            return (
                self._t("<h2>Collections</h2>")
                + "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ", _esc(error))
                + f"<a href=\"{href}\">"
                + self._t("go to the first page of this curator's "
                          "collections")
                + "</a>.</p>"), 1
        if not collections:
            return "", 1
        ordered = sorted(
            collections, key=lambda item: item[1].name.lower())
        last_page = max(1, -(-len(ordered) // MAX_RESULTS))
        collections_page = min(
            max(collections_page, 1), last_page)
        start = (collections_page - 1) * MAX_RESULTS
        shown = ordered[start:start + MAX_RESULTS]
        note = ""
        pager = ""
        if last_page > 1:
            note = (
                "<p class=\"meta\">"
                + self._tf(
                    "Showing {0}–{1} of {2} collections by name "
                    "(page {3} of {4}).",
                    self._num(start + 1),
                    self._num(start + len(shown)),
                    self._num(len(ordered)), collections_page,
                    last_page)
                + "</p>")
            links = []
            for target, label in (
                    (collections_page - 1, "Previous page"),
                    (collections_page + 1, "Next page")):
                if not 1 <= target <= last_page:
                    continue
                href = (f"/curator/{quote(curator)}"
                        f"?collections_page={target}")
                if works_page > 1:
                    href = (f"/curator/{quote(curator)}"
                            f"?page={works_page}"
                            f"&amp;collections_page={target}")
                links.append(f"<a href=\"{href}\">{self._t(label)}</a>")
            pager = ("<p class=\"meta\">" + " · ".join(links)
                     + "</p>")
        return (self._t("<h2>Collections</h2>") + note + "".join(
            f"<div class=\"work\"><a href=\"/collection/{quote(cid)}\">"
            f"{_esc(self._collection_display_name(c))}</a></div>"
            for cid, c in shown
        ) + pager), collections_page

    def curator_page(self, curator: str, page: int = 1,
                     error: str = "", collections_page: int = 1,
                     collections_error: str = "") -> bytes | None:
        records = self.node.records_for_curator(curator)
        # From the curator index, not a whole-shelf scan deriving
        # every fork to find this curator's lists (see Node).
        collections = self.node.current_collection_items_for_curator(
            curator)
        if not collections:
            # A curator whose only list is forked still has a page.
            collections = self.node.collection_items_for_curator(
                curator)[:1]
        statement = self.node.key_statement_for(curator)
        own_notes = [n for n in self.node.notes.values()
                     if n.curator.lower() == curator.lower()
                     and not self.node.trust_list.is_blocked(
                         n.curator)]
        if not records and not collections and statement is None \
                and not own_notes:
            return None
        pseudonym = (
            records[0].curator_pseudonym if records
            else collections[0][1].curator_pseudonym if collections
            else own_notes[0].curator_pseudonym if own_notes
            else statement.curator_pseudonym
        )
        # Your own page has your name on it (hidden clients,
        # 2026-12-18): a reader who already writes here under a
        # pen name was still greeted by "curator-<hash>" as the
        # title and the heading, with a 64-hex key for an
        # identity. The pen name this shelf already remembers
        # leads, said for what it is -- the name on your own
        # texts, no account, nothing verified -- and the code
        # and full key stay on the page as the technical detail
        # they are. With no pen name yet, "you" still beats a
        # hash; anyone else keeps their pseudonym, the only name
        # that curator has here.
        own = self._is_own_key(curator)
        pen_name = self._pen_name() if own else ""
        shown_name = (pen_name or self._t("You (this shelf)")
                      if own else pseudonym)
        if pen_name:
            identity = self._t(
                "<p class=\"meta\">You, on this shelf. That is the "
                "pen name on the texts you wrote here — not an "
                "account, and not a verified name: the key below "
                "is what signs.</p>")
        elif own:
            identity = self._t(
                "<p class=\"meta\">This shelf's own curator key. "
                "When you write here under a pen name, this page "
                "takes that name.</p>")
        else:
            identity = self._t(
                "<p class=\"meta\">A pseudonymous curator key. "
                "Following a curator means trusting their "
                "judgement, not an account or a name.</p>")
        key_line = (
            f"<p class=\"meta\">"
            + (self._t("Technical detail — key code")
               + f" <code>{_esc(pseudonym)}</code> · "
               if own else "")
            + f"{self._t('Curator key:')} "
            f"<code>{_esc(curator)}</code></p>")
        parts = [
            f"<h1>{_esc(shown_name)}</h1>",
            identity,
            key_line,
            (self._t("<p class=\"meta\">This is this shelf's own "
                     "curator key, so there is no Follow or Block "
                     "here.")
             if own else
             self._t("<p class=\"meta\">Following is local to this shelf "
                     "and never published."))
            + self._follow_form(curator, f"/curator/{curator}")
            + "</p>",
        ]
        if statement is not None:
            # The reason is signer-asserted text: escaped like every
            # other catalog field, never rendered as markup.
            if statement.kind == "revoke":
                banner = (
                    self._t("This curator key has been <strong>revoked</strong> "
                    "by a statement signed with the key itself. This "
                    "shelf refuses and no longer shows anything it "
                    "signed; treat new material under this key as "
                    "untrusted.")
                )
            else:
                banner = (
                    self._t("This curator key has <strong>rotated</strong> to a "
                    "successor. Material it signed before the rotation "
                    "is shown below; anything dated later is refused "
                    "by this shelf.")
                )
            if statement.successor:
                banner += (
                    " " + self._t("Follow instead:")
                    + f" <a href=\"/curator/{quote(statement.successor)}\">"
                    f"{_esc(statement.successor_pseudonym)}</a>.")
            if statement.reason:
                banner += (f" {self._t('Reason given:')} "
                           f"{_esc(statement.reason)}")
            parts.append(f"<p class=\"meta\">{banner}</p>")
        # The works listing's clamped page is settled before
        # either section renders: the collections page
        # independently above the works (collections_page
        # beside page), and each section's pager carries the
        # other's clamped page when it is not the first, so
        # paging one never resets the other. A malformed works
        # page carries nothing into the collections links (page
        # 1 here), and the collections still list -- paged, if
        # their own parameter was good -- above its error; a
        # malformed collections_page likewise leaves the works
        # listing, and both malformed report both errors, each
        # in its own section, under the header.
        works = _dedupe_by_work(
            sorted(records,
                   key=lambda r: _fold_for_find(r.title)))
        works_last_page = max(1, -(-len(works) // MAX_RESULTS))
        page = 1 if error else min(
            max(page, 1), works_last_page)
        collections_html, collections_page = \
            self._curator_collections(
                curator, collections, collections_page,
                works_page=page, error=collections_error)
        parts.append(collections_html)
        if error:
            href = f"/curator/{quote(curator)}"
            if collections_page > 1:
                href += f"?collections_page={collections_page}"
            parts.append(
                "<p>" + self._tf(
                    "That page number does not work: {0}. "
                    "Nothing was listed here; ", _esc(error))
                + f"<a href=\"{href}\">"
                + self._t("go to the first page of this curator")
                + "</a>.</p>")
            return self._render(shown_name, "".join(parts))
        if records:
            # One line per distinct work, paged like a
            # collection's works; the note counts distinct works,
            # not this curator's records, and deduplication
            # happens before slicing so a work catalogued twice
            # never eats two slots. Pages are consecutive
            # MAX_RESULTS slices of the same title order; a page
            # past the end clamps to the last page, whose note
            # says which it is (the clamp happened above, before
            # the collections rendered). Pager links carry the
            # collections page when it is not the first; with no
            # collections paging in play the hrefs are exactly
            # what they always were.
            last_page = works_last_page
            start = (page - 1) * MAX_RESULTS
            shown = works[start:start + MAX_RESULTS]
            note = ""
            pager = ""
            if last_page > 1:
                note = (
                    "<p class=\"meta\">"
                    + self._tf(
                        "Showing {0}–{1} of {2} works catalogued "
                        "by this curator, by title (page {3} of "
                        "{4}).",
                        self._num(start + 1),
                        self._num(start + len(shown)),
                        self._num(len(works)), page, last_page)
                    + "</p>")
                suffix = (
                    f"&amp;collections_page={collections_page}"
                    if collections_page > 1 else "")
                links = []
                if page > 1:
                    links.append(
                        f"<a href=\"/curator/{quote(curator)}"
                        f"?page={page - 1}{suffix}\">"
                        + self._t("Previous page") + "</a>")
                if page < last_page:
                    links.append(
                        f"<a href=\"/curator/{quote(curator)}"
                        f"?page={page + 1}{suffix}\">"
                        + self._t("Next page") + "</a>")
                pager = ("<p class=\"meta\">" + " · ".join(links)
                         + "</p>")
            parts.append(self._t("<h2>Catalogued works</h2>") + note + "".join(
                _record_line(self.node, r, self.lang,
                             available_on_network=self.network.running,
                             own_key=self._own_curator_key()) for r in shown
            ) + pager)
        return self._render(shown_name, "".join(parts))


def _is_loopback_name(host: str) -> bool:
    """True only for a name/address that *is* loopback, judged whole.

    A prefix test is not enough: ``127.evil.example`` and
    ``127.0.0.1.evil.example`` are public DNS names an attacker can
    register and rebind to 127.0.0.1, yet both start with ``127.``.
    The whole host is judged instead — ``localhost`` (trailing dot
    included, and its special-use subdomains, which no one can
    register) or a literal address, in every spelling the resolver
    accepts (``127.1``, ``2130706433``), that lies in loopback space.
    """
    name = host.strip().lower().rstrip(".")
    if name == "localhost" or name.endswith(".localhost"):
        return True
    ip = literal_ip_for_host(name)
    return ip is not None and ip.is_loopback


def _token_matches(given: str, expected: str) -> bool:
    """Constant-time form-token check that never raises.

    ``secrets.compare_digest`` on ``str`` raises ``TypeError``
    for non-ASCII input, which dropped the connection instead
    of answering 403; compare as bytes instead.
    """
    return secrets.compare_digest(
        given.encode("utf-8", "replace"),
        expected.encode("utf-8", "replace"))


def _is_loopback_bind(host: str) -> bool:
    return _is_loopback_name(host)


def _host_header_is_loopback(header: str | None) -> bool:
    if not header:
        return False
    host = header.strip().lower()
    if host.startswith("["):  # [::1]:8789 — nothing may follow the ]
        closing = host.find("]")
        if closing < 0:
            return False
        rest = host[closing + 1:]
        if rest and not (rest.startswith(":") and rest[1:].isdigit()):
            return False
        return _is_loopback_name(host[1:closing])
    if host.count(":") > 1:  # bare IPv6 without brackets is not a Host
        return False
    name, colon, port = host.partition(":")
    if colon and not port.isdigit():
        return False
    return _is_loopback_name(name)


# Simultaneous reader connections, partial requests included (see
# httpserver.py).  The reader is normally one person on loopback;
# the cap is what keeps a hostile page or a beyond-loopback bind
# from pinning unbounded threads with half-sent requests.
MAX_CONCURRENT_REQUESTS = 32


def _social_place(reader, work_id: str, fields: dict) -> tuple[str, int]:
    """Where a like or comment came from, allowlisted: the reading
    only for an article this shelf actually holds and can open, at a
    plain part number the reading itself clamps; anything else --
    a forged target included -- is the record page. Never a path or
    an address taken from the form."""
    raw = str(fields.get("return_part", "1")).strip()
    part = (min(int(raw), 10 ** 6)
            if raw.isascii() and raw.isdigit() and len(raw) <= 9
            else 1) or 1
    records = reader.node.records_for(work_id)
    if (fields.get("return_to") == "read"
            and any(getattr(r, "is_article", False) for r in records)
            and reader.node.has_work(work_id)
            and any(r.format in _READABLE_FORMATS for r in records)):
        return "read", part
    return "work", 1


def _social_return(reader, work_id: str, fields: dict) -> str:
    """The redirect after a like or comment: back to the comments
    at the end of the reading it came from, else the record."""
    where, part = _social_place(reader, work_id, fields)
    if where == "read":
        return (f"/read/{quote(work_id)}"
                + (f"?parte={part}" if part > 1 else "") + "#notes")
    return f"/work/{quote(work_id)}"


def make_reader_server(
    node: Node, host: str = "127.0.0.1", port: int = 0,
    max_concurrent_requests: int = MAX_CONCURRENT_REQUESTS,
    data_dir: str | None = None,
) -> ThreadingHTTPServer:
    if isinstance(max_concurrent_requests, bool) \
            or not isinstance(max_concurrent_requests, int) \
            or max_concurrent_requests < 1:
        raise ValueError("max_concurrent_requests must be at least 1")
    reader = Reader(node, data_dir=data_dir)
    loopback_only = _is_loopback_bind(host)

    class Handler(CleanFailure, BaseHTTPRequestHandler):
        timeout = HANDLER_TIMEOUT_SECONDS

        def log_message(self, *args):  # keep output clean
            pass

        def _send(self, body: bytes, content_type: str, status: int = 200,
                  extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path, content_type: str,
                       extra: dict | None = None):
            """One file, streamed: a shelf can be gigabytes, and
            its safety copy must not need that much memory. The
            same headers _send states, length from the file."""
            size = path.stat().st_size
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            with open(path, "rb") as handle:
                while True:
                    chunk = handle.read(1024 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)

        def _html(self, body: bytes | None, status: int = 200):
            if body is None:
                body = _page(
                    reader._t("Not found"),
                    reader._t(
                        "<h1>Not found</h1>"
                        "<p>That is not on this shelf. It may have "
                        "been removed, or the address may be wrong "
                        "— nothing was changed.</p>"
                        "<p><a href=\"/shelf\">Back to your "
                        "shelf</a> · <a href=\"/\">Showcase</a> · "
                        "<a href=\"/search\">Search this "
                        "shelf</a></p>"),
                    reader.display.body_class(), reader.lang)
                self._send(body, "text/html; charset=utf-8", status=404,
                           extra={"Content-Security-Policy": _PAGE_CSP})
            else:
                self._send(body, "text/html; charset=utf-8",
                           status=status,
                           extra={"Content-Security-Policy": _PAGE_CSP})

        def _forbidden(self, form: bool = True,
                       typed: dict | None = None):
            """A refusal a person can act on, still a 403.

            The guard does not weaken by a word -- the token is
            still required, a foreign host still reads nothing --
            but the answer is a page in the reader's language
            saying what happened, that nothing changed, and where
            to go, instead of two raw words with no way back. It
            is built from constants alone: no shelf data, no
            token, nothing a foreign address could learn. The one
            exception is the writer's own words: a stale Write
            form gets its title and text back, escaped, in a box
            to copy -- they came in with this very request, so
            echoing them teaches the sender nothing, and no live
            token or form rides along.
            """
            if form:
                title = reader._t("This form no longer counts")
                body = (
                    reader._t("<h1>This form no longer counts</h1>")
                    + reader._t(
                        "<p>LIV refused this form because it is not "
                        "one this shelf handed out just now — the "
                        "page may be old (LIV was closed and "
                        "reopened since), or another page tried to "
                        "send it. Nothing was changed. Open the "
                        "page again from here and try once more; "
                        "what you had typed in the old page is not "
                        "kept.</p>")
                    + '<p><a href="/shelf">'
                    + reader._t("Back to your shelf") + "</a> · "
                    + '<a href="/add">'
                    + reader._t("Add a book") + "</a></p>")
                if typed and (typed.get("text", "").strip()
                              or typed.get("title", "").strip()):
                    # The metadata comes back too, not only title
                    # and text: pasting the words into a fresh form
                    # must not quietly republish them under the
                    # default kind, author, and license.
                    kinds = dict(_KIND_CHOICES)
                    typed_rows = (
                        (reader._t("What are you publishing?"),
                         reader._t(kinds[typed.get("kind", "")])
                         if typed.get("kind", "") in kinds
                         else typed.get("kind", "")),
                        (reader._t("Author"), typed.get("author", "")),
                        (reader._t("Language"),
                         typed.get("language", "")),
                        (reader._t("License / rights"),
                         typed.get("license_custom", "").strip()
                         or typed.get("license_choice", "")),
                        (reader._t("Tags"), typed.get("tags", "")),
                        (reader._t("New edition of (work ID, optional)"),
                         typed.get("edition_of", "")))
                    metadata = "".join(
                        f"<li><strong>{_esc(label)}:</strong> "
                        f"{_esc(value.strip())}</li>"
                        for label, value in typed_rows
                        if value and value.strip())
                    body = (
                        reader._t(
                            "<h1>This form no longer counts</h1>")
                        + reader._t(
                            "<p>LIV refused this form because it "
                            "is not one this shelf handed out just "
                            "now — the page may be old (LIV was "
                            "closed and reopened since). Nothing "
                            "was changed, published, or kept. What "
                            "you had typed is below, whole: copy "
                            "it, open Write again, and paste it "
                            "there.</p>")
                        + (f"<p><strong>"
                           f"{_esc(typed.get('title', '').strip())}"
                           "</strong></p>"
                           if typed.get("title", "").strip()
                           else "")
                        + (f"<ul>{metadata}</ul>" if metadata else "")
                        + "<p><label>"
                        + reader._t("Your text, whole")
                        + "<br><textarea rows=\"24\" cols=\"72\" "
                          "readonly>"
                        + _esc(typed.get("text", ""))
                        + "</textarea></label></p>"
                        + '<p><a href="/write">'
                        + reader._t("Write") + "</a> · "
                        + '<a href="/shelf">'
                        + reader._t("Back to your shelf")
                        + "</a></p>")
            else:
                title = reader._t("This address is not your shelf")
                body = (
                    reader._t(
                        "<h1>This address is not your shelf</h1>")
                    + reader._t(
                        "<p>LIV only answers at its own address on "
                        "this machine, so another site cannot read "
                        "your shelf through your browser. Nothing "
                        "was shown and nothing was changed. Open "
                        "LIV the way you usually do — its own "
                        "window or icon — and your shelf is "
                        "there.</p>"))
            self._send(
                _page(title, body, reader.display.body_class(),
                      reader.lang),
                "text/html; charset=utf-8", status=403,
                extra={"Content-Security-Policy": _PAGE_CSP})

        def _host_ok(self) -> bool:
            if loopback_only and not _host_header_is_loopback(self.headers.get("Host")):
                # DNS-rebinding guard: a public hostname resolving to
                # loopback must not read the shelf through the browser.
                self._forbidden(form=False)
                return False
            return True

        def _send_500(self):
            # Plain language, no traceback, no internals: the
            # exception was already named on this machine's stderr
            # by the guard. Built from constants and the display
            # class only, so the state that just failed is not
            # asked to render its own apology.
            body = _page(
                reader._t("Something went wrong"),
                reader._t(
                    "<h1>Something went wrong</h1>"
                    "<p>This shelf hit an internal error answering "
                    "you. Your books are untouched. Please go back "
                    "and try again; if it keeps happening, closing "
                    "and reopening LIV is safe.</p>"),
                reader.display.body_class(), reader.lang)
            self._send(body, "text/html; charset=utf-8", status=500,
                       extra={"Content-Security-Policy": _PAGE_CSP})

        def _send_stocking(self, result):
            kind, payload = result
            if kind == "page":
                self._html(payload)
            elif kind == "redirect":
                self._send(b"", "text/plain; charset=utf-8",
                           status=303, extra={"Location": payload})
            elif kind == "internal":
                self._send_500()
            else:
                self._html(reader.home(starter_error=payload),
                           status=400)

        def _finish_stocking(self, action: str):
            """A stocking with nothing slow ahead, at once: the same
            endings the background work lands on (run_stocking)."""
            self._send_stocking(reader.run_stocking(action))

        def do_POST(self):
            self.run_guarded(self._post, self._send_500)

        def do_GET(self):
            self.run_guarded(self._get, self._send_500)

        def _method_not_allowed(self):
            self.run_guarded(self._refuse_method, self._send_500)

        def _refuse_method(self):
            # Answered by LIV itself, never the stock library's raw
            # 501 with the Python version in the banner.  HEAD is
            # a refusal on purpose, not a GET without a body:
            # reader GETs claim one-time consented stocking steps,
            # prepare whole books, and check the channel, so a
            # probe, a prefetcher, or a health check must never run
            # one.  Constants only, before any guard that would
            # put a body on a HEAD: nothing about the shelf is
            # shown and nothing is changed.
            body = (b"" if self.command == "HEAD" else reader._t(
                "This window only answers GET and POST. Nothing "
                "was shown and nothing was changed.").encode(
                    "utf-8"))
            self.send_response(405)
            self.send_header("Allow", "GET, POST")
            self.send_header("Content-Type",
                             "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if body:
                self.wfile.write(body)

        do_HEAD = _method_not_allowed
        do_PUT = _method_not_allowed
        do_DELETE = _method_not_allowed
        do_PATCH = _method_not_allowed
        do_OPTIONS = _method_not_allowed
        do_TRACE = _method_not_allowed

        def _post(self):
            if not self._host_ok():
                return
            path = urlparse(self.path).path
            if path == "/backup":
                # The one file that carries the private key, so it
                # takes the same per-process form token as every
                # state-changing door: another website can post a
                # form at 127.0.0.1 but cannot read the token off
                # our pages, so it cannot download the shelf.
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8", status=413)
                    return
                fields = parse_qs(
                    self.rfile.read(length).decode("utf-8", "replace"))
                if not _token_matches(fields.get("token", [""])[0],
                                      reader.form_token):
                    self._forbidden()
                    return
                if not reader._shelf_has_state():
                    self._html(reader.backup_page())
                    return
                from .backup import BackupError
                try:
                    folder, archive, filename, report = \
                        reader.make_backup_archive(
                            fields.get("filename", [""])[0])
                except (BackupError, OSError) as error:
                    # Nothing was changed and no half file exists;
                    # the plain sentence first, the engine's own
                    # reason after it for whoever can use it.
                    self._html(reader.backup_page(error=reader._t(
                        "The safety copy was not made, and nothing "
                        "on the shelf was changed. The disk may be "
                        "full, or the shelf changed while it was "
                        "being copied — wait a moment and try "
                        "again; if the network is on and syncing, "
                        "disconnecting first helps.") + f" ({error})"),
                        status=400)
                    return
                if report.damaged and fields.get(
                        "confirm_damage", [""])[0] != "1":
                    # Checked, and the shelf is already damaged:
                    # say which works and ask, instead of handing
                    # over a copy dressed as healthy. Confirming
                    # makes the archive again from the shelf as it
                    # stands then.
                    folder.cleanup()
                    self._html(reader.backup_damage_page(
                        report, filename))
                    return
                try:
                    self._send_file(archive, "application/zip", extra={
                        "Content-Disposition":
                            f'attachment; filename="{filename}"',
                        "Content-Security-Policy": "sandbox",
                    })
                finally:
                    folder.cleanup()
                return
            if path == "/add":
                # Adding a book changes the shelf, so it carries the
                # same per-process form token as progress/display:
                # another website can post a form at 127.0.0.1 but
                # cannot read the token off our pages, so it cannot
                # stock someone else's shelf.
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_UPLOAD_FORM_BYTES:
                    self._html(reader.add_page(error=reader._tf(
                        "that file — or that batch together — is "
                        "too large for this page (over {0} MiB), "
                        "so nothing was added. Bring a smaller "
                        "copy, or split the batch in two; the Help "
                        "page keeps the path for whoever operates "
                        "a shelf themselves",
                        MAX_UPLOAD_BYTES // (1024 * 1024))),
                        status=413)
                    return
                body = self.rfile.read(length)
                try:
                    fields, files = _parse_multipart_files(
                        self.headers.get("Content-Type", ""), body,
                        max_files=MAX_BATCH_FILES)
                except _TooManyUploadFiles as error:
                    # A whole folder by mistake: the typed fields
                    # come back in the batch form, but only to the
                    # form this shelf handed out.
                    if not _token_matches(
                            error.fields.get("token", ""),
                            reader.form_token):
                        self._forbidden()
                        return
                    if error.fields.get("batch") == "1":
                        self._html(reader.add_page(
                            batch_error=reader._friendly(error),
                            batch_values=error.fields), status=400)
                    else:
                        self._html(reader.add_page(
                            error=reader._friendly(error),
                            values=error.fields), status=400)
                    return
                except ValueError as error:
                    self._html(reader.add_page(
                        error=reader._friendly(error)), status=400)
                    return
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                if fields.get("batch") == "1":
                    # Several files, one ticked rights claim, a
                    # report file by file. The batch-wide checks
                    # refuse whole; after them a bad file is a
                    # refused row, so the answer is the report,
                    # not an error that hides what did enter.
                    try:
                        report = reader.add_many_uploads(
                            fields,
                            [(name, data)
                             for _field, name, data in files])
                    except ValueError as error:
                        self._html(reader.add_page(
                            batch_error=str(error),
                            batch_values=fields),
                            status=400)
                        return
                    self._html(reader.batch_report_page(report))
                    return
                if len(files) != 1:
                    self._html(reader.add_page(
                        error=reader._t("add one book at a time"),
                        values=fields), status=400)
                    return
                _field, filename, data = files[0]
                try:
                    work_id, already = reader.add_upload(
                        fields, filename, data)
                except NonBookConfirmationNeeded as needed:
                    # Not an error and not silence: the file and
                    # everything typed are kept on this machine,
                    # and the separate question is asked.
                    name = reader.stash_pending_upload(
                        fields, filename, data, needed.kind)
                    self._html(
                        reader.non_book_confirmation_page(name))
                    return
                except ValueError as error:
                    self._html(reader.add_page(
                        error=str(error), values=fields), status=400)
                    return
                flag = "already=1" if already else "added=1"
                self._send(b"", "text/plain; charset=utf-8", status=303,
                           extra={"Location":
                                  f"/work/{quote(work_id)}?{flag}"})
                return
            if path == "/add/confirm":
                # The separate confirmation a non-book file needs:
                # same form token as the Add form itself, the
                # one-time name the kept file waits under, and the
                # ticked box -- the button alone confirms nothing.
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                try:
                    fields = {
                        key: values[0] for key, values in parse_qs(
                            self.rfile.read(length).decode(
                                "utf-8", "replace"),
                            max_num_fields=32).items()
                    }
                except ValueError:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                name = fields.get("pending", "")
                if fields.get("confirm_non_book") != "1":
                    page = reader.non_book_confirmation_page(
                        name, error=reader._t(
                            "tick the box if you really want to "
                            "keep this file — nothing was added"))
                    self._html(page if page is not None else
                               reader.pending_upload_gone_page(),
                               status=400)
                    return
                waiting = reader._pending_upload(name)
                if waiting is None:
                    self._html(reader.pending_upload_gone_page(),
                               status=400)
                    return
                # The words the confirmation page asked for fill
                # only the blanks -- what was typed on the Add form
                # is never overwritten from here -- and a still-
                # incomplete answer refuses on this page with the
                # file still kept, instead of claiming the one-time
                # name and losing the file to an error.
                for field in ("title", "license"):
                    if not waiting[0].get(field, "").strip() \
                            and fields.get(field, "").strip():
                        waiting[0][field] = fields[field].strip()
                if not waiting[0].get("title", "").strip() \
                        or not waiting[0].get("license", "").strip():
                    page = reader.non_book_confirmation_page(
                        name, error=reader._t(
                            "to keep this file, fill in the words "
                            "below first — nothing was added, and "
                            "the file is still kept here"))
                    self._html(page if page is not None else
                               reader.pending_upload_gone_page(),
                               status=400)
                    return
                kept = reader._pending_upload(name, claim=True)
                if kept is None:
                    self._html(reader.pending_upload_gone_page(),
                               status=400)
                    return
                kept_fields, filename, data, _kind, _expiry = kept
                try:
                    work_id, already = reader.add_upload(
                        kept_fields, filename, data,
                        confirmed_non_book=True)
                except ValueError as error:
                    self._html(reader.add_page(
                        error=str(error), values=kept_fields),
                        status=400)
                    return
                flag = "already=1" if already else "added=1"
                self._send(b"", "text/plain; charset=utf-8", status=303,
                           extra={"Location":
                                  f"/work/{quote(work_id)}?{flag}"})
                return
            if path.startswith("/network/"):
                # Every network action changes this shelf's
                # exposure or state, so it carries the same
                # per-process form token as add/write: another
                # website can post a form at 127.0.0.1 but cannot
                # read the token off our pages, so it cannot switch
                # someone's shelf onto the network.
                action = path.removeprefix("/network/")
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_UPLOAD_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                body = self.rfile.read(length)
                file_data = None
                if action == "import":
                    try:
                        fields, _filename, file_data = \
                            _parse_multipart(
                                self.headers.get("Content-Type", ""),
                                body)
                    except ValueError as error:
                        self._html(reader.network_page(
                            error=reader._friendly(error)),
                            status=400)
                        return
                else:
                    try:
                        fields = {
                            key: values[0]
                            for key, values in parse_qs(
                                body.decode("utf-8", "replace"),
                                keep_blank_values=True,
                                max_num_fields=32).items()
                        }
                    except ValueError:
                        # parse_qs raises past max_num_fields; the
                        # write form already answered that cleanly,
                        # this one cut the connection (reproduced
                        # with 33 fields). A form nobody honest
                        # sends still gets an answer.
                        self._send(
                            reader._t("form too large").encode("utf-8"),
                            "text/plain; charset=utf-8", status=413)
                        return
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                if action.startswith("fetch/"):
                    work_id = action.removeprefix("fetch/")
                    if not is_valid_work_id(work_id):
                        self._html(None)
                        return
                    non_book = _work_non_book_kind(
                        reader.node.records_for(work_id))
                    if non_book and fields.get(
                            "confirm_non_book") != "1":
                        self._html(reader.work_page(
                            work_id,
                            network_error=(
                                "tick the box if you really want "
                                "to download this file — nothing "
                                "was downloaded")), status=400)
                        return
                    try:
                        reader.network.fetch_work(
                            work_id,
                            confirmed_non_book=bool(non_book))
                    except (NetworkError, ValueError) as error:
                        self._html(reader.work_page(
                            work_id,
                            network_error=str(error)), status=400)
                        return
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location":
                                      f"/work/{quote(work_id)}"
                                      "?fetched=1"})
                    return
                try:
                    notice = reader.network_action(
                        action, fields, file_data)
                except (NetworkError, ValueError) as error:
                    self._html(reader.network_page(
                        error=str(error)), status=400)
                    return
                self._html(reader.network_page(notice=notice))
                return
            if path == "/showcase/read":
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                # Already here: straight to the book, no wait
                # invented. Anything else is real shelving, so the
                # consent this token just proved becomes one
                # stocking step and the reader is told at once.
                held = reader.held_showcase_work_id()
                if held is not None:
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location":
                                      f"/read/{quote(held)}"})
                    return
                self._html(reader.stocking_page("showcase"))
                return
            if path.startswith("/channel/"):
                # Checking/downloading changes this shelf, so it
                # carries the same per-process form token.
                action = path.removeprefix("/channel/")
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                try:
                    if action == "check":
                        reader.channel_check()
                        self._html(reader.channel_page())
                    elif action == "download":
                        report = reader.channel_download(
                            fields.get("sha256", ""))
                        self._html(reader.channel_page(notice=reader._tf(
                            "{0} is on your shelf now, verified "
                            "against the signed catalog.",
                            report["title"])))
                    elif action == "options":
                        reader.network.set_channel_auto(
                            fields.get("channel_auto") == "1")
                        self._html(reader.channel_page())
                    else:
                        self._html(None)
                except (ChannelError, ValueError) as error:
                    self._html(reader.channel_page(
                        error=str(error)), status=400)
                return
            if path == "/starter-works":
                # Stocking the shelf signs with the curator key, so
                # it carries the same per-process form token as
                # add/write: another website can post a form at
                # 127.0.0.1 but cannot read the token off our
                # pages, so it cannot stock someone else's shelf.
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                # Real shelving ahead: say so at once, behind the
                # one step this token consented to. Everything
                # already here goes straight through the seeding
                # itself -- which still verifies what it holds --
                # with no wait invented for work that is not there.
                if starter_stocking_needed(
                        reader.node, reader._own_curator_key()):
                    self._html(reader.stocking_page("starter"))
                    return
                self._finish_stocking("starter")
                return
            if path in ("/write", "/write/draft", "/write/preview",
                        "/write/draft-discard"):
                # Publishing signs a work onto this shelf, and a
                # draft is unpublished words on this machine, so
                # all three carry the same per-process form token
                # as add/note/progress/display: another website
                # can post at 127.0.0.1, but it cannot read the
                # token, plant a draft, or discard one.
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_WRITE_FORM_BYTES:
                    self._html(reader.write_page(error=reader._tf(
                        "that text is too large for this form "
                        "(over {0} characters); publish it as a "
                        "file through Add a book instead",
                        reader._num(MAX_WRITE_TEXT_CHARS))),
                        status=413)
                    return
                try:
                    fields = {
                        key: values[0] for key, values in parse_qs(
                            self.rfile.read(length).decode(
                                "utf-8", "replace"),
                            keep_blank_values=True,
                            max_num_fields=32).items()
                    }
                except ValueError:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden(typed=fields)
                    return
                if path == "/write/preview":
                    # Preview is a checkpoint, not a peek that can
                    # be lost: the draft is kept first, then the
                    # identical closed Markdown renderer a reader
                    # will see shows it -- no second rendering
                    # path, no script, nothing published.
                    try:
                        draft = reader.save_draft(fields)
                    except ValueError as error:
                        page, status = reader.write_refusal(
                            error, fields)
                        self._html(page, status=status)
                        return
                    except OSError:
                        self._html(reader.write_page(
                            error=reader._t(
                                "LIV could not keep the draft "
                                "on this machine — copy your "
                                "text somewhere safe and try "
                                "again"),
                            values=fields), status=500)
                        return
                    self._html(reader.write_page(
                        values=dict(draft.values,
                                    draft_id=draft.draft_id,
                                    draft_stamp=draft.stamp),
                        draft_saved_at=draft.saved_at,
                        preview_html=render_markdown(
                            draft.values.get("text", ""),
                            image_label=reader._t(
                                "Image (not loaded)"),
                            notes_label=reader._t("Footnotes"))))
                    return
                if path != "/write":
                    edition = fields.get("edition_of", "").strip()
                    kept_id = ""
                    if path == "/write/draft":
                        try:
                            kept_draft = reader.save_draft(fields)
                            edition = kept_draft.context
                            kept_id = kept_draft.draft_id
                        except ValueError as error:
                            page, status = reader.write_refusal(
                                error, fields)
                            self._html(page, status=status)
                            return
                        except OSError:
                            self._html(reader.write_page(
                                error=reader._t(
                                    "LIV could not keep the draft "
                                    "on this machine — copy your "
                                    "text somewhere safe and try "
                                    "again"),
                                values=fields), status=500)
                            return
                    elif fields.get("confirm") != "1":
                        kept = reader.drafts.by_id(
                            str(fields.get("draft_id", "")))
                        page = reader.discard_draft_page(
                            edition,
                            str(fields.get("draft_id", "")),
                            changed=bool(
                                kept is not None
                                and fields.get("draft_stamp")
                                and fields["draft_stamp"]
                                != kept.stamp))
                        if page is not None:
                            self._html(page)
                            return
                    else:
                        try:
                            if fields.get("draft_id"):
                                # Only the version the confirmation
                                # showed goes; a draft changed since
                                # is asked about again, unseen words
                                # never discarded.
                                reader.drafts.discard_id(
                                    str(fields["draft_id"]),
                                    expected_stamp=str(fields.get(
                                        "draft_stamp", "")))
                            else:
                                reader.drafts.discard(edition)
                        except DraftConflict:
                            page = reader.discard_draft_page(
                                edition,
                                str(fields["draft_id"]),
                                changed=True)
                            if page is not None:
                                self._html(page, status=409)
                                return
                        except OSError:
                            pass  # it shows again; nothing was lost
                    # A save comes back to the draft it kept, by
                    # name -- the existing one when the same form
                    # was sent again -- never to whichever draft
                    # happens to be newest by now.
                    target = (
                        f"/write?draft={kept_id}" if kept_id else
                        "/write" + (
                            f"?edition_of={quote(edition)}"
                            if is_valid_work_id(edition) else ""))
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location": target})
                    return
                try:
                    work_id, already = reader.publish_text(fields)
                except ValueError as error:
                    # The draft comes back with the refusal: the
                    # reader never eats someone's writing.
                    page, status = reader.write_refusal(error, fields)
                    self._html(page, status=status)
                    return
                flag = "already=1" if already else "published=1"
                self._send(b"", "text/plain; charset=utf-8", status=303,
                           extra={"Location":
                                  f"/work/{quote(work_id)}?{flag}"})
                return
            if path.startswith(("/remove/", "/restore/",
                                    "/trash-delete/")):
                # Removing a book (or bringing it back) changes
                # this shelf, so it carries the same per-process
                # form token as add/write: another website can
                # post a form at 127.0.0.1 but cannot read the
                # token off our pages, so it cannot empty
                # someone else's shelf.
                removing = path.startswith("/remove/")
                discarding = path.startswith("/trash-delete/")
                work_id = path.removeprefix(
                    "/remove/" if removing else
                    "/trash-delete/" if discarding else "/restore/")
                if not is_valid_work_id(work_id) or (
                    not reader.node.records_for(work_id)
                    and work_id not in reader.node.manifests
                    and work_id not in reader.node.declined
                ):
                    self._html(None)
                    return
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                if removing:
                    if reader.node.is_pledged(work_id):
                        # Plain words, no terminal: the page that
                        # explains the commitment is the refusal.
                        self._html(reader.remove_page(work_id),
                                   status=400)
                        return
                    try:
                        reader.remove_work(work_id)
                    except (ValueError, OSError) as error:
                        self._html(reader.remove_page(
                            work_id,
                            error=reader._friendly(error)),
                            status=400)
                        return
                    reader.network.note_local_change()
                    target = "/removed"
                elif discarding:
                    reader.node.discard_trash(work_id)
                    target = "/removed"
                else:
                    try:
                        reader.restore_work(work_id)
                    except OSError:
                        self._html(reader.work_page(
                            work_id,
                            notice=reader._disk_refusal())
                            or reader.removed_page(), status=400)
                        return
                    target = (f"/work/{quote(work_id)}"
                              if reader.node.records_for(work_id)
                              else "/removed")
                self._send(b"", "text/plain; charset=utf-8",
                           status=303, extra={"Location": target})
                return
            if path.startswith(("/block/", "/unblock/")):
                # Blocking is local moderation: purge and refuse
                # this key on this shelf only; unblocking is its
                # way back. Both change this shelf, so both carry
                # the same per-process form token, and a block
                # also needs the confirmation screen's own field:
                # a POST that never saw what would leave — a stale
                # one-click form included — blocks nothing and is
                # answered with that screen. This shelf's own key
                # is refused by the node whatever the form says.
                unblocking = path.startswith("/unblock/")
                curator = path.removeprefix(
                    "/unblock/" if unblocking else "/block/")
                if not is_hex(curator, 64):
                    self._html(None)
                    return
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                if unblocking:
                    reader.node.unblock_curator(curator)
                    page_text = fields.get("page", "")
                    page = (int(page_text)
                            if page_text.isascii()
                            and page_text.isdigit()
                            and len(page_text) <= 9 else 1)
                    target = (f"/blocked?page={page}"
                              if page > 1 else "/blocked")
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location": target})
                    return
                # The work the reader came from, allowlisted by
                # shape, never an open redirect.
                return_to = fields.get("return_to", "")
                work_id = (return_to.removeprefix("/work/")
                           if return_to.startswith("/work/")
                           and is_valid_work_id(
                               return_to.removeprefix("/work/"))
                           else "")
                if fields.get("confirmed") != "1":
                    self._html(reader.block_page(curator, work_id),
                               status=400)
                    return
                try:
                    reader.node.block_curator(
                        curator,
                        own_key=reader._own_curator_key())
                except ValueError as error:
                    self._html(reader.block_page(
                        curator, work_id,
                        error=reader._friendly(error)), status=400)
                    return
                # Back to the work when it is still here to read;
                # when the block took its last record and no copy
                # is held, the blocked list is the honest landing
                # — it shows the block and its way back, where a
                # vanished work page would only say not found.
                target = (f"/work/{quote(work_id)}"
                          if work_id and (
                              reader.node.records_for(work_id)
                              or work_id in reader.node.manifests)
                          else "/blocked")
                self._send(b"", "text/plain; charset=utf-8",
                           status=303,
                           extra={"Location": target})
                return
            if path.startswith("/collections/"):
                # Signing or following a collection changes what
                # this shelf publishes or keeps, so every one of
                # these forms carries the same per-process token
                # as add/write, under a body cap sized for a whole
                # checklist and a field cap just past it.
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_COLLECTION_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                try:
                    raw = parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace"),
                        keep_blank_values=True,
                        max_num_fields=MAX_COLLECTION_CHOICES + 16)
                except ValueError:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {key: values[0]
                          for key, values in raw.items()}
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                action_path = path.removeprefix("/collections/")
                if action_path == "new" or action_path.startswith(
                        "edit/"):
                    collection_id = (
                        action_path.removeprefix("edit/")
                        if action_path.startswith("edit/") else "")
                    if collection_id and not (
                            is_valid_collection_id(collection_id)
                            and collection_id
                            in reader.node.collections):
                        self._html(None)
                        return
                    chosen = raw.get("work", [])
                    try:
                        if collection_id:
                            saved = reader.edit_collection(
                                collection_id, fields, chosen,
                                works_unchanged=fields.get(
                                    "works_unchanged") == "1")
                            flag = "saved=1"
                        else:
                            saved = reader.create_collection(
                                fields, chosen)
                            flag = "created=1"
                    except ValueError as error:
                        # Everything typed and ticked comes back,
                        # so fixing one thing never means starting
                        # the list over. A list too large to show
                        # keeps its signed works, not the empty
                        # checklist the form never carried.
                        values = {
                            "name": fields.get("name", ""),
                            "description": fields.get(
                                "description", ""),
                            "work_ids": (
                                list(reader.node.collections[
                                    collection_id].work_ids)
                                if collection_id and fields.get(
                                    "works_unchanged") == "1"
                                else chosen),
                        }
                        self._html(reader.collection_form_page(
                            collection_id, error=str(error),
                            values=values), status=400)
                        return
                    except OSError:
                        self._html(reader.collection_form_page(
                            collection_id,
                            error=reader._t(
                                "the collection could not be saved "
                                "on this computer — the disk may be "
                                "full or not writable. Free some "
                                "space and try again"),
                            values={
                                "name": fields.get("name", ""),
                                "description": fields.get(
                                    "description", ""),
                                "work_ids": chosen}), status=500)
                        return
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location":
                                      f"/collection/{quote(saved)}"
                                      f"?{flag}"})
                    return
                if action_path.startswith("continue/"):
                    collection_id = action_path.removeprefix(
                        "continue/")
                    if not (is_valid_collection_id(collection_id)
                            and collection_id
                            in reader.node.collections):
                        self._html(None)
                        return
                    try:
                        saved = reader.continue_collection(
                            collection_id, fields)
                    except ValueError as error:
                        self._html(reader.collection_page(
                            collection_id,
                            action_error=str(error)), status=400)
                        return
                    except OSError:
                        self._html(reader.collection_page(
                            collection_id,
                            action_error=reader._t(
                                "the collection could not be saved "
                                "on this computer — the disk may be "
                                "full or not writable. Free some "
                                "space and try again")), status=500)
                        return
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location":
                                      f"/collection/{quote(saved)}"
                                      "?created=1"})
                    return
                if action_path.startswith("follow/"):
                    collection_id = action_path.removeprefix(
                        "follow/")
                    if not (is_valid_collection_id(collection_id)
                            and collection_id
                            in reader.node.collections):
                        self._html(None)
                        return
                    try:
                        reader.follow_collection(
                            collection_id, fields.get("action", ""))
                    except ValueError as error:
                        self._html(reader.collection_page(
                            collection_id,
                            action_error=str(error)), status=400)
                        return
                    flag = ("following=1"
                            if fields.get("action") == "follow"
                            else "unfollowed=1")
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location":
                                      f"/collection/"
                                      f"{quote(collection_id)}"
                                      f"?{flag}"})
                    return
                if action_path.startswith("work/"):
                    work_id = action_path.removeprefix("work/")
                    if not is_valid_work_id(work_id) or not (
                            reader.node.records_for(work_id)
                            or work_id in reader.node.manifests):
                        self._html(None)
                        return
                    collection_id = fields.get("collection", "")
                    if not is_valid_collection_id(collection_id):
                        self._html(reader.work_page(
                            work_id,
                            network_error=reader._t(
                                "that collection is not on this "
                                "shelf — nothing was changed")),
                            status=400)
                        return
                    try:
                        reader.change_work_collection(
                            work_id, collection_id,
                            fields.get("action", ""))
                    except KeyError:
                        self._html(reader.work_page(
                            work_id,
                            network_error=reader._t(
                                "that collection is not on this "
                                "shelf — nothing was changed")),
                            status=400)
                        return
                    except ValueError as error:
                        self._html(reader.work_page(
                            work_id, network_error=str(error)),
                            status=400)
                        return
                    flag = ("collected=1"
                            if fields.get("action") == "add"
                            else "uncollected=1")
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location":
                                      f"/work/{quote(work_id)}"
                                      f"?{flag}"})
                    return
                self._html(None)
                return
            if path.startswith("/follow/"):
                # Following changes local reader state, so it
                # carries the same per-process form token.
                curator = path.removeprefix("/follow/")
                if not is_hex(curator, 64):
                    self._html(None)
                    return
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                try:
                    if fields.get("action") == "follow":
                        # The own key is refused here too, not only
                        # hidden: no form offers it, and a hand-made
                        # POST gets the same answer. Unfollow stays
                        # allowed for a self-follow stored earlier.
                        reader.node.follow_curator(
                            curator,
                            own_key=reader._own_curator_key())
                    elif fields.get("action") == "unfollow":
                        reader.node.unfollow_curator(curator)
                    else:
                        raise ValueError(reader._t("unknown follow action"))
                except ValueError as error:
                    self._send(reader._friendly(error).encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=400)
                    return
                # Return target is allowlisted, never an open
                # redirect: only this shelf's own pages.
                target = fields.get("return_to", "")
                if target != "/following" and not (
                        target.startswith("/curator/")
                        and is_hex(
                            target.removeprefix("/curator/"), 64)
                        or target.startswith("/work/")
                        and is_valid_work_id(
                            target.removeprefix("/work/"))):
                    target = "/following"
                self._send(b"", "text/plain; charset=utf-8",
                           status=303,
                           extra={"Location": target})
                return
            if path.startswith("/like/"):
                work_id = path.removeprefix("/like/")
                if not is_valid_work_id(work_id) or (
                    not reader.node.records_for(work_id)
                    and work_id not in reader.node.manifests
                ):
                    self._html(None)
                    return
                try:
                    length = int(
                        self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_FORM_BYTES:
                    self._send(reader._t("form too large").encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                try:
                    reader.node.publish_like(
                        reader._curator_identity(), work_id,
                        liked=fields.get("liked") == "1",
                        submission_id=fields.get("submission_id", ""))
                except ValueError as error:
                    self._send(reader._friendly(error).encode("utf-8"),
                               "text/plain; charset=utf-8",
                               status=400)
                    return
                reader.network.note_local_change()
                self._send(b"", "text/plain; charset=utf-8",
                           status=303,
                           extra={"Location": _social_return(
                               reader, work_id, fields)})
                return
            if path.startswith("/note/"):
                # Signing a note changes what this shelf publishes,
                # so it carries the same per-process form token as
                # add/progress/display.
                work_id = path.removeprefix("/note/")
                if not is_valid_work_id(work_id) or (
                    not reader.node.records_for(work_id)
                    and work_id not in reader.node.manifests
                ):
                    self._html(None)
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_NOTE_FORM_BYTES:
                    self._send(reader._t("note form too large").encode("utf-8"),
                               "text/plain; charset=utf-8", status=413)
                    return
                fields = {
                    key: values[0] for key, values in parse_qs(
                        self.rfile.read(length).decode(
                            "utf-8", "replace")).items()
                }
                if not _token_matches(
                        fields.get("token", ""), reader.form_token):
                    self._forbidden()
                    return
                try:
                    reader.add_note(work_id, fields)
                except ValueError as error:
                    # The error and its form are the page, visible
                    # without scrolling a whole record to its tail.
                    where, part = _social_place(reader, work_id, fields)
                    self._html(reader.note_error_page(
                        work_id, reader._friendly(error), fields,
                        return_to=where, return_part=part),
                        status=400)
                    return
                where, _part = _social_place(reader, work_id, fields)
                self._send(
                    b"", "text/plain; charset=utf-8", status=303,
                    extra={"Location":
                           _social_return(reader, work_id, fields)
                           if where == "read" else
                           f"/work/{quote(work_id)}?noted=1#notes"})
                return
            if path != "/display" and not path.startswith("/progress/"):
                self._html(None)
                return
            work_id = path.removeprefix("/progress/")
            # Progress only for works this shelf knows; the form token
            # stops other websites posting here (they can reach
            # 127.0.0.1, but they cannot read the token off our pages).
            # The same token guards the display settings.
            if path != "/display" and (
                not is_valid_work_id(work_id) or (
                    not reader.node.records_for(work_id)
                    and work_id not in reader.node.manifests
                )
            ):
                self._html(None)
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0 or length > MAX_FORM_BYTES:
                self._send(reader._t("form too large").encode("utf-8"), "text/plain; charset=utf-8",
                           status=413)
                return
            fields = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
            token = fields.get("token", [""])[0]
            if not _token_matches(token, reader.form_token):
                self._forbidden()
                return
            if path == "/display":
                # Reset rides the same route, so it gets the same
                # form-token guard and body cap as saving above;
                # the action field is the only thing that tells
                # the two apart, and any other action is refused
                # rather than guessed at.
                if fields.get("action") == ["reset"]:
                    try:
                        reader.display.reset()
                    except OSError:
                        self._send(reader._t("could not reset display settings").encode("utf-8"),
                                   "text/plain; charset=utf-8",
                                   status=500)
                        return
                    self._send(b"", "text/plain; charset=utf-8",
                               status=303,
                               extra={"Location": "/display"})
                    return
                if "action" in fields:
                    self._send(reader._t("invalid display settings").encode("utf-8"),
                               "text/plain; charset=utf-8", status=400)
                    return
                try:
                    reader.display.set(
                        fields.get("text_size", [""])[0],
                        fields.get("typeface", [""])[0],
                        fields.get("line_spacing", [""])[0],
                        fields.get("theme", [""])[0],
                        fields.get("width", [""])[0],
                        fields.get("alignment", [""])[0],
                        fields.get("paragraph_spacing", [""])[0],
                        language=fields.get(
                            "language", [reader.lang])[0],
                    )
                except ValueError:
                    self._send(reader._t("invalid display settings").encode("utf-8"),
                               "text/plain; charset=utf-8", status=400)
                    return
                except OSError:
                    self._send(reader._t("could not save display settings").encode("utf-8"),
                               "text/plain; charset=utf-8", status=500)
                    return
                self._send(b"", "text/plain; charset=utf-8", status=303,
                           extra={"Location": "/display"})
                return
            target = ("read" if fields.get("return_to", [""])[0]
                      == "read" else "work")
            if fields.get("chapter", [""])[0]:
                try:
                    reader.mark_chapter(
                        work_id, fields["chapter"][0][:32])
                except ValueError:
                    self._html(reader.progress_error_page(
                        work_id, reader._t(
                            "that chapter is not in this book's "
                            "index here, so nothing was changed. "
                            "Open the book and pick a chapter from "
                            "its own list."),
                        return_to="read"), status=400)
                    return
                except OSError:
                    self._html(reader.progress_error_page(
                        work_id, reader._t(
                            "your progress could not be saved this "
                            "time. Nothing was changed; try again."),
                        return_to="read"), status=500)
                    return
                self._send(b"", "text/plain; charset=utf-8", status=303,
                           extra={"Location":
                                  f"/read/{quote(work_id)}?to=continuar#continuar"})
                return
            # parse_qs drops an emptied field, so an absent
            # percent is the blank the reader left -- passed on
            # as blank, never defaulted to the zero that used to
            # erase a saved place without a word.
            # The part the form stood on, when it stood on one:
            # two small whole numbers or nothing -- a tampered
            # hidden field never blocks the save and never
            # stores a place that does not exist.
            form_part = form_parts = 0
            asked_part = fields.get("parte", [""])[0]
            asked_parts = fields.get("partes", [""])[0]
            if len(asked_part) <= 6 and len(asked_parts) <= 6 \
                    and asked_part.isdigit() and asked_parts.isdigit() \
                    and 1 <= int(asked_part) <= int(asked_parts) \
                    <= MAX_PARTS:
                form_part, form_parts = int(asked_part), \
                    int(asked_parts)
            if fields.get("finish", [""])[0] == "1":
                # One click from the book's last part. The note is
                # kept server-side (finish_reading), so this form
                # carries no note, percent, or status to tamper
                # with; the token above already guarded it.
                try:
                    reader.finish_reading(work_id)
                except (ValueError, OSError):
                    self._html(reader.progress_error_page(
                        work_id, reader._t(
                            "your progress could not be saved this "
                            "time. Nothing was changed; try again."),
                        return_to="read", part=form_part,
                        part_total=form_parts), status=500)
                    return
                back = f"/read/{quote(work_id)}"
                if form_part:
                    back += f"?parte={form_part}"
                self._send(b"", "text/plain; charset=utf-8", 303,
                           extra={"Location": back})
                return
            typed = {
                "status": fields.get("status", ["reading"])[0],
                "percent": (fields["percent"][0][:20]
                            if "percent" in fields else ""),
                "note": fields.get("note", [""])[0][:MAX_NOTE_LENGTH],
            }
            try:
                reader.save_progress(
                    work_id, typed["status"],
                    fields["percent"][0] if "percent" in fields
                    else None,
                    fields.get("note", [""])[0],
                    part=form_part, part_total=form_parts)
            except ValueError as error:
                self._html(reader.progress_error_page(
                    work_id, str(error), return_to=target,
                    values=typed, part=form_part,
                    part_total=form_parts), status=400)
                return
            except OSError:
                self._html(reader.progress_error_page(
                    work_id, reader._t(
                        "your progress could not be saved this "
                        "time. Nothing was changed; try again."),
                    return_to=target, values=typed,
                    part=form_part, part_total=form_parts),
                    status=500)
                return
            # Back to the part the reader saved from, never
            # dropped at part 1 of a long book for saving.
            back = f"/{target}/{quote(work_id)}"
            if target == "read" and form_part:
                back += f"?parte={form_part}"
            self._send(b"", "text/plain; charset=utf-8", status=303,
                       extra={"Location": back})

        def _get(self):
            if not self._host_ok():
                return
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/" and not parsed.query:
                # The software always opens on the showcase.
                self._html(reader.vitrine_page())
            elif path in ("/", "/shelf"):
                params = parse_qs(parsed.query)
                try:
                    page = _page_from_params(params, language=reader.lang)
                except ValueError as error:
                    self._html(reader.home(error=str(error)))
                else:
                    # Each reading shelf pages on its own
                    # parameter; a malformed one is reported in
                    # its section only, the rest of the shelf
                    # asked for correctly still lists.
                    pages, errors = {}, {}
                    for name in ("reading_page", "want_page",
                                 "finished_page"):
                        try:
                            pages[name] = _page_from_params(
                                params, name, reader.lang)
                        except ValueError as error:
                            pages[name] = 1
                            errors[name] = str(error)
                    self._html(reader.home(
                        page, reading_page=pages["reading_page"],
                        reading_error=errors.get("reading_page", ""),
                        want_page=pages["want_page"],
                        want_error=errors.get("want_page", ""),
                        finished_page=pages["finished_page"],
                        finished_error=errors.get(
                            "finished_page", ""),
                        starter_notice=params.get(
                            "starter", [""])[0] == "1",
                        starter_skipped_removed=(
                            int(params.get(
                                "kept-removed", ["0"])[0])
                            if params.get(
                                "kept-removed", ["0"])[0]
                            .isdigit()
                            and len(params.get(
                                "kept-removed", ["0"])[0]) <= 6
                            else 0),
                        kind=params.get("kind", [""])[0],
                        sort=params.get("sort", [""])[0]))
            elif path == "/favicon.svg":
                self._send(_FAVICON_SVG, "image/svg+xml")
            elif path == "/search":
                params = parse_qs(parsed.query)
                query = params.get("q", [""])[0]
                full = params.get("full", [""])[0] == "1"
                try:
                    page = _page_from_params(params, language=reader.lang)
                    filters = _filters_from_params(params, reader.lang)
                    if full and filters.active:
                        raise ValueError(reader._t(
                            "facet filters narrow the catalog "
                            "search; 'inside held works' does not "
                            "take them"))
                except ValueError as error:
                    raw_filters = {
                        name: params.get(name, [""])[0][:500]
                        for name in ("lang", "format", "tag",
                                     "author", "year_from",
                                     "year_to", "held")}
                    self._html(reader.search(
                        query, full_text=full, error=str(error),
                        raw_filters=raw_filters))
                else:
                    self._html(reader.search(
                        query, full_text=full, filters=filters,
                        page=page))
            elif path == "/add":
                self._html(reader.add_page())
            elif path == "/write":
                params = parse_qs(parsed.query)
                edition_of = params.get("edition_of", [""])[0]
                context = edition_of if is_valid_work_id(
                    edition_of) else ""
                values, notice = {}, ""
                if context:
                    values, notice = reader.edition_form_values(
                        context)
                # One named draft opens as itself; an invented
                # identity opens a blank form, never somebody's
                # other text. "Start another text" is blank on
                # purpose. Otherwise the latest kept draft of
                # this context wins over the blank form and over
                # prefilling from the earlier edition.
                wanted = params.get("draft", [None])[0]
                if wanted is not None:
                    draft = reader.drafts.by_id(wanted)
                    if draft is None:
                        # An old link is told so, not met with a
                        # blank form that reads as "all lost".
                        values, notice = {}, reader._t(
                            "That draft is not on this machine — it "
                            "may have been discarded or published, "
                            "or the link may be old. The form below "
                            "is a new text; if this machine keeps "
                            "other drafts, they are listed here.")
                elif params.get("new", [""])[0] == "1":
                    draft = None
                else:
                    draft = reader.drafts.get(context)
                if draft is not None:
                    values = dict(draft.values,
                                  draft_id=draft.draft_id,
                                  draft_stamp=draft.stamp)
                    notice = ""
                self._html(reader.write_page(
                    values=values, notice=notice,
                    draft_saved_at=draft.saved_at if draft else 0,
                    draft_corrupt=reader.drafts.load_error))
            elif path == "/network":
                self._html(reader.network_page())
            elif path == "/channel":
                self._html(reader.channel_page())
            elif path == "/showcase/machado.jpg":
                self._send(portrait_bytes(), "image/jpeg")
            elif path == "/showcase/book.epub":
                from .classics_bundled import BUNDLED_CLASSICS, unpack
                data = next(unpack(e) for e in BUNDLED_CLASSICS
                            if e[0] == SHOWCASE_TITLE)
                self._send(data, "application/epub+zip", extra={
                    "Content-Disposition":
                        'attachment; filename="memorias-postumas-'
                        'de-bras-cubas.epub"'})
            elif path == "/network/invite":
                try:
                    data = reader.network.invite_bytes()
                except (NetworkError, ValueError) as error:
                    self._html(reader.network_page(
                        error=str(error)), status=400)
                else:
                    self._send(
                        data, "application/json", extra={
                            "Content-Disposition":
                                'attachment; '
                                'filename="liv-invite.json"',
                            "Content-Security-Policy": "sandbox",
                        })
            elif path == "/help":
                self._html(reader.help_page())
            elif path == "/display":
                self._html(reader.display_page())
            elif path == "/backup":
                # The page a person reads. The archive itself is
                # only ever the token-guarded POST below: a GET
                # carrying the private key could be pulled by a
                # link, a prefetcher, or another site.
                self._html(reader.backup_page())
            elif path.startswith("/stocking/"):
                # Not an open door: this claims a step a
                # token-guarded POST already consented to, under a
                # name only that answer carried, exactly once --
                # starting the work in the background -- and then
                # answers its real state until the landing itself
                # is claimed once. An invented, expired or landed
                # name stocks nothing and says no more than that.
                # ``manual=1`` is the one word this address
                # reads: the same state page without the reload
                # that would steal focus. Anything else in the
                # query changes nothing and is never reflected.
                result = reader.stocking_status(
                    path.removeprefix("/stocking/"),
                    automatic=parse_qs(parsed.query).get(
                        "manual", [""])[0] != "1")
                if result is None:
                    self._html(reader.stocking_step_gone_page(),
                               status=400)
                else:
                    self._send_stocking(result)
            elif path == "/removed":
                self._html(reader.removed_page())
            elif path.startswith("/trash-delete/"):
                work_id = path.removeprefix("/trash-delete/")
                self._html(reader.trash_delete_page(work_id)
                           if is_valid_work_id(work_id) else None)
            elif path.startswith("/remove/"):
                work_id = path.removeprefix("/remove/")
                self._html(reader.remove_page(work_id)
                           if is_valid_work_id(work_id) else None)
            elif path == "/following":
                self._html(reader.following_page())
            elif path == "/blocked":
                try:
                    page = _page_from_params(parse_qs(parsed.query), language=reader.lang)
                except ValueError as error:
                    self._html(reader.blocked_page(
                        error=str(error)))
                else:
                    self._html(reader.blocked_page(page))
            elif path.startswith("/block/"):
                # The confirmation screen only: looking at it
                # blocks nothing, exactly like removing a book.
                curator = path.removeprefix("/block/")
                work_id = parse_qs(parsed.query).get(
                    "work", [""])[0]
                self._html(reader.block_page(curator, work_id)
                           if is_hex(curator, 64) else None)
            elif path == "/my-articles":
                self._html(reader.my_articles_page())
            elif path == "/collections":
                try:
                    page = _page_from_params(parse_qs(parsed.query), language=reader.lang)
                except ValueError as error:
                    self._html(reader.collections_page(
                        error=str(error)))
                else:
                    self._html(reader.collections_page(page))
            elif path == "/collections/new":
                # A work named by its own page starts ticked, but
                # only one this shelf knows: an invented ID in
                # the address pre-selects nothing.
                work_id = parse_qs(parsed.query).get(
                    "work", [""])[0]
                values = None
                if is_valid_work_id(work_id) and (
                        reader.node.records_for(work_id)
                        or work_id in reader.node.manifests):
                    values = {"work_ids": [work_id]}
                self._html(reader.collection_form_page(
                    values=values))
            elif path.startswith("/collections/edit/"):
                collection_id = path.removeprefix(
                    "/collections/edit/")
                self._html(reader.collection_form_page(collection_id)
                           if is_valid_collection_id(collection_id)
                           else None)
            elif path.startswith("/work/"):
                work_id = path.removeprefix("/work/")
                if not is_valid_work_id(work_id):
                    self._html(None)
                else:
                    # The two listings page independently, so
                    # their parameters are parsed independently
                    # and their errors reported separately,
                    # each in its own section; neither bad
                    # number suppresses the other listing.
                    params = parse_qs(parsed.query)
                    page, error = 1, ""
                    try:
                        page = _page_from_params(params, language=reader.lang)
                    except ValueError as exc:
                        error = str(exc)
                    editions_page, editions_error = 1, ""
                    try:
                        editions_page = _page_from_params(
                            params, "editions_page", reader.lang)
                    except ValueError as exc:
                        editions_error = str(exc)
                    similar_page, similar_error = 1, ""
                    try:
                        similar_page = _page_from_params(
                            params, "similar_page", reader.lang)
                    except ValueError as exc:
                        similar_error = str(exc)
                    notice = (
                        "Added to your shelf. It is stored by its "
                        "content hash, signed into the catalog, and "
                        "ready for other shelves to replicate."
                        if params.get("added") == ["1"] else
                        "That exact file is already on your shelf — "
                        "same content, same work, nothing duplicated. "
                        "Nothing you typed this time was applied: the "
                        "title, kind, and license below stay exactly "
                        "as they were signed before, even if you typed "
                        "different ones now. A signed record is not "
                        "edited by sending the same file again, so "
                        "check the record below before trusting it "
                        "as corrected."
                        if params.get("already") == ["1"] else
                        "Published on your shelf. Your text is now "
                        "a work like any book: stored by its content "
                        "hash, signed into the catalog, and ready "
                        "for other shelves to replicate."
                        if params.get("published") == ["1"] else
                        ("Downloaded from the network and verified "
                         "against its fingerprint. It is on your "
                         "shelf now; LIV never runs it, and "
                         "downloading it here brings a plain .bin "
                         "attachment."
                         if _work_non_book_kind(
                             reader.node.records_for(work_id)) else
                         "Downloaded from the network and verified "
                         "against its fingerprint. It is on your "
                         "shelf now and reads offline.")
                        if params.get("fetched") == ["1"] else
                        "Your note was signed with this shelf's "
                        "curator key and is ready to replicate to "
                        "other shelves."
                        if params.get("noted") == ["1"] else
                        "Added to your collection, as its newest "
                        "signed version."
                        if params.get("collected") == ["1"] else
                        "Taken out of your collection, as its "
                        "newest signed version. The book itself "
                        "stays on your shelf."
                        if params.get("uncollected") == ["1"] else "")
                    self._html(reader.work_page(
                        work_id, page, error=error,
                        editions_page=editions_page,
                        editions_error=editions_error,
                        similar_page=similar_page,
                        similar_error=similar_error,
                        notice=notice))
            elif path.startswith("/read/") \
                    and path.endswith("/chapter"):
                # /read/<work-id>/chapter?capitulo=55: the index
                # form, answered by the book's own index. The only
                # redirect is to an anchor that index carries, in
                # this book; a choice or a miss is a page here.
                work_id = path.removeprefix(
                    "/read/").removesuffix("/chapter")
                result = (reader.chapter_jump(
                    work_id,
                    parse_qs(parsed.query).get(
                        "capitulo", [""])[0][:80])
                    if is_valid_work_id(work_id) else None)
                if result is None:
                    self._html(None)
                elif result[0] is not None:
                    where = reader.read_part_for_anchor(
                        work_id, result[0]) or 1
                    self._send(
                        b"", "text/plain; charset=utf-8", status=303,
                        extra={"Location":
                               f"/read/{quote(work_id)}"
                               + (f"?parte={where}" if where > 1 else "")
                               + f"#{result[0]}"})
                else:
                    self._html(result[1])
            elif path.startswith("/read/"):
                work_id = path.removeprefix("/read/")
                if not is_valid_work_id(work_id):
                    self._html(None)
                else:
                    params = parse_qs(parsed.query)
                    wanted = params.get("to", [""])[0]
                    destination = (wanted if wanted
                                   in _READ_DESTINATIONS else "")
                    # A part asked for badly (words, zero, a huge
                    # number) is still a person trying to read:
                    # words open the book, numbers clamp in
                    # read_page -- never an error page for a page
                    # number.
                    raw_part = params.get("parte", [""])[0].strip()
                    part = None
                    if raw_part.isascii() and raw_part.isdigit():
                        part = (10 ** 9 if len(raw_part) > 9
                                else int(raw_part))
                    find = params.get("achar", [""])[0][:MAX_QUERY_LENGTH]
                    def _counted(name):
                        raw = params.get(name, [""])[0].strip()
                        return (int(raw) if raw.isascii()
                                and raw.isdigit()
                                and len(raw) <= 9 else 0)
                    preparing = (None if params.get("open") == ["1"]
                                 else reader.preparation_page(
                                     work_id, destination, part, find,
                                     _counted("trecho"),
                                     _counted("lista")))
                    self._html(preparing if preparing is not None
                               else reader.read_page(
                                   work_id, part, destination, find,
                                   passage=_counted("trecho"),
                                   list_page=_counted("lista")))
            elif path.startswith("/download/"):
                work_id = path.removeprefix("/download/")
                result = reader.download(work_id) if is_valid_work_id(work_id) else None
                if result is None:
                    # A copy damaged here is not a missing book:
                    # say so, still serving no unverified byte.
                    self._html(reader.damaged_page(work_id, failed=True)
                               if is_valid_work_id(work_id) else None)
                else:
                    data, content_type, filename = result
                    self._send(data, content_type, extra={
                        "Content-Disposition": f'attachment; filename="{filename}"',
                        # Even if a viewer ignores the attachment, the
                        # bytes get no origin privileges.
                        "Content-Security-Policy": "sandbox",
                    })
            elif path.startswith("/image/"):
                # /image/<work-id>/<index>: the index names an image
                # the book embeds or paints, vetted in epub_text /
                # pdf_text; no path or object number from the
                # request ever reaches the book.
                rest = path.removeprefix("/image/")
                work_id, _, index_text = rest.partition("/")
                result = None
                # ASCII digits only, and few of them: a superscript
                # two passes isdigit() while int() raises on it, and
                # a 5,000-digit index trips int()'s own digit limit
                # -- both cut the connection for what is simply no
                # such image. No book embeds a billion images.
                if is_valid_work_id(work_id) \
                        and index_text.isascii() \
                        and index_text.isdigit() \
                        and len(index_text) <= 9:
                    result = reader.epub_image(work_id, int(index_text)) \
                        or reader.pdf_image(work_id, int(index_text))
                if result is None:
                    self._html(None)
                else:
                    data, content_type = result
                    self._send(data, content_type, extra={
                        "Content-Security-Policy": "sandbox",
                    })
            elif path.startswith("/collection/"):
                collection_id = path.removeprefix("/collection/")
                params = parse_qs(parsed.query)
                notice = (
                    "Your collection was signed with this shelf's "
                    "key and is here. With the network off it "
                    "stays only on this shelf."
                    if params.get("created") == ["1"] else
                    "Saved as the newest signed version. Older "
                    "versions stay in the history below."
                    if params.get("saved") == ["1"] else
                    "You follow this collection now. Nothing was "
                    "downloaded and no network was switched on; "
                    "the next syncs bring and keep its works."
                    if params.get("following") == ["1"] else
                    "You no longer follow this collection. "
                    "Nothing already kept was deleted."
                    if params.get("unfollowed") == ["1"] else "")
                try:
                    page = _page_from_params(params, language=reader.lang)
                except ValueError as error:
                    self._html(reader.collection_page(
                        collection_id, error=str(error),
                        notice=notice))
                else:
                    self._html(reader.collection_page(
                        collection_id, page, notice=notice))
            elif path.startswith("/curator/"):
                curator = path.removeprefix("/curator/")
                if not is_hex(curator, 64):
                    self._html(None)
                else:
                    # The two listings page independently, so
                    # their parameters are parsed independently
                    # and their errors reported separately,
                    # each in its own section; neither bad
                    # number suppresses the other listing.
                    params = parse_qs(parsed.query)
                    page, error = 1, ""
                    try:
                        page = _page_from_params(params, language=reader.lang)
                    except ValueError as exc:
                        error = str(exc)
                    collections_page, collections_error = 1, ""
                    try:
                        collections_page = _page_from_params(
                            params, "collections_page", reader.lang)
                    except ValueError as exc:
                        collections_error = str(exc)
                    self._html(reader.curator_page(
                        curator, page, error=error,
                        collections_page=collections_page,
                        collections_error=collections_error))
            else:
                self._html(None)

    server = BoundedThreadingHTTPServer(
        (host, port), Handler,
        max_connections=max_concurrent_requests,
        busy_error=reader._t("reader busy"),
    )
    # The network connection lives and dies with the reader: it
    # starts here only when the reader previously switched it on
    # (off by default means zero network), and closing the reader
    # stops announcing, serving, and syncing while keeping the
    # choice for the next open.
    reader.network.start_if_enabled()
    server.reader = reader  # type: ignore[attr-defined]
    _close = server.server_close

    def server_close() -> None:
        reader.network.shutdown()
        _close()

    server.server_close = server_close  # type: ignore[method-assign]
    return server


def serve_reader(node: Node, host: str = "127.0.0.1", port: int = 8789,
                 data_dir: str | None = None) -> None:
    server = make_reader_server(node, host, port, data_dir=data_dir)
    # flush: when stdout is a pipe or a log file it is block-buffered,
    # and an unflushed startup line leaves the person staring at a
    # silent terminal that looks hung.  The address shown is the one
    # that works from this machine (wildcard -> loopback, IPv6 in
    # brackets), with the port actually bound.
    print(f"Reader at {display_url(host, server.server_address[1])} "
          "— Ctrl+C to stop", flush=True)
    if not _is_loopback_bind(host):
        print("Warning: bound beyond loopback — anyone who can reach this "
              "port can read every work held here. Use `serve` for peers.",
              flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def serve_reader_in_thread(node: Node, host: str = "127.0.0.1", port: int = 0,
                           data_dir: str | None = None):
    """Start the reader in a background thread (tests/demo)."""
    server = make_reader_server(node, host, port, data_dir=data_dir)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, display_url(host, server.server_address[1])
