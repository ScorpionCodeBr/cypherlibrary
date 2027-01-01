"""Hidden-client fixes for 0.42.41 (found on the exact 0.42.40).

The hurried client measured the first full-text search from the
CLI at 13.2 s of total silence and, after Ctrl-C at 2 s, a rerun
that paid the whole cost again: extracted text was only persisted
at the very end of the search, and the CLI passed no progress
callback at all (the reader's waiting page already had one).

Regressions: the CLI narrates real progress on stderr while
stdout stays the answer; an interrupted search keeps the books
already read on disk, so the rerun resumes instead of restarting.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import cli


def _shelf(tmp_path, count=7):
    node = Node(name="Prateleira", path=tmp_path / "shelf")
    curator = Identity.generate()
    for i in range(count):
        node.add_work(
            f"Livro numero {i} fala de amor e de mar aberto.".encode(),
            curator, title=f"Livro {i}", author="Autora Exemplo",
            language="pt", license="Public domain", format="txt")
    return node


def test_index_is_saved_as_the_first_search_goes(tmp_path, monkeypatch):
    node = _shelf(tmp_path)
    saves = []
    real_save = node.fulltext_index.save_if_dirty

    def counting_save():
        saves.append(len(node.fulltext_index))
        return real_save()

    monkeypatch.setattr(node.fulltext_index, "save_if_dirty",
                        counting_save)
    report = node.search_full_text("amor")
    assert report.total_hits == 7
    # Seven fresh extractions: saves happen as the search goes,
    # never only at the end. Since 0.42.47 the first extraction
    # is saved as it lands (the every-fifth-only rule could lose
    # the first four books to a hard stop), so the first save
    # already holds one book.
    assert len(saves) >= 2
    assert saves[0] == 1


def test_interrupted_search_resumes_from_disk(tmp_path):
    node = _shelf(tmp_path)
    calls = []

    import cypherlibrary.node as nm
    real = nm.extract_segments_report

    def flaky(fmt, data):
        calls.append(1)
        if len(calls) == 6:
            raise KeyboardInterrupt
        return real(fmt, data)

    original = nm.extract_segments_report
    nm.extract_segments_report = flaky
    try:
        with pytest.raises(KeyboardInterrupt):
            node.search_full_text("amor")
    finally:
        nm.extract_segments_report = original
    # The first five books were persisted mid-search...
    fresh = Node(name="Prateleira", path=tmp_path / "shelf")
    assert len(fresh.fulltext_index) == 5
    # ...so the rerun only extracts the remaining two.
    calls.clear()
    nm.extract_segments_report = lambda fmt, data: (
        calls.append(1), real(fmt, data))[1]
    try:
        report = fresh.search_full_text("amor")
    finally:
        nm.extract_segments_report = original
    assert report.total_hits == 7
    assert len(calls) == 2


def test_cli_full_text_search_narrates_progress_on_stderr(
        tmp_path, capsys):
    node = _shelf(tmp_path)
    node.close() if hasattr(node, "close") else None
    rc = cli.main(["--data", str(tmp_path / "shelf"),
                   "search", "--full-text", "amor"])
    assert rc == 0
    captured = capsys.readouterr()
    assert "Lendo as obras: 0 de 7" in captured.err
    assert "Procurando nas obras" in captured.err
    # stdout is the answer alone: no progress lines mixed in.
    assert "Lendo as obras" not in captured.out
    assert "Livro 0" in captured.out


def test_cli_interrupt_saves_and_reports_130(tmp_path, monkeypatch,
                                            capsys):
    _shelf(tmp_path)

    def boom(self, query, limit=50, progress=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(Node, "search_full_text", boom)
    rc = cli.main(["--data", str(tmp_path / "shelf"),
                   "search", "--full-text", "amor"])
    assert rc == 130
    captured = capsys.readouterr()
    assert "continua" in captured.err
    assert "de onde parou" in captured.err
