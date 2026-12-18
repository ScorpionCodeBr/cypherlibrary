"""Stocking the shelf does only the work there is (0.4.7).

Reproduced against 0.4.6: the starter button cost the same with
nothing to do as on a fresh shelf -- about 2.2 seconds of CPU
either way in a fresh process -- because seeding decoded every
bundled classic three times (to name it, to compare it, and to
total its bytes), saved the whole shelf twice per added work, and
restoring one removed classic decoded the classics before it too.
A bundled classic already travels with its pinned hash and size,
and the hash *is* the work ID, so a work already here and verified
needs no decoding at all; the bytes on the shelf are still
re-hashed before they count as present, and a classic that really
is shelved is still decoded under its pinned hash check.

The same cycle stops an update charging the first opening again:
kept showings were stamped with the software version, so every
patch -- however unrelated to reading -- discarded them. Showings
now carry a renderer version, bumped only when the showing itself
changes; the 0.4.4-0.4.6 stamps named that same renderer and
loaded while it lasted. Renderer/2 changed the showing itself,
so those stamps no longer load -- the test below says why.
"""

import json

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import classics_bundled, rendercache
from cypherlibrary.rendercache import RenderCache, context_digest
from cypherlibrary.starter import (
    restore_starter_work,
    seed_starter,
    starter_work_id_for_title,
)
from cypherlibrary.starter import _starter_works


@pytest.fixture()
def unpacks(monkeypatch):
    """Count (and name) every bundled classic actually decoded."""
    real = classics_bundled.unpack
    seen = []

    def counting(entry):
        seen.append(entry[0])
        return real(entry)

    monkeypatch.setattr(classics_bundled, "unpack", counting)
    return seen


def _classics():
    return [w for w in _starter_works() if w.bundled_entry is not None]


def test_fresh_seed_decodes_each_classic_once_and_saves_each_work(
        tmp_path, unpacks, monkeypatch):
    node = Node(path=tmp_path / "shelf", name="fast-starter-047")
    saves = []
    real_save = node._save
    monkeypatch.setattr(node, "_save",
                        lambda: (saves.append(1), real_save())[1])
    report = seed_starter(node, Identity.generate(),
                          respect_declined=True)
    classics = _classics()
    assert report["added"] == report["works"] == len(_starter_works())
    assert sorted(unpacks) == sorted(w.title for w in classics)
    # One save per changed work, plus the collection's own --
    # never two whole-shelf saves per book again. (The single
    # save this once pinned made closing the program mid-stocking
    # lose everything and reopen on a pretend first run; hidden
    # clients 2026-12-18, see test_stocking_progress_0922.)
    assert report["works"] <= len(saves) <= report["works"] + 2
    assert report["total_bytes"] == sum(w.size for w in _starter_works())
    # What was shelved is the pinned bytes, under the pinned IDs.
    for work in classics:
        assert node.has_work(work.work_id)
        assert len(node.get_work(work.work_id)) == work.size


def test_seed_with_nothing_to_do_decodes_and_saves_nothing(
        tmp_path, unpacks, monkeypatch):
    node = Node(path=tmp_path / "shelf", name="fast-starter-047")
    identity = Identity.generate()
    seed_starter(node, identity, respect_declined=True)
    unpacks.clear()
    saves = []
    monkeypatch.setattr(node, "_save", lambda: saves.append(1))
    report = seed_starter(node, identity, respect_declined=True)
    assert report["added"] == 0
    assert report["already"] == report["works"]
    assert report["collection_action"] == "already-current"
    assert unpacks == []
    assert saves == []


def test_removed_classic_stays_removed_without_decoding(unpacks):
    node = Node(name="fast-starter-removed")
    identity = Identity.generate()
    seed_starter(node, identity, respect_declined=True)
    gone = _classics()[-1]
    node.unpin(gone.work_id)
    unpacks.clear()
    report = seed_starter(node, identity, respect_declined=True)
    assert report["skipped_removed"] == 1
    assert not node.has_work(gone.work_id)
    assert unpacks == []
    # Bringing that one back decodes that one, not its neighbours.
    assert restore_starter_work(node, gone.work_id)
    assert unpacks == [gone.title]
    assert len(node.get_work(gone.work_id)) == gone.size


def test_tampered_classic_is_the_only_one_repaired(unpacks):
    node = Node(name="fast-starter-tampered")
    identity = Identity.generate()
    seed_starter(node, identity, respect_declined=True)
    hurt = _classics()[0]
    chunk = node.manifests[hurt.work_id].chunk_ids[0]
    node.chunks[chunk] = b"tampered" + node.chunks[chunk]
    unpacks.clear()
    report = seed_starter(node, identity, respect_declined=True)
    assert report["added"] == 1
    assert unpacks == [hurt.title]
    assert len(node.get_work(hurt.work_id)) == hurt.size


def test_a_manifest_planted_under_a_classics_id_is_not_waved_through(
        unpacks):
    # Bytes that verify against some other work must not count as
    # the classic just because their manifest sits under its ID.
    node = Node(name="fast-starter-planted")
    identity = Identity.generate()
    seed_starter(node, identity, respect_declined=True)
    classic, other = _classics()[0], _classics()[1]
    node.manifests[classic.work_id] = node.manifests[other.work_id]
    unpacks.clear()
    report = seed_starter(node, identity, respect_declined=True)
    assert report["added"] == 1
    assert unpacks == [classic.title]
    assert node.manifests[classic.work_id].work_id == classic.work_id
    assert len(node.get_work(classic.work_id)) == classic.size


def test_naming_a_starter_work_decodes_nothing(unpacks):
    classic = _classics()[-1]
    assert starter_work_id_for_title(classic.title) == classic.work_id
    assert starter_work_id_for_title("No Such Book") is None
    assert unpacks == []


# -- kept showings survive an unrelated update --------------------

def _kept_cache(path):
    cache = RenderCache(path)
    work = "cl1-" + "a" * 64
    cache.put(work, "epub", "pt-BR", context_digest("T", "A"),
              "<p>livro</p>", [("titulo-1", "Capítulo", 0)], 5)
    cache.save_if_dirty()
    return cache, work


def _restamp(path, cache, version, authenticate=True):
    cache_file = path / "render_cache.json"
    data = json.loads(cache_file.read_text(encoding="utf-8"))
    entry = data["entries"][0]
    entry["version"] = version
    if authenticate:
        entry["mac"] = rendercache._entry_mac(
            cache._key, entry["work_id"], entry["kind"],
            entry["lang"], entry["context"], version,
            entry["html"],
            [tuple(item) for item in entry["entries"]],
            entry["total"])
    cache_file.write_text(json.dumps(data), encoding="utf-8")


def test_showings_carry_the_renderer_not_the_software_version(tmp_path):
    from cypherlibrary import __version__
    _kept_cache(tmp_path)
    data = json.loads(
        (tmp_path / "render_cache.json").read_text(encoding="utf-8"))
    assert data["entries"][0]["version"] == rendercache.RENDERER_VERSION
    assert rendercache.RENDERER_VERSION != __version__
    assert len(RenderCache(tmp_path)) == 1


@pytest.mark.parametrize("stamp", ["0.4.4", "0.4.5", "0.4.6",
                                   "renderer/1"])
def test_showings_kept_by_the_old_renderer_no_longer_load(
        tmp_path, stamp):
    # Those releases rendered renderer/1 and, while the showing
    # stayed identical, their stamps loaded so an update did not
    # charge the first opening again. The showing has since
    # changed -- a book link lands where it points, the index
    # carries the chapter numeral (renderer/2) -- so serving a
    # kept renderer/1 page would serve its wrong links forever.
    # The book is prepared again once, as the preparation page
    # says it can be when the way books are shown changes.
    cache, work = _kept_cache(tmp_path)
    _restamp(tmp_path, cache, stamp)
    again = RenderCache(tmp_path)
    assert again.get(work, "epub", "pt-BR",
                     context_digest("T", "A")) is None


@pytest.mark.parametrize("stamp", ["0.0.1", "0.4.3", "renderer/0",
                                   "renderer/99", ""])
def test_another_renderers_showing_is_still_never_served(tmp_path, stamp):
    cache, _ = _kept_cache(tmp_path)
    _restamp(tmp_path, cache, stamp)
    assert len(RenderCache(tmp_path)) == 0


def test_a_legacy_stamp_does_not_bypass_authentication(tmp_path):
    cache, _ = _kept_cache(tmp_path)
    _restamp(tmp_path, cache, "0.4.6", authenticate=False)
    assert len(RenderCache(tmp_path)) == 0

@pytest.mark.parametrize("stamp", [["0.4.6"], {"v": 1}, 46, None, True])
def test_a_hostile_stamp_shape_is_dropped_not_a_crash(tmp_path, stamp):
    cache, _ = _kept_cache(tmp_path)
    _restamp(tmp_path, cache, stamp, authenticate=False)
    assert len(RenderCache(tmp_path)) == 0


def test_a_failure_mid_stocking_keeps_the_finished_works(
        tmp_path, monkeypatch):
    # Each work saved as soon as it is ready: dying at the third
    # keeps the first two on disk, admitted by the marker instead
    # of an empty shelf pretending a first run (2026-12-18).
    node = Node(path=tmp_path / "shelf", name="fast-starter-crash")
    real_add = node.add_work
    calls = []

    def failing(*args, **kwargs):
        calls.append(1)
        if len(calls) == 3:
            raise ValueError("disk said no")
        return real_add(*args, **kwargs)

    monkeypatch.setattr(node, "add_work", failing)
    with pytest.raises(ValueError):
        seed_starter(node, Identity.generate(), respect_declined=True)
    again = Node(path=tmp_path / "shelf", name="fast-starter-crash")
    from cypherlibrary.starter import interrupted_stocking
    assert len(again.records) == 2 and len(again.manifests) == 2
    assert interrupted_stocking(again) == (2, len(_starter_works()))


def test_display_choices_live_outside_the_kept_showing(monkeypatch):
    # Theme, size and spacing are the page's body class, not the
    # book's showing: changing them must take effect at once on a
    # kept book, without re-rendering it and without serving the
    # old choices from the cache.
    from cypherlibrary import reader as reader_module
    from cypherlibrary.reader import Reader
    from test_app_reading_027 import SOURCE_BOOK

    node = Node(name="fast-starter-display")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Meu Livro",
        author="Ana Autora", format="epub",
        license="Public domain")
    reader = Reader(node)
    first = reader.read_page(record.work_id).decode()
    reader.display.theme = "dark"
    reader.display.text_size = "extra-large"

    def boom(*args, **kwargs):
        raise AssertionError("the extractor ran again")

    reader_module._load_text_extractors()
    monkeypatch.setattr(reader_module, "extract_epub_text", boom)
    page = reader.read_page(record.work_id).decode()
    assert page != first
    assert reader.display.body_class() in page
    assert "dark" in reader.display.body_class()


def test_a_repair_persists_even_when_the_collection_is_current(
        tmp_path, unpacks):
    # The work's save must not hide behind the collection's: with
    # the collection already current, only the stocking's own can
    # put a repair (or a re-pin) on disk.
    node = Node(path=tmp_path / "shelf", name="fast-starter-persist")
    identity = Identity.generate()
    seed_starter(node, identity, respect_declined=True)
    hurt, loose = _classics()[0], _classics()[1]
    chunk = node.manifests[hurt.work_id].chunk_ids[0]
    node.chunks[chunk] = b"tampered" + node.chunks[chunk]
    node.pinned.discard(loose.work_id)  # held, unpinned, not removed
    unpacks.clear()
    report = seed_starter(node, identity, respect_declined=True)
    assert report["collection_action"] == "already-current"
    assert unpacks == [hurt.title]
    again = Node(path=tmp_path / "shelf", name="fast-starter-persist")
    assert len(again.get_work(hurt.work_id)) == hurt.size
    assert loose.work_id in again.pinned


def test_a_lone_surrogate_in_the_cache_never_stops_the_shelf(tmp_path):
    # Valid JSON, no showing this shelf rendered: the entry goes,
    # the shelf opens (the cache promises "never a crash").
    _kept_cache(tmp_path)
    cache_file = tmp_path / "render_cache.json"
    data = json.loads(cache_file.read_text(encoding="utf-8"))
    data["entries"][0]["html"] = "<p>\ud800</p>"
    cache_file.write_text(json.dumps(data), encoding="utf-8")
    assert len(RenderCache(tmp_path)) == 0
    assert Node(path=tmp_path, name="fast-starter-surrogate") is not None
