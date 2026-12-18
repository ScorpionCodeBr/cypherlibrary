"""A book opens fast the second time (0.4.4).

Opening rebuilt the whole showing -- stylesheet cascade per element,
emphasis, layout, images, links -- every time: on the bundled
classics roughly three to five seconds of CPU per opening, in
silence, and marking a chapter paid it again. The showing is now
kept beside the shelf, keyed by the content hash, language, record
context, and software version, each entry authenticated under a
local key that never travels with it. These tests pin the speed
contract without a wall clock (the extractor must not run again),
and the hostile cases: a planted, edited, corrupt, or other-version
cache is ignored, tampered bytes are refused before the cache is
consulted, a removed book leaves no shadow copy, and the budgets
bind.
"""

import json
import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import reader as reader_module
from cypherlibrary import rendercache
from cypherlibrary.reader import Reader
from cypherlibrary.rendercache import RenderCache, context_digest

from test_app_reading_027 import SOURCE_BOOK
from test_pdf_text import PAGE_ONE, PAGE_TWO, book as make_pdf_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def shelf(path=None):
    node = Node(path=path, name="fast-open-044")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Meu Livro",
        author="Ana Autora", format="epub",
        license="Public domain")
    return Reader(node), record


def _without_token(page: bytes) -> bytes:
    return re.sub(rb'name="token" value="[^"]+"',
                  b'name="token" value="T"', page)


def _boom(*args, **kwargs):
    raise AssertionError("the extractor ran again")


def test_second_opening_and_chapter_mark_skip_the_extractor(
        monkeypatch):
    reader, record = shelf()
    first = reader.read_page(record.work_id)
    assert b"Cap" in first
    monkeypatch.setattr(reader_module, "extract_epub_text", _boom)
    assert reader.read_page(record.work_id) == first
    # Marking where you stopped used to rebuild the whole book too.
    entry = reader.mark_chapter(record.work_id, "titulo-2")
    assert entry.place == "titulo-2" and entry.place_label
    page = reader.read_page(record.work_id).decode()
    assert '<span id="continuar"></span><h' in page


def test_showing_survives_a_restart(tmp_path, monkeypatch):
    reader, record = shelf(tmp_path / "shelf")
    first = _without_token(reader.read_page(record.work_id))
    assert (tmp_path / "shelf" / "render_cache.json").exists()
    again = Reader(Node(path=tmp_path / "shelf", name="fast-open-044"))
    monkeypatch.setattr(reader_module, "extract_epub_text", _boom)
    assert _without_token(again.read_page(record.work_id)) == first


def test_pdf_second_opening_skips_the_extractor(monkeypatch):
    node = Node(name="fast-open-pdf")
    record = node.add_work(
        make_pdf_book([PAGE_ONE, PAGE_TWO]), Identity.generate(),
        title="Documento", author="Ana", format="pdf",
        license="Public domain")
    reader = Reader(node)
    first = reader.read_page(record.work_id)
    assert "biblioteca" in first.decode()
    monkeypatch.setattr(reader_module, "extract_pdf_text", _boom)
    assert reader.read_page(record.work_id) == first


def test_edited_cache_never_puts_markup_on_the_page(tmp_path):
    reader, record = shelf(tmp_path / "shelf")
    reader.read_page(record.work_id)
    cache_file = tmp_path / "shelf" / "render_cache.json"
    data = json.loads(cache_file.read_text(encoding="utf-8"))
    data["entries"][0]["html"] = "<p>INJETADO</p><script>x()</script>"
    cache_file.write_text(json.dumps(data), encoding="utf-8")
    again = Reader(Node(path=tmp_path / "shelf", name="fast-open-044"))
    page = again.read_page(record.work_id).decode()
    assert "INJETADO" not in page and "Cap" in page


def test_planted_or_corrupt_cache_is_ignored(tmp_path):
    reader, record = shelf(tmp_path / "shelf")
    reader.read_page(record.work_id)
    cache_file = tmp_path / "shelf" / "render_cache.json"
    planted = cache_file.read_bytes()
    # A cache that arrives without this shelf's key proves nothing.
    (tmp_path / "shelf" / "render_cache.key").unlink()
    node = Node(path=tmp_path / "shelf", name="fast-open-044")
    assert len(node.render_cache) == 0
    assert Reader(node).read_page(record.work_id)
    cache_file.write_bytes(b"{not json" + planted[:50])
    node = Node(path=tmp_path / "shelf", name="fast-open-044")
    assert Reader(node).read_page(record.work_id)


def test_another_versions_showing_is_never_served(tmp_path):
    reader, record = shelf(tmp_path / "shelf")
    reader.read_page(record.work_id)
    cache = reader.node.render_cache
    cache_file = tmp_path / "shelf" / "render_cache.json"
    data = json.loads(cache_file.read_text(encoding="utf-8"))
    entry = data["entries"][0]
    entry["version"] = "0.0.1"
    # Even correctly authenticated: the renderer may have changed.
    entry["mac"] = rendercache._entry_mac(
        cache._key, entry["work_id"], entry["kind"], entry["lang"],
        entry["context"], "0.0.1", entry["html"],
        [tuple(item) for item in entry["entries"]], entry["total"])
    cache_file.write_text(json.dumps(data), encoding="utf-8")
    node = Node(path=tmp_path / "shelf", name="fast-open-044")
    assert len(node.render_cache) == 0


def test_tampered_bytes_are_refused_before_the_cache():
    reader, record = shelf()
    assert reader.read_page(record.work_id)
    chunk = next(iter(reader.node.chunks))
    reader.node.chunks[chunk] = b"tampered" + reader.node.chunks[chunk]
    # Refused before the cache, and named: damaged here, never
    # the kept showing and never a false 404.
    page = reader.read_page(record.work_id).decode()
    assert "danificada" in page or "damaged" in page
    assert "<article" not in page


def test_removed_book_leaves_no_shadow_copy(tmp_path):
    reader, record = shelf(tmp_path / "shelf")
    reader.read_page(record.work_id)
    assert len(reader.node.render_cache) == 1
    reader.node.unpin(record.work_id)
    assert len(reader.node.render_cache) == 0
    on_disk = json.loads(
        (tmp_path / "shelf" / "render_cache.json")
        .read_text(encoding="utf-8"))
    assert on_disk["entries"] == []
    assert reader.read_page(record.work_id) is None
    again = Node(path=tmp_path / "shelf", name="fast-open-044")
    assert len(again.render_cache) == 0


def test_budgets_bind_and_keys_separate(monkeypatch):
    monkeypatch.setattr(rendercache, "MAX_ENTRIES", 2)
    monkeypatch.setattr(rendercache, "MAX_ENTRY_CHARS", 10)
    cache = RenderCache()
    works = [f"cl1-{number:064x}" for number in (1, 2, 3)]
    for work in works:
        cache.put(work, "epub", "pt-BR", context_digest("T", "A"),
                  "<p>livro</p>"[:10], [], 5)
    assert len(cache) == 2
    assert cache.get(works[0], "epub", "pt-BR",
                     context_digest("T", "A")) is None
    # Language and record context are part of the showing.
    assert cache.get(works[2], "epub", "en",
                     context_digest("T", "A")) is None
    assert cache.get(works[2], "epub", "pt-BR",
                     context_digest("Outro", "A")) is None
    assert cache.get(works[2], "pdf", "pt-BR",
                     context_digest("T", "A")) is None
    # One showing past the per-entry cap is never kept.
    cache.put(works[0], "epub", "pt-BR", "", "x" * 11, [], 5)
    assert cache.get(works[0], "epub", "pt-BR", "") is None
    # Out-of-shape entries are not kept either.
    cache.put("not-a-work", "epub", "pt-BR", "", "<p>x</p>", [], 1)
    cache.put(works[0], "epub", "pt-BR", "", "<p>x</p>",
              [('"><script>', "h", 0)], 1)
    assert len(cache) == 2
