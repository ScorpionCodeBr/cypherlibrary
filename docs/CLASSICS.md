# Public-domain classics: curation and the standing rule

The starter shelf is a real library shelf, not a demo: the
Portuguese-language public-domain classics are **bundled inside
the software** (45 EPUB works, about 12.2 MB of books), so a fresh
install reads Machado de Assis, José de Alencar, Eça de Queirós,
Lima Barreto, Coelho Neto, Aluísio Azevedo, Raul Pompeia and
Júlia Lopes de Almeida, Camilo Castelo Branco and Bernardo Guimarães, the Visconde de Taunay, Gonçalves Dias, Tomás António Gonzaga, Antero de Quental, Júlio Dinis and Joaquim Nabuco offline, with no network and no terminal.
The full curated list is 53 classics / 58 works
(`cypherlibrary/classics.py`, `classics-fetch-list.json`,
site `classics.json`); the 16 MB scan of *Os Sertões* and the
non-Portuguese classics are not bundled for size and arrive
through the site or the collection channel
(`docs/COLLECTION_CHANNEL.md`).

## Standing rule (project lead, 2026-12-17)

> Whenever you see an interesting public-domain book, upload it.

This rule binds every future self-improvement cycle without
waiting to be asked again: when an interesting work in full
public domain is found — author dead more than 70 years
(Brazilian life-plus-70), edition and translation also free, no
modern protected translation — it goes up to the site collection
and the starter shelf, organised on the right shelf, with
provenance, license and pinned sha256/size recorded as in
`classics_fetch_list`. Quantity with quality: each addition
declares how many works entered, the total size, and what stayed
out and why.

## How a classic enters

1. Verify the source copy: a public, checkable source (the
   current list uses source eBook copies whose catalog states
   public domain in the USA, plus one Wikimedia scan stated
   public domain in Brazil and the USA), original language or a
   named public-domain translation, author death year recorded.
2. Fetch the exact bytes, shelve them under `site/books/`,
   generate the reading page under `site/read/`, and pin
   sha256/size in `cypherlibrary/classics.py`
   (`CLASSICS` + `CLASSIC_SOURCES`).
3. Regenerate `classics-fetch-list.json` and `site/classics.json`
   from the same declarations; add the site card.
4. If it is a Portuguese EPUB, regenerate the bundled module:
   `python3 scripts/build_bundled_classics.py` (refuses bytes
   that do not match the pin).
5. Re-sign the collection catalog:
   `python3 scripts/build_channel_catalog.py <key file>` — the
   curation private key lives outside the repository.
6. Tests: starter seed shelves the classic offline, hash
   verifies, idempotent re-seed.

## What stayed out in the 2026-12-17 expansion, and why

Added 14 classics / 15 works (Machado ×4, Alencar ×5 works,
Eça ×3, Coelho Neto ×2, Aluísio Azevedo ×1), all Portuguese
originals from verified source copies. Left out, honestly:

- **Monteiro Lobato** (died 1948, public domain in Brazil since
  2019): no Portuguese source copy with a verifiable free
  edition was found in the checked public catalog — only an
  English translation. Not uploaded until a checkable copy is
  verified; the standing rule keeps looking.
- **Álvares de Azevedo, Castro Alves, Olavo Bilac**: no verified
  source copy found in the checked catalog this round.
- **Lima Barreto beyond *Policarpo Quaresma***, **Euclides da
  Cunha beyond *Os Sertões***: same — only the already-shelved
  works had verified copies.
- ***Os Sertões* inside the installer**: 16 MB scan; site and
  channel only, declared wherever the bundle is described.
