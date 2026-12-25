"""Read-only integrity audit of a volunteer's shelf (``doctor``).

The bad days are the point of this project, and the quietest bad day
is bit rot: a chunk flips a byte on disk, ``stats`` and ``list`` keep
looking fine, and the loss is discovered only when a reader asks for
the work — possibly after every other shelf that held it is gone.
``doctor`` is the check an operator can run on a schedule (or after a
crash, a disk scare, or restoring a backup) to learn whether the
shelf on disk is actually the shelf they think it is.

The audit is strictly read-only and works directly on the data
directory rather than constructing a :class:`~cypherlibrary.node.Node`:
loading a node creates the directory if missing, prunes and rewrites
the full-text index, silently drops chunks that no longer hash to
their name, and refuses to start at all on some corrupt state files.
An audit must do none of that — it reports what is there, including
the files a node would refuse or silently skip, and changes nothing.
It never deletes, repairs, pins, dials a peer, or rewrites state;
each finding carries a plain-language suggested next step and the
operator decides.

Checks: every state file present parses and its entries verify
(catalog records and collections by signature, manifests
structurally, fail-closed files such as the trust list, policy,
pledges, and key statements by their own parsers); every work with a
manifest assembles from its chunks and hashes to its work ID
(missing, corrupt, and wrong-size chunks distinguished from a
manifest that does not assemble into the work it names); pending
partials counted with their missing chunks; orphan chunks no
manifest references counted with their bytes; storage used against
the disk budget when one is given; expired peer announcements and
holder statements counted. Corrupt or hostile local state degrades
to a reported finding, never a traceback.

The audit hashes every held byte, streaming chunk files one at a
time, so memory stays bounded but a large shelf takes a while —
that is the price of actually checking, and the help text says so.
"""

from __future__ import annotations

import hashlib
import os
import stat
import time
from dataclasses import dataclass, field
from pathlib import Path

from .catalog import CatalogRecord, Collection
from .holders import HolderStatement
from .identity import load_identity_file
from .keystatements import KeyStatement
from .notes import SignedNote
from .peers import PeerAnnouncement
from .pledges import MAX_PLEDGE_FUTURE_SKEW, Pledge
from .policy import PinPolicy
from .statefile import MAX_STATE_FILE_BYTES, read_state_json
from .trust import TrustList, normalize_curator_key
from .work import IntegrityError, Manifest, is_hex, is_valid_work_id

PROBLEM = "problem"
WARNING = "warning"

# MAX_STATE_FILE_BYTES comes from statefile.py: doctor, repair, and
# the node itself apply the same cap, so an audit never blesses a
# file the shelf would refuse (or the reverse).
# Individual findings are listed up to a cap per check, then counted:
# a shelf with ten thousand broken works needs the count and a few
# examples, not ten thousand lines.
MAX_EXAMPLES = 20
_HASH_BLOCK = 1024 * 1024

# Files whose corruption stops a node from starting (fail closed, so
# operator choices are never silently dropped) vs files a node loads
# best-effort. Either way doctor reports; the suggestion differs.
_FAIL_CLOSED = {
    "trust.json": "deleting it means nobody is blocked",
    "policy.json": "deleting it means pin everything offered",
    "declined.json": ("deleting it means a sync you choose to run "
                      "may re-pin works you unpinned"),
    "pledges.json": "deleting it means no pledge binds this shelf",
    "key_statements.json": (
        "deleting it means no curator is treated as revoked or "
        "rotated until statements arrive again from a source you "
        "choose"
    ),
}
# Derived or personal state: losing it loses speed, bookmarks, or
# display settings,
# never books, so corruption is a warning rather than a problem.
_DERIVED = {"holdings.json", "fulltext_index.json", "render_cache.json",
            "reading.json", "drafts.json",
            "display.json", "reputation.json"}

# Top-level JSON shape each derived loader actually writes and
# reads. Every derived file holds an object except reading.json,
# whose writer saves the entries as one list (reading.py): a
# shape check that assumed an object there named every healthy
# shelf's own progress file damaged and "not being loaded" while
# the reader loaded it fine (hidden clients on 0.42.2).
_DERIVED_TOP_LEVEL = {"reading.json": list}


def _printable(text: object, limit: int = 120) -> str:
    """Untrusted strings (titles, names) reach the terminal: strip
    control characters so a hostile record cannot repaint the
    operator's screen, and bound the length."""
    cleaned = "".join(
        char if char.isprintable() else "?" for char in str(text)
    ).strip()
    return cleaned[:limit]


@dataclass
class KnownShelves:
    """Other shelves this shelf can actually name, from its own
    state: fresh (unexpired, signature-verified) peer announcements
    -- its own announcement excluded -- and, per work, the fresh
    announcements whose key also freshly claims to hold that work.

    This is the whole license doctor and repair have to mention a
    peer at all (hidden clients, 2026-12-18: a shelf with zero
    peers, network off by default and no living volunteer network
    in existence, was told to "sync from a peer that holds the
    work" -- advice nobody could follow, in English, over a book
    the window could have brought back from its own record page).
    A fresh announcement still proves no shelf is online now, so
    even a known peer is named as an announcement this shelf
    holds, never as a network standing by.
    """

    peers: list = field(default_factory=list)  # PeerAnnouncement
    holders: dict = field(default_factory=dict)  # work_id -> [peer]


def _known_from(peers: list, statements: list) -> KnownShelves:
    by_key = {peer.node_key: peer for peer in peers}
    holders: dict[str, list] = {}
    for statement in statements:
        peer = by_key.get(statement.node_key)
        if peer is None:
            continue  # a claim with no announced address is no source
        for work_id in statement.work_ids:
            holders.setdefault(work_id, []).append(peer)
    return KnownShelves(peers=list(peers), holders=holders)


def _own_node_key(path: Path) -> str:
    try:
        identity = load_identity_file(path / "node.key",
                                      tighten_permissions=False)
    except (OSError, ValueError):
        return ""
    return identity.public_key_hex if identity is not None else ""


def scan_known_shelves(path: str | Path, now: int) -> KnownShelves:
    """Known shelves straight from disk, silently: unreadable or
    unverified state names nobody (the audit that reports those
    files is doctor's own checks; repair reuses this scan)."""
    path = Path(path)
    own = _own_node_key(path)

    def entries(filename, build):
        try:
            data = read_state_json(path / filename)
        except (OSError, ValueError):
            return []
        found = []
        for item in data if isinstance(data, list) else []:
            try:
                entry = build(item)
                if entry.verify() and entry.is_fresh(now):
                    found.append(entry)
            except (TypeError, ValueError, AttributeError):
                continue
        return found

    peers = [peer for peer in entries("peers.json",
                                      PeerAnnouncement.from_dict)
             if peer.node_key != own]
    statements = entries("holder_statements.json",
                         HolderStatement.from_dict)
    return _known_from(peers, statements)


def _peer_label(peer) -> str:
    return (f"{_printable(peer.name)!r} "
            f"({_printable(peer.addresses[0]) if peer.addresses else '?'})")


def known_sync_clause(known: KnownShelves,
                      work_id: str | None = None) -> tuple[str, str]:
    """(English, Portuguese) sync option, or ("", "") when this
    shelf cannot name a source: for a work, only a fresh
    announcement whose key freshly claims that work counts; for
    the catalog in general, any fresh announcement. Syncing is
    always the reader's explicit choice, and an unexpired
    announcement never proves a shelf is online now."""
    peers = known.holders.get(work_id, []) if work_id else known.peers
    if not peers:
        return "", ""
    names = ", ".join(_peer_label(peer) for peer in peers[:3])
    more = f" and {len(peers) - 3} more" if len(peers) > 3 else ""
    mais = f" e mais {len(peers) - 3}" if len(peers) > 3 else ""
    claim = (" whose fresh holder statement claims this work"
             if work_id else "")
    alega = (" cuja declaração recente diz guardar esta obra"
             if work_id else "")
    return (
        f"this shelf does hold a fresh announcement from {names}"
        f"{more}{claim}; an unexpired announcement does not prove "
        f"that shelf is online now, but if you choose to turn the "
        f"network on, `sync-known` is the command that tries it",
        f"esta prateleira guarda um anúncio recente de {names}"
        f"{mais}{alega}; um anúncio não vencido não prova que "
        f"aquela prateleira esteja no ar agora, mas, se você "
        f"escolher ligar a rede, o comando que tenta é o sync-known",
    )


def _ships_with_liv(work_id: str) -> bool:
    # Local import, damaged works only: the bundled list is
    # megabytes of encoded books no healthy audit should pay for.
    try:
        from .starter import is_bundled_starter_work
        return is_bundled_starter_work(work_id)
    except Exception:
        return False


def work_way_back(work_id: str, known: KnownShelves, *,
                  has_record: bool = True, title: str = "",
                  unpin: bool = False) -> tuple[str, str]:
    """(English, Portuguese) real way back for one work, given
    what this shelf and this software actually offer today: a
    bundled book returns from its own record page with no
    network; any other book needs the original file added again
    (the same bytes are the same work, so adding repairs the
    copy) or a safety copy from before the damage (restoring
    brings that copy's shelf back into a new folder -- it does
    not merge into this one, and the advice says so). A peer is
    mentioned only when ``known`` can name one for this work."""
    sync_en, sync_pt = known_sync_clause(known, work_id)
    name_pt = f"“{title}”: " if title else ""
    if _ships_with_liv(work_id):
        if has_record:
            en = ("this book ships with LIV itself, so open its "
                  "record page in LIV and bring the whole copy back "
                  "there -- no network, nothing to download")
            pt = (f"{name_pt}este livro vem com o próprio LIV, então "
                  f"abra a ficha dele no LIV e traga a cópia inteira "
                  f"de volta por lá — sem rede e sem baixar nada")
        else:
            en = ("this book ships with LIV itself, but no catalog "
                  "record names it here; stocking the starter shelf "
                  "again (the window, or `commons seed`) brings its "
                  "record and bytes back with no network")
            pt = (f"{name_pt}este livro vem com o próprio LIV, mas "
                  f"nenhuma ficha nomeia ele aqui; abastecer a "
                  f"prateleira inicial de novo (pela janela, ou com "
                  f"commons seed) traz a ficha e o livro de volta, "
                  f"sem rede")
    else:
        en = ("if you still have the original file, add it again "
              "in LIV -- the same bytes are the same work, and "
              "adding them repairs this copy; a safety copy "
              "(backup) from before the damage also holds the book "
              "whole, and restoring one brings that copy's shelf "
              "back into a new folder (it does not merge into this "
              "shelf)")
        pt = (f"{name_pt}se você ainda tem o arquivo original, "
              f"adicione ele de novo no LIV — os mesmos bytes são a "
              f"mesma obra, e adicionar conserta esta cópia; uma "
              f"cópia de segurança de antes do dano também guarda "
              f"o livro inteiro, e restaurar uma traz a prateleira "
              f"daquela cópia numa pasta nova (ela não se mistura "
              f"nesta prateleira)")
        if not sync_en:
            en += ("; this shelf knows no other shelf holding it, "
                   "so without the file or a safety copy there is "
                   "nowhere here to bring it back from -- the "
                   "catalog record, your progress and your notes "
                   "stay")
            pt += ("; esta prateleira não conhece nenhuma outra "
                   "que guarde ele, então, sem o arquivo ou uma "
                   "cópia de segurança, não há de onde trazê-lo "
                   "aqui — a ficha, o seu progresso e as suas notas "
                   "ficam")
    if sync_en:
        en += f"; {sync_en}"
        pt += f"; {sync_pt}"
    if unpin:
        en += "; or unpin it if you no longer mean to keep it"
        pt += ("; ou tire ele dos guardados, se você não quer mais "
               "ficar com ele")
    return en, pt


def catalog_way_back(known: KnownShelves) -> tuple[str, str]:
    """(English, Portuguese) real way back for catalog material:
    a safety copy, a catalog bundle file the reader actually has
    (``import-catalog``), the starter shelf for bundled books --
    and a peer only when one is known."""
    sync_en, sync_pt = known_sync_clause(known)
    en = ("clean copies can come from a safety copy (backup) from "
          "before the damage, from a catalog bundle file you have "
          "(`import-catalog`), or, for books that ship with LIV, "
          "from stocking the starter shelf again")
    pt = ("cópias limpas podem vir de uma cópia de segurança de "
          "antes do dano, de um arquivo de catálogo que você tenha "
          "(import-catalog) ou, para os livros que vêm com o LIV, "
          "de abastecer a prateleira inicial de novo")
    if sync_en:
        return f"{en}; {sync_en}", f"{pt}; {sync_pt}"
    return (en + "; this shelf knows no other shelf to sync from",
            pt + "; esta prateleira não conhece nenhuma outra de "
                 "onde sincronizar")

@dataclass
class Finding:
    severity: str  # PROBLEM or WARNING
    check: str
    message: str
    suggestion: str
    # The same next step in plain Portuguese, for the summary a
    # person reads first; empty only for technical detail the
    # Portuguese summary covers as a group.
    suggestion_pt: str = ""

    def to_dict(self) -> dict:
        return {
            "severity": self.severity,
            "check": self.check,
            "message": self.message,
            "suggestion": self.suggestion,
            "suggestion_pt": self.suggestion_pt,
        }


@dataclass
class DoctorReport:
    data_dir: str
    findings: list[Finding] = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    @property
    def problems(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == PROBLEM]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == WARNING]

    @property
    def ok(self) -> bool:
        return not self.problems

    @property
    def exit_code(self) -> int:
        """1 when problems were found, 0 otherwise. Warnings alone
        exit 0: they describe waste or staleness (orphan chunks,
        expired announcements), not a shelf that is broken, and a
        scheduled check should not alarm on them. Scripts that care
        can read the counts from ``--json``."""
        return 1 if self.problems else 0

    def to_dict(self) -> dict:
        return {
            "data_dir": self.data_dir,
            "ok": self.ok,
            "problems": len(self.problems),
            "warnings": len(self.warnings),
            "summary": self.summary,
            "findings": [finding.to_dict() for finding in self.findings],
        }


class _Audit:
    def __init__(self, path: Path, max_storage_bytes: int | None,
                 now: int) -> None:
        self.path = path
        self.max_storage_bytes = max_storage_bytes
        self.now = now
        self.report = DoctorReport(data_dir=str(path))
        self._example_counts: dict[str, int] = {}
        self._suppressed: dict[str, int] = {}
        # Parsed state, filled in as checks run.
        self.records: list[CatalogRecord] = []
        self.collections: list[Collection] = []
        self.notes: list[SignedNote] = []
        self.manifests: dict[str, Manifest] = {}
        self.pending: dict[str, Manifest] = {}
        self.pinned: set[str] = set()
        self.known = KnownShelves()
        self.trust_list: TrustList | None = None
        self.key_statements: dict[str, KeyStatement] = {}
        # Chunk inventory: chunk ID -> file size on disk.
        self.chunk_files: dict[str, int] = {}
        # Chunk ID -> True when its bytes hash to its name.
        self.chunk_valid: dict[str, bool] = {}

    # -- findings ---------------------------------------------------
    def add(self, severity: str, check: str, message: str,
            suggestion: str, *, example: bool = False,
            suggestion_pt: str = "") -> None:
        if example:
            shown = self._example_counts.get(check, 0)
            if shown >= MAX_EXAMPLES:
                self._suppressed[check] = self._suppressed.get(check, 0) + 1
                return
            self._example_counts[check] = shown + 1
        self.report.findings.append(
            Finding(severity, check, message, suggestion,
                    suggestion_pt))

    def flush_suppressed(self) -> None:
        for check, count in sorted(self._suppressed.items()):
            self.report.findings.append(Finding(
                PROBLEM, check,
                f"and {count} more finding(s) of the same kind "
                f"(only the first {MAX_EXAMPLES} are listed)",
                "fix the listed ones first, then run doctor again "
                "to see the rest",
            ))

    def _state_way_back(self, filename: str) -> tuple[str, str]:
        """Real remedy for an unusable state file: a safety copy
        first, moving it aside second (the shelf then starts
        without what it held), a peer only when one is known."""
        sync_en, sync_pt = known_sync_clause(self.known)
        en = (f"restore {filename} from a safety copy (backup) "
              f"from before the damage, or keep the damaged file "
              f"moved aside and let the shelf start without what "
              f"it held -- books whose chunks are still on disk are "
              f"not lost by that")
        pt = (f"o arquivo {filename} não pôde ser lido: restaure "
              f"ele de uma cópia de segurança de antes do dano, ou "
              f"guarde o arquivo danificado de lado e deixe a "
              f"prateleira começar sem o que ele tinha — os livros "
              f"com blocos ainda no disco não se perdem com isso")
        if sync_en:
            return f"{en}; {sync_en}", f"{pt}; {sync_pt}"
        return (en + "; this shelf knows no other shelf to rebuild "
                     "it from",
                pt + "; esta prateleira não conhece nenhuma outra "
                     "de onde reconstruir ele")

    # -- state files --------------------------------------------------
    def read_state(self, filename: str):
        """Parsed JSON for a state file, or None when absent or
        unusable (a finding is recorded for the unusable case)."""
        file = self.path / filename
        # lexists: a dangling symlink is present-but-unreadable
        # state (for trust.json, the difference between "nobody is
        # blocked" and a shelf that refuses to start), not absence.
        if not os.path.lexists(file):
            return None
        severity = WARNING if filename in _DERIVED else PROBLEM
        try:
            size = file.lstat().st_size
        except OSError as error:
            self.add(severity, "state-file",
                     f"{filename} cannot be examined: {error}",
                     "check the file's permissions and the disk's health")
            return None
        if size > MAX_STATE_FILE_BYTES:
            way_en, way_pt = self._state_way_back(filename)
            self.add(severity, "state-file",
                     f"{filename} is {size} bytes, larger than any "
                     f"state file this shelf writes",
                     way_en, suggestion_pt=way_pt)
            return None
        try:
            return read_state_json(file)
        except (OSError, ValueError) as error:
            suggestion_pt = ""
            if filename in _FAIL_CLOSED:
                suggestion = (
                    f"the shelf refuses to start while this file is "
                    f"unreadable; fix it, restore a backup, or delete "
                    f"it ({_FAIL_CLOSED[filename]})"
                )
            elif filename == "drafts.json":
                suggestion = (
                    "no book is lost, but unpublished drafts in it "
                    "are not being loaded; restore it from a backup "
                    "if you have one, or keep a new draft to "
                    "replace it"
                )
            elif filename == "reading.json":
                # Never "delete it": opening LIV keeps the damaged
                # original aside and brings back the complete,
                # validated records before anything is written.
                suggestion = (
                    "no book is lost, but reading progress in it is "
                    "not being loaded; do not delete it -- open LIV "
                    "and it keeps the damaged original aside under "
                    "a dated reading.json.damaged- name, brings "
                    "back the complete records that still check "
                    "out, and says in the window what came back"
                )
                suggestion_pt = (
                    "nenhum livro se perdeu, mas o progresso de "
                    "leitura dele não está sendo carregado; não "
                    "apague o arquivo — abra o LIV e ele guarda o "
                    "original danificado de lado, com nome datado "
                    "reading.json.damaged-, traz de volta os "
                    "registros completos que ainda conferem e diz "
                    "na janela o que voltou"
                )
            elif filename in _DERIVED:
                suggestion = (
                    "this file is derived/personal state, so no book "
                    "is lost; deleting it is safe and it will be "
                    "rebuilt or restarted empty"
                )
            else:
                suggestion, suggestion_pt = \
                    self._state_way_back(filename)
            self.add(severity, "state-file",
                     f"{filename} is not readable JSON ({error}); "
                     f"whatever it held is not being loaded",
                     suggestion, suggestion_pt=suggestion_pt)
            return None

    def read_list(self, filename: str) -> list:
        before = len(self.report.findings)
        data = self.read_state(filename)
        if data is None:
            # A file holding the JSON value null parses cleanly
            # to None, which read_state cannot tell apart from
            # an absent file -- but the node loader calls that
            # file damaged while the doctor used to call it a
            # legitimate empty list, so a truncation to null
            # passed the very check meant to name it (hidden
            # clients on 0.40.11, tech F1). When the file exists
            # and no finding was recorded for it, it holds null
            # (or an empty value): name it like any other
            # non-list.
            if len(self.report.findings) == before \
                    and os.path.lexists(self.path / filename):
                severity = WARNING if filename in _DERIVED \
                    else PROBLEM
                way_en, way_pt = self._state_way_back(filename)
                self.add(severity, "state-file",
                         f"{filename} should hold a JSON list "
                         f"but does not",
                         way_en, suggestion_pt=way_pt)
            return []
        if not isinstance(data, list):
            severity = WARNING if filename in _DERIVED else PROBLEM
            way_en, way_pt = self._state_way_back(filename)
            self.add(severity, "state-file",
                     f"{filename} should hold a JSON list but does not",
                     way_en, suggestion_pt=way_pt)
            return []
        return data

    def _present_null(self, filename: str, before: int) -> bool:
        """True when a state file exists, parsed to the JSON value
        null, and no finding was recorded for it. ``read_state``
        returns None for null exactly as for an absent file, so a
        file truncated to ``null`` slipped past every check that
        only asks "is it None?" -- while the node's fail-closed
        loaders refuse to start on it (hidden clients on 0.40.13,
        tech F1: trust/policy/declined as null got a clean doctor
        report on a shelf that does not open)."""
        return len(self.report.findings) == before \
            and os.path.lexists(self.path / filename)

    def check_fail_closed_files(self) -> None:
        before = len(self.report.findings)
        trust = self.read_state("trust.json")
        if trust is None and self._present_null("trust.json", before):
            self.add(PROBLEM, "state-file",
                     "trust.json should hold a JSON object but "
                     "holds null; the shelf refuses to start",
                     "fix it, restore a backup, or delete it "
                     "(deleting it means nobody is blocked)")
        before = len(self.report.findings)
        policy = self.read_state("policy.json")
        if policy is None and self._present_null("policy.json", before):
            self.add(PROBLEM, "state-file",
                     "policy.json should hold a JSON object but "
                     "holds null; the shelf refuses to start",
                     "fix it, restore a backup, or delete it "
                     "(deleting it means pin everything offered)")
        if trust is not None:
            try:
                self.trust_list = TrustList.from_dict(trust)
            except (ValueError, TypeError) as error:
                self.add(PROBLEM, "state-file",
                         f"trust.json is not a valid blocklist ({error}); "
                         f"the shelf refuses to start",
                         "fix it, restore a backup, or delete it "
                         "(deleting it means nobody is blocked)")
        if policy is not None:
            try:
                PinPolicy.from_dict(policy)
            except (ValueError, TypeError) as error:
                self.add(PROBLEM, "state-file",
                         f"policy.json is not a valid pinning policy "
                         f"({error}); the shelf refuses to start",
                         "fix it, restore a backup, or delete it "
                         "(deleting it means pin everything offered)")
        before = len(self.report.findings)
        declined = self.read_state("declined.json")
        if declined is None and self._present_null(
                "declined.json", before):
            self.add(PROBLEM, "state-file",
                     "declined.json should hold a JSON list but "
                     "holds null; the shelf refuses to start",
                     "fix it, restore a backup, or delete it "
                     "(deleting it means a sync you choose to run "
                     "may re-pin works you unpinned)")
        if declined is not None:
            if not isinstance(declined, list):
                self.add(PROBLEM, "state-file",
                         "declined.json should hold a JSON list but "
                         "does not; the shelf refuses to start",
                         "fix it, restore a backup, or delete it "
                         "(deleting it means a sync you choose to run may "
                         "re-pin works "
                         "you unpinned)")
            else:
                bad = sum(1 for item in declined
                          if not is_valid_work_id(item))
                if bad:
                    self.add(PROBLEM, "state-file",
                             f"declined.json holds {bad} entr"
                             f"{'y' if bad == 1 else 'ies'} that are "
                             f"not work IDs; the shelf refuses to "
                             f"start rather than silently drop an "
                             f"unpin decision",
                             "fix it, restore a backup, or delete it "
                             "(deleting it means a sync you choose "
                             "to run may re-pin works "
                             "you unpinned)")
        # follows.json is fail-closed in the loader too (a
        # non-list, null included, refuses the start), but no
        # doctor check read it at all.
        follows = self.read_list("follows.json")
        bad_follows = 0
        for item in follows:
            try:
                normalize_curator_key(item)
            except (ValueError, TypeError):
                bad_follows += 1
        if bad_follows:
            self.add(PROBLEM, "state-file",
                     f"follows.json holds {bad_follows} entr"
                     f"{'y' if bad_follows == 1 else 'ies'} that "
                     f"are not curator keys; the shelf refuses "
                     f"to start",
                     "fix it, restore a backup, or delete it "
                     "(deleting it means following nobody)")
        pledges = self.read_list("pledges.json")
        expired_pledges = 0
        bad_pledges = 0
        for item in pledges:
            try:
                pledge = Pledge.from_dict(item)
                if pledge.pledged_at > self.now + MAX_PLEDGE_FUTURE_SKEW:
                    raise ValueError("pledge is dated in the future")
            except (ValueError, TypeError):
                bad_pledges += 1
                continue
            if not pledge.is_active(self.now):
                expired_pledges += 1
        if bad_pledges:
            self.add(PROBLEM, "state-file",
                     f"pledges.json holds {bad_pledges} malformed "
                     f"pledge(s); the shelf refuses to start",
                     "fix the file or restore a backup; deleting it "
                     "means no pledge binds this shelf")
        self.report.summary["pledges"] = len(pledges) - bad_pledges
        self.report.summary["pledges_expired"] = expired_pledges

        statements = self.read_list("key_statements.json")
        bad_statements = 0
        for item in statements:
            try:
                statement = KeyStatement.from_dict(item)
                if not statement.verify():
                    raise ValueError("signature does not verify")
                if not statement.is_timely(self.now):
                    raise ValueError("statement is future-dated")
            except (ValueError, TypeError, AttributeError):
                bad_statements += 1
                continue
            self.key_statements[statement.curator] = statement
        if bad_statements:
            self.add(PROBLEM, "state-file",
                     f"key_statements.json holds {bad_statements} "
                     f"statement(s) that do not verify or are future-dated; the shelf "
                     f"refuses to start",
                     "restore a backup; deleting the file means no "
                     "curator is treated as revoked or rotated until "
                     "statements arrive again from a source you "
                     "choose (a catalog bundle you import, or a sync "
                     "you run)",
                     suggestion_pt="um arquivo de decisões de "
                     "confiança (key_statements.json) não conferiu; "
                     "restaure ele de uma cópia de segurança antes de "
                     "apagar qualquer coisa — o detalhe técnico "
                     "abaixo nomeia o arquivo e a consequência")
        self.report.summary["key_statements"] = len(self.key_statements)

    def check_derived_files(self) -> None:
        for filename in sorted(_DERIVED):
            before = len(self.report.findings)
            data = self.read_state(filename)
            if data is None:
                # A file holding the JSON value null parses cleanly
                # to None, which read_state cannot tell apart from
                # an absent file -- but no derived loader loads
                # null as its shape, so a present file that produced
                # no finding and no data holds null: name it like
                # any other wrong shape (hidden clients on 0.40.13,
                # tech F1: holdings.json as null/[]/42 passed
                # silently).
                if len(self.report.findings) == before \
                        and os.path.lexists(self.path / filename):
                    self._derived_wrong_shape(filename)
                continue
            junk = self._derived_junk_entries(filename, data)
            if junk:
                self.add(WARNING, "state-file",
                         f"{filename} holds {junk} entr"
                         f"{'y' if junk == 1 else 'ies'} that "
                         f"{'does' if junk == 1 else 'do'} not "
                         f"have the shape this file's entries "
                         f"have; they are not being loaded",
                         "this file is derived/personal state, so "
                         "no book is lost; the entries named are "
                         "skipped on every load — restore the file "
                         "from a safety copy (backup) if what they "
                         "held matters, or leave them and the file "
                         "will be rewritten without them",
                         suggestion_pt=f"nenhum livro se perdeu: "
                         f"o arquivo {filename} guarda estado "
                         f"derivado/pessoal e as entradas nomeadas "
                         f"não estão sendo carregadas — restaure o "
                         f"arquivo de uma cópia de segurança se o "
                         f"que elas guardavam importa, ou deixe "
                         f"assim e elas somem na próxima gravação")
            expected = _DERIVED_TOP_LEVEL.get(filename, dict)
            if not isinstance(data, expected):
                # Each derived loader expects its own top-level
                # shape (an object for most; a list for reading
                # progress) and silently loads empty from anything
                # else: the file parses, so read_state alone never
                # names it, and the operator is told the shelf is
                # healthy while what the file held is not being
                # loaded.
                self._derived_wrong_shape(filename)

    @staticmethod
    def _derived_junk_entries(filename: str, data) -> int:
        """Entries inside a derived file that its own loader drops.

        The top-level shape check alone certified an object of
        junk as healthy (hidden clients on 0.41.0, tech F1):
        holdings.json / reading.json holding {"x": 123} passed
        with ok:true while every entry was being skipped on load.
        Only the two files whose entry shape is this check's own
        business are counted, and only entries that could never
        load (bad work ID, wrong value type, a reading entry its
        validator refuses) — expired holdings are normal wear,
        never counted here.
        """
        if filename == "holdings.json":
            if not isinstance(data, dict):
                return 0
            # Only values of the wrong type are counted: an entry
            # whose holders are not an object can never load. A
            # work ID the loader does not recognise, with an
            # object value, is accepted silently by the existing
            # shape contract (test_cycle_2312) and stays so.
            return sum(
                1 for holders in data.values()
                if not isinstance(holders, dict))
        if filename == "reading.json":
            from .reading import ReadingEntry

            # The file is a list of entries, each carrying its
            # own work ID (reading.py saves and loads exactly
            # that); the loader drops any item its validator
            # refuses, and so does this check.
            if not isinstance(data, list):
                return 0
            return sum(
                1 for entry in data
                if not isinstance(entry, dict)
                or ReadingEntry.from_dict(entry) is None)
        return 0

    def _derived_wrong_shape(self, filename: str) -> None:
        shape = ("list" if _DERIVED_TOP_LEVEL.get(filename) is list
                 else "object")
        self.add(WARNING, "state-file",
                 f"{filename} should hold a JSON {shape} but does "
                 f"not; whatever it held is not being loaded",
                 "this file is derived/personal state, so no book "
                 "is lost; deleting it is safe and it will be "
                 "rebuilt or restarted empty",
                 suggestion_pt=f"nenhum livro se perdeu: o "
                 f"arquivo {filename} guarda estado "
                 f"derivado/pessoal e pode ser apagado sem "
                 f"risco — ele será reconstruído ou recomeçará "
                 f"vazio")
        # The full-text index key is derived too, but it is not JSON:
        # an unusable one only means cached entries stop verifying
        # and are re-extracted, never that a book is lost.
        key_file = self.path / "fulltext_index.key"
        if key_file.is_symlink() or (key_file.exists()
                                     and not key_file.is_file()):
            self.add(WARNING, "state-file",
                     "fulltext_index.key is not a regular file; cached "
                     "full-text entries will not verify and will be "
                     "re-extracted",
                     "deleting it is safe; a fresh key is minted on "
                     "the next search that caches text")

    def check_keys(self) -> None:
        for filename, label in (("curator.key", "curator"),
                                ("node.key", "node")):
            file = self.path / filename
            try:
                # tighten_permissions=False: diagnosing must not
                # quietly fix the mode before reporting it below.
                # A dangling symlink counts as present and unusable,
                # not as no key at all.
                if load_identity_file(
                        file, tighten_permissions=False) is None:
                    continue
            except (OSError, ValueError):
                self.add(PROBLEM, "key-file",
                         f"{filename} is present but is not a usable "
                         f"{label} key",
                         f"restore it from your backup; without it "
                         f"this shelf cannot publish as the same "
                         f"{label} identity, and a new key is a new "
                         f"pseudonym")
                continue
            try:
                mode = file.lstat().st_mode
            except OSError:
                continue
            if os.name == "posix" and mode & 0o077:
                self.add(WARNING, "key-file",
                         f"{filename} is readable by other users on "
                         f"this machine (mode {mode & 0o777:03o})",
                         f"restrict it, e.g. chmod 600 {filename}; "
                         f"anyone holding it can publish as you")

    # -- catalog ------------------------------------------------------
    def check_catalog(self) -> None:
        malformed = invalid = 0
        examples: list[str] = []
        for item in self.read_list("records.json"):
            if not isinstance(item, dict):
                malformed += 1
                continue
            try:
                record = CatalogRecord.from_dict(item)
            except (TypeError, ValueError):
                malformed += 1
                continue
            try:
                verified = record.verify()
            except Exception:
                verified = False
            if not verified:
                invalid += 1
                title = _printable(item.get("title", ""))
                if title and len(examples) < 5:
                    examples.append(repr(title))
                continue
            self.records.append(record)
        if malformed:
            self.add(PROBLEM, "catalog",
                     f"records.json holds {malformed} malformed "
                     f"record(s) that cannot be read at all",
                     f"the readable records stay and the next save "
                     f"drops the malformed entries; "
                     f"{catalog_way_back(self.known)[0]}",
                     suggestion_pt="algumas fichas do catálogo não "
                     "puderam ser lidas; as legíveis ficam, e "
                     + catalog_way_back(self.known)[1])
        if invalid:
            shown = f" (e.g. {', '.join(examples)})" if examples else ""
            self.add(PROBLEM, "catalog",
                     f"{invalid} catalog record(s) no longer verify "
                     f"against their curator's signature{shown}; "
                     f"they are not loaded or served",
                     f"this means the file was edited or corrupted "
                     f"after signing; {catalog_way_back(self.known)[0]}; "
                     f"check the disk if it recurs",
                     suggestion_pt="algumas fichas não conferem mais "
                     "com a assinatura de quem publicou, então não são "
                     "usadas; " + catalog_way_back(self.known)[1]
                     + "; se acontecer de novo, confira o disco")
        self.report.summary["records"] = len(self.records)
        self.report.summary["records_invalid"] = malformed + invalid

        malformed = invalid = 0
        for item in self.read_list("collections.json"):
            if not isinstance(item, dict):
                malformed += 1
                continue
            try:
                collection = Collection.from_dict(item)
            except (TypeError, ValueError):
                malformed += 1
                continue
            try:
                verified = collection.verify()
            except Exception:
                verified = False
            if not verified:
                invalid += 1
                continue
            self.collections.append(collection)
        if malformed:
            self.add(PROBLEM, "catalog",
                     f"collections.json holds {malformed} malformed "
                     f"collection(s) that cannot be read at all",
                     f"the readable collections stay and the next "
                     f"save drops the malformed entries; "
                     f"{catalog_way_back(self.known)[0]}",
                     suggestion_pt="algumas coleções não puderam ser "
                     "lidas; as legíveis ficam, e "
                     + catalog_way_back(self.known)[1])
        if invalid:
            self.add(PROBLEM, "catalog",
                     f"{invalid} collection(s) no longer verify "
                     f"against their curator's signature; they are "
                     f"not loaded or served",
                     f"{catalog_way_back(self.known)[0]}; check the "
                     f"disk if it recurs",
                     suggestion_pt="algumas coleções não conferem mais "
                     "com a assinatura de quem publicou, então não são "
                     "usadas; " + catalog_way_back(self.known)[1]
                     + "; se acontecer de novo, confira o disco")
        self.report.summary["collections"] = len(self.collections)
        self.report.summary["collections_invalid"] = malformed + invalid

        # Signed notes (comments, reviews, likes) are catalog
        # material too, but no doctor check read notes.json at
        # all: a file truncated to null, or holding notes whose
        # signatures no longer verify, passed as a healthy shelf
        # while the shelf itself silently loaded none of them
        # (hidden clients on 0.40.13, tech F3). read_list names
        # the wrong shape (null included); here the entries
        # themselves are verified like records and collections.
        malformed = invalid = 0
        for item in self.read_list("notes.json"):
            if not isinstance(item, dict):
                malformed += 1
                continue
            try:
                note = SignedNote.from_dict(item)
            except (TypeError, ValueError, AttributeError):
                malformed += 1
                continue
            try:
                verified = note.verify()
            except Exception:
                verified = False
            if not verified:
                invalid += 1
                continue
            self.notes.append(note)
        if malformed:
            self.add(PROBLEM, "catalog",
                     f"notes.json holds {malformed} malformed "
                     f"note(s) that cannot be read at all",
                     f"the readable notes stay and the next save "
                     f"drops the malformed entries; "
                     f"{catalog_way_back(self.known)[0]}",
                     suggestion_pt="algumas notas assinadas não "
                     "puderam ser lidas; as legíveis ficam, e "
                     + catalog_way_back(self.known)[1])
        if invalid:
            self.add(PROBLEM, "catalog",
                     f"notes.json holds {invalid} signed note(s) "
                     f"that no longer verify "
                     f"against their curator's signature; they are "
                     f"not loaded or served",
                     f"this means the file was edited or corrupted "
                     f"after signing; {catalog_way_back(self.known)[0]}; "
                     f"check the disk if it recurs",
                     suggestion_pt="algumas notas não conferem mais "
                     "com a assinatura de quem publicou, então não são "
                     "usadas; " + catalog_way_back(self.known)[1]
                     + "; se acontecer de novo, confira o disco")
        self.report.summary["notes"] = len(self.notes)
        self.report.summary["notes_invalid"] = malformed + invalid

        # Material the shelf would refuse today (blocked or revoked
        # curator) still sitting in the files: harmless, dropped on
        # the next save, but worth saying out loud.
        refused = 0
        for record in self.records:
            if self.trust_list is not None and \
                    self.trust_list.is_blocked(record.curator):
                refused += 1
                continue
            statement = self.key_statements.get(record.curator)
            if statement is not None and \
                    not statement.accepts_material(record.created_at):
                refused += 1
        if refused:
            self.add(WARNING, "catalog",
                     f"{refused} record(s) on disk are from blocked "
                     f"or revoked/rotated curators and are not loaded",
                     "no action needed; the next save drops them")
        self.report.summary["records_refused"] = refused

    def check_manifests(self) -> None:
        for filename, target in (("manifests.json", self.manifests),
                                 ("pending.json", self.pending)):
            malformed = duplicates = 0
            for item in self.read_list(filename):
                try:
                    manifest = Manifest.from_dict(item)
                except (IntegrityError, TypeError, ValueError,
                        AttributeError):
                    malformed += 1
                    continue
                if manifest.work_id in target:
                    duplicates += 1
                target[manifest.work_id] = manifest
            if malformed:
                self.add(PROBLEM, "manifests",
                         f"{filename} holds {malformed} malformed "
                         f"manifest(s); those works cannot be "
                         f"assembled or fetched by chunk",
                         "restore the file from a safety copy "
                         "(backup) from before the damage, or add the "
                         "original files again in LIV, which rebuilds "
                         "a work's manifest from its own bytes"
                         + (f"; {known_sync_clause(self.known)[0]}"
                            if known_sync_clause(self.known)[0] else
                            "; this shelf knows no other shelf to "
                            "fetch them from"),
                         suggestion_pt="o mapa de blocos de alguma "
                         "obra (manifests/pending) não pôde ser lido: "
                         "restaure o arquivo de uma cópia de segurança "
                         "de antes do dano, ou adicione os arquivos "
                         "originais de novo no LIV, que refaz o mapa a "
                         "partir do próprio livro"
                         + (f"; {known_sync_clause(self.known)[1]}"
                            if known_sync_clause(self.known)[1] else
                            "; esta prateleira não conhece nenhuma "
                            "outra de onde buscar isso"))
            if duplicates:
                self.add(WARNING, "manifests",
                         f"{filename} lists {duplicates} work(s) more "
                         f"than once; only the last entry is used",
                         "no action needed; the next save rewrites "
                         "the file without duplicates")
        both = set(self.manifests) & set(self.pending)
        if both:
            self.add(WARNING, "manifests",
                     f"{len(both)} work(s) are listed as both held "
                     f"and pending; the held manifest wins",
                     "no action needed; the next save drops the "
                     "pending copies")
            for work_id in both:
                del self.pending[work_id]

        before = len(self.report.findings)
        pinned = self.read_state("pinned.json")
        if pinned is None and self._present_null("pinned.json", before):
            self.add(PROBLEM, "state-file",
                     "pinned.json should hold a JSON list but "
                     "holds null; no work counts as pinned",
                     "restore it from a backup; until then a sync "
                     "you choose to run may treat works you meant "
                     "to keep as unpinned")
        if pinned is not None:
            if not isinstance(pinned, list):
                self.add(PROBLEM, "state-file",
                         "pinned.json should hold a JSON list but "
                         "does not; no work counts as pinned",
                         "restore it from a backup; until then a sync "
                         "you choose to run may treat works you meant "
                         "to keep as unpinned")
            else:
                bad = 0
                for item in pinned:
                    if is_valid_work_id(item):
                        self.pinned.add(item)
                    else:
                        bad += 1
                if bad:
                    self.add(WARNING, "state-file",
                             f"pinned.json holds {bad} entr"
                             f"{'y' if bad == 1 else 'ies'} that are "
                             f"not work IDs; they are ignored",
                             "no action needed; the next save "
                             "rewrites the file without them")
        self.report.summary["works_pinned"] = len(self.pinned)

    def check_announcements(self) -> None:
        # Runs first: what this shelf can actually name decides
        # whether any later next step may mention another shelf
        # at all (see KnownShelves).
        own = _own_node_key(self.path)
        fresh_peers, fresh_statements = [], []
        expired = invalid = fresh = 0
        for item in self.read_list("peers.json"):
            try:
                announcement = PeerAnnouncement.from_dict(item)
                if not announcement.verify():
                    raise ValueError("signature does not verify")
            except (TypeError, ValueError, AttributeError):
                invalid += 1
                continue
            if announcement.is_fresh(self.now):
                fresh += 1
                if announcement.node_key != own:
                    fresh_peers.append(announcement)
            else:
                expired += 1
        if invalid:
            self.add(WARNING, "peers",
                     f"peers.json holds {invalid} announcement(s) "
                     f"that do not verify; they are ignored",
                     "no action needed; the next save drops these, "
                     "and no next step here treats an unverified "
                     "announcement as a shelf you could sync from")
        self.report.summary["peers_fresh"] = fresh
        self.report.summary["peers_expired"] = expired

        expired = invalid = fresh = 0
        for item in self.read_list("holder_statements.json"):
            try:
                statement = HolderStatement.from_dict(item)
                if not statement.verify():
                    raise ValueError("signature does not verify")
            except (TypeError, ValueError, AttributeError):
                invalid += 1
                continue
            if statement.is_fresh(self.now):
                fresh += 1
                fresh_statements.append(statement)
            else:
                expired += 1
        if invalid:
            self.add(WARNING, "holders",
                     f"holder_statements.json holds {invalid} "
                     f"statement(s) that do not verify; they are "
                     f"ignored",
                     "no action needed; the next save drops these")
        self.report.summary["holder_statements_fresh"] = fresh
        self.report.summary["holder_statements_expired"] = expired
        self.known = _known_from(fresh_peers, fresh_statements)
        self.report.summary["known_shelves_fresh"] = len(fresh_peers)

    # -- chunks and works ---------------------------------------------
    def inventory_chunks(self) -> None:
        chunk_dir = self.path / "chunks"
        stray = stray_bytes = 0
        if chunk_dir.is_symlink() or (os.path.lexists(chunk_dir)
                                      and not chunk_dir.is_dir()):
            # Never inventory through a link: the outside files
            # are not this shelf's chunks, and the node refuses to
            # start (and to save) while chunks/ is not a plain
            # directory, because its save-time prune would delete
            # 64-hex files in the target directory.
            self.add(PROBLEM, "chunks",
                     "the chunks path is "
                     + ("a symbolic link" if chunk_dir.is_symlink()
                        else "not a directory")
                     + ", not a plain chunks directory inside the "
                     "shelf; its contents were not counted as this "
                     "shelf's chunks",
                     "move it aside and restore the chunks "
                     "directory from a safety copy (backup); the "
                     "shelf refuses to start until then, and each "
                     "work left incomplete then has its own way back "
                     "below",
                     suggestion_pt="a pasta dos blocos dos livros não "
                     "é uma pasta comum desta prateleira: afaste ela "
                     "e restaure a pasta de uma cópia de segurança; "
                     "cada livro que ficar incompleto tem o caminho "
                     "de volta dele nomeado aqui")
        elif chunk_dir.is_dir():
            try:
                entries = list(chunk_dir.iterdir())
            except OSError as error:
                self.add(PROBLEM, "chunks",
                         f"the chunks directory cannot be listed: "
                         f"{error}",
                         "check permissions and the disk's health; "
                         "without it no held work can be served")
                entries = []
            for entry in entries:
                try:
                    # lstat: a chunk symlink to an outside file is
                    # stray, not a chunk this shelf holds.
                    info = entry.lstat()
                    if not stat.S_ISREG(info.st_mode):
                        stray += 1
                        continue
                    size = info.st_size
                except OSError:
                    stray += 1
                    continue
                if is_hex(entry.name, 64):
                    self.chunk_files[entry.name] = size
                else:
                    stray += 1
                    stray_bytes += size
        elif self.manifests or self.pending:
            self.add(PROBLEM, "chunks",
                     "the chunks directory is missing, but manifests "
                     "say this shelf holds works",
                     "restore the chunks directory from a safety "
                     "copy (backup) if you have one; each work below "
                     "then names its own real way back (its record "
                     "page for a book that ships with LIV, the "
                     "original file added again for any other)",
                     suggestion_pt="a pasta dos blocos dos livros está "
                     "faltando: restaure ela de uma cópia de "
                     "segurança, se você tiver uma; cada livro abaixo "
                     "nomeia o caminho de volta real dele")
        if stray:
            self.add(WARNING, "chunks",
                     f"{stray} file(s) in the chunks directory are "
                     f"not chunks ({stray_bytes} bytes) and are "
                     f"ignored by the shelf",
                     "move them elsewhere if they are yours; "
                     "doctor never deletes anything")
        self.report.summary["chunk_files"] = len(self.chunk_files)
        self.report.summary["chunk_bytes_on_disk"] = sum(
            self.chunk_files.values())

    def _hash_chunk(self, chunk_id: str, work_hasher=None) -> bool:
        """Stream one chunk file, checking it hashes to its name and
        optionally feeding its bytes to a work hasher. The verdict
        is cached; the bytes still stream for each work that needs
        them, so memory stays at one block."""
        chunk_hasher = hashlib.sha256()
        try:
            with open(self.path / "chunks" / chunk_id, "rb") as handle:
                while True:
                    block = handle.read(_HASH_BLOCK)
                    if not block:
                        break
                    chunk_hasher.update(block)
                    if work_hasher is not None:
                        work_hasher.update(block)
        except OSError:
            self.chunk_valid[chunk_id] = False
            return False
        valid = chunk_hasher.hexdigest() == chunk_id
        self.chunk_valid[chunk_id] = valid
        return valid

    def _title_for(self, work_id: str) -> str:
        for record in self.records:
            if record.work_id == work_id:
                title = _printable(record.title)
                if title:
                    return f"{title!r} ({work_id})"
        return work_id

    def _plain_title(self, work_id: str) -> str:
        for record in self.records:
            if record.work_id == work_id:
                return _printable(record.title)
        return ""

    def _work_way(self, work_id: str, **kwargs) -> tuple[str, str]:
        return work_way_back(
            work_id, self.known,
            has_record=bool(self._plain_title(work_id)
                            or any(r.work_id == work_id
                                   for r in self.records)),
            title=self._plain_title(work_id), **kwargs)

    def check_works(self) -> None:
        held_complete = 0
        referenced: set[str] = set()
        for manifest in self.manifests.values():
            referenced.update(manifest.chunk_ids)
        for manifest in self.pending.values():
            referenced.update(manifest.chunk_ids)

        for work_id in sorted(self.manifests):
            manifest = self.manifests[work_id]
            missing = corrupt = wrong_size = 0
            work_hasher = hashlib.sha256()
            for index, chunk_id in enumerate(manifest.chunk_ids):
                if chunk_id not in self.chunk_files:
                    missing += 1
                    continue
                if self.chunk_files[chunk_id] != \
                        manifest.expected_chunk_length(index):
                    wrong_size += 1
                if not self._hash_chunk(chunk_id, work_hasher):
                    corrupt += 1
            pinned_note = " This work is pinned here." \
                if work_id in self.pinned else ""
            if missing or corrupt or wrong_size:
                parts = []
                if missing:
                    parts.append(f"{missing} chunk(s) missing")
                if corrupt:
                    parts.append(f"{corrupt} chunk(s) corrupt "
                                 f"(bytes no longer hash to their name)")
                if wrong_size:
                    parts.append(f"{wrong_size} chunk(s) the wrong size")
                self.add(
                    PROBLEM, "works",
                    f"{self._title_for(work_id)} cannot be assembled: "
                    f"{', '.join(parts)} of {manifest.chunk_count}."
                    f"{pinned_note}",
                    self._work_way(work_id)[0],
                    example=True,
                    suggestion_pt=self._work_way(work_id)[1],
                )
                continue
            if f"cl1-{work_hasher.hexdigest()}" != work_id:
                self.add(
                    PROBLEM, "works",
                    f"{self._title_for(work_id)}: every chunk is "
                    f"present and intact, but together they do not "
                    f"hash to the work ID — the manifest does not "
                    f"describe this work.{pinned_note}",
                    "the map of blocks does not describe this "
                    "book, so nothing here is served as it; "
                    + self._work_way(work_id)[0],
                    example=True,
                    suggestion_pt="o mapa de blocos não descreve "
                    "este livro, então nada aqui é servido como se "
                    "fosse ele; " + self._work_way(work_id)[1],
                )
                continue
            held_complete += 1

        # Pinned works with no manifest at all: the shelf promised
        # to keep something it cannot even describe.
        for work_id in sorted(self.pinned - set(self.manifests)
                              - set(self.pending)):
            self.add(
                PROBLEM, "works",
                f"{self._title_for(work_id)} is pinned here but has "
                f"no manifest on this shelf, so nothing of it is held",
                self._work_way(work_id, unpin=True)[0],
                example=True,
                suggestion_pt=self._work_way(work_id, unpin=True)[1],
            )

        # Records whose signed size/Merkle claims disagree with the
        # manifest on disk: one of the two is not about this copy.
        mismatched = 0
        for record in self.records:
            manifest = self.manifests.get(record.work_id)
            if manifest is None:
                continue
            if record.size != manifest.size or \
                    record.chunk_count != manifest.chunk_count or \
                    (record.merkle_root and
                     record.merkle_root != manifest.merkle_root):
                mismatched += 1
        if mismatched:
            self.add(WARNING, "works",
                     f"{mismatched} catalog record(s) describe a "
                     f"different size or chunk layout than the "
                     f"manifest held here for the same work ID",
                     f"the work bytes themselves are verified "
                     f"against the work ID either way; "
                     f"{catalog_way_back(self.known)[0]}",
                     suggestion_pt="alguma ficha descreve um tamanho "
                     "diferente do livro guardado aqui; o livro em si "
                     "continua conferido pela impressão digital dele, "
                     "e " + catalog_way_back(self.known)[1])

        known = {record.work_id for record in self.records}
        manifest_only = [work_id for work_id in self.manifests
                         if work_id not in known]
        if manifest_only:
            self.add(WARNING, "works",
                     f"{len(manifest_only)} held work(s) have a "
                     f"manifest but no catalog record, so readers "
                     f"cannot find them by search",
                     catalog_way_back(self.known)[0],
                     suggestion_pt="algum livro guardado aqui não tem "
                     "ficha, então a busca não acha ele; "
                     + catalog_way_back(self.known)[1])
        catalog_only = [work_id for work_id in known
                        if work_id not in self.manifests
                        and work_id not in self.pending]
        self.report.summary["works_held_complete"] = held_complete
        self.report.summary["works_with_manifest"] = len(self.manifests)
        self.report.summary["works_catalog_only"] = len(catalog_only)

        # Pending partials: normal resumable state, reported with
        # what is still missing; corrupt pending chunks are the
        # only surprise worth a warning.
        pending_rows = []
        corrupt_pending = 0
        for work_id in sorted(self.pending):
            manifest = self.pending[work_id]
            have = missing = 0
            for chunk_id in set(manifest.chunk_ids):
                if chunk_id not in self.chunk_files:
                    missing += 1
                elif self._hash_chunk(chunk_id):
                    have += 1
                else:
                    corrupt_pending += 1
                    missing += 1
            pending_rows.append({
                "work_id": work_id,
                "chunks_have": have,
                "chunks_missing": missing,
                "chunks_total": len(set(manifest.chunk_ids)),
            })
        if corrupt_pending:
            self.add(WARNING, "pending",
                     f"{corrupt_pending} chunk(s) kept for pending "
                     f"works are corrupt and will be fetched again",
                     "the damaged pieces are never served; each "
                     "pending work still needs a real source -- the "
                     "original file added again, a safety copy, or "
                     "its record page when it ships with LIV"
                     + ("; this shelf does hold a fresh "
                        "announcement from a shelf claiming some of "
                        "them, and `sync-known` is the command that "
                        "tries it if you choose to turn the network "
                        "on -- an unexpired announcement does not "
                        "prove it is online now"
                        if any(self.known.holders.get(row["work_id"])
                               for row in pending_rows) else
                        "; this shelf knows no other shelf holding "
                        "them"),
                     suggestion_pt="pedaços danificados de obras "
                     "incompletas nunca são servidos; cada obra "
                     "incompleta ainda precisa de uma fonte real — o "
                     "arquivo original de novo, uma cópia de "
                     "segurança, ou a ficha dela, quando ela vem com "
                     "o LIV"
                     + ("; esta prateleira guarda anúncio recente "
                        "de uma prateleira que diz guardar alguma "
                        "delas, e o sync-known tenta, se você escolher "
                        "ligar a rede — sem provar que ela esteja no "
                        "ar agora"
                        if any(self.known.holders.get(row["work_id"])
                                  for row in pending_rows) else
                        "; esta prateleira não conhece nenhuma outra "
                        "que guarde elas"))
        self.report.summary["works_pending"] = len(pending_rows)
        self.report.summary["pending"] = pending_rows

        # Orphans: intact chunks nothing references. They cost disk
        # and prove nothing; a corrupt unreferenced chunk is just
        # waste too, counted with them.
        orphan_count = orphan_bytes = corrupt_orphans = 0
        for chunk_id, size in self.chunk_files.items():
            if chunk_id in referenced:
                continue
            orphan_count += 1
            orphan_bytes += size
            if not self._hash_chunk(chunk_id):
                corrupt_orphans += 1
        if orphan_count:
            corrupt_note = f", {corrupt_orphans} of them corrupt" \
                if corrupt_orphans else ""
            self.add(WARNING, "chunks",
                     f"{orphan_count} chunk(s) on disk "
                     f"({orphan_bytes} bytes{corrupt_note}) are not "
                     f"referenced by any held or pending work",
                     "they are leftovers (an unpin, a replaced "
                     "manifest, a restored backup); the shelf "
                     "ignores them, and doctor never deletes — "
                     "remove them by hand only if you are sure no "
                     "backup manifest needs them")
        self.report.summary["orphan_chunks"] = orphan_count
        self.report.summary["orphan_bytes"] = orphan_bytes
        self.report.summary["corrupt_chunks"] = sum(
            1 for valid in self.chunk_valid.values() if not valid)

        if self.max_storage_bytes is not None:
            used = sum(self.chunk_files.values())
            self.report.summary["storage_budget_bytes"] = \
                self.max_storage_bytes
            if used > self.max_storage_bytes:
                self.add(WARNING, "storage",
                         f"chunks on disk use {used} bytes, over the "
                         f"{self.max_storage_bytes}-byte budget; "
                         f"a sync you choose to run will skip new "
                         f"works until space frees",
                         "unpin works you no longer mean to keep, or "
                         "raise the budget (--max-storage-mb)")

    def run(self) -> DoctorReport:
        if not self.path.is_dir():
            self.add(PROBLEM, "shelf",
                     f"no shelf directory at {self.path}",
                     "check --data; doctor audits an existing shelf "
                     "and never creates one",
                     suggestion_pt="não há prateleira nesta pasta: "
                     "confira o caminho (--data); esta conferência "
                     "olha uma prateleira que existe e nunca cria "
                     "uma")
            return self.report
        try:
            self.check_announcements()
            self.check_fail_closed_files()
            self.check_derived_files()
            self.check_keys()
            self.check_catalog()
            self.check_manifests()
            self.inventory_chunks()
            self.check_works()
        except Exception as error:  # audit must report, not crash
            self.add(PROBLEM, "doctor",
                     f"the audit itself hit an unexpected error "
                     f"({type(error).__name__}: "
                     f"{_printable(error)}); findings above may be "
                     f"incomplete",
                     "keep a copy of this shelf as it is and report "
                     "the error; do not delete state to make it go "
                     "away")
        self.flush_suppressed()
        return self.report


def audit_shelf(path: str | Path,
                max_storage_bytes: int | None = None,
                now: int | None = None) -> DoctorReport:
    """Audit the shelf at ``path`` read-only and return the report.

    ``max_storage_bytes`` is the operator's disk budget when one is
    in force (the CLI passes ``--max-storage-mb``); without it the
    storage check reports usage only. ``now`` overrides the clock
    for expiry counts (tests).
    """
    return _Audit(Path(path), max_storage_bytes,
                  int(time.time()) if now is None else now).run()


def _portuguese_first(report: DoctorReport) -> list[str]:
    """What a person reads first, in plain Portuguese -- the same
    convention restoring adopted: the verdict, what the network
    state really is, and every real next step, before any English
    technical detail. A damaged book is named with the way back
    this shelf actually offers; no step here can name a shelf
    this one does not know (see KnownShelves)."""
    summary = report.summary
    lines = [f"Conferência da prateleira em {report.data_dir} "
             f"(só leitura; nada foi mudado)"]
    if summary:
        lines.append(
            f"{summary.get('works_held_complete', 0)} de "
            f"{summary.get('works_with_manifest', 0)} obra(s) "
            f"guardadas aqui estão inteiras e conferidas bloco a "
            f"bloco; {len(report.problems)} problema(s) e "
            f"{len(report.warnings)} aviso(s) no total.")
        known = summary.get("known_shelves_fresh", 0)
        if known:
            lines.append(
                f"Rede: esta prateleira guarda anúncio recente de "
                f"{known} outra(s) prateleira(s). Um anúncio não "
                f"vencido não prova que estejam no ar agora, e "
                f"sincronizar é sempre escolha sua — nada aqui "
                f"ligou a rede.")
        else:
            lines.append(
                "Rede: esta prateleira não conhece nenhuma outra "
                "prateleira com anúncio recente, então nenhum "
                "passo abaixo manda você sincronizar com quem não "
                "existe. Os caminhos nomeados são os reais: a ficha "
                "do livro que vem com o LIV, o arquivo original de "
                "novo, ou uma cópia de segurança sua.")
    if not report.findings:
        lines.append("Tudo certo: nenhum problema, nenhum aviso. "
                     "Cada livro guardado aqui monta inteiro e "
                     "confere, e as assinaturas do catálogo também.")
        return lines
    steps: list[str] = []
    for finding in report.findings:
        if finding.suggestion_pt and \
                finding.suggestion_pt not in steps:
            steps.append(finding.suggestion_pt)
    if steps:
        lines.append("O que fazer:")
        lines.extend(f"  - {step}" for step in steps)
    rest = [f for f in report.findings if not f.suggestion_pt]
    if rest:
        lines.append(
            f"Os outros {len(rest)} achado(s) estão no detalhe "
            f"técnico abaixo, cada um com o arquivo e o próximo "
            f"passo nomeados; antes de apagar qualquer coisa, faça "
            f"uma cópia de segurança — esta conferência nunca apaga "
            f"nada.")
    if report.problems:
        lines.append("Código de saída 1: há problema nomeado acima "
                     "(0 seria prateleira sem problema; aviso "
                     "sozinho não quer dizer prateleira quebrada).")
    else:
        lines.append("Código de saída 0: só avisos, e aviso sozinho "
                     "não quer dizer prateleira quebrada.")
    return lines


def format_report(report: DoctorReport) -> str:
    """Plain-language rendering for the terminal: Portuguese
    first, English technical detail after. All untrusted strings
    were sanitized when findings were built."""
    summary = report.summary
    lines = _portuguese_first(report)
    lines += ["", "Detalhe técnico, em inglês, para quem for "
                   "investigar:",
              f"Doctor audit of {report.data_dir} (read-only; "
              f"nothing was changed)"]
    if summary:
        lines.append(
            f"  records: {summary.get('records', 0)}"
            f"  collections: {summary.get('collections', 0)}"
            f"  works held complete: "
            f"{summary.get('works_held_complete', 0)}"
            f"/{summary.get('works_with_manifest', 0)}"
            f"  pinned: {summary.get('works_pinned', 0)}"
            f"  pending: {summary.get('works_pending', 0)}"
            f"  catalog-only: {summary.get('works_catalog_only', 0)}"
        )
        lines.append(
            f"  chunks on disk: {summary.get('chunk_files', 0)}"
            f" ({summary.get('chunk_bytes_on_disk', 0)} bytes)"
            f"  orphan chunks: {summary.get('orphan_chunks', 0)}"
            f" ({summary.get('orphan_bytes', 0)} bytes)"
            f"  peers fresh/expired: {summary.get('peers_fresh', 0)}"
            f"/{summary.get('peers_expired', 0)}"
            f"  holder statements fresh/expired: "
            f"{summary.get('holder_statements_fresh', 0)}"
            f"/{summary.get('holder_statements_expired', 0)}"
        )
        for row in summary.get("pending", []):
            lines.append(
                f"  pending {row['work_id']}: "
                f"{row['chunks_have']}/{row['chunks_total']} chunks "
                f"here, {row['chunks_missing']} still missing"
            )
    if not report.findings:
        lines.append("OK: no problems or warnings. Every held work "
                     "assembles and verifies, and the catalog "
                     "signatures check out.")
        return "\n".join(lines)
    for finding in report.findings:
        label = "PROBLEM" if finding.severity == PROBLEM else "warning"
        lines.append(f"{label} [{finding.check}] {finding.message}")
        lines.append(f"  next step: {finding.suggestion}")
    lines.append(
        f"Result: {len(report.problems)} problem(s), "
        f"{len(report.warnings)} warning(s)."
        + ("" if report.problems else
           " Warnings alone do not mean the shelf is broken.")
    )
    return "\n".join(lines)
