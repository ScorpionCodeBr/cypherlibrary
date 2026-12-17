"""Recursive-improvement cycle (2026-12-17): "off is off", everywhere.

Hidden clients revisited the 0.2.1 disconnect fix and found the same
promise broken in the neighbours: the collection channel kept
downloading every new book after disconnect (and ignored the
reader's download limit), a sync_now queued behind the lock ran a
round after disconnect, and a planted non-ASCII full-text index mac
crashed node opening instead of loading empty. A hurried client
also typed "português" in the language filter and got a silent
empty shelf.
"""

import json
import threading

import pytest

from cypherlibrary import Identity, Node, SearchFilters
from cypherlibrary.channel import ChannelBook
from cypherlibrary.fulltext import INDEX_FILENAME
from cypherlibrary.network import (
    NetworkError, NetworkService, NetworkSettings)


def _book(title, size=100):
    return ChannelBook(
        title=title, author="Autora", year=1900, language="pt",
        format="epub", size=size, sha256="0" * 64, edition="",
        license="Public domain", provenance="test",
        file=f"{title}.epub")


def _service(tmp_path, **settings):
    node = Node("a", path=tmp_path / "a")
    service = NetworkService(
        node,
        settings=NetworkSettings(
            entry_points=[], try_port_mapping=False,
            sync_interval_seconds=3600, **settings),
        allow_port_mapping=False)
    service.settings.enabled = True
    service.running = True
    return service


def test_channel_stops_downloading_when_disconnected_mid_round(
        tmp_path, monkeypatch):
    import cypherlibrary.channel as channel
    service = _service(tmp_path, channel_auto=True)
    books = [_book("Um"), _book("Dois"), _book("Tres")]
    monkeypatch.setattr(channel, "check_channel", lambda: books)
    downloaded = []

    def fake_download(node, identity, book):
        downloaded.append(book.title)
        # The reader disconnects while the first book lands.
        service.running = False
        service._stop_event.set()
        return {"title": book.title, "work_id": "x",
                "size": book.size}

    monkeypatch.setattr(channel, "download_book", fake_download)
    service._channel_round()
    assert downloaded == ["Um"]


def test_channel_respects_the_download_limit(tmp_path, monkeypatch):
    import cypherlibrary.channel as channel
    service = _service(tmp_path, channel_auto=True,
                       download_cap_bytes=150, downloaded_bytes=100)
    books = [_book("Grande", size=100), _book("Pequeno", size=40)]
    monkeypatch.setattr(channel, "check_channel", lambda: books)
    downloaded = []
    monkeypatch.setattr(
        channel, "download_book",
        lambda node, identity, book: downloaded.append(book.title)
        or {"title": book.title, "work_id": "x", "size": book.size})
    service._channel_round()
    # 100 already downloaded of a 150 cap: the 100-byte book would
    # pass the limit and is skipped; the 40-byte one still fits.
    assert downloaded == ["Pequeno"]
    assert service.settings.downloaded_bytes == 140


def test_queued_sync_now_refuses_after_disconnect(tmp_path):
    service = _service(tmp_path)
    rounds = []
    service._sync_round = lambda explicit_first=False: rounds.append(1)
    outcome = {}

    def queued():
        try:
            service.sync_now()
            outcome["result"] = "ran"
        except NetworkError:
            outcome["result"] = "refused"

    service._sync_lock.acquire()
    thread = threading.Thread(target=queued)
    thread.start()
    # Disconnect while sync_now waits for the lock, then release it.
    service.running = False
    service.settings.enabled = False
    service._stop_event.set()
    service._sync_lock.release()
    thread.join(timeout=10)
    assert outcome["result"] == "refused"
    assert rounds == []


def test_non_ascii_index_mac_loads_empty_instead_of_crashing(tmp_path):
    node = Node(name="idx", path=tmp_path)
    node.add_work("O farol guarda a costa.".encode(),
                  Identity.generate(), title="Um",
                  author="Autora Exemplo", language="pt",
                  license="Public domain", format="txt")
    node.search_full_text("farol")
    index_file = tmp_path / INDEX_FILENAME
    saved = json.loads(index_file.read_text())
    saved["entries"][0]["mac"] = "não-ascii-çãõ"
    index_file.write_text(json.dumps(saved))
    reopened = Node(name="idx", path=tmp_path)  # must not raise
    assert len(reopened.fulltext_index) == 0
    assert reopened.search_full_text("farol").hits


def test_language_filter_accepts_the_name_people_type():
    node = Node("shelf")
    ana = Identity.generate()
    node.add_work(b"one", ana, title="Dom Casmurro",
                  author="Machado de Assis", language="pt",
                  format="epub")
    node.add_work(b"two", ana, title="Ocean Charts",
                  author="João Pereira", language="en", format="pdf")
    for typed in ("português", "portugues", "Portuguese", "pt-BR",
                  "PT"):
        found = [r.title for r in node.search(
            "", filters=SearchFilters(languages=(typed,)))]
        assert found == ["Dom Casmurro"], typed
    assert [r.title for r in node.search(
        "", filters=SearchFilters(languages=("inglês",)))] == [
            "Ocean Charts"]


def test_site_reading_pages_open_with_the_book_not_the_license():
    # Common hidden client: every classic opened with the English
    # Gutenberg header ("anyone anywhere in the United States...")
    # before the title page. Book first now; provenance/license
    # folded into "Fonte e direitos" at the end, one clean white
    # theme for every book.
    from pathlib import Path
    pages = sorted((Path(__file__).parent.parent
                    / "site" / "read").glob("*.html"))
    assert len(pages) >= 27
    for page in pages:
        text = page.read_text(encoding="utf-8")
        author_end = text.index("</p>", text.index('class="author"'))
        opening = text[author_end:author_end + 2000]
        assert "This eBook is for the use of anyone" not in opening, page
        assert "The Project Gutenberg eBook of" not in opening, page
        assert '<details class="fonte">' in text, page
        assert "Fonte e direitos" in text, page
        assert "background:#ffffff" in text, page
        assert "background:#081a12" not in text, page
