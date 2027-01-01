"""Hidden-client fixes for 0.42.47 — the resumed search, in numbers.

On 0.42.45 the hurried client measured a resumed full-text
search saving only 18-28% after an early interruption, and the
interrupt message said only that the search "continues where
it stopped", without saying how much was saved or how much
was left. Two causes, two regressions:

* the index was persisted only every fifth fresh extraction,
  so a hard stop (kill, power, a closed terminal -- no cleanup
  handler runs) could lose the first four books read, the
  books an early interruption has mostly paid for. Now every
  one of the first ten extractions is saved as it lands, and
  later saves happen at least once a second of extraction;
* the CLI interrupt message and the node's resume counts now
  state ready/total/remaining in numbers.
"""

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


def test_hard_stop_after_three_books_loses_none_of_them(tmp_path):
    node, ids = _shelf(tmp_path)

    def stop_mid_reading(phase, done, total, _current):
        if phase == "reading" and done == 3:
            raise KeyboardInterrupt

    try:
        node.search_full_text("amor", progress=stop_mid_reading)
    except KeyboardInterrupt:
        pass
    # No save_if_dirty here: a hard stop runs no cleanup, so
    # whatever is on disk now is all a resume would ever get.
    resumed = Node(name="Prateleira", path=tmp_path / "shelf")
    ready, total = resumed.fulltext_resume_counts()
    assert total == len(ids)
    assert ready == 3
    report = resumed.search_full_text("amor")
    assert report.total_hits == len(ids)


def test_resume_counts_are_real_numbers(tmp_path):
    node, ids = _shelf(tmp_path, count=4)
    assert node.fulltext_resume_counts() == (0, 4)
    node.search_full_text("amor")
    assert node.fulltext_resume_counts() == (4, 4)


def test_cli_interrupt_message_states_ready_and_remaining(
        tmp_path, capsys, monkeypatch):
    data = str(tmp_path / "shelf")
    node, _ids = _shelf(tmp_path, count=4)
    node.search_full_text("amor")  # warm the index on disk

    def boom(self, *a, **kw):
        raise KeyboardInterrupt

    monkeypatch.setattr(Node, "search_full_text", boom)
    assert cli_main(["--data", data, "search", "--full-text",
                     "amor"]) == 130
    err = capsys.readouterr().err
    assert "Todas as 4 obra(s)" in err
    assert "sem ler de novo" in err
