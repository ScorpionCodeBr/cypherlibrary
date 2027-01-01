"""Hidden-client fixes for 0.42.43 (found on the exact 0.42.41).

The hurried client's F1 (MÉDIA): Ctrl-C during the first
full-text search kept the extracted text of the books already
read (13 of 49), yet the resumed search saved only ~8% of the
cold time -- its "searching" phase swept all 49 books from
zero. Reproduced before the fix: the word index a warm search
answers from was built only in that second phase, so a search
interrupted while reading left every finished book half-ready
and the resume paid the whole build again for all of them.

Regression: a freshly extracted work's word index is built
while its verified segments are in hand and persisted with
its text, so an interrupted search leaves each finished book
fully ready and the resumed search's second phase is the warm
one. Search results are unchanged: the index is built from the
same segments by the same builder, only earlier.
"""

from cypherlibrary import Identity, Node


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


def test_word_index_persisted_with_the_extraction(tmp_path):
    node, ids = _shelf(tmp_path)
    report = node.search_full_text("amor")
    assert report.total_hits == len(ids)
    for work_id in ids:
        assert node.fulltext_index.has_word_index(work_id, "txt")


def test_interrupted_reading_leaves_finished_books_fully_ready(tmp_path):
    node, ids = _shelf(tmp_path)
    seen = []

    def stop_mid_reading(phase, done, total, _current):
        if phase == "reading" and done == 3:
            raise KeyboardInterrupt
        seen.append((phase, done))

    try:
        node.search_full_text("amor", progress=stop_mid_reading)
    except KeyboardInterrupt:
        pass
    node.fulltext_index.save_if_dirty()

    resumed = Node(name="Prateleira", path=tmp_path / "shelf")
    ready = [wid for wid in ids
             if resumed.fulltext_index.has_word_index(wid, "txt")]
    assert len(ready) == 3
    report = resumed.search_full_text("amor")
    assert report.total_hits == len(ids)
    assert report.scanned == len(ids)
