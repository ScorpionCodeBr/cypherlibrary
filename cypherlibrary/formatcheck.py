"""The name of a file is a claim; check the bytes before signing it.

A photo renamed ``book.epub`` used to walk straight onto the shelf
whenever the person typed a title: the metadata extraction failed,
the failure was swallowed, and the work was signed, pinned, and
replicable — a book that would never open, on this shelf and on
every shelf it replicated to. The fetch-list path already refused
bytes that did not match their stated format; this module is that
same gate, shared by every door a person adds a file through (the
reader's Add a book, the CLI ``add``, and bulk ``add-many``), so the
refusal happens while the person is still looking at the form and
can pick the right file.

Only a false claim is refused outright. The catalog is for
documents in general, so a ``.docx`` still enters exactly as
before; what may not enter is a file whose name promises one of
the four readable formats while its bytes are something else.

A file that is not a known book or document format at all -- a
program, an archive, a photo, a name with no extension -- is a
third case, and it used to be the silent one: an ``.exe`` or a
``.zip`` walked in as a "book", signed and ready to replicate,
with no word said. It is still not refused (an owner may mean it),
but the reader now asks for a separate, explicit confirmation
first, and the card and record label the real format honestly.
:func:`non_book_kind` is the one judgement behind that question,
the CLI warning, and the label, so the three can never disagree
about what counts as a book.

The gates are the reader's own, never a second opinion:

- EPUB passes the structural check the reading showing starts
  from — the metadata extractor shares ``_package_path`` and
  ``_parse_xml`` with ``epub_text`` — so a book refused here is a
  book the reader could not have opened either. Only the package
  documents are read; validating a big book never renders it, and
  the metadata read on the way through is handed back so no caller
  extracts twice.
- PDF needs the ``%PDF-`` header in its first 1024 bytes, the
  exact check ``pdf_text`` makes. Metadata is best-effort on top:
  a PDF whose XMP packet is broken or hostile is still a PDF the
  reader can open, so it enters with empty prefill rather than
  being turned away for its metadata. An encrypted PDF has a
  valid header and is not this gate's business.
- TXT/MD must be text. Binary is detected by what binary is —
  a known file signature, NUL bytes, a density of control bytes
  no prose carries — never by failing UTF-8: a Portuguese text
  saved years ago in Windows-1252 ("coração" with single-byte
  accents) or a Notepad "Unicode" file (UTF-16 with a byte-order
  mark) is a legitimate book of an ordinary person, and
  :func:`decode_plain_text` shows and searches it correctly
  instead of as replacement characters.

Honest limits: this is a structural gate, not a promise the book
is good. An EPUB with a sound package document but an empty spine,
or a PDF with a header and nothing readable after it, still
enters and meets the reader's honest page; rendering every book
at the door would make adding a big classic cost what opening it
costs. A binary file with no signature, no NUL, and few controls
(base64, say) is text as far as any honest check can tell, and
UTF-16 without a byte-order mark reads as NUL-riddled binary and
is refused.
"""

from __future__ import annotations

import re

from .metadata import (
    ExtractedMetadata,
    MetadataError,
    extract_epub_metadata,
    extract_pdf_metadata,
)

CLAIMED_FORMATS = ("epub", "pdf", "txt", "md")

# Formats a person plausibly means by "a book or a document": the
# four the reader opens, the ebook and office formats the record
# display already spelled out, and the other book-shaped formats
# (scanned books, comics, typeset source). These enter with no
# extra friction. Anything else is not refused -- it asks first.
KNOWN_BOOK_FORMATS = frozenset({
    "epub", "pdf", "txt", "md", "mobi", "azw", "azw3", "fb2",
    "djvu", "cbz", "cbr", "chm", "html", "htm", "docx", "doc",
    "odt", "rtf", "tex",
})

# Names that say "program" or "archive" out loud, so the
# confirmation can say which it is instead of a vague warning.
_PROGRAM_FORMATS = frozenset({
    "exe", "dll", "msi", "com", "scr", "bat", "cmd", "ps1", "sh",
    "app", "deb", "rpm", "dmg", "pkg", "jar", "apk", "run",
    "elf", "so", "dylib",
})
_ARCHIVE_FORMATS = frozenset({
    "zip", "rar", "7z", "tar", "gz", "bz2", "xz", "zst", "iso",
    "img",
})

# A program by its insides, whatever its name claims: a Windows
# program (``MZ`` with the NUL bytes a real header carries, so
# prose that happens to start with those two letters is not one),
# an ELF program, or a Mach-O one. The four readable formats are
# held to their own gates before this is asked, so a program
# renamed ``.docx`` is the case this catches.
_MACH_O_MARKS = (b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
                 b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe",
                 b"\xca\xfe\xba\xbe")


def _looks_like_a_program(data: bytes) -> bool:
    if data.startswith(b"\x7fELF") or data.startswith(_MACH_O_MARKS):
        return True
    return data[:2] == b"MZ" and b"\x00" in data[:64]


def non_book_kind(claimed: str, data: bytes = b"") -> str:
    """Why a file is not a known book format, or ``""`` when it is.

    ``"program"`` (by name or by insides), ``"archive"``, or
    ``"other"`` -- a photo, an unknown suffix, no suffix at all.
    The judgement is by the name's claim plus the program
    signatures: it is a question asked before signing, not a
    security gate, and a determined rename to ``.docx`` of
    something that is not a program still enters as a document.
    What it ends is the accident: the wrong file picked in a
    hurry, signed in silence.
    """
    claim = claimed.strip().lower().lstrip(".")
    if _looks_like_a_program(data) or claim in _PROGRAM_FORMATS:
        return "program"
    if claim in KNOWN_BOOK_FORMATS:
        return ""
    if claim in _ARCHIVE_FORMATS:
        return "archive"
    return "other"


def declared_non_book_kind(claimed: str) -> str:
    """The non-book judgement for a format a catalog record states.

    The receiving side has no bytes yet -- that is the point of
    asking before downloading -- so this judges the declared
    format alone, which whoever catalogued the work wrote and
    which may be wrong. A question before fetching, never a
    security gate: a program catalogued as ``epub`` is not caught
    here, and LIV never runs what it downloads either way. No
    stated format at all is not judged: old records carry none,
    and refusing every one of them would strand real books for a
    blank field.
    """
    claim = (claimed or "").strip().lower().lstrip(".")
    return non_book_kind(claim) if claim else ""


class NonBookConfirmationNeeded(ValueError):
    """A file that may enter, but never in silence.

    Carries the ``kind`` from :func:`non_book_kind` and the claimed
    format, so the surface that asked can put the confirmation in
    its own words. Raised only after every other check passed --
    a blank license or a false EPUB claim is still its own error,
    and an exact duplicate signs nothing new, so it needs no
    confirmation.
    """

    def __init__(self, kind: str, claimed: str):
        super().__init__(
            "that file is not a known book or document format")
        self.kind = kind
        self.claimed = claimed


class ClaimedFormatError(ValueError):
    """The bytes do not match the readable format the name claims.

    ``claim`` is the claimed format (``epub``/``pdf``/``txt``/
    ``md``), so a surface that speaks another language can say the
    refusal in its own words; the message itself is the English
    operator wording.
    """

    def __init__(self, claim: str, message: str):
        super().__init__(message)
        self.claim = claim


# Signatures of common binary files a person might pick by mistake
# or rename. Each is specific enough that prose does not start with
# it; two-letter marks a text could honestly begin with ("MZ",
# "ID3") are left to the NUL and control checks, which catch the
# real files anyway.
_BINARY_SIGNATURES = (
    (b"\xff\xd8\xff", "a JPEG image"),
    (b"\x89PNG\r\n\x1a\n", "a PNG image"),
    (b"GIF87a", "a GIF image"),
    (b"GIF89a", "a GIF image"),
    (b"PK\x03\x04", "a ZIP archive (or a document built on one)"),
    (b"PK\x05\x06", "a ZIP archive (or a document built on one)"),
    (b"PK\x07\x08", "a ZIP archive (or a document built on one)"),
    (b"%PDF-", "a PDF"),
    (b"\x1f\x8b", "a gzip archive"),
    (b"Rar!\x1a\x07", "a RAR archive"),
    (b"7z\xbc\xaf\x27\x1c", "a 7z archive"),
    (b"\x7fELF", "a program"),
    (b"RIFF", "a RIFF media file"),
    (b"OggS", "an Ogg media file"),
    (b"fLaC", "a FLAC audio file"),
)

# Controls prose may honestly carry: tab, line feed, vertical tab,
# form feed, carriage return, the backspace of old overstrike
# manuals, and the escape of a saved terminal log. Everything else
# in C0, plus DEL, counts against the file.
_TEXT_CONTROLS = frozenset(b"\t\n\v\f\r\x08\x1b")
_BINARY_CONTROL_BYTES = bytes(
    value for value in range(256)
    if (value < 0x20 or value == 0x7F) and value not in _TEXT_CONTROLS
    and value != 0)
_NOT_BINARY_CONTROL = bytes(
    value for value in range(256)
    if value not in _BINARY_CONTROL_BYTES)
_BINARY_CONTROL_CHARS = re.compile(
    "[" + "".join(chr(value) for value in _BINARY_CONTROL_BYTES)
    + "\x00]")

# A stray bell in a long text is a typo of history, not a binary;
# a density of controls is. Real binary runs near a tenth controls,
# so one percent, past a handful, separates them with room.
_MAX_STRAY_CONTROLS = 8


def _bom_encoding(data: bytes) -> str:
    """The encoding a byte-order mark declares, or ``""``.

    UTF-32 marks are tested before UTF-16: the little-endian
    UTF-32 mark begins with the whole UTF-16 one.
    """
    if data.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        return "utf-32"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    return ""


def _controls_are_binary(count: int, total: int) -> bool:
    return count > _MAX_STRAY_CONTROLS and count * 100 > total


def plain_text_problem(data: bytes) -> str:
    """Why these bytes are not plain text, or ``""`` when they are.

    Never judges the encoding: UTF-8, a legacy single-byte text,
    and BOM-marked UTF-16/32 are all text here. The byte scan runs
    in C (``translate``), so checking a big text at the door costs
    a pass over its bytes, not a decode of them.
    """
    if not data:
        return ""
    encoding = _bom_encoding(data)
    if encoding in ("utf-16", "utf-32"):
        try:
            text = data.decode(encoding)
        except (UnicodeDecodeError, ValueError):
            return (f"it carries a {encoding.upper()} byte-order "
                    "mark but does not decode as one")
        controls = len(_BINARY_CONTROL_CHARS.findall(text))
        if "\x00" in text or _controls_are_binary(controls, len(text)):
            return "it is full of control characters, not prose"
        return ""
    for signature, what in _BINARY_SIGNATURES:
        if data.startswith(signature):
            return f"inside, it is {what}"
    if data[4:8] == b"ftyp":
        return "inside, it is an MP4-family media file"
    if b"\x00" in data:
        return "it carries NUL bytes, which no plain text does"
    controls = len(data.translate(None, delete=_NOT_BINARY_CONTROL))
    if _controls_are_binary(controls, len(data)):
        return "it is full of control bytes, not prose"
    return ""


def decode_plain_text(data: bytes) -> str:
    """A TXT/MD work's words, in the encoding it was really saved in.

    A byte-order mark is believed first, then UTF-8; text that is
    not UTF-8 is a legacy single-byte file and reads as
    Windows-1252, which is what the Windows editors that saved
    those Portuguese texts meant (smart quotes and the euro sign
    included; the handful of undefined bytes become replacement
    characters). Bytes that are not text at all — a binary some
    shelf signed before this gate existed, or one a peer claims is
    TXT — keep the old UTF-8-with-replacements showing rather than
    being dressed up as legacy prose.
    """
    encoding = _bom_encoding(data)
    if encoding:
        return data.decode(encoding, errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    if plain_text_problem(data):
        return data.decode("utf-8", errors="replace")
    return data.decode("cp1252", errors="replace")


def check_claimed_format(
        claimed: str, data: bytes) -> ExtractedMetadata | None:
    """Hold bytes to the readable format their name claims.

    ``claimed`` is a suffix or format in any of the shapes the
    doors carry (``".epub"``, ``"EPUB"``). Raises
    :class:`ClaimedFormatError` when one of the four readable
    formats is claimed falsely; any other name claims nothing and
    passes untouched. Returns the metadata read on the way through
    for EPUB/PDF (``None`` for a PDF whose metadata would not
    read, and for everything else), so the caller prefills from
    the same extraction that validated.
    """
    claim = claimed.strip().lower().lstrip(".")
    if claim == "epub":
        try:
            return extract_epub_metadata(data)
        except MetadataError as error:
            raise ClaimedFormatError(
                claim,
                "the file is named .epub, but it is not an EPUB "
                f"LIV can open ({error}); nothing was added. Check "
                "that you picked the right file, or add it under "
                "its real name") from error
    if claim == "pdf":
        if b"%PDF-" not in data[:1024]:
            raise ClaimedFormatError(
                claim,
                "the file is named .pdf, but it carries no %PDF- "
                "header, so it is not a PDF LIV can open; nothing "
                "was added. Check that you picked the right file, "
                "or add it under its real name")
        try:
            return extract_pdf_metadata(data)
        except MetadataError:
            # A real header with broken or hostile metadata: the
            # reader opens the pages, so the book enters with no
            # prefill instead of being refused for its XMP.
            return None
    if claim in ("txt", "md"):
        problem = plain_text_problem(data)
        if problem:
            raise ClaimedFormatError(
                claim,
                f"the file is named .{claim}, but it is not plain "
                f"text: {problem}; nothing was added. Check that "
                "you picked the right file, or add it under its "
                "real name")
    return None
