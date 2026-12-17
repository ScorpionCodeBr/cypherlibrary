"""Publish the signed collection catalog (site/acervo.json).

This is the channel the installed software listens to: when a new
public-domain book is added to the collection, it is declared in
``cypherlibrary/classics.py``, shelved under ``site/books/``, and
this script re-signs the catalog so every installed LIV that
checks sees the new book and can download it hash-verified.

The curation private key never lives in the repository. Pass its
path (a file holding the 64-hex-char seed, mode 600) as the only
argument or via LIV_CURATION_KEY_FILE. The matching public key is
pinned in ``cypherlibrary/channel.py``; this script refuses to
sign with any other key.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_bundled_classics import slugify  # noqa: E402
from cypherlibrary.channel import (  # noqa: E402
    CURATION_PUBLIC_KEY_HEX, build_catalog)
from cypherlibrary.classics import CLASSIC_SOURCES  # noqa: E402
from cypherlibrary.identity import Identity  # noqa: E402


def main() -> int:
    key_path = (sys.argv[1] if len(sys.argv) > 1
                else os.environ.get("LIV_CURATION_KEY_FILE", ""))
    if not key_path:
        print("pass the curation key file path (outside the repo)",
              file=sys.stderr)
        return 2
    identity = Identity.from_private_hex(
        Path(key_path).read_text().strip())
    if identity.public_key_hex != CURATION_PUBLIC_KEY_HEX:
        print("refusing: this key is not the curation key pinned "
              "in cypherlibrary/channel.py", file=sys.stderr)
        return 1
    books = []
    for source in CLASSIC_SOURCES:
        slug = slugify(source.title)
        books.append({
            "title": source.title, "author": source.author,
            "year": source.year, "language": source.language,
            "format": source.format, "size": source.size,
            "sha256": source.sha256, "edition": source.edition,
            "license": source.license,
            # Provenance without naming the source site: the
            # edition line already states the source copy, and
            # the full provenance lives in classics.py.
            "provenance": (
                "Curated public-domain source copy; "
                + source.edition
                + ". Fetched from the stated address and "
                "checked by the operator before signing."),
            "file": f"books/{slug}.{source.format}",
        })
    catalog = build_catalog(books, identity, int(time.time()))
    out = ROOT / "site" / "acervo.json"
    out.write_text(json.dumps(catalog, ensure_ascii=False,
                              indent=2) + "\n", encoding="utf-8")
    print(f"{len(books)} books signed into {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
