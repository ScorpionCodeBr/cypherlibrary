# Interactive article library — design record

Decided 2026-12-17 at the project lead's request: people write
opinion, legal, and academic articles; under each article there is
a comment box the author reads; visible tabs separate the kinds.

## Kinds

A work's signed catalog record may declare a `kind`: `opinion`,
`legal`, or `academic`. Empty kind is an ordinary work (a book).
The kind is signed metadata, like the title: the signer claims it,
readers filter by it, no central authority assigns it. Records
signed before kinds existed omit the field from their signed
payload, so they still verify and keep their record IDs. Unknown
kinds are refused at ingest even with a valid signature.

Tabs in the reader, in this order, each listing only its kind with
a distinct-work count from this shelf's catalog: **Books**,
**Opinion articles**, **Legal articles**, **Academic articles**
(Portuguese: Livros, Artigos de opinião, Artigos jurídicos, Artigos
acadêmicos). Search filters by kind as well (`book`, `article`, or
one exact kind).

## Comments

Comments are the signed notes that already replicated with the
catalog. Under an article they render as a comment box; on a book
they keep the notes/reviews wording. A comment is signed with the
commenter's shelf key, bounded by the existing per-curator,
per-work, fresh-key, and per-round budgets, and moderated locally:
blocking a key purges and refuses it on that shelf only. There is
no central moderation and no comment server.

## Author inbox

**My articles** is built from the local key alone: articles this
key signed, plus other keys' signed comments on them, newest
claimed date first, each linking back to the article. Own notes are
excluded. No account and no server: comments arrive as shelves meet
through the opt-in network, and the page shows what has arrived.

## Availability, stated honestly

With the network off -- the default, and there is still no living
volunteer network -- what you publish stays only on your shelf,
and the record, the Write form, and My articles say exactly that
from the shelf's real state. When shelves do sync, the catalog
record spreads by gossip, so a shelf that synced with a holder
sees the article exists; the text downloads from whoever is
online holding its chunks. Connecting promises no readers. Visible states: held here ("available now"),
known but not held with the network on ("in the catalog — download
tries the sources online now"), and known with the network off or
no source reachable ("in the catalog, waiting for a source"). If
only the author holds an article and goes offline, it waits in the
catalog until a copy returns. Downloading it, or following the
author, makes the reader's shelf a new source; after that the
article stays readable with the author switched off. The A→B→C
acceptance proves exactly that path.

## Likes and relevance

A like is a signed note of kind `like`, one per key per article;
unliking signs an `unlike` retraction, and the latest vote from a
key decides on every shelf the notes reach. A like from a key that
signed an article record for the work is refused when signing and
never counted -- on the record, the card, or in relevance -- when
an old one arrives by gossip: it is not a reader's like, the signed
note is not rewritten, and undoing it stays allowed. That test
cannot tell the author from whoever catalogued somebody else's
article, so that key's like does not count either way; a second
key minted on purpose is still possible, as below. A held text
article also reads on its own record -- whole while short, its
beginning said as a beginning when long -- while books and EPUB/PDF
articles keep their reading in Read here, and a catalog-only
article shows no invented text. Article cards are
portal-style: the headline title is the link, with author, date,
kind, and like/comment counters visible before clicking.

Article tabs highlight by relevance by default: a like weighs 1, a
comment 2, votes and comments from curators the reader follows
weigh triple, and the score decays with a 30-day half-life on the
record's claimed date. "Most recent" is one click away. Anti-Sybil
honesty: keys are free to mint and there is no central server, so
counts are local — what this shelf has seen — and can be inflated
elsewhere. Followed-curator weight is the local trust signal; the
ranking is the reader's view, never a global verdict. The site and
the interface say so where the numbers appear.

## Limits

No live volunteer network exists yet to promise; articles and
comments arrive when connected shelves meet. Carrier-grade NAT may
keep a shelf unreachable inbound. A kind is a claim by the signer,
not a credential: a "legal article" is what its author declared.
