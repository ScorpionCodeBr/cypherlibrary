"""Safe Markdown rendering for the reading page: a closed subset.

A Markdown work is untrusted bytes like every other work -- an
article replicated from a stranger must read as an article
(headings, emphasis, lists, quotations, tables, code, footnotes)
without ever becoming markup the author chose. So this renderer
generates every tag itself and HTML-escapes every character that
came from the work: raw HTML in the source is shown as the words
it is, never passed through, and there is no sanitizer to outwit
because no source markup survives in the first place.

The subset, deliberately closed:

* ATX and setext headings (the page already carries the work's
  title as its one ``<h1>``, so ``#`` reads as ``<h2>`` and so on,
  capped at ``<h6>``), each with a generated anchor an in-text
  ``#fragment`` link can reach;
* paragraphs, hard line breaks (two trailing spaces or a trailing
  backslash), horizontal rules, block quotations;
* bold, italic, strikethrough, inline code, and fenced code
  blocks (not indented ones: four spaces is how a Brazilian
  article indents its first line);
* unordered, ordered, nested, and task lists;
* pipe tables with column alignment;
* footnotes, numbered by first reference, gathered at the end;
* links -- inline, reference, autolinks, and bare addresses --
  only to ``http``/``https`` addresses a person could mean, or to
  a fragment of this same work. Anything else (``javascript:``,
  ``data:``, credentials in the address, a loopback or private
  literal address, spaces or quotes smuggled in) is not a link at
  all and reads as plain words. A kept link opens in a new tab
  with ``rel="noopener noreferrer"``, so reading never hands the
  shelf's page to the destination, and nothing is fetched until
  the reader clicks;
* images are never loaded: a remote image would tell a server
  what someone is reading, on a page that promises offline
  reading. An image reads as its alternative text, linked when
  its address passes the same link rules, so opening it stays
  the reader's explicit click.

What is not here, on purpose: raw HTML, scripts, styles, embedded
media, link titles, and any attribute the source could name. A
construct outside the subset, or a malformed one, degrades to the
escaped words themselves instead of failing the page.

Hostile-input bounds: every lookahead is capped (link text,
address, code span, emphasis span), nesting depth is capped, and
the inline scan moves forward in C-speed jumps between special
characters, so a pathological megabyte of brackets and asterisks
renders in about the time an honest one does -- no backtracking
expression ever runs over the whole text. The caller bounds the
whole work (:data:`MAX_MARKDOWN_CHARS`) and falls back to plain
text past it, said out loud on the page.
"""

from __future__ import annotations

import html
import ipaddress
import re
import unicodedata
from urllib.parse import unquote
from dataclasses import dataclass, field

# The whole work one rendering may carry, matching the reader's
# showing bound for the other formats. Past it the reader shows
# the plain text in parts instead of rendering without a bound.
MAX_MARKDOWN_CHARS = 16_000_000

_MAX_LINK_TEXT = 1_000
_MAX_URL = 2_048
_MAX_SPAN = 10_000  # emphasis / inline code / strikethrough
_MAX_LABEL = 128
_MAX_DEFINITIONS = 2_000
_MAX_COLUMNS = 64
_MAX_DEPTH = 8  # quotations, lists, nested emphasis

_BREAK = "\x00"  # hard line break; controls are stripped first

_SPECIAL = re.compile(r"[\\`!\[\<*_~&\x00]|https?://", re.IGNORECASE)
_ENTITY = re.compile(r"&(?:#\d{1,7}|#[xX][0-9a-fA-F]{1,6}"
                     r"|[a-zA-Z][a-zA-Z0-9]{1,31});")
_AUTOLINK = re.compile(r"<(https?://[^\s<>\"']{1,2048})>", re.IGNORECASE)
_BARE_URL = re.compile(r"https?://[^\s<>\"'`\u201c\u201d\u2018\u2019\u00ab\u00bb\u2014\u2013]{1,2048}", re.IGNORECASE)
_FRAGMENT = re.compile(r"#[^\s\"'<>\\`]{1,200}$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*([^`]{0,64})$")
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_RULE = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_QUOTE = re.compile(r"^ {0,3}>[ \t]?(.*)$")
# Three digits: a list may start at 999, a year at a line's head
# ("1988. A Constituição...") is a sentence, not item 1988.
_ITEM = re.compile(r"^([ \t]*)([-*+]|\d{1,3}[.)])(?:[ \t]+(.*))?$")
_DEFINITION = re.compile(r"^ {0,3}\[([^\]]{1,128})\]:[ \t]*(.*)$")
_DELIMITER = re.compile(r"^:?-+:?$")
_TASK = re.compile(r"^\[([ xX])\][ \t]+(.*)$", re.DOTALL)
_PUNCT = set("\\`*{[(#+-.!_>~|\"'&<)]}=:;/?@$%^,")
# Controls and direction overrides/isolates: a work's words must
# not repaint the page or make a link read as what it is not.
# Ordinary right-to-left text needs neither.
_CONTROLS = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _indent_of(line: str) -> int:
    width = 0
    for char in line:
        if char == " ":
            width += 1
        elif char == "\t":
            width += 4 - width % 4
        else:
            break
    return width


def _dedent(line: str, width: int) -> str:
    """``line`` with up to ``width`` columns of indent removed."""
    removed = 0
    index = 0
    while index < len(line) and removed < width:
        if line[index] == " ":
            removed += 1
        elif line[index] == "\t":
            removed += 4 - removed % 4
        else:
            break
        index += 1
    return " " * max(0, removed - width) + line[index:]


@dataclass
class _Context:
    links: dict = field(default_factory=dict)  # label -> address
    footnotes: dict = field(default_factory=dict)  # label -> text
    footnote_order: list = field(default_factory=list)  # labels, first use
    footnote_refs: dict = field(default_factory=dict)  # label -> count
    footnote_numbers: dict = field(default_factory=dict)
    slugs: dict = field(default_factory=dict)
    image_label: str = "Image (not loaded)"
    notes_label: str = "Notes"


# -- addresses -------------------------------------------------------


def _safe_address(raw: str) -> str | None:
    """The address a link may carry, or ``None`` for plain words.

    Only ``http``/``https`` with a real host, or a fragment of this
    work. Refused whole, never repaired: another scheme, embedded
    credentials (the classic ``https://trusted@evil/`` shape), a
    loopback/private/reserved literal address or ``localhost`` (an
    article must not be able to point a click at the reader's own
    machine or home network), and any space, quote, angle bracket,
    backslash, or control -- the characters an attribute escape
    could be argued with. A public name that resolves privately
    cannot be judged from here; the click is still the reader's.
    """
    address = raw.strip()
    if not address or len(address) > _MAX_URL:
        return None
    if any(char.isspace() or char in "\"'<>\\`"
           or ord(char) < 0x20 or ord(char) == 0x7F
           for char in address):
        return None
    if address.startswith("#"):
        if not _FRAGMENT.match(address):
            return None
        # The anchor a writer copies from elsewhere may carry
        # accents, capitals, or percent-encoding; the generated
        # slug never does, so the fragment is folded the same way.
        fragment = "".join(
            char for char in unicodedata.normalize(
                "NFKD", unquote(address[1:]))
            if not unicodedata.combining(char)).lower()
        fragment = re.sub(r"[^a-z0-9._-]+", "-", fragment).strip("-")
        if not fragment:
            return None
        if fragment.startswith("md-"):
            return "#" + fragment
        return "#md-" + fragment
    match = re.match(r"(https?)://([^/?#]+)([/?#].*)?$", address,
                     re.IGNORECASE)
    if match is None:
        return None
    authority = match.group(2)
    if "@" in authority:
        return None
    host = authority
    bracketed = host.startswith("[")
    if bracketed:
        end = host.find("]")
        if end < 0:
            return None
        name, rest = host[1:end], host[end + 1:]
        if rest:
            if not re.fullmatch(r":[0-9]{1,5}", rest) \
                    or not 0 < int(rest[1:]) <= 65535:
                return None
    else:
        name, colon, port = host.rpartition(":")
        if colon and port.isascii() and port.isdigit():
            # isdigit() alone believes a superscript two, and
            # int() then raises on the work's words.
            if not 0 < int(port) <= 65535:
                return None
        elif colon:
            return None
        else:
            name = host
    # A trailing dot is the same host; judge the host, not its
    # spelling ("localhost." and "printer.local." included).
    judged = name.rstrip(".").lower()
    if not judged or judged == "localhost" \
            or judged.endswith((".localhost", ".local",
                                 ".internal", ".home", ".lan")):
        return None
    try:
        literal = ipaddress.ip_address(name.rstrip("."))
    except ValueError:
        literal = None
    if bracketed and literal is None:
        return None  # brackets name an IP literal or nothing
    if literal is not None:
        if not literal.is_global or (literal.version == 6 and (
                literal in ipaddress.ip_network("64:ff9b::/96")
                or literal in ipaddress.ip_network("64:ff9b:1::/48"))):
            return None  # NAT64 can embed a loopback address
        return address
    # Every spelling a browser resolves to an address without
    # DNS -- 2130706433, 0x7f000001, 0177.0.0.1, 127.1 -- is
    # numeric labels; a canonical global literal already
    # returned above, so numeric here is refused whole. A
    # single label is a home-network name, never a public one.
    labels = judged.split(".")
    if len(labels) < 2 or all(
            re.fullmatch(r"0x[0-9a-f]+|[0-9]+", label)
            for label in labels):
        return None
    # A name with underscores or other inventions is not a
    # host a person meant. International names are welcome:
    # letters and digits of any alphabet, hyphen inside.
    if any(
            not label or label.startswith("-")
            or label.endswith("-")
            or not all(char.isalnum() or char == "-"
                       for char in label)
            for label in labels):
        return None
    return address


def _link_html(address: str, inner: str, css: str = "") -> str:
    style = f' class="{css}"' if css else ""
    if address.startswith("#"):
        return f'<a{style} href="{_esc(address)}">{inner}</a>'
    return (f'<a{style} href="{_esc(address)}" target="_blank" '
            f'rel="noopener noreferrer">{inner}</a>')


# -- inline ----------------------------------------------------------


def _balanced(text: str, start: int, opener: str, closer: str,
              limit: int) -> int:
    """Index of the closer balancing ``text[start]``, or -1.

    Bounded lookahead: a bracket that does not close within
    ``limit`` characters is a word, not a search through the rest
    of the book. The bound alone is not enough -- a megabyte of
    open brackets would each scan their whole window -- so a
    closer must first exist in the window at all (one C-speed
    search), and nesting past four brackets is words too, which
    is where every overlapping-bracket attack dies in a few
    characters instead of rescanning.
    """
    end = min(len(text), start + limit)
    if text.find(closer, start + 1, end) < 0:
        return -1
    depth = 0
    index = start
    while index < end:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == opener:
            depth += 1
            if depth > 4:
                return -1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def _address_from(raw: str) -> str:
    """The address inside ``(...)``: ``<...>`` or the first word,
    with an optional quoted title dropped -- titles are an
    attribute the source does not get to name."""
    raw = raw.strip()
    if raw.startswith("<"):
        end = raw.find(">")
        return html.unescape(raw[1:end]) if end > 0 else ""
    parts = raw.split()
    # Entities decoded before judging, never after: &amp; in a
    # query means &, and an encoded scheme is judged as itself.
    return html.unescape(parts[0]) if parts else ""


def _footnote_ref(label: str, ctx: _Context) -> str:
    number = ctx.footnote_numbers.get(label)
    if number is None:
        ctx.footnote_order.append(label)
        number = len(ctx.footnote_order)
        ctx.footnote_numbers[label] = number
    seen = ctx.footnote_refs.get(label, 0) + 1
    ctx.footnote_refs[label] = seen
    anchor = (f"md-note-ref-{number}" if seen == 1
              else f"md-note-ref-{number}-{seen}")
    return (f'<sup class="md-note-ref"><a id="{anchor}" '
            f'href="#md-note-{number}">{number}</a></sup>')


def _bracket(text: str, start: int, ctx: _Context, depth: int,
             image: bool, in_link: bool = False
             ) -> tuple[str, int] | None:
    """One ``[...]`` construct at ``start`` (the bracket itself),
    as ``(html, next_index)``, or ``None`` when it is only words."""
    close = _balanced(text, start, "[", "]", _MAX_LINK_TEXT + 2)
    if close < 0:
        return None
    label = text[start + 1:close]
    after = close + 1
    if not image and label.startswith("^") \
            and 1 < len(label) <= _MAX_LABEL + 1:
        key = label[1:].strip().casefold()
        if key in ctx.footnotes and not in_link:
            return _footnote_ref(key, ctx), after
        return None
    address = None
    end = after
    if after < len(text) and text[after] == "(":
        shut = _balanced(text, after, "(", ")", _MAX_URL + 512)
        if shut < 0:
            return None
        address = _safe_address(_address_from(text[after + 1:shut]))
        end = shut + 1
        if address is None:
            # A link shape with an address this reader will not
            # carry reads as the words the author wrote, whole --
            # visible, inert, never silently rewritten.
            whole = text[start - 1 if image else start:end]
            return _esc(whole), end
    elif after < len(text) and text[after] == "[":
        shut = _balanced(text, after, "[", "]", _MAX_LABEL + 2)
        if shut < 0:
            return None
        name = text[after + 1:shut].strip() or label
        address = ctx.links.get(" ".join(name.split()).casefold())
        if address is None:
            return None
        end = shut + 1
    else:
        address = ctx.links.get(" ".join(label.split()).casefold())
        if address is None or not label.strip():
            return None
    if image:
        alt = (_inline(label, ctx, depth + 1, in_link=True)
               if label.strip() else "")
        words = _esc(ctx.image_label)
        inner = f"{words}: {alt}" if alt else words
        # An image inside a link -- the commonest shape of all --
        # keeps the outer link; a link never nests in a link.
        return (inner, end) if in_link else (
            _link_html(address, inner, "md-image"), end)
    inner = (_inline(label, ctx, depth + 1, in_link=True)
             if label else _esc(address))
    return (inner, end) if in_link else (_link_html(address, inner), end)


def _emphasis(text: str, start: int, ctx: _Context,
              depth: int, in_link: bool = False
              ) -> tuple[str, int] | None:
    char = text[start]
    run = 1
    while start + run < len(text) and text[start + run] == char \
            and run < 3:
        run += 1
    if char == "~" and run < 2:
        return None
    if char == "_":
        before = text[start - 1] if start else " "
        following = text[start + run] if start + run < len(text) else " "
        if before.isalnum() and following.isalnum():
            return None  # snake_case is a word, not emphasis
    widths = (3, 2, 1) if char in "*_" else (2,)
    for width in widths:
        if width > run:
            continue
        opening = start + width
        if opening >= len(text) or text[opening].isspace() \
                or text[opening] == _BREAK:
            continue  # emphasis hugs its words on both sides
        # A handful of candidates, judged by their border
        # characters alone: trying every marker in the window,
        # or slicing content per candidate, is quadratic in a
        # few kilobytes of markers that never close. Emphasis
        # carrying more rejected markers than this inside it is
        # not a thing writers make.
        close = -1
        search = opening + 1
        limit = min(len(text), opening + _MAX_SPAN + width)
        for _ in range(12):
            found = text.find(char * width, search, limit)
            if found < 0:
                break
            if not text[found - 1].isspace() and not (
                    width == 1 and char in "*_"
                    and (text[found - 1] == char
                         or text[found + 1:found + 2] == char)):
                close = found
                break
            search = found + width
        if close < 0:
            continue
        inner = _inline(text[opening:close], ctx, depth + 1, in_link)
        if char == "~":
            return f"<del>{inner}</del>", close + width
        if width == 3:
            return f"<strong><em>{inner}</em></strong>", close + width
        if width == 2:
            return f"<strong>{inner}</strong>", close + width
        return f"<em>{inner}</em>", close + width
    return None

def _inline(text: str, ctx: _Context, depth: int = 0,
            in_link: bool = False) -> str:
    if depth > _MAX_DEPTH:
        return _esc(text).replace(_BREAK, "<br>")
    pieces = []
    index = 0
    while index < len(text):
        match = _SPECIAL.search(text, index)
        if match is None:
            pieces.append(_esc(text[index:]))
            break
        if match.start() > index:
            pieces.append(_esc(text[index:match.start()]))
            index = match.start()
        char = text[index]
        if char == _BREAK:
            pieces.append("<br>")
            index += 1
        elif char == "\\" and index + 1 < len(text) \
                and text[index + 1] in _PUNCT:
            pieces.append(_esc(text[index + 1]))
            index += 2
        elif char == "`":
            run = 1
            while index + run < len(text) \
                    and text[index + run] == "`" and run < 4:
                run += 1
            close = text.find("`" * run, index + run,
                              index + run + _MAX_SPAN + run)
            if close < 0 or close == index + run:
                pieces.append("`" * run)
                index += run
            else:
                code = text[index + run:close].replace(_BREAK, " ")
                if len(code) > 2 and code.startswith(" ") \
                        and code.endswith(" ") and code.strip():
                    code = code[1:-1]
                pieces.append(f"<code>{_esc(code)}</code>")
                index = close + run
        elif char == "!" and text[index + 1:index + 2] == "[":
            made = _bracket(text, index + 1, ctx, depth, image=True,
                            in_link=in_link)
            if made is None:
                pieces.append("!")
                index += 1
            else:
                pieces.append(made[0])
                index = made[1]
        elif char == "[":
            made = _bracket(text, index, ctx, depth, image=False,
                            in_link=in_link)
            if made is None:
                pieces.append("[")
                index += 1
            else:
                pieces.append(made[0])
                index = made[1]
        elif char == "<":
            auto = None if in_link else _AUTOLINK.match(text, index)
            address = _safe_address(auto.group(1)) if auto else None
            if auto and address:
                pieces.append(_link_html(address, _esc(address)))
                index = auto.end()
            else:
                pieces.append("&lt;")
                index += 1
        elif char in "*_~":
            made = _emphasis(text, index, ctx, depth, in_link)
            if made is None:
                pieces.append(_esc(char))
                index += 1
            else:
                pieces.append(made[0])
                index = made[1]
        elif char == "&":
            entity = _ENTITY.match(text, index)
            if entity:
                # Decoded, then escaped again like every other
                # word: &amp; reads as &, &lt;script&gt; can
                # never become a tag.
                decoded = _CONTROLS.sub("", html.unescape(entity.group()))
                pieces.append(_esc(decoded))
                index = entity.end()
            else:
                pieces.append("&amp;")
                index += 1
        elif char in "hH":
            bare = None if in_link else _BARE_URL.match(text, index)
            before = text[index - 1] if index else " "
            if bare is None or before.isalnum() or before in "/@":
                pieces.append(_esc(char))
                index += 1
                continue
            raw = bare.group()
            while raw and raw[-1] in ".,;:!?":
                raw = raw[:-1]
            excess = {")": raw.count(")") - raw.count("("),
                      "]": raw.count("]") - raw.count("[")}
            while raw and excess.get(raw[-1], 0) > 0:
                excess[raw[-1]] -= 1
                raw = raw[:-1]
            address = _safe_address(raw)
            if address:
                pieces.append(_link_html(address, _esc(raw)))
                index += len(raw)
            else:
                pieces.append(_esc(char))
                index += 1
        else:
            pieces.append(_esc(char))
            index += 1
    return "".join(pieces)


# -- blocks ----------------------------------------------------------


def _slug(words: str, ctx: _Context) -> str:
    plain = "".join(
        char for char in unicodedata.normalize("NFKD", words)
        if not unicodedata.combining(char)).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:80].strip("-")
    slug = slug or "section"
    if slug.startswith("note-"):
        slug = "section-" + slug  # footnotes own that space
    seen = ctx.slugs.get(slug, 0) + 1
    ctx.slugs[slug] = seen
    return f"md-{slug}" if seen == 1 else f"md-{slug}-{seen}"


def _heading(level: int, words: str, ctx: _Context) -> str:
    # The page's one <h1> is the work's title; the work's own
    # headings start under it.
    tag = f"h{min(level + 1, 6)}"
    words = re.sub(r"[ \t]+#+[ \t]*$", "", words.strip())
    return (f'<{tag} id="{_slug(words, ctx)}">'
            f"{_inline(words, ctx)}</{tag}>")


def _joined(lines: list[str]) -> str:
    """Paragraph lines as one inline run: a soft wrap is a space
    (a hard-wrapped file must not read ragged), two trailing
    spaces or a trailing backslash is the author's own break."""
    pieces = []
    for number, line in enumerate(lines):
        hard = line.endswith("  ") or line.rstrip().endswith("\\")
        words = line.strip()
        if hard and words.endswith("\\"):
            words = words[:-1].rstrip()
        pieces.append(words)
        if number < len(lines) - 1:
            pieces.append(_BREAK if hard else " ")
    return "".join(pieces)


def _cells(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells, current, index = [], [], 0
    while index < len(line):
        if line[index] == "\\" and line[index + 1:index + 2] == "|":
            current.append("|")
            index += 2
        elif line[index] == "|":
            cells.append("".join(current).strip())
            current = []
            index += 1
        else:
            current.append(line[index])
            index += 1
    cells.append("".join(current).strip())
    return cells


def _table(lines: list[str], start: int,
           ctx: _Context) -> tuple[str, int] | None:
    if start + 1 >= len(lines) or "|" not in lines[start]:
        return None
    header = _cells(lines[start])
    rules = _cells(lines[start + 1])
    if not header or len(header) > _MAX_COLUMNS \
            or len(rules) != len(header) \
            or not all(_DELIMITER.match(rule) for rule in rules):
        return None
    aligns = []
    for rule in rules:
        if rule.startswith(":") and rule.endswith(":"):
            aligns.append("center")
        elif rule.endswith(":"):
            aligns.append("right")
        else:
            aligns.append("")

    def cell(tag: str, words: str, align: str) -> str:
        style = f' style="text-align:{align}"' if align else ""
        return f"<{tag}{style}>{_inline(words, ctx)}</{tag}>"

    pieces = ['<div class="tablewrap"><table><thead><tr>']
    pieces.extend(cell("th", words, aligns[n])
                  for n, words in enumerate(header))
    pieces.append("</tr></thead>")
    index = start + 2
    rows = []
    while index < len(lines) and lines[index].strip() \
            and "|" in lines[index]:
        values = _cells(lines[index])[:len(header)]
        values += [""] * (len(header) - len(values))
        rows.append("<tr>" + "".join(
            cell("td", words, aligns[n])
            for n, words in enumerate(values)) + "</tr>")
        index += 1
    if rows:
        pieces.append("<tbody>" + "".join(rows) + "</tbody>")
    pieces.append("</table></div>")
    return "".join(pieces), index


def _item(line: str):
    match = _ITEM.match(line)
    if match is None or _RULE.match(line):
        return None
    indent = _indent_of(match.group(1))
    if indent > 24:
        return None
    marker = match.group(2)
    ordered = marker[0].isdigit()
    return {
        "indent": indent, "ordered": ordered,
        "start": int(marker[:-1]) if ordered else 1,
        "content": indent + len(marker) + 1,
        "text": match.group(3) or "",
    }


def _list(lines: list[str], start: int, ctx: _Context,
          depth: int) -> tuple[str, int]:
    first = _item(lines[start])
    base, ordered = first["indent"], first["ordered"]
    items = []
    index = start
    while index < len(lines):
        entry = _item(lines[index]) if lines[index].strip() else None
        if entry is None or entry["ordered"] != ordered \
                or not base <= entry["indent"] <= base + 1:
            break
        content = [entry["text"]]
        index += 1
        while index < len(lines):
            line = lines[index]
            if not line.strip():
                following = index + 1
                while following < len(lines) \
                        and not lines[following].strip():
                    following += 1
                if following >= len(lines):
                    index = following
                    break
                nxt = _item(lines[following])
                if nxt is not None and nxt["indent"] <= base + 1:
                    index = following
                    break
                if nxt is None and _indent_of(lines[following]) \
                        < entry["content"]:
                    index = following
                    break
                content.append("")
                # One blank, however many stood there: rescanning
                # the run per blank line was quadratic.
                index = following
                continue
            nxt = _item(line)
            if nxt is not None and nxt["indent"] <= base + 1:
                break
            if _indent_of(line) >= entry["content"] or nxt is not None:
                content.append(_dedent(line, entry["content"]))
                index += 1
                continue
            if _ATX.match(line) or _FENCE.match(line) \
                    or _RULE.match(line) or _QUOTE.match(line):
                break
            content.append(line.strip())  # a lazy wrap of the item
            index += 1
        items.append(content)
    rendered = []
    for content in items:
        task = _TASK.match(content[0]) if content else None
        box = ""
        if task:
            done = task.group(1).lower() == "x"
            box = ('<span class="md-task" aria-hidden="true">'
                   + ("☑" if done else "☐") + "</span> ")
            content = [task.group(2)] + content[1:]
        body = _blocks(content, ctx, depth + 1)
        if box and body.startswith("<p>"):
            body = "<p>" + box + body[3:]
        elif box:
            body = box + body
        rendered.append(f"<li>{body}</li>")
    if ordered:
        opening = (f'<ol start="{first["start"]}">'
                   if first["start"] != 1 else "<ol>")
        return opening + "".join(rendered) + "</ol>", index
    return "<ul>" + "".join(rendered) + "</ul>", index


def _starts_block(lines: list[str], index: int) -> bool:
    line = lines[index]
    if _FENCE.match(line) or _ATX.match(line) or _RULE.match(line) \
            or _QUOTE.match(line) or _table_shape(lines, index):
        return True
    entry = _item(line)
    # Only "1." interrupts a paragraph: a hard-wrapped "art.\n30.
    # da Lei" is one sentence, not item thirty.
    return entry is not None and (
        not entry["ordered"] or entry["start"] == 1)


def _table_shape(lines: list[str], index: int) -> bool:
    if index + 1 >= len(lines) or "|" not in lines[index]:
        return False
    header, rules = _cells(lines[index]), _cells(lines[index + 1])
    return (0 < len(header) <= _MAX_COLUMNS
            and len(rules) == len(header)
            and all(_DELIMITER.match(rule) for rule in rules))


def _blocks(lines: list[str], ctx: _Context, depth: int = 0) -> str:
    if depth > _MAX_DEPTH:
        words = "\n".join(line for line in lines if line.strip())
        return f"<p>{_esc(words)}</p>" if words else ""
    pieces = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        fence = _FENCE.match(line)
        if fence:
            marker = fence.group(1)
            index += 1
            code = []
            while index < len(lines):
                closing = _FENCE.match(lines[index])
                if closing and closing.group(1)[0] == marker[0] \
                        and len(closing.group(1)) >= len(marker) \
                        and not closing.group(2):
                    index += 1
                    break
                code.append(lines[index])
                index += 1
            pieces.append('<pre class="md-code"><code>'
                          + _esc("\n".join(code)) + "</code></pre>")
            continue
        heading = _ATX.match(line)
        if heading and (heading.group(2) is not None
                        or line.strip().strip("#") == ""):
            pieces.append(_heading(len(heading.group(1)),
                                   heading.group(2) or "", ctx))
            index += 1
            continue
        if _RULE.match(line):
            pieces.append("<hr>")
            index += 1
            continue
        if _QUOTE.match(line):
            quoted = []
            while index < len(lines):
                match = _QUOTE.match(lines[index])
                if match is not None:
                    quoted.append(match.group(1))
                    index += 1
                    continue
                if quoted and quoted[-1].strip() \
                        and lines[index].strip() \
                        and not _starts_block(lines, index):
                    # The lazy wrap every writer makes: a quoted
                    # paragraph continuing without its marker.
                    quoted.append(lines[index])
                    index += 1
                    continue
                break
            pieces.append("<blockquote>"
                          + _blocks(quoted, ctx, depth + 1)
                          + "</blockquote>")
            continue
        made = _table(lines, index, ctx)
        if made is not None:
            pieces.append(made[0])
            index = made[1]
            continue
        if _item(line) is not None:
            made_list, index = _list(lines, index, ctx, depth)
            pieces.append(made_list)
            continue
        # No indented code blocks: four spaces at a paragraph's
        # head is how a Brazilian article indents its first line,
        # and fenced code says what it is.
        paragraph = [line]
        index += 1
        setext = None
        while index < len(lines) and lines[index].strip():
            match = _SETEXT.match(lines[index])
            if match and _indent_of(lines[index]) < 4 \
                    and len(paragraph) <= 2 \
                    and sum(len(part) for part in paragraph) <= 300:
                setext = 1 if match.group(1).startswith("=") else 2
                index += 1
                break
            if _starts_block(lines, index):
                break
            paragraph.append(lines[index])
            index += 1
        if setext:
            pieces.append(_heading(setext, _joined(paragraph), ctx))
        else:
            pieces.append(f"<p>{_inline(_joined(paragraph), ctx)}</p>")
    return "".join(pieces)


def _definitions(lines: list[str], ctx: _Context) -> list[str]:
    """Link and footnote definitions lifted out, the rest kept.

    A definition inside a fenced code block is code, not a
    definition. A footnote's indented continuation lines belong
    to the note. An address this reader will not carry defines
    nothing, so its references stay plain words.
    """
    kept = []
    index = 0
    fence = ""
    while index < len(lines):
        line = lines[index]
        match_fence = _FENCE.match(line)
        if match_fence:
            if not fence:
                fence = match_fence.group(1)
            elif match_fence.group(1)[0] == fence[0] \
                    and len(match_fence.group(1)) >= len(fence) \
                    and not match_fence.group(2):
                fence = ""
            kept.append(line)
            index += 1
            continue
        match = None if fence else _DEFINITION.match(line)
        if match is None:
            kept.append(line)
            index += 1
            continue
        label, rest = match.group(1).strip(), match.group(2)
        index += 1
        if label.startswith("^") and len(label) > 1:
            note = [rest]
            while index < len(lines) and (
                    _indent_of(lines[index]) >= 4
                    or (not lines[index].strip()
                        and index + 1 < len(lines)
                        and _indent_of(lines[index + 1]) >= 4)):
                note.append(_dedent(lines[index], 4)
                            if lines[index].strip() else "")
                index += 1
            if len(ctx.footnotes) < _MAX_DEFINITIONS:
                ctx.footnotes.setdefault(
                    label[1:].strip().casefold(), note)
        elif len(ctx.links) >= _MAX_DEFINITIONS:
            pass  # past the cap a definition defines nothing
        else:
            address = _safe_address(_address_from(rest))
            if address and len(ctx.links) < _MAX_DEFINITIONS:
                ctx.links.setdefault(
                    " ".join(label.split()).casefold(), address)
            elif not address:
                kept.append(line)
    return kept


def render_markdown(text: str, *, image_label: str = "Image (not loaded)",
                    notes_label: str = "Notes") -> str:
    """One Markdown work as generated, escaped HTML (see module).

    Never raises on the work's words: a malformed construct reads
    as itself. The caller owns the size bound.
    """
    ctx = _Context(image_label=image_label, notes_label=notes_label)
    text = _CONTROLS.sub("", text.replace("\r\n", "\n")
                         .replace("\r", "\n"))
    # A non-breaking space after "#", "-", or ">" (a word
    # processor's export) is still the marker's space.
    lines = _definitions(
        [line[:8].replace("\xa0", " ") + line[8:]
         for line in text.split("\n")], ctx)
    body = _blocks(lines, ctx)
    # A note defined but never referenced -- one typo in the
    # reference -- still reads at the end instead of vanishing.
    for label in ctx.footnotes:
        if label not in ctx.footnote_numbers:
            ctx.footnote_order.append(label)
            ctx.footnote_numbers[label] = len(ctx.footnote_order)
    if ctx.footnote_order:
        notes = []
        # A note may itself reference a note; those join the end
        # of the same list, in the order they were first met.
        number = 0
        while number < len(ctx.footnote_order):
            label = ctx.footnote_order[number]
            number += 1
            rendered = _blocks(ctx.footnotes.get(label, []), ctx, 1)
            back = (f' <a class="md-note-back" '
                    f'href="#md-note-ref-{number}" '
                    f'aria-label="{_esc(notes_label)} {number}">↩</a>'
                    if ctx.footnote_refs.get(label) else "")
            if rendered.endswith("</p>"):
                rendered = rendered[:-4] + back + "</p>"
            else:
                rendered += back
            notes.append(f'<li id="md-note-{number}">{rendered}</li>')
        body += ('<section class="md-footnotes"><hr>'
                 f"<h2>{_esc(notes_label)}</h2><ol>"
                 + "".join(notes) + "</ol></section>")
    return body
