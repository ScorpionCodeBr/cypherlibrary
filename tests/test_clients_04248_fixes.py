"""Hidden-client fixes for 0.42.48 -- the search speaks while it works.

On 0.42.47 the hidden clients measured, on the exact published
artifact: (ALTA, hurried) a cold full-text search of ~23 s whose
visible count froze at "0 de 49" for ~2 s and lagged the count
already saved (visible 4 while 6 were saved; 30 while 33);
(MEDIA, technical) progress intervals of 1.19-1.91 s with jumps
0 -> 6 -> 9 and no heartbeat inside one book, although 0.42.47
had promised a sign of life at least once a second.

Two causes, two fixes:

* the node only called progress *before* each work, and the CLI
  printed at most once a second (or every tenth work), so whole
  completions never reached the screen. The node now calls again
  the moment a work is finished -- in the reading phase that is
  after its index is saved, so the visible count is the saved
  count -- and the CLI prints every change of count;
* a single slow book produced no call at all while it was being
  read. The node now repeats the call every half second from a
  heartbeat thread while one work is in progress; the CLI turns
  a repeated count, once a second, into an "ainda nesta obra"
  line instead of silence.
"""

import time

import cypherlibrary.node as node_module
from cypherlibrary import Identity, Node
from cypherlibrary.cli import main as cli_main


def _shelf(tmp_path, count=6):
    node = Node(name="Prateleira", path=tmp_path / "shelf")
    curator = Identity.generate()
    ids = []
    for i in range(count):
        record = node.add_work(
            ("amor e liberdade no livro numero %d. " % i * 40).encode(),
            curator, title="Livro %02d" % i, author="Teste",
            language="pt", license="Public domain", format="txt")
        ids.append(record.work_id)
    return node, ids


def test_visible_count_is_the_saved_count_when_each_book_lands(tmp_path):
    node, ids = _shelf(tmp_path)
    seen = []

    def progress(phase, done, total, _current):
        if phase == "reading":
            saved = sum(1 for wid in ids
                        if node.fulltext_index.get_report(wid, "txt")
                        is not None)
            seen.append((done, saved))

    report = node.search_full_text("amor", progress=progress)
    assert report.total_hits == len(ids)
    # The count never claims a book that is not saved yet...
    assert all(done <= saved + 1 for done, saved in seen)
    # ...and the moment the third book is saved, a call already
    # shows 3: under the old before-only calls the screen stayed
    # one book behind every save until the next book started.
    assert (3, 3) in seen
    assert seen[-1] == (len(ids), len(ids))


def test_finished_call_names_the_next_work_not_the_finished_one(tmp_path):
    # ``current`` means "the work now in hand" to every consumer
    # (the reader's status page prints "Agora: <current>"), so the
    # call that moves the count when a book lands must name the
    # next book -- naming the finished one would show it as still
    # being read over a count that already includes it (this is
    # what the sign-of-life status tests caught in the gate).
    node, ids = _shelf(tmp_path, count=3)
    seen = []

    def progress(phase, done, total, current):
        seen.append((phase, done, current))

    node.search_full_text("amor", progress=progress)
    reading = [(d, c) for p, d, c in seen if p == "reading"]
    assert (1, "Livro 01") in reading
    assert (2, "Livro 02") in reading
    assert reading[-1] == (3, "")
    searching = [(d, c) for p, d, c in seen if p == "searching"]
    assert (1, "Livro 01") in searching
    assert searching[-1] == (3, "")


def test_slow_book_gets_a_heartbeat_not_silence(tmp_path, monkeypatch):
    node, ids = _shelf(tmp_path, count=3)
    real_extract = node_module.extract_segments_report

    def slow_extract(fmt, data):
        time.sleep(1.3)
        return real_extract(fmt, data)

    monkeypatch.setattr(node_module, "extract_segments_report",
                        slow_extract)
    calls = []

    def progress(phase, done, total, _current):
        calls.append((time.monotonic(), phase, done))

    node.search_full_text("amor", progress=progress)
    reading = [c for c in calls if c[1] == "reading"]
    # During the first slow book (done == 0) the old code called
    # exactly once, at its start, then stayed silent for 1.3 s.
    at_zero = [c for c in reading if c[2] == 0]
    assert len(at_zero) >= 3
    gaps = [b[0] - a[0] for a, b in zip(reading, reading[1:])]
    assert max(gaps) < 1.0


def test_cli_prints_every_count_not_every_tenth(tmp_path, capsys):
    node, ids = _shelf(tmp_path, count=7)
    data = str(tmp_path / "shelf")
    assert cli_main(["--data", data, "search", "--full-text",
                     "amor"]) == 0
    err = capsys.readouterr().err
    for n in range(8):
        assert f"Lendo as obras: {n} de 7" in err
    assert "Procurando nas obras: 7 de 7" in err
