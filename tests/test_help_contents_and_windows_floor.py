"""The manual can be consulted, and the site names its Windows.

Hidden clients on the published help measured a manual of well
over two thousand words whose section headings carried no ``id``
at all: the only fragment link on the page was the skip link, so
the manual could be scrolled but never consulted. The contents
below is judged by an independent oracle -- the page parsed as a
document, its headings, ids, and links collected from the parse,
no list of sections copied by hand into this file -- so a section
added, renamed, or reordered is covered the day it lands, and a
contents that drifts from the page fails.

The download section, meanwhile, asked only for "a 64-bit
Windows", which a 64-bit Windows 7 satisfies in words while the
bundled interpreter cannot run there. The floor now stated is the
one the repository itself proves, and the guard below ties the
sentence to those facts: the installer script targets amd64 and
names Windows 10/11 x64 as what it is made for, and the pinned
bundled Python is the official 3.12 amd64 embeddable (whose own
documentation supports Windows 8.1 and newer, so the site
promises less than the interpreter allows, never more; the
window is drawn by the browser current Windows ships with, and
no older Windows was ever the target). Nothing here claims a
real Windows was tested -- the author's Windows 11 retest is
still the final proof -- only what the installer is made for
and what is not promised. Bumping the bundled Python or the
installer target must re-derive the sentence, so the guard
fails loudly then.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

from cypherlibrary import Identity, Node
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import Reader
from cypherlibrary.winpackage import (EMBED_PYTHON_FILENAME,
                                      EMBED_PYTHON_VERSION)

ROOT = Path(__file__).resolve().parent.parent


class Page(HTMLParser):
    """Headings, ids, and links, in document order, from the parse."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.events = []       # (kind, detail) in document order
        self.headings = []     # (level, id, tabindex, text)
        self.ids = []
        self.links = []        # (href, tabindex, text, in_contents)
        self.contents_labels = []
        self.scripts = 0
        self._open = None      # [tag, attrs, text parts, in_contents]
        self._contents_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "script":
            self.scripts += 1
        if tag == "nav" and "help-contents" in (
                attrs.get("class") or "").split():
            self._contents_depth += 1
            self.contents_labels.append(attrs.get("aria-label"))
            self.events.append(("contents", attrs.get("aria-label")))
        if re.fullmatch(r"h[1-6]", tag) or tag == "a":
            self._open = [tag, attrs, [], bool(self._contents_depth)]

    def handle_data(self, data):
        if self._open is not None:
            self._open[2].append(data)

    def handle_endtag(self, tag):
        if tag == "nav" and self._contents_depth:
            self._contents_depth -= 1
        if self._open is None or self._open[0] != tag:
            return
        _, attrs, parts, in_contents = self._open
        self._open = None
        text = " ".join("".join(parts).split())
        if tag == "a":
            self.links.append((attrs.get("href"),
                               attrs.get("tabindex"), text,
                               in_contents))
        else:
            heading = (int(tag[1]), attrs.get("id"),
                       attrs.get("tabindex"), text)
            self.headings.append(heading)
            self.events.append(("heading", heading))


def parsed(language, node=None):
    settings = DisplaySettings()
    settings.language = language
    page = Page()
    page.feed(Reader(node or Node(name="empty"),
                     display=settings).help_page().decode())
    page.close()
    return page


def stocked_node():
    node = Node(name="kept")
    node.add_work(b"A kept work, so the shelf is not empty.\n" * 10,
                  Identity.generate(), title="Kept Work",
                  format="txt", license="Public domain")
    return node


def check_contents(page, label):
    sections = [h for h in page.headings if h[0] == 2]
    assert len(sections) >= 10, sections
    # One contents, named in the page's language, after the H1
    # and before the first section it reaches.
    assert page.contents_labels == [label]
    kinds = [kind for kind, _ in page.events]
    levels = [detail[0] for kind, detail in page.events
              if kind == "heading"]
    assert kinds.index("contents") == 1, page.events[:3]
    assert levels[0] == 1 and levels.count(1) == 1
    # Heading hierarchy stays consecutive: the contents adds no
    # heading of its own and no level is ever skipped.
    for before, after in zip(levels, levels[1:]):
        assert after <= before + 1, levels
    # Every section is in the contents, in the page's own order
    # and words, and the contents holds nothing else.
    contents = [(href, text) for href, _tab, text, inside
                in page.links if inside]
    assert contents == [(f"#{anchor}", text)
                        for _level, anchor, _tab, text in sections]
    # Every fragment link anywhere on the page has its target,
    # and no id is claimed twice.
    assert len(page.ids) == len(set(page.ids)), page.ids
    for href, _tab, _text, _inside in page.links:
        if href and href.startswith("#"):
            assert href[1:] in page.ids, href
    # Anchors are stable, plain, and land a keyboard on the
    # heading; the links themselves stay in the tab order.
    for _level, anchor, tabindex, _text in sections:
        assert re.fullmatch(r"[a-z][a-z0-9-]*", anchor or ""), anchor
        assert tabindex == "-1", anchor
    for href, tabindex, _text, inside in page.links:
        if inside:
            assert tabindex is None, href
    # No script is required, or present: fragment links alone.
    assert page.scripts == 0
    return [anchor for _level, anchor, _tab, _text in sections]


def test_every_help_section_is_reached_from_the_contents():
    portuguese = check_contents(parsed("pt-BR"), "Sumário")
    english = check_contents(parsed("en"), "Contents")
    # The same anchors in both languages, so a saved link to a
    # section survives switching the reader's language.
    assert portuguese == english
    # A shelf that already keeps works renders the other opening
    # of the guide inside the manual; the sections do not move.
    assert check_contents(parsed("pt-BR", stocked_node()),
                          "Sumário") == portuguese


def test_the_site_states_the_windows_floor_the_repo_proves():
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    section = html.split('<section id="baixar">', 1)[1]
    before = section[:section.index("Baixar o LIV para Windows")]
    plain = " ".join(re.sub(r"<[^>]+>", " ", before).split())
    # Said before the button, in plain Portuguese: what it is
    # made for, and what is not promised.
    assert "Windows 10 ou 11, de 64 bits" in plain
    assert "é para eles que o instalador é feito" in plain
    assert ("Windows mais antigo (7, 8 ou 8.1) não é prometido"
            in plain)
    assert "Windows de 32 bits não roda" in plain
    # Never the wider claim the interpreter alone might allow,
    # and never a test that did not happen.
    for unproven in ("Windows 8.1 ou mais novo", "qualquer Windows",
                     "testado no Windows", "funciona no Windows 7"):
        assert unproven not in html, unproven
    # The facts the sentence rests on, in the repository itself.
    # If either changes, re-derive the floor before this passes
    # again: a newer bundled Python supports fewer Windows, and
    # a different installer target is a different promise.
    installer = (ROOT / "packaging" / "windows"
                 / "cypherlibrary.nsi").read_text(encoding="utf-8")
    assert "Target amd64-unicode" in installer
    assert "10/11 x64" in installer
    assert EMBED_PYTHON_VERSION.startswith("3.12."), (
        EMBED_PYTHON_VERSION,
        "bundled Python changed: re-derive the Windows floor "
        "stated on the site")
    assert EMBED_PYTHON_FILENAME.endswith("-embed-amd64.zip")
