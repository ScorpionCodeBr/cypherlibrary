# The collection channel: "put this book in the software"

The project lead's channel to the installed software, without an
account and without a central server of ours:

1. **Publishing.** A new public-domain book is declared in
   `cypherlibrary/classics.py` (provenance, license, pinned
   sha256/size), shelved under `site/books/`, and
   `scripts/build_channel_catalog.py` re-signs the catalog
   `site/acervo.json` — one static signed file beside the books.
   Any mirror carrying the same signed file and books serves the
   channel equally well.
2. **Checking.** In the installed LIV, **Livros novos →
   Verificar livros novos** fetches that one file, verifies its
   Ed25519 signature against the curation public key pinned in
   `cypherlibrary/channel.py` *before* trusting anything in it,
   and lists what is new for that shelf. A tampered, unsigned, or
   foreign-signed catalog is refused whole; nothing downloads.
3. **Downloading.** One explicit confirmation per book by
   default; the bytes must match the signed sha256/size exactly
   or the book is refused and nothing is signed onto the shelf.
   The reader may opt in to automatic download of catalog
   classics while the opt-in network is on (off by default).
4. **Periodic check.** Only while the opt-in network is on: once
   per sync round, declared on the channel page. Network off and
   no click means zero calls. Whoever never checks receives
   nothing.

## Key custody (decision recorded 2026-12-17)

The curation keypair was generated for this channel; the public
half is pinned in the software, the private half lives **outside
every repository** (mode 600) with the project lead's workspace,
never in git, never in a report. Rotating the key means shipping
a new pin in a new version, stated plainly. The signature proves
the catalog came from the curation key; it does not prove a book
is good, and the hash proves exact bytes, not quality.

Honest note: the test showcase (Machado de Assis on the home
screen) is curated content shipped with the software and is not
yet signed by the project lead's own key; that signature is the
next step of the security plan under discussion.
