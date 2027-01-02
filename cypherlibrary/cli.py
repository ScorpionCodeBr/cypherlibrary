"""Command-line interface: add, search, get, list, sync, serve.

Examples:
    python3 -m cypherlibrary.cli --data ./shelf add book.pdf \
        --title "Some Title" --author "Some Author" --year 1911 \
        --language en --license "Public domain"
    python3 -m cypherlibrary.cli --data ./shelf search "some title"
    python3 -m cypherlibrary.cli --data ./shelf get cl1-<hash> --out book.pdf
    python3 -m cypherlibrary.cli --data ./shelf sync http://peer.example:8788
    python3 -m cypherlibrary.cli --data ./shelf serve --port 8788

The curator key is created on first use and stored in the data
directory (``curator.key``, hex). It identifies your catalog records
pseudonymously; guard it like a diary key. Reading and searching never
need it.
"""

from __future__ import annotations

import argparse
import datetime
import difflib
import errno
import json
import os
import re
import shlex
import stat
import tempfile
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
from pathlib import Path
from typing import TYPE_CHECKING

from . import __version__

if TYPE_CHECKING:
    from .backup import BackupError, create_backup, restore_backup
    from .bulk import BulkError, apply_bulk_import, plan_bulk_import
    from .bundle import (
        BundleError,
        DEFAULT_MAX_ITEMS_PER_CURATOR_PER_IMPORT,
        DEFAULT_MAX_NEW_CURATORS_PER_IMPORT,
        DEFAULT_MAX_NEW_CURATOR_ITEMS_PER_IMPORT,
        DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_IMPORT,
        MAX_BUNDLE_BYTES,
        export_bundle,
        import_bundle,
    )
    from .catalog import (
        MAX_YEAR,
        MIN_YEAR,
        future_year_note,
        parse_typed_year,
        year_signing_problem,
    )
    from .classics import (
        LANGUAGE_NAMES,
        check_classics,
        classics_as_dicts,
        publish_classics,
    )
    from .commons import (
        CommonsError,
        MAX_COMMONS_BYTES,
        adopt_commons,
        build_commons,
        verify_commons,
    )
    from .doctor import audit_shelf, format_report
    from .drill import KNOWN_SCENARIOS, format_drill_report, run_drills
    from .fetchlist import (
        FetchListError,
        MAX_LIST_BYTES,
        apply_fetch_list,
        parse_fetch_list,
    )
    from .formatcheck import ClaimedFormatError, check_claimed_format, non_book_kind
    from .holepunch import PunchError, run_punch_probe
    from .httpserver import display_url
    from .identity import (
        Identity,
        load_identity_file,
        load_or_create_identity_file,
        pseudonym_for,
    )
    from .keystatements import (
        KIND_REVOKE,
        MAX_REASON_LENGTH,
        revoke_statement,
        rotate_statement,
    )
    from .metadata import (
        MetadataError,
        extract_epub_metadata,
        extract_pdf_metadata,
        placeholder_words,
    )
    from .node import (
        DEFAULT_MAX_FETCH_BYTES_PER_SYNC,
        DEFAULT_MAX_ITEMS_PER_CURATOR_PER_SYNC,
        DEFAULT_MAX_NEW_CURATORS_PER_SYNC,
        DEFAULT_MAX_NEW_CURATOR_ITEMS_PER_SYNC,
        DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_SYNC,
        Node,
    )
    from .peers import (
        DirectoryError,
        MAX_DIRECTORY_BYTES,
        announce,
        import_directory,
        is_valid_peer_address,
        publish_directory,
        serialize_directory,
    )
    from .policy import PinPolicy
    from .portmap import (
        PortMapError,
        gateway_from_description,
        map_port,
        map_port_natpmp,
        map_port_pcp,
        unmap_port,
        unmap_port_natpmp,
        unmap_port_pcp,
    )
    from .punchinvite import (
        MAX_INVITE_BYTES,
        PunchInviteError,
        counterpart_expiry,
        create_invite,
        create_reply_invite,
        parse_invite,
        write_invite_file,
    )
    from .punchtransport import PunchTransportError, run_punch_serve, run_punch_sync
    from .ratelimit import RateLimiter
    from .reachability import assess_address, probe_address
    from .relay import Relay, RelayClient, RelayError, make_relay_server
    from .rendezvous import (
        RendezvousError,
        RendezvousStore,
        create_presence,
        fetch_introductions_report,
        lookup_presence,
        make_rendezvous_server,
        post_introduction,
        post_presence,
        seal_introduction,
    )
    from .release_check import check_release_manifest, load_manifest_file
    from .repair import format_repair_report, repair_shelf
    from .search import (MIN_CURATOR_PREFIX, SearchFilters, partial_search,
                         query_expansions)
    from .socks import parse_proxy
    from .starter import seed_starter
    from .stun import StunError, discover_reflexive_address
    from .tls import (
        TlsConfigError,
        certificate_fingerprint,
        client_context,
        ensure_self_signed,
    )
    from .trust import (
        BlocklistError,
        MAX_BLOCKLIST_BYTES,
        normalize_curator_key,
        parse_blocklist,
        sign_blocklist,
    )
    from .work import IntegrityError

def serve_reader(node, host, port, **kwargs):
    """Lazy wrapper: the reader (and its book extractors) loads only
    when the read command actually runs, not on every launch."""
    from .reader import serve_reader as _serve_reader
    return _serve_reader(node, host, port, **kwargs)

# Heavy command modules load on first command, not on launch:
# importing them all (node, sync, NAT, TLS, drills...) made even
# ``--version`` take many seconds on a shared CPU, which reads as a
# hung program. ``main`` loads them after the --version fast path;
# module __getattr__ resolves a name for outside importers too.
_LAZY_NAMES = {
    'BackupError': 'backup',
    'create_backup': 'backup',
    'restore_backup': 'backup',
    'BulkError': 'bulk',
    'apply_bulk_import': 'bulk',
    'plan_bulk_import': 'bulk',
    'MAX_LIST_BYTES': 'fetchlist',
    'FetchListError': 'fetchlist',
    'apply_fetch_list': 'fetchlist',
    'parse_fetch_list': 'fetchlist',
    'DEFAULT_MAX_ITEMS_PER_CURATOR_PER_IMPORT': 'bundle',
    'DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_IMPORT': 'bundle',
    'DEFAULT_MAX_NEW_CURATOR_ITEMS_PER_IMPORT': 'bundle',
    'DEFAULT_MAX_NEW_CURATORS_PER_IMPORT': 'bundle',
    'MAX_BUNDLE_BYTES': 'bundle',
    'BundleError': 'bundle',
    'export_bundle': 'bundle',
    'import_bundle': 'bundle',
    'LANGUAGE_NAMES': 'classics',
    'check_classics': 'classics',
    'classics_as_dicts': 'classics',
    'publish_classics': 'classics',
    'MAX_COMMONS_BYTES': 'commons',
    'CommonsError': 'commons',
    'adopt_commons': 'commons',
    'build_commons': 'commons',
    'verify_commons': 'commons',
    'audit_shelf': 'doctor',
    'format_report': 'doctor',
    'KNOWN_SCENARIOS': 'drill',
    'format_drill_report': 'drill',
    'run_drills': 'drill',
    'check_release_manifest': 'release_check',
    'load_manifest_file': 'release_check',
    'display_url': 'httpserver',
    'Identity': 'identity',
    'load_identity_file': 'identity',
    'load_or_create_identity_file': 'identity',
    'pseudonym_for': 'identity',
    'KIND_REVOKE': 'keystatements',
    'MAX_REASON_LENGTH': 'keystatements',
    'revoke_statement': 'keystatements',
    'rotate_statement': 'keystatements',
    'ClaimedFormatError': 'formatcheck',
    'check_claimed_format': 'formatcheck',
    'non_book_kind': 'formatcheck',
    'MetadataError': 'metadata',
    'extract_epub_metadata': 'metadata',
    'extract_pdf_metadata': 'metadata',
    'placeholder_words': 'metadata',
    'MIN_YEAR': 'catalog',
    'MAX_YEAR': 'catalog',
    'year_signing_problem': 'catalog',
    'future_year_note': 'catalog',
    'parse_typed_year': 'catalog',
    'DEFAULT_MAX_FETCH_BYTES_PER_SYNC': 'node',
    'DEFAULT_MAX_ITEMS_PER_CURATOR_PER_SYNC': 'node',
    'DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_SYNC': 'node',
    'DEFAULT_MAX_NEW_CURATOR_ITEMS_PER_SYNC': 'node',
    'DEFAULT_MAX_NEW_CURATORS_PER_SYNC': 'node',
    'Node': 'node',
    'MAX_DIRECTORY_BYTES': 'peers',
    'DirectoryError': 'peers',
    'announce': 'peers',
    'import_directory': 'peers',
    'is_valid_peer_address': 'peers',
    'publish_directory': 'peers',
    'serialize_directory': 'peers',
    'PinPolicy': 'policy',
    'PortMapError': 'portmap',
    'gateway_from_description': 'portmap',
    'map_port': 'portmap',
    'map_port_natpmp': 'portmap',
    'map_port_pcp': 'portmap',
    'unmap_port': 'portmap',
    'unmap_port_natpmp': 'portmap',
    'unmap_port_pcp': 'portmap',
    'RateLimiter': 'ratelimit',
    'Relay': 'relay',
    'RelayClient': 'relay',
    'RelayError': 'relay',
    'make_relay_server': 'relay',
    'MIN_CURATOR_PREFIX': 'search',
    'SearchFilters': 'search',
    'partial_search': 'search',
    'query_expansions': 'search',
    'seed_starter': 'starter',
    'parse_proxy': 'socks',
    'PunchError': 'holepunch',
    'run_punch_probe': 'holepunch',
    'MAX_INVITE_BYTES': 'punchinvite',
    'PunchInviteError': 'punchinvite',
    'counterpart_expiry': 'punchinvite',
    'create_invite': 'punchinvite',
    'create_reply_invite': 'punchinvite',
    'parse_invite': 'punchinvite',
    'write_invite_file': 'punchinvite',
    'PunchTransportError': 'punchtransport',
    'run_punch_serve': 'punchtransport',
    'run_punch_sync': 'punchtransport',
    'StunError': 'stun',
    'discover_reflexive_address': 'stun',
    'TlsConfigError': 'tls',
    'certificate_fingerprint': 'tls',
    'client_context': 'tls',
    'ensure_self_signed': 'tls',
    'MAX_BLOCKLIST_BYTES': 'trust',
    'BlocklistError': 'trust',
    'normalize_curator_key': 'trust',
    'parse_blocklist': 'trust',
    'sign_blocklist': 'trust',
    'assess_address': 'reachability',
    'probe_address': 'reachability',
    'RendezvousError': 'rendezvous',
    'RendezvousStore': 'rendezvous',
    'create_presence': 'rendezvous',
    'fetch_introductions_report': 'rendezvous',
    'lookup_presence': 'rendezvous',
    'make_rendezvous_server': 'rendezvous',
    'post_introduction': 'rendezvous',
    'post_presence': 'rendezvous',
    'seal_introduction': 'rendezvous',
    'format_repair_report': 'repair',
    'repair_shelf': 'repair',
    'IntegrityError': 'work',
    'work_id_for': 'work',
}
# Declared cap on a terminal search query, in characters -- the
# same 500 the reader applies to a typed query. Longer queries
# are cut to this length and the cut is announced, never silent.
MAX_CLI_QUERY_LENGTH = 500

_HEAVY_LOADED = False


def _load_modules(modules) -> None:
    """Load only the given heavy modules and bind their lazy names.

    Selective loading (0.42.0): the old behaviour loaded every heavy
    module for every command, and inside the .pyz each module costs
    a zip read, so even ``list`` paid for port mapping, relays and
    hole punching. A command now pays only for what it uses; the
    full load remains available through ``_load_heavy`` for callers
    that genuinely need everything. Names already bound (a test or
    embedder may have substituted ``cli.<name>``) are never
    clobbered, exactly as the full load behaved."""
    import importlib

    wanted = set(modules)
    if not wanted:
        return
    loaded = {}
    for name, module in _LAZY_NAMES.items():
        if module not in wanted or name in globals():
            continue
        if module not in loaded:
            loaded[module] = importlib.import_module(
                f".{module}", __package__)
        globals()[name] = getattr(loaded[module], name)


def _load_names(*names: str) -> None:
    """Load only the modules that provide ``names``."""
    _load_modules({_LAZY_NAMES[name] for name in names
                   if name in _LAZY_NAMES})


def _load_heavy() -> None:
    global _HEAVY_LOADED, webbrowser
    if _HEAVY_LOADED:
        return
    import webbrowser as _webbrowser

    # Never clobber a name already bound (a test or embedder may
    # have substituted cli.<name> before the first command ran).
    if "webbrowser" not in globals():
        webbrowser = _webbrowser
    _load_modules(set(_LAZY_NAMES.values()))
    _HEAVY_LOADED = True


# Which heavy modules each command's handler actually names, beyond
# the shelf itself (``node`` is loaded for every command that opens
# one). Commands absent here open a shelf and use only node methods.
_COMMAND_MODULES = {
    "add": ("catalog", "formatcheck", "metadata", "work"),
    "add-many": ("bulk",),
    "fetch-list": ("fetchlist",),
    "search": ("search",),
    "get": ("work",),
    "sync": ("peers", "work"),
    "sync-known": ("work",),
    "export-catalog": ("bundle",),
    "import-catalog": ("bundle",),
    "policy": ("policy",),
    "trust": ("identity", "trust"),
    "key": ("identity", "keystatements", "trust"),
    "collection": ("identity",),
    "follow": ("identity",),
    "export-directory": ("identity", "peers"),
    "import-directory": ("peers",),
    "announce": ("peers", "reachability"),
    "check-address": ("reachability",),
    "reflexive-address": ("stun",),
    "punch-probe": ("holepunch",),
    "punch-invite": ("identity", "punchinvite"),
    "rendezvous-announce": ("rendezvous",),
    "rendezvous-introduce": ("identity", "punchinvite", "rendezvous"),
    "rendezvous-fetch": ("identity", "punchinvite", "rendezvous"),
    "punch-serve": ("holepunch", "identity", "punchtransport"),
    "punch-sync": ("holepunch", "identity", "punchtransport", "work"),
    "map-port": ("portmap",),
    "unmap-port": ("portmap",),
    "serve": ("ratelimit", "relay", "tls"),
    "commons": ("classics", "commons", "starter"),
}

# Commands that answer without opening a shelf: they return before
# the node is built, so they do not pay for ``node`` either.
_NO_SHELF_MODULES = {
    "relay-serve": ("relay", "tls"),
    "rendezvous-serve": ("rendezvous", "tls"),
    "rendezvous-lookup": ("identity", "rendezvous"),
    "check-release": ("release_check",),
    "drill": ("drill",),
    "punch-invite-check": ("identity", "punchinvite"),
    "doctor": ("doctor",),
    "repair": ("repair",),
    "backup": ("backup",),
    "restore": ("backup", "doctor"),
}


def _load_for_command(args) -> None:
    """Selective load for one parsed command (see _load_modules)."""
    import webbrowser as _webbrowser

    if "webbrowser" not in globals():
        globals()["webbrowser"] = _webbrowser
    command = getattr(args, "command", None)
    if command in _NO_SHELF_MODULES:
        _load_modules(_NO_SHELF_MODULES[command])
        return
    if command == "commons" and getattr(
            args, "commons_command", None) == "verify":
        _load_modules(("commons",))
        return
    _load_modules(("node",) + _COMMAND_MODULES.get(command, ()))


def __getattr__(name):
    if name in _LAZY_NAMES:
        _load_names(name)
        return globals()[name]
    if name == "webbrowser":
        import webbrowser as _webbrowser
        globals()["webbrowser"] = _webbrowser
        return _webbrowser
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _load_or_create_identity(
    data_dir: Path, filename: str = "curator.key", label: str = "curator"
) -> Identity:
    _load_names("Identity", "load_or_create_identity_file")  # usable without main()
    key_file = data_dir / filename
    try:
        identity, created = load_or_create_identity_file(key_file)
    except (OSError, ValueError) as error:
        # A planted link or damaged key refuses the command with a
        # named reason, never a traceback and never a fresh key
        # minted over the old pseudonym. Portuguese first (M1-2):
        # this refusal used to be English only, with no word about
        # the way out -- the file is damaged or unusable, it was
        # left untouched, and deleting it (after a copy, if the
        # pseudonym matters) lets a fresh identity be created.
        print(f"Recusado: a chave {filename} desta prateleira "
              f"está danificada ou não pode ser usada, então "
              f"nada foi assinado nem guardado. O arquivo ficou "
              f"intocado — nenhuma identidade nova foi criada "
              f"por cima dele. Se você não precisa do nome "
              f"antigo, apague {filename} (faça uma cópia antes, "
              f"se ele pode importar) e rode o comando de novo: "
              f"uma identidade nova será criada.",
              file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        print(f"Refused: cannot use {filename}: {error}",
              file=sys.stderr)
        raise SystemExit(1) from error
    if created:
        print(f"Criei uma identidade nova para esta prateleira: "
              f"{identity.pseudonym} — a chave fica guardada em "
              f"{key_file}, só nesta máquina.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Created {label} identity {identity.pseudonym} "
              f"(key in {key_file})")
    return identity


def _printable(text: str) -> str:
    """Untrusted names (a directory's, a peer's, a record's) reach
    the terminal: strip control characters so a hostile file cannot
    repaint the operator's screen with escape sequences. Unicode
    spaces and the zero-width joiner/non-joiner stay: they are
    ordinary typography, not controls. Defense in depth — catalog
    validation already refuses these characters at ingest, but a
    shelf written by an older version may still hold them."""
    return "".join(
        char if char.isprintable()
        or unicodedata.category(char) == "Zs"
        or char in "\u200c\u200d" else "?" for char in text)


_STATS_STATE_SHAPES = {
    # filename -> (type the loader expects, what it holds, in words)
    "notes.json": (list, "as notas assinadas"),
    "holdings.json": (dict, "o mapa de quem guarda cada obra"),
    # reading.json is a list: ReadingState saves its entries as
    # one JSON list (reading.py). Expecting an object here named
    # every healthy shelf's own progress file damaged (hidden
    # clients on 0.42.2, hurried extra finding).
    "reading.json": (list, "o seu progresso de leitura"),
}


def _damaged_stats_state_files(data_dir) -> list:
    """State files ``stats`` would otherwise read as zero in
    silence (hidden clients on 0.42.0, tech F3-4 residual): a
    present notes/holdings/reading file holding JSON ``null``, the
    wrong top-level shape, or unparseable bytes loads empty in
    every loader, so the counts came out 0 with no word that
    anything was lost. Returns [(filename, what_it_holds)] for each
    damaged file, reading at most a bounded prefix — this is a
    naming check, not an audit (``doctor`` is the audit)."""
    damaged = []
    base = Path(data_dir)
    for filename, (shape, holds) in _STATS_STATE_SHAPES.items():
        path = base / filename
        try:
            if path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size > 64 * 1024 * 1024:
                damaged.append((filename, holds))
                continue
            data = json.loads(path.read_bytes())
        except (OSError, ValueError):
            damaged.append((filename, holds))
            continue
        if not isinstance(data, shape):
            damaged.append((filename, holds))
    return damaged


def _year_words(year: int | None) -> str:
    """A record's year as a person reads it: -44 is 44 BC, never a
    bare minus sign a reader has to decode.  No year (and the year 0
    an older door let through) says nothing."""
    if not year:
        return ""
    return f"{-year} BC" if year < 0 else str(year)


def _typed_year_arg(text: str) -> int:
    """One --year as a person types it: "44 a.C." and -44 alike,
    the window's identical reading (catalog.parse_typed_year), so
    the terminal and the window are one product.  Anything that is
    not one year is refused by name, never guessed."""
    _load_names("parse_typed_year")
    year = parse_typed_year(text)
    if year is None:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not one year; write it like 1881, "
            "44 BC, or -44")
    return year


def _read_input_file(path: str, cap: int | None = None) -> bytes:
    """Read a file the operator named, at most ``cap + 1`` bytes.

    The open is non-blocking and the descriptor must be a plain
    regular file before anything is read: a FIFO planted at the
    named path used to hang the command forever, and a device such
    as /dev/zero would be read without end. A symlink to a regular
    file is followed — the operator named that file — but what it
    points at must still be a regular file. Raises OSError with a
    named reason; callers report it instead of a traceback.
    """
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise OSError(
                f"{path} is not a regular file; refusing to read it")
        chunks = []
        remaining = None if cap is None else cap + 1
        while remaining is None or remaining > 0:
            chunk = os.read(
                descriptor,
                1024 * 1024 if remaining is None
                else min(1024 * 1024, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            if remaining is not None:
                remaining -= len(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _write_output_file(path: str, data: bytes) -> None:
    """Write ``data`` to a file the operator named.

    Overwriting a plain regular file stays allowed (re-exporting
    over last week's bundle is ordinary), but the write never
    follows a symlink: a link planted at the output name — say
    ``bundle.json`` pointing at the curator key — used to be
    followed and its target destroyed, and a FIFO there hung the
    command forever. The open itself carries O_NOFOLLOW/O_NONBLOCK
    and the descriptor is checked regular before truncation, so
    swapping the path between a check and the open gains nothing.
    Raises OSError with a named reason.
    """
    flags = (os.O_WRONLY | os.O_CREAT
             | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    try:
        descriptor = os.open(path, flags, 0o666)
    except OSError as error:
        if Path(path).is_symlink():
            raise OSError(
                f"{path} is a symbolic link; refusing to write "
                f"through it — name the real destination or "
                f"remove the link") from error
        raise
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise OSError(
                f"{path} is not a regular file; refusing to "
                f"write to it")
        os.ftruncate(descriptor, 0)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = -1
            handle.write(data)
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _date_of(timestamp: int) -> str:
    return datetime.datetime.fromtimestamp(
        timestamp, datetime.timezone.utc).date().isoformat()


def _until_timestamp(text: str) -> int:
    """A pledge expiry date (YYYY-MM-DD) as the end of that day UTC,
    so 'until 2027-01-01' keeps the pledge through that date."""
    day = datetime.date.fromisoformat(text)
    moment = datetime.datetime(
        day.year, day.month, day.day, 23, 59, 59,
        tzinfo=datetime.timezone.utc)
    return int(moment.timestamp())


def _checked_proxy(spec):
    """None for no proxy, a ProxyConfig, or False after printing why
    the operator's --proxy value is refused (before anything dials)."""
    _load_names("parse_proxy")  # usable without main()
    if spec is None:
        return None
    try:
        return parse_proxy(spec)
    except ValueError as error:
        print(f"Refused --proxy: {error}", file=sys.stderr)
        return False


def _read_punch_invite(path):
    """The verified invite at ``path``, or None after printing why
    it is refused. Reading dials nothing; only the explicit
    punch-serve/punch-sync that follows sends a datagram, and a
    refused invite means none is sent. The token is never printed."""
    _load_names("MAX_INVITE_BYTES", "PunchInviteError", "parse_invite")  # usable without main()
    try:
        raw = _read_input_file(path, MAX_INVITE_BYTES)
        return parse_invite(raw)
    except (PunchInviteError, OSError) as error:
        print(f"Refused punch invite {path}: {error}",
              file=sys.stderr)
        return None


def _invite_expiry_text(invite) -> str:
    moment = datetime.datetime.fromtimestamp(
        invite.expires_at, datetime.timezone.utc)
    return moment.strftime("%Y-%m-%d %H:%M UTC")


def _invite_time_text(timestamp: int) -> str:
    moment = datetime.datetime.fromtimestamp(
        timestamp, datetime.timezone.utc)
    return moment.strftime("%Y-%m-%d %H:%M:%S UTC")


def _remaining_text(seconds: int) -> str:
    """A validity window left, in the two largest units that apply,
    so 'about 1 hour 5 minutes' reads at a glance; the caller also
    prints the exact second count."""
    seconds = max(0, seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return (f"{hours} hour{'s' if hours != 1 else ''} "
                f"{minutes} minute{'s' if minutes != 1 else ''}")
    if minutes:
        return (f"{minutes} minute{'s' if minutes != 1 else ''} "
                f"{secs} second{'s' if secs != 1 else ''}")
    return f"{secs} second{'s' if secs != 1 else ''}"


def _checked_expect_inviter(spec: str) -> str:
    """The normalized --expect-inviter value, or ValueError.

    Same convention as ``search --curator``: the full 64-hex key or
    its first 8+ hex characters, case-insensitive — a prefix is a
    typing shortcut for a key the operator already knows from
    elsewhere, never a way to discover one."""
    _load_names("MIN_CURATOR_PREFIX")  # usable without main()
    expected = spec.strip().lower()
    if (len(expected) < MIN_CURATOR_PREFIX or len(expected) > 64
            or any(char not in "0123456789abcdef"
                   for char in expected)):
        raise ValueError(
            "--expect-inviter must be a curator public key or its "
            f"first {MIN_CURATOR_PREFIX}+ hex characters")
    return expected


def _print_inviter_mismatch(expected, invite, path, tail) -> None:
    """The shared --expect-inviter refusal: what was expected
    versus the full actual inviter key, then the caller's
    consequence (``tail``). The token is never printed. Used by
    punch-invite-check (not ok) and punch-sync (not dialed), so
    the two cannot drift apart on what a mismatch means."""
    _load_names("pseudonym_for")  # usable without main()
    print(f"Punch invite inviter mismatch: expected "
          f"inviter {expected}, but {path} was "
          f"signed by {pseudonym_for(invite.inviter)} "
          f"({invite.inviter}). {tail}", file=sys.stderr)


def _add_proxy_argument(parser, what: str) -> None:
    """The shared --proxy flag: same wording everywhere it appears,
    so the fail-closed promise reads identically for sync,
    fetch-list, and check-address."""
    parser.add_argument(
        "--proxy", default=None, metavar="socks5://HOST:PORT",
        help=f"route every {what} connection through this SOCKS5 "
             "proxy (e.g. an anonymity network's local client) "
             "instead of dialing directly; hostnames are resolved "
             "by the proxy, so .onion addresses work, and if the "
             "proxy fails nothing is dialed directly",
    )


def _add_paging_arguments(parser, noun: str, walk: str,
                          default=100) -> None:
    """The shared --limit/--offset pair for CLI listings: one page
    of 100 by default (the reader page size), 0 for all remaining,
    same wording everywhere it appears. ``default`` is
    argparse.SUPPRESS only where a parent parser already carries
    the pair (reputation), so the subparser cannot reset a value
    given before the subcommand."""
    parser.add_argument(
        "--limit", type=int, default=default,
        help=f"show at most this many {noun} (default 100; "
             f"0 shows all remaining {noun})")
    parser.add_argument(
        "--offset", type=int,
        default=0 if default == 100 else default,
        help=f"skip this many {noun} before showing (default 0); "
             f"combine with --limit to walk {walk}")


def _paging_refused(args, command: str, noun: str,
                    limit_attr: str = "limit",
                    offset_attr: str = "offset",
                    limit_flag: str = "--limit",
                    offset_flag: str = "--offset") -> bool:
    """True (after printing why) when the limit/offset pair is
    negative: refused like search's --limit, exit 2 at the call
    site. The flag names differ only for health's pledge warnings,
    which page independently of its shown works."""
    if getattr(args, limit_attr) < 0:
        _refused_pt(
            f"A opção {limit_flag} do comando {command} não pode "
            "ser negativa (0 mostra tudo o que resta); nada foi "
            "listado.",
            f"Invalid {command} option: {limit_flag} must not be "
            f"negative (0 shows all remaining {noun})")
        return True
    if getattr(args, offset_attr) < 0:
        _refused_pt(
            f"A opção {offset_flag} do comando {command} não pode "
            "ser negativa; nada foi listado.",
            f"Invalid {command} option: {offset_flag} must not be "
            "negative")
        return True
    return False


def _refused_pt(sentence: str, detail: str) -> None:
    """A refusal a person at the terminal can read: Portuguese
    first, saying what happened and that nothing was done, then
    the original English as the labelled technical detail -- the
    house pattern, applied to the refusals that used to arrive
    in English only (hidden clients on 0.41.0, tech F3)."""
    print(sentence, file=sys.stderr)
    print("Detalhe técnico, em inglês, para quem for "
          "investigar:", file=sys.stderr)
    print(detail, file=sys.stderr)


def _pt_lead(sentence: str) -> None:
    """A listing's first line, in Portuguese, saying what the
    listing shows; the original English lines follow unchanged
    under their label, exactly as ``stats`` and ``doctor`` lead
    (hidden clients on 0.42.3, tech F1: the listing family --
    health, trust list, peers, holders, notes, pledges, keys,
    collections, policy, reputation -- spoke English only, so a
    reader of Portuguese only could not read the screens of
    everyday operation)."""
    print(sentence)
    print("Detalhe técnico, em inglês, para quem for "
          "investigar:")


def _page_of(ordered, args, limit_attr: str = "limit",
             offset_attr: str = "offset"):
    """The requested slice of an already-ordered listing."""
    limit = getattr(args, limit_attr)
    offset = getattr(args, offset_attr)
    if limit == 0:
        return ordered[offset:]
    return ordered[offset:offset + limit]


def _print_page_note(args, shown: int, total: int, noun: str,
                     command: str, remaining_noun: str = "",
                     limit_flag: str = "--limit",
                     offset_flag: str = "--offset",
                     offset_attr: str = "offset") -> None:
    """State which slice a partial page shows of the total and how
    to reach the rest; a page that is the whole listing stays
    quiet, exactly as the listing always read."""
    offset = getattr(args, offset_attr)
    first = offset + 1
    last = offset + shown
    if first > 1 or last < total:
        note = f"Showing {first}–{last} of {total} {noun}."
        if last < total:
            note += (f" Run '{command} {offset_flag} {last}' to see "
                     f"the next page, or '{command} {limit_flag} 0' "
                     f"for all remaining {remaining_noun or noun}.")
        print(note)


def _checked_tls_ca(spec):
    """None for system trust, the CA path, or False after printing why
    the operator's --tls-ca value is refused (before anything dials)."""
    _load_names("TlsConfigError", "client_context")  # usable without main()
    if spec is None:
        return None
    try:
        client_context(spec)
    except TlsConfigError as error:
        print(f"Refused --tls-ca: {error}", file=sys.stderr)
        return False
    return spec


def _reader_url(host: str, port: int) -> str:
    """The address to show/open for a reader bound to ``host``."""
    _load_names("display_url")  # usable without main()
    return display_url(host, port)


def _startup_bind_error(what: str, already: str, host: str, port: int,
                        scheme: str, error: BaseException) -> int:
    """Report a failed ``read``/``serve`` bind without a traceback.

    The likeliest cause by far is the same command already running
    in another terminal, so say that first, with the address that
    probably already works and a concrete alternative port.
    """
    _load_names("display_url")  # usable without main()
    url = display_url(host, port, scheme)
    suggested = port + 1 if 0 < port < 65535 else 8789
    if isinstance(error, OSError) and error.errno == errno.EADDRINUSE:
        # Portuguese first, like the rest of the terminal since
        # 0.40.11 (hidden clients on 0.40.11, hurried F3: this
        # answer came only in English). ``already`` names what
        # is probably running, in English, inside the detail.
        print(f"A porta {port} já está em uso — provavelmente o "
              f"LIV já está aberto em {url}. Abra esse endereço, "
              f"ou inicie este em outra porta com "
              f"--port {suggested}.", file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        print(f"Port {port} is already in use — {already} at {url}. "
              f"Open that address, or start this one on another "
              f"port with --port {suggested}.", file=sys.stderr)
    else:
        print(f"Não consegui iniciar em {url}: confira --host e "
              f"--port (por exemplo --port {suggested}) e tente "
              f"de novo.", file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        print(f"Cannot start {what} at {url}: {error}. Check "
              f"--host and --port (for example --port {suggested}) "
              "and try again.", file=sys.stderr)
    return 1


def _print_deferred_hint(report: dict) -> None:
    deferred = report.get("deferred_new_curator_items", 0)
    if deferred:
        print(
            f"{deferred} record(s)/collection(s) from curator keys "
            "this shelf had never seen were deferred by the "
            "fresh-key budget (not stored, not fetched). Sync again "
            "to admit the next slice of a catalog you trust, raise "
            "--max-new-curators-per-sync / "
            "--max-new-curator-items-per-sync, or block keys you "
            "do not want with 'trust block'.")
    deferred = report.get("deferred_curator_items", 0)
    if deferred:
        print(
            f"{deferred} record(s)/collection(s) were deferred by "
            "the per-curator budget: one curator key may add only "
            "so many new items in a single sync, known or not "
            "(not stored, not fetched). Sync again to admit the "
            "next slice of a catalog you trust, raise "
            "--max-items-per-curator-per-sync, or block a curator "
            "you do not want with 'trust block'.")
    deferred = report.get("deferred_fetch_works", 0)
    if deferred:
        print(
            f"{deferred} work(s) ({report.get('deferred_fetch_bytes', 0)} "
            "byte(s) still missing) were deferred by the per-sync "
            "fetch-byte budget: one sync downloads only so many new "
            "chunk bytes, however many works it admits (records "
            "kept, nothing fetched for them). Sync again to fetch "
            "the next slice of a catalog you trust, or raise "
            "--max-fetch-mb-per-sync (-1 = no limit).")
    deferred = report.get("deferred_verification_items", 0)
    if deferred:
        print(
            f"{deferred} signed entr(ies) were deferred by the "
            "signature-verification budget: one sync checks only so "
            "many new signatures, so a peer offering a huge or "
            "forged catalog cannot keep this shelf busy for minutes "
            "(nothing deferred was stored or fetched, and its "
            "signature was not judged). Sync again to check the next "
            "slice of a catalog you trust -- what already landed "
            "costs nothing to recognise -- raise "
            "--max-signature-verifications-per-sync, or block a "
            "curator whose forgeries are spending the budget with "
            "'trust block'.")


def _print_import_deferred_hint(report: dict) -> None:
    deferred = report.get("deferred_new_curator_items", 0)
    if deferred:
        print(
            f"{deferred} record(s)/collection(s) from curator keys "
            "this shelf had never seen were deferred by the "
            "fresh-key import budget (not stored; their manifests "
            "were not kept either). Import the same file again to "
            "admit the next slice of a catalog you trust, raise "
            "--max-new-curators / --max-new-curator-items on "
            "import-catalog, or block keys you do not want with "
            "'trust block'.")
    deferred = report.get("deferred_curator_items", 0)
    if deferred:
        print(
            f"{deferred} record(s)/collection(s) were deferred by "
            "the per-curator import budget: one curator key may "
            "add only so many new items in a single import, known "
            "or not (not stored; their manifests were not kept "
            "either). Import the same file again to admit the "
            "next slice of a catalog you trust, raise "
            "--max-items-per-curator on import-catalog, or block "
            "a curator you do not want with 'trust block'.")
    deferred = report.get("deferred_verification_items", 0)
    if deferred:
        print(
            f"{deferred} signed entr(ies) in this file were deferred "
            "by the signature-verification budget: one import checks "
            "only so many new signatures, so a huge or forged bundle "
            "cannot keep this shelf busy for minutes (nothing "
            "deferred was stored, its manifests were not kept, and "
            "its signature was not judged). Import the same file "
            "again to check the next slice of a catalog you trust -- "
            "what already landed costs nothing to recognise -- raise "
            "--max-signature-verifications on import-catalog, or "
            "block a curator whose forgeries are spending the budget "
            "with 'trust block'.")


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that suggests the closest command on a typo.

    A non-technical operator who types ``serach`` should be told about
    ``search`` instead of only seeing the full usage wall. The suggestion
    is derived from the choices argparse itself lists in the error, so
    it covers top-level and nested subcommands alike and can never
    suggest a command that does not exist.
    """

    def error(self, message: str) -> None:  # noqa: D102 - argparse hook
        match = re.search(
            r"invalid choice: '([^']+)' \(choose from ([^)]+)\)", message)
        suggestion = ""
        if match:
            typed = match.group(1)
            choices = [c.strip().strip("'\"")
                       for c in match.group(2).split(",")]
            close = difflib.get_close_matches(typed, choices, n=1,
                                              cutoff=0.6)
            if close:
                message += f"\nDid you mean '{close[0]}'?"
                suggestion = close[0]
        # Portuguese first (M1-2, hidden clients 2026-12-24): a
        # mistyped command used to meet only the stock argparse
        # wall in English, with any suggestion buried at its end.
        # The plain line and the suggestion lead; the stock text
        # follows under its label, unchanged, so the exit code and
        # the usage line scripts may read stay exactly argparse's.
        print("Esse comando não foi entendido — confira a "
              "grafia e tente de novo. Nada foi feito.",
              file=sys.stderr)
        if suggestion:
            print(f"Você quis dizer '{suggestion}'?",
                  file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        super().error(message)

    def format_help(self) -> str:  # noqa: D102 - argparse hook
        # The help text itself is argparse's stock English (option
        # names are technical and stay as they are); a Portuguese
        # frame leads it so a Portuguese-only operator knows what
        # they are looking at and where the reading door is.
        return ("Ajuda do LIV: os nomes de comandos e opções "
                "abaixo ficam em inglês técnico, como o programa "
                "os aceita. Quem só quer ler não precisa de "
                "comando nenhum — rode o LIV sem comando e ele "
                "abre o leitor.\n\n"
                "Comandos mais usados, em português:\n"
                "  (sem comando) ou read — abre o leitor para ler "
                "os seus livros.\n"
                "  commons seed — baixa o acervo inicial de "
                "clássicos em português para a sua prateleira.\n"
                "  search <palavra> — procura uma obra pelo "
                "título, pelo autor ou por uma frase dentro dos "
                "livros guardados.\n"
                "  list — mostra as obras da sua prateleira.\n"
                "  stats — mostra quantas obras e quanto espaço "
                "a sua prateleira tem.\n"
                "  doctor — confere se está tudo íntegro na sua "
                "prateleira, sem mudar nada.\n"
                "A lista completa, em inglês técnico, vem a "
                "seguir.\n\n" + super().format_help())


def _main_impl(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if list(argv) == ["--version"]:
        print(f"cypherlibrary {__version__}")
        raise SystemExit(0)  # same contract as argparse --version
    # The parser itself names only the catalog year bounds and the
    # drill scenarios; everything else loads per command, after
    # parsing, so --help and a refused command stay fast too.
    _load_modules(("catalog",))
    parser = _Parser(
        prog="cypherlibrary",
        description="CypherLibrary — a library no one can burn.",
        epilog="Para ler seus livros: rode o programa sem nenhum comando "
               "(ou com o comando read) e ele abre o leitor no seu "
               "navegador, no endereço http://127.0.0.1:8789. Os demais "
               "comandos são ferramentas avançadas, para quem cuida da "
               "prateleira; quem só quer ler não precisa de nenhum deles.",
    )
    parser.add_argument("--version", action="version", version=f"cypherlibrary {__version__}")
    parser.add_argument("--data", default="./cypherlibrary-data", help="node data directory")
    parser.add_argument("--name", default="my-shelf", help="node name")
    parser.add_argument(
        "--max-storage-mb", type=float, default=None, metavar="MB",
        help="disk budget for stored chunks; sync skips works that "
        "would exceed it instead of filling the disk",
    )
    parser.add_argument(
        "--max-new-curators-per-sync", type=int, default=None,
        metavar="N",
        help="fresh-key flood budget: most curator keys this shelf "
        "has never seen that one sync may admit (default 256; "
        "0 = known curators only; -1 = no limit). Known curators "
        "are exempt from this budget (the per-curator budget "
        "below still applies to them); excess is deferred and "
        "counted in the sync report, and a later sync can still "
        "bring it",
    )
    parser.add_argument(
        "--max-new-curator-items-per-sync", type=int, default=None,
        metavar="N",
        help="fresh-key flood budget: most newly accepted records "
        "and collections from never-seen curator keys that one "
        "sync may admit (default 10000; 0 = none; -1 = no limit)",
    )
    parser.add_argument(
        "--max-items-per-curator-per-sync", type=int, default=None,
        metavar="N",
        help="per-curator budget: most newly accepted records and "
        "collections any one curator key, known or not, may add "
        "in one sync (default 10000; 0 = no new items from any "
        "curator; -1 = no limit). Excess is deferred and counted "
        "in the sync report, so a larger catalog continues over "
        "successive syncs",
    )
    parser.add_argument(
        "--max-fetch-mb-per-sync", type=float, default=None,
        metavar="MB",
        help="fetch-byte budget: most newly fetched chunk bytes "
        "one sync may download (default 2048; 0 = fetch no new "
        "chunk bytes, catalog only; -1 = no limit). A work whose "
        "missing chunks would exceed the remaining budget is "
        "deferred whole and counted in the sync report, so a "
        "large shelf continues over successive syncs instead of "
        "filling the disk and the link in one round",
    )
    parser.add_argument(
        "--max-signature-verifications-per-sync", type=int,
        default=None, metavar="N",
        help="verification budget: most signatures of not-already-"
             "held material one sync checks, across key statements, "
             "collections, records, notes, and gossip together "
             "(default 2000; 0 = verify nothing new; -1 = no limit). "
             "Excess is deferred unverified and counted in the sync "
             "report, so a huge or forged catalog cannot keep this "
             "shelf busy for minutes and a legitimate one continues "
             "over successive syncs",
    )
    sub = parser.add_subparsers(parser_class=_Parser, dest="command", required=False)

    add = sub.add_parser("add", help="add a work (PDF/EPUB/TXT/MD/...) with catalog metadata")
    add.add_argument("file")
    add.add_argument("--title", default="",
                     help="work title (or take it from the file with "
                     "--use-epub-metadata / --use-pdf-metadata)")
    metadata_flags = add.add_mutually_exclusive_group()
    metadata_flags.add_argument(
        "--use-epub-metadata", action="store_true",
        help="prefill title/author/year/language/isbn/doi/tags/rights "
        "from the EPUB's own metadata; any field given explicitly wins")
    metadata_flags.add_argument(
        "--use-pdf-metadata", action="store_true",
        help="prefill title/author/year/language/isbn/doi/tags/rights "
        "from the PDF's XMP / Info metadata; any field given "
        "explicitly wins")
    add.add_argument("--author", default="")
    add.add_argument("--year", type=_typed_year_arg, default=None,
                     help=f"year the work is dated, {MIN_YEAR} to "
                     f"{MAX_YEAR}; an ancient year may be typed as "
                     "a person writes it (--year '44 BC' or --year "
                     "-44), and there is no year 0")
    add.add_argument("--language", default="")
    add.add_argument("--edition", default="")
    add.add_argument("--isbn", default="")
    add.add_argument("--doi", default="")
    add.add_argument("--license", default="")
    add.add_argument("--provenance", default="")
    add.add_argument("--tags", default="", help="comma-separated")
    add.add_argument("--edition-of", default="", help="work ID of another edition")

    add_many = sub.add_parser(
        "add-many",
        help="bulk-import a folder of EPUB/PDF/TXT/MD works; plans "
        "first and signs nothing until --apply")
    add_many.add_argument("folder")
    add_many.add_argument("--apply", action="store_true",
                          help="actually sign and pin the planned works "
                          "(without it, this is a dry run)")
    add_many.add_argument("--recursive", action="store_true",
                          help="also import from subfolders")
    add_many.add_argument("--language", default="",
                          help="shared language, fills gaps only")
    add_many.add_argument("--license", default="",
                          help="shared license/rights, fills gaps only; "
                          "a file's own stated rights win")
    add_many.add_argument("--provenance", default="",
                          help="where this collection came from, "
                          "recorded on every record")
    add_many.add_argument("--tags", default="",
                          help="comma-separated tags added to every work")

    fetch_list = sub.add_parser(
        "fetch-list",
        help="fetch works from a curator's URL list (existing "
        "public-domain/open-access collections); plans first, dialing "
        "and signing nothing until --apply")
    fetch_list.add_argument("file", help="fetch-list JSON file")
    fetch_list.add_argument("--apply", action="store_true",
                            help="actually fetch, verify, sign, and pin "
                            "(without it, this is a dry run that dials "
                            "nothing)")
    fetch_list.add_argument("--allow-http", action="store_true",
                            help="also fetch plain-http URLs "
                            "(HTTPS-only by default)")
    fetch_list.add_argument("--allow-private", action="store_true",
                            help="also fetch loopback/private addresses "
                            "(LAN collections; refused by default so a "
                            "shared list cannot probe your network)")
    fetch_list.add_argument("--language", default="",
                            help="shared language, fills gaps only")
    fetch_list.add_argument("--license", default="",
                            help="shared license/rights, fills gaps "
                            "only; an entry's own license wins, and a "
                            "work with no rights stated anywhere is "
                            "skipped")
    fetch_list.add_argument("--provenance", default="",
                            help="where this collection came from; "
                            "defaults to each work's source URL")
    fetch_list.add_argument("--tags", default="",
                            help="comma-separated tags added to every work")
    fetch_list.add_argument("--timeout", type=float, default=30.0,
                            help="seconds to wait per download (default 30)")
    _add_proxy_argument(fetch_list, "download")

    search = sub.add_parser(
        "search",
        help="search the local catalog, optionally narrowed by facet "
        "filters (language/format/tag/author/year/curator/held); "
        "with filters and no query, browse that slice")
    search.add_argument("query", nargs="?", default="")
    search.add_argument("--full-text", action="store_true",
                        help="search inside held TXT/MD/EPUB/PDF works "
                             "instead of the catalog (catalog-only works "
                             "are never fetched to search them)")
    search.add_argument("--language", action="append", default=[],
                        help="only this language, e.g. pt (repeatable; "
                             "any listed language matches)")
    search.add_argument("--format", action="append", default=[],
                        help="only this format, e.g. pdf (repeatable)")
    search.add_argument("--tag", action="append", default=[],
                        help="only works with this tag/subject "
                             "(repeatable, accent-insensitive)")
    search.add_argument("--author", default="",
                        help="only works whose author matches these "
                             "words (accent-insensitive)")
    search.add_argument("--year-from", type=_typed_year_arg, default=None,
                        help="only works dated this year or later "
                             "(a negative year is BC; works with no "
                             "stated year are excluded)")
    search.add_argument("--year-to", type=_typed_year_arg, default=None,
                        help="only works dated this year or earlier")
    search.add_argument("--curator", default="",
                        help="only records signed by this curator key "
                             "(full 64 hex, or its first 8+ characters)")
    search.add_argument("--held-only", action="store_true",
                        help="only works whose chunks this shelf holds")
    search.add_argument("--limit", type=int, default=50,
                        help="show at most this many results (default 50)")

    get = sub.add_parser("get", help="retrieve and verify a work by ID")
    get.add_argument("work_id")
    get.add_argument("--out", required=True)

    export_catalog = sub.add_parser(
        "export-catalog",
        help="write the catalog (records, collections, manifests, fresh "
        "peer announcements; no work bytes, no keys) to a bundle file",
    )
    export_catalog.add_argument("file")

    import_catalog = sub.add_parser(
        "import-catalog",
        help="import a catalog bundle file (verified entry by entry; "
        "nothing is pinned, fetched, or dialed)",
    )
    import_catalog.add_argument("file")
    import_catalog.add_argument(
        "--max-new-curators", type=int, default=None, metavar="N",
        help="fresh-key flood budget for this import: most curator "
        "keys this shelf has never seen that one bundle may admit "
        "(default 256; 0 = known curators only; -1 = no limit). "
        "Known curators are exempt from this budget (the "
        "per-curator budget below still applies to them); excess "
        "is deferred and counted in the import report, and "
        "importing the same file again admits the next slice")
    import_catalog.add_argument(
        "--max-new-curator-items", type=int, default=None, metavar="N",
        help="fresh-key flood budget for this import: most newly "
        "accepted records and collections from never-seen curator "
        "keys that one bundle may admit (default 10000; 0 = none; "
        "-1 = no limit)")
    import_catalog.add_argument(
        "--max-items-per-curator", type=int, default=None, metavar="N",
        help="per-curator budget for this import: most newly "
        "accepted records and collections any one curator key, "
        "known or not, may add in one bundle (default 10000; "
        "0 = no new items from any curator; -1 = no limit). "
        "Excess is deferred and counted in the import report, so "
        "a larger catalog continues over successive imports of "
        "the same file")

    import_catalog.add_argument(
        "--max-signature-verifications", type=int, default=None,
        metavar="N",
        help="verification budget for this import: most signatures "
             "of not-already-held entries one bundle may make this "
             "shelf check, across every signed section together "
             "(default 2000; 0 = verify nothing new; -1 = no limit). "
             "Excess is deferred unverified and counted in the "
             "import report, its manifests not kept, and importing "
             "the same file again checks the next slice")
    policy_cmd = sub.add_parser(
        "policy", help="show or set what this shelf pins on sync "
        "(languages/tags/formats/curators/collections/size); "
        "persisted in the data directory"
    )
    policy_sub = policy_cmd.add_subparsers(parser_class=_Parser, dest="policy_command", required=True)
    policy_sub.add_parser("show", help="show the current pinning policy")
    policy_set = policy_sub.add_parser(
        "set", help="replace the pinning policy; each option may repeat, "
        "an omitted option means no restriction on that dimension"
    )
    policy_set.add_argument("--language", action="append", default=[],
                            help="pin only this language, e.g. pt (repeatable)")
    policy_set.add_argument("--tag", action="append", default=[],
                            help="pin only works with this tag/subject (repeatable)")
    policy_set.add_argument("--format", action="append", default=[],
                            help="pin only this format, e.g. pdf (repeatable)")
    policy_set.add_argument("--curator", action="append", default=[],
                            help="pin only records signed by this curator "
                            "public key, hex (repeatable)")
    policy_set.add_argument("--collection", action="append", default=[],
                            help="pin only works listed in this collection: "
                            "a follow ID (cl1ser-...@<curator-key>, from "
                            "'collection list') follows its current "
                            "version as the curator updates it; a version "
                            "ID (cl1col-...) pins that version only "
                            "(repeatable)")
    policy_set.add_argument("--max-work-mb", type=float, default=0,
                            help="pin no single work larger than this many MB")
    policy_sub.add_parser("clear", help="pin everything offered again")

    trust_cmd = sub.add_parser(
        "trust", help="local curator blocklist: refuse a curator's "
        "records and collections at sync and bundle import, and purge "
        "the ones already held (local to this shelf; blocks a key, "
        "not a person)"
    )
    trust_sub = trust_cmd.add_subparsers(parser_class=_Parser, dest="trust_command", required=True)
    trust_list = trust_sub.add_parser(
        "list", help="list blocked curator keys, one page at a time")
    _add_paging_arguments(
        trust_list, "blocked curator keys", "the whole list")
    trust_block = trust_sub.add_parser(
        "block", help="block a curator public key (64 hex; 'search' "
        "shows it) and purge their records/collections from this shelf"
    )
    trust_block.add_argument("curator_key")
    trust_unblock = trust_sub.add_parser(
        "unblock", help="lift a block (purged material is not "
        "restored; a later sync can bring it back)"
    )
    trust_unblock.add_argument("curator_key")
    trust_export = trust_sub.add_parser(
        "export", help="publish this shelf's blocklist as a signed "
        "file other operators may choose to adopt")
    trust_export.add_argument("file")
    trust_export.add_argument("--name", default="",
                              help="short name for the list")
    trust_import = trust_sub.add_parser(
        "import", help="preview a signed blocklist file; blocks "
        "nothing until --apply (the signature proves who published "
        "it, not that its entries deserve blocking)")
    trust_import.add_argument("file")
    trust_import.add_argument("--apply", action="store_true",
                              help="actually block the listed keys "
                              "(your own key and the publisher's are "
                              "always skipped)")

    key_cmd = sub.add_parser(
        "key", help="your curator key's signed statements: revoke a "
        "leaked key or rotate to a successor; statements gossip on "
        "sync and in catalog bundles, so shelves that learn them "
        "refuse the dead key without anyone typing a blocklist entry"
    )
    key_sub = key_cmd.add_subparsers(parser_class=_Parser, dest="key_command", required=True)
    key_status = key_sub.add_parser(
        "status", help="show the revocation/rotation this shelf has "
        "learned for a curator key (default: your own)")
    key_status.add_argument("curator_key", nargs="?", default="")
    key_list = key_sub.add_parser(
        "list", help="list every revocation/rotation this shelf has "
        "learned, one page at a time")
    _add_paging_arguments(key_list, "key statements", "the whole list")
    key_revoke = key_sub.add_parser(
        "revoke", help="sign a revocation of your own curator key "
        "(leaked or compromised): irreversible, shelves that learn "
        "it purge and refuse everything the key signed")
    key_revoke.add_argument(
        "--successor", default="", metavar="HEX",
        help="public key (64 hex) of the identity to follow instead")
    key_revoke.add_argument("--reason", default="",
                            help="short public reason, shown to readers")
    key_rotate = key_sub.add_parser(
        "rotate", help="sign a rotation from your curator key to a "
        "successor key: material already signed stays welcome, new "
        "material must come from the successor")
    key_rotate.add_argument("successor", metavar="HEX",
                            help="successor public key (64 hex)")
    key_rotate.add_argument("--reason", default="",
                            help="short public reason, shown to readers")

    collection_cmd = sub.add_parser(
        "collection", help="signed collections: publish a reading "
        "list, list the current version of each, and sign updates "
        "that followers of the series pick up on sync (old versions "
        "stay as history and can never roll a list back)"
    )
    collection_sub = collection_cmd.add_subparsers(
        parser_class=_Parser, dest="collection_command", required=True)
    collection_list = collection_sub.add_parser(
        "list", help="list current collections (newest version of "
        "each series; forked series are flagged, not guessed), "
        "one page at a time")
    _add_paging_arguments(
        collection_list, "collection listings", "the whole list")
    collection_publish = collection_sub.add_parser(
        "publish", help="sign version 1 of a new collection series "
        "from work IDs already known or not")
    collection_publish.add_argument(
        "--name", dest="collection_name", required=True,
        help="collection name")
    collection_publish.add_argument("--description", default="")
    collection_publish.add_argument(
        "work_ids", nargs="*", metavar="WORK_ID",
        help="work IDs to list, in order")
    collection_update = collection_sub.add_parser(
        "update", help="sign the next version of your own collection "
        "(target: its series ID or any version's ID)")
    collection_update.add_argument("target")
    collection_update.add_argument(
        "--name", dest="collection_name", default=None,
        help="new name (default: keep)")
    collection_update.add_argument(
        "--description", default=None, help="new description (default: keep)")
    collection_update.add_argument(
        "--add", action="append", default=[], metavar="WORK_ID",
        help="add a work (repeatable)")
    collection_update.add_argument(
        "--remove", action="append", default=[], metavar="WORK_ID",
        help="remove a work (repeatable)")

    follow_cmd = sub.add_parser(
        "follow", help="curators you follow on this shelf: their "
        "notes and collections are highlighted and replicate "
        "preferentially; following is local only and never "
        "published")
    follow_sub = follow_cmd.add_subparsers(
        parser_class=_Parser, dest="follow_command", required=True)
    follow_sub.add_parser(
        "list", help="list followed curator keys")
    follow_add = follow_sub.add_parser(
        "add", help="follow a curator public key (64 hex; "
        "'search' and the reader's curator page show it)")
    follow_add.add_argument("curator_key")
    follow_remove = follow_sub.add_parser(
        "remove", help="stop following a curator key (their "
        "material stays; only highlighting ends)")
    follow_remove.add_argument("curator_key")

    note_cmd = sub.add_parser(
        "note", help="signed comments and reviews about a work: "
        "sign one with your curator key, list the ones this shelf "
        "kept; notes replicate on sync like the catalog, and there "
        "is no central moderation — block a curator to hide theirs")
    note_sub = note_cmd.add_subparsers(
        parser_class=_Parser, dest="note_command", required=True)
    note_add = note_sub.add_parser(
        "add", help="sign a comment or review about a known work")
    note_add.add_argument("work_id")
    note_add.add_argument("text", help="the note text")
    note_add.add_argument(
        "--kind", choices=("comment", "review"), default="comment")
    note_add.add_argument(
        "--rating", type=int, default=None,
        help="1-5 stars (reviews only; implies --kind review)")
    note_list = note_sub.add_parser(
        "list", help="list signed notes about a work on this shelf")
    note_list.add_argument("work_id")

    unpin = sub.add_parser(
        "unpin", help="stop preserving a work here: prune its chunks "
        "(shared chunks stay), keep the catalog record, and refuse to "
        "re-pin it on later syncs until 'allow'"
    )
    unpin.add_argument("work_id")

    allow = sub.add_parser(
        "allow", help="lift an earlier unpin so the next sync may pin "
        "the work again (fetches nothing by itself)"
    )
    allow.add_argument("work_id")

    list_catalog = sub.add_parser(
        "list", help="list catalog records on this node, one page "
        "at a time in title order")
    _add_paging_arguments(list_catalog, "records", "the whole catalog")
    sub.add_parser("stats", help="show node statistics")

    doctor = sub.add_parser(
        "doctor",
        help="read-only integrity audit of this shelf: every held "
        "work is reassembled and hash-verified, catalog signatures "
        "checked, corrupt/missing/orphan chunks and unreadable state "
        "files reported with a suggested next step. Changes nothing, "
        "deletes nothing, dials nobody; it does hash every held "
        "byte, so a large shelf takes a while. Exit code 1 when "
        "problems are found, 0 when healthy (warnings alone exit 0)",
    )
    doctor.add_argument(
        "--json", action="store_true",
        help="print the report as JSON (for scripts and scheduled "
        "checks); the exit code means the same")

    repair = sub.add_parser(
        "repair",
        help="safe repair of this shelf, directly on disk like "
        "doctor and never loading a node: delete orphan chunks and "
        "corrupt chunks whose bytes no longer hash to their name "
        "(manifest, pin, and catalog record stay, so a later sync "
        "re-fetches them), and drop malformed, forged, or expired "
        "entries from the catalog/peer/holder/pinned state files, "
        "keeping every valid entry. Dry run by default — it "
        "reports exactly what would change and changes nothing; "
        "only --apply mutates. Key files, the fail-closed "
        "operator-choice files (trust/policy/declined/pledges/key "
        "statements), manifests, unknown files, and symlinks are "
        "reported, never touched, and an unreadable state file is "
        "left exactly as it is. Repair cannot recover lost bytes: "
        "run backup first, doctor after, and sync any work left "
        "incomplete. Exit code 1 when unrepairable problems remain, "
        "0 when there is nothing to repair or the repairs applied "
        "cleanly",
    )
    repair.add_argument(
        "--apply", action="store_true",
        help="actually delete/rewrite what the dry run lists "
        "(run backup first; repair creates no backup itself)")
    repair.add_argument(
        "--json", action="store_true",
        help="print the report as JSON (for scripts); the exit "
        "code means the same")

    drill = sub.add_parser(
        "drill",
        help="rehearse the bad days end to end in temporary "
        "directories: mass node loss (origin and most shelves "
        "deleted; a fresh reader must still retrieve verified "
        "works from the survivor, health must flag them at-risk, "
        "and a work whose every holder is gone must be honestly "
        "unavailable) and curator key compromise (junk signed "
        "with a leaked key pins, the owner's signed revocation "
        "propagates by sync and bundle and purges it, the "
        "successor publishes, signing with the dead key is "
        "refused). Synthetic works, in-process sync only, "
        "nothing dials the network, and your shelf (--data) is "
        "never opened, read, or created. Exit code 0 only when "
        "every step passes, 1 otherwise. It is a rehearsal on "
        "this machine, not proof of a living network",
    )
    drill.add_argument(
        "scenario", nargs="?", default=None,
        help="run only this scenario: mass-node-loss or "
             "key-compromise (default: both). The names are not "
             "argparse choices on purpose: the choices list used "
             "to import the whole drill (and the shelf behind it) "
             "just to build this help; an unknown name is refused "
             "by the drill handler below, with the known names")
    drill.add_argument(
        "--json", action="store_true",
        help="print the report as JSON (for scripts and release "
        "checks); the exit code means the same")

    check_release = sub.add_parser(
        "check-release",
        help="offline check of a local release manifest: compare "
        "the installed version with the version a manifest file "
        "declares and, with --artifact, verify a downloaded file's "
        "SHA-256 against the manifest (fail-closed: an undeclared "
        "artifact, a bad hash in the manifest, or an unreadable / "
        "oversized / symlinked manifest is an error, never a pass). "
        "Dials nothing, and your shelf (--data) is never opened, "
        "read, or created. Exit code 0 when the manifest is usable "
        "and any checked artifact matches (an available update is "
        "reported, not an error), 1 on any mismatch or refusal. "
        "The check proves integrity against the manifest, not who "
        "published it",
    )
    check_release.add_argument(
        "manifest",
        help="local JSON manifest file, at most 1 MiB, never a "
        "symlink: {\"version\": \"X.Y.Z\", \"artifacts\": "
        "{\"file name\": \"<sha256>\"}}")
    check_release.add_argument(
        "--artifact", default=None, metavar="FILE",
        help="also verify this downloaded file's SHA-256 against "
        "the manifest entry under its file name")
    check_release.add_argument(
        "--json", action="store_true",
        help="print the result as JSON (for scripts); the exit "
        "code means the same")

    backup = sub.add_parser(
        "backup",
        help="write a full backup archive of this shelf (state "
        "files and chunks, with a size/SHA-256 manifest) without "
        "loading a node or changing the shelf; refuses to overwrite "
        "an existing file. Keys are left out unless --include-keys. "
        "Every chunk is checked against the hash that is its name, "
        "and works already damaged or incomplete on disk are named "
        "instead of riding the copy in silence",
    )
    backup.add_argument("file", help="archive file to write")
    backup.add_argument(
        "--include-keys", action="store_true",
        help="also carry curator.key/node.key. The archive is not "
        "encrypted, so with keys inside anyone holding the file "
        "can sign as you — store it like a key itself")

    restore = sub.add_parser(
        "restore",
        help="restore a backup archive into --data, which must not "
        "exist yet or be an empty directory (move the old shelf "
        "aside; restore never merges or overwrites). Every file is "
        "verified against the archive manifest; chunk bytes that do "
        "not verify move to a named quarantine/ folder instead of "
        "condemning the whole shelf, then doctor audits the result. "
        "A copy cut short (no central directory) is salvaged from "
        "the local entries still present, under the same hash "
        "checks, or refused in plain Portuguese naming what is "
        "missing. The summary is Portuguese first; exit code 0 "
        "when the shelf came back whole, 3 when it came back "
        "incomplete with the damage named, 1 when nothing was "
        "restored",
    )
    restore.add_argument("file", help="backup archive to restore")

    health = sub.add_parser(
        "health",
        help="replication health: works with the fewest known copies "
        "first, so orphans can be adopted before they vanish. Counts "
        "this shelf plus sources seen serving verified chunks in the "
        "last 30 days; claims (manifests, holder statements) are "
        "shown but never counted",
    )
    health.add_argument(
        "--min-copies", type=int, default=3,
        help="known copies a work should have (default 3)")
    health.add_argument(
        "--all", action="store_true",
        help="list every known work, not only orphans and at-risk ones")
    _add_paging_arguments(health, "shown works", "the shown works")
    health.add_argument(
        "--pledge-limit", type=int, default=100,
        help="show at most this many pledge warnings (default 100; "
             "0 shows all remaining pledge warnings); pages "
             "independently of the shown works")
    health.add_argument(
        "--pledge-offset", type=int, default=0,
        help="skip this many pledge warnings before showing "
             "(default 0); combine with --pledge-limit to walk "
             "the pledge warnings")

    holders = sub.add_parser(
        "holders",
        help="signed holder statements: claims about which shelves "
        "hold which works, relayed by gossip so health can see "
        "beyond your sync partners. Claims are shown, never counted "
        "as copies",
    )
    holders_sub = holders.add_subparsers(parser_class=_Parser, dest="holders_command", required=True)
    holders_sub.add_parser(
        "publish",
        help="sign and store this shelf's own holder statement "
        "(works held complete, under the node key, valid 7 days) so "
        "sync partners relay it. Explicit only: it publishes what "
        "this shelf holds to everyone gossip reaches")
    holders_list = holders_sub.add_parser(
        "list",
        help="list fresh holder statements this shelf has learned, "
        "one page at a time")
    _add_paging_arguments(
        holders_list, "holder statements", "the whole list")

    pledge = sub.add_parser(
        "pledge",
        help="preservation pledges: commit this shelf to keep a "
        "collection's works. While a pledge is active, sync pins "
        "its works even when the policy or an earlier unpin would "
        "refuse them, and unpin refuses them until the pledge is "
        "removed or expires. Local and unsigned: it binds this "
        "shelf, and proves nothing to anyone else",
    )
    pledge_sub = pledge.add_subparsers(parser_class=_Parser, dest="pledge_command", required=True)
    pledge_add = pledge_sub.add_parser(
        "add",
        help="pledge to keep a collection (follow ID "
        "cl1ser-...@<curator-key> tracks its current version; a "
        "version ID cl1col-... keeps that version only). The "
        "collection need not be on this shelf yet; the next sync "
        "does the fetching",
    )
    pledge_add.add_argument("target")
    pledge_add.add_argument(
        "--until", default=None, metavar="YYYY-MM-DD",
        help="pledge expiry date (default: no expiry; an expired "
        "pledge stops binding but stays listed)")
    pledge_add.add_argument(
        "--note", default="",
        help="short note to your future self (why this collection)")
    pledge_list = pledge_sub.add_parser(
        "list",
        help="list pledges and whether this shelf is keeping each: "
        "keeping / incomplete (works missing) / unknown (collection "
        "not seen yet) / forked / expired; one page at a time")
    _add_paging_arguments(pledge_list, "pledges", "the whole list")
    pledge_remove = pledge_sub.add_parser(
        "remove",
        help="end a pledge (works already pinned stay pinned; the "
        "policy governs future syncs and unpin prunes)")
    pledge_remove.add_argument("target")

    commons = sub.add_parser(
        "commons",
        help="starter-commons packages: build, verify, or adopt one "
        "curated collection as a single file a volunteer can check "
        "before committing a shelf to it. The package carries the "
        "signed collection, one record per work (license and "
        "provenance stated, or the build refuses), and a catalog "
        "bundle filtered to that collection — no work bytes, no "
        "keys, no peer addresses",
    )
    commons_sub = commons.add_subparsers(
        parser_class=_Parser, dest="commons_command", required=True)
    commons_sub.add_parser(
        "seed",
        help="pin the bundled starter commons on this shelf: "
        "complete Portuguese-language public-domain classics "
        "bundled with the software, plus a few short works "
        "written for CypherLibrary and dedicated to the public "
        "domain (CC0), each stating its rights and provenance, "
        "published as a signed collection under your curator key "
        "so a fresh shelf is not empty and the commons handoff "
        "can be rehearsed. Idempotent: re-running signs nothing "
        "new. A starter shelf, not a whole library; nothing is "
        "dialed")
    commons_build = commons_sub.add_parser(
        "build",
        help="package a collection on this shelf (follow ID, series "
        "ID, or current version ID) for volunteers; refuses when "
        "any listed work states no license or provenance, and "
        "never overwrites an existing file")
    commons_build.add_argument("collection")
    commons_build.add_argument("file")
    commons_verify = commons_sub.add_parser(
        "verify",
        help="check a commons package without touching this shelf: "
        "signatures, header against signed collection, every work "
        "against its record, totals recomputed. Exit 1 on "
        "problems; warnings alone exit 0. Nothing is dialed, "
        "pinned, or imported")
    commons_verify.add_argument("file")
    commons_verify.add_argument(
        "--json", action="store_true",
        help="print the verification report as JSON")
    commons_adopt = commons_sub.add_parser(
        "adopt",
        help="verify a commons package, import its catalog "
        "(catalog-only), and pledge the collection so the next "
        "sync pins its works. Refuses a problem package whole; "
        "nothing is dialed")
    commons_adopt.add_argument("file")
    commons_adopt.add_argument(
        "--until", default=None, metavar="YYYY-MM-DD",
        help="pledge expiry date (default: no expiry)")
    commons_classics = commons_sub.add_parser(
        "classics",
        help="print the curated list of public-domain classics "
        "for the starter commons: title, author, original "
        "language, why each work is on the list, and the rights "
        "basis (every author died in or before 1955, so a "
        "life-plus-70 term has expired). A list, not a "
        "collection: nothing is bundled, downloaded, or dialed, "
        "and no shelf is opened or created — you supply the "
        "copies with add, add-many, or fetch-list, checking "
        "that the edition or translation in hand is itself "
        "free to copy")
    commons_classics.add_argument(
        "--json", action="store_true",
        help="print the classics list as JSON (with --check or "
        "--publish, print that report as JSON)")
    classics_mode = commons_classics.add_mutually_exclusive_group()
    classics_mode.add_argument(
        "--check", action="store_true",
        help="compare the curated list against this shelf's "
        "catalog instead of printing it: each classic is "
        "reported held (bytes here), catalog-only (a matching "
        "record, bytes not here), or missing, matched by "
        "stated title and author with accents and case aside. "
        "Opens this shelf read-only in effect — nothing is "
        "dialed, pinned, or changed")
    classics_mode.add_argument(
        "--publish", action="store_true",
        help="sign the classics this shelf actually holds as "
        "one followable collection ('CypherLibrary Classics') "
        "under your curator key: one held edition per classic "
        "(original language preferred), catalog-only and "
        "missing classics left out and counted, included "
        "works pinned. Idempotent — re-running with the same "
        "held classics signs nothing; holding more signs the "
        "next version of the same series. Refuses, signing "
        "nothing, when no classic is held or your key is "
        "blocked or dead on this shelf. Publishing asserts "
        "you checked the edition in hand; nothing is dialed")

    sync = sub.add_parser(
        "sync",
        help="pull catalog and pinned works from peer node URLs "
        "(several at once: each chunk comes from whichever peer has it; "
        "works no peer completes stay pending and resume next sync)",
    )
    sync.add_argument("url", nargs="+")
    _add_proxy_argument(sync, "sync")
    sync.add_argument(
        "--tls-ca", default=None, metavar="FILE",
        help="for https:// peers, trust only this certificate file "
             "(pin a shelf's self-signed certificate) instead of the "
             "system trust store; verification is never skipped",
    )

    peers_cmd = sub.add_parser(
        "peers", help="list peer announcements this node has "
        "learned, one page at a time")
    _add_paging_arguments(
        peers_cmd, "peer announcements", "the whole list")

    reputation_cmd = sub.add_parser(
        "reputation",
        help="local peer reputation: what this shelf itself observed "
        "at each peer address (catalog ok/failed, verified/corrupt "
        "chunks), used to order sync-known and back off dead "
        "addresses; never shared with anyone",
    )
    # Bare `reputation` lists too, so the paging pair lives on the
    # parent as well as on `list`; the subparser defaults are
    # suppressed so `reputation --limit 5 list` keeps the 5 instead
    # of argparse resetting it to the subparser's default.
    _add_paging_arguments(
        reputation_cmd, "reputation entries", "the whole list")
    reputation_sub = reputation_cmd.add_subparsers(parser_class=_Parser, dest="reputation_command")
    reputation_list = reputation_sub.add_parser(
        "list", help="list peer addresses by local reputation score, "
        "one page at a time")
    _add_paging_arguments(
        reputation_list, "reputation entries", "the whole list",
        default=argparse.SUPPRESS)
    reputation_reset = reputation_sub.add_parser(
        "reset", help="forget reputation (one address, or all)")
    reputation_reset.add_argument("address", nargs="?", default=None)

    export_directory = sub.add_parser(
        "export-directory",
        help="publish the fresh peer announcements this node knows "
        "as a signed directory file others can import (a noticeboard "
        "signed by your curator key; your own announcement is left "
        "out unless --include-own, so publishing does not link your "
        "curator identity to your shelf's address)",
    )
    export_directory.add_argument("file")
    export_directory.add_argument(
        # dest must not shadow the global --name (the node's name).
        "--name", dest="directory_name", default="",
        help="directory name (default: '<node name> peer directory')")
    export_directory.add_argument(
        "--include-own", action="store_true",
        help="also list this node's own announcement (links your "
        "curator key to your shelf's address in the published file)")

    import_directory_cmd = sub.add_parser(
        "import-directory",
        help="learn peers from a signed directory file (publisher "
        "signature and every entry verified; nothing is dialed — "
        "sync-known stays your explicit next step)",
    )
    import_directory_cmd.add_argument("file")

    sync_known = sub.add_parser(
        "sync-known", help="sync from every known peer announcement"
    )
    sync_known.add_argument(
        "--allow-private",
        action="store_true",
        help="also dial loopback/private addresses (LAN volunteers)",
    )
    sync_known.add_argument(
        "--force",
        action="store_true",
        help="dial even addresses in reputation backoff after "
        "repeated failures (backoff is at most one hour)",
    )
    _add_proxy_argument(sync_known, "sync")
    sync_known.add_argument(
        "--tls-ca", default=None, metavar="FILE",
        help="for https:// peers, trust only this certificate file "
             "(pin a shelf's self-signed certificate) instead of the "
             "system trust store; verification is never skipped",
    )

    announce_cmd = sub.add_parser(
        "announce",
        help="sign and store this node's own peer announcement so peers can find it",
    )
    announce_cmd.add_argument("address", help="public base URL of this node, e.g. http://host:8788")

    check = sub.add_parser(
        "check-address",
        help="diagnose whether an address can reach a shelf: classify "
        "it (loopback/private/carrier-NAT/public/DNS/.onion) and probe "
        "its /info. Dials only the address you type (through --proxy "
        "when given, which is how a .onion shelf is checked); check "
        "from another network for a verdict about the internet",
    )
    check.add_argument("address", help="base URL to check, e.g. http://host:8788")
    check.add_argument("--timeout", type=float, default=5.0,
                       help="seconds to wait for an answer (default 5)")
    _add_proxy_argument(check, "probe")

    reflexive = sub.add_parser(
        "reflexive-address",
        help="ask a STUN server you name (host:port; there is no "
        "default server) what address it sees for this machine — "
        "the NAT mapping a UDP request created on its way out. "
        "Explicit action only: nothing asks on its own, and the "
        "answer is diagnosis, not a shelf address to announce",
    )
    reflexive.add_argument(
        "server",
        help="STUN server host:port, e.g. stun.example.org:3478 "
             "or [2001:db8::1]:3478")
    reflexive.add_argument("--timeout", type=float, default=5.0,
                           help="seconds to wait overall, "
                                "retransmits included (default 5)")


    punch = sub.add_parser(
        "punch-probe",
        help="test whether a UDP hole-punch path opens to a peer: "
        "both operators run it toward each other's reflexive "
        "address (from reflexive-address) at roughly the same "
        "time; it sends small probes from a fixed local UDP port "
        "and reports whether the peer's probes arrived. Explicit "
        "action only, no default peer; a UDP path alone is not "
        "shelf reachability (punch-serve/punch-sync carry the "
        "traffic)",
    )
    punch.add_argument(
        "peer",
        help="peer reflexive host:port, e.g. 203.0.113.9:40000 "
             "or [2001:db8::1]:40000")
    punch.add_argument(
        "--local-port", type=int, default=0,
        help="local UDP port to probe from (0: OS picks; use the "
             "port reflexive-address reported so the NAT mapping "
             "can coincide with the one the peer targets)")
    punch.add_argument(
        "--seconds", type=float, default=30.0,
        help="probe window, at most 120 seconds (default 30)")
    punch.add_argument(
        "--interval", type=float, default=1.0,
        help="seconds between probes, 0.1-10 (default 1)")
    punch.add_argument(
        "--token", default=None,
        help="token agreed with the other operator (8-64 "
             "letters/digits/-/_); only probes carrying its hash "
             "count, and the token itself is never sent or printed")

    punch_serve = sub.add_parser(
        "punch-serve",
        help="serve this shelf over a punched UDP path to one peer: "
        "both operators run at roughly the same time toward each "
        "other's reflexive address (from reflexive-address); this "
        "side punches probes toward the peer while answering its "
        "read-only shelf GETs (the same five paths a relay "
        "carries), for a bounded window. The peer runs punch-sync. "
        "Explicit action only, no default peer; the UDP path is "
        "not anonymity and the token is not encryption",
    )
    punch_serve.add_argument(
        "peer", nargs="?", default=None,
        help="peer reflexive host:port, e.g. 203.0.113.9:40000 "
             "or [2001:db8::1]:40000 (still required with "
             "--invite: that invite names your address, not the "
             "peer's; omit with --reader-invite: the reader's "
             "invite names the peer)")
    punch_serve.add_argument(
        "--local-port", type=int, default=0,
        help="local UDP port to serve from (0: OS picks; use the "
             "port reflexive-address reported so the NAT mapping "
             "can coincide with the one the peer targets)")
    punch_serve.add_argument(
        "--seconds", type=float, default=300.0,
        help="serving window, at most 3600 seconds (default 300)")
    punch_serve.add_argument(
        "--token", default=None,
        help="token agreed with the other operator (8-64 "
             "letters/digits/-/_); only requests proving it are "
             "answered, and the token itself is never sent or "
             "printed")
    punch_serve.add_argument(
        "--invite", default=None, metavar="FILE",
        help="punch invite this shelf issued with punch-invite: "
             "the token comes from the file instead of --token "
             "(the two together are refused), and an expired or "
             "altered invite is refused before anything is sent")
    punch_serve.add_argument(
        "--reader-invite", default=None, metavar="FILE",
        help="punch invite the reader issued with punch-invite "
             "naming the reader's own reflexive address: the "
             "peer address and token come from the file, so no "
             "peer argument, --token, or --invite is given with "
             "it (any of them together with --reader-invite is "
             "refused); an expired or altered invite is refused "
             "before anything is sent. The file is a bearer "
             "secret until it expires and delivery is out of "
             "band, as with --invite")
    punch_serve.add_argument(
        "--expect-inviter", default=None, metavar="KEY",
        help="with --reader-invite: the reader key you expected "
             "(full 64 hex, or its first 8+ characters, as with "
             "punch-sync); a mismatch is refused before any "
             "datagram is sent, so this shelf does not punch "
             "toward whoever signed a bearer invite. The "
             "expected key must be learned out of band. Without "
             "--reader-invite there is no inviter to expect, so "
             "it is refused")

    punch_sync = sub.add_parser(
        "punch-sync",
        help="sync this shelf from a peer over a punched UDP path: "
        "the peer runs punch-serve toward your reflexive address "
        "while you run this toward theirs, at roughly the same "
        "time; catalog and chunks travel as UDP datagrams and "
        "are verified exactly as an HTTP sync verifies them, "
        "and idle keepalive probes hold this side's NAT "
        "mapping open between fetches. "
        "Explicit action only, no default peer; endpoint-"
        "dependent or carrier-grade NAT may still fail, and a "
        "relay remains the fallback",
    )
    punch_sync.add_argument(
        "peer", nargs="?", default=None,
        help="peer reflexive host:port, e.g. 203.0.113.9:40000 "
             "or [2001:db8::1]:40000 (omit with --invite: the "
             "invite already names the serving peer; still "
             "required with --own-invite: that invite names "
             "your address, not the serving peer's)")
    punch_sync.add_argument(
        "--local-port", type=int, default=0,
        help="local UDP port to punch from (0: OS picks; use the "
             "port reflexive-address reported so the NAT mapping "
             "can coincide with the one the peer targets)")
    punch_sync.add_argument(
        "--seconds", type=float, default=120.0,
        help="sync window, at most 3600 seconds (default 120)")
    punch_sync.add_argument(
        "--token", default=None,
        help="token agreed with the other operator (8-64 "
             "letters/digits/-/_); the token itself is never sent "
             "or printed")
    punch_sync.add_argument(
        "--invite", default=None, metavar="FILE",
        help="punch invite the serving operator handed you: the "
             "peer address and token come from the file, so no "
             "peer argument or --token is given with it (either "
             "together with --invite is refused); an expired or "
             "altered invite is refused before anything is sent")
    punch_sync.add_argument(
        "--own-invite", default=None, metavar="FILE",
        help="punch invite you issued with punch-invite naming "
             "your own reflexive address (the file the serving "
             "side consumes with punch-serve --reader-invite): "
             "the token comes from the file instead of --token, "
             "and the serving peer's reflexive host:port is "
             "still given as the peer argument, because your "
             "invite names your address, not theirs. --invite, "
             "--token, or --expect-inviter together with "
             "--own-invite, and a missing peer argument, are "
             "refused before the file is read; an expired or "
             "altered invite is refused before anything is "
             "sent. The file is a bearer secret until it "
             "expires and delivery is out of band, as with "
             "--invite")
    punch_sync.add_argument(
        "--expect-inviter", default=None, metavar="KEY",
        help="with --invite: the inviter key you expected (full "
             "64 hex, or its first 8+ characters, as with "
             "punch-invite-check); a mismatch is refused before "
             "any datagram is sent, so the check cannot be "
             "skipped by forgetting the separate "
             "punch-invite-check step. Without --invite there "
             "is no inviter to expect (with --own-invite the "
             "invite is your own), so it is refused")

    punch_invite = sub.add_parser(
        "punch-invite",
        help="write a signed, expiring punch invite naming this "
        "shelf's reflexive host:port and a freshly generated "
        "token, so the reader you hand it to runs punch-sync "
        "--invite <file> instead of hand-typing your address "
        "and an agreed token; you then punch-serve toward the "
        "reader's reflexive address with --invite <file> — or "
        "the reader issues their own invite naming their "
        "reflexive address and hands it to you, and you run "
        "punch-serve --reader-invite <file> with no address to "
        "hand-copy, and the reader presents the token from "
        "that same file with punch-sync --own-invite <file> "
        "<shelf-reflexive-host:port>. Or answer a received "
        "invite with --reply-to <received-file>: the "
        "counterpart names your reflexive address, is signed "
        "by your key, and reuses the received token, so "
        "neither side hand-types an address (it never "
        "outlives the invite it answers). The "
        "file is a bearer secret until it expires (at most 24 "
        "hours), written owner-only and never printed; delivery "
        "is out of band (or through a rendezvous server, "
        "see rendezvous-introduce) — and "
        "both operators still run their side inside the window",
    )
    punch_invite.add_argument(
        "address",
        help="the inviter's reflexive host:port, as "
             "reflexive-address reported it, e.g. "
             "203.0.113.9:40000 or [2001:db8::1]:40000 — this "
             "shelf's when the reader will punch-sync "
             "--invite, or the reader's own when the serving "
             "side will punch-serve --reader-invite and the "
             "reader will punch-sync --own-invite")
    punch_invite.add_argument(
        "file",
        help="invite file to write (owner-only; an existing file "
             "is refused unless --force)")
    punch_invite.add_argument(
        "--reply-to", default=None, metavar="FILE",
        help="punch invite you received: write a counterpart "
             "naming your reflexive address, signed by your "
             "key, reusing that invite's token, and hand it "
             "back out of band — the other side then needs no "
             "hand-typed address either (punch-serve "
             "--reader-invite <counterpart> against your "
             "punch-sync --invite <received-file>, or the "
             "mirror). The received invite is verified first "
             "and a refused one writes nothing; the "
             "counterpart never outlives it. Holding the "
             "received file already means holding its bearer "
             "token, so a counterpart grants no new power, "
             "but it is another bearer copy until expiry")
    punch_invite.add_argument(
        "--expect-inviter", default=None, metavar="KEY",
        help="with --reply-to: the key of the inviter whose "
             "invite you are answering (full 64 hex, or its "
             "first 8+ characters, as with search --curator); "
             "a mismatch is refused before anything is "
             "written. Without --reply-to there is no inviter "
             "to expect, so the flag is a usage error")
    punch_invite.add_argument(
        "--minutes", type=int, default=None,
        help="how long the invite stays valid, 1-1440 minutes "
             "(default 60; with --reply-to, the received "
             "invite's remaining window); after that both "
             "sides refuse it. With --reply-to, minutes "
             "reaching past the received invite's expiry are "
             "refused, never silently capped")
    punch_invite.add_argument(
        "--note", default="",
        help="short note for the reader (at most 200 characters, "
             "no control characters); it is signed with the "
             "invite, so the reader sees it as you wrote it")
    punch_invite.add_argument(
        "--force", action="store_true",
        help="replace an existing regular file at the invite "
             "path (a symlink is still refused)")

    punch_invite_check = sub.add_parser(
        "punch-invite-check",
        help="inspect a punch invite before punch-sync, without "
             "dialing or resolving anything and without opening "
             "or creating a shelf: verifies the signature and "
             "window, prints the inviter pseudonym and full key, "
             "the serving address, issue/expiry and time "
             "remaining, and warns that the file is a bearer "
             "credential until it expires; the token is never "
             "printed. Anyone can sign an invite with their own "
             "key, so compare the inviter key with the operator "
             "you expected — or pass --expect-inviter and let "
             "the check refuse a mismatch",
    )
    punch_invite_check.add_argument(
        "file",
        help="punch invite file to inspect (read only; nothing "
             "is dialed, resolved, or written)")
    punch_invite_check.add_argument(
        "--expect-inviter", default=None, metavar="KEY",
        help="the inviter key you expected (full 64 hex, or its "
             "first 8+ characters, as with search --curator); a "
             "mismatch is refused with a nonzero exit instead "
             "of being reported as ok")


    rendezvous_serve = sub.add_parser(
        "rendezvous-serve",
        help="run a rendezvous/signaling server for hole punching: "
             "shelves post a signed, expiring presence naming their "
             "reflexive address (rendezvous-announce), readers who "
             "know the shelf's curator key post an introduction — "
             "their signed punch invite sealed to the shelf, so "
             "this server stores opaque ciphertext — and the shelf "
             "fetches its introductions by proving it holds the "
             "key (rendezvous-fetch). No listing: presences are "
             "fetched by exact key only. In memory only; a restart "
             "forgets every presence")
    rendezvous_serve.add_argument("--host", default="127.0.0.1")
    rendezvous_serve.add_argument("--port", type=int, default=8791)
    rendezvous_serve.add_argument(
        "--tls-cert", default=None, metavar="FILE",
        help="serve over HTTPS (needs --tls-key); introductions "
             "are sealed either way, HTTPS also hides the metadata "
             "on the path")
    rendezvous_serve.add_argument("--tls-key", default=None,
                                  metavar="FILE")
    rendezvous_serve.add_argument(
        "--no-rate-limit", action="store_true",
        help="rendezvous without per-client rate limits (trusted "
             "network only)")

    rendezvous_announce = sub.add_parser(
        "rendezvous-announce",
        help="post this shelf's signed rendezvous presence (its "
             "reflexive host:port and a bounded window) to a "
             "rendezvous server, so a reader who knows this "
             "shelf's curator key can introduce themselves without "
             "an out-of-band invite file: they run "
             "rendezvous-introduce, you run rendezvous-fetch, then "
             "punch-serve --reader-invite meets their punch-sync "
             "--own-invite. Opt-in and public to anyone who knows "
             "the key and asks the same server")
    rendezvous_announce.add_argument("server", help="rendezvous "
                                     "server URL, http(s)://host:port")
    rendezvous_announce.add_argument(
        "address", help="this shelf's reflexive host:port (see "
                        "reflexive-address)")
    rendezvous_announce.add_argument(
        "--minutes", type=int, default=60,
        help="presence window, 1-1440 minutes (default 60); "
             "re-run to renew")

    rendezvous_lookup = sub.add_parser(
        "rendezvous-lookup",
        help="look up and verify a shelf's live rendezvous "
             "presence by its full curator key, without opening "
             "or creating a shelf: prints the reflexive address "
             "and expiry the signed presence names. The server "
             "answer is verified (signature, window, key) before "
             "anything in it is shown as the shelf's")
    rendezvous_lookup.add_argument("server", help="rendezvous "
                                   "server URL, http(s)://host:port")
    rendezvous_lookup.add_argument("key", help="the shelf's full "
                                   "64-hex curator key")

    rendezvous_introduce = sub.add_parser(
        "rendezvous-introduce",
        help="introduce yourself to a shelf through a rendezvous "
             "server: looks up and verifies the shelf's presence, "
             "writes your own signed punch invite naming your "
             "reflexive address to <file> (owner-only, bearer "
             "credential, token never printed), and posts that "
             "invite sealed to the shelf — the server cannot read "
             "it. Then run punch-sync --own-invite <file> "
             "<shelf address printed here> while the shelf runs "
             "rendezvous-fetch and punch-serve --reader-invite")
    rendezvous_introduce.add_argument("server", help="rendezvous "
                                      "server URL")
    rendezvous_introduce.add_argument("key", help="the shelf's full "
                                      "64-hex curator key")
    rendezvous_introduce.add_argument(
        "address", help="your reflexive host:port (see "
                        "reflexive-address)")
    rendezvous_introduce.add_argument(
        "file", help="where to write your own punch invite "
                     "(owner-only; treat it like a password)")
    rendezvous_introduce.add_argument(
        "--minutes", type=int, default=None,
        help="invite window (default: 60 minutes, or the "
             "presence's remaining window if shorter); reaching "
             "past the presence expiry is refused")
    rendezvous_introduce.add_argument(
        "--force", action="store_true",
        help="replace <file> if it already exists")

    rendezvous_fetch = sub.add_parser(
        "rendezvous-fetch",
        help="fetch this shelf's sealed rendezvous introductions "
             "(proving the curator key with a fresh signed proof; "
             "fetching consumes them), unseal and verify each "
             "reader invite, and write each owner-only under "
             "--out-dir for punch-serve --reader-invite "
             "--expect-inviter <reader key>. Introductions that "
             "do not unseal or verify are counted and refused, "
             "never written")
    rendezvous_fetch.add_argument("server", help="rendezvous "
                                  "server URL")
    rendezvous_fetch.add_argument(
        "--out-dir", default=None, metavar="DIR",
        help="directory for fetched reader invites (default: "
             "<data>/rendezvous-introductions)")

    map_cmd = sub.add_parser(
        "map-port",
        help="ask the home router (UPnP, or NAT-PMP/PCP with "
        "--protocol nat-pmp/pcp) to forward a port to this "
        "shelf for a bounded lease, so peers can reach it; prints "
        "the address to announce. Explicit action only: nothing "
        "maps a port on its own",
    )
    map_cmd.add_argument("--port", type=int, default=8788,
                         help="port this shelf serves on (default 8788)")
    map_cmd.add_argument("--external-port", type=int, default=None,
                         help="port peers dial (default: same as --port)")
    map_cmd.add_argument("--lease-minutes", type=int, default=60,
                         help="how long the mapping lasts, 1-1440 "
                         "minutes (default 60); re-run to renew")
    map_cmd.add_argument("--description-url", default="",
                         help="gateway device-description URL, if SSDP "
                         "discovery is blocked on your LAN (UPnP only)")
    map_cmd.add_argument("--protocol",
                         choices=("upnp", "nat-pmp", "pcp"),
                         default="upnp",
                         help="how to ask the router (default upnp; "
                         "nat-pmp or pcp for routers that offer "
                         "those instead)")
    map_cmd.add_argument("--gateway", default="",
                         help="router address for NAT-PMP/PCP "
                         "(default: this machine's default "
                         "gateway)")
    map_cmd.add_argument("--nonce", default="",
                         help="PCP mapping nonce (24 hex "
                         "characters) to reuse; default: the one "
                         "recorded in the data directory, or a "
                         "fresh one (PCP only)")
    map_cmd.add_argument("--timeout", type=float, default=5.0,
                         help="seconds to wait for the gateway (default 5)")

    unmap_cmd = sub.add_parser(
        "unmap-port",
        help="remove the router (UPnP, NAT-PMP, or PCP) "
        "forwarding for a port",
    )
    unmap_cmd.add_argument("--external-port", type=int, default=8788,
                           help="external port to unmap (default 8788)")
    unmap_cmd.add_argument("--port", type=int, default=8788,
                           help="internal port the shelf serves on "
                           "(NAT-PMP and PCP identify a mapping "
                           "by it; default 8788)")
    unmap_cmd.add_argument("--description-url", default="",
                           help="gateway device-description URL, if SSDP "
                           "discovery is blocked on your LAN (UPnP only)")
    unmap_cmd.add_argument("--protocol",
                           choices=("upnp", "nat-pmp", "pcp"),
                           default="upnp",
                           help="how the mapping was made (default upnp)")
    unmap_cmd.add_argument("--gateway", default="",
                           help="router address for NAT-PMP/PCP "
                           "(default: this machine's default "
                           "gateway)")
    unmap_cmd.add_argument("--nonce", default="",
                           help="PCP mapping nonce (24 hex "
                           "characters) printed by map-port; "
                           "default: the one recorded in the data "
                           "directory (PCP only)")
    unmap_cmd.add_argument("--timeout", type=float, default=5.0,
                           help="seconds to wait for the gateway (default 5)")

    read = sub.add_parser(
        "read",
        help="open the local reader (browse/search/read this shelf in a browser)",
    )
    read.add_argument("--host", default="127.0.0.1",
                      help="bind address (loopback by default; beyond loopback publishes held works)")
    read.add_argument("--port", type=int, default=8789)
    read.add_argument("--open", action="store_true", dest="open_browser",
                      help="also open the reader in your default browser")

    serve = sub.add_parser(
        "serve", help="serve this node over HTTP (or HTTPS with "
        "--tls-cert/--tls-key) for peers")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8788)
    serve.add_argument(
        "--tls-cert", default=None, metavar="FILE",
        help="certificate chain file: serve over HTTPS so catalog "
             "and chunks are not readable on the path (needs "
             "--tls-key too; peers verify against the system trust "
             "store, or pin this certificate with sync --tls-ca)",
    )
    serve.add_argument(
        "--tls-key", default=None, metavar="FILE",
        help="private key file for --tls-cert; it stays on this "
             "machine and is never copied or synced",
    )
    serve.add_argument(
        "--tls-auto", action="store_true",
        help="serve over HTTPS with a self-signed certificate kept "
             "in the data directory (generated once, then reused, "
             "so peers pin one stable file with sync --tls-ca); "
             "for a home shelf with no public certificate. Cannot "
             "be combined with --tls-cert/--tls-key",
    )
    serve.add_argument(
        "--tls-name", action="append", default=[], metavar="NAME",
        help="public DNS name or IP address peers will dial, to "
             "cover in the --tls-auto certificate (repeatable; "
             "localhost/loopback are always covered)",
    )
    serve.add_argument(
        "--no-rate-limit", action="store_true",
        help="serve without per-client/global request rate limits "
             "(trusted LAN only; a reachable shelf can otherwise be "
             "hammered at full speed)",
    )
    serve.add_argument(
        "--via-relay", default=None, metavar="URL",
        help="serve through a relay instead of binding a port: "
             "for a shelf behind carrier-grade/double NAT that no "
             "inbound connection can reach. The shelf dials out to "
             "the relay (run by someone reachable, see relay-serve) "
             "and peers sync from <relay>/s/<shelf-id>, printed at "
             "startup. The relay sees the catalog/chunks it carries "
             "but cannot forge them (signatures/hashes still verify)",
    )
    serve.add_argument(
        "--relay-token", default=None, metavar="TOKEN",
        help="registration token the relay operator shared with "
             "you (or set CYPHERLIBRARY_RELAY_TOKEN; the environment "
             "keeps it out of the process list)",
    )
    serve.add_argument(
        "--rate-limit-loopback", action="store_true",
        help="also rate-limit loopback clients (use when the shelf "
             "sits behind a reverse proxy on this machine, so remote "
             "clients do not all look like loopback)",
    )

    relay_serve = sub.add_parser(
        "relay-serve",
        help="run a relay carrying shelves no inbound connection "
             "can reach (carrier-grade/double NAT): shelves dial "
             "out to it with serve --via-relay, peers sync from "
             "<relay>/s/<shelf-id>. Registration needs the token "
             "you share with shelf owners you are willing to carry")
    relay_serve.add_argument("--host", default="127.0.0.1")
    relay_serve.add_argument("--port", type=int, default=8790)
    relay_serve.add_argument(
        "--tls-cert", default=None, metavar="FILE",
        help="serve the relay over HTTPS (needs --tls-key); the "
             "relay still sees what it carries, the path to it "
             "does not")
    relay_serve.add_argument("--tls-key", default=None, metavar="FILE")
    relay_serve.add_argument(
        "--no-rate-limit", action="store_true",
        help="relay without per-client rate limits (trusted "
             "network only)")

    args = parser.parse_args(argv)
    _load_for_command(args)
    if args.command is None:
        # The front door for a reader who just runs the program: no
        # command means "open my library". Dumping fifty advanced
        # subcommands at that person (the old argparse required-command
        # error) made the program look broken to exactly the reader it
        # exists for. Default to the reader, opening the browser, with
        # any global options (--data/--name/budgets) honoured as given.
        args.command = "read"
        args.host = "127.0.0.1"
        args.port = 8789
        args.open_browser = True
        print("Abrindo o leitor da sua biblioteca — se o navegador não "
              "abrir sozinho, abra o endereço "
              "http://127.0.0.1:8789", flush=True)
    data_dir = Path(args.data)
    if args.max_storage_mb is not None and args.max_storage_mb <= 0:
        print("--max-storage-mb must be positive", file=sys.stderr)
        return 1
    if args.max_fetch_mb_per_sync is not None and \
            args.max_fetch_mb_per_sync < 0 and \
            args.max_fetch_mb_per_sync != -1:
        print("--max-fetch-mb-per-sync must be 0 or more, or -1 "
              "for no limit", file=sys.stderr)
        return 1
    for flag, value in (
        ("--max-new-curators-per-sync", args.max_new_curators_per_sync),
        ("--max-new-curator-items-per-sync",
         args.max_new_curator_items_per_sync),
        ("--max-items-per-curator-per-sync",
         args.max_items_per_curator_per_sync),
        ("--max-signature-verifications-per-sync",
         args.max_signature_verifications_per_sync),
    ):
        if value is not None and value < -1:
            print(f"{flag} must be 0 or more, or -1 for no limit",
                  file=sys.stderr)
            return 1
    if args.command == "relay-serve":
        # No shelf is opened: a relay carries other shelves and
        # holds no catalog of its own.
        if bool(args.tls_cert) != bool(args.tls_key):
            print("--tls-cert and --tls-key must be given together",
                  file=sys.stderr)
            return 1
        token = os.environ.get("CYPHERLIBRARY_RELAY_TOKEN", "")
        generated = not token
        if generated:
            import secrets as _secrets
            token = _secrets.token_hex(16)
        try:
            from .tls import server_context
            context = (server_context(args.tls_cert, args.tls_key)
                       if args.tls_cert else None)
            server = make_relay_server(
                Relay(token), host=args.host, port=args.port,
                rate_limiter=False if args.no_rate_limit else None,
                tls_context=context)
        except (RelayError, TlsConfigError, OSError) as error:
            print(f"Refused to run relay: {error}", file=sys.stderr)
            return 1
        scheme = "https" if context is not None else "http"
        print(f"Relay serving on {scheme}://{args.host}:"
              f"{server.server_address[1]} (Ctrl+C to stop)",
              flush=True)
        if generated:
            print("Registration token (share only with shelf owners "
                  f"you are willing to carry): {token}\n"
                  "Set CYPHERLIBRARY_RELAY_TOKEN to keep the same "
                  "token across restarts; a new token means shelves "
                  "must be told it before they can re-register.",
                  flush=True)
        if not args.tls_cert and args.host not in (
                "127.0.0.1", "localhost", "::1"):
            print("Warning: plain HTTP relay — registration tokens, "
                  "catalogs, and chunks are readable on the path. "
                  "Serve with --tls-cert/--tls-key if that matters.",
                  flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    if args.command == "rendezvous-serve":
        # No shelf is opened: a rendezvous server carries signed
        # presences and sealed introductions for other shelves.
        if bool(args.tls_cert) != bool(args.tls_key):
            print("--tls-cert and --tls-key must be given together",
                  file=sys.stderr)
            return 1
        try:
            from .tls import server_context
            context = (server_context(args.tls_cert, args.tls_key)
                       if args.tls_cert else None)
            server = make_rendezvous_server(
                RendezvousStore(), host=args.host, port=args.port,
                rate_limiter=False if args.no_rate_limit else None,
                tls_context=context)
        except (RendezvousError, TlsConfigError, OSError) as error:
            print(f"Refused to run rendezvous server: {error}",
                  file=sys.stderr)
            return 1
        scheme = "https" if context is not None else "http"
        print(f"Rendezvous server on {scheme}://{args.host}:"
              f"{server.server_address[1]} (Ctrl+C to stop). "
              "Presences and sealed introductions are kept in "
              "memory only and pruned on expiry; there is no "
              "listing — presences are fetched by exact curator "
              "key, introductions only by the targeted key.",
              flush=True)
        if not args.tls_cert and args.host not in (
                "127.0.0.1", "localhost", "::1"):
            print("Warning: plain HTTP rendezvous — introductions "
                  "stay sealed, but presence addresses and posting "
                  "metadata are readable on the path. Serve with "
                  "--tls-cert/--tls-key if that matters.",
                  flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    if args.command == "rendezvous-lookup":
        # No shelf is opened, read, or created: verifying a
        # presence must work before the reader has one.
        try:
            presence = lookup_presence(args.server, args.key)
        except RendezvousError as error:
            print(f"No usable rendezvous presence: {error}",
                  file=sys.stderr)
            return 1
        remaining = presence.expires_at - int(
            datetime.datetime.now(datetime.timezone.utc).timestamp())
        print(f"Live rendezvous presence for "
              f"{pseudonym_for(presence.key)} ({presence.key}): "
              f"punch toward {presence.address}, valid until "
              f"{_invite_time_text(presence.expires_at)} "
              f"(about {_remaining_text(remaining)} left). "
              "Signature and window verified; the address is the "
              "shelf's own signed claim and may still be stale "
              "or behind endpoint-dependent/CGNAT NAT, where a "
              "relay remains the fallback.")
        return 0
    if args.command == "check-release":
        # Dispatched before any Node is constructed, like drill:
        # checking a release manifest is offline and must never
        # open, read, or create the operator's shelf — a nonexistent
        # --data directory stays nonexistent.
        try:
            manifest = load_manifest_file(Path(args.manifest))
            result = check_release_manifest(
                manifest,
                artifact_path=Path(args.artifact) if args.artifact else None,
            )
        except ValueError as error:
            print(f"Verificação de release recusada: {error}",
                  file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=1))
        else:
            print(f"Versão instalada: {result['installed_version']}")
            print(f"Versão do manifesto: {result['manifest_version']}")
            if result["update_available"]:
                print("Há uma versão mais nova no manifesto. "
                      "Isto só compara números: nada foi baixado.")
            else:
                print("Nenhuma versão mais nova no manifesto.")
            if result["artifact_checked"]:
                print(f"SHA-256 esperado: {result['expected_sha256']}")
                print(f"SHA-256 do arquivo: {result['actual_sha256']}")
                print("Artefato confere com o manifesto."
                      if result["artifact_ok"] else
                      "ARTEFATO NÃO CONFERE com o manifesto — "
                      "não use este arquivo.")
            print(result["note"])
        if result["artifact_checked"] and not result["artifact_ok"]:
            return 1
        return 0
    if args.command == "drill":
        # Dispatched before any Node is constructed, like doctor:
        # a drill rehearses on temporary shelves of its own and
        # must never open, read, or create the operator's shelf —
        # a nonexistent --data directory stays nonexistent.
        try:
            report = run_drills(
                [args.scenario] if args.scenario else None)
        except ValueError as error:
            # An unknown scenario name: the refusal argparse used
            # to give through choices=, kept as a clean exit 2 with
            # the known names, never a traceback.
            print(f"Refused: {error}", file=sys.stderr)
            raise SystemExit(2)
        if args.json:
            print(json.dumps(report.to_dict(), ensure_ascii=False,
                             indent=1))
        else:
            print(format_drill_report(report))
        return report.exit_code
    if args.command == "commons" \
            and args.commons_command == "classics" \
            and not args.check and not args.publish:
        # No shelf is opened, read, or created, like commons
        # verify: the curated list is printed from the software
        # itself, dials nothing, and must work before the
        # operator has a node or a curator key. It is a list,
        # not a collection — no text is bundled or downloaded.
        entries = classics_as_dicts()
        if args.json:
            print(json.dumps(
                {"classics": entries,
                 "bundled": False,
                 "note": "A curated list, not a collection: "
                         "nothing is bundled or downloaded. "
                         "Supply copies with add, add-many, or "
                         "fetch-list, and check that the "
                         "edition or translation in hand is "
                         "itself free to copy."},
                ensure_ascii=False, indent=1))
        else:
            print("Curated public-domain classics for the "
                  "starter commons")
            print("A list, not a collection: nothing here is "
                  "bundled or downloaded, and no shelf was "
                  "opened. Supply the copies yourself with "
                  "add, add-many, or a reviewed fetch-list, "
                  "and check the edition in hand — a modern "
                  "translation or edition may still be "
                  "copyrighted even when the work is not.")
            for entry in entries:
                language = LANGUAGE_NAMES.get(
                    entry["language"], entry["language"])
                print()
                print(f"{_printable(entry['title'])} — "
                      f"{_printable(entry['author'])} "
                      f"(first published "
                      f"{entry['first_published_year']}, "
                      f"original language: {language})")
                print(f"  Why: "
                      f"{_printable(entry['curation_note'])}")
                print(f"  Rights: "
                      f"{_printable(entry['rights_basis'])}")
        return 0
    if args.command == "commons" and args.commons_command == "verify":
        # No shelf is opened, read, or created: verifying a package
        # a stranger handed you must not touch your node, and must
        # work before you have one. Read at most cap+1 bytes, like
        # import-catalog, so the size check runs before parsing.
        try:
            data = _read_input_file(args.file, MAX_COMMONS_BYTES)
        except OSError as error:
            print(f"Não consegui ler o arquivo {args.file}: "
                  f"confira se ele existe e se o caminho está "
                  f"certo. Nada foi feito.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot read {args.file}: {error}", file=sys.stderr)
            return 1
        report = verify_commons(data)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=1))
        else:
            summary = report["summary"]
            if summary.get("name"):
                print(f"{_printable(summary['name'])} — "
                      f"{summary['works']} work(s), "
                      f"{summary['total_bytes']} bytes, version "
                      f"{summary['version']}")
                print(f"  {summary['follow_id'] or summary['collection_id']}")
                if summary["licenses"]:
                    print("  licenses stated: " + "; ".join(
                        _printable(license_text)
                        for license_text in summary["licenses"]))
            for warning in report["warnings"]:
                print(f"warning: {_printable(warning)}")
            for problem in report["problems"]:
                print(f"problem: {_printable(problem)}",
                      file=sys.stderr)
            if report["ok"]:
                print("Package verifies: signatures, identity, "
                      "works, and totals agree. License and "
                      "provenance are the curator's signed claims, "
                      "checked as present — not as true. Adopt it "
                      "with 'commons adopt <file>'; nothing was "
                      "dialed, pinned, or imported.")
            else:
                print("Package refused: fix the problems above, or "
                      "ask the curator for a corrected package. "
                      "Nothing was dialed, pinned, or imported.",
                      file=sys.stderr)
        return 0 if report["ok"] else 1
    if args.command == "punch-invite-check":
        # No shelf is opened, read, or created, like commons
        # verify: checking an invite a stranger handed you must
        # work before you have a node, must not mint a curator
        # key just to look, and dials/resolves nothing — the
        # point is to verify who signed it before punch-sync
        # sends the first datagram. A malformed expectation is
        # refused before the file is even read, so it can never
        # be mistaken for a successful check.
        expected = None
        if args.expect_inviter is not None:
            try:
                expected = _checked_expect_inviter(
                    args.expect_inviter)
            except ValueError as error:
                print(f"Invalid punch-invite-check option: {error}",
                      file=sys.stderr)
                return 2
        invite = _read_punch_invite(args.file)
        if invite is None:
            return 1
        if expected is not None \
                and not invite.inviter.startswith(expected):
            _print_inviter_mismatch(
                expected, invite, args.file,
                "This invite is NOT ok "
                "for the operator you expected — anyone can "
                "sign an invite with their own key. Do not "
                "punch-sync with it unless that full key is "
                "the operator you meant. Checking dialed and "
                "resolved nothing, and the token was not "
                "printed.")
            return 1
        remaining = invite.expires_at - int(time.time())
        print("Punch invite OK: the signature verifies and it "
              "has not expired.")
        print(f"  inviter: {pseudonym_for(invite.inviter)} "
              f"({invite.inviter})")
        print(f"  serving address: {invite.address}")
        print(f"  issued: {_invite_time_text(invite.issued_at)}")
        print(f"  expires: {_invite_time_text(invite.expires_at)} "
              f"(about {_remaining_text(remaining)} remaining; "
              f"{max(0, remaining)} seconds)")
        if invite.note:
            print(f"  note: {_printable(invite.note)}")
        if expected is not None:
            print(f"  expected inviter: matches {expected}")
        print("The signature proves only that the inviter key "
              "above signed this invite; anyone can sign an "
              "invite with their own key, so compare that key "
              "with the operator you expected (or re-run with "
              "--expect-inviter KEY) before punch-sync — and "
              "pass the same --expect-inviter to "
              "'punch-sync --invite <file>', which enforces it "
              "at dial time and refuses a mismatch before "
              "sending anything. A valid "
              "invite also does not prove the serving address "
              "is still reachable — it may be stale, and "
              "endpoint-dependent or carrier-grade NAT may "
              "still defeat the punch.")
        print("This invite is a bearer credential until it "
              "expires: anyone holding the file can sync with "
              "it, so keep it private and do not publish it. "
              "The token is not printed here.")
        print("Checking dialed and resolved nothing: no "
              "datagram was sent, the serving address was not "
              "looked up, and no shelf was opened or created. "
              "Only an explicit punch-sync sends anything.")
        return 0
    if args.command == "doctor":
        # Audited directly on disk, before any Node is constructed:
        # loading a node creates the directory, rewrites derived
        # state, silently drops corrupt chunks, and refuses to
        # start on some corrupt files — exactly what an audit must
        # instead report, unchanged.
        report = audit_shelf(
            data_dir,
            max_storage_bytes=(
                int(args.max_storage_mb * 1024**2)
                if args.max_storage_mb is not None else None
            ),
        )
        if args.json:
            print(json.dumps(report.to_dict(), ensure_ascii=False,
                             indent=1))
        else:
            print(format_report(report))
        return report.exit_code
    if args.command == "repair":
        # Like doctor, directly on disk before any Node exists:
        # loading a node would silently drop the corrupt chunks
        # and refuse to start on the corrupt state files that
        # repair is here to report and, where provably safe, fix.
        report = repair_shelf(data_dir, apply=args.apply)
        if args.json:
            print(json.dumps(report.to_dict(), ensure_ascii=False,
                             indent=1))
        elif report.shelf_missing:
            print(f"Não há prateleira na pasta {data_dir} — confira "
                  f"o caminho passado em --data. O conserto nunca "
                  f"cria uma prateleira nova.", file=sys.stderr)
            print(f"Cannot repair: no shelf directory at {data_dir}; "
                  f"check --data (repair never creates a shelf).",
                  file=sys.stderr)
        else:
            # Portuguese first, like doctor and restore: the person
            # who was sent to the terminal reads the summary in
            # their language; the full English report follows,
            # labelled as the technical detail it is.
            if report.unfixable_count:
                print(f"Conserto da prateleira em {data_dir}: "
                      f"{report.actions} conserto(s) "
                      f"{'aplicado(s)' if report.apply else 'possível(is), nada foi mudado'}, "
                      f"mas {report.unfixable_count} problema(s) "
                      f"o conserto não resolve — o detalhe abaixo "
                      f"diz, um por um, qual é o caminho.")
            elif report.actions:
                print(f"Conserto da prateleira em {data_dir}: "
                      f"{report.actions} conserto(s) "
                      f"{'aplicado(s)' if report.apply else 'possível(is) — nada foi mudado; rode de novo com --apply para aplicar'}.")
            else:
                print(f"Conserto da prateleira em {data_dir}: nada "
                      f"para consertar — nenhum pedaço solto ou "
                      f"danificado e nenhuma anotação estragada. "
                      f"(O comando doctor faz a conferência "
                      f"completa; o conserto só mexe no que é "
                      f"seguro.)")
            print()
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:")
            print(format_repair_report(report))
        return report.exit_code
    if args.command == "backup":
        # Like doctor, directly on disk before any Node exists:
        # loading a node would rewrite derived state and refuse to
        # start on corrupt files, and backing up a damaged shelf
        # must stay possible.
        try:
            report = create_backup(
                data_dir, Path(args.file),
                include_keys=args.include_keys)
        except BackupError as error:
            print(f"Refused backup: {error}", file=sys.stderr)
            return 1
        print(f"Backup written to {args.file}: {report.files} "
              f"file(s), {report.total_bytes} bytes of shelf.")
        for skipped in report.skipped:
            print(f"  skipped {_printable(skipped.path)}: "
                  f"{skipped.reason}")
        if report.skipped_omitted:
            print(f"  ... and {report.skipped_omitted} more "
                  f"skipped file(s) not listed")
        if report.includes_keys:
            print("WARNING: this backup includes your key files "
                  "and is not encrypted — anyone holding it can "
                  "sign as you. Store it like a key, and encrypt "
                  "it yourself if it leaves this machine.")
        elif args.include_keys:
            print("No key files were found on this shelf, so none "
                  "are in the backup.")
        else:
            print("Key files were not included: a shelf restored "
                  "from this backup starts as a new pseudonym. "
                  "Back the keys up separately, or re-run with "
                  "--include-keys and guard the archive like a "
                  "key.")
        if report.damaged:
            # The copy is still worth having; pretending it is a
            # healthy shelf is not. Named by title, in both
            # languages the shelf's owner may be reading.
            print(f"WARNING: this shelf was already damaged when "
                  f"the copy was made — {report.corrupt_chunks} "
                  f"chunk(s) no longer hash to their name, "
                  f"{report.damaged_works_total} work(s) damaged or "
                  f"incomplete. The copy carries that damage; it "
                  f"does not repair it.")
            print("Aviso: estas obras já estavam danificadas ou "
                  "incompletas antes da cópia:")
            for work in report.damaged_works:
                print(f"  - {_printable(work.title or work.work_id)}: "
                      f"{work.corrupt_chunks} bloco(s) danificado(s), "
                      f"{work.missing_chunks} faltando, de "
                      f"{work.total_chunks}")
            if report.damaged_works_total > len(report.damaged_works):
                print(f"  ... e mais "
                      f"{report.damaged_works_total - len(report.damaged_works)}"
                      f" obra(s)")
            if report.unreferenced_corrupt_chunks:
                print(f"  ({report.unreferenced_corrupt_chunks} "
                      f"bloco(s) danificado(s) não pertencem a "
                      f"nenhuma obra guardada)")
        print("Keep a copy off this machine — a backup on the "
              "same disk protects against neither disk failure "
              "nor theft — and run doctor on the shelf now and "
              "after any restore.")
        return 0
    if args.command == "restore":
        try:
            report = restore_backup(Path(args.file), data_dir)
        except BackupError as error:
            print(f"Restauração recusada: {error}", file=sys.stderr)
            return 1
        # The manifest proves the archive is internally
        # consistent, not that the shelf inside it is healthy —
        # that is doctor's question, asked now while the operator
        # is watching. Files stay restored either way: they are
        # what the backup held.
        audit = audit_shelf(
            data_dir,
            max_storage_bytes=(
                int(args.max_storage_mb * 1024**2)
                if args.max_storage_mb is not None else None
            ),
        )
        incomplete = bool(report.quarantined_total
                          or report.damaged_works_total
                          or report.lost_state_files
                          or audit.problems)
        # Portuguese first, for the person who ran these commands
        # from the window's page (hidden clients 2026-12-18: she
        # used to read a whole English audit first — "this copy is
        # lost", "sync from a peer", a network that does not exist
        # — and only then learn that 46 of 47 works were back).
        # The real way onward is here; the English technical
        # detail follows, without doctor's peer suggestions.
        if report.salvaged:
            print("A cópia estava cortada: o fim do arquivo não "
                  "estava lá, como acontece numa cópia interrompida "
                  "para um disco externo. O LIV leu a parte que "
                  "sobrou e conferiu cada arquivo por hash, "
                  "exatamente como numa cópia inteira — o que "
                  "voltou está provado, e o arquivo cortado não foi "
                  "tocado.")
        if report.quarantined_total or report.damaged_works_total \
                or report.lost_state_files:
            print(f"Restauração concluída, com o dano nomeado: "
                  f"{report.works_whole} de {report.works_total} "
                  f"obra(s) voltaram inteiras, na pasta {data_dir}; "
                  f"o catálogo que conferiu também voltou, então a "
                  f"prateleira sabe o nome de cada livro, inclusive "
                  f"dos que não voltaram inteiros.")
            for work in report.damaged_works:
                print(f"  - {_printable(work.title or work.work_id)}: "
                      f"{work.corrupt_chunks + work.missing_chunks} "
                      f"de {work.total_chunks} bloco(s) não voltaram "
                      f"provados — esta obra não voltou inteira")
            if report.damaged_works_total > len(report.damaged_works):
                print(f"  ... e mais "
                      f"{report.damaged_works_total - len(report.damaged_works)}"
                      f" obra(s) danificada(s)")
            if report.lost_state_files:
                names = {
                    "curator.key": "a sua chave (curator.key)",
                    "node.key": "a chave da prateleira (node.key)",
                    "drafts.json": "os rascunhos (drafts.json)",
                    "reading.json": "o progresso de leitura "
                                    "(reading.json)",
                    "notes.json": "as notas (notes.json)",
                }
                print("Não voltaram, porque faltavam na parte que "
                      "sobrou ou não conferiram: "
                      + "; ".join(names.get(name, name)
                                  for name in report.lost_state_files)
                      + ". Nada sem conferência entra na prateleira.")
            if report.quarantined_total:
                print(f"{report.quarantined_total} bloco(s) que não "
                      f"voltaram provados estão nomeados na pasta quarantine, "
                      f"dentro de {data_dir}, com um bilhete "
                      f"(README.txt) dizendo o motivo de cada um: "
                      f"nenhum entrou como livro íntegro e nenhum "
                      f"foi apagado.")
            print("O que fazer com cada obra que não voltou: se ela "
                  "veio com o próprio LIV, traga ela de volta pela "
                  "ficha dela no LIV; se é um arquivo seu e você "
                  "ainda tem ele, adicione ele de novo; ou restaure "
                  "outra cópia, se você tiver. Esse é o caminho "
                  "real hoje — não existe uma rede viva de "
                  "voluntários de onde sincronizar, e esta resposta "
                  "não vai mandar você para uma.")
        elif audit.problems:
            print(f"Restauração concluída: cada arquivo da cópia "
                  f"conferiu e {report.works_whole} de "
                  f"{report.works_total} obra(s) estão inteiras, mas "
                  f"a auditoria da prateleira achou "
                  f"{len(audit.problems)} problema(s) no que a cópia "
                  f"carregava. Os arquivos ficam como estão — são o "
                  f"que a cópia tinha. O detalhe técnico vem abaixo.")
        else:
            print(f"Restauração concluída: {report.works_whole} de "
                  f"{report.works_total} obra(s) inteiras, nada em "
                  f"quarentena, na pasta {data_dir}.")
        if report.includes_keys:
            print("A sua chave voltou junto, guardada só para você: "
                  "esta prateleira assina como a mesma pessoa de "
                  "antes.")
        else:
            print("Nenhuma chave voltou nesta cópia: a prateleira "
                  "tem os livros e o catálogo, e assina como uma "
                  "pessoa nova, a menos que você restaure a chave "
                  "de outro lugar.")
        if incomplete:
            print("Código de saída 3: a prateleira voltou, mas "
                  "incompleta — nem fracasso total, nem sucesso "
                  "total. (0 é inteira; 1 é recusa, nada "
                  "restaurado.)")
        print()
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Restored {report.files} file(s), "
              f"{report.total_bytes} bytes, into {data_dir} "
              f"(backup made {_date_of(report.created_at)}"
              + (", salvaged from a copy with no readable central "
                 "directory" if report.salvaged else "") + ").")
        if not audit.findings:
            print("OK: no problems or warnings. Every held work "
                  "assembles and verifies, and the catalog "
                  "signatures check out.")
        else:
            # Messages only, bounded: doctor's suggestions still
            # say "sync from a peer", and no living volunteer
            # network exists to send anyone to. The Portuguese
            # summary above carries the real way onward.
            for finding in audit.findings[:20]:
                label = "PROBLEM" if finding.severity == "problem" \
                    else "warning"
                print(f"{label} [{finding.check}] {finding.message}")
            if len(audit.findings) > 20:
                print(f"... and {len(audit.findings) - 20} more "
                      f"finding(s)")
            print(f"Result: {len(audit.problems)} problem(s), "
                  f"{len(audit.warnings)} warning(s). The restored "
                  f"files stay as they are — they are what the "
                  f"backup held.")
        # 3, not 1: a shelf that came back incomplete is not a
        # refusal, and a script (or a person reading PowerShell)
        # must be able to tell "46 of 47, named" from "nothing
        # was restored" and from "whole".
        return 3 if incomplete else 0
    def _budget(value, default):
        # Flag absent: the node's own default. -1: no limit.
        if value is None:
            return default
        return None if value == -1 else value

    if getattr(args, "command", None) == "read":
        # The reader's first seconds used to be silence: loading a
        # stocked shelf takes seconds, and a person who just asked
        # to read saw a blank terminal that read as a hang (hidden
        # clients on 0.42.48, common and hurried). Say it is opening,
        # in Portuguese, before the load -- the address line follows
        # when the server is actually listening.
        print("Abrindo o leitor…", flush=True)
    try:
        node = Node(
            name=args.name, path=data_dir,
            max_storage_bytes=(
                int(args.max_storage_mb * 1024**2)
                if args.max_storage_mb is not None else None
            ),
            max_new_curators_per_sync=_budget(
                args.max_new_curators_per_sync,
                DEFAULT_MAX_NEW_CURATORS_PER_SYNC),
            max_new_curator_items_per_sync=_budget(
                args.max_new_curator_items_per_sync,
                DEFAULT_MAX_NEW_CURATOR_ITEMS_PER_SYNC),
            max_items_per_curator_per_sync=_budget(
                args.max_items_per_curator_per_sync,
                DEFAULT_MAX_ITEMS_PER_CURATOR_PER_SYNC),
            max_fetch_bytes_per_sync=(
                DEFAULT_MAX_FETCH_BYTES_PER_SYNC
                if args.max_fetch_mb_per_sync is None
                else None if args.max_fetch_mb_per_sync == -1
                else int(args.max_fetch_mb_per_sync * 1024**2)),
            max_signature_verifications_per_sync=_budget(
                args.max_signature_verifications_per_sync,
                DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_SYNC),
        )
    except ValueError as error:
        # The fail-closed refusals (an unreadable trust list,
        # pinning policy, or declined list) arrive here as one
        # English sentence; a person sent to the terminal meets
        # Portuguese first, like everywhere else in M1, with the
        # original kept as the labelled technical detail.
        print("A prateleira não pôde ser aberta do jeito que "
              "está — nada foi mudado. O detalhe técnico abaixo "
              "diz o motivo e o caminho.", file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        print(str(error), file=sys.stderr)
        return 1

    # A damaged catalog file must never read as an empty shelf
    # (hidden clients, 2026-12-24): read commands say so on
    # stderr, and a command that would save the catalog refuses
    # while the damaged bytes are unreadable, so an add cannot
    # overwrite the only copy of what they still hold.
    if node.state_files_unreadable:
        print("Aviso: estes arquivos da prateleira estão "
              "danificados e não puderam ser lidos: "
              + ", ".join(node.state_files_unreadable)
              + ". Eles ficaram intocados e nenhuma gravação "
              "deste processo vai substituí-los; rode 'doctor' "
              "para ver o dano e restaure de uma cópia de "
              "segurança, se você tiver uma.", file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        print("Warning: these shelf files are damaged and could "
              "not be read: "
              + ", ".join(node.state_files_unreadable)
              + ". They were left untouched and no save in this "
              "process will replace them; run 'doctor' to see "
              "the damage, and restore from a safety copy if "
              "you have one.", file=sys.stderr)
    if node.records_load_problem:
        print("Aviso: o arquivo de fichas da prateleira está "
              "danificado — o detalhe técnico abaixo diz o que "
              "foi encontrado. Rode 'doctor' para ver o dano e "
              "restaure de uma cópia de segurança, se você "
              "tiver uma.", file=sys.stderr)
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:", file=sys.stderr)
        print(f"Warning: {node.records_load_problem}",
              file=sys.stderr)
        if node.records_load_unreadable and args.command in (
                "add", "add-many", "fetch-list", "import-catalog",
                "sync", "sync-known"):
            print("Recusado: conserte ou apague o records.json "
                  "primeiro (faça uma cópia dele, se você pode "
                  "precisar dele) e rode este comando de novo.",
                  file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print("Refused: fix or delete records.json first "
                  "(make a copy of it if you may need it), then "
                  "run this command again.", file=sys.stderr)
            return 1

    if args.command == "add":
        path = Path(args.file)
        # A work enters under a signed record and replicates to
        # other shelves, so the bytes must be the file the
        # operator means: a symbolic link planted in a downloaded
        # folder (say, a book name pointing at a private file)
        # used to be followed and signed in silence (hidden
        # clients on 0.42.3, tech F2; bulk import already refused
        # links for the same reason). Naming the real file is
        # always open. The size is stated before anything is
        # read, under the same per-work cap fetch-list and bulk
        # import already share, so a giant file is refused from
        # its size, never read whole first (tech F3).
        if path.is_symlink():
            print("Recusado: o caminho que você deu é um atalho "
                  "(link simbólico) para outro arquivo, e uma "
                  "obra assinada precisa ser o arquivo de verdade "
                  "— nada foi guardado. Dê o caminho do arquivo "
                  "real e tente de novo.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Refused: {args.file} is a symbolic link; "
                  "add the real file it points to.",
                  file=sys.stderr)
            return 1
        try:
            file_size = path.stat().st_size
        except OSError:
            file_size = None
        if file_size is not None and file_size > 512 * 1024**2:
            print(f"Recusado: esse arquivo tem {file_size} bytes, "
                  f"acima do limite de {512 * 1024**2} bytes "
                  f"(512 MiB) por obra — nada foi guardado. "
                  f"Divida a obra ou publique-a em partes "
                  f"menores.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Refused: {args.file} is {file_size} bytes; "
                  f"the cap is {512 * 1024**2} bytes per work.",
                  file=sys.stderr)
            return 1
        try:
            data = _read_input_file(args.file)
        except OSError as error:
            print(f"Não consegui ler o arquivo {args.file}: "
                  f"confira se ele existe e se o caminho está "
                  f"certo. Nada foi guardado.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot read {args.file}: {error}",
                  file=sys.stderr)
            return 1
        title, author, year = args.title, args.author, args.year
        language, isbn, doi = args.language, args.isbn, args.doi
        license_text = args.license
        tags = [t.strip() for t in args.tags.split(",") if t.strip()]
        # The name is a claim, checked before anything is signed,
        # --title or not: a photo renamed .epub used to be signed
        # and never open. Only a false or provably broken
        # EPUB/PDF/TXT/MD/DOCX claim is refused; any other file
        # enters under its real name. The
        # metadata read on the way through is reused below when it
        # is the metadata the operator asked for.
        try:
            checked = check_claimed_format(path.suffix, data)
        except ClaimedFormatError as error:
            print("Recusado: o arquivo não é o que o nome dele "
                  "diz, ou está quebrado — nada foi guardado. "
                  "Confira o arquivo e o nome dele e tente de "
                  "novo.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Refused: {_printable(str(error))}", file=sys.stderr)
            return 1
        # What the file stated that will not be signed, said out
        # loud once the refusals below have passed: a placeholder
        # discarded in silence here left a work authorless with no
        # word about why, while the window's batch already told.
        metadata_notes: list[str] = []
        junk_title = ""
        if args.use_epub_metadata or args.use_pdf_metadata:
            kind = "EPUB" if args.use_epub_metadata else "PDF"
            if checked is not None and \
                    path.suffix.lower() == "." + kind.lower():
                found = checked
            else:
                extract = (extract_epub_metadata if args.use_epub_metadata
                           else extract_pdf_metadata)
                try:
                    found = extract(data)
                except MetadataError as error:
                    print(f"Recusado: não consegui ler as "
                          f"informações dentro do {kind} — nada "
                          f"foi guardado.", file=sys.stderr)
                    print("Detalhe técnico, em inglês, para quem "
                          "for investigar:", file=sys.stderr)
                    print(f"Refused {kind} metadata: {error}",
                          file=sys.stderr)
                    return 1
            # Explicit fields win; the file only fills gaps. Rights
            # text is copied verbatim into the license field, not
            # interpreted: check it before you sign the record.
            title = title or found.title
            author = author or found.author
            year = year if year is not None else found.year
            language = language or found.language
            isbn = isbn or found.isbn
            doi = doi or found.doi
            license_text = license_text or found.rights
            tags = tags or found.tags
            print(f"Informações lidas de dentro do {kind} "
                  f"(o que você digitar vale mais):")
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:")
            print(f"Metadata read from the {kind} (explicit options win):")
            for label, value in (
                ("title", found.title), ("author", found.author),
                ("year", _year_words(found.year)),
                ("language", found.language),
                ("isbn", found.isbn), ("doi", found.doi),
                ("rights", found.rights),
                ("tags", ", ".join(found.tags)),
            ):
                if value:
                    print(f"  {label}: {_printable(str(value))}")
            # Only what the file stated is judged: a title or
            # author given here stands, even that very word, and
            # "Anonymous" never reaches this -- it is a claim.
            junk_title = found.junk_title
            if found.junk_author:
                metadata_notes.append(
                    placeholder_words("author", found.junk_author)
                    + ("; the author you gave stands"
                       if author.strip() else
                       ", so this work enters without an author "
                       "(give --author to name one)"))
            if junk_title and title.strip():
                metadata_notes.append(
                    placeholder_words("title", junk_title)
                    + "; the title you gave stands")
        if not title.strip():
            if junk_title:
                _refused_pt(
                    "Não adicionei a obra: ela precisa de um "
                    "título — o arquivo traz só a palavra que um "
                    "programa escreve quando ninguém digitou um. "
                    "Dê um título com --title, mesmo essa palavra "
                    "mesma, se a obra se chama assim de verdade. "
                    "Nada foi guardado.",
                    "Refused: "
                    + _printable(placeholder_words("title",
                                                   junk_title))
                    + "; give --title, even that very word if the "
                    "work is really called so")
            else:
                _refused_pt(
                    "Não adicionei a obra: ela precisa de um "
                    "título. Dê um com --title, ou use "
                    "--use-epub-metadata / --use-pdf-metadata num "
                    "arquivo que declare um. Nada foi guardado.",
                    "add needs --title, or --use-epub-metadata / "
                    "--use-pdf-metadata on a file that states one")
            return 1
        problem = year_signing_problem(year)
        if problem:
            # Named here, not left to catalog validation, whose
            # refusal blamed the title's characters for a year.
            _refused_pt(
                "Não adicionei a obra: o ano tem um problema "
                "nomeado no detalhe abaixo. Conserte o ano, ou "
                "deixe ele de fora. Nada foi guardado.",
                f"Refused: {problem}")
            return 1
        for note in metadata_notes:
            print(f"  note: {_printable(note)}")
        future = future_year_note(year)
        if future:
            # A warning on stderr, where scripts see it, and the
            # year signed as stated: dated ahead on purpose is a
            # real thing, a silent 2099 was the finding.
            print(f"Warning: {future}; it is signed as stated.",
                  file=sys.stderr)
        kind = non_book_kind(path.suffix, data)
        if kind:
            # The operator typed the command, so this door does
            # not stop for the reader's separate confirmation --
            # but a program or an archive never enters in silence
            # here either, and scripts see the warning on stderr.
            print(f"Warning: {_printable(path.name)} is not a "
                  f"known book or document format ({kind}); it "
                  "will be signed under its real format and other "
                  "shelves may replicate it.", file=sys.stderr)
        identity = _load_or_create_identity(data_dir)
        # The same add twice must not mint a second identical
        # record in silence: three identical adds left three
        # identical rows in list/search and a "3 records, 1 work"
        # shelf nobody could explain (hidden clients on
        # 0.40.11, hurried F1). When this shelf's own curator
        # already signed a record for these exact bytes with
        # exactly these fields, the work is already here: say
        # so and sign nothing. A changed field is a genuinely
        # new record (a corrected ficha) and still goes through.
        _wanted = {
            "title": title, "author": author, "year": year,
            "language": language, "edition": args.edition,
            "isbn": isbn, "doi": doi, "license": license_text,
            "provenance": args.provenance, "tags": tags,
            "format": path.suffix.lower().lstrip("."),
            "edition_of": args.edition_of,
        }
        for _kept in node.records_for(work_id_for(data)):
            if _kept.curator != identity.public_key_hex:
                continue
            if all(getattr(_kept, _field) == _value
                   for _field, _value in _wanted.items()):
                print(f"Esta obra já está nesta prateleira com "
                      f"esta mesma ficha: {_printable(_kept.title)!r}"
                      f" — nada foi guardado de novo. Para criar "
                      f"outra ficha dela, mude algum campo (por "
                      f"exemplo o título ou a edição).")
                print("Detalhe técnico, em inglês, para quem for "
                      "investigar:")
                print(f"Already here: {_kept.title!r}")
                print(f"  work ID:  {_kept.work_id}")
                print(f"  record:   {_kept.record_id} by "
                      f"{_kept.curator_pseudonym}")
                return 0
        try:
            record = node.add_work(
                data,
                identity,
                title=title,
                author=author,
                year=year,
                language=language,
                edition=args.edition,
                isbn=isbn,
                doi=doi,
                license=license_text,
                provenance=args.provenance,
                tags=tags,
                format=path.suffix,
                edition_of=args.edition_of,
            )
        except ValueError as error:
            _refused_pt(
                "Não adicionei a obra: a ficha tem um problema "
                "no campo nomeado no detalhe abaixo. Conserte "
                "esse campo e adicione de novo — nada foi "
                "guardado.",
                f"Refused: {error}")
            return 1
        print(f"Obra guardada nesta prateleira: "
              f"{_printable(record.title)!r} — {record.size} bytes "
              f"em {record.chunk_count} parte(s). Ela continua "
              f"guardada aqui mesmo quando você fechar o LIV.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Added {record.title!r}")
        print(f"  work ID:  {record.work_id}")
        print(f"  record:   {record.record_id} by {record.curator_pseudonym}")
        print(f"  {record.size} bytes in {record.chunk_count} chunk(s), pinned on {node.name}")
        return 0

    if args.command == "add-many":
        try:
            plan = plan_bulk_import(
                args.folder,
                held_work_ids={wid for wid in node.pinned
                               if node.has_work(wid)},
                recursive=args.recursive, language=args.language,
                license=args.license, provenance=args.provenance,
                tags=[t.strip() for t in args.tags.split(",") if t.strip()],
            )
        except BulkError as error:
            print(f"Refused bulk import: {error}", file=sys.stderr)
            return 1
        for item in plan.ready:
            print(f"  add  {_printable(item.path.name)}: "
                  f"{_printable(item.title)!r}"
                  f"{f' — {_printable(item.author)}' if item.author else ''}"
                  f"{f' ({_year_words(item.year)})' if item.year else ''}"
                  f" [{item.format}, title from {item.title_source}]"
                  f" license: {_printable(item.license) or '(none stated)'}")
            for note in item.notes:
                print(f"       note: {_printable(note)}")
        for item in plan.skipped:
            print(f"  skip {_printable(item.path.name)}: "
                  f"{_printable(item.reason)}")
        print(f"Plan: {len(plan.ready)} to add "
              f"({plan.ready_bytes} bytes), {len(plan.skipped)} skipped.")
        if not args.apply:
            print("Dry run: nothing signed or pinned. Check titles and "
                  "licenses above, then re-run with --apply.")
            return 0
        if not plan.ready:
            print("Nothing to add.", file=sys.stderr)
            return 1
        identity = _load_or_create_identity(data_dir)
        report = apply_bulk_import(node, identity, plan)
        for path, reason in report.skipped:
            print(f"  skip {_printable(path.name)}: {_printable(reason)}")
        print(f"Bulk import: {report}. Records are signed by "
              f"{identity.pseudonym}; works are pinned on {node.name}.")
        return 0

    if args.command == "fetch-list":
        if args.timeout <= 0:
            print("--timeout must be positive", file=sys.stderr)
            return 1
        proxy = _checked_proxy(args.proxy)
        if proxy is False:
            return 1
        # Read at most cap+1 bytes, like import-catalog: the size
        # check must run before a giant file is loaded whole.
        try:
            data = _read_input_file(args.file, MAX_LIST_BYTES)
        except OSError as error:
            print(f"Não consegui ler o arquivo {args.file}: "
                  f"confira se ele existe e se o caminho está "
                  f"certo. Nada foi feito.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot read {args.file}: {error}",
                  file=sys.stderr)
            return 1
        try:
            plan = parse_fetch_list(
                data, allow_http=args.allow_http,
                allow_private=args.allow_private)
        except FetchListError as error:
            _refused_pt(
                "Recusei a lista de obras: ela tem um problema "
                "nomeado no detalhe abaixo. Nada foi baixado, "
                "assinado ou guardado.",
                f"Refused fetch list: {error}")
            return 1
        for entry in plan.ready:
            print(f"  fetch {_printable(entry.url)}: "
                  f"{_printable(entry.title) or '(title from file metadata)'!r}"
                  f"{f' — {_printable(entry.author)}' if entry.author else ''}"
                  f" [{entry.format}]"
                  f" license: {_printable(entry.license or args.license) or '(from file, or skipped)'}"
                  f"{' sha256-pinned' if entry.sha256 else ''}")
        for entry in plan.skipped:
            print(f"  skip {_printable(entry.url) or '(no url)'}: "
                  f"{_printable(entry.problem)}")
        print(f"Plan: {len(plan.ready)} to fetch, "
              f"{len(plan.skipped)} skipped.")
        if not args.apply:
            print("Dry run: nothing dialed, signed, or pinned. Check "
                  "the URLs and licenses above, then re-run with "
                  "--apply. Only fetch lists from curators you trust: "
                  "a DNS name can resolve inside your network even "
                  "when the address looks public."
                  + (f" With --apply, downloads would go through "
                     f"SOCKS5 proxy {proxy} and nowhere else."
                     if proxy is not None else ""))
            return 0
        if not plan.ready:
            print("Nothing to fetch.", file=sys.stderr)
            return 1
        identity = _load_or_create_identity(data_dir)
        if proxy is not None:
            print(f"Fetching through SOCKS5 proxy {proxy}; "
                  "collections see the proxy's network, not this "
                  "address, and a proxy failure fetches nothing "
                  "directly.")
        try:
            report = apply_fetch_list(
                node, identity, plan, language=args.language,
                license=args.license, provenance=args.provenance,
                tags=[t.strip() for t in args.tags.split(",") if t.strip()],
                allow_http=args.allow_http,
                allow_private=args.allow_private, timeout=args.timeout,
                proxy=proxy)
        except FetchListError as error:
            _refused_pt(
                "Recusei a lista de obras: ela tem um problema "
                "nomeado no detalhe abaixo. Nada foi baixado, "
                "assinado ou guardado.",
                f"Refused fetch list: {error}")
            return 1
        for title, work_id in report.added:
            print(f"  added {_printable(title)!r} {work_id}")
        for url, reason in report.skipped:
            print(f"  skip {_printable(url)}: {_printable(reason)}")
        for note in report.notes:
            print(f"  note: {_printable(note)}")
        print(f"Fetch list: {report}. Records are signed by "
              f"{identity.pseudonym}; works are pinned on {node.name}.")
        return 0 if report.added else 1

    if args.command == "search":
        # A declared cap, not a silent one: the reader has always
        # cut a typed query at MAX_QUERY_LENGTH, but the terminal
        # search accepted a query of any length and said nothing
        # about a limit (hidden clients on 0.40.11, tech F3 --
        # measured cost is linear, so this is honesty, not a
        # rescue). The terminal says, in Portuguese first, that
        # the query was cut and to what length, then searches
        # with exactly the cut query.
        if len(args.query) > MAX_CLI_QUERY_LENGTH:
            print(f"Consulta longa demais: busquei só os "
                  f"primeiros {MAX_CLI_QUERY_LENGTH} caracteres "
                  f"(a consulta tinha {len(args.query)}).")
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:")
            print(f"Query truncated to the declared cap of "
                  f"{MAX_CLI_QUERY_LENGTH} characters before "
                  f"searching.")
            args.query = args.query[:MAX_CLI_QUERY_LENGTH]
        try:
            filters = SearchFilters(
                languages=tuple(args.language),
                formats=tuple(args.format), tags=tuple(args.tag),
                author=args.author, year_from=args.year_from,
                year_to=args.year_to, curator=args.curator,
                held_only=args.held_only)
        except ValueError as error:
            _refused_pt(
                "Não busquei: um dos filtros da busca não vale "
                "— confira o valor no detalhe abaixo e tente de "
                "novo. Nada foi buscado.",
                f"Invalid search filter: {error}")
            return 2
        if args.limit <= 0:
            _refused_pt(
                "Não busquei: o limite (--limit) precisa ser um "
                "número positivo. Nada foi buscado.",
                "Invalid search filter: --limit must be positive")
            return 2
        if args.full_text and filters.active:
            _refused_pt(
                "Não busquei: os filtros por faceta valem para a "
                "busca no catálogo, e a busca dentro das obras "
                "(--full-text) não aceita esses filtros. Escolha "
                "um dos dois jeitos. Nada foi buscado.",
                "Facet filters narrow the catalog search; "
                "--full-text searches inside held works and does "
                "not take them.")
            return 2
        if not args.query and not filters.active and not args.full_text:
            _refused_pt(
                "Não busquei: diga o que procurar, ou use os "
                "filtros (--language/--format/--tag/--author/"
                "--year-from/--year-to/--curator/--held-only) "
                "para passear pelo catálogo. Nada foi buscado.",
                "Give a query, or facet filters to browse by "
                "(--language/--format/--tag/--author/--year-from/"
                "--year-to/--curator/--held-only).")
            return 2

    if args.command == "search" and args.full_text:
        _ft_last_print = [0.0]
        _ft_last_shown = [None]

        def _ft_progress(phase, done, total, current):
            # The first search inside the books is the slow one;
            # silence reads as a hang. Real counts on stderr, so
            # stdout stays the answer alone. Every change of the
            # count is printed as it happens -- the node calls
            # again the moment a work is finished and saved, so
            # the number on screen is the number already saved,
            # never books behind it -- and while one slow work
            # holds the count still, the node's half-second
            # heartbeat repeats the line at least once a second
            # saying it is still on that work, so the count never
            # sits frozen at "0 de 49" for seconds (hidden
            # clients, 0.42.45 and 0.42.47).
            now = time.monotonic()
            shown = (phase, done, total, current)
            repeat = shown == _ft_last_shown[0]
            if repeat and now - _ft_last_print[0] < 0.9:
                return
            if not repeat:
                _ft_last_shown[0] = shown
            _ft_last_print[0] = now
            step = ("Lendo as obras" if phase == "reading"
                    else "Procurando nas obras")
            print(f"{step}: {done} de {total}"
                  + (f" — {_printable(current)}" if current else "")
                  + (" — ainda nesta obra…" if repeat else "…"),
                  file=sys.stderr, flush=True)

        try:
            report = node.search_full_text(
                args.query, limit=args.limit, progress=_ft_progress)
        except KeyboardInterrupt:
            node.fulltext_index.save_if_dirty()
            ready, total_held = node.fulltext_resume_counts()
            remaining = max(total_held - ready, 0)
            if total_held and remaining == 0:
                print("Busca interrompida. Todas as "
                      f"{total_held} obra(s) guardadas aqui já "
                      "ficaram lidas e guardadas: rodar a mesma "
                      "busca de novo só procura, sem ler de novo.",
                      file=sys.stderr)
            elif total_held:
                print("Busca interrompida. Já ficaram lidas e "
                      f"guardadas {ready} de {total_held} obra(s); "
                      f"faltam {remaining}. Rodar a mesma busca de "
                      "novo continua de onde parou e só lê as que "
                      "faltam.", file=sys.stderr)
            else:
                print("Busca interrompida. O que já foi lido "
                      "ficou guardado: rodar a mesma busca de novo "
                      "continua de onde parou.", file=sys.stderr)
            return 130
        part_ids = {r.work_id for r in
                    report.partial + report.in_part}
        if not report.hits:
            print("Nada foi achado dentro das obras guardadas "
                  "aqui com essas palavras.")
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:")
            print("No matches in the text searched; a work "
                  "named below that was not searched inside, or "
                  "was searched only in part, may still carry "
                  "the word in what stayed out."
                  if part_ids or report.unsearched
                  or report.does_not_open_here
                  or report.skipped_works else
                  "No matches inside held works.")
        for hit in report.hits:
            record = hit.record
            where = f" ({hit.location})" if hit.location else ""
            print(f"{_printable(record.title)} — "
                  f"{_printable(record.author) or 'unknown author'}"
                  f" [{_printable(record.format) or '?'}]{where}, "
                  + {"exact": f"the exact phrase appears "
                              f"{hit.occurrences} time(s)",
                     "near": "all the words close together "
                             "in this passage",
                     "scattered": "the words never together "
                                  "in one passage"}.get(
                         hit.kind,
                         f"{hit.occurrences} occurrence(s)")
                  + (" (in the text searched; this book is in "
                     "part here)"
                     if record.work_id in part_ids else ""))
            print(f"  {record.work_id}")
            print(f"  {hit.snippet}")
        if report.total_hits > len(report.hits):
            # The scan counted every match it found before --limit
            # cut the list; presenting the first page as the whole
            # answer would hide works the shelf actually holds.
            # "Found" stays honest when the scan itself hit its cap:
            # total_hits then counts matches in the works searched,
            # and the line below says not every work was searched.
            print(f"Showing the first {len(report.hits)} of "
                  f"{report.total_hits} match(es) found inside held "
                  "works; raise --limit to see more.")
        print(f"Busquei dentro de {report.scanned} obra(s) "
              f"guardada(s) aqui"
              f"{f', {len(part_ids)} só em parte' if part_ids else ''}"
              f"{f', {report.skipped} pulada(s)' if report.skipped else ''}.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Searched {report.scanned - len(part_ids)} held "
              f"work(s) whole, {len(part_ids)} only in part"
              if part_ids else
              f"Searched {report.scanned} held work(s)",
              end="")
        print(f"{f', skipped {report.skipped}' if report.skipped else ''}.")
        # Named, never a vague cap: which giants were searched in
        # part (the budget is shared fairly, so they blind nobody),
        # which works the count cap left out this time, which held
        # works do not open here at all (a DOCX article used to
        # vanish from the count unnamed), and which were skipped.
        for label, records, with_format in (
                ("Searched only in part", report.partial, False),
                ("In part here (a skipped chapter, a cut, or "
                 "pages that could not be read stayed out)",
                 report.in_part, False),
                ("Not searched this time", report.unsearched, False),
                ("Kept here, but not searched inside (LIV does "
                 "not open these formats here yet; export one as "
                 "EPUB, PDF, or plain text to search it)",
                 report.does_not_open_here, True),
                ("Skipped, so not searched inside",
                 report.skipped_works, False)):
            if records:
                titles = ", ".join(
                    _printable(r.title) + (
                        " (" + (_printable(
                            (r.format or "").strip().upper())
                            or "no stated format") + ")"
                        if with_format else "")
                    for r in records[:5])
                if len(records) > 5:
                    titles += f" and {len(records) - 5} more"
                print(f"{label}: {titles}.")
        return 0

    if args.command == "search":
        # The search already scores every record before its limit
        # cuts the list, so asking for all matches costs no extra
        # scan and lets the closing line count matching records
        # honestly instead of presenting the first --limit as the
        # whole answer. What is shown is unchanged: the first
        # --limit matching records, one block per record (several
        # records can describe the same work, so the denominator
        # counts records, which is what this listing lists).
        matches = node.search(
            args.query,
            limit=max(len(node.records), args.limit),
            filters=filters)
        results = matches[:args.limit]
        if results:
            # A plural or a synonym is a different word from the
            # one typed, so the search names what else it looked
            # for, in the terminal too (search.query_expansions);
            # accent and old spelling are the same word and stay
            # silent, as they always have.
            expansions = query_expansions(args.query)
            if expansions:
                print("Também procurei por: " + ", ".join(
                    f"{typed} -> {derived}"
                    for typed, derived in expansions) + " "
                    "(plural ou sinônimo da palavra que você "
                    "escreveu).")
                print("Detalhe técnico, em inglês, para quem for "
                      "investigar:")
                print("Also searched for: " + ", ".join(
                    f"{typed} -> {derived}"
                    for typed, derived in expansions) + ".")
        if not results:
            print("Nenhuma ficha no catálogo desta prateleira "
                  "combina com a busca.")
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:")
            print("No matches in the local catalog.")
            # The window's named partial, in the terminal too: a
            # word too many ("livro dom casmurro") is not a missing
            # book. Which words had to go is said first, the same
            # filters hold, and what follows is what the kept words
            # really find -- never presented as the search asked
            # for (search.partial_search).
            partial = partial_search(
                list(node.records.values()), args.query,
                filters=filters,
                held_work_ids=frozenset(
                    work_id for work_id in node.manifests
                    if node.has_work(work_id))
                if filters is not None and filters.held_only else None)
            if partial is not None:
                dropped = ", ".join(
                    '"' + _printable(word) + '"'
                    for word in partial.dropped)
                print(f"No work has all those words. Without "
                      f"{'the word' if len(partial.dropped) == 1 else 'the words'} "
                      f"{dropped}: {len(partial.records)} "
                      f"record(s) -- not the search you asked for, "
                      f"the closest this shelf has:")
                for record in partial.records[:args.limit]:
                    held = ("held here" if node.has_work(record.work_id)
                            else "catalog only")
                    print(f"{_printable(record.title)} — "
                          f"{_printable(record.author) or 'unknown author'}"
                          f"{f' ({_year_words(record.year)})' if record.year else ''} "
                          f"[{_printable(record.format) or '?'}] ({held})")
                    print(f"  {record.work_id}")
                if len(partial.records) > args.limit:
                    print(f"Showing {args.limit} of "
                          f"{len(partial.records)}; raise --limit "
                          f"or search for "
                          f"{_printable(partial.query)!r} alone.")
            return 0
        print(f"Busca no catálogo: {len(results)} ficha(s) "
              f"combinam — 'guardada aqui' quer dizer que o "
              f"arquivo está nesta prateleira; 'só a ficha' quer "
              f"dizer que ele ainda não chegou.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        for record in results:
            held = "held here" if node.has_work(record.work_id) else "catalog only"
            print(f"{_printable(record.title)} — "
                  f"{_printable(record.author) or 'unknown author'}"
                  f"{f' ({_year_words(record.year)})' if record.year else ''} "
                  f"[{_printable(record.format) or '?'}] ({held})")
            print(f"  {record.work_id}")
            print(f"  catalogued by {record.curator_pseudonym} "
                  f"({record.curator})")
        if len(matches) > len(results):
            print(f"Showing {len(results)} of {len(matches)} matching "
                  "record(s) in the local catalog; raise --limit to "
                  "see more.")
        return 0

    if args.command == "get":
        work_id = args.work_id
        if work_id not in node.manifests:
            # Nobody should have to copy a 68-character ID by hand:
            # a unique prefix of a held work resolves, an ambiguous
            # one lists its candidates, and a catalog-only match is
            # told apart from a truly unknown ID.
            held = sorted(w for w in node.manifests
                          if w.startswith(work_id))
            if len(held) == 1 and len(work_id) >= 10:
                work_id = held[0]
                print(f"Using {work_id}")
            elif len(held) > 1 and len(work_id) >= 10:
                print(f"Este começo de código combina com "
                      f"{len(held)} obras guardadas aqui; dê mais "
                      f"caracteres para escolher uma:",
                      file=sys.stderr)
                print("Detalhe técnico, em inglês, para quem for "
                      "investigar:", file=sys.stderr)
                print(f"{work_id} matches {len(held)} works held "
                      "here; give more characters:", file=sys.stderr)
                for candidate in held[:10]:
                    print(f"  {candidate}", file=sys.stderr)
                return 1
            elif any(r.work_id.startswith(work_id)
                     for r in node.records.values()):
                print(f"Essa obra está no catálogo, mas o arquivo "
                      f"dela ainda não está nesta prateleira — só a "
                      f"ficha chegou. Ela só pode ser gravada depois "
                      f"que os bytes chegarem de outra prateleira "
                      f"que a guarde.", file=sys.stderr)
                print("Detalhe técnico, em inglês, para quem for "
                      "investigar:", file=sys.stderr)
                print(f"{work_id} is in the catalog but its bytes "
                      "are not on this shelf yet. Sync from a peer "
                      "that pins it, then get it again.",
                      file=sys.stderr)
                return 1
        try:
            data = node.get_work(work_id)
        except KeyError:
            print(f"Esta prateleira não guarda essa obra. Confira o "
                  f"código da obra (a busca mostra o código de cada "
                  f"uma) — se o código estiver certo, os bytes dela "
                  f"ainda não estão aqui.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"This node does not hold {args.work_id}. Check the "
                  "ID (search shows it), or sync from a peer that "
                  "pins it.", file=sys.stderr)
            return 1
        except IntegrityError as error:
            print(f"A conferência da obra falhou: os bytes guardados "
                  f"não batem com a ficha, então nada foi gravado — "
                  f"entregar um arquivo diferente do guardado seria "
                  f"pior que não entregar.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Integrity check failed, refusing to hand over the work: {error}", file=sys.stderr)
            return 1
        try:
            _write_output_file(args.out, data)
        except OSError as error:
            print(f"Não consegui gravar em {args.out}: confira a "
                  f"pasta e o nome do arquivo de saída.",
                  file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot write {args.out}: {error}",
                  file=sys.stderr)
            return 1
        print(f"Pronto: gravei {len(data)} bytes conferidos em "
              f"{args.out} — o arquivo é exatamente a obra guardada, "
              f"byte a byte.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Wrote {len(data)} verified bytes to {args.out}")
        return 0

    if args.command == "export-catalog":
        data = export_bundle(node)
        try:
            _write_output_file(args.file, data)
        except OSError as error:
            print(f"Não consegui gravar em {args.file}: confira a "
                  f"pasta e o nome do arquivo de saída.",
                  file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot write {args.file}: {error}",
                  file=sys.stderr)
            return 1
        print(f"Pronto: gravei o pacote do catálogo "
              f"({len(data)} bytes) em {args.file} — ele leva "
              f"fichas, coleções, manifestos, anúncios novos de "
              f"prateleiras e declarações novas de guardiões; "
              f"nenhum byte de obra e nenhuma chave.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Wrote catalog bundle ({len(data)} bytes) to {args.file}")
        print("It carries records, collections, manifests, fresh peer "
              "announcements, and fresh holder statements — no work "
              "bytes and no keys.")
        return 0

    if args.command == "import-catalog":
        for flag, value in (
            ("--max-new-curators", args.max_new_curators),
            ("--max-new-curator-items", args.max_new_curator_items),
            ("--max-items-per-curator", args.max_items_per_curator),
            ("--max-signature-verifications",
             args.max_signature_verifications),
        ):
            if value is not None and value < -1:
                print(f"Recusado: {flag} precisa ser 0 ou mais, "
                      f"ou -1 para sem limite. Nada foi importado.",
                      file=sys.stderr)
                print("Detalhe técnico, em inglês, para quem for "
                      "investigar:", file=sys.stderr)
                print(f"{flag} must be 0 or more, or -1 for no limit",
                      file=sys.stderr)
                return 1
        # Read at most cap+1 bytes: a hostile or accidental giant file
        # must not be loaded whole before the size check runs.
        try:
            data = _read_input_file(args.file, MAX_BUNDLE_BYTES)
        except OSError as error:
            print(f"Não consegui ler o arquivo {args.file}: "
                  f"confira se ele existe e se o caminho está "
                  f"certo. Nada foi importado.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot read {args.file}: {error}",
                  file=sys.stderr)
            return 1
        try:
            report = import_bundle(
                node, data,
                max_new_curators=_budget(
                    args.max_new_curators,
                    DEFAULT_MAX_NEW_CURATORS_PER_IMPORT),
                max_new_curator_items=_budget(
                    args.max_new_curator_items,
                    DEFAULT_MAX_NEW_CURATOR_ITEMS_PER_IMPORT),
                max_items_per_curator=_budget(
                    args.max_items_per_curator,
                    DEFAULT_MAX_ITEMS_PER_CURATOR_PER_IMPORT),
                max_signature_verifications=_budget(
                    args.max_signature_verifications,
                    DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_IMPORT),
            )
        except BundleError as error:
            print(f"Importação recusada: o arquivo {args.file} não "
                  f"é um catálogo válido do LIV, ou algo nele não "
                  f"confere. Nada foi importado.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Refused bundle: {error}", file=sys.stderr)
            return 1
        print(f"Importação de {args.file}: entraram "
              f"{report.get('records', 0)} ficha(s) de obra, "
              f"{report.get('collections', 0)} coleção(ões) e "
              f"{report.get('manifests', 0)} lista(s) de partes; "
              f"{report.get('duplicates', 0)} já estavam aqui e "
              f"{report.get('rejected', 0)} foram recusadas por não "
              f"conferirem. As obras importadas entram só no "
              f"catálogo — os arquivos delas chegam numa "
              f"sincronização, que confere cada parte antes de "
              f"guardar.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"Import from {args.file}: {report}")
        _print_import_deferred_hint(report)
        print("Imported works are catalog-only until a sync fetches and "
              "verifies their chunks; imported peers are learned, not dialed.")
        # An import where every entry was rejected and nothing new
        # or already-held came in brought nothing to this shelf:
        # scripts (and people skimming) must not read that as
        # success. A partial import, or one that only re-found
        # what the shelf already holds, is a success as before.
        accepted = sum(report[key] for key in (
            "records", "collections", "notes", "manifests", "peers",
            "key_statements", "holders"))
        if report["rejected"] and not accepted \
                and not report["duplicates"]:
            print("Nada deste pacote foi aceito: todas as "
                  "entradas foram recusadas (veja as contagens "
                  "acima).", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print("Nothing from this bundle was accepted: every "
                  "entry was rejected (see the counts above).",
                  file=sys.stderr)
            return 1
        return 0

    if args.command == "policy":
        if args.policy_command == "show":
            _pt_lead(
                "A regra de fixação diz o que esta prateleira "
                "guarda do que lhe oferecem em cada sincronização:"
                if node.pin_policy else
                "Esta prateleira não tem regra de fixação: ela "
                "guarda tudo o que lhe oferecem.")
            print(node.pin_policy.describe() if node.pin_policy
                  else "pin everything offered (no policy set)")
            if node.declined:
                print(f"declined works (unpinned, not re-pinned): "
                      f"{len(node.declined)}")
            return 0
        if args.policy_command == "clear":
            node.set_pin_policy(None)
            print("Policy cleared: sync pins everything offered. "
                  "Works already pinned stay pinned; unpin them "
                  "individually to prune.")
            return 0
        if args.max_work_mb < 0:
            print("--max-work-mb must not be negative", file=sys.stderr)
            return 1
        try:
            policy = PinPolicy(
                languages=args.language, tags=args.tag,
                formats=args.format, curators=args.curator,
                collections=args.collection,
                max_work_bytes=int(args.max_work_mb * 1024**2),
            )
        except ValueError as error:
            print(f"Refused policy: {error}", file=sys.stderr)
            return 1
        node.set_pin_policy(policy)
        print(f"Pinning policy: {policy.describe()}")
        print("Applies to future syncs; works already pinned stay "
              "pinned until you unpin them. Language/tag/format are "
              "curator-asserted metadata — pin by curator or "
              "collection when you need a filter nobody can fake.")
        return 0

    if args.command == "trust":
        if args.trust_command == "list":
            if _paging_refused(args, "trust list",
                               "blocked curator keys"):
                return 2
            if not node.trust_list.blocked:
                _pt_lead("Nenhum curador está bloqueado nesta "
                         "prateleira.")
                print("No curator is blocked on this shelf.")
                return 0
            # Key order as always; keys are unique in the set, so
            # the order is already total and pages never overlap
            # or skip a blocked curator.
            ordered = sorted(node.trust_list.blocked)
            total = len(ordered)
            _pt_lead(f"Curadores bloqueados nesta prateleira: "
                     f"{total}. Nada que eles assinem entra aqui.")
            page = _page_of(ordered, args)
            if not page:
                print(f"No blocked curator keys at offset "
                      f"{args.offset}; this shelf blocks {total} "
                      "curator key(s). Use a smaller --offset.")
                return 0
            for key in page:
                print(f"{pseudonym_for(key)}  {key}")
            _print_page_note(args, len(page), total,
                             "blocked curator keys", "trust list")
            return 0
        if args.trust_command == "export":
            identity = _load_or_create_identity(Path(args.data))
            try:
                blocklist = sign_blocklist(
                    identity, node.trust_list.blocked, name=args.name)
                _write_output_file(
                    args.file,
                    (json.dumps(blocklist.to_dict(), indent=1)
                     + "\n").encode("utf-8"))
            except (BlocklistError, OSError) as error:
                print(f"Refused: {error}", file=sys.stderr)
                return 1
            print(f"Wrote signed blocklist with "
                  f"{len(blocklist.blocked)} blocked key(s) to "
                  f"{args.file}, published by {identity.pseudonym} "
                  f"({identity.public_key_hex}).")
            print("Other operators adopt it only by previewing and "
                  "choosing to apply it; nothing auto-applies.")
            return 0
        if args.trust_command == "import":
            try:
                raw = _read_input_file(
                    args.file, MAX_BLOCKLIST_BYTES)
                blocklist = parse_blocklist(raw)
            except (BlocklistError, OSError) as error:
                print(f"Refused: {error}", file=sys.stderr)
                return 1
            own_key = ""
            try:
                own = load_identity_file(Path(args.data) / "curator.key")
            except (OSError, ValueError):
                own = None
            if own is not None:
                own_key = own.public_key_hex
            new_keys = [k for k in blocklist.blocked
                        if not node.trust_list.is_blocked(k)
                        and k != own_key and k != blocklist.publisher]
            print(f"Blocklist"
                  f"{' ' + repr(_printable(blocklist.name)) if blocklist.name else ''} "
                  f"published by {pseudonym_for(blocklist.publisher)} "
                  f"({blocklist.publisher}), issued_at="
                  f"{blocklist.issued_at}: {len(blocklist.blocked)} "
                  f"key(s), {len(new_keys)} new to this shelf.")
            print("The signature proves who published this list, not "
                  "that its entries deserve blocking. Adopt it only "
                  "if you trust the publisher's judgement.")
            if not args.apply:
                print("Preview only: nothing blocked. Re-run with "
                      "--apply to block the listed keys (your own key "
                      "and the publisher's are always skipped).")
                return 0
            report = node.apply_blocklist(blocklist, own_key=own_key)
            print(f"Applied: blocked {report['newly_blocked']} new "
                  f"key(s) ({report['already_blocked']} already "
                  f"blocked, {report['skipped_own']} own skipped, "
                  f"{report['skipped_publisher']} publisher skipped); "
                  f"purged {report['records_purged']} record(s) and "
                  f"{report['collections_purged']} collection(s).")
            print("Works already pinned stay pinned. Undo any entry "
                  "with 'trust unblock <key>'.")
            return 0
        try:
            key = normalize_curator_key(args.curator_key)
        except ValueError as error:
            print(f"Refused: {error}", file=sys.stderr)
            return 1
        if args.trust_command == "block":
            try:
                own = load_identity_file(Path(args.data) / "curator.key")
            except (OSError, ValueError):
                own = None
            if own is not None and own.public_key_hex == key:
                print("Refused: that is this shelf's own curator "
                      "key. Blocking it would purge your own "
                      "records; rotate the key instead if it is "
                      "compromised.", file=sys.stderr)
                return 1
            report = node.block_curator(
                key,
                own_key=own.public_key_hex if own is not None else "")
            print(f"Blocked {pseudonym_for(key)} ({key}) on this shelf: "
                  f"purged {report['records_purged']} record(s) and "
                  f"{report['collections_purged']} collection(s), "
                  f"dropped {report['pending_dropped']} pending "
                  f"partial(s) freeing {report['bytes_freed']} bytes.")
            print("Later syncs and bundle imports refuse their material. "
                  "Works already pinned stay pinned (unpin to prune); "
                  "other curators' records are untouched. This blocks "
                  "a key on this shelf only — a spammer can mint a "
                  "new key.")
            return 0
        if node.unblock_curator(key):
            print(f"Unblocked {pseudonym_for(key)} ({key}). Purged "
                  f"material is not restored; a later sync can bring "
                  f"it back.")
        else:
            print(f"{pseudonym_for(key)} ({key}) was not blocked; "
                  f"nothing changed.")
        return 0

    if args.command == "key":
        def describe(statement) -> None:
            verb = "REVOKED" if statement.kind == KIND_REVOKE else "rotated away"
            print(f"{statement.curator_pseudonym} ({statement.curator}) "
                  f"is {verb} (statement issued_at={statement.issued_at}).")
            if statement.successor:
                print(f"  Follow instead: {statement.successor_pseudonym} "
                      f"({statement.successor})")
            if statement.reason:
                print(f"  Reason given: {_printable(statement.reason)}")

        if args.key_command == "list":
            if _paging_refused(args, "key list", "key statements"):
                return 2
            if not node.key_statements:
                _pt_lead("Esta prateleira ainda não soube de "
                         "nenhuma revogação ou troca de chave de "
                         "curador.")
                print("This shelf has learned no key revocations or rotations.")
                return 0
            # Curator-key order as always; keys are unique in the
            # dict, so the order is already total and pages never
            # overlap or skip a statement.
            ordered = sorted(node.key_statements.values(),
                             key=lambda s: s.curator)
            total = len(ordered)
            _pt_lead(f"Revogações e trocas de chave que esta "
                     f"prateleira conhece: {total}.")
            page = _page_of(ordered, args)
            if not page:
                print(f"No key statements at offset {args.offset}; "
                      f"this shelf has learned {total} key "
                      "statement(s). Use a smaller --offset.")
                return 0
            for statement in page:
                describe(statement)
            _print_page_note(args, len(page), total,
                             "key statements", "key list")
            return 0
        if args.key_command == "status":
            if args.curator_key:
                try:
                    key = normalize_curator_key(args.curator_key)
                except ValueError as error:
                    print(f"Refused: {error}", file=sys.stderr)
                    return 1
            else:
                try:
                    own = load_identity_file(data_dir / "curator.key")
                except (OSError, ValueError) as error:
                    print(f"Refused: cannot read curator.key: {error}",
                          file=sys.stderr)
                    return 1
                if own is None:
                    print("No curator key yet on this shelf (one is "
                          "created when you first add a work), so there "
                          "is no own key to report. Pass a curator key "
                          "to check someone else's, or 'key list'.")
                    return 0
                key = own.public_key_hex
            statement = node.key_statement_for(key)
            if statement is None:
                _pt_lead("Esta prateleira não sabe de revogação "
                         "nem de troca dessa chave — isso quer "
                         "dizer que aqui nada se sabe, não que a "
                         "chave esteja segura.")
                print(f"{pseudonym_for(key)} ({key}): no revocation or "
                      "rotation learned on this shelf. That means "
                      "nothing is known here, not that the key is safe.")
            else:
                _pt_lead("Há uma declaração sobre essa chave, "
                         "abaixo.")
                describe(statement)
            return 0
        # revoke / rotate sign with the existing curator key; never
        # mint a fresh key just to kill it.
        try:
            identity = load_identity_file(data_dir / "curator.key")
        except (OSError, ValueError) as error:
            print(f"Refused: cannot read curator.key: {error}", file=sys.stderr)
            return 1
        if identity is None:
            print("Refused: no curator.key in the data directory, so "
                  "there is no curator identity to revoke or rotate.",
                  file=sys.stderr)
            return 1
        if len(args.reason) > MAX_REASON_LENGTH:
            print(f"Refused: --reason is over {MAX_REASON_LENGTH} characters.",
                  file=sys.stderr)
            return 1
        successor = ""
        if args.successor:
            try:
                successor = normalize_curator_key(args.successor)
            except ValueError as error:
                print(f"Refused: successor {error}", file=sys.stderr)
                return 1
            if successor == identity.public_key_hex:
                print("Refused: the successor is this same key.",
                      file=sys.stderr)
                return 1
        if args.key_command == "revoke":
            statement = revoke_statement(
                identity, successor=successor, reason=args.reason)
        else:
            statement = rotate_statement(
                identity, successor, reason=args.reason)
        report = node.add_key_statement(statement)
        if not report["accepted"]:
            held = node.key_statement_for(identity.public_key_hex)
            if held is not None and held.kind == KIND_REVOKE \
                    and args.key_command == "rotate":
                print("Refused: this key is already revoked, and "
                      "revocation is terminal — it cannot be rotated "
                      "back to life. Publish under the successor key "
                      "and announce it where your readers will see it.",
                      file=sys.stderr)
            else:
                print("Refused: the statement did not supersede the "
                      "one this shelf already holds; nothing changed.",
                      file=sys.stderr)
            return 1
        describe(statement)
        print(f"Purged here: {report['records_purged']} record(s), "
              f"{report['collections_purged']} collection(s), "
              f"{report['pending_dropped']} pending partial(s). "
              "Works already pinned stay pinned.")
        print("The statement gossips on sync and travels in catalog "
              "bundles; shelves that learn it apply it without anyone "
              "typing a blocklist entry. Shelves that never sync with "
              "one that learned it will not know — spread it (sync, "
              "export-catalog) if the key leaked.")
        if args.key_command == "revoke":
            print("Revocation is irreversible. Do not sign with this "
                  "key again; 'add' now refuses it on this shelf.")
        else:
            print("New records must be signed by the successor: put "
                  "its private key in curator.key (keep the old key "
                  "backed up offline — you may still need it to "
                  "revoke the old key outright).")
        return 0

    if args.command == "collection":
        if args.collection_command == "list":
            if _paging_refused(args, "collection list",
                               "collection listings"):
                return 2
            # IDs from the node's dict keys, never re-hashed from
            # each listed collection's whole work list (see Node).
            # Name order as always, with deterministic tie-breaks
            # (curator, series, version ID) so pages never overlap
            # or skip a listing when names tie.
            currents = sorted(
                node.current_collection_items(),
                key=lambda item: (item[1].name.lower(),
                                  item[1].curator,
                                  item[1].series,
                                  item[0]))
            forks = sorted(
                node.collection_fork_items(),
                key=lambda leaders: (leaders[0][1].name.lower(),
                                     leaders[0][1].curator,
                                     leaders[0][1].series,
                                     leaders[0][0]))
            # One listing entry per current collection and per
            # forked series, currents first as always; a page
            # never splits an entry's lines.
            entries = ([("current", item) for item in currents]
                       + [("fork", leaders) for leaders in forks])
            if not entries:
                _pt_lead("Ainda não há coleções nesta prateleira.")
                print("No collections on this shelf yet.")
                return 0
            total = len(entries)
            _pt_lead(f"Coleções nesta prateleira: {total} "
                     f"(a versão atual de cada uma; uma coleção "
                     f"dividida aparece como dividida).")
            page = _page_of(entries, args)
            if not page:
                print(f"No collection listings at offset "
                      f"{args.offset}; this shelf holds {total} "
                      "collection listing(s). "
                      "Use a smaller --offset.")
                return 0
            for kind, entry in page:
                if kind == "current":
                    collection_id, collection = entry
                    version = (f"v{collection.version}"
                               if collection.series else "unversioned")
                    print(f"{_printable(collection.name)} ({version}, "
                          f"{len(collection.work_ids)} work(s), by "
                          f"{collection.curator_pseudonym})")
                    if collection.series:
                        print(f"  series: {collection.series}")
                        print(f"  follow: {collection.follow_id}  "
                              f"(put this in 'policy set --collection')")
                    print(f"  version id: {collection_id}")
                else:
                    leaders = entry
                    print(f"FORKED: {_printable(leaders[0][1].name)} series "
                          f"{leaders[0][1].series} has {len(leaders)} "
                          f"different signed v{leaders[0][1].version} "
                          "collections; none counts as current until the "
                          "curator publishes a new series.")
                    for leader_id, leader in leaders:
                        print(f"  fork: {leader_id} "
                              f"({len(leader.work_ids)} work(s))")
            _print_page_note(args, len(page), total,
                             "collection listings", "collection list")
            return 0
        if args.collection_command == "publish":
            identity = _load_or_create_identity(data_dir)
            try:
                collection = node.publish_collection(
                    identity, args.collection_name, args.work_ids,
                    description=args.description)
            except ValueError as error:
                print(str(error), file=sys.stderr)
                return 1
            print(f"Published {_printable(collection.name)!r} v1 "
                  f"({len(collection.work_ids)} work(s)) by "
                  f"{collection.curator_pseudonym}.")
            print(f"  series: {collection.series}")
            print(f"  follow: {collection.follow_id}")
            print(f"  version id: {collection.collection_id}")
            print("Share the follow ID: followers who pin it in "
                  "'policy set --collection' get your updates on sync. "
                  "It names your key as well as the series, so a copy "
                  "of the series under another key cannot hijack them.")
            return 0
        # update: needs the existing curator key that signed it;
        # creating a fresh key here could only fail as not-the-owner.
        try:
            identity = load_identity_file(data_dir / "curator.key")
        except (OSError, ValueError) as error:
            print(f"Refused: cannot read curator.key: {error}",
                  file=sys.stderr)
            return 1
        if identity is None:
            print("No curator key in this data directory, so there "
                  "is no collection of yours here to update.",
                  file=sys.stderr)
            return 1
        if (args.collection_name is None and args.description is None
                and not args.add and not args.remove):
            print("Nothing to change: pass --add/--remove work IDs, "
                  "--name, or --description.", file=sys.stderr)
            return 1
        try:
            collection = node.update_collection(
                identity, args.target, add=args.add,
                remove=args.remove, name=args.collection_name,
                description=args.description)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        print(f"Updated {_printable(collection.name)!r} to "
              f"v{collection.version} "
              f"({len(collection.work_ids)} work(s)).")
        print(f"  series: {collection.series}")
        print(f"  version id: {collection.collection_id}")
        print(f"  replaces: {collection.previous}")
        return 0

    if args.command == "follow":
        if args.follow_command == "list":
            if not node.followed_curators:
                _pt_lead("Você não segue nenhum curador nesta "
                         "prateleira.")
                print("You do not follow any curator on this shelf.")
                return 0
            _pt_lead(f"Curadores que você segue nesta "
                     f"prateleira: {len(node.followed_curators)}. "
                     f"Seguir é uma escolha só desta prateleira e "
                     f"nunca é publicada.")
            for key in sorted(node.followed_curators):
                print(f"{pseudonym_for(key)}  {key}")
            return 0
        try:
            if args.follow_command == "add":
                # The shelf's own key, when it has one: following
                # yourself is refused here exactly as in the
                # reader. No key file (or an unusable one) means
                # no own key is known, never a key minted to ask.
                try:
                    own = load_identity_file(data_dir / "curator.key")
                except (OSError, ValueError):
                    own = None
                newly = node.follow_curator(
                    args.curator_key,
                    own_key=(own.public_key_hex
                             if own is not None else ""))
                key = args.curator_key.strip().lower()
                print(f"{'Now following' if newly else 'Already following'} "
                      f"{pseudonym_for(key)} ({key}). Following is "
                      f"local to this shelf and never published.")
            else:
                was = node.unfollow_curator(args.curator_key)
                key = args.curator_key.strip().lower()
                print(f"{'Unfollowed' if was else 'Was not following'} "
                      f"{pseudonym_for(key)} ({key}).")
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        return 0

    if args.command == "note":
        if args.note_command == "add":
            identity = _load_or_create_identity(data_dir)
            kind = "review" if args.rating is not None else args.kind
            try:
                note = node.publish_note(
                    identity, args.work_id, args.text,
                    kind=kind, rating=args.rating)
            except ValueError as error:
                print(str(error), file=sys.stderr)
                return 1
            print(f"Signed {note.kind} {note.note_id} "
                  f"by {note.curator_pseudonym} about {note.work_id}.")
            print("It replicates to other shelves on sync, like "
                  "the catalog.")
            return 0
        notes = node.notes_for(args.work_id)
        if not notes:
            _pt_lead("Não há notas assinadas sobre essa obra "
                     "nesta prateleira.")
            print("No signed notes about that work on this shelf.")
            return 0
        _pt_lead(f"Notas assinadas sobre essa obra: "
                 f"{len(notes)}.")
        for note in notes:
            stars = f" {'*' * note.rating}" if note.rating else ""
            print(f"[{note.kind}{stars}] {note.curator_pseudonym}: "
                  f"{_printable(note.text)}")
        return 0

    if args.command == "unpin":
        try:
            report = node.unpin(args.work_id)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        print(f"Unpinned {args.work_id}: freed {report['bytes_freed']} "
              f"bytes in {report['chunks_removed']} chunk(s). The "
              f"catalog record stays; later syncs will not re-pin it "
              f"until you run 'allow {args.work_id}'.")
        return 0

    if args.command == "allow":
        if node.allow_work(args.work_id):
            print(f"{args.work_id} may be pinned again on the next sync.")
        else:
            print(f"{args.work_id} was not declined; nothing changed.")
        return 0

    if args.command == "list":
        if _paging_refused(args, "list", "records"):
            return 2
        if not node.records:
            print("O catálogo está vazio. Adicione uma obra ou "
                  "sincronize de outra prateleira.")
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:")
            print("Catalog is empty. Add a work or sync from a peer.")
            return 0
        # Title order as always, with deterministic tie-breaks so
        # pages never overlap or skip a record when titles tie:
        # author, then work, curator, and finally the record ID
        # (the dict key, so no payload is re-hashed to sort).
        ordered = [record for _record_id, record in sorted(
            node.records.items(),
            key=lambda item: (item[1].title.lower(),
                              item[1].author.lower(),
                              item[1].work_id,
                              item[1].curator,
                              item[0]))]
        total = len(ordered)
        page = _page_of(ordered, args)
        if not page:
            print(f"No catalog records at offset {args.offset}; "
                  f"the catalog holds {total} record(s). "
                  "Use a smaller --offset.")
            return 0
        for record in page:
            print(f"{_printable(record.title)} — "
                  f"{_printable(record.author) or 'autor não informado'}  "
                  f"{record.work_id}  por {record.curator_pseudonym}")
        _print_page_note(args, len(page), total,
                         "catalog records", "list",
                         remaining_noun="records")
        return 0

    if args.command == "stats":
        values = node.stats()
        # Portuguese first (M1-2): the counts a person wants lead
        # in plain words; every technical key follows unchanged
        # under its label, so scripts reading ``works_held: 1``
        # keep working byte for byte.
        print(f"Prateleira {values.get('name', '')}: "
              f"{values.get('records', 0)} ficha(s) no catálogo, "
              f"{values.get('works_held', 0)} obra(s) guardada(s) "
              f"aqui ({values.get('works_pinned', 0)} fixada(s)), "
              f"{values.get('works_pending', 0)} esperando o "
              f"restante, {values.get('chunks', 0)} parte(s) em "
              f"{values.get('chunk_bytes', 0)} bytes.")
        for filename, holds in _damaged_stats_state_files(data_dir):
            print(f"Atenção: o arquivo {filename}, que guarda "
                  f"{holds}, está danificado ou com formato "
                  f"inesperado — o que ele guardava não está sendo "
                  f"carregado e os números acima não o contam. "
                  f"Nenhum livro se perdeu; rode o comando doctor "
                  f"para a conferência completa.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        for key, value in values.items():
            print(f"{key}: {value}")
        return 0

    if args.command == "pledge":
        if args.pledge_command == "add":
            until = None
            if args.until is not None:
                try:
                    until = _until_timestamp(args.until)
                except ValueError:
                    print("--until must be a date like 2027-01-01",
                          file=sys.stderr)
                    return 1
            try:
                result = node.pledge_collection(
                    args.target, until=until, note=args.note)
            except ValueError as error:
                print(str(error), file=sys.stderr)
                return 1
            pledge = result["pledge"]
            verb = "Renewed pledge" if result["renewed"] else "Pledged"
            expiry = (f"until {_date_of(pledge.until)}"
                      if pledge.until else "with no expiry")
            print(f"{verb}: this shelf will keep the works of "
                  f"{pledge.target} {expiry}.")
            print("Sync pins them even when the policy or an earlier "
                  "unpin would refuse them, and unpin refuses them "
                  "while the pledge is active. Nothing was fetched "
                  "yet — run sync from a shelf that holds the "
                  "collection. 'pledge list' shows whether the "
                  "pledge is being kept.")
            return 0
        if args.pledge_command == "remove":
            if node.remove_pledge(args.target):
                print(f"Pledge removed for {args.target.strip().lower()}. "
                      "Works already pinned stay pinned; the policy "
                      "governs future syncs and unpin prunes.")
            else:
                print(f"No pledge for {args.target}; nothing changed.")
            return 0
        if _paging_refused(args, "pledge list", "pledges"):
            return 2
        # pledge_status orders by (pledged_at, target) and targets
        # are unique, so the order is already total and pages
        # never overlap or skip a pledge.
        rows = node.pledge_status()
        _pt_lead("Compromissos de preservação desta prateleira: "
                 f"{len(rows)}." if rows else
                 "Esta prateleira não assumiu nenhum compromisso "
                 "de preservação.")
        if not rows:
            print("No preservation pledges on this shelf. "
                  "'pledge add <follow-id>' commits it to keep a "
                  "collection's works.")
            return 0
        total = len(rows)
        page = _page_of(rows, args)
        if not page:
            print(f"No pledges at offset {args.offset}; this shelf "
                  f"holds {total} pledge(s). "
                  "Use a smaller --offset.")
            return 0
        for row in page:
            name = _printable(row["collection_name"]) or "(collection not seen yet)"
            expiry = (f"until {_date_of(row['until'])}"
                      if row["until"] else "no expiry")
            print(f"{row['state']}: {name} — pledged "
                  f"{_date_of(row['pledged_at'])}, {expiry}"
                  f"{'; ' + _printable(row['note']) if row['note'] else ''}")
            print(f"  {row['target']}")
            if row["state"] in ("keeping", "incomplete", "expired"):
                print(f"  {row['held']}/{row['works']} work(s) held here"
                      f"{', ' + str(row['pending']) + ' pending' if row['pending'] else ''}"
                      f"{', ' + str(row['missing']) + ' missing' if row['missing'] else ''}"
                      f"; fewest known copies of any listed work: "
                      f"{row['min_known_copies']}")
            if row["state"] == "incomplete":
                print("  sync from a shelf that holds the missing "
                      "works to keep this pledge")
            elif row["state"] == "unknown":
                print("  this shelf has not seen that collection yet; "
                      "sync from a shelf that has it")
            elif row["state"] == "forked":
                print("  the series' newest version is forked, so the "
                      "pledge selects nothing until the curator "
                      "publishes a new series")
            elif row["state"] == "expired":
                print("  expired: it no longer binds this shelf; "
                      "pledge again to renew")
        _print_page_note(args, len(page), total, "pledges",
                         "pledge list")
        return 0

    if args.command == "commons":
        # Suggestions below must carry this shelf's --data, or a
        # reader who copies one literally opens (or builds from)
        # the default shelf instead of the one just stocked.
        data_flag = f"--data {shlex.quote(args.data)}"
        if args.commons_command == "classics" and args.publish:
            # --publish: opens the shelf and the curator
            # identity, like commons seed. Only held classics
            # are signed into the collection; nothing dialed.
            identity = _load_or_create_identity(data_dir)
            try:
                report = publish_classics(node, identity)
            except ValueError as error:
                print(f"Refused: {_printable(str(error))}",
                      file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(report, ensure_ascii=False,
                                 indent=1))
            else:
                print(f"Classics collection "
                      f"{report['collection_action']}: "
                      f"{report['classics_included']} of "
                      f"{report['total']} curated classics "
                      f"included as "
                      f"{report['included_count']} work(s) "
                      f"({report['held']} held, "
                      f"{report['catalog_only']} catalog-only, "
                      f"{report['missing']} missing), all "
                      "pinned.")
                for item in report["included"]:
                    language = _printable(
                        item["stated_language"]) \
                        or "language unstated"
                    print(f"  {_printable(item['title'])} — "
                          f"{_printable(item['author'])} "
                          f"({language}) {item['work_id']}")
                for item in report["skipped_editions"]:
                    language = _printable(
                        item["stated_language"]) \
                        or "language unstated"
                    print(f"  skipped edition of "
                          f"{_printable(item['title'])} "
                          f"({language}) {item['work_id']}")
                print(f"  {report['follow_id']}")
                print(f"Hand it on with '{data_flag} commons build "
                      f"{report['follow_id']} classics.json', "
                      "or serve this shelf so others can sync "
                      "the works. " + report["note"])
            return 0
        if args.commons_command == "classics":
            # --check: the plain list is dispatched before Node
            # construction above; checking coverage needs this
            # shelf's catalog. Read-only in effect: nothing is
            # dialed, pinned, or changed.
            records = list(node.records.values())
            held = {record.work_id for record in records
                    if node.has_work(record.work_id)}
            report = check_classics(records, held)
            if args.json:
                print(json.dumps(report, ensure_ascii=False,
                                 indent=1))
            else:
                print("Curated classics on this shelf: "
                      f"{report['held']} held, "
                      f"{report['catalog_only']} catalog-only, "
                      f"{report['missing']} missing, of "
                      f"{report['total']}")
                for item in report["classics"]:
                    print(f"  [{item['status']}] "
                          f"{_printable(item['title'])} — "
                          f"{_printable(item['author'])}")
                    for match in item["matched"]:
                        language = _printable(match["language"]) \
                            or "language unstated"
                        state = "held" if match["held"] \
                            else "catalog-only"
                        print(f"      "
                              f"{_printable(match['title'])} "
                              f"({language}, {state}) "
                              f"{match['work_id']}")
                print(report["note"])
            return 0
        if args.commons_command == "seed":
            # The first line comes out before any work: a seed
            # that took seconds in silence read as a hang
            # (hidden clients on 0.42.45, common and hurried),
            # and the result used to be English-only while the
            # rest of this shelf's own summary lines speak
            # Portuguese. Progress and the waiting notice keep
            # the person told while it runs.
            print("Abastecendo a prateleira com o acervo inicial…",
                  flush=True)
            identity = _load_or_create_identity(data_dir)
            _seed_last = [0, 0]

            def _seed_progress(done, planned, title):
                _seed_last[0] = done
                _seed_last[1] = planned
                if title:
                    print(f"Abastecendo: {done} de {planned} — "
                          f"{_printable(title)}", flush=True)
                else:
                    print(f"Abastecendo: {done} de {planned} — "
                          "terminando a lista da coleção",
                          flush=True)

            def _seed_waiting():
                print("Outro abastecimento já está em andamento "
                      "nesta prateleira — esperando ele terminar; "
                      "o que ele fizer será aproveitado e nada "
                      "será duplicado.", flush=True)

            try:
                report = seed_starter(node, identity,
                                      progress=_seed_progress,
                                      wait_notice=_seed_waiting)
            except KeyboardInterrupt:
                # Ctrl-C on a seed used to fall through to the
                # generic interruption line, with no numbers --
                # although every finished work is already saved
                # (hidden clients on 0.42.48, common and hurried:
                # interrupted at 18 of 49 and told nothing). The
                # full-text search already says its counts on
                # Ctrl-C; the seed says the same shape here.
                done, planned = _seed_last
                if planned:
                    remaining = max(planned - done, 0)
                    print("Abastecimento interrompido. Já ficaram "
                          f"prontas e guardadas {done} de {planned} "
                          f"obra(s); faltam {remaining}. Rodar o "
                          "mesmo abastecimento de novo continua de "
                          "onde parou e só coloca as que faltam.",
                          file=sys.stderr)
                else:
                    # Before the first progress call the counts
                    # are still honest numbers, not a mystery: no
                    # work has finished, and the starter set's
                    # size is known (hidden clients on 0.42.49,
                    # hurried F2: interruptions at 1-2 s -- the
                    # loading phase, ~41% of a fresh seed -- got
                    # no numbers at all).
                    try:
                        from .starter import starter_planned_count
                        total = starter_planned_count()
                    except Exception:
                        total = 0
                    if total:
                        print("Abastecimento interrompido. Já "
                              f"ficaram prontas e guardadas 0 de "
                              f"{total} obra(s); faltam {total}. "
                              "Nada foi apagado: rodar o mesmo "
                              "abastecimento de novo continua de "
                              "onde parou.", file=sys.stderr)
                    else:
                        print("Abastecimento interrompido antes "
                              "da primeira obra. Nada foi apagado: "
                              "rodar o mesmo abastecimento de novo "
                              "continua de onde faz sentido.",
                              file=sys.stderr)
                return 130
            except ValueError as error:
                print(f"Recusado: {_printable(str(error))}",
                      file=sys.stderr)
                return 1
            action = {"published": "publicado",
                      "updated": "atualizado",
                      "already-current": "já estava atual"}.get(
                          report['collection_action'],
                          report['collection_action'])
            print(f"Acervo inicial {action}: "
                  f"{report['works']} obra(s), "
                  f"{report['total_bytes']} bytes "
                  f"({report['added']} adicionada(s), "
                  f"{report['already']} já estavam aqui), "
                  "todas fixadas na prateleira.")
            print(f"  {report['follow_id']}")
            print(f"Leia com '{data_flag} read --open', passe a "
                  "coleção adiante com "
                  f"'{data_flag} commons build "
                  f"{report['follow_id']} starter.json', ou sirva "
                  "esta prateleira para outras pessoas "
                  "sincronizarem as obras. A prateleira traz os "
                  "clássicos brasileiros de domínio público "
                  "incluídos no programa e as obras iniciais "
                  "escritas para o CypherLibrary e dedicadas ao "
                  "domínio público (CC0).")
            return 0
        if args.commons_command == "build":
            dest = Path(args.file)
            if dest.exists():
                print(f"Refusing to overwrite {args.file}; choose a "
                      "new file name.", file=sys.stderr)
                return 1
            try:
                data, report = build_commons(node, args.collection)
            except CommonsError as error:
                for problem in error.problems:
                    print(f"Refused: {_printable(problem)}",
                          file=sys.stderr)
                return 1
            # Write-then-link: the package appears whole or not at
            # all, and linking (unlike replacing) cannot overwrite
            # a file that arrived while we were building.
            try:
                handle, temp_name = tempfile.mkstemp(
                    dir=dest.parent if str(dest.parent) else ".",
                    prefix=dest.name + ".", suffix=".tmp")
                try:
                    with os.fdopen(handle, "wb") as temp:
                        temp.write(data)
                    os.link(temp_name, dest)
                finally:
                    os.unlink(temp_name)
            except FileExistsError:
                print(f"Refusing to overwrite {args.file}; choose a "
                      "new file name.", file=sys.stderr)
                return 1
            except OSError as error:
                print(f"Cannot write {args.file}: {error}",
                      file=sys.stderr)
                return 1
            print(f"Wrote starter commons "
                  f"{_printable(report['name'])!r} "
                  f"({report['works']} work(s), "
                  f"{report['total_bytes']} bytes, "
                  f"{report['held']} held here) to {args.file}")
            for warning in report["warnings"]:
                print(f"warning: {_printable(warning)}")
            print(f"  {report['follow_id'] or report['collection_id']}")
            print("Volunteers check it with 'commons verify "
                  f"{args.file}' and commit a shelf with 'commons "
                  f"adopt {args.file}', then sync from a shelf that "
                  "holds the works. The package carries no work "
                  "bytes, no keys, and no peer addresses; license "
                  "and provenance are your signed claims, so check "
                  "them before you hand it out.")
            return 0
        # adopt
        until = None
        if args.until is not None:
            try:
                until = _until_timestamp(args.until)
            except ValueError:
                print("--until must be a date like 2027-01-01",
                      file=sys.stderr)
                return 1
        try:
            data = _read_input_file(args.file, MAX_COMMONS_BYTES)
        except OSError as error:
            print(f"Não consegui ler o arquivo {args.file}: "
                  f"confira se ele existe e se o caminho está "
                  f"certo. Nada foi feito.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot read {args.file}: {error}", file=sys.stderr)
            return 1
        try:
            report = adopt_commons(node, data, until=until)
        except CommonsError as error:
            for problem in error.problems:
                print(f"Refused: {_printable(problem)}",
                      file=sys.stderr)
            print("Nothing was imported or pledged.",
                  file=sys.stderr)
            return 1
        summary = report["summary"]
        verb = "Renewed pledge" if report["pledge_renewed"] else "Pledged"
        expiry = (f"until {_date_of(report['pledge_until'])}"
                  if report["pledge_until"] else "with no expiry")
        print(f"Adopted {_printable(summary['name'])!r}: "
              f"{summary['works']} work(s), "
              f"{summary['total_bytes']} bytes; catalog import "
              f"{report['import']}.")
        for warning in report["warnings"]:
            print(f"warning: {_printable(warning)}")
        print(f"{verb}: this shelf will keep {report['pledge_target']} "
              f"{expiry} ({report['held']} held, "
              f"{report['pending']} pending, "
              f"{report['missing']} missing).")
        print("Nothing was dialed. The next sync from a shelf that "
              "holds the works pins them, subject to the curator "
              "blocklist, key revocation, and the disk budget. "
              "'pledge list' shows whether the pledge is being kept.")
        return 0

    if args.command == "health":
        if _paging_refused(args, "health", "shown works"):
            return 2
        if _paging_refused(args, "health", "pledge warnings",
                           limit_attr="pledge_limit",
                           offset_attr="pledge_offset",
                           limit_flag="--pledge-limit",
                           offset_flag="--pledge-offset"):
            return 2
        if args.min_copies < 1:
            print("--min-copies must be at least 1", file=sys.stderr)
            return 1
        rows = node.replication_health(min_copies=args.min_copies)
        _pt_lead(
            f"Saúde da replicação: {len(rows)} obra(s) "
            f"conhecida(s), "
            f"{sum(1 for row in rows if row['status'] == 'orphan')} "
            f"órfã(s) (nenhuma cópia conhecida) e "
            f"{sum(1 for row in rows if row['status'] == 'at-risk')} "
            f"em risco (abaixo de {args.min_copies} cópia(s) "
            f"conhecida(s)). As contagens são das prateleiras que "
            f"esta viu servindo partes conferidas nos últimos 30 "
            f"dias, mais ela mesma — não são prova de prateleiras "
            f"independentes.")
        # Paging bounds the shown rows (orphans/at-risk, or every
        # known work with --all) and, independently, the pledge
        # warnings below; the summary counts and closing
        # explanation still cover every row and print on every
        # page. replication_health
        # orders by (known_copies, title, work_id), so the order
        # is already total and pages never overlap or skip a work.
        shown = rows if args.all else [
            row for row in rows if row["status"] != "ok"]
        total = len(shown)
        page = _page_of(shown, args)
        if shown and not page:
            print(f"No shown works at offset {args.offset}; health "
                  f"lists {total} shown work(s). "
                  "Use a smaller --offset.")
        for row in page:
            where = "held here" if row["held_here"] else (
                "pending here" if row["pending_here"] else "not held here")
            print(f"{row['status']}: {_printable(row['title']) or '(untitled)'}"
                  f" — {row['known_copies']} known "
                  f"cop{'y' if row['known_copies'] == 1 else 'ies'}"
                  f" ({where}; served by "
                  f"{len(row['served_holders'])} source(s), claimed by "
                  f"{len(row['claimed_holders'])} more)")
            print(f"  {row['work_id']}"
                  f"{'  (pledged here)' if row['pledged_here'] else ''}")
            if row["status"] == "orphan" and not row["declined_here"]:
                print("  adopt it: sync from a shelf that holds it, or "
                      "ask one to pin it — no known copy survives if "
                      "the shelves that have it go away")
            elif row["status"] == "at-risk" and row["held_here"]:
                print("  keep pinning it, and ask another shelf to "
                      "pin it too")
        if page:
            _print_page_note(args, len(page), total, "shown works",
                             "health")
        orphans = sum(1 for row in rows if row["status"] == "orphan")
        at_risk = sum(1 for row in rows if row["status"] == "at-risk")
        print(f"Health: {len(rows)} known work(s), {orphans} orphan(s), "
              f"{at_risk} at risk (below {args.min_copies} known copies).")
        # pledge_status orders by (pledged_at, target), so warning
        # pages never overlap or skip; keeping pledges warn about
        # nothing and are not part of the paged set.
        warnings = [row for row in node.pledge_status()
                    if row["state"] != "keeping"]
        warning_page = _page_of(warnings, args,
                                limit_attr="pledge_limit",
                                offset_attr="pledge_offset")
        if warnings and not warning_page:
            print(f"No pledge warnings at --pledge-offset "
                  f"{args.pledge_offset}; health lists "
                  f"{len(warnings)} pledge warning(s). "
                  "Use a smaller --pledge-offset.")
        for pledge_row in warning_page:
            print(f"Pledge {pledge_row['state']}: "
                  f"{_printable(pledge_row['collection_name']) or pledge_row['target']}"
                  f" ({pledge_row['held']}/{pledge_row['works']} held) "
                  "— see 'pledge list'.")
        if warning_page:
            _print_page_note(args, len(warning_page), len(warnings),
                             "pledge warnings", "health",
                             limit_flag="--pledge-limit",
                             offset_flag="--pledge-offset",
                             offset_attr="pledge_offset")
        print("Counts are sources this shelf has seen serving verified "
              "chunks in the last 30 days, plus itself — not proven "
              "independent nodes. Claimed holders include signed "
              "holder statements relayed from shelves never met; "
              "claims are never counted. Syncing refreshes what this "
              "shelf knows.")
        return 0

    if args.command == "holders":
        if args.holders_command == "publish":
            # Node key, never the curator key: the statement links a
            # key to what this shelf holds, and that must not also
            # link it to everything the curator has published.
            identity = _load_or_create_identity(data_dir, "node.key", "node")
            statement = node.publish_holder_statement(identity)
            print(f"Published holder statement ({statement.pseudonym}): "
                  f"{len(statement.work_ids)} work(s) held complete, "
                  f"valid until {statement.expires_at} (epoch).")
            print("Peers that sync with you will learn it and pass it on; "
                  "health elsewhere will show this shelf as a claimed "
                  "holder — a claim, never a counted copy. Re-publish "
                  "to refresh it or to drop works you no longer hold.")
            return 0
        if _paging_refused(args, "holders list",
                           "holder statements"):
            return 2
        # Oldest first as always, with the node key breaking
        # same-second ties so pages never overlap or skip a
        # statement.
        statements = sorted(
            node.known_holder_statements(),
            key=lambda statement: (statement.created_at,
                                   statement.node_key))
        if not statements:
            _pt_lead("Esta prateleira ainda não aprendeu "
                     "nenhuma declaração de guarda. Sincronize "
                     "com outra prateleira, ou publique a sua "
                     "com 'holders publish'.")
            print("No holder statements learned yet. Sync from a peer, "
                  "or publish your own with 'holders publish'.")
            return 0
        total = len(statements)
        _pt_lead(f"Declarações de guarda que esta prateleira "
                 f"aprendeu: {total}. Uma declaração é uma "
                 f"afirmação de quem a assinou, não uma cópia "
                 f"contada: só conta quem serve partes "
                 f"conferidas.")
        page = _page_of(statements, args)
        if not page:
            print(f"No holder statements at offset {args.offset}; "
                  f"this shelf has learned {total} holder "
                  "statement(s). Use a smaller --offset.")
            print("Claims are reported in 'health' but never counted as "
                  "copies: only serving verified chunks counts.")
            return 0
        for statement in page:
            print(f"{statement.label} ({statement.pseudonym}): "
                  f"claims {len(statement.work_ids)} work(s), "
                  f"stated {statement.created_at}, "
                  f"expires {statement.expires_at} (epoch)")
        _print_page_note(args, len(page), total,
                         "holder statements", "holders list")
        print("Claims are reported in 'health' but never counted as "
              "copies: only serving verified chunks counts.")
        return 0

    if args.command == "sync":
        proxy = _checked_proxy(args.proxy)
        if proxy is False:
            return 1
        if proxy is not None:
            print(f"Syncing through SOCKS5 proxy {proxy}; peers see "
                  "the proxy's network, not this address, and a proxy "
                  "failure dials nothing directly.")
        tls_ca = _checked_tls_ca(args.tls_ca)
        if tls_ca is False:
            return 1
        for url in args.url:
            # The same judge the peer announcements use (hidden
            # clients, 0.42.27, technical F1/F3): it refuses, before
            # anything dials, whitespace/control characters in the
            # host, a non-numeric or out-of-range port, embedded
            # credentials and a fragment -- spellings the old
            # scheme/netloc check let through to the HTTP stack,
            # which answered with a raw traceback (InvalidURL) or
            # dialed the credential as part of the host and echoed
            # it back in the failure message.
            if not is_valid_peer_address(url):
                # Never echo embedded credentials back to the
                # terminal or a log: show the address with any
                # userinfo stripped.
                shown = re.sub(r"(://)[^/@\s]*@", r"\1", url)
                _refused_pt(
                    f"Não é um endereço de prateleira: {shown!r}. "
                    "Escreva o endereço completo de uma prateleira "
                    "que esteja servindo, por exemplo: "
                    "sync http://peer.example:8788. Nada foi "
                    "sincronizado.",
                    f"Not a shelf address: {shown!r}. Give the full "
                    "address of a serving shelf, e.g. "
                    "sync http://peer.example:8788")
                return 1
        try:
            report = node.sync_from_urls(args.url, proxy=proxy,
                                         tls_ca=tls_ca)
        except IntegrityError as error:
            # A peer that answers with a redirect away from the
            # address that was named, an oversized answer, or
            # bytes that are not the catalog it claims: refused
            # in words, like every other bad address above --
            # never a traceback (hidden client, 0.42.12: the
            # redirect refusal reached the terminal as a raw
            # IntegrityError because this except named only
            # URLError/OSError/ValueError).
            if "redirect" in str(error):
                _refused_pt(
                    f"A outra prateleira tentou mandar esta "
                    f"sincronização para outro endereço, e isso "
                    f"foi recusado: só vale o endereço que você "
                    f"escreveu ({', '.join(args.url)}). Se a "
                    f"prateleira mudou de endereço, sincronize "
                    f"pelo endereço novo. Nada foi buscado nesta "
                    f"rodada.",
                    f"Sync refused: the peer answered with a "
                    f"redirect away from the address that was "
                    f"named ({error}). Sync from the new address "
                    f"instead. Nothing was fetched in this round.")
            else:
                _refused_pt(
                    f"A outra prateleira respondeu algo que não "
                    f"confere com o catálogo esperado, e a "
                    f"sincronização foi recusada. Nada foi "
                    f"buscado nesta rodada.",
                    f"Sync refused: the peer's answer failed "
                    f"the integrity checks ({error}). Nothing "
                    f"was fetched in this round.")
            return 1
        except (urllib.error.URLError, OSError, ValueError) as error:
            reason = getattr(error, "reason", error)
            _refused_pt(
                f"Não deu para sincronizar: não alcancei "
                f"{', '.join(args.url)}. Confira o endereço e se a "
                "outra prateleira está servindo (cypherlibrary "
                "serve), e tente de novo. Nada foi buscado nesta "
                "rodada.",
                f"Sync failed: could not reach "
                f"{', '.join(args.url)} ({reason}). Check the "
                "address and that the other shelf is serving "
                "(cypherlibrary serve), then try again. Nothing "
                "was fetched in this round.")
            return 1
        print(f"Sync from {', '.join(args.url)}: {report}")
        _print_deferred_hint(report)
        return 0

    if args.command == "peers":
        if _paging_refused(args, "peers", "peer announcements"):
            return 2
        # Oldest first as always, with the node key breaking
        # same-second ties so pages never overlap or skip a peer.
        peers = sorted(node.known_peers(),
                       key=lambda peer: (peer.created_at,
                                         peer.node_key))
        if not peers:
            _pt_lead("Esta prateleira ainda não conhece outras "
                     "prateleiras. Sincronize com uma, ou leia "
                     "um diretório, para conhecer algumas.")
            print("No known peers yet. Sync from a peer or read a directory to learn some.")
            return 0
        total = len(peers)
        _pt_lead(f"Outras prateleiras que esta conhece: "
                 f"{total}.")
        page = _page_of(peers, args)
        if not page:
            print(f"No peer announcements at offset {args.offset}; "
                  f"this shelf knows {total} peer announcement(s). "
                  "Use a smaller --offset.")
            return 0
        for peer in page:
            print(f"{_printable(peer.name)} ({peer.pseudonym}) -> "
                  f"{', '.join(peer.addresses)}")
        _print_page_note(args, len(page), total,
                         "peer announcements", "peers")
        return 0

    if args.command == "reputation":
        if args.reputation_command == "reset":
            dropped = node.reputation.reset(args.address)
            node._save()
            if args.address and not dropped:
                print(f"No reputation recorded for {args.address}")
                return 1
            print(f"Forgot reputation for {dropped} peer address(es). "
                  "Ordering starts neutral again; nothing else changes.")
            return 0
        command = ("reputation list"
                   if args.reputation_command == "list"
                   else "reputation")
        if _paging_refused(args, command, "reputation entries"):
            return 2
        # sorted_entries orders by (-score, address) and addresses
        # are unique, so the order is already total and pages
        # never overlap or skip an entry.
        entries = node.reputation.sorted_entries()
        if not entries:
            _pt_lead("Ainda não há reputação de prateleiras "
                     "parceiras. Sincronize com uma e esta "
                     "prateleira lembra o que observou.")
            print("No peer reputation yet. Sync from a peer and this "
                  "shelf will remember what it observed.")
            return 0
        total = len(entries)
        _pt_lead(f"Reputação observada de prateleiras "
                 f"parceiras: {total}. É observação só desta "
                 f"prateleira, nunca compartilhada.")
        page = _page_of(entries, args)
        if not page:
            print(f"No reputation entries at offset {args.offset}; "
                  f"this shelf remembers {total} reputation "
                  "entry(ies). Use a smaller --offset.")
            print("Local observations only: reputation is never shared, "
                  "and a good score only means being asked first — every "
                  "byte is still verified.")
            return 0
        now = int(time.time())
        for entry in page:
            backoff = ""
            if entry.in_backoff(now):
                backoff = (f" backoff_until={entry.backoff_until()} "
                           "(sync-known skips it; --force dials anyway)")
            print(f"{entry.address} score={entry.score} "
                  f"catalog_ok={entry.catalog_ok} "
                  f"catalog_failed={entry.catalog_failed} "
                  f"consecutive_failures={entry.consecutive_failures} "
                  f"good_chunks={entry.good_chunks} "
                  f"bad_chunks={entry.bad_chunks}{backoff}")
        _print_page_note(args, len(page), total,
                         "reputation entries", command)
        print("Local observations only: reputation is never shared, "
              "and a good score only means being asked first — every "
              "byte is still verified.")
        return 0

    if args.command == "export-directory":
        peers = [peer for peer in node.known_peers() if peer.verify()]
        own_key = ""
        try:
            own_node = load_identity_file(data_dir / "node.key")
        except (OSError, ValueError):
            own_node = None
        if own_node is not None:
            own_key = own_node.public_key_hex
        own = [peer for peer in peers if peer.node_key == own_key] if own_key else []
        if own and not args.include_own:
            peers = [peer for peer in peers if peer.node_key != own_key]
        if not peers:
            print("No fresh peer announcements to publish. Sync from a "
                  "peer or import a directory first"
                  + (" (your own announcement is excluded; pass "
                     "--include-own to list it)." if own else "."),
                  file=sys.stderr)
            return 1
        name = args.directory_name.strip() or f"{node.name} peer directory"
        if len(name) > 500:
            print("Directory name is too long (500 characters max).",
                  file=sys.stderr)
            return 1
        identity = _load_or_create_identity(data_dir)
        directory = publish_directory(identity, name, peers)
        data = serialize_directory(directory)
        try:
            _write_output_file(args.file, data)
        except OSError as error:
            print(f"Cannot write {args.file}: {error}",
                  file=sys.stderr)
            return 1
        print(f"Wrote peer directory {_printable(name)!r} "
              f"({len(peers)} announcement(s), {len(data)} bytes) "
              f"to {args.file}")
        print(f"  directory: {directory.directory_id} "
              f"by {directory.publisher_pseudonym}")
        if own and not args.include_own:
            print("Your own announcement was left out, so this file "
                  "does not link your curator key to your shelf's "
                  "address (--include-own lists it).")
        if own and args.include_own:
            print("Warning: this file lists your own announcement "
                  "under your curator key, linking that identity to "
                  "your shelf's address for anyone who reads it.")
        print("Anyone can import it to learn these peers; entries "
              "expire with their announcements, so re-export to "
              "stay current. You vouch for the list, not for the "
              "shelves: each announcement still verifies on its own.")
        return 0

    if args.command == "import-directory":
        # Read at most cap+1 bytes, like import-catalog: the size
        # check must run before a giant file is loaded whole.
        try:
            data = _read_input_file(args.file, MAX_DIRECTORY_BYTES)
        except OSError as error:
            print(f"Não consegui ler o arquivo {args.file}: "
                  f"confira se ele existe e se o caminho está "
                  f"certo. Nada foi feito.", file=sys.stderr)
            print("Detalhe técnico, em inglês, para quem for "
                  "investigar:", file=sys.stderr)
            print(f"Cannot read {args.file}: {error}",
                  file=sys.stderr)
            return 1
        try:
            report = import_directory(node, data)
        except DirectoryError as error:
            _refused_pt(
                "Recusei o diretório de prateleiras: ele tem um "
                "problema nomeado no detalhe abaixo. Nada foi "
                "aprendido dele.",
                f"Refused directory: {error}")
            return 1
        directory = report.directory
        print(f"Directory {_printable(directory.name)!r} "
              f"by {directory.publisher_pseudonym} "
              f"({directory.directory_id})")
        print(f"Import from {args.file}: {report}")
        print("Imported peers are learned, not dialed. Run 'peers' "
              "to see them and 'sync-known' to sync; it refuses "
              "loopback/private addresses unless you pass "
              "--allow-private. A publisher can list shelves that "
              "do not exist or are not honest — only import "
              "directories from publishers whose judgement you mean "
              "to use.")
        return 0

    if args.command == "sync-known":
        proxy = _checked_proxy(args.proxy)
        if proxy is False:
            return 1
        if proxy is not None:
            print(f"Syncing through SOCKS5 proxy {proxy}; peers see "
                  "the proxy's network, not this address, and a proxy "
                  "failure dials nothing directly.")
        tls_ca = _checked_tls_ca(args.tls_ca)
        if tls_ca is False:
            return 1
        report = node.sync_from_known_peers(
            allow_private=args.allow_private, proxy=proxy, tls_ca=tls_ca,
            force=args.force)
        print(f"Sync from known peers: {report}")
        _print_deferred_hint(report)
        return 0

    if args.command == "announce":
        if not is_valid_peer_address(args.address):
            _refused_pt(
                f"Não é um endereço de prateleira válido: "
                f"{args.address}. Nada foi anunciado.",
                f"Not a valid peer address: {args.address}")
            return 1
        # A separate node key, never the curator key: announcing links
        # a key to a reachable address, and that must not also link it
        # to everything the curator has published.
        identity = _load_or_create_identity(data_dir, "node.key", "node")
        announcement = announce(identity, node.name, [args.address])
        if not node.add_peer_announcement(announcement):
            _refused_pt(
                "Anúncio recusado: já existe um anúncio mais "
                "recente deste endereço. Nada foi anunciado.",
                "Announcement refused (already announced more "
                "recently?).")
            return 1
        print(f"Announced {node.name} ({announcement.pseudonym}) at {args.address}")
        print("Peers that sync with you will learn this announcement and pass it on.")
        for warning in assess_address(args.address).warnings:
            print(f"Warning: this address is {warning}.")
        if not assess_address(args.address).dialed_by_default:
            print("sync-known skips such addresses by default; only "
                  "LAN peers using --allow-private would dial it.")
        print(f"Verify it answers with: check-address {args.address} "
              "(from another network, for an internet verdict).")
        return 0

    if args.command == "check-address":
        if args.timeout <= 0:
            print("--timeout must be positive", file=sys.stderr)
            return 1
        proxy = _checked_proxy(args.proxy)
        if proxy is False:
            return 1
        if proxy is not None:
            print(f"Probing through SOCKS5 proxy {proxy}; the "
                  "address is not dialed directly.")
        result = probe_address(args.address, timeout=args.timeout,
                               proxy=proxy)
        # Portuguese first, like the rest of the terminal since
        # 0.40.11: the verdict a Portuguese-only operator needs
        # leads, and the technical block below stays whole in
        # English under its label (hidden clients on 0.40.11,
        # hurried F2: check-address had not one Portuguese line).
        _kind_pt = {
            "loopback": "endereço desta própria máquina (loopback)",
            "local_name": "nome que só vale nesta máquina ou rede",
            "onion": "endereço .onion, de rede de anonimato",
            "reserved": "endereço reservado, onde nada responde",
            "dns_name": "nome DNS",
            "shared": "endereço atrás do NAT da operadora (CGNAT)",
            "link_local": "endereço do próprio segmento de rede",
            "private": "endereço da rede de casa (LAN privada)",
            "public_ip": "endereço público",
            "invalid": "endereço inválido",
        }.get(result.assessment.kind, result.assessment.kind)
        print(f"Endereço conferido: {args.address}")
        print(f"Tipo: {_kind_pt}.")
        if result.is_shelf:
            print("Respondeu uma prateleira do LIV nesse endereço"
                  + (f" ({result.shelf_name!r})."
                     if result.shelf_name else "."))
        elif result.answered:
            print("Algo respondeu nesse endereço, mas não é uma "
                  "prateleira do LIV.")
        else:
            print("Nada respondeu nesse endereço.")
        print("Detalhe técnico, em inglês, para quem for "
              "investigar:")
        print(f"{args.address}: {result.assessment.kind}")
        for warning in result.assessment.warnings:
            print(f"  warning: {warning}")
        print(f"  probe: {result.detail}"
              f"{f' ({result.shelf_name!r}, {result.protocol})' if result.is_shelf else ''}")
        if proxy is not None:
            print("  note: this verdict is for the path through "
                  "that proxy's network — for a .onion address that "
                  "is the only path there is; for a public address "
                  "it does not prove direct reachability.")
        else:
            print("  note: probing from this machine or LAN cannot "
                  "prove the address works from the internet (a LAN "
                  "route may answer where the internet cannot, and "
                  "routers often refuse to hairpin a public address "
                  "back inside). Check from another network for that "
                  "verdict. Behind a home router, 'map-port' asks it "
                  "(UPnP, NAT-PMP, or PCP) to forward the port; an "
                  "unreachable shelf "
                  "can still pull from reachable peers.")
        return 0 if result.is_shelf else 1

    if args.command == "reflexive-address":
        if args.timeout <= 0:
            print("--timeout must be positive", file=sys.stderr)
            return 1
        try:
            result = discover_reflexive_address(
                args.server, timeout=args.timeout)
        except StunError as error:
            print(f"Reflexive address not learned: {error}",
                  file=sys.stderr)
            return 1
        print(f"Reflexive address: {result.address} "
              f"({result.assessment.kind}, via "
              f"{result.source_attribute} from STUN server "
              f"{result.server} at {result.server_address})")
        for warning in result.warnings:
            print(f"  warning: {warning}")
        for warning in result.assessment.warnings:
            print(f"  warning: this address is {warning}.")
        print("  note: this is the UDP mapping toward that server, "
              "not a shelf address — do not announce it. The "
              "mapping may be endpoint-dependent (symmetric NAT), "
              "so it may not be reusable toward anyone else, and "
              "it says nothing about the TCP port the shelf "
              "serves on. Learning it is diagnosis, not hole "
              "punching: 'map-port' asks the router to forward "
              "the shelf port, and a shelf behind carrier-grade "
              "NAT can serve through a relay instead. The reply "
              "is unauthenticated, so cross-check it (for example "
              "against map-port's external address) before "
              "trusting it.")
        return 0


    if args.command == "punch-probe":
        print(f"Probing {args.peer} for up to {args.seconds:g}s: "
              "the other operator must run punch-probe toward "
              "your reflexive address at roughly the same time, "
              "or nothing will arrive.")
        try:
            result = run_punch_probe(
                args.peer, local_port=args.local_port,
                seconds=args.seconds, interval=args.interval,
                token=args.token)
        except PunchError as error:
            print(f"Punch probe not run: {error}", file=sys.stderr)
            return 1
        for warning in result.warnings:
            print(f"  warning: {warning}")
        counts = (f"sent {result.sent} probe(s) from local UDP "
                  f"port {result.local_port} to "
                  f"{result.peer_address}, received "
                  f"{result.received} valid probe(s) from that "
                  f"exact address")
        ignored = (result.ignored_wrong_source
                   + result.ignored_bad_shape
                   + result.ignored_token_mismatch)
        if ignored:
            counts += (f"; ignored {ignored} datagram(s) "
                       f"({result.ignored_wrong_source} wrong "
                       f"source, {result.ignored_bad_shape} wrong "
                       f"shape, {result.ignored_token_mismatch} "
                       f"token mismatch)")
        if result.send_errors:
            counts += f"; {result.send_errors} send(s) failed"
        if result.truncated:
            counts += "; stopped early at the datagram cap"
        print(f"  {counts}.")
        if result.first_unexpected_source:
            print(f"  note: a probe-shaped datagram arrived from "
                  f"{result.first_unexpected_source}, not the "
                  f"address asked — that is the "
                  f"endpoint-dependent (symmetric) NAT tell: the "
                  f"mapping toward you differs from the reflexive "
                  f"address the peer reported.")
        if result.path_open:
            print(f"UDP path open: the peer's probe arrived "
                  f"{result.first_received_after:.1f}s into the "
                  f"window. Honest limits: this proves a UDP path "
                  f"existed between the two reflexive addresses "
                  f"during the window only — nothing keeps the "
                  f"mapping alive past the window (NAT mappings "
                  f"expire). To sync over such a path, run "
                  f"punch-serve / punch-sync toward each other; "
                  f"for a shelf peers can dial any time, map-port "
                  f"or a relay is the path.")
            return 0
        print("No valid probe arrived before the window ended: "
              "the path did not open. Either side may be behind "
              "endpoint-dependent (symmetric) or carrier-grade "
              "NAT, the reflexive address/port may not match the "
              "mapping toward this machine (bind --local-port to "
              "the port reflexive-address reported), the other "
              "operator may not have been probing at the same "
              "time, or a firewall dropped the datagrams. "
              "map-port or a relay remains the reachable-shelf "
              "path.", file=sys.stderr)
        return 1

    if args.command == "punch-invite":
        # --reply-to answers a received invite with a
        # counterpart naming this side's address under the
        # same token, so neither operator hand-types an
        # address. --expect-inviter authenticates whose
        # invite is being answered, so without --reply-to
        # (and when malformed) it is a usage error before
        # anything is read or written, mirroring punch-sync.
        # The received invite is verified, the expectation
        # checked, and the expiry bound settled before the
        # local identity is even loaded: every refusal writes
        # nothing, and the token is never printed.
        expected = None
        if args.expect_inviter is not None:
            if args.reply_to is None:
                print("Invalid punch-invite option: "
                      "--expect-inviter needs --reply-to "
                      "<file>: without a received invite there "
                      "is no inviter to expect, and an invite "
                      "you issue yourself carries no other "
                      "key to compare", file=sys.stderr)
                return 2
            try:
                expected = _checked_expect_inviter(
                    args.expect_inviter)
            except ValueError as error:
                print(f"Invalid punch-invite option: {error}",
                      file=sys.stderr)
                return 2
        reply_to = None
        if args.reply_to is not None:
            if os.path.abspath(args.reply_to) == \
                    os.path.abspath(args.file):
                print("Invalid punch-invite option: the "
                      "counterpart file must not be the "
                      "received invite file itself; answering "
                      "an invite must not destroy the only "
                      "copy of it", file=sys.stderr)
                return 2
            reply_to = _read_punch_invite(args.reply_to)
            if reply_to is None:
                print("Punch invite not written: the invite "
                      "being answered was refused above.",
                      file=sys.stderr)
                return 1
            if expected is not None \
                    and not reply_to.inviter.startswith(expected):
                _print_inviter_mismatch(
                    expected, reply_to, args.reply_to,
                    "Refusing to write a counterpart invite "
                    "— anyone can sign an invite with their "
                    "own key, so this is not the inviter you "
                    "expected. Nothing was written.")
                return 1
            try:
                counterpart_expiry(reply_to, args.minutes)
            except PunchInviteError as error:
                print(f"Punch invite not written: {error}",
                      file=sys.stderr)
                return 1
        identity = _load_or_create_identity(data_dir)
        try:
            if reply_to is not None:
                invite = create_reply_invite(
                    identity, args.address, reply_to,
                    minutes=args.minutes, note=args.note)
            else:
                invite = create_invite(
                    identity, args.address,
                    minutes=60 if args.minutes is None
                    else args.minutes,
                    note=args.note)
            write_invite_file(args.file, invite,
                              overwrite=args.force)
        except (PunchInviteError, OSError) as error:
            print(f"Punch invite not written: {error}",
                  file=sys.stderr)
            return 1
        if reply_to is not None:
            print(f"Wrote counterpart punch invite for "
                  f"{invite.address} to {args.file}, signed "
                  f"by {identity.pseudonym} "
                  f"({identity.public_key_hex}), answering "
                  f"the invite from "
                  f"{pseudonym_for(reply_to.inviter)} "
                  f"({reply_to.inviter}) naming "
                  f"{reply_to.address}, valid until "
                  f"{_invite_expiry_text(invite)} — never "
                  f"past the received invite's expiry.")
            if invite.note:
                print(f"  note: {_printable(invite.note)}")
            print("Treat the file like a password: you "
                  "already held the token from the received "
                  "invite, so this counterpart grants no new "
                  "power, but it is another bearer copy of "
                  "that token until it expires — hand it "
                  "back out of band (or introduce yourself through a "
                  "rendezvous server instead), and do not publish it. The token "
                  "is not encryption: catalog and chunks "
                  "remain readable on the punched path.")
            print("Next, at roughly the same time inside "
                  "the window, with no address hand-typed "
                  "on either side: if you are the reader, "
                  "you run 'punch-sync --invite "
                  f"{args.reply_to} --expect-inviter "
                  f"{reply_to.inviter} --local-port <your "
                  "reflexive port>' and the serving side "
                  "runs 'punch-serve --reader-invite "
                  f"{args.file} --expect-inviter "
                  f"{identity.public_key_hex} --local-port "
                  "<their reflexive port>'; if you are the "
                  "serving side answering a reader's invite, "
                  "swap the files — you punch-serve "
                  "--reader-invite the received file and "
                  "the reader punch-sync --invite this "
                  "counterpart. Endpoint-dependent or "
                  "carrier-grade NAT may still defeat the "
                  "punch, and a relay remains the fallback.")
            return 0
        print(f"Wrote punch invite for {invite.address} to "
              f"{args.file}, signed by {identity.pseudonym} "
              f"({identity.public_key_hex}), valid until "
              f"{_invite_expiry_text(invite)}.")
        if invite.note:
            print(f"  note: {_printable(invite.note)}")
        print("Treat the file like a password: whoever holds it "
              "holds the token that filters who may ask this "
              "shelf over the punched path, until it expires. "
              "Hand it to the reader out of band (or have them "
              "introduce themselves through a rendezvous server "
              "instead) and do not publish it.")
        print("Next, at roughly the same time inside the window: "
              "the reader can first run 'punch-invite-check "
              "<file> --expect-inviter <your key above>' (it "
              "dials nothing), then answer with 'punch-invite "
              "<reader-reflexive-host:port> <counterpart-file> "
              f"--reply-to {args.file} --expect-inviter "
              f"{identity.public_key_hex}' and hand the "
              "counterpart back, so you run 'punch-serve "
              "--reader-invite <counterpart-file> "
              "--expect-inviter <reader key> --local-port "
              "<your reflexive port>' and the reader runs "
              f"'punch-sync --invite {args.file} "
              "--expect-inviter <your key above> "
              "--local-port <their reflexive port>' — no "
              "address hand-typed on either side. Or the "
              "reader issues their own invite naming their "
              "reflexive address "
              "('punch-invite <reader-reflexive-host:port> "
              "<reader-file>') and hands it to you, and you run "
              "'punch-serve --reader-invite <reader-file> "
              "--expect-inviter <reader key> --local-port "
              "<your reflexive port>' instead of hand-copying "
              "the reader's address, and the reader runs "
              "'punch-sync --own-invite <reader-file> "
              "<your-reflexive-host:port> --local-port "
              "<their reflexive port>' presenting the token "
              "from their own invite. The token itself is never "
              "printed; endpoint-dependent or carrier-grade NAT "
              "may still defeat the punch, and a relay remains "
              "the fallback.")
        return 0


    if args.command == "rendezvous-announce":
        identity = _load_or_create_identity(data_dir)
        try:
            presence = create_presence(
                identity, args.address, minutes=args.minutes)
            post_presence(args.server, presence)
        except RendezvousError as error:
            print(f"Rendezvous presence not posted: {error}",
                  file=sys.stderr)
            return 1
        print(f"Posted rendezvous presence for "
              f"{identity.pseudonym} ({identity.public_key_hex}) "
              f"at {presence.address} to {args.server}, valid "
              f"until {_invite_time_text(presence.expires_at)}.")
        print("Anyone who knows this curator key and asks that "
              "server can now see this reflexive address during "
              "the window, and the server learns that this key "
              "announced, when, and from where the post arrived. "
              "Introductions readers post are sealed to this "
              "shelf — the server cannot read them. Next: run "
              f"'rendezvous-fetch {args.server}' inside the "
              "window, then punch-serve --reader-invite the "
              "fetched invite while the reader punch-syncs. "
              "Re-run rendezvous-announce to renew; nothing is "
              "kept alive past the window.")
        return 0

    if args.command == "rendezvous-introduce":
        # The presence is looked up and verified before the local
        # identity is loaded or any file written: a refused or
        # absent presence leaves nothing behind.
        try:
            presence = lookup_presence(args.server, args.key)
        except RendezvousError as error:
            print(f"Not introduced: {error}", file=sys.stderr)
            return 1
        now = int(datetime.datetime.now(
            datetime.timezone.utc).timestamp())
        remaining_minutes = max(0, (presence.expires_at - now) // 60)
        minutes = (min(60, remaining_minutes)
                   if args.minutes is None else args.minutes)
        if minutes < 1 or now + minutes * 60 > presence.expires_at:
            print("Not introduced: the invite window must fit "
                  "inside the presence window (about "
                  f"{remaining_minutes} minute(s) left); ask the "
                  "shelf to re-announce, or use fewer --minutes.",
                  file=sys.stderr)
            return 1
        identity = _load_or_create_identity(data_dir)
        try:
            invite = create_invite(
                identity, args.address, minutes=minutes)
            # Write our own copy first: if posting then fails, the
            # file is merely useless; posting first and failing to
            # write would leave the shelf holding a token we
            # cannot present.
            write_invite_file(args.file, invite,
                              overwrite=args.force)
            post_introduction(args.server,
                              seal_introduction(presence, invite))
        except (PunchInviteError, RendezvousError, OSError) as error:
            print(f"Not introduced: {error}", file=sys.stderr)
            return 1
        print(f"Introduced {identity.pseudonym} "
              f"({identity.public_key_hex}) to "
              f"{pseudonym_for(presence.key)} ({presence.key}) "
              f"through {args.server}: your sealed invite names "
              f"{invite.address} and is valid until "
              f"{_invite_expiry_text(invite)}; your own copy is "
              f"{args.file} (owner-only, bearer credential — the "
              "token is never printed, and the server holds only "
              "ciphertext).")
        print("Next, at roughly the same time inside the window: "
              "the shelf runs 'rendezvous-fetch "
              f"{args.server}' and then 'punch-serve "
              "--reader-invite <fetched-file> --expect-inviter "
              f"{identity.public_key_hex} --local-port <their "
              "reflexive port>', and you run 'punch-sync "
              f"--own-invite {args.file} {presence.address} "
              "--local-port <your reflexive port>'. "
              "Endpoint-dependent or carrier-grade NAT may still "
              "defeat the punch, and a relay remains the fallback.")
        return 0

    if args.command == "rendezvous-fetch":
        identity = _load_or_create_identity(data_dir)
        try:
            invites, refused = fetch_introductions_report(
                args.server, identity)
        except RendezvousError as error:
            print(f"Introductions not fetched: {error}",
                  file=sys.stderr)
            return 1
        out_dir = (Path(args.out_dir) if args.out_dir
                   else data_dir / "rendezvous-introductions")
        written = []
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            for invite in invites:
                name = (f"reader-{invite.inviter[:12]}-"
                        f"{invite.issued_at}.invite")
                destination = out_dir / name
                suffix = 2
                while destination.exists() or destination.is_symlink():
                    destination = out_dir / (
                        f"reader-{invite.inviter[:12]}-"
                        f"{invite.issued_at}-{suffix}.invite")
                    suffix += 1
                write_invite_file(destination, invite)
                written.append((invite, destination))
        except OSError as error:
            print(f"Fetched introductions could not all be "
                  f"written: {error}. Fetching consumed them on "
                  "the server; ask readers whose invite was not "
                  "written to introduce again.", file=sys.stderr)
            return 1
        if refused:
            print(f"Refused {refused} introduction(s) that did not "
                  "unseal for this shelf or whose invite did not "
                  "verify; nothing from them was written.")
        if not written:
            print("No introductions waiting for "
                  f"{identity.pseudonym} ({identity.public_key_hex}) "
                  f"at {args.server}.")
            return 0
        for invite, destination in written:
            print(f"Reader introduction from "
                  f"{pseudonym_for(invite.inviter)} "
                  f"({invite.inviter}) naming {invite.address}, "
                  f"valid until {_invite_expiry_text(invite)}, "
                  f"written owner-only to {destination} (bearer "
                  "credential; token never printed).")
            print("Next, at roughly the same time inside the "
                  "window: you run 'punch-serve --reader-invite "
                  f"{destination} --expect-inviter "
                  f"{invite.inviter} --local-port <your reflexive "
                  "port>' and the reader runs punch-sync "
                  "--own-invite toward your announced address. "
                  "Anyone can introduce themselves this way — "
                  "check the reader key is one you meant to serve "
                  "before punching.")
        return 0

    if args.command == "punch-serve":
        # A reader invite is the mirror of punch-sync --invite:
        # the reader issued it naming their own reflexive
        # address, so the peer address and token come from the
        # signed file and nobody hand-copies the reader's
        # address. Conflicts and a malformed --expect-inviter
        # are usage errors refused before the file is read,
        # mirroring punch-sync; a mismatch is refused after the
        # signature verifies but before any socket or datagram,
        # naming expected versus the full actual key. With
        # --invite (this shelf's own file, token only) or a
        # hand-typed peer there is no inviter to expect, so
        # --expect-inviter is refused there.
        expected = None
        if args.reader_invite is not None and (
                args.peer is not None or args.token is not None
                or args.invite is not None):
            print("Invalid punch-serve option: --reader-invite "
                  "already names the reader peer and carries "
                  "the token; give neither a peer argument, "
                  "--token, nor --invite with it, so nothing "
                  "silently overrides the signed invite",
                  file=sys.stderr)
            return 2
        if args.expect_inviter is not None:
            if args.reader_invite is None:
                print("Invalid punch-serve option: "
                      "--expect-inviter needs --reader-invite "
                      "<file>: without a reader invite there is "
                      "no inviter to expect, and a peer address "
                      "typed by hand (or this shelf's own "
                      "--invite) carries no reader key to "
                      "compare", file=sys.stderr)
                return 2
            try:
                expected = _checked_expect_inviter(
                    args.expect_inviter)
            except ValueError as error:
                print(f"Invalid punch-serve option: {error}",
                      file=sys.stderr)
                return 2
        serve_peer = args.peer
        serve_token = args.token
        if args.reader_invite is not None:
            invite = _read_punch_invite(args.reader_invite)
            if invite is None:
                return 1
            if expected is not None \
                    and not invite.inviter.startswith(expected):
                _print_inviter_mismatch(
                    expected, invite, args.reader_invite,
                    "Refusing to punch-serve — anyone can sign "
                    "an invite with their own key, so this is "
                    "not the reader you expected. No datagram "
                    "was sent, no socket was opened, the reader "
                    "address was not contacted or resolved, and "
                    "the token was not printed. Do not serve "
                    "toward this invite unless that full key is "
                    "the reader you meant.")
                return 1
            serve_peer = invite.address
            serve_token = invite.token
            print(f"Using reader punch invite from "
                  f"{pseudonym_for(invite.inviter)} "
                  f"({invite.inviter}) for {invite.address}, "
                  f"valid until {_invite_expiry_text(invite)}; "
                  "the peer address and token come from the "
                  "file and the token is not printed. Reading "
                  "the invite dialed nothing; this serve "
                  "window is the explicit action.")
            if expected is not None:
                print(f"  expected inviter: matches {expected}")
            if invite.note:
                print(f"  note: {_printable(invite.note)}")
        elif args.peer is None:
            print("punch-serve needs the peer's reflexive "
                  "host:port: an invite names your own address "
                  "and carries the token, but it cannot know "
                  "the reader's address — ask them for the "
                  "address reflexive-address reported, or have "
                  "the reader issue their own invite naming "
                  "their address and run punch-serve "
                  "--reader-invite <file>",
                  file=sys.stderr)
            return 1
        if args.invite is not None:
            if args.token is not None:
                print("punch-serve takes the token from --invite "
                      "or from --token, not both; refusing to "
                      "guess which one the peer holds",
                      file=sys.stderr)
                return 1
            invite = _read_punch_invite(args.invite)
            if invite is None:
                return 1
            serve_token = invite.token
            print(f"Using punch invite signed by "
                  f"{pseudonym_for(invite.inviter)} "
                  f"({invite.inviter}), valid until "
                  f"{_invite_expiry_text(invite)}; the token "
                  "comes from the file and is not printed.")
            if invite.note:
                print(f"  note: {_printable(invite.note)}")
        def _serve_ready(local_port, peer_address, warnings):
            print(f"Serving {node.name} over punched UDP from local "
                  f"port {local_port} to peer {peer_address} for up "
                  f"to {args.seconds:g}s: the other operator must "
                  "run punch-sync toward your reflexive address at "
                  "roughly the same time. Only that peer is served, "
                  "only the read-only shelf paths, and only after "
                  "it proves it can receive at its address. "
                  "Ctrl+C to stop.", flush=True)
            for warning in warnings:
                print(f"  warning: {warning}")
        try:
            stats = run_punch_serve(
                node, serve_peer, local_port=args.local_port,
                seconds=args.seconds, token=serve_token,
                on_ready=_serve_ready)
        except KeyboardInterrupt:
            print("Punch-serve stopped.")
            return 0
        except (PunchError, PunchTransportError) as error:
            print(f"Punch-serve not run: {error}", file=sys.stderr)
            return 1
        print(f"Punch-serve window ended: sent {stats.probes_sent} "
              f"probe(s), received {stats.probes_received} from the "
              f"peer, answered {stats.requests_served} request(s) "
              f"({stats.responses_completed} completed, "
              f"{stats.fragments_sent} fragment(s), "
              f"{stats.fragments_retransmitted} retransmitted), "
              f"refused {stats.refused_path} non-shelf path(s), "
              f"rate-limited {stats.rate_limited}, ignored "
              f"{stats.ignored_wrong_source} wrong-source, "
              f"{stats.ignored_token_mismatch} token-mismatch, and "
              f"{stats.ignored_malformed} malformed datagram(s). "
              "Nothing keeps the NAT mapping alive past the "
              "window; run punch-serve again for another sync, or "
              "serve through a relay for an address peers can "
              "dial any time.")
        return 0

    if args.command == "punch-sync":
        sync_peer = args.peer
        sync_token = args.token
        # The inviter expectation is enforced here, at dial
        # time, not only in the separate punch-invite-check
        # step a reader can forget: a bearer invite must not
        # dial an operator nobody vouched for. A malformed
        # expectation (or one with no invite to check) is a
        # usage error refused before the file is even read,
        # mirroring punch-invite-check; a mismatch is refused
        # after the signature verifies but before any
        # datagram, naming expected versus the full actual
        # key. punch-serve --reader-invite carries the same
        # flag for the mirror case (the reader's invite names
        # the peer this shelf punches toward); with this
        # shelf's own --invite or a hand-typed peer there is
        # no reader inviter, so the flag is refused there
        # (see docs/SPEC.md).
        # --own-invite is the reader's half of that mirror:
        # the reader issued the invite naming the reader's
        # reflexive address, the serving side consumed it
        # with punch-serve --reader-invite, and the reader
        # now presents the token from the same file while
        # still naming the serving peer by hand — the file
        # cannot know the server's address. Conflicts and a
        # missing peer are usage errors refused before the
        # file is read, mirroring punch-serve
        # --reader-invite; --expect-inviter has no inviter
        # to expect here, because the invite is the
        # reader's own.
        if args.own_invite is not None and (
                args.invite is not None or args.token is not None
                or args.expect_inviter is not None):
            print("Invalid punch-sync option: --own-invite "
                  "already carries the token from the invite "
                  "you issued; give neither --invite, --token, "
                  "nor --expect-inviter with it, so nothing "
                  "silently overrides the signed invite — and "
                  "with your own invite there is no inviter "
                  "to expect", file=sys.stderr)
            return 2
        if args.own_invite is not None and args.peer is None:
            print("Invalid punch-sync option: --own-invite "
                  "needs the serving peer's reflexive "
                  "host:port as the peer argument: your own "
                  "invite names your address, not the serving "
                  "shelf's — run 'punch-sync --own-invite "
                  "<file> <shelf-reflexive-host:port>'",
                  file=sys.stderr)
            return 2
        expected = None
        if args.expect_inviter is not None:
            if args.invite is None:
                print("Invalid punch-sync option: "
                      "--expect-inviter needs --invite <file>: "
                      "without an invite there is no inviter "
                      "to expect, and a peer address typed by "
                      "hand carries no signed key to compare",
                      file=sys.stderr)
                return 2
            try:
                expected = _checked_expect_inviter(
                    args.expect_inviter)
            except ValueError as error:
                print(f"Invalid punch-sync option: {error}",
                      file=sys.stderr)
                return 2
        if args.own_invite is not None:
            invite = _read_punch_invite(args.own_invite)
            if invite is None:
                return 1
            sync_token = invite.token
            print(f"Using your own punch invite signed by "
                  f"{pseudonym_for(invite.inviter)} "
                  f"({invite.inviter}) for {invite.address}, "
                  f"valid until {_invite_expiry_text(invite)}; "
                  "the token comes from the file and is not "
                  f"printed, and the serving peer {sync_peer} "
                  "is the address you named. Reading the "
                  "invite dialed nothing; this sync is the "
                  "explicit action.")
            if invite.note:
                print(f"  note: {_printable(invite.note)}")
        elif args.invite is not None:
            if args.peer is not None or args.token is not None:
                print("punch-sync --invite already names the "
                      "serving peer and carries the token; give "
                      "neither a peer argument nor --token with "
                      "it, so nothing silently overrides the "
                      "signed invite", file=sys.stderr)
                return 1
            invite = _read_punch_invite(args.invite)
            if invite is None:
                return 1
            if expected is not None \
                    and not invite.inviter.startswith(expected):
                _print_inviter_mismatch(
                    expected, invite, args.invite,
                    "Refusing to punch-sync — anyone can sign "
                    "an invite with their own key, so this is "
                    "not the operator you expected. No "
                    "datagram was sent, the serving address "
                    "was not contacted or resolved, and the "
                    "token was not printed. Do not sync with "
                    "this invite unless that full key is the "
                    "operator you meant.")
                return 1
            sync_peer = invite.address
            sync_token = invite.token
            print(f"Using punch invite from "
                  f"{pseudonym_for(invite.inviter)} "
                  f"({invite.inviter}) for {invite.address}, "
                  f"valid until {_invite_expiry_text(invite)}; "
                  "the token comes from the file and is not "
                  "printed. Reading the invite dialed nothing; "
                  "this sync is the explicit action.")
            if expected is not None:
                print(f"  expected inviter: matches {expected}")
            if invite.note:
                print(f"  note: {_printable(invite.note)}")
        elif sync_peer is None:
            print("punch-sync needs the peer's reflexive "
                  "host:port, or --invite <file> from the "
                  "serving operator, or --own-invite <file> "
                  "with the serving peer's host:port",
                  file=sys.stderr)
            return 1
        def _sync_ready(local_port, peer_address, warnings):
            print(f"Punching from local UDP port {local_port} "
                  f"toward {peer_address} and syncing over UDP "
                  f"for up to {args.seconds:g}s: the other "
                  "operator must run punch-serve toward your "
                  "reflexive address at roughly the same time. "
                  "Catalog and chunks are verified exactly as an "
                  "HTTP sync verifies them; the path itself is "
                  "not anonymity and the token is not encryption.",
                  flush=True)
            for warning in warnings:
                print(f"  warning: {warning}")
        try:
            report = run_punch_sync(
                node, sync_peer, local_port=args.local_port,
                seconds=args.seconds, token=sync_token,
                on_ready=_sync_ready)
        except KeyboardInterrupt:
            print("Punch-sync stopped; works it could not complete "
                  "stay pending and resume on a later sync.")
            return 1
        except (PunchError, PunchTransportError, IntegrityError,
                OSError) as error:
            print(f"Punch-sync did not complete: {error}",
                  file=sys.stderr)
            return 1
        print(f"Sync from punched peer {sync_peer}: {report}")
        _print_deferred_hint(report)
        return 0

    if args.command in ("map-port", "unmap-port"):
        if args.timeout <= 0:
            print("--timeout must be positive", file=sys.stderr)
            return 1
        if args.protocol in ("nat-pmp", "pcp") \
                and args.description_url:
            print("--description-url is UPnP only; NAT-PMP and "
                  "PCP take --gateway", file=sys.stderr)
            return 1
        if args.protocol == "upnp" and args.gateway:
            print("--gateway is NAT-PMP only or PCP only; UPnP "
                  "discovery takes --description-url",
                  file=sys.stderr)
            return 1
        if args.protocol != "pcp" and args.nonce:
            print("--nonce is PCP only; UPnP and NAT-PMP "
                  "mappings have no nonce", file=sys.stderr)
            return 1
        try:
            if args.command == "unmap-port" \
                    and args.protocol == "nat-pmp":
                gateway_host, removed = unmap_port_natpmp(
                    internal_port=args.port,
                    gateway=args.gateway or None,
                    timeout=args.timeout)
                print(f"Removed the NAT-PMP TCP mapping for "
                      f"internal port {args.port} (external port "
                      f"{removed}) on gateway {gateway_host}. "
                      "Peers can no longer reach this shelf "
                      "through it.")
                return 0
            if args.command == "unmap-port" \
                    and args.protocol == "pcp":
                gateway_host, removed = unmap_port_pcp(
                    internal_port=args.port,
                    gateway=args.gateway or None,
                    timeout=args.timeout,
                    nonce=args.nonce or None,
                    state_path=data_dir / "pcp-mapping.json")
                print(f"Removed the PCP TCP mapping for "
                      f"internal port {args.port} (external port "
                      f"{removed}) on gateway {gateway_host}. "
                      "Peers can no longer reach this shelf "
                      "through it.")
                return 0
            gateway = (
                gateway_from_description(args.description_url,
                                         timeout=args.timeout)
                if args.description_url else None)
            if args.command == "unmap-port":
                gateway = unmap_port(args.external_port, gateway=gateway,
                                     timeout=args.timeout)
                print(f"Removed the TCP mapping for external port "
                      f"{args.external_port} on gateway {gateway.host}. "
                      "Peers can no longer reach this shelf through it.")
                return 0
            if args.protocol == "pcp":
                mapping = map_port_pcp(
                    internal_port=args.port,
                    external_port=args.external_port,
                    lease_seconds=args.lease_minutes * 60,
                    gateway=args.gateway or None,
                    timeout=args.timeout,
                    nonce=args.nonce or None,
                    state_path=data_dir / "pcp-mapping.json")
            elif args.protocol == "nat-pmp":
                mapping = map_port_natpmp(
                    internal_port=args.port,
                    external_port=args.external_port,
                    lease_seconds=args.lease_minutes * 60,
                    gateway=args.gateway or None,
                    timeout=args.timeout)
            else:
                mapping = map_port(
                    internal_port=args.port,
                    external_port=args.external_port,
                    lease_seconds=args.lease_minutes * 60,
                    gateway=gateway, timeout=args.timeout)
        except PortMapError as error:
            print(f"Port mapping refused: {error}", file=sys.stderr)
            return 1
        print(f"Mapped {mapping.announce_address} -> "
              f"{mapping.internal_host}:{mapping.internal_port} "
              f"on gateway {mapping.gateway_host} "
              f"({mapping.protocol}), for "
              f"{mapping.lease_seconds // 60} minute(s).")
        if mapping.mapping_nonce:
            print(f"PCP mapping nonce: {mapping.mapping_nonce} "
                  "(recorded in the data directory; keep it to "
                  "delete the mapping with unmap-port --protocol "
                  "pcp --nonce if that record is lost).")
        for note in mapping.notes:
            print(f"Note: {note}.")
        for warning in mapping.warnings:
            print(f"Warning: {warning}. The mapping exists, but "
                  "announcing this address will not make internet "
                  "peers reach the shelf.")
        print("Serve with --host 0.0.0.0 so the forwarded port "
              "reaches the shelf, then announce the address above:")
        print(f"  announce {mapping.announce_address}")
        renew = "map-port" + (
            f" --protocol {mapping.protocol}"
            if mapping.protocol != "upnp" else "")
        print(f"The mapping expires on its own; re-run {renew} to "
              "renew, unmap-port to remove it now. While it lasts, "
              "anyone on the internet can reach the shelf's sync "
              "port — that is what being a reachable shelf means. "
              "Verify from another network with check-address.")
        return 0

    if args.command == "read":
        if args.open_browser:
            # Delayed so the server is listening when the browser asks;
            # opening is a convenience only — a machine with no browser
            # still gets the printed address from serve_reader.
            threading.Timer(
                0.5, webbrowser.open,
                args=(_reader_url(args.host, args.port),),
            ).start()
        try:
            serve_reader(node, host=args.host, port=args.port,
                         data_dir=args.data)
        except (OSError, OverflowError) as error:
            return _startup_bind_error(
                "the reader", "the reader may already be running",
                args.host, args.port, "http", error)
        return 0

    if args.command == "serve":
        if args.via_relay:
            if args.tls_cert or args.tls_key or args.tls_auto \
                    or args.tls_name:
                print("--via-relay binds no port, so TLS options do "
                      "not apply; the relay's own address decides "
                      "whether the path to it is encrypted",
                      file=sys.stderr)
                return 1
            token = args.relay_token or os.environ.get(
                "CYPHERLIBRARY_RELAY_TOKEN", "")
            if not token:
                print("--via-relay needs the relay operator's "
                      "registration token (--relay-token or "
                      "CYPHERLIBRARY_RELAY_TOKEN)", file=sys.stderr)
                return 1
            try:
                client = RelayClient(
                    node, args.via_relay, token, data_dir,
                    rate_limiter=False if args.no_rate_limit else None)
                client.run()
            except RelayError as error:
                print(f"Refused to serve via relay: {error}",
                      file=sys.stderr)
                return 1
            return 0
        if args.no_rate_limit and args.rate_limit_loopback:
            print("--no-rate-limit and --rate-limit-loopback conflict",
                  file=sys.stderr)
            return 1
        if bool(args.tls_cert) != bool(args.tls_key):
            print("--tls-cert and --tls-key must be given together",
                  file=sys.stderr)
            return 1
        if args.tls_auto and (args.tls_cert or args.tls_key):
            print("--tls-auto cannot be combined with "
                  "--tls-cert/--tls-key", file=sys.stderr)
            return 1
        if args.tls_name and not args.tls_auto:
            print("--tls-name only applies with --tls-auto",
                  file=sys.stderr)
            return 1
        tls_cert, tls_key = args.tls_cert, args.tls_key
        if args.tls_auto:
            try:
                cert_path, key_path, generated = ensure_self_signed(
                    data_dir, args.tls_name)
                fingerprint = certificate_fingerprint(cert_path)
            except TlsConfigError as error:
                print(f"Refused to serve: {error}", file=sys.stderr)
                return 1
            tls_cert, tls_key = str(cert_path), str(key_path)
            print(
                f"{'Generated' if generated else 'Reusing'} this "
                f"shelf's self-signed TLS certificate: {cert_path}\n"
                f"SHA-256 fingerprint: {fingerprint}\n"
                "Share the certificate file with peers through a "
                "channel you already trust; they sync to the "
                "https:// address with sync --tls-ca <that file>, "
                "trusting only this shelf. The private key stays "
                "in the data directory and is never shared.",
                flush=True)
        if args.host in ("127.0.0.1", "localhost", "::1"):
            print("Note: bound to loopback, so only this machine can "
                  "sync from this shelf. For peers elsewhere, serve "
                  "with --host 0.0.0.0 and forward the port "
                  "(map-port asks the router via UPnP), then verify "
                  "with check-address from another network.",
                  flush=True)
        elif not tls_cert:
            print("Warning: serving plain HTTP beyond loopback — the "
                  "catalog and every chunk are readable to anyone on "
                  "the path, and peers' interest is visible. Serve "
                  "with --tls-auto (self-signed, peers pin the "
                  "certificate file) or --tls-cert/--tls-key for "
                  "HTTPS, or behind an anonymity network's "
                  "forwarding, if that matters.",
                  flush=True)
        try:
            node.serve(
                host=args.host, port=args.port,
                rate_limiter=(
                    False if args.no_rate_limit
                    else RateLimiter(
                        exempt_loopback=not args.rate_limit_loopback)
                ),
                tls_cert=tls_cert, tls_key=tls_key,
            )
        except TlsConfigError as error:
            print(f"Refused to serve: {error}", file=sys.stderr)
            return 1
        except (OSError, OverflowError) as error:
            return _startup_bind_error(
                "the shelf", "a shelf may already be serving",
                args.host, args.port,
                "https" if tls_cert else "http", error)
        return 0

    return 2


def main(argv: list[str] | None = None) -> int:
    """The command line, with Ctrl-C as a sentence, not a traceback.

    Interrupting a long command (a drill, a seed, a sync) used to
    spill a raw KeyboardInterrupt traceback with zipimport frames —
    true, and useless to the person who pressed the keys on
    purpose. The data on disk is whatever the interrupted command
    had already finished writing; commands that can resume say so
    in their own output when they are run again.
    """
    try:
        return _main_impl(argv)
    except KeyboardInterrupt:
        print("\nInterrompido por você (Ctrl-C). Nada foi apagado: "
              "a prateleira guarda o que já estava pronto, e rodar "
              "o comando de novo continua de onde faz sentido.",
              file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
