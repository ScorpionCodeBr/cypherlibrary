"""The stocking strip also speaks on the add page and the work
page (hidden clients on 0.41.0, common F1).

Reproduced on 0.41.0: adding a book of your own while the starter
stocking ran in the background landed on pages that said nothing
about the stocking — 0 mentions — so the wait and the growing
shelf looked like those pages' own doing. The home and the shelf
already carried the strip; the two pages a person actually lands
on during a stocking now carry it too.
"""

import time

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader


def _reader_with_running_stocking(tmp_path):
    node = Node("shelf", path=tmp_path / "shelf")
    record = node.add_work(
        b"a book of my own\n" * 10, Identity.generate(),
        title="Meu Livro", author="Eu Mesmo", license="Public domain")
    work_id = record.work_id
    reader = Reader(node)
    name = "a" * 32
    with reader._stocking_lock:
        reader._stocking_jobs[name] = {
            "action": "starter", "started": time.monotonic(),
            "done": 3, "total": 49, "current": "",
            "result": None, "finished": 0.0,
        }
    return reader, work_id


def test_add_page_names_the_running_stocking(tmp_path):
    reader, _ = _reader_with_running_stocking(tmp_path)
    page = reader.add_page().decode()
    assert "being put on your shelf" in page
    assert "/stocking/" in page


def test_work_page_names_the_running_stocking(tmp_path):
    reader, work_id = _reader_with_running_stocking(tmp_path)
    page = reader.work_page(work_id).decode()
    assert "being put on your shelf" in page
    assert "/stocking/" in page


def test_no_stocking_no_strip(tmp_path):
    node = Node("shelf", path=tmp_path / "shelf")
    reader = Reader(node)
    assert "being put on your shelf" not in reader.add_page().decode()
