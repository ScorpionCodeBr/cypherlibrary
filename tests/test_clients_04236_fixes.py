"""Hidden clients on the exact published 0.42.36, three fixes.

Comum (8.5): "Guerra e Paz" -- a title not on the shelf -- was
answered with Iaiá Garcia as the closest this shelf has, only
because that record carries the tag "Guerra do Paraguai". A
partial that keeps one significant word, drops another, and
keeps a word that answers only through a tag is now refused;
the honest empty answer stands.

Apressado (7): the starter-works warm-up did not make the first
stocking click fast (1.3-4.5 s against 0.065 s for a repeat),
because ``_starter_works`` had no lock: the click rebuilt the
whole bundled list in its own thread, in parallel with the
warm-up thread building the same list. The build is now
single-flight.

Tecnico (8.5) + CI: the deterministic Publish Release Tag
workflow failed on every release (runs for 0.42.31-0.42.36 all
exit 141 right after printing the version): an early-exit
consumer (``awk '... exit'``, ``head``) downstream of a pipe
kills its producer with SIGPIPE under ``set -o pipefail``. The
workflow now contains no early-exit pipe consumer.
"""

import threading
import time
from pathlib import Path

from cypherlibrary import starter as starter_module
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.search import partial_search, search_records


def record(title, author="", tags=(), work="0", **kw):
    return CatalogRecord(work_id="cl1-" + work * 64, title=title,
                         author=author, tags=list(tags), **kw)


SHELF = [
    record("Dom Casmurro", "Machado de Assis", ["classic"], work="1",
           language="pt", format="epub", year=1899),
    record("Iaiá Garcia", "Machado de Assis",
           ["classic", "Guerra do Paraguai"], work="2",
           language="pt", format="epub", year=1878),
    record("O Cortiço", "Aluísio Azevedo", ["classic"], work="4",
           language="pt", format="epub", year=1890),
]


def test_a_tag_only_partial_is_not_a_title_answer():
    assert search_records(SHELF, "Guerra e Paz") == []
    # "guerra" answers only through the tag "Guerra do Paraguai";
    # "paz", a significant word, would have to go. No partial.
    assert partial_search(SHELF, "Guerra e Paz") is None


def test_partials_carried_by_a_visible_word_still_stand():
    # Title word kept, author word dropped.
    partial = partial_search(SHELF, "cortiço machado")
    assert partial is not None and partial.kept == ("cortiço",)
    # Author word kept, unknown word dropped.
    partial = partial_search(SHELF, "machado xyzqq")
    assert partial is not None and partial.kept == ("machado",)
    # A year (printed on the card) kept by itself.
    partial = partial_search(SHELF, "1899 xyzqq")
    assert partial is not None
    assert [r.title for r in partial.records] == ["Dom Casmurro"]


def test_the_starter_build_is_single_flight(monkeypatch):
    builds = []
    lock = threading.Lock()

    def slow_build():
        with lock:
            builds.append(1)
        time.sleep(0.4)
        return ()

    monkeypatch.setattr(starter_module, "_bundled_classic_works",
                        slow_build)
    monkeypatch.setattr(starter_module, "_STARTER_WORKS", None)
    results = []

    def call():
        results.append(starter_module._starter_works())

    threads = [threading.Thread(target=call) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(builds) == 1
    assert all(result is results[0] for result in results)


def test_the_release_tag_workflow_has_no_early_exit_pipe_consumer():
    workflow = (Path(__file__).resolve().parent.parent
                / ".github" / "workflows" / "release-tag.yml")
    text = workflow.read_text(encoding="utf-8")
    assert "pipefail" in text  # the guard stays armed
    assert "{print $1; exit}" not in text
    assert "| head" not in text
    assert "| grep -q" not in text
    # The roadmap extraction must not exit early either.
    assert "{exit}" not in text
