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

Only a false or provably broken claim is refused outright. The
catalog is for documents in general, so a real ``.docx`` still
enters exactly as before; what may not enter is a file whose name
promises one of the four readable formats, or a DOCX, while its
bytes are something else -- or, for a PDF, a header with no whole
document after it. A ``%PDF-`` line followed by garbage and a
DOCX that is not even a ZIP used to be signed as successes
whenever a title was typed, which is exactly where the batch
report sent the person whose broken PDF stated no title.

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
- PDF needs the ``%PDF-`` header in its first 1024 bytes, then a
  whole document behind it, by ``pdf_text``'s own object scan and
  page-tree walk -- no page of text is extracted at the door. A
  scanned PDF (pages, no text) passes, an encrypted one passes
  on its objects and its encryption dictionary, and so does one
  the scan could not see whole; only the provably broken is
  refused (see ``pdf_structure_problem`` for the exact frontier
  and what still slips it). Metadata is best-effort on top: a PDF
  whose XMP packet is broken or hostile is still a PDF the
  reader can open, so it enters with empty prefill rather than
  being turned away for its metadata.
- DOCX must be the package its name claims: a ZIP whose central
  directory reads, carrying ``[Content_Types].xml`` and a main
  document part (``word/document.xml``, or the part its own
  relationships name), both of which begin to inflate as XML.
  A password-protected DOCX is not a ZIP at all -- it is an
  encrypted compound file -- and passes as what it is, while an
  old binary document renamed ``.docx`` does not.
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
a PDF truncated after its early pages, and a DOCX whose document
part breaks past its first bytes still enter and meet the
reader's honest page; rendering every book at the door would make
adding a big classic cost what opening it costs, and refusing
whatever this parser cannot see whole would turn away real
encrypted and oversized books. A binary file with no signature,
no NUL, and few controls (base64, say) is text as far as
any honest check can tell, and
UTF-16 without a byte-order mark reads as NUL-riddled binary and
is refused.
"""

from __future__ import annotations

import io
import re
import zipfile
import zlib
from urllib.parse import unquote
from xml.etree import ElementTree

from .metadata import (
    MAX_ZIP_MEMBERS,
    ExtractedMetadata,
    MetadataError,
    extract_epub_metadata,
    extract_pdf_metadata,
)

CLAIMED_FORMATS = ("epub", "pdf", "txt", "md", "docx")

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
# an ELF program, or a Mach-O one. The claimed formats are held
# to their own gates before this is asked, so a program renamed
# to a known format this module does not open (``.mobi``, say)
# is the case this catches.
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
    security gate.  A claimed format is judged first, so a
    rename to ``.docx`` of something that is not one is refused
    there, program or not; a known format nobody here opens is
    still taken at its name's word, program insides aside.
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
    """The bytes do not match the format the name claims.

    ``claim`` is the claimed format (``epub``/``pdf``/``txt``/
    ``md``/``docx``), so a surface that speaks another language
    can say the refusal in its own words; the message itself is
    the English operator wording.  ``broken`` tells a file that
    starts as what it claims and then is not whole -- a PDF header
    with no document after it -- from another kind of file under
    a changed name, because the useful next step differs: another
    copy of the same work, not the same bytes under a real name.
    ``blank`` tells plain text with no words in it -- spaces and
    line breaks only -- from binary under a text name, for the
    same reason: the way back is the file that has the words.
    """

    def __init__(self, claim: str, message: str,
                 broken: bool = False, blank: bool = False):
        super().__init__(message)
        self.claim = claim
        self.broken = broken
        self.blank = blank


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


def _mostly_utf8(text: str, unreadable: int) -> bool:
    """Whether a damaged decoding kept most of its accents whole.

    ``text`` is the UTF-8 decoding with replacements. A UTF-8 book
    with a damaged passage keeps nearly every accent, so its whole
    non-ASCII characters outweigh the replacement characters by
    far. A legacy single-byte text is the mirror image: an accent
    byte is followed by a letter or another accent, almost never
    by a continuation byte, so nearly every accent in it lands as
    a replacement. The majority separates the two without a
    language guess, and the count runs in C (an ASCII re-encode),
    so weighing a big damaged book costs a pass over it, not a
    scan character by character in Python. Honest edge: a UTF-8
    text whose damage outweighs its accents (one accented word, a
    ruined passage) still reads as legacy, and a legacy text built
    from accent pairs that happen to spell legal UTF-8 would read
    as UTF-8 -- no count can tell those from what they mimic.
    """
    whole = len(text) - len(text.encode("ascii", "ignore")) - unreadable
    return whole > unreadable


def decode_plain_text_report(data: bytes) -> tuple[str, int]:
    """A TXT/MD work's words, and how many places would not read.

    A byte-order mark is believed first, then UTF-8. Text that is
    not whole UTF-8 is weighed, never simply demoted: a few invalid
    bytes in a UTF-8 book used to re-read the whole book as legacy
    single-byte, turning every accent in it into mojibake in
    silence, so when most accents survived whole the book
    stays UTF-8 and only the damaged places become replacement
    characters, counted here so the reading can say so. The rest
    is a legacy single-byte file and reads as Windows-1252, which
    is what the Windows editors that saved those Portuguese texts
    meant (smart quotes and the euro sign included; the handful of
    undefined bytes become replacement characters). Bytes that are
    not text at all -- a binary some shelf signed before this gate
    existed, or one a peer claims is TXT -- keep the old
    UTF-8-with-replacements showing rather than being dressed up
    as legacy prose. The count is the replacement characters a
    damaged decoding shows; a whole text counts zero even when its
    author typed that character on purpose.
    """
    encoding = _bom_encoding(data)
    if encoding:
        try:
            return data.decode(encoding), 0
        except (UnicodeDecodeError, ValueError):
            text = data.decode(encoding, errors="replace")
            return text, text.count("\ufffd")
    try:
        return data.decode("utf-8"), 0
    except UnicodeDecodeError:
        pass
    text = data.decode("utf-8", errors="replace")
    unreadable = text.count("\ufffd")
    if plain_text_problem(data) or _mostly_utf8(text, unreadable):
        return text, unreadable
    return data.decode("cp1252", errors="replace"), 0


def decode_plain_text(data: bytes) -> str:
    """A TXT/MD work's words, in the encoding it was really saved in.

    :func:`decode_plain_text_report` without the damage count, for
    the callers that only need the words (search, the record page).
    """
    return decode_plain_text_report(data)[0]


def plain_text_is_blank(data: bytes) -> bool:
    """Whether plain text carries no words at all.

    Spaces, tabs, and line breaks only -- the empty export, the
    file saved before the words went in. Such a text used to be
    signed as a book and read as an empty page. Any visible ASCII
    settles it in C, so a big book is never decoded at the door to
    prove it has words; only text with none (a Cyrillic book, a
    BOM-marked file, unicode spaces) is decoded and asked for one
    non-space character. A control character is not a space, so a
    text of stray controls is the binary gate's case, not this
    one; ask :func:`plain_text_problem` first.
    """
    if _bom_encoding(data) in ("utf-16", "utf-32"):
        return not re.search(r"\S", decode_plain_text(data))
    data = data.strip()
    if not data:
        return True
    if re.search(rb"[!-~]", data):
        return False
    return not re.search(r"\S", decode_plain_text(data))


def pdf_problem(data: bytes) -> str:
    """Why these bytes are provably not a whole PDF, or ``""``.

    The judgement itself lives with the reader's own parser
    (``pdf_text.pdf_structure_problem``); it is asked for here so
    every door shares one frontier, and imported late so a door
    that never meets a PDF never loads the image codecs behind it.
    """
    from .pdf_text import pdf_structure_problem

    return pdf_structure_problem(data)


# A password-protected DOCX is an OLE compound file holding an
# encrypted package, never a ZIP; the stream names sit in its
# directory as UTF-16.  An old binary document is a compound file
# too, but it carries neither name, so the names -- not the
# signature alone -- are what excuses the protected document.
_COMPOUND_FILE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENCRYPTED_OFFICE_STREAMS = (
    "EncryptionInfo".encode("utf-16-le"),
    "EncryptedPackage".encode("utf-16-le"),
)
# Enough of a part to see it inflate and begin as XML, never the
# part whole: a book's document part runs to tens of megabytes,
# and a hostile one claims far more than it carries.
_DOCX_HEAD_BYTES = 64 * 1024
_DOCX_RELS_BYTES = 1024 * 1024


def _docx_main_part(archive: zipfile.ZipFile,
                    names: list[str]) -> str:
    """The main document part the package's own relationships name.

    Every producer in the wild writes ``word/document.xml``, but
    the format lets the relationships say otherwise, and a book
    should not be refused for taking the format at its word.
    DTDs are refused as everywhere else here, and the target may
    not escape the package.
    """
    if "_rels/.rels" not in names:
        return ""
    try:
        with archive.open("_rels/.rels") as handle:
            raw = handle.read(_DOCX_RELS_BYTES + 1)
    except (KeyError, zipfile.BadZipFile, zipfile.LargeZipFile,
            RuntimeError, OSError, EOFError, NotImplementedError,
            zlib.error):
        return ""
    upper = raw.upper()
    if (len(raw) > _DOCX_RELS_BYTES
            or raw.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00"))
            or b"<!DOCTYPE" in upper or b"<!ENTITY" in upper):
        return ""
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError:
        return ""
    for element in root.iter():
        if not element.get("Type", "").endswith("/officeDocument"):
            continue
        target = unquote(element.get("Target", "")).lstrip("/")
        if target in names and ".." not in target.split("/"):
            return target
    return ""


def docx_problem(data: bytes) -> str:
    """Why these bytes are not a DOCX package, or ``""`` when they are.

    The central directory must read, ``[Content_Types].xml`` and a
    main document part must be in it, and both must begin to
    inflate as XML -- so text with a changed name, a ZIP of
    something else, a spreadsheet package, and a download cut
    before its directory are all caught, while a
    password-protected document passes as what it is.  Only the
    head of each part is inflated, under a cap; a part that breaks
    further in still enters, as the module note says.
    """
    if data.startswith(_COMPOUND_FILE) and all(
            name in data for name in _ENCRYPTED_OFFICE_STREAMS):
        return ""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError,
            EOFError):
        return "it is not a ZIP package at all"
    with archive:
        names = archive.namelist()
        if len(names) > MAX_ZIP_MEMBERS:
            return f"its package has more than {MAX_ZIP_MEMBERS} members"
        if "[Content_Types].xml" not in names:
            return "its package carries no [Content_Types].xml"
        main = ("word/document.xml" if "word/document.xml" in names
                else _docx_main_part(archive, names))
        if not main:
            return "its package carries no main document part"
        for name in ("[Content_Types].xml", main):
            try:
                with archive.open(name) as handle:
                    head = handle.read(_DOCX_HEAD_BYTES)
            except (KeyError, zipfile.BadZipFile,
                    zipfile.LargeZipFile, RuntimeError, OSError,
                    EOFError, NotImplementedError,
                    zlib.error) as error:
                return f"{name} in it cannot be read ({error})"
            # XML in UTF-8, or in the UTF-16 a producer may
            # still write, byte-order mark first either way.
            if not (head.lstrip(b" \t\r\n").removeprefix(
                        b"\xef\xbb\xbf").lstrip(b" \t\r\n")
                    .startswith(b"<")
                    or head.startswith((b"\xff\xfe<\x00",
                                        b"\xfe\xff\x00<"))):
                return f"{name} in it does not begin as XML"
    return ""


def check_claimed_format(
        claimed: str, data: bytes) -> ExtractedMetadata | None:
    """Hold bytes to the format their name claims.

    ``claimed`` is a suffix or format in any of the shapes the
    doors carry (``".epub"``, ``"EPUB"``). Raises
    :class:`ClaimedFormatError` when one of the four readable
    formats or a DOCX is claimed falsely or is provably broken;
    any other name claims nothing and passes untouched. Returns
    the metadata read on the way through for EPUB/PDF (``None``
    for a PDF whose metadata would not read, and for everything
    else), so the caller prefills from the same extraction that
    validated.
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
        problem = pdf_problem(data)
        if problem:
            raise ClaimedFormatError(
                claim,
                "the file starts as a PDF, but it is broken or "
                f"incomplete: {problem}; nothing was added. "
                "Check that it opens where you got it, and bring "
                "another copy of the same work", broken=True)
        try:
            return extract_pdf_metadata(data)
        except MetadataError:
            # A real header with broken or hostile metadata: the
            # reader opens the pages, so the book enters with no
            # prefill instead of being refused for its XMP.
            return None
    if claim in ("txt", "md"):
        problem = plain_text_problem(data)
        if not problem and plain_text_is_blank(data):
            raise ClaimedFormatError(
                claim,
                f"the file is named .{claim}, but it carries no "
                "words -- only spaces and line breaks; nothing "
                "was added. Bring the copy that has the text in "
                "it", blank=True)
        if problem:
            raise ClaimedFormatError(
                claim,
                f"the file is named .{claim}, but it is not plain "
                f"text: {problem}; nothing was added. Check that "
                "you picked the right file, or add it under its "
                "real name")
    if claim == "docx":
        problem = docx_problem(data)
        if problem:
            raise ClaimedFormatError(
                claim,
                "the file is named .docx, but it is not a DOCX "
                f"document LIV can check: {problem}; nothing was "
                "added. It may be broken or incomplete, or "
                "another kind of file with its name changed -- "
                "check that it opens where you got it, and bring "
                "another copy, or add it under its real name")
    return None
