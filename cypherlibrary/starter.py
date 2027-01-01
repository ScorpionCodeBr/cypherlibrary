"""The bundled starter commons: a small collection that exists.

The commons tooling could package, verify, and adopt a curated
collection, but no collection shipped with the software, so a new
shelf started empty and a volunteer had nothing concrete to pin,
read, or hand to the next person. This module bundles that first
collection: a few short works written for CypherLibrary (LIV)
itself, dedicated to the public domain in the text of each work,
with provenance stated in every signed record.

The starter shelf also carries the Portuguese-language
public-domain classics bundled with the software (Machado de
Assis, José de Alencar, Eça de Queirós, Lima Barreto, Coelho
Neto, Aluísio Azevedo — see ``classics_bundled``), so a fresh
install opens on real, recognizable books, readable offline
with no network and no terminal. Honest limits, stated plainly:
the 16 MB scan of Os Sertões and the non-Portuguese classics
are not bundled (size); they live on the site and arrive through
the collection channel or the opt-in network. No copyrighted
text is bundled: every classic's author died more than seventy
years ago and each copy's edition, license, provenance, and
pinned hash travel in its signed record.

``seed_starter`` is idempotent: running it again adds no duplicate
records and publishes no new collection version when the current
collection already lists exactly the bundled works. If the
operator's own earlier starter collection lists different works
(an older software version's seed, or a hand edit), seeding signs
the next version of that same series rather than a second series
with the same name. Signing happens with the operator's curator
key, because a collection is a curator's signed claim; the works'
bytes are the bundled ones, identical on every shelf, so work IDs
match across shelves and deduplication just works.

Seeding refuses before touching anything when it cannot honestly
finish: the operator's own key blocked, revoked, or rotated away
on this shelf (signing would publish into the void, and adding
the works first would leave a half-seeded shelf behind a refusal),
or the operator's starter collection forked, duplicated across
series, or renamed away (seeding must not silently start a second
series with the same name and call it the starter commons). A
work counts as already seeded only when the operator's newest
record for it states the bundled metadata and the held bytes
verify against the bundled text — a same-title record claiming
different rights is repaired by signing and pinning afresh, and
a missing or tampered copy under a record already stating the
bundled metadata is completed unsigned under that record, so
resuming an interrupted stocking never signs a work twice; neither
is waved through as already current. The
operator's own records for a bundled work that state different
metadata are removed from this shelf when seeding, so a later
``commons build`` cannot package the wrong rights claim for a
seed work; removal is local — copies already replicated to other
shelves are theirs to keep or drop.
"""

from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from dataclasses import dataclass

from .statefile import write_state_text
from .work import is_valid_work_id, split_work, work_id_for

# A stocking that began and has not finished, named on this
# machine only: the planned work IDs, nothing personal, never
# synced, signed, or backed up (backup.py keeps it local). It is
# written before the first change and cleared only by a stocking
# that finishes, so closing the program mid-stocking -- the very
# thing a person does when a screen looks stuck -- is admitted on
# reopening with the real held count, never a pretend first run.
STOCKING_MARKER = "stocking.json"
_MAX_MARKED_WORKS = 1000
_MAX_MARKER_BYTES = 256 * 1024

# A stocking the reader consented to (the token-guarded click)
# whose work has not begun yet: the step that carries the consent
# lives in the reader's memory, so closing the program between
# the click and the first shelved work used to lose the consent
# itself with no trace -- reopening showed a plain empty shelf,
# not the interruption the same gesture produced a minute later
# (hidden clients on 0.40.15, common F1). This file is that
# consent, on disk: only the action's name, no step name (it is
# an admission, never a capability), never synced or backed up.
# It is written when the waiting page is minted, and cleared by
# the stocking that finishes -- the interruption marker above
# takes over the admission once work has begun.
CONSENTED_MARKER = "stocking-consented.json"
_CONSENTED_ACTIONS = ("starter", "showcase")


def note_stocking_consented(node, action: str) -> None:
    """Record, on disk, that a stocking was consented to here.

    A consent already on disk for ANOTHER action is unfinished
    business owed to an earlier click; noting a new click over it
    erased that debt in silence (hidden clients on 0.42.33,
    hurried F1: relaunch, click the showcase book, and the
    interrupted starter stocking's continuation vanished). The
    first pending consent stands until its own action settles it;
    re-noting the same action stays idempotent.
    """
    if action not in _CONSENTED_ACTIONS:
        return
    existing = stocking_consented(node)
    if existing is not None and existing != action:
        return
    if getattr(node, "path", None):
        node.path.mkdir(parents=True, exist_ok=True)
        write_state_text(node.path / CONSENTED_MARKER,
                         json.dumps({"action": action}))


def clear_stocking_consented(node, action: str | None = None) -> None:
    """Clear the consent on disk -- only its own action's, when named.

    A finished one-book shelving used to clear ANY consent here,
    including a starter stocking's interrupted consent left by an
    earlier click: the reader relaunched, clicked the showcase
    book instead of continuing, and the pending continuation --
    and its button -- vanished in silence (hidden clients on
    0.42.33, hurried F1). ``action`` names the consent the caller
    is settling; a consent recorded for another action is not
    theirs to settle and stays on disk.
    """
    if action is not None and stocking_consented(node) != action:
        return
    if getattr(node, "path", None):
        try:
            (node.path / CONSENTED_MARKER).unlink()
        except (FileNotFoundError, NotADirectoryError):
            pass


def stocking_consented(node) -> str | None:
    """The consented action whose work never began, or None.

    Corrupt, oversized, symlinked, or shaped like something else
    answers None, exactly like the interruption marker: a planted
    file can neither crash the shelf nor invent an interruption.
    """
    path = getattr(node, "path", None)
    if not path:
        return None
    marker = path / CONSENTED_MARKER
    try:
        if marker.is_symlink() or not marker.is_file() \
                or marker.stat().st_size > _MAX_MARKER_BYTES:
            return None
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) \
            or data.get("action") not in _CONSENTED_ACTIONS:
        return None
    return data["action"]

STARTER_COLLECTION_NAME = "CypherLibrary Starter Commons"
STARTER_DESCRIPTION = (
    "The starter shelf: Portuguese-language public-domain "
    "classics bundled with the software (Machado de Assis, "
    "José de Alencar, Eça de Queirós, Lima Barreto, Coelho "
    "Neto, Aluísio Azevedo), plus seed works written for "
    "CypherLibrary (LIV) and dedicated to the public domain. "
    "Real books to read offline and hand on."
)
STARTER_LICENSE = "CC0 1.0 (public domain dedication, stated in the work)"
STARTER_PROVENANCE = (
    "Written for the CypherLibrary starter commons and bundled "
    "with the software (cypherlibrary/starter.py); no third-party "
    "text is included."
)
STARTER_AUTHOR = "CypherLibrary starter commons"

_DEDICATION_EN = (
    "\n\n---\n"
    "Rights: this work was written for the CypherLibrary starter "
    "commons and is dedicated to the public domain under CC0 1.0. "
    "Copy it, translate it, print it, pin it on a shelf: no "
    "permission is needed and none can be withdrawn.\n"
)
_DEDICATION_PT = (
    "\n\n---\n"
    "Direitos: esta obra foi escrita para a coleção inicial da "
    "CypherLibrary e é dedicada ao domínio público sob CC0 1.0. "
    "Copie, traduza, imprima, guarde numa prateleira: nenhuma "
    "permissão é necessária e nenhuma pode ser retirada.\n"
)


@dataclass(frozen=True)
class StarterWork:
    title: str
    language: str
    tags: tuple[str, ...]
    text: str = ""
    author: str = ""
    format: str = "txt"
    license: str = ""
    provenance: str = ""
    year: int = 0
    bundled_entry: tuple | None = None

    @property
    def work_id(self) -> str:
        """The content ID, without decoding the book.

        A bundled classic travels with the pinned sha256 of its
        exact bytes, and a work ID is that hash -- so naming,
        looking up, or checking a classic already on the shelf
        never decodes megabytes to learn what the pin already
        says. Decoding (``data``) still re-checks the hash and
        refuses different bytes, so the pin is a name here, never
        a substitute for verifying bytes actually shelved.
        """
        if self.bundled_entry is not None:
            return f"cl1-{self.bundled_entry[7]}"
        return work_id_for(self.text.encode("utf-8"))

    @property
    def size(self) -> int:
        """The exact byte count, likewise without decoding."""
        if self.bundled_entry is not None:
            return self.bundled_entry[8]
        return len(self.text.encode("utf-8"))

    @property
    def data(self) -> bytes:
        if self.bundled_entry is not None:
            from .classics_bundled import unpack
            return unpack(self.bundled_entry)
        return self.text.encode("utf-8")

    @property
    def record_author(self) -> str:
        return self.author or STARTER_AUTHOR

    @property
    def record_license(self) -> str:
        return self.license or STARTER_LICENSE

    @property
    def record_provenance(self) -> str:
        return self.provenance or STARTER_PROVENANCE


_SEED_WORKS: tuple[StarterWork, ...] = (
    StarterWork(
        title="Why Copies Keep a Library Alive",
        language="en",
        tags=("preservation", "libraries", "starter-commons"),
        text=(
            "Why Copies Keep a Library Alive\n\n"
            "A library that exists in one place can be closed in one "
            "place. A fire, a flood, a budget cut, a court order, a "
            "change of management: any of these can take a single "
            "collection off the shelf, and if that shelf was the "
            "only one, the works on it are gone for everyone.\n\n"
            "Copies change the arithmetic. When a work lives on a "
            "hundred independent shelves, in a hundred homes and "
            "schools and small towns, removing it means finding "
            "every shelf and persuading every keeper. No single "
            "decision can do that quietly. Preservation stops being "
            "a promise made by one institution and becomes a fact "
            "maintained by many hands.\n\n"
            "That is the whole idea of this library. Each work is "
            "identified by the hash of its bytes, so any copy can be "
            "checked against the name it claims. Catalog records "
            "are signed by the curator who asserts them, so claims "
            "have an author. Volunteers pin the works and "
            "collections they choose to keep, and readers search a "
            "catalog replicated from shelf to shelf. There is no "
            "central switch, because there is no center.\n\n"
            "The honest limit matters as much as the idea: a work "
            "nobody keeps disappears. Copies are not magic; they "
            "are decisions, renewed by whoever runs a shelf. This "
            "small collection is one such decision, made once and "
            "handed to you. Keep it, add the works your community "
            "cannot afford to lose, and hand it on."
            + _DEDICATION_EN
        ),
    ),
    StarterWork(
        title="Running a Shelf: A Short Guide for Volunteers",
        language="en",
        tags=("guide", "volunteers", "starter-commons"),
        text=(
            "Running a Shelf: A Short Guide for Volunteers\n\n"
            "A shelf is a folder on a computer you control. It "
            "holds the works you have chosen to keep, the catalog "
            "records that describe them, and the collections you "
            "follow. You decide what it pins; nobody else can add "
            "to it or delete from it.\n\n"
            "Three habits keep a shelf healthy. First, set a "
            "pinning policy and a disk budget you can live with, so "
            "the shelf never surprises you. Second, sync from "
            "shelves you have reason to trust, and remember that "
            "catalog claims are only as honest as the curator who "
            "signed them. Third, check the replication health of "
            "the works you care about: a work down to its last "
            "known copy is a work asking for one more keeper.\n\n"
            "Back the shelf up before the bad day, not after it. "
            "Run the integrity audit now and then; it re-reads "
            "every held work and checks it against its hash, so "
            "silent damage is found while another shelf can still "
            "repair it. If a curator key is ever compromised, the "
            "signed revocation is the tool that kills it on every "
            "shelf the statement reaches.\n\n"
            "You do not need permission to start, and you do not "
            "need to keep everything. Keep what you would grieve "
            "to lose. A thousand shelves each keeping a little, "
            "chosen freely, is a library no one can burn."
            + _DEDICATION_EN
        ),
    ),
    StarterWork(
        title="Por que cópias mantêm uma biblioteca viva",
        language="pt",
        tags=("preservação", "bibliotecas", "coleção-inicial"),
        text=(
            "Por que cópias mantêm uma biblioteca viva\n\n"
            "Uma biblioteca que existe em um só lugar pode ser "
            "fechada em um só lugar. Um incêndio, uma enchente, um "
            "corte de verba, uma ordem judicial, uma troca de "
            "direção: qualquer um desses fatos pode tirar uma "
            "coleção da prateleira, e se aquela era a única "
            "prateleira, as obras dela se perdem para todo mundo.\n\n"
            "Cópias mudam a conta. Quando uma obra vive em cem "
            "prateleiras independentes, em cem casas, escolas e "
            "cidades pequenas, removê-la significa encontrar cada "
            "prateleira e convencer cada guardião. Nenhuma decisão "
            "sozinha faz isso em silêncio. A preservação deixa de "
            "ser uma promessa de uma instituição e vira um fato "
            "mantido por muitas mãos.\n\n"
            "Essa é a ideia inteira desta biblioteca. Cada obra é "
            "identificada pelo hash dos seus bytes, então qualquer "
            "cópia pode ser conferida. Os registros do catálogo são "
            "assinados por quem os afirma, então cada afirmação tem "
            "um autor. Voluntários guardam as obras e coleções que "
            "escolhem, e leitores buscam num catálogo replicado de "
            "prateleira em prateleira. Não há botão central, porque "
            "não há centro.\n\n"
            "O limite honesto importa tanto quanto a ideia: uma "
            "obra que ninguém guarda desaparece. Cópias não são "
            "mágica; são decisões, renovadas por quem mantém uma "
            "prateleira. Esta pequena coleção é uma dessas "
            "decisões, tomada uma vez e entregue a você. Guarde-a, "
            "some as obras que a sua comunidade não pode perder, e "
            "passe adiante."
            + _DEDICATION_PT
        ),
    ),
    StarterWork(
        title="The Shelf at the End of the Street",
        language="en",
        tags=("fiction", "short-story", "starter-commons"),
        text=(
            "The Shelf at the End of the Street\n\n"
            "When the town library closed for repairs, nobody said "
            "how long the repairs would take. The notice on the "
            "door said \"temporarily\", which in that town meant "
            "until further notice, and further notice had a way of "
            "never arriving.\n\n"
            "Marta, who repaired bicycles two doors down, put a "
            "wooden shelf outside her shop and wrote on a card: "
            "\"Books that live here. Take one, bring one, or just "
            "read standing up.\" The first week it held eleven "
            "books, three of them cookbooks. The second week it "
            "held forty, because everyone had a book at home they "
            "had meant to give away for years.\n\n"
            "The shelf had no librarian, so it developed habits "
            "instead. Whoever took the last copy of anything "
            "wrote the title on the card, and within a month "
            "someone's copy from an attic would appear. A retired "
            "teacher catalogued the whole thing in a notebook, "
            "then the notebook itself was copied by a student who "
            "said, reasonably, that a list of books should not "
            "exist in only one place.\n\n"
            "The library eventually reopened, with new paint and "
            "shorter hours. The shelf stayed. It was not better "
            "than the library; it was smaller, damper, and short "
            "on encyclopedias. But it had learned the one lesson "
            "the big building kept forgetting: a collection "
            "survives not because it is guarded, but because it is "
            "copied, carried, and kept in more hands than anyone "
            "can count."
            + _DEDICATION_EN
        ),
    ),
)


def _bundled_classic_works() -> tuple[StarterWork, ...]:
    from .classics_bundled import BUNDLED_CLASSICS
    from .curated_tags import curated_tags
    return tuple(
        StarterWork(
            title=entry[0], language=entry[3],
            # The three tags every curated copy carries, plus the
            # genre and subject this book really is (see
            # curated_tags): without them "romance", "poesia" and
            # "escravidão" found nothing on a shelf full of all
            # three (hidden clients, 2026-12-18).
            tags=("classic", "public-domain", "starter-commons")
            + curated_tags(entry[0], entry[1]),
            author=entry[1], format="epub", license=entry[5],
            provenance=entry[6], year=entry[2],
            bundled_entry=entry)
        for entry in BUNDLED_CLASSICS)


_STARTER_WORKS: tuple[StarterWork, ...] | None = None
_STARTER_WORKS_LOCK = threading.Lock()


def _starter_works() -> tuple[StarterWork, ...]:
    """Built on first use: building it imports the bundled classics
    (megabytes of encoded books), which no launch should pay for
    before the reader actually seeds or lists the starter shelf.

    The build is single-flight: the reader warms it in a background
    thread when it opens, and a click that arrives while that build
    is still running used to build the whole list a second time in
    its own thread -- two decoders of the same megabytes fighting
    over the interpreter, so the first stocking POST answered in
    1.3-4.5 s on the exact published 0.42.36 (hidden clients,
    hurried) while a repeat answered in 0.065 s. Under the lock a
    second caller waits for the one build already in flight and
    then shares its result; the list built is the same tuple,
    element for element."""
    global _STARTER_WORKS
    if _STARTER_WORKS is None:
        with _STARTER_WORKS_LOCK:
            if _STARTER_WORKS is None:
                _STARTER_WORKS = _SEED_WORKS + _bundled_classic_works()
    return _STARTER_WORKS


def starter_planned_count() -> int:
    """Total number of starter works shipped with LIV."""
    return len(_starter_works())


def __getattr__(name: str):
    if name == "STARTER_WORKS":
        return _starter_works()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _starter_record_matches(record, work) -> bool:
    """The fields a commons package copies from the record.

    Tags ride along, so a shelf stocked before the classics
    carried their genre and subject is not waved through as
    current: the next stocking click -- the reader's own
    consent, never a silent re-signing -- repairs its starter
    records to the words that ship now, the same way it already
    repaired a changed rights line.  Only this shelf's own
    starter records are ever touched; a record another curator
    signed, and every work the reader brought, are theirs.
    """
    return (
        record.title == work.title
        and record.author == work.record_author
        and record.language == work.language
        and record.format == work.format
        and record.license == work.record_license
        and record.provenance == work.record_provenance
        and list(getattr(record, "tags", ()) or ())
        == list(work.tags)
    )


def _held_bytes_verify(node, work: StarterWork) -> bool:
    """The shelf's copy is this work, re-hashed -- not re-decoded.

    ``get_work`` verifies every chunk and the assembled bytes
    against the manifest's own work ID, so the manifest held
    under this work's ID must also *name* this work: bytes that
    verify as some other book, planted under a classic's ID,
    never count as the classic.
    """
    manifest = node.manifests.get(work.work_id)
    if manifest is None \
            or getattr(manifest, "work_id", None) != work.work_id:
        return False
    try:
        return len(node.get_work(work.work_id)) == work.size
    except Exception:
        return False


def interrupted_stocking(node) -> tuple[int, int] | None:
    """``(held, planned)`` when a stocking here never finished.

    The marker names only the planned work IDs; the held count is
    counted from the shelf itself, so the number a person reads
    is the works really here, never what a file claims was done.
    No marker, an in-memory shelf, or a marker that is corrupt,
    oversized, duplicated, or shaped like something else all
    answer the same nothing -- a planted file can neither crash
    the shelf nor accuse it of an interruption in invented words.
    Looking only: the bundled classics are never imported for
    this, so a launch can ask cheaply.
    """
    path = getattr(node, "path", None)
    if not path:
        return None
    marker = path / STOCKING_MARKER
    try:
        if marker.is_symlink() or not marker.is_file() \
                or marker.stat().st_size > _MAX_MARKER_BYTES:
            return None
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    works = data.get("works") if isinstance(data, dict) else None
    if not isinstance(works, list) or not works \
            or len(works) > _MAX_MARKED_WORKS \
            or len(set(map(str, works))) != len(works) \
            or not all(is_valid_work_id(work) for work in works):
        return None
    return sum(1 for work in works if node.has_work(work)), len(works)


def _mark_stocking(node, planned_ids: list[str]) -> None:
    if getattr(node, "path", None):
        node.path.mkdir(parents=True, exist_ok=True)
        write_state_text(node.path / STOCKING_MARKER,
                         json.dumps({"works": planned_ids}))


def _clear_stocking(node) -> None:
    if getattr(node, "path", None):
        try:
            (node.path / STOCKING_MARKER).unlink()
        except (FileNotFoundError, NotADirectoryError):
            pass
    # A stocking that finishes also settles the consent that
    # preceded it -- its own (the starter works'), never a
    # one-book consent recorded for another door.
    clear_stocking_consented(node, action="starter")




STOCKING_LOCK = "stocking.lock"
_IN_MEMORY_STOCKING_LOCK = threading.RLock()


@contextlib.contextmanager
def _stocking_process_lock(node, wait_notice=None):
    """One stocking at a time for this shelf, across processes.

    A double click on the starter stocking used to arrive as two
    processes (hidden clients on 0.42.41, hurried F2): each loaded
    the empty shelf, each signed its own starter series, and the
    last save silently discarded the other's series -- two jobs,
    up to twice the wait, and half the signed work vanished with
    no word in either output. The reader already serializes its
    own stocking in-process; this lock extends that promise to
    every process holding the shelf (the CLI beside the reader,
    or two CLI windows). It is an OS file lock, so a process
    killed mid-stocking releases it with the process -- no stale
    lock file can ever refuse a later stocking. While a second
    stocking waits, the first finishes; on acquiring the lock the
    waiter reloads the shelf from disk, so it finds the finished
    stocking already here and reports it as such (already-current)
    instead of signing a second series. An in-memory shelf has no
    other process to race, so it takes a plain thread lock.
    """
    path = getattr(node, "path", None)
    if not path:
        with _IN_MEMORY_STOCKING_LOCK:
            yield
        return
    path.mkdir(parents=True, exist_ok=True)
    fd = os.open(path / STOCKING_LOCK,
                 os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            import fcntl
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                # Another stocking holds the shelf. Waiting in
                # silence for seconds read as a hang (hidden
                # clients on 0.42.45, hurried: the second process
                # of a double click waited 6.33 s mute); say so
                # once, then wait for the real lock.
                if wait_notice is not None:
                    wait_notice()
                fcntl.flock(fd, fcntl.LOCK_EX)
        except ImportError:  # Windows: byte-range lock, retried.
            import msvcrt
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            except OSError:
                if wait_notice is not None:
                    wait_notice()
                while True:
                    try:
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                        break
                    except OSError:
                        time.sleep(0.1)
        reload_from_disk = getattr(node, "reload_from_disk", None)
        if reload_from_disk is not None:
            reload_from_disk()
        yield
    finally:
        try:
            try:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
            except ImportError:
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        os.close(fd)


def _guard_cm(guard):
    """The caller's lock for one change at a time, or nothing.

    ``guard`` is a zero-argument callable returning a context
    manager (the reader passes its add lock). It is entered
    around each work's change and around the collection step,
    never across the whole stocking: a stocking signs and saves
    dozens of works, and holding one lock from the first to the
    last starved every other signing on the shelf behind it --
    a channel download clicked during a stocking waited over
    five minutes for a 79.5 KB book that lands in two seconds
    on an idle shelf (hidden clients on 0.42.9, hurried,
    MEDIUM-HIGH). Between two works the lock is free, so the
    other signing lands in the gap; inside one work nothing
    changed -- the same mutations, the same saves, the same
    order."""
    return guard() if guard is not None else contextlib.nullcontext()
def seed_starter(node, identity, respect_declined: bool = False,
                 progress=None, guard=None, wait_notice=None) -> dict:
    """Stock the starter shelf under the cross-process stocking
    lock (see ``_stocking_process_lock``): a concurrent second
    stocking waits, reloads, and reports the finished work as
    already here instead of signing a second series.
    ``wait_notice``, when given, is called once if the wait for
    another stocking actually happens, so a person watching the
    command is told why nothing is moving yet."""
    with _stocking_process_lock(node, wait_notice=wait_notice):
        return _seed_starter_locked(
            node, identity, respect_declined=respect_declined,
            progress=progress, guard=guard)


def _seed_starter_locked(node, identity, respect_declined: bool = False,
                         progress=None, guard=None) -> dict:
    """Pin the bundled starter works and publish their collection.

    Returns a report: works added vs already recorded by this
    curator, the collection (new, updated, or already current),
    and its follow ID. Idempotent; signs nothing new on a re-run
    that finds everything already in place. Refuses (ValueError,
    nothing signed or pinned) when the operator's key is blocked
    or dead on this shelf, or their starter collection is forked,
    duplicated, or renamed — see the module docstring.

    ``progress(done, planned, title)``, when given, is told the
    real work as it happens: works finished out of the works
    planned for this shelf (a removed work is in neither number),
    and the work being done now -- ``""`` while the collection
    list itself is finished. No percent and no estimate exist
    here to invent. Each changed work is saved as soon as it is
    ready and the interruption marker is written before the
    first change, so a process closed mid-stocking keeps every
    finished work and is admitted on reopening; running this
    again verifies what is here and does only what is missing.
    """
    own_key = identity.public_key_hex
    # Preflight, before any signing or pinning: a refusal must
    # leave the shelf exactly as it was, not half-seeded.
    if node.trust_list.is_blocked(own_key):
        raise ValueError(
            "your curator key is on this shelf's blocklist; "
            "unblock it ('trust unblock') or seed with another "
            "key — nothing was signed or pinned")
    statement = node.key_statement_for(own_key)
    if statement is not None:
        successor = (
            f" Seed with the successor key {statement.successor} "
            f"({statement.successor_pseudonym}) instead."
            if statement.successor else "")
        raise ValueError(
            f"your curator key is "
            f"{'revoked' if statement.kind == 'revoke' else 'rotated away'}"
            f" on this shelf; refusing to sign the starter "
            f"commons with it.{successor} Nothing was signed or "
            "pinned")
    own_named = [
        collection for collection in node.collections.values()
        if collection.curator == own_key
        and collection.name == STARTER_COLLECTION_NAME
    ]
    own_series = {c.series for c in own_named if c.series}
    legacy = [c for c in own_named if not c.series]
    if len(own_series) > 1 or len(legacy) > 1 or (own_series and legacy):
        raise ValueError(
            "this shelf holds more than one starter collection "
            f"under your key ({len(own_series)} series"
            f"{', plus a legacy one' if legacy else ''}); seeding "
            "cannot tell which one is the starter commons — "
            "resolve that first; nothing was signed or pinned")
    existing = [
        collection
        for collection in node.current_collections()
        if collection.curator == own_key
        and collection.name == STARTER_COLLECTION_NAME
    ]
    if own_named and not existing:
        # Named starter history exists but nothing current carries
        # the name: the series is forked at its newest version, or
        # was renamed. Publishing a fresh series would duplicate
        # the name and hide the fork/rename behind a success.
        raise ValueError(
            "your starter collection on this shelf is forked at "
            "its newest version or was renamed, so no current "
            "version carries its name; resolve that first "
            "(a fork needs a new series) — seeding will not "
            "silently start a second one; nothing was signed or "
            "pinned")

    works = _starter_works()
    work_ids = [work.work_id for work in works]
    planned = [work for work in works if not (
        respect_declined and work.work_id in node.declined)]
    collection_current = bool(
        existing and existing[0].series
        and existing[0].work_ids == work_ids
        and existing[0].description == STARTER_DESCRIPTION)
    marked = False

    def mark() -> None:
        nonlocal marked
        if not marked and planned:
            _mark_stocking(node, [w.work_id for w in planned])
            marked = True

    # The marker lands before the work a person can see missing,
    # so any count the window ever showed is a count reopening
    # can admit and continue. A repair only the loop below can
    # see (held bytes, stale words) marks lazily, still before
    # its first change; a run with nothing to do marks nothing.
    if planned and (not collection_current or any(
            not node.has_work(work.work_id) for work in planned)):
        mark()
    added = 0
    already = 0
    skipped_removed = 0
    done = 0
    # One save per changed work, not one for the whole stocking
    # and not two per book. The old single save made closing the
    # program mid-stocking lose everything and reopen on a
    # pretend first run (hidden clients, 2026-12-18); a save here
    # rewrites only what changed -- measured tens of milliseconds
    # on a stocked shelf -- and buys that every finished work
    # stays finished. A run with nothing to do still saves
    # nothing, and a refusal above still touches nothing.
    for work in works:
        work_id = work.work_id
        if respect_declined and work_id in node.declined:
            # The app's starter button stocks a shelf; it does not
            # undo removals. Bringing one back is its own click,
            # in Books and articles you removed. The collection
            # still lists the whole starter commons: the list is what ships,
            # the shelf is what this reader keeps.
            skipped_removed += 1
            continue
        if progress is not None:
            progress(done, len(planned), work.title)
        with _guard_cm(guard):
            own = [
                record for record in node.records_for(work_id)
                if record.curator == own_key and record.verify()
            ]
            newest = max(
                own, key=lambda r: (r.created_at, r.record_id),
                default=None)
            bytes_verify = _held_bytes_verify(node, work)
            if newest is not None and _starter_record_matches(newest, work) \
                    and bytes_verify:
                stale = [r for r in own
                         if not _starter_record_matches(r, work)]
                if work_id not in node.pinned or stale:
                    # Held and correctly recorded but unpinned (or
                    # declined): seeding is the operator asking to
                    # keep it, so pin without signing a duplicate.
                    mark()
                    node.pinned.add(work_id)
                    node.declined.discard(work_id)
                    for record in stale:
                        node.records.pop(record.record_id, None)
                    node._save()
                already += 1
                done += 1
                continue
            # The one decode this work needs, only when it really is
            # shelved or repaired, under its pinned hash check.
            mark()
            if any(_starter_record_matches(record, work)
                   for record in own):
                # This key already catalogued the work in these words;
                # only the copy is missing or hurt. That is the normal
                # shape of a stocking closed mid-save -- the record
                # file lands before the chunk files -- and signing
                # afresh here is what left a resumed shelf with 43
                # catalog records for 42 works, for good, the twin
                # ready to travel the network (hidden clients,
                # 2026-12-18). Complete the exact bundled bytes under
                # the record already signed, the way bringing a removed
                # classic back does; a duplicate an older resume
                # already signed is neither rewritten nor silently
                # erased, it just never grows another.
                if not bytes_verify:
                    manifest, chunks = split_work(work.data)
                    node.manifests[work_id] = manifest
                    node.chunks.update(chunks)
                node.pending.pop(work_id, None)
                node.declined.discard(work_id)
                node.pinned.add(work_id)
            else:
                node.add_work(
                    work.data,
                    identity,
                    save=False,
                    title=work.title,
                    author=work.record_author,
                    language=work.language,
                    format=work.format,
                    year=work.year or None,
                    license=work.record_license,
                    provenance=work.record_provenance,
                    tags=list(work.tags),
                )
            # Drop the operator's own superseded claims for this work
            # locally, so building a package from the seeded
            # collection cannot pick the wrong rights line (records
            # signed in the same second cannot be ordered honestly).
            for record in own:
                if not _starter_record_matches(record, work):
                    node.records.pop(record.record_id, None)
            node._save()
            added += 1
            done += 1

    if progress is not None and planned:
        progress(len(planned), len(planned), "")
    with _guard_cm(guard):
        if collection_current:
            collection = existing[0]
            action = "already-current"
        elif existing:
            # A legacy (unversioned) starter collection updates into
            # a series even when its list already matches, so the
            # report always carries a follow ID to hand on.
            mark()
            collection = node.update_collection(
                identity,
                existing[0].collection_id,
                work_ids=work_ids,
                description=STARTER_DESCRIPTION,
            )
            action = "updated"
        else:
            mark()
            collection = node.publish_collection(
                identity,
                STARTER_COLLECTION_NAME,
                work_ids,
                description=STARTER_DESCRIPTION,
            )
            action = "published"

    # Finished, whole: the marker goes, including a stale one a
    # no-op run just proved complete. Anything that raised above
    # leaves it standing, which is the admission reopening reads.
    _clear_stocking(node)
    return {
        "works": len(work_ids),
        "skipped_removed": skipped_removed,
        "added": added,
        "already": already,
        "total_bytes": sum(work.size for work in works),
        "collection_action": action,
        "collection_id": collection.collection_id,
        "follow_id": collection.follow_id,
        "name": collection.name,
    }


def seed_starter_one(node, identity, work_id: str, guard=None,
                     wait_notice=None) -> dict:
    """Shelf one starter work under the same cross-process
    stocking lock as ``seed_starter``, so a one-book click and a
    full stocking in another process never sign over each other."""
    with _stocking_process_lock(node, wait_notice=wait_notice):
        return _seed_starter_one_locked(
            node, identity, work_id, guard=guard)


def _seed_starter_one_locked(node, identity, work_id: str,
                             guard=None) -> dict:
    """Pin ONE bundled starter work, and no other.

    The showcase's "Read now" used to run the whole
    ``seed_starter``: a person who clicked to read one book
    waited while all 49 starter works were decoded, signed and
    saved first (hidden clients on 0.42.29: hurried persona
    HIGH, common persona MEDIUM -- two waiting pages before the
    first line of the book they asked for). Clicking Read is
    consent for that one book. This shelves exactly it, under
    the same rules ``seed_starter`` applies to each work --
    the same preflight refusals (own key blocked or dead on
    this shelf, decided before anything is touched), the same
    record in the bundled words, a missing or hurt copy
    completed unsigned under the record already signed, the
    operator's own superseded claims for this work dropped --
    and publishes NO collection: the starter collection lists
    the whole starter commons, so a one-book click must not
    sign a one-book list under its name. A later full stocking
    publishes the collection over every work then held, this
    one included, exactly as before. No stocking marker is
    written: one work is one save, with no multi-work count
    for a reopening to admit.
    """
    own_key = identity.public_key_hex
    if node.trust_list.is_blocked(own_key):
        raise ValueError(
            "your curator key is on this shelf's blocklist; "
            "unblock it ('trust unblock') or seed with another "
            "key — nothing was signed or pinned")
    statement = node.key_statement_for(own_key)
    if statement is not None:
        successor = (
            f" Seed with the successor key {statement.successor} "
            f"({statement.successor_pseudonym}) instead."
            if statement.successor else "")
        raise ValueError(
            f"your curator key is "
            f"{'revoked' if statement.kind == 'revoke' else 'rotated away'}"
            f" on this shelf; refusing to sign the starter "
            f"commons with it.{successor} Nothing was signed or "
            "pinned")
    work = next((w for w in _starter_works()
                 if w.work_id == work_id), None)
    if work is None:
        raise ValueError("that is not one of the bundled starter works")
    with _guard_cm(guard):
        own = [
            record for record in node.records_for(work_id)
            if record.curator == own_key and record.verify()
        ]
        newest = max(
            own, key=lambda r: (r.created_at, r.record_id),
            default=None)
        bytes_verify = _held_bytes_verify(node, work)
        if newest is not None and _starter_record_matches(newest, work) \
                and bytes_verify:
            stale = [r for r in own
                     if not _starter_record_matches(r, work)]
            if work_id not in node.pinned or stale:
                node.pinned.add(work_id)
                node.declined.discard(work_id)
                for record in stale:
                    node.records.pop(record.record_id, None)
                node._save()
            return {"works": 1, "added": 0, "already": 1,
                    "total_bytes": work.size}
        if any(_starter_record_matches(record, work)
               for record in own):
            if not bytes_verify:
                manifest, chunks = split_work(work.data)
                node.manifests[work_id] = manifest
                node.chunks.update(chunks)
            node.pending.pop(work_id, None)
            node.declined.discard(work_id)
            node.pinned.add(work_id)
        else:
            node.add_work(
                work.data,
                identity,
                save=False,
                title=work.title,
                author=work.record_author,
                language=work.language,
                format=work.format,
                year=work.year or None,
                license=work.record_license,
                provenance=work.record_provenance,
                tags=list(work.tags),
            )
        for record in own:
            if not _starter_record_matches(record, work):
                node.records.pop(record.record_id, None)
        node._save()
    return {"works": 1, "added": 1, "already": 0,
            "total_bytes": work.size}


def starter_stocking_needed(node, own_key: str = "") -> bool:
    """Whether stocking would visibly change this shelf, cheaply.

    The reader asks before it answers, so a click that really
    shelves books can say so at once instead of going silent, and
    a click with everything already here goes straight on with no
    invented wait. This only looks: a starter work the reader did
    not remove that is missing, incomplete, unpinned, or recorded
    under this shelf's key with other words, no key of this shelf's
    own yet, or a starter collection that is absent or no longer
    lists exactly what ships. Nothing is decoded and no held bytes
    are re-hashed here -- that verification stays in
    ``seed_starter`` itself, so a copy damaged in place, which this
    look cannot see, is still repaired by the seeding that follows
    either way; it just gets no waiting page first. A shelf holding
    nothing at all answers without even importing the bundled
    classics, so the very first click is answered at once too.
    """
    if not node.manifests:
        return True
    works = _starter_works()
    for work in works:
        if work.work_id in node.declined:
            continue
        manifest = node.manifests.get(work.work_id)
        if manifest is None \
                or getattr(manifest, "work_id", None) != work.work_id \
                or not node.has_work(work.work_id) \
                or work.work_id not in node.pinned:
            return True
    if not own_key:
        # Seeding would sign this shelf's own records and its
        # starter collection, even over copies already here.
        return True
    for work in works:
        if work.work_id in node.declined:
            continue
        own = [record for record in node.records_for(work.work_id)
               if record.curator == own_key]
        if not own or not all(
                _starter_record_matches(record, work) for record in own):
            return True
    existing = [
        collection for collection in node.current_collections()
        if collection.curator == own_key
        and collection.name == STARTER_COLLECTION_NAME
    ]
    return not (existing and existing[0].series
                and existing[0].work_ids
                == [work.work_id for work in works]
                and existing[0].description == STARTER_DESCRIPTION)


def starter_work_id_for_title(title: str) -> str | None:
    """The bundled starter work ID carrying this exact title."""
    for work in _starter_works():
        if work.title == title:
            return work.work_id
    return None


def is_bundled_starter_work(work_id: str) -> bool:
    """Whether this work's exact bytes ship with the software.

    Work IDs are content hashes (a bundled classic carries its
    pinned sha256), so this names the work without decoding any
    book. It does import the bundled classics on first use, like
    every starter lookup, so callers ask only when the answer
    changes what they offer -- a record page, or a card whose
    copy is missing and was not removed; never on a launch path
    or for a book already held.
    """
    return any(work.work_id == work_id for work in _starter_works())


def restore_starter_work(node, work_id: str) -> bool:
    """Put one bundled starter work's bytes back, unsigned.

    Removing a book keeps its catalog record, so bringing a
    bundled classic back needs no new signature and signs no
    duplicate: the exact bytes that ship with the software are
    re-pinned under the record already here, and the earlier
    removal is lifted. Returns False when the work is not one of
    the bundled starter works (it then needs a source, or the
    file again). A work with no catalog record here is not
    restored either: bytes without a record would be a shelf
    entry nobody catalogued -- seeding the starter works is the
    explicit act for that.
    """
    if not node.records_for(work_id):
        return False
    for work in _starter_works():
        if work.work_id != work_id:
            continue
        # Only the book coming back is decoded, not every classic
        # listed before it.
        manifest, chunks = split_work(work.data)
        node.pending.pop(work_id, None)
        node.declined.discard(work_id)
        node.manifests[work_id] = manifest
        node.chunks.update(chunks)
        node.pinned.add(work_id)
        node._save()
        return True
    return False
