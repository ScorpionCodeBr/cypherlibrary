"""Hidden-client fixes for 0.42.42 (found on the exact 0.42.41).

The technical client's A1 (MÉDIA): a hostile PDF whose single
Flate content stream decompresses to ~193 MB never finished
"preparing" -- 222 polls of ``/read/<id>`` over 60 s, and 180 s
more in a second run, all showing the preparing page, while the
full-text search over the same file answered in 0.98 s.

Root cause, reproduced before the fix: extraction refuses the
stream at the reading cap and the book extracts to nothing, and
that verdict was never kept -- "errors and empty extractions are
never kept" -- so no showing ever reached the render cache.
Every ``/read/`` then started a fresh preparation job and
answered with the preparing page again: a client polling
``/read/`` (or any repeat opening) prepared for ever and never
saw the book. The browser following the refresh to the job's own
address did get the page, which is why the shelf looked merely
slow from that one path.

Regressions: the nothing-readable verdict of an opened PDF is
kept like any other showing (it is a pure function of the
verified bytes and the language), and a finished preparation
job's page is served as the book itself when the same ask comes
back, instead of a new job preparing the same book again.
"""

import time
import zlib

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader

from test_pdf_text import PAGE_ONE, book as make_pdf_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def bomb_pdf():
    """One page whose content stream inflates past the reading
    cap: extraction must refuse the stream and find nothing."""
    raw = (b"BT /F1 12 Tf 72 720 Td (palavrabomba) Tj ET\n"
           * 120_000)  # ~5.6 MB of operators, over the cap once
    # inflated in full by a reader without one; compressed here
    # so the file itself stays small, like the client's bomb.
    raw = raw * 3  # ~17 MB decompressed, past MAX_STREAM_BYTES
    compressed = zlib.compress(raw, 9)
    return make_pdf_book([(
        b"<< /Length %d /Filter /FlateDecode >>" % len(compressed),
        compressed)])


def _shelf(tmp_path, data, title="Bomba PDF"):
    node = Node(name="Prateleira", path=tmp_path / "shelf")
    record = node.add_work(
        data, Identity.generate(), title=title, author="Teste",
        language="pt", license="Public domain", format="pdf")
    return node, record.work_id


def test_bomb_pdf_opening_terminates_and_the_verdict_is_kept(tmp_path):
    node, work_id = _shelf(tmp_path, bomb_pdf())
    reader = Reader(node)
    # Poll /read/ itself, as the technical client did: at most a
    # few answers may be the preparing page before the book --
    # here the honest nothing-readable page -- is served.
    deadline = time.time() + 20
    page = None
    while time.time() < deadline:
        answer = reader.preparation_page(work_id)
        if answer is None:
            page = reader.read_page(work_id)
            if isinstance(page, bytes):
                page = page.decode("utf-8", "replace")
            break
        text = answer.decode("utf-8", "replace")
        if "está preparando" not in text:
            page = text
            break
        time.sleep(0.1)
    assert page is not None, "the opening never left the preparing page"
    assert "Nenhum texto nem imagem" in page
    # The verdict is kept: the next opening goes straight to the
    # book, with no preparation at all.
    assert node.render_cache.get(work_id, "pdf", reader.lang, "") \
        is not None
    assert Reader(node).preparation_page(work_id) is None


def test_finished_job_page_is_served_instead_of_preparing_again(
        tmp_path):
    node, work_id = _shelf(
        tmp_path, make_pdf_book([PAGE_ONE]), title="Livro Normal")
    reader = Reader(node)
    first = reader.preparation_page(work_id)
    assert first is not None
    assert "está preparando" in first.decode("utf-8", "replace")
    # Wait until the background job itself has finished (its
    # event is the job's own word, not a page's shape).
    deadline = time.time() + 20
    while time.time() < deadline:
        with reader._preparing_lock:
            jobs = list(reader._preparing_jobs.values())
        if jobs and all(job["event"].is_set() for job in jobs):
            break
        time.sleep(0.05)
    else:
        raise AssertionError("the preparation job never finished")
    # Even with the kept showing dropped (a showing that cannot
    # be kept at all behaves this way), the same ask is answered
    # with the finished job's page, never a new preparation.
    node.render_cache.discard(work_id)
    again = reader.preparation_page(work_id)
    assert again is not None
    assert "está preparando" not in again.decode("utf-8", "replace")
    assert "biblioteca" in again.decode("utf-8", "replace")
