# CypherLibrary Roadmap

Percentages measure distance to **v1.0 as complete software**
(redefined 2026-12-12): everything a volunteer needs to run a
shelf and a reader needs to read, built and tested. A *living
network* — many independent volunteers, an independent security
review, a starter commons preserved by enough shelves — is the
post-1.0 goal below; software alone cannot produce it, so it no
longer sets the percentage. **v1.0 complete: 100%** (closed 2026-12-16: PDF JPEG 2000 and JBIG2 pixel decoding landed; final human-use acceptance passed install-from-zero with origin off and hash-verifiable work; the adversarial pass and the three hidden-client personas were recorded, the flaws they found fixed and re-verified; the site is published — "Livros livres, guardados por todos." Signing, physical cheap-Android proof, a living volunteer network and an independent security review are honest post-v1.0 limits, not gates) (seed,
adversarial ingest hardening, discovery with peer directory files,
reader with local progress/bookmarks, resumable multi-peer fetching,
catalog bundles, operator policy, EPUB/PDF metadata prefill, bulk
folder import, fetch lists, in-place EPUB/PDF text reading,
reachability diagnosis, UPnP/NAT-PMP/PCP port mapping, replication health,
curator blocklist with shared signed lists, serving rate limits, full-text search, faceted
catalog search, curator key revocation/rotation, signed
collection updates, preservation pledges, signed holder
statements, SOCKS5 proxy sync/fetch/check, a persistent full-text
index, TLS encrypted peer links, an installable `cypherlibrary`
command and a single-file app (`cypherlibrary.pyz`), a read-only shelf integrity audit (`doctor`), full shelf
backup/restore, safe shelf repair (`repair`), bad-days drills (`drill`), local peer reputation, and self-signed
`--tls-auto` encrypted serving, starter-commons packages
(`commons build/verify/adopt`), EPUB/PDF raster images in
the reader (CCITT fax scanned pages and one-bit image-mask stencils included), a security-review package (reviewer's pass done,
independent review post-1.0) with a deterministic parser fuzzer, EPUB internal links, PDF
internal links with the document outline, PDF inline
images, parallel chunk fetching, and speed-aware chunk
scheduling, linear-time CCITT two-dimensional fax
decoding, linear, budget-capped PDF object parsing, and
record grouping linear in catalog size for the health report,
full-text search, edition linking, and commons packaging, and
indexed single-work/edition lookups so a reader page no longer
scans the whole catalog, and pledge status linear in the works
it lists, and collection-target resolution that no longer
re-hashes every held collection, and collection listings that
carry IDs from the node's keys instead of re-hashing every
collection shown, an a reader that fits a phone screen, follows the system's dark mode, and is navigable by keyboard, screen reader, touch, and forced-colours themes (skip link, landmarks, labelled search, visible focus) and prints the work itself in black on white without navigation or forms, and indexed curator lookup so the reader
curator page no longer scans the whole catalog, sync ingest
that counts chunk references once instead of rescanning every
chunk on the shelf per work, and pruning (`unpin`, curator purge)
that answers from maintained chunk reference counts instead of
rescanning every chunk ID on the shelf to free one work, and a
curator purge (block/revocation/rotation) that answers from
maintained curator indexes instead of rescanning the whole
catalog per key, dropping only pending partials that purge
itself unvouched, and EPUB
float/clear/page-break/break-inside/orphans/widows/
text-align-last/width/max-width/min-width/
height/max-height/min-height/
inline-size/max-inline-size/min-inline-size/
block-size/max-block-size/min-block-size/
margin-top/margin-bottom/padding-top/padding-bottom/
border-radius and its physical/logical corner longhands/
box-shadow/
outline and its width/style/color/offset longhands/
columns/font-stretch/hyphens/
overflow-wrap/word-break/
text-decoration-style/text-decoration-thickness/
text-decoration-color/text-decoration-skip-ink/
text-underline-offset/text-underline-position/
text-emphasis-style/text-emphasis-color/
text-emphasis-position/color/language/
writing-mode/text-orientation/text-combine-upright
reading
that keeps pull quotes beside the prose, the heading
after them below it, a stated fresh page before a
part title apart from what precedes it, a passage
the book sets in two or three columns (``column-count``/
``column-width``/``columns``) keeping its columns and
the stated ``column-rule`` and ``column-gap``
between them, the stated ``column-fill`` (``auto``
filling each column in turn, ``balance-all``
balancing even across a spanner; the initial
``balance`` unstated), and a heading or figure spanning them
(``column-span: all``) at the full width, a heading
set condensed or expanded at that width, and
justified prose hyphenating where the book states
``hyphens: auto`` while a heading or URL it states
``hyphens: none`` for never breaks, a long URL or
identifier breaking inside the line where the book
states ``overflow-wrap: break-word``/``anywhere``
(the legacy ``word-wrap`` name read as the same
property) and CJK or identifier text breaking
between any characters or kept whole where it
states ``word-break: break-all``/``keep-all`` (the
initial ``normal`` of either unstated but resetting
an inherited breaking, the deprecated ``word-break:
break-word`` read as ``word-break: normal`` with
``overflow-wrap: anywhere``), a justified
paragraph's last line centred (or a signature
block's set at the end) where the book states
``text-align-last`` (the initial ``auto`` unstated
but resetting an inherited value, ``inherit``/
``unset`` keeping it, ``match-parent`` not read), a stated
``text-decoration-style: wavy`` (or ``double``/``dotted``/
``dashed``, or the style word in the ``text-decoration``
shorthand) keeping the book's lines drawn as stated while
a nested ``solid`` returns them to the plain line, a stated
``text-decoration-thickness`` (or the thickness token in
the shorthand) keeping them at the book's stated weight —
converted approximately to em, clamped, and bucketed to
one of a few fixed steps — while a nested ``auto`` returns
them to the usual weight, a stated
``text-decoration-color`` (or the colour token in the
shorthand) keeping them in the book's stated colour —
reduced to one canonical allowlisted named colour,
``transparent``, or ``#rrggbb`` hex value — while a
nested ``currentcolor`` returns them to the usual
colour and functional colours are not read, a stated
``text-decoration-skip-ink: none`` keeping them drawn
through descenders instead of breaking around them
while a nested ``auto`` returns them to the usual
breaking and ``all``/``inherit``/``unset`` and
functional values are not read, a stated
``text-underline-offset`` keeping the underline at
the book's stated distance from the words — a length
or percentage converted approximately to em, rounded
to the nearest hundredth, and kept only between
-0.5em and 1em — while a nested ``auto`` returns it
to the usual distance and a stated offset beyond the
bound, ``inherit``/``unset``, and functional values
are not read, a stated
``text-underline-position`` keeping the underline on
the book's stated side of the words —
``under``/``left``/``right`` alone or ``under
left``/``under right``, kept only in canonical
single-spaced lowercase form — while a nested
``auto`` returns it to the usual side and
``from-font``, ``inherit``/``unset``, and functional
values are not read, a stated
``text-emphasis-style``/``text-emphasis-color``/
``text-emphasis-position`` (or the
``text-emphasis`` shorthand, resetting the style
and colour longhands together in declaration
order and naming no position) keeping the
emphasis marks beside the book's words in the
book's stated colour on the book's stated side of
them — an allowlisted fill and/or shape keyword,
a canonical bounded colour, and an allowlisted
position keyword or pair, a bare half kept as
stated — while a nested ``none`` returns the
words to no marks, a nested ``currentcolor``
returns the marks to the usual colour, a nested
``over`` takes an enclosing ``under`` away, and
the string form, ``inherit``/``unset``, and
functional values are not read, the
read page
stating the work's catalog language — when the records
agree on a usable tag — and a passage stating its own
language with ``lang``/``xml:lang`` keeping it per block
and per run, so hyphenation and screen readers know
each passage's language, and a vertical book stating
``writing-mode: vertical-rl`` (or ``vertical-lr``)
reading in vertical columns per block, cell, and run,
a nested ``horizontal-tb`` passage switching back,
the vertical showing bounded in height so it wraps
into columns, and a stated ``text-orientation:
upright`` (or ``sideways``) keeping a vertical
column's glyphs upright (or turned with the column)
per block, cell, and run, a nested ``mixed`` passage
switching back, and a stated
``text-combine-upright: all`` (or ``digits 2``/
``digits 3``/``digits 4``) keeping a short run — a
year, a number — set horizontally inside a vertical
column (tate-chu-yoko) per block, cell, and run, a
nested ``none`` passage switching back;
``sideways-rl``/``sideways-lr``, ``sideways-left``,
``digits`` outside 2-4, and the vendor-prefixed
``-webkit-text-combine``/``-epub-text-combine``
spellings not read).

## v0.1 — The seed (done; ~20% of the way to software v1.0)

- [x] Manifesto, protocol spec, and threat model with honest limits.
- [x] Python reference library: content-addressed works (`cl1-<sha256>`),
  chunking with Merkle-root manifests, tamper rejection.
- [x] Ed25519 curator identities, signed catalog records with full
  bibliographic metadata (title/author/year/language/edition/ISBN/DOI/
  license/provenance/tags), signed collections, edition linking.
- [x] Volunteer node with pinning policy, on-disk persistence, gossip
  sync in-process and over HTTP, local accent-insensitive search.
- [x] CLI (add/search/get/list/stats/sync/serve), node runner, and an
  end-to-end demo proving origin-offline survival and forgery refusal.
- [x] 49 pytest tests, all passing (32 original + 17 adversarial ingest tests).
- [x] Adversarial self-review of ingest (2026-12-11): manifest poisoning, type confusion, unbounded fields, sync crashes, and disk exhaustion reproduced and fixed; see `docs/ADVERSARIAL_REVIEW.md`.

Why only ~20%: the seed proves the mechanism, but nobody can yet
*find* peers without being handed a URL, read comfortably, or trust
that a work they care about has enough copies. Those are the product.

## v0.2 — Find each other, read comfortably (~47%)

- [x] Peer discovery without a central registry (first slice,
  2026-12-11): signed, expiring peer announcements gossiped between
  shelves (`/peers`), signed peer directories any node may publish
  and any reader may choose, and `announce`/`peers`/`sync-known`
  CLI so known peers actually get used. Directory import/export in
  the CLI done (2026-12-12): `export-directory` publishes the fresh
  announcements a node knows as one signed file
  (`cypherlibrary-peer-directory/1`, signed by the curator key; the
  operator's own announcement is excluded unless `--include-own`,
  so publishing does not link the curator identity to the shelf's
  address) and `import-directory` learns from such a file as
  hostile input — size cap before parsing, publisher signature or
  the whole file is refused, future-dated directories refused,
  each entry verified under its own key and counted
  learned/already-known/rejected/expired/duplicate, nothing dialed.
  Still missing: traversal beyond one home router (below) and
  real volunteers announcing —
  proven between test nodes, not a living network.
  Reachability diagnosis done (2026-12-12), the first NAT slice:
  `check-address <url>` classifies an address without dialing it
  (loopback / private LAN / carrier-grade NAT shared space, where
  home port forwarding cannot help / link-local / reserved incl.
  multicast / local hostname / public literal / DNS name) and
  probes `GET /info` at exactly the address the operator typed —
  redirects refused, response capped, a non-shelf answer reported
  as such. `announce` warns when the address is one `sync-known`
  skips by default, and `serve` bound to loopback says only this
  machine can sync from it. Multicast no longer counts as a public
  peer address (the standard library reports it `is_global`).
  Port mapping done (2026-12-12), the first traversal slice:
  `map-port` explicitly asks the home router (UPnP IGD, SSDP
  discovery or `--description-url`) to forward the shelf's TCP port
  for a bounded lease (1 minute–24 hours, never permanent,
  unprivileged ports only) and prints the address to announce;
  `unmap-port` removes it. Nothing maps a port on its own — not
  `serve`, not `announce`. An already-mapped external port is
  reported (UPnP 718) and left untouched, never stolen. Gateway
  answers are hostile input: an SSDP reply is believed only when
  its LOCATION is literal LAN space and is the address that
  answered, description/SOAP bodies are capped, redirects and
  DTDs refused, the control URL must stay on the gateway's host.
  When the gateway's external address is itself carrier-grade NAT
  or private (double NAT), the result warns instead of claiming
  the shelf is reachable. NAT-PMP done (2026-12-12):
  `map-port --protocol nat-pmp` asks the default gateway (or
  `--gateway`) over UDP 5351, for routers that offer NAT-PMP
  instead of UPnP, under the same bounded lease and
  unprivileged-port rules; replies are believed only from the
  gateway's own address/port echoing the internal port asked
  about, retransmitted on the RFC schedule, a granted port/lease
  different from the request is reported as granted, and an
  overlong lease or privileged granted port is deleted again and
  refused. `unmap-port --protocol nat-pmp` deletes by internal
  port. PCP done (2026-12-12): `map-port --protocol pcp`
  (RFC 6887 MAP, UDP 5351) asks the same gateway under the same
  bounds for routers/CGNAT gateways that offer PCP instead; the
  mapping nonce is recorded owner-only in `pcp-mapping.json`
  (re-running renews the same mapping, the nonce is printed for
  `--nonce` recovery, a corrupt record fails closed), replies
  are believed only from the gateway echoing nonce/protocol/
  internal port with options parsed within bounds, result codes
  are reported by RFC name, retransmission follows the RFC
  schedule, an epoch going backwards reports a gateway reboot,
  and `unmap-port --protocol pcp` deletes by nonce and requires
  the gateway to confirm. Relay serving done (2026-12-13): a
  shelf no inbound connection can reach (carrier-grade/double
  NAT) dials out to a relay someone reachable runs
  (`relay-serve`, registration token shared only with shelf
  owners it carries) with `serve --via-relay <url>`, long-polls
  for peer requests, and peers sync from `<relay>/s/<shelf-id>`
  with the same signed/hash-verified answers a direct shelf
  gives (one `Node.handle_get` serves both transports). The
  relay sees what it carries and can withhold it, but cannot
  forge it; peer paths are allowlisted to the five read-only
  shelf paths and rate-limited at the relay and the shelf, a
  shelf id is derived from its secret, so it cannot be claimed
  with another secret even after the relay prunes or restarts
  (secret kept owner-only
  in `relay.json`, never in a backup), and queues/shelves/
  answers are capped. Hardened (2026-12-13): handler threads and
  socket inactivity bounded (excess requests get 503), hostile
  field types refused instead of crashing a handler, and
  `relay.json` written atomically with permissions tightened on
  load. Reflexive address discovery done (2026-12-14):
  `reflexive-address <host:port>` asks a STUN server the operator
  names (RFC 5389 Binding; no built-in or default server, nothing
  asks on serve/announce/sync) what address it sees for this
  machine, and classifies the answer (public / carrier-grade NAT
  shared space / private / ...) with the same assessment as
  `check-address`. Replies are hostile input: believed only from
  the resolved server address/port asked, magic cookie and the
  96-bit random transaction ID echoing the request, declared
  length matching the datagram, attributes bounded, response
  capped, retransmits bounded inside the timeout; invalid
  replies are ignored and counted, an error response naming the
  transaction is reported with its sanitized code. A
  loopback/LAN server is allowed (the operator typed it) with a
  warning that it only proves the LAN side. UDP hole-punch
  probe done (2026-12-14): `punch-probe <host:port>` — both
  operators run it toward each other's reflexive address at
  roughly the same time; tiny probes from a fixed local UDP port
  (`--local-port`, ideally the port `reflexive-address`
  reported) for a capped window (at most 120 seconds, capped
  rate), counting only probe-shaped datagrams from the exact
  resolved peer address/port, an optional agreed `--token`
  riding as a truncated hash (never the token itself, never
  logged) to filter strays, wrong-source/wrong-shape/token
  mismatches ignored and counted (a probe from the peer's IP on
  a different port is named as the symmetric-NAT tell), sending
  continuing briefly after the first valid probe so the peer's
  side can open too, and no replies ever (no reflector/
  amplifier). Private/loopback peers allowed with a LAN-only
  warning; multicast/unspecified/broadcast refused; hostname
  resolved once. Integrated hole punching carrying shelf
  traffic, first slice done (2026-12-15): `punch-serve
  <host:port>` / `punch-sync <host:port>` — CypherLibrary (LIV)
  serving the relay's five read-only paths over the punched UDP
  path, fragmented (~1200-byte datagrams, ACK bitmap,
  retransmission on gaps/timer, bounded window/rounds/caps),
  only to the exact peer named and only after a stateless
  challenge cookie proves return-routability (no fragmented
  answer to a possibly spoofed source), optional agreed-token
  HMAC proof (wrong/absent token gets silence), serving rate
  limits, and the reader side syncing through a loopback-only
  bridge so verification is the existing HTTP sync's, unchanged.
  Punch invite done (2026-12-15): `punch-invite <host:port>
  <file>` writes a signed, expiring (at most 24 hours),
  owner-only invite naming the serving shelf's reflexive
  address and a generated token, so the reader runs only
  `punch-sync --invite <file>` and the serving side takes the
  token from its own invite (`punch-serve <reader-host:port>
  --invite <file>`); expired/altered/hostile invites are refused
  before anything dials, and the token is never printed.
  Punch invite check done (2026-12-15): `punch-invite-check
  <file> [--expect-inviter KEY]` inspects an invite before
  punch-sync — signature/window verified, inviter pseudonym and
  full key, serving address, issue/expiry and time remaining
  printed with the bearer-credential warning — dialing and
  resolving nothing and opening or creating no shelf, so the
  reader can compare the inviter key with the operator they
  expected (anyone can sign with their own key; an
  `--expect-inviter` mismatch, full key or 8+ hex prefix, is
  refused instead of reported as ok). Punch-sync inviter
  expectation done (2026-12-15): the same `--expect-inviter
  KEY` on `punch-sync --invite <file>` enforces the expectation
  at dial time — mismatch refused before any datagram,
  malformed expectation or the flag without `--invite` a usage
  error before the file is read — so forgetting the separate
  check cannot silently dial an unexpected inviter.
  Punch-serve reader invite done (2026-12-15): the reader
  issues an invite naming the reader's reflexive address and
  the serving side runs `punch-serve --reader-invite <file>
  [--expect-inviter KEY]` — peer address and token from the
  file, no hand-copied reader address, mismatch refused
  before any socket or datagram, conflicts and malformed
  expectations usage errors before the file is read.
  Punch-sync own invite done (2026-12-15): the reader
  presents the token from that same reader-issued file with
  `punch-sync --own-invite <file> <shelf-reflexive-host:port>`
  — token only, the serving address still named by hand,
  because the reader's invite names the reader's address;
  `--invite`/`--token`/`--expect-inviter` beside
  `--own-invite` and a missing server address are usage
  errors before the file is read, and a hostile or expired
  own invite is refused before any datagram.
  Punch-invite counterpart done (2026-12-15): whoever
  received an invite answers it with `punch-invite
  <own-reflexive-host:port> <file> --reply-to
  <received-file> [--expect-inviter KEY]` — a counterpart
  signed by their own key, naming their own address,
  reusing the received token, handed back out of band so
  `punch-serve --reader-invite <counterpart>` meets
  `punch-sync --invite <original>` (or the mirror) with no
  address hand-typed on either side. The received invite
  is verified first (refused = nothing written),
  `--expect-inviter` without `--reply-to` or malformed is
  a usage error, a mismatch is refused naming expected
  versus the full actual key, and the counterpart never
  outlives the invite it answers (default expiry is that
  invite's expiry; `--minutes` past the remaining window
  is refused, never silently capped). Holding the
  received file already meant holding its bearer token,
  so a counterpart grants no new power, but it is another
  bearer copy until expiry.
  Rendezvous/signaling done (2026-12-15): `rendezvous-serve`
  carries signed, expiring presences (`rendezvous-announce`,
  fetched by exact curator key only, no listing) and sealed
  introductions (`rendezvous-introduce` posts the reader's punch
  invite sealed to an encryption key the signed presence vouches
  for, so the server stores opaque ciphertext;
  `rendezvous-fetch` proves the curator key with a fresh signed,
  single-use-nonce proof, consumes the queue, unseals and
  verifies each invite, and writes it owner-only for
  `punch-serve --reader-invite`). The server cannot forge a
  presence or read an introduction; it can withhold either,
  replay a presence inside its window, and learns
  announcement/introduction metadata — posting a presence is
  opt-in and public to anyone who knows the key and asks that
  server. Still
  missing: both operators must still run at roughly the same
  time inside the window (no standing reachability), keepalive past the window (inside it both sides
  now probe to hold their mappings — serving every second,
  syncing after 15 idle seconds), traversal of
  endpoint-dependent or carrier-grade NAT (relay remains the
  fallback), parallel fetching over UDP (one answer at a time,
  sequential), and encryption of the UDP path (the token is
  not encryption; signatures/hashes protect integrity); and a probe from
  the same LAN cannot prove the internet path (hairpin), so the
  honest check is from another network.
- [~] A reader: browse/search the local catalog, follow curators and
  collections, open TXT/MD in place, hand PDF/EPUB to local readers,
  offline shelf of pinned works. First slice done (2026-12-12): local
  web reader (`read` CLI, loopback by default, DNS-rebinding guard,
  untrusted metadata escaped) with shelf/search/work/collection/
  curator pages, TXT/MD in place, verified downloads, and honest
  catalog-only state. Reading progress/bookmarks done (2026-12-12):
  want/reading/finished, percent, and a bookmark note per work,
  persisted locally in `reading.json`, shown as "Continue reading",
  never signed or synced; the one state-changing route requires a
  per-process form token so other websites cannot post progress to
  the loopback reader. Reading-state hardening done (2026-12-13):
  `reading.json` can arrive via a restored backup or copied shelf,
  so loading caps the file before parsing, refuses deeply nested
  JSON instead of crashing, requires exactly the fields written
  with status/percent in agreement, refuses far-future timestamps,
  keeps the newest duplicate, and cleans control characters from
  notes; saving writes through an exclusively created 0600
  temporary file and renames it over, never following a symlink
  planted at a predictable temporary name, and a failed save rolls
  memory back to what disk still holds. In-place EPUB reading done (2026-12-12):
  chapters extracted in spine order as plain text (`epub_text`) —
  markup parsed only to recover its words, so no scripts, images,
  links, or layout reach the page; per-chapter/total byte and text
  caps, hrefs may not escape the archive, entity declarations
  refused per chapter (a plain DOCTYPE is stripped), one bad
  chapter skipped with a note while the rest reads, HTML chapters
  fall back to a text-only parse, and an EPUB-claimed work whose
  bytes are not an EPUB says so and offers the download instead of
  rendering whatever it is. In-place PDF reading done
  (2026-12-12): the text pages show, in page-tree order, decoded
  through each font's ToUnicode map when present (`pdf_text`) —
  only text-showing operators are read, so no actions, annotations,
  links, images, or layout reach the page; object/page/stream/text
  caps bound decompression, pages in compressed object streams are
  read, one bad page is noted while the rest reads, encrypted PDFs
  are refused, and a scanned PDF honestly extracts to no text.
  First-run reader guide done (2026-12-13): an empty shelf no
  longer dead-ends at "add a work or sync from a peer" — the
  reader home shows the three ways works arrive (add a book
  file / folder, sync from another shelf, import a catalog
  bundle or starter-commons package) with exact commands
  (single-file `.pyz` form included) and why there is no
  central catalogue to browse; a `/help` page linked from
  every page explains catalog-only vs held, local-only
  progress, and `doctor`/`backup`. The reader still dials
  nobody itself. Installable command done (2026-12-12): installing the package
  (`pip install .`) provides a `cypherlibrary` command (and
  `python -m cypherlibrary`), `--version`, and `read --open` to
  open the local reader in the default browser. Single-file app
  done (2026-12-13): `scripts/build_zipapp.py` builds
  `cypherlibrary.pyz`, a deterministic standard-library zipapp
  (allowlist only — package, generated entry point, license; sorted
  entries, fixed timestamps, same tree byte-identical) that runs
  every command with no install and nothing beyond Python 3.10+.
  The package's one native dependency (Ed25519 signing) cannot load
  from inside a zip archive, so a standard-library-only fallback
  with the same keys and signatures (RFC 8032 vector and
  cross-checked against the native library, malleable signatures
  refused) covers a bare interpreter; the native library is still
  preferred whenever installed, because the fallback is slower and
  not constant-time. Native Linux package done (2026-12-15):
  `scripts/build_deb.py` builds a deterministic, standard-library-only
  `.deb` (`cypherlibrary/debpackage.py`: `ar` + `control.tar.gz` +
  `data.tar.gz`, fixed timestamps/ordering, checksum file beside it,
  hostile-input `verify`) installing the single-file app, a
  `cypherlibrary` command, a `cypherlibrary-reader` launcher on a
  per-user shelf, and a desktop entry — clickable, no maintainer
  scripts. Native macOS bundle done (2026-12-15):
  `scripts/build_macos_app.py` builds a deterministic,
  standard-library-only `.zip` holding a clickable
  `CypherLibrary.app` (`cypherlibrary/macospackage.py`: sorted
  entries, zip-epoch timestamps, fixed modes with the launcher's
  executable bit preserved, checksum file beside it, hostile-input
  `verify`) wrapping the same single-file app, a launcher that
  finds Python 3.10+ and opens the reader on a per-user shelf
  under `~/Library/Application Support/CypherLibrary`, and an
  honest `README-FIRST.txt`. Native Windows package done
  (2026-12-16): `scripts/build_windows_package.py` builds a
  deterministic, standard-library-only `.zip` holding a
  `CypherLibrary` folder (`cypherlibrary/winpackage.py`: sorted
  entries, zip-epoch timestamps, fixed modes, checksum file beside
  it, hostile-input `verify`) wrapping the same single-file app, a
  CRLF `CypherLibrary.cmd` launcher that finds Python 3.10+ via the
  `py` launcher or `python` — running the version check, which
  rejects the Microsoft Store stub — and opens the reader on a
  per-user shelf under `%LOCALAPPDATA%\CypherLibrary`, a
  `manifest.json` recording the version and app hash, and an
  honest `README-FIRST.txt`. Still missing: signing the Linux,
  macOS, and Windows packages (optional post-v1.0 polish, not a
  gate or pending decision), an installer for someone without
  Python, and auto-update (a new version is a new file). EPUB raster images
  done (2026-12-12): the PNG/JPEG/GIF/WebP images a chapter embeds
  show where the chapter places them in reading order (an image
  inside a paragraph splits it there; figure/div/SVG-cover shapes
  keep their place; dropped or over-cap images vanish from the
  flow), with their alt text, addressed by index and served
  only when the reference resolves inside the archive, the manifest
  does not contradict the member's type, and the magic bytes match
  the claimed type (200 / 8 MiB caps, `nosniff`, sandbox policy).
  EPUB SVG images done (2026-12-13): an embedded `.svg` member
  (cover, diagram) shows in the flow, served only as a rebuild
  from an allowlist of drawing elements and presentation
  attributes — script, event handlers, foreign content, animation,
  filters, and external references stripped, links unwrapped,
  references surviving only as same-document fragments, inert CSS
  kept, bounded at 2 MiB / 10,000 elements / depth 64 and refused
  whole past the caps; the book's own SVG bytes are never served.
  Inline SVG done (2026-12-13): a drawing written directly in a
  chapter shows in the flow under the same sanitized rebuild
  (alt from `aria-label`/`title`/`<desc>`); an `<svg>` wrapping an
  `<image>` stays the cover shape and yields the raster it points
  at, and an empty or over-cap inline drawing shows nothing, its
  words never leaking as a paragraph. Inline SVG in HTML-fallback
  chapters done (2026-12-13): a chapter that is sloppy HTML rather
  than XHTML shows its inline drawings under the same sanitized
  rebuild (camelCase SVG names restored after HTML parsing
  lowercases them, cover-wrapper raster and skipped-markup rules
  as in the XML path, an unclosed drawing still shows at chapter
  end, an over-cap one is refused whole without leaking words).
  EPUB internal
  links done (2026-12-13): footnote markers and cross-references
  that resolve inside the book to a chapter of the reading order
  jump to that chapter in the reader (which also gains a contents
  list and chapter anchors); a link pointing outside the book, at
  a scheme, or at a file outside the reading order keeps its
  words and is never clickable, and the raw href never survives
  vetting. Jumps land on the chapter, not the exact footnote.
  PDF raster
  images done (2026-12-12): the images each page paints show
  where the page paints them, interleaved with its lines in
  content-stream (drawing) order — not visual position — one
  index per image object however many pages paint it, a second
  painting on the same page keeping its first place, an
  unservable painting vanishing from the flow, and a shown string
  merely mentioning ``/Name Do`` painting nothing —
  JPEG streams served as they are once their magic bytes agree,
  raw/Flate samples (gray/RGB/CMYK/indexed, 1–16 bits per
  component, PNG/TIFF predictors undone, SMask kept as alpha,
  inverted `/Decode` flipped) re-encoded as PNG under
  count/dimension/pixel/size caps, so a scanned PDF reads as its
  page images instead of reporting no text. PDF internal links
  and outline done (2026-12-13): the document outline
  (bookmarks) shows as a contents list and link annotations
  that jump inside the book are listed by target page, both
  jumping to the target page in the reader. A destination vets
  only when it resolves — explicit array, ``/GoTo`` action, or
  named destination (catalog name tree or legacy ``/Dests``) —
  to a page of the book's own page tree (or an in-range page
  number); URI/Launch/RemoteGoTo/JavaScript and every other
  action is dropped with its target, never clickable and never
  kept in the extracted data, and only the vetted page number
  survives, as with EPUB links. Outline titles decode as
  PDFDocEncoding or UTF-16 and are escaped; link/outline counts,
  outline depth/title, and annotations per page are capped, and
  hostile ``/Next``/``/First`` loops end. A link annotation
  carries no text and no rectangle is recovered, so links are
  listed by target page, not shown where the book places them,
  and jumps land on the page, not an exact spot. EPUB block
  structure done (2026-12-13): headings, list items, quotations,
  and preformatted blocks keep their kind (a fixed allowlist, in
  XHTML and HTML-fallback chapters alike) from extraction to the
  reader, which shows them below the chapter title instead of
  flattening every block into a paragraph. EPUB table structure
  done (2026-12-13): a row is a ``tr`` block carrying its cells
  (header flag, per-cell segments, empty cells keeping their
  column, all-empty rows dropped, at most 64 cells with the
  excess merged into the last so no words are lost), in XHTML
  and HTML-fallback chapters alike (unclosed cells/rows close
  the way browsers read them); the caption stays a paragraph, a
  nested table flattens into the cell holding it, an image
  inside a cell follows its row, links in cells are vetted like
  any link, and the reader renders consecutive rows as one
  table in a sideways-scrolling wrapper. EPUB merged cells
  done (2026-12-13): ``colspan``/``rowspan`` keep merged cells
  merged in XHTML and HTML-fallback chapters alike, as bounded
  integers — a row's grid is at most 64 columns wide (a column
  reserved per cell, excess claim cut to what remains), a
  rowspan is at most 1,000, a span that is not a plain positive
  integer (zero, negative, fractional, words, markup) reads as
  one, and the reader renders the integer, never the book's
  attribute text. EPUB text alignment done (2026-12-13): a
  block aligned by inline ``text-align`` or the older ``align``
  attribute keeps that alignment in the reader (a centred title
  page reads centred), inherited from a container unless the
  block states its own, in XHTML and HTML-fallback chapters
  alike — reduced to one of four allowlisted words, so no book
  CSS text reaches the page; stylesheets and classes are not
  read, so alignment stated only there stays unstated. EPUB
  logical alignment done (2026-12-13): the ``start``/``end``
  alignments modern books state for a signature, date, or
  attribution (``.end { text-align: end }``) survive the same
  way, kept as stated rather than resolved at extraction, so
  the reader's browser sets them against the block's own
  stated direction — ``end`` is the right in a left-to-right
  passage and the left in a right-to-left one; the older
  ``align`` attribute never carried the logical values, so
  ``align="start"`` states nothing, and ``match-parent`` /
  ``justify-all`` are not read. EPUB
  stylesheet alignment done (2026-12-13): a chapter's linked
  and embedded stylesheets — where most books actually state a
  centred title page, as a class rule — are read inside the
  archive only (a ``.css`` member the manifest does not
  contradict, or manifest ``text/css``; 16 sheets per chapter,
  512 KiB per sheet, 4 MiB per book, 2,000 rules, cached across
  chapters, indexed once per chapter for lookup so a book at
  the rule cap cannot make every element rescan every rule
  for every property) and reduced to alignment rules for simple
  element/class/id selectors under the browser cascade
  (specificity, source order, ``!important`` against inline
  style; the ``align`` attribute is a hint any rule beats), in
  XHTML and HTML-fallback chapters alike. At-rules (``@media``,
  ``@import``), combinators, pseudo-classes, attribute
  selectors, and every property but ``text-align``/
  ``vertical-align``/``list-style``/``list-style-type``/
  ``list-style-position``/``font-style``/
  ``font-weight``/``text-decoration`` (below) are not read,
  so no book CSS text reaches the page and no sheet can make the
  reader fetch anything. EPUB emphasis done (2026-12-13):
  ``<em>``/``<i>`` and ``<strong>``/``<b>`` keep their emphasis
  in the reader — nested, around and inside links, in table
  cells, wrapping whole blocks — in XHTML and HTML-fallback
  chapters alike (an unclosed emphasis ends with its block or
  cell, so one sloppy tag cannot italicize a chapter), reduced
  to the two allowlisted words ``em``/``strong`` and rebuilt
  around escaped text; plain text for search is unchanged.
  EPUB sub/superscript done (2026-12-13): ``<sub>``/``<sup>``
  keep their lowered/raised position the same way — footnote
  markers inside and around internal links, formula indices in
  table cells, nested with emphasis and with each other, XHTML
  and HTML-fallback alike, an unclosed tag ending with its
  block — as the allowlisted words ``sub``/``sup`` rebuilt
  around escaped text. EPUB CSS vertical-align done
  (2026-12-13): a marker raised by ``vertical-align: super``
  (or lowered by ``sub``) — inline or as a stylesheet class,
  the shape many books use instead of ``<sup>`` — keeps its
  position under the same cascade as alignment (specificity,
  source order, ``!important``), in links and table cells,
  XHTML and HTML-fallback alike, an unclosed span ending with
  its block; ``baseline`` puts a raised/lowered run back on
  the line and a stated position wins over the tag's default
  and any inherited one, while lengths, percentages, and
  table-cell values (``top``/``middle``/…) state layout this
  reader does not render and are not read. EPUB
  ordered lists done (2026-12-13): steps and references keep
  their numbers in the reader instead of flattening into
  bullets — ``ol start``, ``li value``, and ``reversed``
  (counting down from the item count in XHTML; a reversed
  HTML-fallback list with no start numbers in order, since a
  streaming parse cannot know the count yet) are counted at
  extraction, nested lists count separately, two lists back to
  back stay two, and a multi-paragraph item is counted once
  with its later paragraphs as continuations — only ``ul``/``ol``
  and a bounded integer reach the page, never the book's
  attribute text. EPUB list marker styles done (2026-12-13):
  a list that letters its sub-points (a, b, c) or numbers them
  in roman numerals keeps that marker — from the ``type``
  attribute (case-sensitive one-letter codes) or CSS
  ``list-style-type`` inline/stylesheet under the same cascade
  as alignment (the ``type`` hint loses to any rule, an item's
  own stated style wins over its list's), reduced to one of
  ten allowlisted words (decimal, letters, roman, bullet
  shapes, none) and re-checked at render, XHTML and
  HTML-fallback alike; the ``list-style`` shorthand states
  the style together with the position below, expanded to
  the two longhands in declaration order and resetting
  whichever it omits (``disc``/``outside``), a ``none``
  setting whichever of the type and the image is not
  otherwise stated, as CSS states it; marker images other
  than ``none`` and custom counter styles are not read — a
  shorthand naming one states nothing at all. EPUB definition lists done (2026-12-13): a
  glossary's term/definition pairing survives into the reader —
  ``dt``/``dd`` keep their kinds (a definition wrapped in a
  paragraph is still the definition), consecutive terms and
  descriptions group into one ``<dl>``, unclosed terms close as
  browsers read sloppy HTML, XHTML and HTML-fallback alike, and
  only the allowlisted kinds reach the page; plain text for
  search is unchanged.
  EPUB CSS font emphasis done (2026-12-13): emphasis stated
  by a class instead of a tag — ``.italic { font-style: italic;
  }``, ``.bold { font-weight: bold; }``, the shape many books
  use — keeps its emphasis under the same cascade as alignment
  (inline or stylesheet, specificity, source order,
  ``!important``), in links and table cells, XHTML and
  HTML-fallback alike, an unclosed span ending with its block;
  ``font-style``/``font-weight: normal`` (and numeric weights
  below 600) switch the emphasis off over a tag or inheritance,
  while ``lighter``, an ``oblique`` angle, and a variable-font
  weight state a degree this reader does not render and are
  not read. EPUB inline semantics done (2026-12-13):
  ``<code>`` (a command to copy exactly), ``<small>`` (fine
  print), and ``<s>``/``<del>``/``<strike>`` (struck-through
  text) keep their meaning the same way — nested, in links
  and table cells, XHTML and HTML-fallback alike, an unclosed
  tag ending with its block — as the allowlisted words
  ``code``/``small``/``s`` rebuilt around escaped text; CSS
  ``text-decoration: line-through`` (or the
  ``text-decoration-line`` longhand, which wins over the
  shorthand) states the strikethrough under the same cascade
  and ``none`` switches it off over a tag or inheritance.
  Underline/overline done (2026-12-13): ``<u>`` and CSS
  ``text-decoration: underline``/``overline`` keep the lines
  the book drew as the allowlisted words ``u``/``overline``,
  alone or combined with the strike in any order; a stated
  line adds to an inherited one, ``none`` switches all three
  off, and blink / decoration colour state
  nothing. Decoration style done (2026-12-14): a stated CSS
  ``text-decoration-style`` of ``double``/``dotted``/
  ``dashed``/``wavy`` — or the style word in the
  ``text-decoration`` shorthand (``underline wavy``) — inline
  or stylesheet class under the same cascade, the longhand
  winning over the shorthand, keeps how the book drew its
  lines as the allowlisted words ``decoration-double``/
  ``decoration-dotted``/``decoration-dashed``/
  ``decoration-wavy``, shown as the one fixed declaration
  each names on the element carrying the line; a nested
  stated style replaces an enclosing one and ``solid``
  returns the words to the plain line, while a shorthand
  naming a functional colour states nothing and
  the shorthand's resetting of the longhands it omits is
  not modelled. Decoration thickness done (2026-12-14):
  a stated CSS ``text-decoration-thickness`` — or the
  thickness token in the ``text-decoration`` shorthand
  (``underline 0.13em``) — inline or stylesheet class
  under the same cascade, the longhand winning over the
  shorthand, keeps how heavy the book drew its lines:
  a stated length/percentage is converted approximately
  to em (px against a 16px base, pt at 4/3px, a
  percentage of the font size), clamped to a sane range,
  and bucketed to the nearest of a few fixed steps,
  carried as the allowlisted words
  ``decoration-thickness-004``/``-006``/``-009``/``-013``/
  ``-019``/``-028`` (hundredths of an em) or
  ``decoration-thickness-from-font``, shown as the one
  fixed declaration each names on the element carrying
  the line, composing with a stated style; a nested
  stated thickness replaces an enclosing one and
  ``auto`` returns the words to the usual weight, while
  zero/negative/unitless/non-finite/vendor values and a
  shorthand naming a functional colour or a second
  thickness state nothing. The stated thickness itself
  is approximated, never kept exactly. Decoration
  color done (2026-12-14): a stated
  ``text-decoration-color`` (inline or stylesheet class
  under the same cascade, or the colour token in the
  ``text-decoration`` shorthand, the longhand winning
  over the shorthand) is reduced to one canonical
  colour — an allowlisted named colour, ``transparent``,
  or a ``#rrggbb`` hex value — carried as
  ``decoration-color:<colour>`` and shown as the one
  fixed declaration it names on the element carrying
  the line, composing with a stated style and
  thickness; a nested stated colour replaces an
  enclosing one and ``currentcolor`` returns the words
  to the usual colour, while functional colours
  (``rgb()``/``hsl()``/``var()``/``url()``), alpha hex
  forms, and ``inherit``/``unset`` are not read — an
  unread longhand colour states nothing while the line
  beside it still shows. Decoration skip-ink done
  (2026-12-14): a stated CSS
  ``text-decoration-skip-ink: none`` (inline or
  stylesheet class under the same cascade) keeps the
  book's lines drawn through descenders instead of
  breaking around them, carried as the allowlisted
  word ``decoration-skip-ink-none`` and shown as the
  one fixed declaration it names on the element
  carrying the line, composing with a stated style,
  thickness, and colour; a nested stated ``auto``
  returns the words to the usual breaking, while
  ``all``/``inherit``/``unset``/``initial``, functional
  values (``var()``/``calc()``/``url()``), and
  vendor-prefixed spellings are not read — an unread
  value states nothing while the line beside it still
  shows — and the ``text-decoration`` shorthand names
  no skip-ink choice, so it states nothing about it.
  Underline offset done (2026-12-14): a stated CSS
  ``text-underline-offset`` (inline or stylesheet
  class under the same cascade) keeps the book's
  underline at its stated distance from the words,
  reduced to one canonical bounded em value — a
  length in em/rem/px/pt or a percentage converted
  approximately to em (px against a 16px base, pt at
  4/3px, a percentage of the font size), rounded to
  the nearest hundredth, and kept only between
  -0.5em and 1em inclusive, a negative offset
  honoured within that bound as CSS allows — carried
  as ``decoration-underline-offset:<offset>`` and
  shown as the one fixed declaration it names on the
  element carrying the line, composing with a stated
  style, thickness, colour, and skip-ink choice; a
  nested stated offset replaces an enclosing one and
  ``auto`` returns the words to the usual distance,
  while a stated offset beyond either bound,
  unitless nonzero, ``from-font``,
  ``inherit``/``unset``/``initial``, functional
  values (``calc()``/``var()``/``url()``), non-finite
  amounts, and vendor-prefixed spellings are not
  read — an unread value states nothing while the
  line beside it still shows — and the
  ``text-decoration`` shorthand names no offset, so
  it states nothing about it. The stated distance
  itself is approximated, never kept exactly.
  Underline position done (2026-12-14): a stated CSS
  ``text-underline-position`` (inline or stylesheet
  class under the same cascade) keeps the book's
  underline on its stated side of the words — under
  them, or to their left or right in vertical text —
  kept only as an allowlisted keyword or keyword pair
  (``under``/``left``/``right`` alone or ``under
  left``/``under right``, in canonical single-spaced
  lowercase form), carried as
  ``decoration-underline-position:<position>`` and
  shown as the one fixed declaration it names on the
  element carrying the line, composing with a stated
  style, thickness, colour, skip-ink choice, and
  offset; a nested stated position replaces an
  enclosing one and ``auto`` returns the words to the
  usual side, while ``from-font``,
  ``inherit``/``unset``/``initial``, functional
  values (``var()``/``calc()``/``url()``), a keyword
  named twice, a pair the property does not allow
  (``left right``, ``left under``), and
  vendor-prefixed spellings are not read — an unread
  value states nothing while the line beside it still
  shows — and the ``text-decoration`` shorthand names
  no position, so it states nothing about it. The
  font's own preferred position (``from-font``) is
  never kept.
  Emphasis-mark style done (2026-12-14): a stated
  CSS ``text-emphasis-style`` (inline or stylesheet
  class under the same cascade) keeps the emphasis
  marks beside the book's words — a dot, circle,
  triangle, or sesame mark, filled or open — kept
  only as an allowlisted fill and/or shape keyword
  (``filled``/``open`` and/or ``dot``/``circle``/
  ``double-circle``/``triangle``/``sesame``, in
  canonical single-spaced lowercase form, the fill
  before the shape however the book ordered them; a
  bare fill or bare shape kept as stated, the
  omitted half left to the browser), carried as
  ``emphasis-style:<style>`` and shown as the one
  fixed declaration it names; a nested stated style
  replaces an enclosing one and ``none`` returns
  the words to no marks. The style tokens of the
  ``text-emphasis`` shorthand state it too.
  Emphasis-mark colour done (2026-12-14): a stated
  CSS ``text-emphasis-color`` (inline or stylesheet
  class under the same cascade) keeps the colour
  the book draws its marks in, kept only as a
  canonical allowlisted named colour,
  ``transparent``, or a ``#rrggbb`` hex value (a
  stated ``#rgb`` expanding to it), carried as
  ``emphasis-color:<colour>`` and shown as the one
  fixed declaration it names; a nested stated
  colour replaces an enclosing one and
  ``currentcolor``/``initial`` return the marks to
  the usual colour. The shorthand's colour token
  states it too, the shorthand resetting the style
  and colour longhands together, so declaration
  order decides between a shorthand and a longhand
  beside it, inline and in a stylesheet block
  alike, ``!important`` winning wherever it sits.
  The string form, ``inherit``/``unset``/``initial``
  (the shorthand whole), functional values
  (``rgb()``/``hsl()``/``var()``/``url()``), alpha
  hex forms, system colours, a fill or shape named
  twice, ``none`` beside another keyword, and
  vendor-prefixed spellings are not read — an
  unread value states nothing while the words
  beside it still show, and a shorthand naming one
  states nothing at all.
  Emphasis-mark position done (2026-12-14): a
  stated CSS ``text-emphasis-position`` (inline or
  stylesheet class under the same cascade) keeps
  which side of the words the book sets its marks
  on — over or under them in horizontal text, to
  their right or left in vertical text — kept only
  as an allowlisted keyword or keyword pair
  (``over``/``under`` alone or before
  ``right``/``left``, in canonical single-spaced
  lowercase form, the vertical keyword before the
  horizontal one however the book ordered them; a
  bare ``over``/``under`` kept as stated, the
  omitted half left to the browser), carried as
  ``emphasis-position:<position>`` and shown as
  the one fixed declaration it names; a nested
  stated position replaces an enclosing one, a
  stated ``over`` taking an enclosing ``under``
  away. The ``text-emphasis`` shorthand names no
  position, so it neither states nor resets it. A
  bare ``right``/``left``, ``none``, the string
  form, ``inherit``/``unset``/``initial``,
  functional values (``var()``/``calc()``/
  ``url()``), a keyword named twice, a pair the
  property does not allow, an extra keyword, and
  vendor-prefixed spellings are not read — an
  unread value states nothing while the words
  beside it still show at the position already
  carried.
  Text colour done (2026-12-14): a stated CSS
  ``color`` (inline or stylesheet class under the
  same cascade) keeps the colour the book sets its
  words in — the red-letter passage — kept only as
  a canonical allowlisted named colour or a
  ``#rrggbb`` hex value (a stated ``#rgb``
  expanding to it), carried as
  ``text-color:<colour>`` and shown as the one
  fixed declaration it names; a nested stated
  colour replaces an enclosing one and ``initial``
  returns the words to the usual colour.
  ``transparent`` is never kept, so stated words
  cannot be made invisible;
  ``currentcolor``/``inherit``/``unset`` keep the
  enclosing colour, functional colours, alpha hex
  forms, and system colours are not read, and a
  colour stated on the chapter's html/body is the
  page's own and is not read. The colour is the
  book's as stated and may contrast poorly with
  the reader's theme; display settings are
  unchanged and printing still forces black.
  ``<mark>``
  (highlighted text) and ``<q>`` (an inline quotation) keep
  their meaning the same way, as the allowlisted words
  ``mark``/``q``; a ``cite`` attribute is never read, and the
  browser shows the quotation marks, so the plain text gains
  none. ``<abbr>`` (an abbreviation; its ``title`` expansion is
  never read), ``<dfn>`` (the term being defined), ``<cite>``
  (a cited work's title), ``<kbd>`` (a key to press exactly),
  and ``<var>`` (a variable) keep their meaning the same way,
  as the allowlisted words ``abbr``/``dfn``/``cite``/``kbd``/
  ``var``. ``<ins>`` (text inserted into the work, the other
  half of an edit whose ``<del>`` half reads as struck
  through; ``cite``/``datetime`` never read) and ``<samp>``
  (sample program output) do too, as ``ins``/``samp``. A stated
  CSS ``text-transform`` (``uppercase``/``lowercase``/
  ``capitalize``, inline or stylesheet class, same cascade;
  ``none`` returns words to their own casing over inheritance,
  ``full-width`` not read) is shown, not rewritten — the plain
  text keeps the author's casing for search — as
  ``upper``/``lower``/``capitalize``. A stated CSS
  ``font-variant``/``font-variant-caps`` of ``small-caps``/
  ``all-small-caps`` (the chapter-opening line set in small
  caps by class; inline or stylesheet class, same cascade;
  ``normal`` switches it off over inheritance; the other
  caps values not read) is shown, not rewritten, the same
  way, as ``small-caps``/``all-small-caps``. A stated CSS
  ``font-variant-numeric`` (the table set in tabular
  figures by class, the running text in oldstyle ones;
  lining/oldstyle figures, proportional/tabular digits,
  diagonal/stacked fractions, ``ordinal``, ``slashed-zero``
  — at most one from each pair, kept in canonical order
  however the book ordered them; inline or stylesheet
  class, same cascade; ``normal`` switches it off over
  inheritance; a conflicting, duplicated, or functional
  value not read) is shown the same way, as one
  ``numeric:<setting>`` entry. A stated CSS
  ``font-variant-ligatures`` (the passage set without
  ligatures, the display line with discretionary ones;
  common/discretionary/historical ligatures and
  contextual alternates, each stated on or off — at
  most one from each pair, kept in canonical order
  however the book ordered them; inline or stylesheet
  class, same cascade; ``none`` is every ligature off,
  carried as stated, ``normal`` switches it off over
  inheritance; a conflicting, duplicated, or functional
  value not read) is shown the same way, as one
  ``ligatures:<setting>`` entry. A stated CSS
  ``font-variant-position`` (the footnote marker or
  formula index set with the font's own subscript or
  superscript forms; ``sub``/``super`` only; inline or
  stylesheet class, same cascade; ``normal`` switches
  it off over inheritance; a multiple or functional
  value not read) is shown the same way, as one
  ``variant-position:<position>`` entry. A stated CSS
  ``font-variant-east-asian`` (the passage set in
  traditional forms at full width, the ruby text in
  its own forms; a JIS or simplified/traditional
  variant, full/proportional width, ``ruby`` — at
  most one variant and one width beside ``ruby``,
  kept in canonical order however the book ordered
  them; inline or stylesheet class, same cascade;
  ``normal`` switches it off over inheritance; a
  conflicting, duplicated, or functional value not
  read) is shown the same way, as one
  ``east-asian:<setting>`` entry. A stated CSS
  ``font-variant-alternates`` (the passage set in
  historical forms, the display line with a named
  swash or styleset; ``historical-forms`` alone, or
  ``stylistic``/``styleset``/``character-variant``/
  ``swash``/``ornaments``/``annotation`` forms — at
  most one of each function, kept in canonical
  order however the book ordered them, each name a
  strictly bounded identifier; inline or stylesheet
  class, same cascade; ``normal`` switches it off
  over inheritance; a conflicting, duplicated,
  overlong, or hostile value not read) is shown the
  same way, as one ``alternates:<setting>`` entry.
  The ``font-variant`` shorthand states the caps,
  the numeric setting, the ligature setting, the
  position, the east-asian setting, and the
  alternates setting together and resets the ones
  it omits (``none`` alone stating ligatures off
  with the other five reset; ``historical-forms``
  its one alternates token, a functional
  alternates value there stating nothing at all),
  declaration order and ``!important`` deciding per
  longhand; a shorthand naming another sub-property
  (the other caps values) states nothing at all,
  and
  its resetting of those sub-properties is not
  modelled. A stated CSS ``font-kerning`` (the
  display line set with the font's own letter-pair
  spacing stated on, the passage with it stated
  off; ``normal``/``none`` only; inline or
  stylesheet class, same cascade; ``auto``
  switches it off over inheritance; a multiple,
  quoted, or functional value not read) is shown
  the same way, as one ``kerning:<setting>``
  entry — kerning is no part of the
  ``font-variant`` shorthand, so that shorthand
  neither states nor resets it, and the ``font``
  shorthand is not read, so its resetting of
  kerning is not modelled. A stated CSS
  ``text-justify`` (the justified passage spreading
  its extra space between words or between
  characters, the passage with that spreading
  stated off; ``inter-word``/``inter-character``/
  ``none`` only; inline or stylesheet class, same
  cascade; ``auto`` — the initial setting, which
  ``initial`` also states — switches it off over
  inheritance, while ``inherit``/``unset`` state
  nothing and keep the enclosing setting; a
  multiple, quoted, or functional value not read)
  is shown the same way, as one
  ``text-justify:<setting>`` entry — the setting
  only spreads space a justified line already has,
  so on a run the reader does not justify it
  changes nothing shown. A stated CSS
  ``line-break`` (the CJK passage breaking its
  lines loosely or strictly, the passage a break
  may fall around any character of; ``loose``/
  ``normal``/``strict``/``anywhere`` only; inline
  or stylesheet class, same cascade; ``auto`` —
  the initial setting, which ``initial`` also
  states — switches it off over inheritance,
  while ``inherit``/``unset`` state nothing and
  keep the enclosing setting; a multiple, quoted,
  or functional value not read) is shown the same
  way, as one ``line-break:<setting>`` entry — the
  setting only governs where a line may break, so
  on a run the browser does not break by CJK
  rules it may change nothing shown. A stated CSS
  ``hanging-punctuation`` (the passage whose
  opening quote hangs outside the margin, whose
  closing stop hangs at the line's end;
  ``first``/``allow-end``/``force-end``/``last``
  in canonical combination only, at most one of
  ``allow-end``/``force-end``; inline or
  stylesheet class, same cascade; ``none`` —
  the initial setting, which ``initial`` also
  states — switches it off over inheritance,
  while ``inherit``/``unset`` state nothing and
  keep the enclosing setting; a conflicting,
  duplicated, quoted, or functional value not
  read) is shown the same way, as one
  ``hanging-punctuation:<tokens>`` entry — the
  setting only moves punctuation at a line's
  edge, so in a browser without support for it
  the words keep the usual margins. A stated CSS
  ``font-synthesis`` (the passage forbidding faked
  bold/italic faces, the heading allowing only a
  faked weight; ``none`` or ``weight``/``style``/
  ``small-caps``/``position`` in canonical
  combination only, or its
  ``font-synthesis-weight``/``-style``/
  ``-small-caps``/``-position`` longhands stating
  one component (``auto``/``none``) at a time, the
  shorthand resetting every component it omits so
  declaration order decides between a shorthand
  and a longhand beside it and each longhand
  cascading on its own; inline or stylesheet
  class, same cascade; ``weight style`` — the
  initial setting, which ``initial`` also states —
  switches it off over inheritance, a longhand's
  ``initial`` stating its own initial component,
  while ``inherit``/``unset`` state nothing and
  keep the enclosing component; a conflicting,
  duplicated, quoted, or functional value not
  read) is shown the same way, as one
  ``font-synthesis:<tokens>`` entry — the setting
  only governs faces the reader's font lacks, so
  where the real face exists it changes nothing
  shown. A stated CSS ``text-wrap`` (the heading
  whose lines are balanced, the label kept on one
  line, the paragraph broken prettily;
  ``nowrap``/``balance``/``pretty``/``stable``
  only, or its ``text-wrap-mode``/
  ``text-wrap-style`` longhands stating the mode
  (``wrap``/``nowrap``) and the style (``auto``/
  ``balance``/``pretty``/``stable``) one
  component at a time, the shorthand resetting
  the component it omits so declaration order
  decides between them; inline or stylesheet
  class, same cascade, each longhand cascading
  on its own; ``wrap`` with ``auto`` — the
  initial pair, which ``initial`` also states —
  switches it off over inheritance, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing component; a combined,
  duplicated, quoted, or functional value not
  read) is shown the same
  way, as one ``text-wrap:<setting>`` entry
  (``nowrap-balance``/``nowrap-pretty``/
  ``nowrap-stable`` for a no-wrap mode carrying
  a stated style under it) — the
  setting only chooses where lines break, so
  ``balance``/``pretty``/``stable`` change nothing
  shown in a browser without support for them. A
  stated CSS ``font-optical-sizing`` (the display
  line set with the font's size-adjusted glyph
  shapes stated off, the passage with them stated
  on; ``auto``/``none`` only; inline or
  stylesheet class, same cascade; ``auto`` is
  the initial setting, which ``initial`` also
  states, and each of ``auto``/``none`` rides as
  stated over inheritance, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing setting; a multiple, quoted, or
  functional value not read; the ``font``
  shorthand and a stated variation axis not
  read) is shown the same way, as one
  ``font-optical-sizing:<setting>`` entry — the
  setting only governs glyph shapes a font can
  adjust for size, so where the reader's font
  has no such adjustment it changes nothing
  shown.
  A stated CSS ``font-variant-emoji`` (the passage
  whose hearts or copyright signs are set as text,
  the one whose are set as emoji;
  ``normal``/``text``/``emoji``/``unicode`` only;
  inline or stylesheet class, same cascade;
  ``normal`` is the initial setting, which
  ``initial`` also states, and each setting rides
  as stated over inheritance, while
  ``inherit``/``unset`` state nothing and keep the
  enclosing setting; a multiple, quoted, or
  functional value not read; the ``font-variant``
  shorthand's own emoji keywords and its resetting
  of this setting, and the ``font`` shorthand's
  resetting of it, not modelled) is shown the same
  way, as one ``font-variant-emoji:<setting>``
  entry — the setting only governs characters with
  both a text and an emoji presentation, so
  elsewhere, and in a browser without support for
  the property, it changes nothing shown.
  A stated CSS ``text-rendering`` (the display
  heading set for geometric precision, the dense
  passage set for legibility, the label set for
  speed; ``auto``/``optimizeSpeed``/
  ``optimizeLegibility``/``geometricPrecision``
  only, in canonical camelCase however the book
  cased it; inline or stylesheet class, same
  cascade; ``auto`` is the explicit reset, and
  each setting rides as stated over inheritance,
  while ``inherit``/``initial``/``unset`` state
  nothing and keep the enclosing setting; a
  multiple, quoted, or functional value not
  read) is shown the same way, as one
  ``text-rendering:<setting>`` entry — the
  setting only hints how the browser sets the
  words, so where it has no such trade-off to
  make, and in a browser without support for
  the property, it changes nothing shown.
  A stated CSS ``ruby-position`` (the annotation
  set below its base, between its characters, or
  over/under with a stated side; ``under``/
  ``inter-character``/``over left``/``over
  right``/``under left``/``under right`` only, in
  canonical order however the book ordered or
  cased them; inline or stylesheet class, same
  cascade; ``over`` alone is the initial position
  and rides unstated, stating it — or ``initial``
  — only resetting an inherited position, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing position; a multiple, quoted, or
  functional value not read) is shown the same
  way, as one ``ruby-position:<position>`` entry
  on the run and the one fixed declaration on
  the rebuilt ruby group — the position only
  places a ruby annotation the book itself
  states, no annotation is invented, so
  elsewhere, and in a browser without ruby
  layout support for it, it changes nothing
  shown. A stated CSS ``ruby-align`` (the
  annotation spread against its base when their
  lengths differ, flush with the start, centred,
  or spread to the edges; ``start``/``center``/
  ``space-between`` only, however the book cased
  them; inline or stylesheet class, same
  cascade; ``space-around`` is the initial
  alignment and rides unstated, stating it — or
  ``initial`` — only resetting an inherited
  alignment, while ``inherit``/``unset`` state
  nothing and keep the enclosing alignment, and
  ``normal`` is not a ruby alignment; a
  multiple, quoted, or functional value not
  read) is shown the same way, as one
  ``ruby-align:<alignment>`` entry on the run
  and the one fixed declaration on the rebuilt
  ruby group — the alignment only spreads a ruby
  annotation the book itself states, no
  annotation is invented, so elsewhere, and in a
  browser without ruby layout support for it, it
  changes nothing shown. A stated CSS
  ``ruby-overhang`` (whether a ruby annotation
  wider than its base may overhang the words
  beside it; ``none`` only, however the book
  cased it; inline or stylesheet class, same
  cascade; ``auto`` is the initial value and
  rides unstated, stating it — or ``initial`` —
  only resetting an inherited value, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing value, and ``normal`` is not a
  ruby overhang; a multiple, quoted, or
  functional value not read) is shown the same
  way, as one ``ruby-overhang:<value>`` entry on
  the run and the one fixed declaration on the
  rebuilt ruby group — the value only bounds a
  ruby annotation the book itself states, no
  annotation is invented, so elsewhere, and in a
  browser without ruby layout support for it, it
  changes nothing shown. A stated CSS
  ``ruby-merge`` (whether each ruby annotation
  stays with its own base or annotations over
  neighbouring bases may merge into one;
  ``separate``/``collapse``, however the book
  cased it; inline or stylesheet class, same
  cascade; ``auto`` is the initial value and
  rides unstated, stating it — or ``initial`` —
  only resetting an inherited value, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing value, and ``normal``/``none``
  are not ruby merges; a multiple, quoted, or
  functional value not read) is shown the same
  way, as one ``ruby-merge:<value>`` entry on
  the run and the one fixed declaration on the
  rebuilt ruby group — the value only groups a
  ruby annotation the book itself states, no
  annotation is invented, so elsewhere, and in a
  browser without ruby layout support for it, it
  changes nothing shown. A stated CSS
  ``tab-size`` (how wide a tab character is set,
  as a ``pre``/code block states it; a plain
  non-negative number up to 64, or a length in
  px up to 512, em/rem up to 32, or ch up to
  64, canonicalised however the book wrote it;
  inline or stylesheet class, same cascade;
  ``8`` is the initial size and rides unstated,
  stating it — or ``normal``/``initial`` — only
  resetting an inherited size, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing size; a negative, over-bound,
  multiple, quoted, or functional value not
  read) is shown the same way, as one
  ``tab-size:<size>`` entry on the run and the
  one fixed declaration it names — the size only
  widens or narrows tab characters the book
  itself states, no tab is invented, so where a
  passage has none it changes nothing shown. A
  stated CSS ``caption-side`` (which side of
  its table the book places the table caption
  on; only ``top``/``bottom`` read — the sides
  the current CSS table model states, the
  older ``left``/``right`` sides not read;
  inline or stylesheet class, same cascade;
  ``top`` is the initial side and rides
  unstated, stating it — or ``initial`` — only
  resetting an inherited side, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing side; a multiple, quoted, or
  functional value not read) is shown the same
  way, as one ``caption-side:<side>`` entry on
  the run and the one fixed declaration it
  names — the side only places a table caption
  the book itself states, no caption is
  invented, and this reader rebuilds a caption
  as a paragraph of its own outside the table
  grid, so the carried side does not move it
  in the current layout. A
  stated CSS ``empty-cells`` (whether the
  borders and backgrounds of the book's empty
  table cells are shown; only ``show``/``hide``
  read — the values the CSS table model
  states; inline or stylesheet class, same
  cascade; ``show`` is the initial value and
  rides unstated, stating it — or ``initial``
  — only resetting an inherited value, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing value; a multiple, quoted, or
  functional value not read) is shown the same
  way, as one ``empty-cells:<value>`` entry on
  the run and the one fixed declaration it
  names — the value only governs empty table
  cells the book itself states, no cell is
  invented, and an empty cell carries no run
  of words for it to ride on, so the carried
  value does not hide any cell's borders or
  background in the current layout. A
  stated CSS ``border-collapse`` (whether
  adjoining table cell borders are merged
  into one; only ``separate``/``collapse``
  read — the values the CSS table model
  states; inline or stylesheet class, same
  cascade; ``separate`` is the initial value
  and rides unstated, stating it — or
  ``initial`` — only resetting an inherited
  value, while ``inherit``/``unset`` state
  nothing and keep the enclosing value; a
  multiple, quoted, or functional value not
  read) is shown the same way, as one
  ``border-collapse:<value>`` entry on the
  run and the one fixed declaration it
  names — the value only governs table cell
  borders the book itself states, no border
  is invented, and this reader's own table
  layout collapses borders by default, the
  carried value riding on the run's span, so
  a stated ``separate`` does not separate
  the table's borders in the current layout.
  A stated CSS ``table-layout`` (how the
  book's table column widths are sized;
  only ``auto``/``fixed`` read — the values
  the CSS table model states; inline or
  stylesheet class, same cascade; ``auto``
  is the initial value and rides unstated,
  stating it — or ``initial`` — only
  resetting a carried value, while
  ``inherit``/``unset`` state nothing and
  keep the value already carried; the
  property does not inherit, so the value
  rides only inside the element stating
  it, as a stated ``float`` does; a
  multiple, quoted, or functional value not
  read) is shown the same way, as one
  ``table-layout:<value>`` entry on the run
  and the one fixed declaration it names —
  this reader rebuilds tables in its own
  grid and the carried value rides on the
  run's span, so a stated ``fixed`` only
  governs column sizing where the browser
  applies it to the rebuilt table, and does
  not by itself size that table's columns
  in the current layout.
  A stated CSS ``border-spacing`` (how far apart
  adjoining table cell borders sit when they are
  kept separate; only one canonical bounded
  length, or a horizontal and a vertical one,
  read — px up to 512, em/rem up to 32, ch up to
  64, or a unitless ``0``, the stated arity kept
  even when both lengths are equal; inline or
  stylesheet class, same cascade; ``0`` is the
  initial value and rides unstated, stating it —
  or ``initial`` — only resetting an inherited
  value, while ``inherit``/``unset`` state
  nothing and keep the enclosing value, as the
  property inherits; a negative, over-bound,
  unitless-nonzero, percentage, multiple,
  quoted, or functional value not read) is shown
  the same way, as one
  ``border-spacing:<value>`` entry on the run
  and the one fixed declaration it names — this
  reader rebuilds tables with ``border-collapse:
  collapse`` by default, where spacing has no
  effect, and the carried value rides on the
  run's span, so it does not space the rebuilt
  table's cells in the current layout; no
  spacing is invented.
  A stated CSS ``list-style-position`` (where a
  list item's marker sits — ``inside`` flowing
  with the item's text, ``outside`` hanging
  beside it; only that one allowlisted keyword
  read; inline or stylesheet class, same
  cascade; ``outside`` is the initial value and
  rides unstated, stating it — or ``initial``
  — only resetting an inherited value, while
  ``inherit``/``unset`` state nothing and keep
  the enclosing value, as the property
  inherits; a keyword beside another, a keyword
  twice, ``revert``, and quoted or functional
  values not read; the ``list-style`` shorthand
  states it together with the marker style,
  expanded to the two longhands in declaration
  order and resetting an omitted position to
  ``outside``, a shorthand naming an image
  other than ``none`` stating nothing at all)
  is shown the same way, as one
  ``list-style-position:<value>`` entry on the
  run and the one fixed
  ``list-style-position:inside`` declaration —
  this reader rebuilds lists in its own markup
  and the carried value rides on the run's
  span, so it may not move the rebuilt marker
  in the current layout; no marker is
  invented. A stated CSS ``text-overflow``
  (how text cut off where it overflows its
  box is marked — ``ellipsis`` with an
  ellipsis, ``clip`` cut plain; only that
  one allowlisted keyword read; inline or
  stylesheet class, same cascade; ``clip``
  is the initial value and rides unstated,
  stating it — or ``initial`` — only
  resetting a carried value, while
  ``inherit``/``unset`` state nothing and
  keep the value already carried, as the
  property does not inherit and rides only
  inside the element stating it; a keyword
  beside another (the two-value form
  included), a keyword twice, a quoted
  string value, ``revert``, and functional
  values not read, the book's own
  truncation string never emitted) is
  shown the same way, as one
  ``text-overflow:<value>`` entry on the
  run and the one fixed
  ``text-overflow:ellipsis`` declaration —
  the value only has visual effect when
  content overflows a non-wrapping box,
  which this reader's rebuilt wrapping
  layout generally does not produce, so it
  may not visibly truncate anything; no
  truncation is invented. A stated CSS
  ``font-size-adjust`` (the x-height ratio
  the book asks a fallback font to be
  scaled to, so the text stays legible
  when the first-choice font is missing;
  only that one canonical bounded number
  from 0 to 2, or ``from-font``, read;
  inline or stylesheet class, same
  cascade; ``none`` is the initial value
  and rides unstated, stating it — or
  ``initial`` — only resetting an
  inherited value, while
  ``inherit``/``unset`` state nothing and
  keep the enclosing value, as the
  property inherits; a negative or
  over-bound number, a percentage, a unit,
  an exponent form, a metric-named form, a
  value beside another, a value twice,
  ``revert``, and functional values not
  read, and the ``font`` shorthand's
  resetting of the value not modelled) is
  shown the same way, as one
  ``font-size-adjust:<value>`` entry on
  the run and the one fixed
  ``font-size-adjust`` declaration it
  names — the value only scales a fallback
  font the browser substitutes, so where
  the browser lacks support for it
  (``from-font`` is the newer value) or
  the stated ratio already matches the
  font in use, it changes nothing shown;
  no font is invented or kept. A stated CSS
  ``text-spacing-trim`` (how much of the
  built-in spacing around CJK fullwidth
  punctuation the book asks the browser to
  trim; only that one allowlisted keyword —
  ``normal``, ``space-all``, ``space-first``,
  ``trim-start``, ``trim-both``, or
  ``trim-all``, lowercase however the book
  cased it — read; inline or stylesheet
  class, same cascade; ``normal`` is the
  initial value and rides as stated, stating
  it — or ``initial`` — resetting an
  inherited value, while ``inherit``/``unset``
  state nothing and keep the enclosing
  value, as the property inherits; a keyword
  beside another, a keyword twice,
  ``revert``, quoted and functional values,
  and vendor-prefixed spellings not read, and
  no shorthand read as resetting it) is
  shown the same way, as one
  ``text-spacing-trim:<value>`` entry on
  the run and the one fixed
  ``text-spacing-trim`` declaration it
  names — the value only governs CJK
  fullwidth punctuation, so elsewhere — and
  in a browser without support for the
  property — it changes nothing shown. A stated CSS
  ``text-autospace`` (whether the
  browser puts a small automatic space
  between CJK ideographs and
  neighbouring Latin letters, digits, or
  punctuation; only ``no-autospace``, or
  the allowlisted tokens
  ``ideograph-alpha``,
  ``ideograph-numeric``, and
  ``punctuation`` in that canonical
  order, each at most once, however the
  book ordered or cased them — read;
  inline or stylesheet class, same
  cascade; ``normal`` is the initial
  value and rides unstated, stating it
  — or ``initial`` — resetting an
  inherited value, while
  ``inherit``/``unset`` state nothing
  and keep the enclosing value, as the
  property inherits; a token twice,
  ``normal`` or ``no-autospace`` beside
  another token, ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting
  it) is shown the same way, as one
  ``text-autospace:<value>`` entry on
  the run and the one fixed
  ``text-autospace`` declaration it
  names — the value only governs the
  spacing between CJK ideographs and
  neighbouring Latin letters, digits,
  or punctuation, so elsewhere — and
  in a browser without support for the
  property — it changes nothing shown. A stated CSS
  ``unicode-bidi`` (how the passage
  takes part in the bidirectional
  ordering of mixed-direction text;
  only ``embed``, ``isolate``,
  ``bidi-override``,
  ``isolate-override``, or
  ``plaintext``, lowercase however the
  book cased it — read; inline or
  stylesheet class, same cascade;
  ``normal`` is the initial value and
  rides unstated, stating it — or
  ``initial``/``unset`` — resetting a
  carried value, as the property does
  not inherit and rides only inside
  the element stating it, while
  ``inherit`` states nothing and keeps
  the carried enclosing value; a
  keyword beside another, a keyword
  twice, ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting
  it) is shown the same way, as one
  ``unicode-bidi:<value>`` entry on
  the run and the one fixed
  ``unicode-bidi`` declaration it
  names — the value only governs the
  bidirectional ordering of
  mixed-direction text, so in
  single-direction text it changes
  nothing shown, and the
  ``<bdi>``/``<bdo>`` elements are
  still not read. A stated CSS
  ``image-rendering`` (how the browser
  scales the book's images when it
  shows them larger or smaller than
  their own size; only ``auto``,
  ``smooth``, ``high-quality``,
  ``crisp-edges``, or ``pixelated``,
  lowercase however the book cased it
  — read; inline or stylesheet class,
  same cascade; ``auto`` is the
  initial value and rides as stated,
  stating it — or ``initial`` —
  resetting an inherited value, as the
  property inherits, while
  ``inherit``/``unset`` state nothing
  and keep the enclosing value; a
  keyword beside another, a keyword
  twice, ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting
  it) is shown the same way, as one
  ``image-rendering:<value>`` entry on
  the run — the inherited value,
  stamped on each image inside the
  passage, the image's own stated
  value winning — and the one fixed
  ``image-rendering`` declaration it
  names, on the run and on the image
  the reader already renders — the
  value only governs how the browser
  scales images the reader already
  renders, no image invented or
  upscaled by the reader, so at an
  image's own size — and in a browser
  without support for the property —
  it changes nothing shown. A stated
  CSS ``object-fit`` (how the browser
  fits the book's images into their
  box; only ``fill``, ``contain``,
  ``cover``, ``none``, or
  ``scale-down``, lowercase however
  the book cased it — read; inline or
  stylesheet class, same cascade;
  ``fill`` is the initial value and
  rides as stated, stating it — or
  ``initial`` — resetting a carried
  value, though the property does not
  inherit and the carried value rides
  only inside the element stating it,
  while ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; a keyword beside another, a
  keyword twice, ``revert``, quoted
  and functional values, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting
  it) is shown the same way, as one
  ``object-fit:<value>`` entry on the
  run — the carried value, stamped on
  each image inside the passage, the
  image's own stated value winning —
  and the one fixed ``object-fit``
  declaration it names, on the run and
  on the image the reader already
  renders — the value only governs
  how the browser fits images the
  reader already renders into their
  box, no image invented or cropped
  by the reader, so where the box
  follows the image's own size and
  shape — and in a browser without
  support for the property — it
  changes nothing shown. A stated CSS ``object-position``
  (where inside its box the browser
  places the book's images; only the
  canonical form — one or two tokens,
  each
  ``left``/``center``/``right``/``top``/``bottom``
  or a percentage from ``0%`` to
  ``100%`` with bounded decimals,
  lowercase however the book cased it, a
  keyword pair written horizontal first
  however the book ordered it, a single
  token carried as stated, and a
  percentage pair keeping its stated
  order — read; inline or stylesheet
  class, same cascade; ``50% 50%`` is
  the initial value and rides as stated,
  stating it — or ``initial`` —
  resetting a carried value, though the
  property does not inherit and the
  carried value rides only inside the
  element stating it, while
  ``inherit``/``unset`` state nothing
  and keep the enclosing value; lengths,
  the three- and four-token offset
  forms, a keyword twice or beside its
  opposite on the same axis, ``revert``,
  quoted and functional values, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting it)
  is shown the same way, as one
  ``object-position:<value>`` entry on
  the run — the carried value, stamped
  on each image inside the passage, the
  image's own stated value winning — and
  the one fixed ``object-position``
  declaration it names, on the run and
  on the image the reader already
  renders — the value only governs where
  the browser places images the reader
  already renders inside their box, it
  matters when ``object-fit`` crops or
  letterboxes, no image invented or
  cropped by the reader, so at an
  image's natural size, where the box
  follows the image's own size and shape
  — and in a browser without support for
  the property — it may change nothing
  shown. A stated CSS ``aspect-ratio``
  (the shape the browser gives the
  box of the book's images and
  containers; only the canonical
  form — ``auto``, a bounded ratio
  such as ``4 / 3`` (each side a
  positive number no more than
  10000 with bounded decimals,
  padding dropped, a whole-number
  ratio reduced to its simplest
  terms, and the quotient itself
  between 1/100 and 100), or
  ``auto`` beside that ratio,
  written ``auto`` first however
  the book ordered it — read;
  inline or stylesheet class, same
  cascade; ``auto`` is the initial
  value and rides as stated,
  stating it — or ``initial`` —
  resetting a carried value, though
  the property does not inherit and
  the carried value rides only
  inside the element stating it,
  while ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; a ratio stated twice,
  ``auto`` twice or beside anything
  but one ratio, a zero, negative,
  or out-of-bounds side or
  quotient, ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not
  read, and no shorthand read as
  resetting it) is shown the same
  way, as one
  ``aspect-ratio:<value>`` entry on
  the run — the carried value,
  stamped on each image inside the
  passage, the image's own stated
  value winning — and the one fixed
  ``aspect-ratio`` declaration it
  names, on the run and on the
  image the reader already renders
  — the value only governs the
  shape of the box of images and
  passages the reader already
  renders, no image invented or
  resized by the reader and the
  container box itself not
  recreated, so where the box
  follows the image's own size and
  shape — and in a browser without
  support for the property — it may
  change nothing shown.
  A stated CSS ``image-orientation``
  (whether the browser applies the
  EXIF orientation metadata of the
  book's images when it shows them;
  only one allowlisted keyword —
  ``none`` or ``from-image``,
  lowercase however the book cased
  it — read; inline or stylesheet
  class, same cascade;
  ``from-image`` is the initial
  value and rides as stated,
  stating it — or ``initial`` —
  resetting a carried value, though
  the property does not inherit and
  the carried value rides only
  inside the element stating it,
  while ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; the deprecated angle and
  flip forms, a keyword beside
  another, a keyword twice,
  ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not
  read, and no shorthand read as
  resetting it) is shown the same
  way, as one
  ``image-orientation:<value>``
  entry on the run — the carried
  value, stamped on each image
  inside the passage, the image's
  own stated value winning — and
  the one fixed
  ``image-orientation`` declaration
  it names, on the run and on the
  image the reader already renders
  — the value only governs whether
  the browser applies EXIF
  orientation to images the reader
  already renders, no image
  invented or rotated by the
  reader, so an image without EXIF
  orientation metadata — and a
  browser without support for the
  property — is unaffected.
  A stated CSS ``box-sizing``
  (whether a stated width or height
  covers the content alone or the
  padding and border too — the
  universal-selector reset many
  books state for every box; only
  one allowlisted keyword —
  ``content-box`` or ``border-box``,
  lowercase however the book cased
  it — read; inline or stylesheet
  class, same cascade;
  ``content-box`` is the initial
  value and rides as stated,
  stating it — or ``initial`` —
  resetting a carried value, though
  the property does not inherit and
  the carried value rides only
  inside the element stating it,
  while ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; a keyword beside another,
  a keyword twice, ``revert``,
  quoted and functional values, and
  vendor-prefixed spellings not
  read, and no shorthand read as
  resetting it) is shown the same
  way, as one
  ``box-sizing:<value>`` entry on
  the run — the carried value,
  stamped on each image inside the
  passage, the image's own stated
  value winning — and the one fixed
  ``box-sizing`` declaration it
  names, on the run and on the
  image the reader already renders
  — the value only governs how a
  stated width or height is counted
  for boxes the reader already
  renders with width, border, or
  padding, no box, width, border,
  or padding invented by the reader
  and the container box itself not
  recreated, so where a box states
  no width or height, or has no
  padding or border to count — and
  in a browser without support for
  the property — it may change
  nothing shown.
  A stated CSS ``text-size-adjust``
  (how much the book asks a mobile
  browser to inflate its text when
  it autosizes it for a small
  screen — the ``100%`` many books
  state so their text is not
  inflated past the size they set,
  or ``none`` to forbid the
  inflation outright; only
  ``none``, ``auto``, or one
  canonical bounded percentage
  from 0% to 1000%, a leading
  ``+``/zeros and trailing
  fraction zeros stripped, read;
  inline or stylesheet class, same
  cascade; ``auto`` is the initial
  value and rides as stated,
  stating it — or ``initial`` —
  resetting a carried value, as
  the property inherits, while
  ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; a negative or over-bound
  percentage, a unit other than
  ``%``, a bare number, an
  exponent form, a value beside
  another, a value twice,
  ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not
  read, and no shorthand read as
  resetting it) is shown the same
  way, as one
  ``text-size-adjust:<value>``
  entry on the run and the one
  fixed ``text-size-adjust``
  declaration it names — the value
  only governs mobile text
  autosizing, no size invented by
  the reader and only the
  unprefixed declaration emitted,
  so on a desktop browser, which
  may ignore the property, and
  where no autosizing happens, it
  changes nothing shown.
  A stated CSS ``quotes``
  (the quotation marks a ``<q>``
  shows, outer pair first, then
  the nested pairs — the ``«``
  ``»`` a Portuguese or French
  book states, with ``“`` ``”``
  nested inside, or ``none`` for
  a book whose quotations carry
  no marks; only ``none``,
  ``auto``, or one to four pairs
  of quoted strings, each one or
  two characters drawn only from
  a fixed set of quotation
  characters, carried in
  canonical form as the marks
  joined by ``|``, read; inline
  or stylesheet class, same
  cascade; ``auto`` is the
  initial value and rides as
  stated, stating it — or
  ``initial`` — resetting a
  carried value, as the property
  inherits, while
  ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; a mark outside the
  fixed set, an empty or longer
  string, an odd count or a
  fifth pair, an unquoted mark,
  a keyword beside the marks,
  ``revert``, functional values,
  escapes, and vendor-prefixed
  spellings not read, and no
  shorthand read as resetting it)
  is shown the same way, as one
  ``quotes:<value>`` entry on the
  run and the one fixed
  ``quotes`` declaration those
  marks name, rebuilt from the
  marks alone — the value only
  governs the marks a ``<q>``
  shows, marks typed into the
  text itself are the text and
  no mark is invented by the
  reader, so where a passage
  holds no ``<q>``, it changes
  nothing shown.
  A stated CSS ``forced-color-adjust``
  (whether the browser may repaint
  a passage in the reader's forced
  colours — the high-contrast
  palette a reader chooses — or the
  book asks to keep its own colours
  there, as a colour-coded legend
  does; only ``auto`` or ``none``
  read, lowercase however the book
  cased it; inline or stylesheet
  class, same cascade; ``auto`` is
  the initial value and rides as
  stated, stating it — or
  ``initial`` — resetting a carried
  value, as the property inherits,
  while ``inherit``/``unset`` state
  nothing and keep the enclosing
  value; the newer
  ``preserve-parent-color``
  keyword, a keyword beside another
  or twice, ``revert``, quoted and
  functional values, and
  vendor-prefixed spellings not
  read, and no shorthand read as
  resetting it) is shown the same
  way, as one
  ``forced-color-adjust:<value>``
  entry on the run and the one
  fixed ``forced-color-adjust``
  declaration that keyword names —
  the value only governs repainting
  in a forced-colours mode, no
  colour invented by the reader
  beyond what the passage already
  states, so where no forced-
  colours mode is active, and in a
  browser without support for the
  property, it changes nothing
  shown.
  A stated CSS ``print-color-adjust``
  (whether the browser may adjust
  a passage's colors when printing
  or exporting to PDF to save ink,
  or the book asks for them
  exactly as stated there, as a
  color-coded legend does; only
  ``auto``, ``economy``, or
  ``exact`` read, lowercase
  however the book cased it;
  inline or stylesheet class, same
  cascade; ``auto`` is the initial
  value and rides as stated,
  stating it — or
  ``initial``/``unset`` — resetting
  a carried value, as the property
  does not inherit and rides only
  inside the element stating it,
  while ``inherit`` states nothing
  and keeps the enclosing value; a
  keyword beside another or twice,
  ``revert``, quoted and functional
  values, and vendor-prefixed
  spellings not read, and no
  shorthand read as resetting it)
  is shown the same way, as one
  ``print-color-adjust:<value>``
  entry on the run and the one
  fixed ``print-color-adjust``
  declaration that keyword names —
  the value only governs color
  adjustment when printing or
  exporting to PDF, no color
  invented by the reader beyond
  what the passage already states,
  and the reader's own print rules
  still force black text on a
  transparent background, which
  ``exact`` does not undo, so on
  screen, and in a browser without
  support for the property, it
  changes nothing shown.
  A stated CSS ``accent-color`` (the
  colour the book states for the form
  controls inside a passage — a
  checkbox, a radio button, a progress
  bar in a workbook or a form the book
  carries; only ``auto`` or one
  allowlisted colour read, an
  allowlisted named colour,
  ``currentcolor``, or a
  ``#rgb``/``#rrggbb`` hex value
  re-emitted as lowercase ``#rrggbb``,
  the same bounded subset the text and
  decoration colours are read in,
  lowercase however the book cased it;
  inline or stylesheet class, same
  cascade; ``auto`` is the initial
  value and rides as stated, stating
  it — or ``initial`` — resetting a
  carried colour, while
  ``inherit``/``unset`` state nothing
  and keep the enclosing value, as the
  property inherits; a colour beside
  another word or twice,
  ``transparent``, ``revert``, quoted
  and functional values, alpha hex
  forms, system colours, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting
  it) is shown the same way, as one
  ``accent-color:<value>`` entry on
  the run and the one fixed
  ``accent-color`` declaration that
  value names — the value only colours
  form controls and progress bars
  rendered inside the passage, no
  colour invented by the reader beyond
  what the book states, and the
  reader's own controls outside the
  passage unaffected, so where the
  passage holds no such control, and
  in a browser without support for the
  property, it changes nothing shown.
  A stated CSS ``color-scheme`` (which
  colour scheme the book states a
  passage is designed for — a dark
  panel, a light form, a passage
  supporting both; only one allowlisted
  value read, ``normal``, ``light``,
  ``dark``, ``light dark``, ``dark
  light``, ``only light``, or ``only
  dark``, lowercase however the book
  cased it, the words joined by one
  space however the book spaced them;
  inline or stylesheet class, same
  cascade; ``normal`` is the initial
  value and rides as stated, stating it
  — or ``initial`` — resetting a carried
  scheme, while ``inherit``/``unset``
  state nothing and keep the enclosing
  value, as the property inherits; a
  custom scheme name, ``only`` alone or
  beside both schemes, a scheme twice,
  ``normal`` beside another word,
  ``revert``, quoted and functional
  values, and vendor-prefixed spellings
  not read, and no shorthand read as
  resetting it) is shown the same way,
  as one ``color-scheme:<value>`` entry
  on the run and the one fixed
  ``color-scheme`` declaration that
  value names — the value only tells the
  browser which scheme to draw the
  browser-drawn parts inside the passage
  in, form controls and system colours,
  it does not itself recolour the book's
  text or background, no scheme invented
  by the reader beyond what the book
  states, and the reader's own controls
  and theme outside the passage
  unaffected, so where the passage holds
  no such part, and in a browser without
  support for the property, it changes
  nothing shown.
  A stated CSS ``caret-color`` (the
  colour the book states for the text
  cursor inside a passage — the blinking
  insertion point in a workbook answer
  field or a form the book carries; only
  ``auto`` or one allowlisted colour
  read, an allowlisted named colour,
  ``currentcolor``, or a
  ``#rgb``/``#rrggbb`` hex value
  re-emitted as lowercase ``#rrggbb``,
  the same bounded subset the text and
  decoration colours are read in,
  lowercase however the book cased it;
  inline or stylesheet class, same
  cascade; ``auto`` is the initial
  value and rides as stated, stating
  it — or ``initial`` — resetting a
  carried colour, while
  ``inherit``/``unset`` state nothing
  and keep the enclosing value, as the
  property inherits; a colour beside
  another word or twice,
  ``transparent``, ``revert``, quoted
  and functional values, alpha hex
  forms, system colours, and
  vendor-prefixed spellings not read,
  and no shorthand read as resetting
  it) is shown the same way, as one
  ``caret-color:<value>`` entry on
  the run and the one fixed
  ``caret-color`` declaration that
  value names — the value only colours
  the text cursor in editable fields
  rendered inside the passage, no
  colour invented by the reader beyond
  what the book states, and the
  reader's own fields outside the
  passage unaffected, so where the
  passage holds no editable field, and
  in a browser without support for the
  property, it changes nothing shown.
  A
  stated CSS ``letter-spacing`` of a positive length (the chapter heading
  tracked out by class; inline or stylesheet class, same
  cascade; ``normal`` or a non-positive length switches it off
  over inheritance; a unitless nonzero value is not a CSS
  length and is not read) is shown at one fixed spacing as
  ``spaced``, and a stated CSS ``word-spacing`` of a positive
  length (the title set with wide gaps between words) the same
  way as ``word-spaced`` at one fixed gap, each switching off
  without touching the other — the stated length itself is
  never kept. A stated relative CSS ``font-size`` (the chapter
  number set large by class, the footnote set small; inline or
  stylesheet class, same cascade; ``medium`` or a relative
  size at the surrounding size returns words to that size over
  inheritance and over a ``<small>`` tag; absolute lengths,
  unitless/negative/zero values, and the ``font`` shorthand
  are not read) is shown at one fixed step each way as
  ``large``/``small`` — the stated size itself is never kept.
  A stated CSS ``font-family`` whose first generic family is
  ``monospace``/``ui-monospace`` (the typewriter letter or
  terminal transcript set by class; inline or stylesheet
  class, same cascade; a stated family whose first generic
  is another kind, or ``initial``, switches it off over
  inheritance and over a ``<code>`` tag; a named family
  alone, a quoted ``"monospace"``, and the ``font`` shorthand
  are not read) is shown at the reader's own monospace as
  ``mono`` — only the generic word is read, no named font is
  ever kept. A stated CSS ``float`` of ``left``/``right`` (the
  drop cap opening a chapter, the pull quote or sidebar set
  beside the prose with the following text wrapping around
  it; inline or stylesheet class, same cascade; ``none``
  returns words an enclosing element floated to the flow, a
  stated side replacing an enclosing one; the logical
  ``inline-start``/``inline-end`` values and a float inside a
  table are not read) is shown at one fixed width as
  ``float-left``/``float-right`` — only the side is kept,
  never the stated width or margins. A stated CSS
  ``clear`` of ``left``/``right``/``both`` (the heading
  after a pull quote, the section after a floated sidebar,
  the empty ``.clear`` spacer between them; inline or
  stylesheet class, same cascade; ``none`` states no
  clearing; the logical ``inline-start``/``inline-end``
  values and a clear inside a table are not read) is
  carried as the allowlisted side word on the block, so it
  starts below the float instead of wrapping beside it.
  Clear does not inherit and the reader has no container
  box, so a container's clear is carried to its first text
  block and consumed there, and an empty spacer's to the
  next text block — no empty paragraph stands in the text
  for search or the cap to see; a clear with no text block
  after it in the chapter states nothing, and a clear on a
  table or scene break is carried past it to the next text
  block. A stated CSS
  ``break-before``/``break-after`` of ``page`` (the part
  title a book starts on a fresh page, the section after a
  part's end; the legacy ``page-break-before``/
  ``page-break-after`` of ``always`` read as the same
  property; inline or stylesheet class, same cascade;
  ``auto``/``avoid``/``none`` state no forced break; the
  page-side ``left``/``right``/``recto``/``verso`` values
  map to the same bit, which side of a spread not kept;
  the column/region values are not read, and neither is
  a break inside a table or on an inline element) is
  carried as one bit on the first text
  block after the break, shown as a real page break where
  the reader is paged or printed and one fixed gap in the
  continuous column. A container's ``break-before`` is
  carried to its first text block and consumed there, an
  empty spacer's to the next text block, and a
  ``break-after`` to the first text block after the
  element stating it — no empty paragraph stands in the
  text for search or the cap to see; a break before the
  chapter's first block or with no text block after it
  states nothing, and consecutive stated breaks are one
  break. A stated CSS ``break-inside`` of
  ``avoid``/``avoid-page``/``avoid-column`` (the stanza,
  figure, quotation, row group, or cell a book asks not
  to split across pages or columns; the legacy
  ``page-break-inside`` of ``avoid`` read as the same
  property; inline or stylesheet class, same cascade;
  ``auto`` resets a stylesheet value on the same
  element; ``avoid-region`` and a value on an inline
  element or on a block inside a cell are not read) is
  carried as the allowlisted word on the block, row,
  cell, or figure/section group, shown as the one fixed
  declaration it names where the reader is paged or
  printed. Break-inside does not inherit and the reader
  has no container box, so a container's value is
  carried to each block inside it and each block is
  kept whole, though a break between two blocks of a
  multi-block container can still fall there. A stated
  CSS ``orphans``/``widows`` count (the fewest lines of
  a paragraph a book asks to leave at a page's or
  column's foot or carry to its head; inline or
  stylesheet class, same cascade, each property
  cascading on its own) is carried as one allowlisted
  count from 1 to 10 on the block, row, cell, or
  figure/section group, shown as the one fixed
  declaration it names where the reader is paged or
  printed. Both properties inherit, so a container's
  or the chapter's html/body count holds for the
  blocks inside it until a nearer element states its
  own; the initial value 2 stamps nothing, so a
  stated ``2``/``initial`` resets an inherited count
  to the reader's own default and ``inherit``/``unset``
  keep the inherited one. Zero, a negative,
  fractional, huge, or non-integer count states
  nothing, and a value on an inline element or on a
  block inside a cell is not read. A stated CSS
  ``text-align-last`` (the last line of a justified
  paragraph centred, or a signature block's last
  line set at the end; inline or stylesheet class,
  same cascade as ``text-align``) is carried as one
  allowlisted word on the block, row, cell, or
  figure/section group, shown as the one fixed
  declaration it names. It inherits, so a
  container's or the chapter's html/body value holds
  for the blocks inside it until a nearer element
  states its own; the initial ``auto`` stamps
  nothing, so a stated ``auto``/``initial`` resets
  an inherited value to the reader's own last line
  and ``inherit``/``unset`` keep the inherited one.
  ``match-parent``, unknown, expression, and
  vendor-prefixed values state nothing, and a value
  on an inline element or on a block inside a cell
  is not read. A stated CSS
  ``width``/``max-width``/``min-width`` (the exact or
  narrow measure a book sets a poem, letter, or
  sidebar to, the least
  width a stanza asks for, or the whole chapter's
  measure stated on the body; inline or stylesheet
  class, same cascade, each property cascading on
  its own) is carried as one bounded canonical
  length on the block — lengths converted
  approximately to em and clamped, a width or
  maximum to 8–60em or 15–100% of the column, a
  minimum to 0–32em or 0–100%, the reader further
  capping a width or minimum at the column it sits
  in so it cannot
  force horizontal overflow — and shown as that one
  declaration. None of them inherits and the
  reader has no container box, so a container's
  measure is stamped on each text block inside
  it, combined with the block's own (the narrower
  width, the tighter maximum, the larger minimum,
  percentages reckoned
  nominally against the reader's column and not
  compounded through nesting); a stated
  ``none``/``auto``/``initial``/``unset`` inside a
  constrained container does not widen the block
  past it, and ``inherit`` takes the enclosing
  constraint. Negative, unitless, viewport-unit,
  intrinsic-keyword (``fit-content`` and kin), and
  functional values state nothing; the logical
  ``inline-size``/``max-inline-size``/
  ``min-inline-size`` spellings are read as this same
  width family in horizontal writing and as the height
  family in vertical writing (the element's own stated
  ``writing-mode``, else the inherited one), cascading
  with the physical name in declaration order and
  bounded by the family they name, and a value on an
  inline element, an
  image, a scene break, or inside a table is not
  read. A stated CSS
  ``height``/``max-height``/``min-height`` (the exact
  height a book sets a sidebar or title block to, the
  most height a boxed panel asks for, the least height
  a panel asks for; inline or stylesheet class, same
  cascade, each property cascading on its own) is
  carried as one bounded canonical length on the
  block — lengths converted approximately to em and
  clamped, an exact height to 2–40em or 10–100%, a
  maximum to 6–80em or 15–100%, a minimum to 0–24em
  or 0–100% — and shown capped against the viewport:
  a stated exact height as a floor the block may grow
  past (never clipped or spilled), either floor capped
  at 60% of the viewport height so no book forces a
  screenful of blank space, a stated maximum capped
  at 80% of the viewport height with scrolling inside
  the panel. None of them inherits and the reader has
  no container box, so a container's constraint is
  stamped on each text block inside it, combined with
  the block's own (the narrower height, the tighter
  maximum, the larger minimum, percentages reckoned
  nominally against a 40em container height and not
  compounded through nesting); a stated
  ``none``/``auto``/``initial``/``unset`` inside a
  constrained container does not free the block from
  it, and ``inherit`` takes the enclosing constraint.
  Negative, unitless, viewport-unit, intrinsic-keyword
  (``fit-content`` and kin), and functional values
  state nothing; the logical ``block-size``/
  ``max-block-size``/``min-block-size`` spellings are
  read as this same height family in horizontal
  writing and as the width family in vertical writing,
  the same way, and a value on an inline element, an
  image, a scene break, or inside a table is not
  read. Multi-column
  layout done (2026-12-14): a stated CSS ``column-count``
  of 2, 3, or 4 (a stated 5-12 clamped to 4),
  ``column-width`` bucketed to a few fixed em steps, and
  the ``columns`` shorthand stating both (inline or
  stylesheet class, same cascade, each longhand
  cascading on its own, the shorthand resetting the
  longhand it omits), with a stated ``column-rule``
  between the columns (or its width/style/color
  longhands, the shorthand resetting the ones it
  omits) kept as a style at a bucketed
  ``thin``/``medium``/``thick`` width in the same kind
  and drawn in the reader's own text color — the
  stated color and length never kept, ``none``/
  ``hidden``, a zero width, or a transparent color
  showing no rule, and a rule stated without columns
  on the same element showing nothing, with a stated
  ``column-gap`` (or the column component of the
  ``gap`` shorthand) bucketed to a few fixed em steps
  and clamped in the same kind — ``normal`` the
  one-em step, a stated percentage reckoned against
  a nominal container width, the stated length never
  kept, a gap stated without columns showing
  nothing — and a stated ``column-span: all`` kept
  as the kind ``span``, so the heading or figure a
  book sets across every column reads at the full
  width between the column boxes it interrupts, a
  stated ``none`` resetting a stylesheet ``all`` on
  the same element — keep the
  reference work, newspaper,
  or index a book sets in columns in columns:
  consecutive blocks of one stated kind are shown inside
  one fixed multi-column box at the stated gap (the
  reader's two-em default when none is stated) and a
  least column width, so a narrow screen gives way to
  fewer, wider columns instead of squeezing. Column
  properties do not inherit — they apply to the block
  container, and the reader has no container box, so a
  container's kind is stamped on each block it holds,
  the innermost stated container winning and a nested
  ``1``/``auto`` not undoing an enclosing container's
  columns; a figure's or section's own kind is stamped
  on its blocks, a container around it stamps the group,
  and a cell's own kind rides the cell. A stated
  ``1``/``auto`` resets a stylesheet value on the same
  element; huge, negative, fractional, percentage,
  expression, url, and vendor-prefixed values, a value
  on an inline element, a row or row group, a block
  inside a cell, or the chapter's html/body are not
  read, and neither is a span stated on a cell, and
  no CSS text reaches the page. A stated
  CSS ``line-height`` (verse set close by class, a
  large-print chapter set open; inline or stylesheet class,
  same cascade; inherited from the html/body or a container,
  a stated ``normal`` or ordinary leading switching it off;
  absolute lengths, zero/negative values, and the ``font``
  shorthand not read) is kept as ``tight``/``loose`` on the
  block and shown at one fixed leading each way — the stated
  value itself is never kept. A stated block inset (a
  quotation, letter, or verse stanza set in from the margin
  by class, ``.quote { margin-left: 2em; margin-right: 2em; }``;
  a stated positive ``margin``/``padding`` on the inline
  sides, longhands and the ``margin``/``padding``/
  ``margin-inline``/``padding-inline`` shorthands expanded in
  declaration order, inline or stylesheet class, same
  cascade, the logical sides resolved against the block's
  stated direction) is kept as ``left``/``right``/``both`` on
  the block and shown at one fixed inset each way — the
  stated length itself is never kept. An inset does not
  inherit, but a container's margin shifts everything inside
  it, so a block carries the union of its containers' and
  its own insets and a stated zero inside an inset container
  does not pull it back to the margin; ``auto`` (centering
  against a width this reader does not read), ``calc()``, a
  unitless nonzero value, a negative padding, and an inset
  on an inline element, a table, or a cell are not read.
  The vertical sides of the same declarations are read
  too: a stated ``margin-top``/``margin-bottom`` (the gap
  before a section heading or after a verse stanza) and
  ``padding-top``/``padding-bottom`` (the breathing room
  inside a boxed aside), the logical
  ``margin-block-start``/``margin-block-end`` and
  ``padding-block-start``/``padding-block-end`` spellings
  as the top/bottom they name, and the ``margin``/
  ``padding`` and ``margin-block``/``padding-block``
  shorthands expanded in declaration order beside the
  inline sides, inline or stylesheet class, same
  cascade, each side kept as one bounded canonical
  length (a margin clamped to 0–6em or 0–20%, a padding
  to 0–4em or 0–15%) and shown at that length, never the
  book's CSS text. None of them inherits: a container's
  top spacing is stamped on the first text block inside
  it and its bottom spacing on the last — not on every
  block — combined with that block's own (the larger
  margin, as adjoining margins collapse; padding summed,
  capped), and the html/body spacing lands only before
  the first and after the last block. A stated zero,
  ``auto``, ``initial``, or ``unset`` resets its side to
  the reader's own spacing, winning its cascade, and
  ``inherit`` takes the enclosing container's spacing
  where that is stamped; a negative margin states no
  pull-up and resets the same way, a negative padding,
  ``calc()``/``var()``/``url()``, a viewport unit, a
  unitless nonzero value, and a value on an inline
  element, an image, a scene break, or inside a table
  are not read.
  A stated block shading (a sidebar, pull quote, or warning
  box set apart by a wash of color by class,
  ``.sidebar { background: #eee; }``; a stated
  ``background-color`` or a color/gradient in the
  ``background`` shorthand, which resets the color in
  declaration order, inline or stylesheet class, same
  cascade) is kept as one bit on the block and shown at one
  fixed shading — the stated color itself is never kept. A
  transparent, near-white, or almost-no-alpha wash is
  stated, not absent, and overrides a stylesheet shading;
  shading does not inherit, but a container's background
  shows behind everything inside it, so a block carries its
  containers' shading and a stated transparent inside a
  shaded container does not unshade it; the html/body page
  color, an image-only background, ``var()``, an
  unrecognized color word, and a wash on an inline element,
  a table, or a cell are not read.
  A stated block border (a sidebar, warning box, or pull
  quote set apart by a rule by class,
  ``.sidebar { border: 1px solid #999; }``, or a quotation
  ruled down one side; a stated ``border`` or its
  side/component longhands, inline or stylesheet class,
  same cascade) is kept as one bit on the block and shown
  as one fixed border — the stated width, style, color,
  and side themselves are never kept. A stated
  ``none``/``hidden`` style, zero width, or transparent
  color is stated, not absent, and overrides a stylesheet
  border, and a shorthand resets the components it does
  not state; a border does not inherit, but a container's
  box encloses everything inside it, so a block carries
  its containers' border (shown around each block, the
  reader having no container box to draw it on) and a
  stated ``border: none`` inside a bordered container does
  not remove the container's rule; the html/body page
  frame, images, ``var()``, an unrecognized token,
  and a border on an inline element, a table, or a cell
  are not read. A stated ``border-radius``, its four
  physical corner longhands, and its four logical
  corner longhands (``border-start-start-radius`` and
  kin, resolved to the physical corner the element's
  writing mode and direction give it — top-left in
  horizontal left-to-right text, top-right
  right-to-left or in ``vertical-rl`` — and cascading
  against that corner's physical name and the
  shorthand as one property, declaration order within
  a block or rule and specificity/source order between
  rules deciding between the two names) ride beside
  the border: each corner
  clamped to 0–3em or 0–50% per axis, the shorthand's
  one-to-four values and the slash form's elliptical
  corners expanded as CSS states them, corners
  cascading on their own in declaration order, a
  container's radius stamped on each block inside it
  combined by the rounder corner, a stated
  zero/``initial``/``unset`` resetting square and
  ``inherit`` taking the container's; a negative,
  unitless, functional, or viewport-unit value and a
  radius on the page frame, an inline element, a
  table, or a cell state nothing. A stated
  ``box-shadow`` rides beside them: one to three
  shadows read inline and from stylesheets under the
  same cascade, each reduced to bounded canonical
  lengths (offsets clamped to ±2em, blur to 0–2em,
  spread to ±1em) with an optional ``inset`` and an
  optional bounded colour, a container's shadow
  stamped on each block inside it with the nearest
  stated shadow winning whole, a stated
  ``none``/``initial``/``unset`` resetting it away
  and ``inherit`` taking the container's; a negative
  blur, a unitless nonzero length, a percentage, a
  functional or viewport-unit value, a fourth
  shadow, and a shadow on the page frame, an inline
  element, a table, or a cell state nothing. A stated
  ``outline`` rides beside them: the shorthand and its
  ``outline-width``/``outline-style``/
  ``outline-color`` longhands, with
  ``outline-offset`` beside them, read inline and from
  stylesheets under the same cascade, each component
  cascading on its own in declaration order — the
  shorthand resetting the components it omits and
  naming no offset — and reduced to a bounded
  canonical form (a ``thin``/``medium``/``thick``
  width or a length clamped to 0–0.5em, an
  allowlisted style, a bounded colour, an offset
  clamped to ±1em), a container's outline stamped on
  each block inside it with the nearest stated
  visible outline winning whole with its offset, a
  ``none`` style, a zero width, or a stated
  ``initial``/``unset`` resetting it away while
  winning its cascade and ``inherit`` taking the
  container's; a negative or unitless nonzero width,
  a percentage, a functional or viewport-unit value,
  an ``auto``/``invert`` style or colour, one invalid
  component, and an outline on the page frame, an
  inline element, a table, or a cell state nothing. A stated
  ``text-shadow`` rides beside them: one to three
  shadows read inline and from stylesheets under the
  same cascade, each reduced to bounded canonical
  lengths (offsets clamped to ±2em, blur to 0–2em;
  no spread and no ``inset``, either invalidating
  the declaration) with an optional bounded colour,
  a container's shadow stamped on each block inside
  it with the nearest stated shadow winning whole —
  how the property's inheritance reaches the words
  here, the shadow riding at block level as the box
  shadow does — a stated ``none``/``initial``/
  ``unset`` resetting it away and ``inherit`` taking
  the container's; a negative blur, a unitless
  nonzero length, a percentage, a functional or
  viewport-unit value, a fourth shadow, and a shadow
  on the page frame, an inline element, a table, or
  a cell state nothing, and printing stays
  shadowless. A stated
  ``filter`` rides beside them: one to three
  functions read inline and from stylesheets under
  the same cascade, each reduced to a bounded
  canonical form (``blur`` clamped to 0–0.5em,
  ``brightness``/``contrast``/``saturate`` to 0–2,
  ``grayscale``/``sepia``/``invert``/``opacity`` to
  0–1, ``hue-rotate`` to ±360deg, a percentage
  re-emitted as the number it means;
  ``drop-shadow()``, ``url()``, and any other
  function invalidating the declaration), a
  container's filter stamped on each block inside
  it with the nearest stated filter winning whole
  — the filter riding at block level as the
  shadows do — a stated ``none``/``initial``/
  ``unset`` resetting it away and ``inherit``
  taking the container's; a negative amount where
  CSS forbids one, a unitless blur, a functional
  or viewport-unit argument, a fourth function,
  and a filter on the page frame, an inline
  element, an image, a table, or a cell state
  nothing, and printing stays unfiltered. A stated
  ``transform`` rides beside them: one to three flat
  functions read inline and from stylesheets under
  the same cascade, each reduced to a bounded
  canonical form (``rotate`` clamped to ±45deg,
  ``scale`` to 0.5–2 with a stated equal pair
  re-emitted as the one factor it means,
  ``translate`` to ±2em in em-converted lengths;
  ``matrix()``, ``skew()``, ``perspective()``, the
  three-dimensional functions, ``url()``, ``var()``,
  ``calc()``, and any other function invalidating
  the declaration), a container's transform stamped
  on each block inside it with the nearest stated
  transform winning whole — the transform riding at
  block level as the filter does — a stated
  ``none``/``initial``/``unset`` resetting it away
  and ``inherit`` taking the container's; a
  non-degree angle, a percentage scale or length, a
  unitless nonzero length, a functional or
  viewport-unit argument, a fourth function, and a
  transform on the page frame, an inline element,
  an image, a table, or a cell state nothing, and
  printing stays untilted.
  A stated ``mix-blend-mode`` rides beside them: one
  canonical keyword from the fifteen blending keywords
  (``multiply``, ``screen``, ``overlay``, ``darken``,
  ``lighten``, ``color-dodge``, ``color-burn``,
  ``hard-light``, ``soft-light``, ``difference``,
  ``exclusion``, ``hue``, ``saturation``, ``color``, and
  ``luminosity``) read inline and from stylesheets under
  the same cascade, a container's blend mode stamped on
  each block inside it with the nearest stated blend mode
  winning whole — the blend mode riding at block level as
  the transform does — a stated
  ``normal``/``initial``/``unset`` resetting it away and
  ``inherit`` taking the container's; ``none`` is not a
  value of this property, so it states nothing, and the
  newer compositing keywords, ``url()``, ``var()``,
  ``calc()``, any other value, and a blend mode on the
  page frame, an inline element, an image, a table, or a
  cell state nothing either; the blend is against whatever
  the reader shows beneath the block, so a book's backdrop
  is not reproduced exactly, and printing stays unblended.
  A stated ``background-blend-mode`` rides beside them: one
  canonical comma-separated list of one to three keywords
  (the fifteen blending keywords, with ``normal`` allowed
  per layer beside blended ones) read inline and from
  stylesheets under the same cascade, a container's
  background blend mode stamped on each block inside it
  with the nearest stated list winning whole — the
  background blend mode riding at block level as the blend
  mode does — a stated all-``normal`` list/``initial``/
  ``unset`` resetting it away and ``inherit`` taking the
  container's; ``none`` is not a value of this property, so
  it states nothing, and the newer compositing keywords,
  ``url()``, ``var()``, ``calc()``, an empty layer, a fourth
  layer, any other value, and a background blend mode on
  the page frame, an inline element, an image, a table, or
  a cell state nothing either, one invalid layer
  invalidating the whole declaration; the blend only shows
  where the book also states layered backgrounds the reader
  carries, and printing stays unblended.
  A stated ``isolation`` rides beside them: the one
  canonical keyword ``isolate`` (the only visible stated
  value, the stacking group a book wraps around a blended
  note box so its descendants blend only with each other)
  read inline and from stylesheets under the same cascade,
  a container's isolation stamped on each block inside it
  with the nearest stated isolation winning whole — the
  isolation riding at block level as the blend modes do —
  a stated ``auto``/``initial``/``unset`` resetting it away
  and ``inherit`` taking the container's; ``none`` is not a
  value of this property, so it states nothing, and
  ``url()``, ``var()``, ``calc()``, any other value, and an
  isolation on the page frame, an inline element, an image,
  a table, or a cell state nothing either; the group only
  shows where descendants blend or stack against each
  other, so an isolation on a plain block changes nothing
  visible, and printing stays ungrouped.
  A stated ``overflow`` rides beside it, with its
  ``overflow-x``/``overflow-y`` longhands: one canonical
  keyword, or two — the horizontal and vertical keywords,
  each ``visible``/``hidden``/``clip``/``scroll``/``auto``,
  two equal keywords riding as the one they name (the
  clipped note box a book bounds so its contents do not
  spill, the scrolling panel it lets the reader move
  through) read inline and from stylesheets under the same
  cascade as one property family — the shorthand stating
  both axes, a longhand its one axis, the other keeping
  its initial ``visible`` where nothing states it,
  declaration order, specificity, source order, and
  ``!important`` deciding each axis under either name — a
  container's overflow stamped on each block inside it with
  the nearest stated overflow winning whole — the overflow
  riding at block level as the isolation does — a stated
  all-``visible``/``initial``/``unset`` resetting it away, a
  longhand reset winning its axis beside the other axis's
  keyword, and ``inherit`` taking the container's, a
  longhand ``inherit`` only its axis of it; ``none`` is not
  a value of this property, so it states nothing, and
  ``url()``, ``var()``, ``calc()``, more than two keywords
  in the shorthand, more than one in a longhand, any other
  value, and an overflow on the page frame, an inline
  element, an image, a table, or a cell state nothing
  either; a stated ``hidden``/``clip`` can hide text
  visually where the box bounds it, but the words stay in
  the page and in search, a stated ``visible`` axis beside
  a stated other axis rides as stated with the browser's
  computed-value adjustment of such a pair not modeled, and
  printing resets it. Overflow longhands done
  (2026-12-15, `tests/test_epub_css_overflow_longhands.py`):
  the ``overflow-x``/``overflow-y`` longhands the shorthand
  slice left unread now cascade with it axis by axis, in
  the XHTML and HTML-fallback paths alike.
  A stated ``scroll-behavior`` rides beside it: the one
  canonical keyword ``smooth`` (the only stated value
  that changes anything, the scrolling panel a book asks
  to glide to a linked passage inside it instead of
  jumping) read inline and from stylesheets under the
  same cascade, a container's scroll behaviour stamped
  on each block inside it with the nearest stated scroll
  behaviour winning whole — the scroll behaviour riding
  at block level as the isolation does — a stated
  ``auto``/``initial``/``unset`` resetting it away and
  ``inherit`` taking the container's; ``none`` is not a
  value of this property, so it states nothing, and
  ``url()``, ``var()``, ``calc()``, any other value, and
  a scroll behaviour on the page frame, an inline
  element, an image, a table, or a cell state nothing
  either; the glide only shows where the block is a
  scroll container — a stated ``overflow: scroll`` or
  ``auto`` whose contents exceed its box — so a scroll
  behaviour on a plain block changes nothing visible, a
  reader's reduced-motion preference stays the browser's
  and the user's setting, not modeled or overridden, and
  printing resets it.
  A stated ``overscroll-behavior`` rides beside it, with
  its ``overscroll-behavior-x``/``overscroll-behavior-y``
  longhands: the canonical keyword or pair — each axis
  ``auto``, ``contain``, or ``none``, the scrolling panel
  a book asks to keep its scroll to itself at its edge
  instead of chaining the gesture to the page around it —
  read inline and from stylesheets as one property family
  under the same cascade, each axis on its own, a
  container's overscroll behaviour stamped on each block
  inside it with the nearest stated overscroll behaviour
  winning whole — the overscroll behaviour riding at
  block level as the isolation does — a stated all-``auto``
  value, ``initial``, or ``unset`` resetting it away, a
  longhand reset winning its axis beside the other axis's
  keyword, and ``inherit`` taking the container's, a
  longhand ``inherit`` only its axis of it; ``smooth`` is
  not a value of this property, so it states nothing, and
  ``url()``, ``var()``, ``calc()``, more than two keywords
  in the shorthand, more than one in a longhand, any other
  value, and an overscroll behaviour on the page frame, an
  inline element, an image, a table, or a cell state
  nothing either; the containment only shows where the
  block is a scroll container — a stated ``overflow:
  scroll`` or ``auto`` whose contents exceed its box — so
  an overscroll behaviour on a plain block changes nothing
  visible, and printing resets it.
  A stated ``scroll-snap-type`` rides beside it:
  the canonical axis-and-strictness pair — ``x``,
  ``y``, ``both``, ``block``, or ``inline`` with
  ``mandatory`` or ``proximity`` always beside it,
  a bare axis riding with the ``proximity`` it
  states, the scrolling panel or carousel a book
  asks to settle on its snap positions instead of
  stopping between them — read inline and from
  stylesheets under the same cascade, a container's
  scroll snap type stamped on each block inside it
  with the nearest stated scroll snap type winning
  whole — the scroll snap type riding at block
  level as the isolation does — a stated ``none``,
  ``initial``, or ``unset`` resetting it away, and
  ``inherit`` taking the container's; a strictness
  alone, an axis twice, a strictness before its
  axis, ``none`` beside a strictness, more than two
  keywords, ``revert``, ``url()``, ``var()``,
  ``calc()``, any other value, and a scroll snap
  type on the page frame, an inline element, an
  image, a table, or a cell state nothing either;
  the snap positions of its contents are read
  beside it (``scroll-snap-align``,
  ``scroll-snap-stop``, ``scroll-margin``, and
  ``scroll-padding`` below; their kin are not)
  — so the snapping only shows
  where the block is a scroll container — a stated
  ``overflow: scroll`` or ``auto`` whose contents
  exceed its box — so a scroll snap type on a plain
  block changes nothing visible, and printing
  resets it.
  A stated ``scroll-snap-align`` rides beside it:
  the canonical keyword or keyword pair —
  ``start``, ``end``, or ``center`` once for both
  axes or twice for the block axis then the
  inline axis, ``none`` allowed beside a stated
  alignment for the axis that snaps nowhere,
  where a panel or page inside a snapping
  carousel asks the scroll to settle — read
  inline and from stylesheets under the same
  cascade, a container's alignment stamped on
  each block inside it with the nearest stated
  alignment winning whole — the alignment riding
  at block level as the scroll snap type does —
  a stated ``none``, ``initial``, or ``unset``
  resetting it away, and ``inherit`` taking the
  container's; more than two keywords,
  ``revert``, ``url()``, ``var()``, ``calc()``,
  any other value, and an alignment on the page
  frame, an inline element, an image, a table,
  or a cell state nothing either; the alignment
  only shows where the block sits inside a
  scroll container that states a scroll snap
  type, so an alignment on a plain block changes
  nothing visible, and printing resets it.
  A stated ``scroll-snap-stop`` rides beside it:
  the canonical keyword ``always``, where a panel
  or page inside a snapping carousel asks a fast
  flick to stop at it instead of skipping over
  it — read inline and from stylesheets under
  the same cascade, a container's stop stamped
  on each block inside it with the nearest
  stated stop winning whole — the stop riding at
  block level as the scroll snap alignment does
  — a stated ``normal`` (the initial value),
  ``initial``, or ``unset`` resetting it away,
  and ``inherit`` taking the container's;
  ``none``, more than one keyword, ``revert``,
  ``url()``, ``var()``, ``calc()``, any other
  value, and a stop on the page frame, an inline
  element, an image, a table, or a cell state
  nothing either; the stop only shows where the
  block sits inside a scroll container that
  states a scroll snap type and the block states
  a scroll snap alignment, so a stop on a plain
  block changes nothing visible, and printing
  resets it.
  A stated ``scroll-margin`` and its
  ``scroll-margin-top``/``-right``/``-bottom``/
  ``-left`` longhands ride beside it:
  one to four canonical lengths in em, each
  clamped to 0–6em and collapsed as CSS
  collapses the shorthand, where a panel, page,
  or anchored heading asks to keep clear space
  around itself when it is scrolled or snapped
  into view instead of landing flush against
  the edge of its scroll container or under a
  fixed header — read inline and from
  stylesheets under the same cascade, each side
  cascading on its own — the shorthand stating
  all four sides, a longhand its one side, the
  other sides keeping their initial zero where
  nothing states them, declaration order and
  ``!important`` deciding per side — a
  container's margin stamped on each block
  inside it with the nearest stated margin
  winning whole — the margin riding at block
  level as the scroll snap stop does — a stated
  all-zero margin (the initial value),
  ``initial``, or ``unset`` resetting it away,
  a longhand reset winning its side beside the
  other sides' stated lengths, and ``inherit``
  taking the container's, a longhand's only its
  side of it; a percentage component (not a
  scroll margin value in CSS), a negative or
  unitless nonzero length, more than four
  components, a keyword component, ``auto``,
  ``none``, ``revert``, ``url()``, ``var()``,
  ``calc()``, any other value, and a margin on
  the page frame, an inline element, an image,
  a table, or a cell state nothing either, and
  more than one component in a longhand states
  nothing the same way; the margin only shows
  where the
  block is scrolled or snapped into view, so a margin
  on a plain block changes nothing visible at
  rest, and printing resets it.
  A stated ``scroll-padding`` and its
  ``scroll-padding-top``/``-right``/``-bottom``/
  ``-left`` longhands ride beside it:
  one to four canonical components collapsed as
  CSS collapses the shorthand — lengths in em
  each clamped to 0–6em, percentages kept as a
  percentage of the scroll container each
  clamped to 0–100%, an ``auto`` side beside
  stated sides collapsing to the zero it asks
  for — where a scrolling panel or carousel
  asks to keep clear space inside its own edges
  when its contents are scrolled or snapped
  into view instead of landing flush against
  the edge or under a fixed header inside the
  panel — read inline and from stylesheets
  under the same cascade, each side cascading
  on its own (the shorthand stating all four
  sides, a longhand its one side, the other
  sides keeping their initial ``auto`` where
  nothing states them, declaration order and
  ``!important`` deciding per side), a
  container's padding
  stamped on each block inside it with the
  nearest stated padding winning whole — the
  padding riding at block level as the scroll
  margin does — a stated all-``auto`` or
  all-zero padding (the initial value),
  ``initial``, or ``unset`` resetting it away,
  a longhand reset winning its side beside the
  other sides' stated components, and
  ``inherit`` — the shorthand's or one
  longhand's — taking the container's padding,
  or that side of it; a
  negative or unitless nonzero component, more
  than four components, any other keyword
  component, ``none``, ``revert``, ``url()``,
  ``var()``, ``calc()``, any other value, and a
  padding on the page frame, an inline element,
  an image, a table, or a cell state nothing
  either, and more than one component in a
  longhand states nothing the same way; the
  padding only
  shows where the block is itself a scroll
  container and its contents are scrolled or
  snapped into view, so a padding on a plain
  block changes nothing visible at rest, and
  printing resets it.
  A stated ``scrollbar-width`` rides beside it:
  the canonical keyword ``thin`` or ``none`` —
  how wide a scrolling panel or code block
  asks its scrollbar to be, a slim bar or
  none at all where the book hides it — read
  inline and from stylesheets under the same
  cascade, a container's width stamped on
  each block inside it with the nearest
  stated width winning whole — the width
  riding at block level as the scroll
  padding does — a stated ``auto`` (the
  initial value) or ``initial`` resetting it
  away, and ``inherit`` — or ``unset``,
  which states the same for an inherited
  property — taking the container's width; a
  length, more than one keyword, ``revert``,
  ``url()``, ``var()``, ``calc()``, any other
  value, and a width on the page frame, an
  inline element, an image, a table, or a
  cell state nothing either; the width only
  shows where the block is itself a scroll
  container, a stated ``overflow: scroll``
  or ``auto`` whose contents exceed its box,
  so a width on a plain block changes
  nothing visible and ``none`` hides the bar
  only there, never the words, and printing
  resets it.
  A stated ``scrollbar-color`` rides beside
  the width: two canonical colours (thumb
  then track — allowlisted named,
  ``transparent``, ``currentcolor``, or
  lowercase ``#rrggbb``) read inline and
  from stylesheets under the same cascade,
  a container's pair stamped on each block
  inside it with the nearest stated pair
  winning whole, a stated ``auto`` (the
  initial value) or ``initial`` resetting
  it away, and ``inherit``/``unset`` taking
  the container's pair; one or three
  colours, functional/system colours, alpha
  hex, ``revert``, any other value, and
  colours on the page frame, an inline
  element, an image, a table, or a cell
  state nothing either; the colours only
  show where the block is itself a scroll
  container, so colours on a plain block
  change nothing visible and never hide the
  words, and printing resets them.
  A stated ``scrollbar-gutter`` rides beside
  the colours: the canonical ``stable`` or
  ``stable both-edges`` — the reserved
  scrollbar space a scrolling panel or code
  block asks for, so its words do not shift
  when the bar appears — read inline and
  from stylesheets under the same cascade,
  a container's gutter stamped on each
  block inside it with the nearest stated
  gutter winning whole, although the
  property does not inherit in a browser
  (the gutter riding at block level as the
  overflow does), a stated ``auto`` (the
  initial value), ``initial``, or ``unset``
  resetting it away, and ``inherit``
  taking the container's gutter;
  ``both-edges`` alone, ``stable`` twice,
  ``auto`` beside another keyword, a
  length, ``revert``, ``url()``, ``var()``,
  ``calc()``, any other value, and a gutter
  on the page frame, an inline element, an
  image, a table, or a cell state nothing
  either; the gutter only shows where the
  block is itself a scroll container, a
  stated ``overflow: scroll`` or ``auto``
  whose contents exceed its box, so a
  gutter on a plain block changes nothing
  visible and it only ever reserves space
  beside the words, never hides them, and
  printing resets it.
  A stated ``cursor`` rides beside the
  gutter: the canonical keyword — the
  pointer shape over an interactive panel
  or figure, the pointing hand, the
  ``zoom-in`` magnifier, the ``help``
  question mark — read inline and from
  stylesheets under the same cascade, a
  container's pointer stamped on each
  block inside it with the nearest stated
  pointer winning whole, as the property
  inherits in a browser, a stated ``auto``
  (the initial value) or ``initial``
  resetting it away, and ``inherit`` or
  ``unset`` taking the container's
  pointer; a custom cursor image
  ``url(...)`` with or without a fallback
  keyword, two keywords, a length,
  ``revert``, ``var()``, ``calc()``, any
  other value, and a pointer on the page
  frame, an inline element, an image, a
  table, or a cell state nothing either
  and fetch nothing; the pointer only
  changes its shape over the words, never
  hides or moves them, and printing
  resets it.
  A stated ``user-select`` rides beside the
  pointer: the canonical keyword — whether
  the reader may select a block's words at
  all, ``none`` over a control label,
  ``all`` where one click takes a whole
  code line, ``contain`` where a selection
  stays inside the block, ``text`` where
  the book insists its words stay
  selectable — read inline and from
  stylesheets under the same cascade, a
  container's selection stamped on each
  block inside it with the nearest stated
  selection winning whole, although the
  property does not inherit in a browser,
  since its ``auto`` value still resolves
  against a ``none`` or ``all`` parent, a
  stated ``auto`` (the initial value),
  ``initial``, or ``unset`` resetting it
  away — ``unset`` stating the initial
  value for a property that does not
  inherit — ``inherit`` taking the
  container's selection, and a block's own
  ``text`` escaping a ``none`` container
  whole; a ``url()``, two keywords, a
  length, ``revert``, ``var()``,
  ``calc()``, a vendor-prefixed spelling,
  any other value, and a selection on the
  page frame, an inline element, an image,
  a table, or a cell state nothing either
  and fetch nothing; a stated ``none``
  only stops the words being selected in
  the reader — they stay on the page and
  in search, and the reader's own controls
  outside the block are unaffected — and
  printing resets it to ``auto`` so
  printed words stay selectable and
  copyable.
  A stated ``touch-action`` rides beside
  the selection: its canonical form —
  which gestures the browser itself
  handles over a block and which are left
  to the page, ``none`` over a panel that
  handles its own dragging,
  ``manipulation`` where panning and
  pinch-zoom stay but double-tap zoom
  goes, ``pan-x``/``pan-y`` and their
  one-direction kin where only one axis
  scrolls, ``pinch-zoom`` where only the
  pinch zooms — read inline and from
  stylesheets under the same cascade,
  ``auto``, ``none``, and
  ``manipulation`` each standing alone,
  the pan and pinch keywords combining
  with at most one x pan and one y pan
  beside an optional ``pinch-zoom`` and
  riding in canonical order, a
  container's touch action stamped on
  each block inside it with the nearest
  stated value winning whole, although
  the property does not inherit in a
  browser, a stated ``auto`` (the initial
  value), ``initial``, or ``unset``
  resetting it away — ``unset`` stating
  the initial value for a property that
  does not inherit — ``inherit`` taking
  the container's touch action, and a
  block's own value escaping a ``none``
  container whole; a ``url()``, a
  duplicate or conflicting pan such as
  ``pan-x pan-left``, a standalone
  keyword beside another, a length,
  ``revert``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other
  value, and a touch action on the page
  frame, an inline element, an image, a
  table, or a cell state nothing either
  and fetch nothing; a stated ``none``
  only changes which gestures the browser
  handles over that block in the reader —
  the words stay on the page and in
  search, and the reader's own controls
  outside the block are unaffected — and
  printing resets it to ``auto``.
  A stated ``font-feature-settings`` rides
  beside the touch action: its canonical form —
  the low-level OpenType switches a book flips
  in the font itself, ``"smcp"`` small capitals
  for a chapter opening, ``"onum"`` old-style
  figures in prose, ``"tnum"`` tabular figures
  in a column of numbers, ``"frac"`` fractions,
  ``"liga"``/``"kern"`` ligatures and kerning on
  or off — read inline and from stylesheets
  under the same cascade, at most sixteen
  settings, each a quoted four-character tag of
  ASCII letters and digits, lowercased, beside
  the integer it is set to (a bare tag or ``on``
  is 1, ``off`` is 0, a stated integer from 0 to
  100 rides as stated), sorted by tag with a
  repeated tag keeping its last stated value, a
  container's settings stamped on each block
  inside it with the nearest stated list winning
  whole, the property inheriting in a browser, a
  stated ``normal`` (the initial value) or
  ``initial`` resetting them away,
  ``inherit``/``unset`` taking the container's
  settings — ``unset`` stating the inherited
  value for a property that inherits — and a
  block's own list escaping the container's
  whole; an unquoted or wrong-length tag, an
  empty list or trailing comma, a negative,
  fractional, or over-100 number, more than
  sixteen settings, ``url()``, ``revert``,
  ``var()``, ``calc()``, a vendor-prefixed
  spelling, any other value, and settings on the
  page frame, an inline element, an image, a
  table, or a cell state nothing either and
  fetch nothing; the settings only change which
  glyphs the reader's font shows for that block
  — the words stay on the page and in search,
  and the reader's own controls outside the
  block are unaffected — and printing resets
  them to ``normal``.
  A stated ``font-variation-settings`` rides
  beside the feature settings: its canonical form —
  the named axes of a variable font a book sets
  for a passage, ``"wght"`` weight, ``"wdth"``
  width, ``"opsz"`` optical size, ``"slnt"``
  slant, or a custom axis such as ``"GRAD"``
  grade — read inline and from stylesheets
  under the same cascade, at most sixteen
  axes, each a quoted four-character tag of
  printable ASCII with its case preserved (a
  registered axis is lowercase, a custom one
  uppercase, and the two are different axes)
  beside the finite number it is set to,
  bounded to -10000 to 10000 and written
  plainly with no exponent and no trailing
  zeros, sorted by tag with a repeated tag
  keeping its last stated value, a
  container's settings stamped on each block
  inside it with the nearest stated list winning
  whole, a stated ``normal`` (the initial value),
  ``initial``, or ``unset`` resetting them away,
  ``inherit`` taking the container's
  settings, and a block's own list escaping the
  container's whole; an unquoted or wrong-length
  tag, a tag carrying a quote, a backslash, or a
  control character, a missing, non-finite, or
  out-of-bounds number, an empty list or trailing
  comma, more than sixteen axes, ``url()``,
  ``revert``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other value, and
  settings on the page frame, an inline element,
  an image, a table, or a cell state nothing
  either and fetch nothing; the settings only
  change which glyphs the reader's font shows
  for that block — the words stay on the page
  and in search, and the reader's own controls
  outside the block are unaffected — and
  printing resets them to ``normal``.
  A stated ``font-language-override`` rides
  beside the variation settings: its canonical
  form — the OpenType language system a book
  asks the font to use for a passage instead of
  the one its language would pick, ``"TRK"`` so
  a Turkish passage gets its dotted and dotless
  i forms, ``"SRB"`` for Serbian Cyrillic letter
  shapes, ``"AZE"`` for Azerbaijani — read
  inline and from stylesheets under the same
  cascade, one quoted tag of one to eight ASCII
  letters and digits, uppercased however the
  book cased it (registered OpenType language
  tags are uppercase) with the padding spaces a
  registered tag is stated with (``"TRK "``)
  trimmed away, a container's override stamped
  on each block inside it with the nearest
  stated tag winning whole, a stated ``normal``
  (the initial value) or ``initial`` resetting
  it away, ``inherit`` and ``unset`` taking the
  container's override (the property inherits),
  and a block's own tag escaping the
  container's whole; an unquoted or empty tag,
  a tag over eight characters or with a space
  inside it, a quote, a backslash escape, or a
  non-ASCII character in it, more than one
  string, ``url()``, ``revert``, ``var()``,
  ``calc()``, a vendor-prefixed spelling, any
  other value, and an override on the page
  frame, an inline element, an image, a table,
  or a cell state nothing either and fetch
  nothing; the override only changes which
  glyphs the reader's font shows for that
  block — the words stay on the page and in
  search, and the reader's own controls outside
  the block are unaffected — and printing
  resets it to ``normal``.
  A stated ``font-kerning`` on a boxed block rides beside
  the language override: its canonical form — whether the
  font's own kerning pairs, the tighter fit of an ``AV``
  or a ``To``, shape the block's words, ``normal`` asking
  for them and ``none`` switching them off for a passage
  set letter by letter — read inline and from stylesheets
  under the same cascade, the one keyword lowercased
  however the book cased it, a container's kerning
  stamped on each block inside it with the nearest stated
  keyword winning whole, a stated ``auto`` (the initial
  value, the reader letting the font decide) or
  ``initial`` resetting it away, ``inherit`` and
  ``unset`` taking the container's kerning (the property
  inherits), and a block's own keyword escaping the
  container's whole; two keywords, a length, a quoted
  keyword, a backslash escape, ``url()``, ``revert``,
  ``var()``, ``calc()``, a vendor-prefixed spelling, any
  other value, and kerning on the page frame, an image, a
  table, or a cell stamp no block either and fetch
  nothing — a run inside the block still carries its own
  stated kerning, as runs always have; the kerning only
  changes how closely the reader's font fits that block's
  letters — the words stay on the page and in search, and
  the reader's own controls outside the block are
  unaffected — and printing resets it to ``auto``.
  A stated ``box-decoration-break`` on a boxed
  block rides beside the isolation: its canonical
  form — how a boxed note's border, padding,
  background, radius, and shadow behave where its
  box breaks across lines, columns, or pages,
  ``clone`` wrapping every fragment in the full
  decoration, as a callout split over two pages
  keeps its frame on both halves — read inline and
  from stylesheets under the same cascade, the one
  keyword lowercased however the book cased it, a
  container's break behaviour stamped on each block
  inside it with the nearest stated keyword winning
  whole, a stated ``slice`` (the initial value, the
  decoration cut at the break as if the box were
  whole) or ``initial``/``unset`` resetting it
  away, ``inherit`` taking the container's break
  behaviour, and a block's own keyword escaping the
  container's whole; ``auto`` and ``none`` (not
  values of this property), two keywords, a quoted
  keyword, a backslash escape, ``url()``,
  ``revert``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other value, and a
  break behaviour on the page frame, an inline
  element, an image, a table, or a cell stamp no
  block either and fetch nothing — the break
  behaviour rides at block level as the isolation
  does, so a ``clone`` stated for one highlighted
  phrase inside a paragraph does not ride; the
  keyword only shows where the block's decoration
  breaks, so a ``clone`` on a plain unboxed block
  changes nothing visible — the words stay on the
  page and in search, and the reader's own controls
  outside the block are unaffected — and printing
  resets it to ``slice``.
  A stated ``hyphenate-character`` on a text
  block rides beside the box decoration break:
  its canonical form — the mark shown where a
  word breaks across lines, a book in a
  language or house style that breaks with
  ``'—'``, ``'='``, or ``'·'`` instead of the
  usual hyphen — read inline and from
  stylesheets under the same cascade, a quoted
  string of one to three punctuation or symbol
  characters, a container's mark stamped on
  each block inside it with the nearest stated
  mark winning whole, a stated ``auto`` (the
  initial value, the mark left to the reader)
  or ``initial``/``unset`` resetting it away,
  ``inherit`` taking the container's mark, and
  a block's own mark escaping the container's
  whole; ``none`` and ``normal`` (not values
  of this property), an unquoted mark, a
  quoted word, a longer string, a backslash
  escape, ``url()``, ``revert``, ``var()``,
  ``calc()``, a vendor-prefixed spelling, any
  other value, and a mark on the page frame,
  an inline element, an image, a table, or a
  cell stamp no block either and fetch nothing
  — the mark rides at block level as the font
  kerning does, so a mark stated for one phrase
  inside a paragraph does not ride; the mark
  only shows where a word actually breaks —
  the words stay on the page and in search, and
  the reader's own controls outside the block
  are unaffected — and printing resets it to
  ``auto``.
  A stated ``initial-letter`` on a text
  block rides beside the hyphenation
  character: its canonical form — the
  drop cap a chapter opening sets, the
  first letter sized to span three lines
  and sunk two, ``initial-letter: 3 2``,
  or raised clear of the text beside
  it — read inline and from stylesheets
  under the same cascade, a plain
  decimal size above zero and at most
  ten, optionally followed by an
  integer sink of one to ten, a
  container's size stamped on each
  block inside it with the nearest
  stated size winning whole, a stated
  ``normal`` (the initial value, the
  first letter at the text's own size)
  or ``initial``/``unset`` resetting it
  away, ``inherit`` taking the
  container's size, and a block's own
  size escaping the container's whole;
  ``none`` and ``auto`` (not values of
  this property), a zero, negative, or
  over-ten size, a non-integer or
  out-of-range sink, a third value, a
  signed, exponent, or leading-dot
  spelling, a quoted value, a backslash
  escape, ``url()``, ``revert``,
  ``var()``, ``calc()``, a
  vendor-prefixed spelling, a
  ``::first-letter`` rule alone, any
  other value, and a size on the page
  frame, an inline element, an image, a
  table, or a cell stamp no block
  either and fetch nothing — the size
  rides at block level as the box
  decoration break does, so a size
  stated for one opening paragraph
  through a container sizes every block
  inside it; the size only ever sizes a
  first letter the book itself marks —
  no letter is invented, moved, or
  taken from the text, and where the
  browser does not support the
  property the block reads plain — the
  words stay on the page and in search,
  and the reader's own controls outside
  the block are unaffected — and
  printing resets it to ``normal``.
  A stated ``text-box-trim`` on a text
  block rides beside the initial
  letter: the one canonical keyword —
  the flush leading a heading or a
  caption is set with, the extra
  half-leading space above the first
  line and below the last trimmed
  away, ``text-box-trim: trim-both``,
  or at one end only,
  ``trim-start``/``trim-end`` — read
  inline and from stylesheets under
  the same cascade, a container's trim
  stamped on each block inside it with
  the nearest stated keyword winning
  whole, a stated ``none`` (the
  initial value, the line box keeping
  its full leading) or
  ``initial``/``unset`` resetting it
  away, ``inherit`` taking the
  container's trim, and a block's own
  trim escaping the container's whole;
  ``auto`` and ``normal`` (not values
  of this property), ``trim`` alone, a
  second keyword, a quoted value, a
  backslash escape, ``url()``,
  ``revert``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other
  value, and a trim on the page frame,
  an inline element, an image, a
  table, or a cell stamp no block
  either and fetch nothing — the trim
  rides at block level as the initial
  letter does, so a trim stated for one
  container trims every block inside
  it rather than only its first and
  last; the trim only ever takes
  leading space away — no word is
  moved, hidden, or taken from the
  text, and where the browser does not
  support the property the block reads
  with its full leading — the words
  stay on the page and in search, and
  the reader's own controls outside
  the block are unaffected — and
  printing resets it to ``none``.
  A stated ``text-box-edge`` on a text block
  rides beside the text box trim: the
  canonical form — the edge a trimmed heading
  or caption aligns to, the cap height above
  and the alphabetic baseline below, ``text-
  box-edge: cap alphabetic``, one keyword
  naming both edges or two naming the over
  edge then the under, two equal keywords
  riding as the one they name — read inline
  and from stylesheets under the same cascade,
  a container's edge stamped on each block
  inside it with the nearest stated edge
  winning whole, a stated ``auto`` (the
  initial value, the browser choosing the
  edge) or ``initial``/``unset`` resetting it
  away, ``inherit`` taking the container's
  edge, and a block's own edge escaping the
  container's whole; ``none`` and ``normal``
  (not values of this property), ``auto``
  beside a keyword, a third keyword, a quoted
  value, a backslash escape, ``url()``,
  ``revert``, ``var()``, ``calc()``, a vendor-
  prefixed spelling, any other value, and an edge on
  the page frame, an inline element, an image,
  a table, or a cell stamp no block either and
  fetch nothing — the edge rides at block
  level as the trim does, so an edge stated
  for one container edges every block inside
  it rather than only its first and last; the
  edge only ever chooses where a trim aligns —
  no word is moved, hidden, or taken from the
  text, and where the browser does not support
  the property (or no trim is stated) the
  block reads as before — the words stay on
  the page and in search, and the reader's own
  controls outside the block are unaffected —
  and printing resets it to ``auto``.
  The ``text-box`` shorthand naming the
  trim and the edges together
  (``text-box: trim-both cap alphabetic``)
  is read beside the longhands, inline and
  from stylesheets, expanded in declaration
  order with a longhand it omits reset to
  its initial value, so a later shorthand
  overrides an earlier longhand on both and
  a later longhand overrides the
  shorthand's beside it; two trim keywords,
  a third edge keyword, ``auto`` beside an
  edge keyword, or a global keyword beside
  another state nothing.
  A stated ``margin-trim`` on a text
  block rides beside the text box trim:
  the canonical combination — the trimmed
  child margins a boxed aside is set with,
  the first child's top margin and the
  last child's bottom margin trimmed where
  they meet the container's edges,
  ``margin-trim: block-start block-end``,
  or at the inline edges,
  ``inline-start``/``inline-end``, any
  combination of the four each at most
  once, single-spaced in block-start,
  block-end, inline-start, inline-end
  order however the book stated them —
  read inline and from stylesheets under
  the same cascade, a container's trim
  stamped on each block inside it with the
  nearest stated combination winning
  whole, a stated ``none`` (the initial
  value, child margins standing as stated)
  or ``initial``/``unset`` resetting it
  away, ``inherit`` taking the container's
  trim, and a block's own trim escaping
  the container's whole;
  ``auto``, ``normal``, and ``revert`` (not
  values of this property), a repeated
  token, ``none`` beside another token, a
  quoted value, a backslash escape,
  ``url()``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other
  value, and a trim on the page frame, an
  inline element, an image, a scene break,
  a table, or a cell stamp no block either
  and fetch nothing — the trim rides at
  block level as the text box trim does, so
  a trim stated for one container rides
  every block inside it rather than only
  its edge children; the trim only ever
  takes child margin space away at the
  container's edges — no word is moved,
  hidden, or taken from the text, and where
  the browser does not support the property
  the block reads with its margins standing
  — the words stay on the page and in
  search, and the reader's own controls
  outside the block are unaffected — and
  printing resets it to ``none``.
  A stated ``initial-letter-align`` on a text
  block rides beside the initial letter:
  the one canonical keyword — how the drop
  cap a chapter opening sets aligns against
  the text beside it, ``alphabetic`` on the
  alphabetic baseline, ``hanging`` on the
  hanging baseline, ``ideographic`` on the
  ideographic baseline,
  ``initial-letter-align: hanging`` beside
  the ``initial-letter`` size it aligns —
  read inline and from stylesheets under
  the same cascade, a container's alignment
  stamped on each block inside it with the
  nearest stated keyword winning
  whole, a stated ``auto`` (the initial
  value, the alignment chosen from the
  script of the letter itself)
  or ``initial``/``unset`` resetting it
  away, ``inherit`` taking the container's
  alignment, and a block's own alignment
  escaping the container's whole;
  ``normal``, ``none``, and ``revert`` (not
  values of this property), a second
  keyword, a quoted value, a backslash
  escape, ``url()``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other
  value, and an alignment on the page frame, an
  inline element, an image, a scene break,
  a table, or a cell stamp no block either
  and fetch nothing — the alignment rides at
  block level as the initial letter does, so
  an alignment stated for one container rides
  every block inside it, and an ``auto``
  reset meant to realign one block inside an
  aligned container does not ride; the
  alignment only ever aligns a first letter
  the book itself marks — no letter is
  invented, moved, or taken from the text,
  and where the browser does not support the
  property the block reads at the automatic
  alignment — the words stay on the page and in
  search, and the reader's own controls
  outside the block are unaffected — and
  printing resets it to ``auto``.
  A stated ``font-palette`` on a text block
  rides beside the margin trim: the one
  canonical keyword — which palette of a
  colour font a passage is drawn with,
  ``light`` or ``dark`` for the font's own
  light or dark palette, or a custom palette
  name the book states, ``font-palette:
  --my-palette`` — read inline and from
  stylesheets under the same cascade,
  reduced to the keyword lowercased however
  the book spelled it or the custom name as
  a bounded dashed identifier with its case
  preserved, the ``@font-palette-values``
  rules that would define a custom name not
  read, so the name rides as stated and the
  browser resolves it only if defined there,
  a container's palette stamped on each
  block inside it with the nearest stated
  palette winning whole, a stated ``normal``
  (the initial value, the font's own default
  palette) or ``initial``/``unset``
  resetting it, ``inherit`` taking the
  container's palette, and because the
  property inherits a stated reset switching
  off a container's palette for that block,
  and a block's own palette escaping the
  container's whole; ``none``, ``auto``, and
  ``revert`` (not values of this property),
  a second keyword or name, a global keyword
  beside another value, a quoted value, a
  backslash escape, ``url()``, ``var()``,
  ``calc()``, a vendor-prefixed spelling, an
  overlong or malformed dashed identifier,
  any other value, and a palette on the page
  frame, an inline element, an image, a
  scene break, a table, or a cell stamp no
  block either and fetch nothing — the
  palette rides at block level as the margin
  trim does, so a palette stated for one
  container rides every block inside it; the
  palette only ever chooses among the colour
  font's own palettes — no colour is
  invented and no word is moved, hidden, or
  taken from the text, and where the browser
  or the font does not support the property
  the block reads in the font's own palette
  — the words stay on the page and in
  search, and the reader's own controls
  outside the block are unaffected — and
  printing resets it to ``normal``.
  A stated ``overflow-anchor`` on a text
  block rides beside the margin trim: the
  one canonical keyword ``none`` — whether
  the browser may hold the scroll position
  against a chat-like or log-like passage
  when content above it changes size,
  ``overflow-anchor: none`` stilling that
  anchoring so the view must not jump — read
  inline and from stylesheets under the same
  cascade, reduced to the keyword lowercased
  however the book spelled it, a container's
  ``none`` stamped on each block inside it
  with the nearest stated ``none`` winning
  whole, a stated ``auto`` (the initial
  value, anchoring left to the browser) or
  ``initial``/``unset`` resetting it,
  ``inherit`` taking the container's
  ``none``, and because the property does
  not inherit a stated reset not undoing a
  stilled container's stamp, and a block's
  own ``none`` escaping the container's
  whole; ``normal`` and ``revert`` (not
  values of this property), a second
  keyword, a global keyword beside another
  value, a quoted value, a backslash escape,
  ``url()``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other value,
  and an anchoring on the page frame, an
  inline element, an image, a scene break, a
  table, or a cell stamp no block either and
  fetch nothing — the anchoring rides at
  block level as the margin trim does, so a
  ``none`` stated for one container stills
  every block inside it; the anchoring only
  ever tells the browser whether it may hold
  the scroll position against the block — no
  word is moved, hidden, or taken from the
  text, and where the browser does not
  support the property the block anchors as
  before — the words stay on the page and in
  search, and the reader's own controls
  outside the block are unaffected — and
  printing resets it to ``auto``.
  A stated ``hyphenate-limit-chars`` on a text
  block rides beside the hyphenate character: one
  to three space-separated integers, each from 1
  to 100 — how short a word may be and still break
  across lines, and how few characters may be left
  before and after the break,
  ``hyphenate-limit-chars: 6 3 2`` breaking no
  word under six characters and leaving at least
  three before the hyphen and two after it so a
  break never strands a syllable in a narrow
  column — read inline and from stylesheets under
  the same cascade, reduced to the canonical
  integers with leading zeros and a leading ``+``
  dropped, a container's limits stamped on each
  block inside it with the nearest stated limits
  winning whole, a stated ``auto`` (the initial
  value, the limits left to the reader and
  language) or ``initial``/``unset`` resetting
  them, ``inherit`` taking the container's limits,
  and a stated reset not undoing a limited
  container's stamp, and a block's own limits
  escaping the container's whole; ``none``,
  ``normal``, and ``revert`` (not values of this
  property), a fourth integer, a zero, negative,
  fractional, or over-100 value, a unit or
  percentage, a quoted value, a backslash escape,
  ``url()``, ``var()``, ``calc()``, a
  vendor-prefixed spelling, any other value, and
  limits on the page frame, an inline element, an
  image, a scene break, a table, or a cell stamp
  no block either and fetch nothing — the limits
  ride at block level as the hyphenate character
  does, so limits stated for one container govern
  every block inside it; the limits only govern
  where a word may break — no word is moved,
  hidden, or taken from the text, and where the
  browser does not support the property the block
  breaks by the browser's own limits — the words
  stay on the page and in search, and the reader's
  own controls outside the block are unaffected —
  and printing resets them to ``auto``.
  A stated ``hyphenate-limit-lines`` on a text
  block rides beside the hyphenation limits: one
  integer from 1 to 100 — how many lines in a row
  may end with a hyphen before the next line must
  break whole, ``hyphenate-limit-lines: 2``
  letting two lines in a row end hyphenated and
  no third so the hyphens never form a ladder
  down the margin of a narrow column — read
  inline and from stylesheets under the same
  cascade, reduced to the canonical integer with
  leading zeros and a leading ``+`` dropped, a
  container's cap stamped on each block inside
  it with the nearest stated cap winning whole,
  a stated ``no-limit`` (the initial value, no
  cap on consecutive hyphenated lines) or
  ``initial``/``unset`` resetting it, ``inherit``
  taking the container's cap, and a stated reset
  not undoing a limited container's stamp, and a
  block's own cap escaping the container's
  whole; ``none``, ``normal``, ``auto``, and
  ``revert`` (not values of this property), a
  second integer, a zero, negative, fractional,
  or over-100 value, a unit or percentage, a
  quoted value, a backslash escape, ``url()``,
  ``var()``, ``calc()``, a vendor-prefixed
  spelling, any other value, and a cap on the
  page frame, an inline element, an image, a
  scene break, a table, or a cell stamp no block
  either and fetch nothing — the cap rides at
  block level as the hyphenate character does,
  so a cap stated for one container governs
  every block inside it; the cap only governs
  how many lines in a row may end hyphenated —
  no word is moved, hidden, or taken from the
  text, and where the browser does not support
  the property the block breaks by the browser's
  own limit — the words stay on the page and in
  search, and the reader's own controls outside
  the block are unaffected — and printing resets
  it to ``no-limit``.
  A stated ``hyphenate-limit-zone`` on a text
  block rides beside the consecutive-line cap:
  one bounded length or percentage — the space
  at the end of a line within which hyphenation
  is avoided, ``hyphenate-limit-zone: 8%``
  keeping a word near the line's end whole
  unless breaking it would leave more than that
  much of the line empty, so a short last word
  is not split for a ragged edge — read inline
  and from stylesheets under the same cascade,
  reduced to the bounded canonical form, lengths
  converted approximately to em and clamped to
  0–10em and a percentage kept as a percentage
  of the line and clamped to 0–50%, at most two
  decimal places, a container's zone stamped on
  each block inside it with the nearest stated
  zone winning whole, a stated ``0`` (the
  initial value, no zone at all) or
  ``initial``/``unset`` resetting it, ``inherit``
  taking the container's zone, and a stated reset
  not undoing a zoned container's stamp, and a
  block's own zone escaping the container's
  whole; ``none``, ``normal``, ``auto``,
  ``no-limit``, and ``revert`` (not values of
  this property), a negative or unitless nonzero
  value, a second value, a viewport unit, a
  quoted value, a backslash escape, ``url()``,
  ``var()``, ``calc()``, a vendor-prefixed
  spelling, any other value, and a zone on the
  page frame, an inline element, an image, a
  scene break, a table, or a cell stamp no block
  either and fetch nothing — the zone rides at
  block level as the hyphenate character does,
  so a zone stated for one container governs
  every block inside it; the zone only governs
  whether a word near the line's end may break —
  no word is moved, hidden, or taken from the
  text, and where the browser does not support
  the property the block breaks by the browser's
  own zone — the words stay on the page and in
  search, and the reader's own controls outside
  the block are unaffected — and printing resets
  it to ``0``.
  Hidden content stays hidden
  (2026-12-13): a stated CSS ``display: none`` (inline or
  stylesheet class, same cascade) or the ``hidden`` attribute
  hides the element and its whole subtree — an answer key or
  duplicate navigation block the book withholds from the flow
  no longer shows in the reader or in full-text search; a
  hidden list item consumes no number, a hidden cell leaves
  the table grid, a hidden heading does not become the
  chapter title, and a stated display of any other read value
  shows the element again, overriding ``hidden`` as an
  author's stylesheet does in a browser. A stated CSS
  ``visibility: hidden`` (inline or stylesheet class, same
  cascade) likewise keeps its words and pictures out,
  inheriting until a descendant states ``visibility:
  visible`` again, while keeping its place — a hidden list
  item still consumes its number and a hidden cell stays in
  the grid empty; ``visibility: collapse`` removes a table
  row, row group, or cell from the grid and elsewhere reads
  as hidden. A stated CSS ``opacity`` of zero (inline or
  stylesheet class, same cascade) likewise keeps its words
  and pictures out while keeping its place, and nothing
  inside it shows again — opacity multiplies down the tree,
  so a descendant stating ``visibility: visible`` or its
  own ``opacity: 1`` stays out, as in a browser; a partial
  opacity shows at full strength (fading is not rendered)
  and the stated number is never kept. Multi-keyword
  display values are not read.
  A stated text direction (``dir="rtl"``/
  ``dir="ltr"`` or CSS ``direction: rtl``/``ltr``, inline or
  stylesheet class, same cascade with CSS beating the
  ``dir`` hint; inherited from the html/body or a container
  until a nested passage states the other direction) is kept
  as ``rtl``/``ltr`` on the block, the table cell, and the
  inline run, so a right-to-left chapter reads
  right-to-left — ``direction`` inherits with ``ltr``
  its initial value, so a stated ``initial`` states
  that ``ltr`` again, carried so a nested reset
  inside an ``rtl`` container keeps its own
  direction, a stated ``inherit``/``unset`` keeps
  the enclosing value over a ``dir`` hint beside
  it, and ``revert``, a keyword beside another or
  twice, quoted or functional values, and
  vendor-prefixed spellings state nothing; the
  value only governs the directionality of content
  the reader already renders, the bidirectional
  algorithm itself being the browser's;
  ``dir="auto"``/invalid values and
  ``<bdi>``/``<bdo>`` are not read. A stated
  CSS ``text-indent`` (the classic book paragraph's first-line
  indent by class, or a bibliography's negative hanging indent;
  inline or stylesheet class, same cascade; inherited from the
  html/body or a container, a stated zero switching it off; a
  unitless nonzero value and the ``hanging``/``each-line``
  keywords not read) is kept as ``indent``/``hanging`` on the
  block and shown at one fixed indent — the stated length
  itself is never kept. A stated CSS ``white-space`` (verse
  or code set by class, ``.verse { white-space: pre-wrap; }``;
  inline or stylesheet class, same cascade; inherited from
  the html/body or a container, a stated ``normal``/``nowrap``
  switching it off) is kept as one allowlisted word on the
  block: ``pre``/``pre-wrap``/``break-spaces`` preserve the
  author's line breaks and runs of spaces in the extracted
  text and its segments, ``pre-line`` preserves the breaks
  while space runs collapse, and the reader shows every
  preserved block at one fixed ``white-space:pre-wrap`` (a
  stated ``pre`` wraps long lines instead of overflowing the
  column; ``nowrap``'s no-wrap showing is not rendered). A
  ``<pre>`` block preserves its breaks unstated the same way,
  a stated ``normal``/``nowrap`` flattening it again; blank
  lines at a preserved block's edges are dropped and at most
  one empty line stands in a row inside it. A ``white-space``
  on an inline element or a table cell and the
  ``white-space-collapse`` longhand are not read. A line break stated with ``<br>`` (verse, addresses,
  and signatures marked with ``<br/>`` and no CSS) is the
  author's own break inside the block: each line cleaned as
  flowing prose while a source-formatting newline still
  collapses to a space, the lines joining with a break in
  the extracted text and its segments, shown at one fixed
  ``white-space:pre-line`` — in links, emphasis, list items,
  and table cells, XHTML and HTML-fallback alike, a stray
  ``</br>`` included as a browser reads it; breaks at a
  block's edges are dropped and a run of breaks inside it is
  at most one empty line, and no attribute of the element is
  read. A scene break stated with ``<hr>`` stands as its own
  block between the scenes it separates — in containers and
  inside paragraphs and list items, XHTML and HTML-fallback
  alike — with ``* * *`` as its plain text so search agrees,
  shown in the reader as a bare rule with no attribute or
  style from the book read; consecutive breaks collapse to
  one and a break at a chapter's edge is dropped, a hidden
  break stays hidden, and one inside a table cell is only a
  separator between its words. Ruby annotations
  (``<ruby>``/``<rt>`` — furigana, pinyin, a gloss over a
  word) keep base and annotation apart instead of running
  together on the line: ``<rb>`` is base, ``<rtc>`` groups
  annotations, the ``<rp>`` fallback parentheses are never
  read, and the reader rebuilds a bare ``<ruby>``/``<rt>``
  around the escaped parts with no attribute or style from
  the book read, the browser setting the annotation over
  the base at its own default position and size, while the
  extracted plain text reads ``base(annotation)`` so search
  agrees. Emphasis and vetted internal links inside or
  around the base or the annotation survive, in table
  cells, XHTML and HTML-fallback alike (sloppy HTML closing
  a base/annotation by implication, an unclosed ruby ending
  with its block); a hidden ruby or annotation stays
  hidden, and a stray ``<rt>`` reads as an annotation with
  no base. Complex double-sided ``<rtc>`` grouping and
  nested ruby are flattened to annotations in order.
  Collapsible sections (``<details>``/``<summary>`` — a
  spoiler, an answer key, an aside) keep the label apart
  from the folded content instead of flattening both into
  prose: the first ``<summary>`` child is the
  always-visible label wherever it sits, a second summary
  is ordinary content, content stated before the summary
  is still content shown after the label, and a section
  with no summary is rebuilt without one so the browser
  supplies its own default label. The reader rebuilds a
  bare ``<details>``/``<summary>`` carrying only the book's
  stated ``open``, no other attribute or style from the
  book read, the browser's own disclosure folding the
  content with no script at the reader's own styling,
  while the extracted plain text reads summary then
  content so search agrees. Emphasis, vetted internal
  links, and images inside the summary or the content
  survive, nested sections and sections in containers and
  list items included, XHTML and HTML-fallback alike
  (sloppy HTML closing a section with its item, an
  unclosed section ending with its chapter); a hidden
  section, label, or content stays hidden, empty sections
  are dropped and nesting past eight levels flattens so a
  hostile chapter cannot flood the page with widgets, and
  a section inside a table cell or caption flattens into
  it, summary then content separated by spaces.
  Captioned figures (``<figure>``/``<figcaption>`` — a picture,
  a code listing, a table with its caption) keep the caption
  attached to what it captions instead of flattening it into a
  loose paragraph beside an invented caption from the image's
  alternative text: the first ``<figcaption>`` child is the
  caption, kept where the book places it — before the content,
  after it, or between blocks — a second figcaption is ordinary
  content, a figcaption nested in a container is not the
  caption, and a figure stating no caption is not grouped at
  all. The reader rebuilds a bare ``<figure>``/``<figcaption>``
  with no attribute or style from the book read, at the reader's
  own styling, an image inside showing its alternative text only
  as alternative text, while the extracted plain text reads
  content and caption in the book's order so search agrees.
  Emphasis, vetted internal links, and images in the caption or
  the content survive, nested figures and figures in containers,
  list items, and sections included, XHTML and HTML-fallback
  alike (sloppy HTML closing a figure with its item, an unclosed
  figure ending with its chapter); a hidden figure, caption, or
  content stays hidden — a stated but hidden or empty caption
  still groups the figure, so no caption is invented in its
  place — empty figures are dropped and nesting past eight
  levels flattens so a hostile chapter cannot flood the page
  with figure boxes, and a figure inside a table cell or caption
  flattens into it, content and caption separated by spaces. The
  figure's own layout and styling are not read. Font
  families and sizes from the book are still not
  read; a stated text colour is read only in the
  bounded canonical subset above.
  Still
  missing: EPUB/PDF layout (CSS layout/positioning, visual
  positioning), PDF JPEG 2000 images and JBIG2 beyond generic and arithmetic symbol/text regions
  (not listed rather than shown broken; JBIG2 immediate generic
  regions, MMR or arithmetic-coded (MQ, templates 0-3),
  decode since 2026-12-16
  (`cypherlibrary/jbig2.py`, `tests/test_pdf_jbig2.py`): the
  embedded segment stream is parsed and validated, regions are
  combined over the page default pixel with the five operators,
  T.88 polarity is turned round into PDF samples, and
  `/JBIG2Globals` symbol dictionaries are decoded; typical
  prediction (repeated rows), the extended template (twelve
  adaptive pixels, T.88 amendment 2) and arithmetic-coded
  symbol dictionaries/text regions (every reference
  corner, strip heights 1/2/4/8, transposed or not) and
  pattern dictionaries/halftone regions (MMR or arithmetic
  collective patterns, Gray-coded gray-scale bitplanes on a
  grid at any offset or angle, skip mask included) and generic
  refinement regions (templates 0 and 1 against an intermediate
  region's bitmap) and refinement/aggregate dictionary symbols
  (a new symbol re-coded against an earlier one, or stamped
  together from several, refined instances included) decode
  too, generic refinement typical prediction included, and
  Huffman-coded symbol dictionaries/text regions decode too
  (standard tables B.1 to B.15, custom tables segments,
  collective bitmaps MMR-coded or uncompressed, the run-coded
  symbol ID table, refined instances included -- the
  refinement bitmap arithmetic-coded in its own stated-size
  block), and Huffman refinement/aggregate dictionary symbols
  decode too (instance counts from the selected or a custom
  table, fixed-length symbol IDs, aggregates stamped under
  the standard tables, a single symbol re-coded against an
  earlier one in its stated-size block). CCITT fax
  scanned pages decode since 2026-12-13 — Group 3 1D/2D and
  Group 4 to PNG under the same caps, DecodeParms honoured,
  hostile runs bounded by the stated columns; LZW content
  streams and images decode since 2026-12-13, EarlyChange 0 and 1,
  predictors undone, output capped like Flate; inline images
  `BI`/`ID`/`EI` read since 2026-12-13 under the same caps, their
  undeclared-length data end accepted only where the bytes decode
  as claimed; painted one-bit image-mask stencils decode
  since 2026-12-13 — black where the stencil paints,
  transparent where it does not, `/Decode` honoured, fill
  colour not recovered, an explicit `/Mask` stencil kept as
  the picture's alpha; colour-key `/Mask` arrays decode since 2026-12-13 — a pixel inside every stated per-component range becomes transparent, ranged over raw sample values (indexed keys range over the palette index, inline images included), a malformed array ignored like a broken stencil, JPEG/CCITT pictures staying opaque), and a
  signed installer / package-index release a non-technical person
  uses without Python. Reproducible release archive done
  (2026-12-12): `scripts/build_release.py` builds a byte-identical
  source archive from an allowlist (shelf data, keys, and caches
  cannot enter it; symlinks refuse the build) with a `SHA256SUMS`
  manifest inside and a checksum file beside it, and verifies a
  downloaded archive as hostile input (caps, regular files under one
  prefix, every file listed and matching — extras fail; hardened
  2026-12-13 so the caps bind verify's own work — refused members
  count, decompression is budgeted, the problem list is capped, and
  non-regular archive/checksum files are refused unread — and the
  build refuses anything verify would reject). Signing the
  checksum is a documented operator step with a key kept outside the
  tree (docs/RELEASE.md); an unsigned checksum proves integrity
  against the manifest, not who built it. Reader display settings
  done (2026-12-14): a `/display` page sets text size
  (small/default/large/extra-large, large printing 13pt and
  extra-large 15pt), a serif or sans-serif typeface, line
  spacing (compact/default/relaxed, applying when printing too),
  theme (system/light/dark — light paper on a dark system or
  a dark page on a light one, printing always black on white),
  reading width (narrow/default/wide column on a wide screen,
  the screen itself on a phone, the paper's own width in print),
  text alignment (left, the usual ragged right, or justified
  like a printed book — reading text only, printing too,
  plain-text works staying left), and paragraph spacing
  (compact/default/relaxed gap between reading paragraphs —
  three fixed steps, the default the gap the reader always had,
  reading text only, printing too, plain-text works keeping
  their own spacing),
  persisted locally in `display.json` — personal, owner-only,
  never synced or bundled, loaded as hostile input (exactly the
  written fields holding allowlisted words or defaults whole —
  a file from before line spacing, holding exactly the two older
  fields, from before the theme, holding exactly three, from
  before the reading width, holding exactly four, from before
  text alignment, holding exactly five, or from before paragraph
  spacing, holding exactly six, loads
  with the defaults it predates — so no file value can reach the
  stylesheet), saving guarded by the same per-process form token
  as progress. Reset to defaults done (2026-12-14): one button
  on the display page puts all seven choices back through the
  same token-guarded, atomic owner-only save — idempotent at the
  defaults, books and reading progress untouched — so a reader
  cannot trap themselves in a combination they cannot read. It
  styles the reader and the text extracted from
  books; a book's own stated sizes, colors, line spacing,
  alignment, and paragraph margins remain the book's where stated
  on the block itself, the setting is per shelf rather than per
  person (no accounts), and browser zoom still works.
- [x] Resumable, chunk-level fetching from multiple peers
  (2026-12-12): a work no peer completes stays *pending* — verified
  chunks and manifest kept under their own caps, never pinned or
  served as held — and the next sync, from any peer, fetches only the
  missing chunks, across restarts too. `sync_from_many` /
  `sync_from_urls` (CLI `sync <url> [<url> ...]`) fetch each chunk
  from whichever peer has it in one round, routing around a peer
  that withholds or corrupts a chunk; competing manifests are tried
  until one assembles into the work ID, and a pending manifest that
  proves to be poisoning is discarded with its garbage. Still
  Parallel chunk requests done (2026-12-13): up to eight chunk
  requests per work in flight at once, windowed so a huge manifest
  never queues unbounded work or unverified bytes ahead of itself,
  sources still tried in reputation order per chunk (corrupt offers
  counted and routed around, a repeated chunk ID fetched once,
  reputation outcomes recorded under a lock from the fetch
  workers; a peer answering 429 switches to serialized chunk
  requests for the rest of the sync, with 429 retries bounded by
  cumulative wait so workers cannot contend with each other past a
  tight chunk budget). Rarest-first scheduling across works done
  (2026-12-13): a sync fetches pledged works first, then works by
  fewest sources this shelf has itself seen serving verified chunks
  (unknown counts as one claimed copy, verified-rare before unknown,
  a pending partial before a fresh start, work ID breaks ties), so
  catalog order — the offering peer's choice — cannot fill the disk
  budget with common works before the rare one is safe.
  Load-spreading done (2026-12-13): chunk first choice
  rotates across sources by rank weight (best-known shelf asked
  most, never exclusively; fallbacks in reputation order), so
  parallelism balances load between shelves instead of hammering
  the best-known one. Chunk-level rarest-first done (2026-12-13):
  `/catalog` states per-chunk availability as a bitmap per
  manifest (total capped; omitted past the cap means unknown,
  never absence), chunks are asked fewest-claimed-holders first,
  claiming shelves before unknown-status shelves before shelves
  stating they lack the chunk, first choice spreading among the
  claimants. A lying statement changes only the order — every
  source stays a fallback and every byte is hash-verified;
  malformed bitmaps are ignored entry by entry. Speed-aware
  first choice done (2026-12-13): stride scheduling by rank
  weight scaled by each source's measured time to serve verified
  chunks in this sync (EWMA seconds per byte, sub-5ms floored as
  noise, at most a fourfold cut so a slow shelf keeps being
  probed, unmeasured sources explored at full weight, in-flight
  requests counting against the effective pass, solo choices
  advancing no pass); measurements are per-sync only, never
  persisted or gossiped.
- [x] Catalog import/export (2026-12-12). First slice done (2026-12-12): catalog
  bundles (`export-catalog`/`import-catalog`, format
  `cypherlibrary-catalog-bundle/1`) move signed records, collections,
  vouched manifests, and fresh peer announcements by file — bootstrap
  without a live peer, backup, starter-collection handoff. No work
  bytes, no keys; import is hostile-input ingest (size/count caps,
  per-entry signature verification, manifest kept only when a
  verified record vouches for it, as *pending* catalog-only state)
  and pins, fetches, and dials nothing. EPUB metadata prefill done
  (2026-12-12): `add book.epub --use-epub-metadata` reads Dublin
  Core fields from the package document (explicit options win;
  DTDs, oversized XML, and package paths escaping the archive are
  refused; rights copied verbatim for the curator to check). PDF
  metadata prefill done (2026-12-12): `add book.pdf
  --use-pdf-metadata` reads XMP Dublin Core first and the Info
  dictionary the trailer points to for gaps (so outline/bookmark
  titles are never mistaken for the work's), decompresses no
  stream, and never maps the file's creation date or producing
  software onto the work's year or author. Bulk folder import
  done (2026-12-12): `add-many <folder>` plans EPUB/PDF/TXT/MD
  works already on the curator's disk — dry run by default listing
  titles/licenses and every skip with its reason, signing/pinning
  only with `--apply`; EPUB/PDF fields from each file's metadata
  (no title stated = skipped, never guessed), TXT/MD titled from
  the filename and labelled as such, shared license/language fill
  gaps only so a file's own rights win, symlinks/hidden/duplicates
  refused, count/size caps, a file changed since the plan is
  refused at apply time, re-running is idempotent. Fetch lists
  done (2026-12-12): `fetch-list <list.json>` builds a starter
  shelf from works already in an existing public-domain/open-access
  collection — a curator-supplied list of URLs with asserted
  title/author/license/provenance and an optional `sha256`/`size`
  pin of the exact bytes. The dry run dials and signs nothing;
  `--apply` fetches HTTPS-only (loopback/private/local literal
  addresses refused unless `--allow-private`, each redirect hop
  re-checked, no HTTPS→HTTP downgrade), streams under per-work and
  total caps, requires the bytes to match the stated format
  (EPUB parses, PDF header, TXT/MD is UTF-8) and any pin, fills
  gaps from file metadata while reporting title/rights mismatches,
  and skips a work whose rights are stated nowhere (entry, shared
  `--license`, or file). Provenance defaults to the source URL with
  the query stripped. Honest limit: no built-in catalogue of any
  collection — the curator supplies the list — and a DNS name
  resolving to a private address is not detected (same limit as
  peer announcements), so lists are only as trustworthy as their
  curator.
- [x] Node operator guide and control (2026-12-12): a persisted
  pinning policy (`policy set` by language/tag/format/curator/
  collection/per-work size) that sync obeys across restarts,
  `--max-storage-mb` disk budget in the CLI, `unpin` that prunes
  chunks (shared chunks stay), keeps the catalog record, and is
  remembered so the next sync does not re-pin it, plus
  `docs/OPERATOR.md`. A corrupt policy file fails closed instead of
  reverting to pin-everything. Honest limit: language/tag/format
  are curator-asserted, so only curator/collection filters resist
  a spammer relabelling spam.

## v0.3 — Harden and widen (~80%)

- [~] Anonymity transport option for nodes and readers; encrypted
  peer links by default. First slice done (2026-12-12): outgoing
  sync through a SOCKS5 proxy (`sync --proxy socks5://host:port`,
  `sync-known --proxy ...`, library `proxy=` on the sync calls) —
  the interface an anonymity network's local client offers.
  Hostnames travel to the proxy as names and are resolved there,
  never locally, so `.onion` shelf addresses are reachable and peer
  names stay out of local DNS; catalog, chunks, peer gossip and
  redirects all stay inside the proxy; environment proxy variables
  are explicitly disabled so they cannot reroute the traffic; and
  a dead, refusing, or authentication-demanding proxy fails closed
  — nothing falls back to dialing the peer directly. Only the
  no-authentication method is offered (credentials in the proxy
  address are refused), and the port must be stated. Serving side:
  a shelf served on loopback behind an anonymity network's
  forwarding can be announced by its `.onion` address today (see
  OPERATOR.md); nothing built-in manages that forwarding.
  Encrypted peer links done (2026-12-12): `serve --tls-cert
  cert.pem --tls-key key.pem` serves the shelf over HTTPS
  (TLS 1.2+), so catalog and chunks are not readable on the path;
  peers sync to the `https://` address verified against the system
  trust store, or pin a home shelf's self-signed certificate with
  `sync --tls-ca cert.pem` / `sync-known --tls-ca ...` (only that
  anchor is trusted, also inside the SOCKS5 tunnel; verification is
  never skipped and there is no unverified mode). Unusable
  certificate material fails closed instead of serving plain HTTP,
  and serving plain HTTP beyond loopback warns. Proxy in the
  other dialing commands done (2026-12-12): `fetch-list --proxy
  ...` routes every download and redirect through the same SOCKS5
  proxy under the same checked-redirect and private-address rules
  (the proxy is not a LAN-probe bypass), and `check-address
  --proxy ...` probes through it — the only way to check a
  `.onion` shelf, which `check-address`/`announce` now classify
  as `onion` with a proxy-only warning; both fail closed on a
  dead proxy, and environment proxy variables cannot reroute even
  the direct forms of these commands. Handshake/address
  hardening done (2026-12-13): one deadline bounds dialing the
  proxy and the whole greeting/reply (a dripping proxy held a
  sync 4.4s against a 0.6s timeout, reproduced), scoped IPv6
  destinations are refused instead of packed zone-less,
  alternate IPv4 spellings travel as the address they name, and
  the proxy host is validated however the config was built.
  Self-signed serving without
  hand-minting done (2026-12-12): `serve --tls-auto
  [--tls-name <name-or-ip>]` generates a self-signed certificate
  once (via the `openssl` command; missing openssl fails closed),
  keeps the key owner-only under the data directory, reuses the
  pair on later serves so peers pin one stable file, covers
  localhost/loopback plus the names peers will dial (hostile or
  wildcard names refused), and prints the SHA-256 fingerprint for
  checking over a trusted channel. Half a pair, an expired
  certificate, a symlinked tls folder, or a requested name the
  existing certificate does not cover all refuse to serve with the
  remedy named, and the plain-HTTP warning now points at
  `--tls-auto`. Reuse hardening done (2026-12-13): coverage is
  judged by exact SAN entry, not substring (`example.com.evil.org`
  no longer passes as covering `example.com`, nor `192.0.2.40` as
  `192.0.2.4`; equivalent IPv6 spellings are the same entry),
  reuse re-tightens a loosened key/folder to owner-only, a
  non-regular file at either path is named instead of reported as
  half a pair, the fingerprint reads only a bounded regular file,
  and openssl timeouts fail closed by name. Still missing: encryption
  by default for every shelf (plain HTTP remains an explicit
  operator choice — it is not silently switched, because peers
  must dial `https://` and hold the pin), and any anonymity
  guarantee beyond
  what the proxy network itself provides — plain HTTP through a
  proxy is readable at its exit unless the address is `.onion` or
  HTTPS.
- [~] Full-text search over locally held works; richer catalog search
  (facets, year ranges, language filters). First slice done
  (2026-12-12): `search --full-text` and the reader's "inside held
  works" box search the words inside held TXT/MD/EPUB/PDF works —
  EPUB/PDF through the same bounded plain-text extraction as
  in-place reading, every query token required, accent-insensitive,
  snippet plus chapter/page location, ranked by matching words.
  Catalog-only works are never fetched to search them; a work whose
  bytes do not parse as their claimed format or fail verification is
  skipped and counted; snippets are single printable lines, escaped
  in the reader. The scan is bounded (500 works, 64 MiB per work,
  20M characters) and says when it stopped early; scanned PDFs have
  no text to find. Scan hardening (2026-12-13): the character
  budget now binds inside one oversized work (a 32 MiB TXT of small
  repeated words previously cost ~23s on every search, past the
  budget and never cached), and matching counts distinct words per
  bounded chunk instead of folding every word in Python. Faceted
  catalog search done (2026-12-12):
  `search --language/--format/--tag/--author/--year-from/--year-to/
  --curator/--held-only` and the reader's filter fields narrow the
  ranked results (any value within a facet, every facet across;
  tag/author accent-insensitive, curator by full key or 8+ hex
  prefix, held-only answered by the node from its own chunks);
  filters alone browse that slice, a work with no stated year
  matches no year range, and malformed filters are reported as
  errors instead of looking like an empty library. Honest limit:
  facet fields are curator-asserted claims — only the curator key
  is proven by the signature. Catalog-search hardening
  (2026-12-13): prepared records are cached in memory (bounded by
  entries and characters, keyed by exact field values) and filters
  fold their own values once, instead of every search re-folding
  and re-tokenizing the whole catalog — a few hundred
  near-maximum accented records, or an ordinary 20,000-record
  catalog, previously cost most of a second per query, paid again
  identically on every repeat. Persistent full-text index done
  (2026-12-12): extracted segments are cached in
  `fulltext_index.json` beside the node's state (2,000 works / 20M
  characters, oldest evicted, 64 MiB file cap on load) so repeat
  searches do not re-parse every EPUB/PDF. It is derived data only —
  never signed, synced, gossiped, or bundled; deleting it loses only
  speed; a corrupt or hostile file loads empty or drops bad entries
  one by one; an entry is used only for a work still held whose
  bytes still verify (a tampered chunk is skipped and its entry
  dropped), and unpinning or losing a work drops its extracted text
  with the bytes, so the index never becomes a shadow copy. Honest
  limit: it is a bounded extracted-text cache, not an inverted
  index, and the per-search scan caps still apply.
- [~] Replication health: how many independent nodes hold each work,
  "adopt an orphan" prompts for works with few copies, preservation
  pledges per collection. First slice done (2026-12-12): sync records
  sightings of other shelves in `holdings.json` — *served* (seen
  serving hash-verified chunks, counted) kept apart from *claimed*
  (offered a manifest, reported but never counted, and a fresh claim
  cannot refresh a stale served sighting); sightings expire after 30
  days and attach only to works known from a verified record, under
  work/holder/label caps. `health [--min-copies N] [--all]` lists
  orphans (no known copy anywhere) and at-risk works fewest-first
  with adopt/keep-pinning prompts. Honest limit: counts are sources
  this shelf has seen (by address/name), not proven independent
  nodes — one operator behind many addresses inflates them, partial
  sources count as sources not full copies, and shelves never met
  are invisible. Preservation pledges done
  (2026-12-12): `pledge add <follow-id> [--until YYYY-MM-DD]`
  commits this shelf to keep a collection's works — while active,
  sync pins them over the pinning policy and an earlier `unpin`
  (follow ID tracks the curator's updates, version ID keeps that
  version only, a bare series ID is refused because it does not
  name whose list it is), `unpin` refuses pledged works until the
  pledge is removed or expires, expired pledges stop binding but
  stay listed, and `pledge list`/`health` report keeping /
  incomplete (missing works named) / unknown / forked / expired
  with the fewest known copies among the listed works. Persisted
  fail-closed in `pledges.json`. Honest limit: local and unsigned
  — not gossiped, proof to nobody; disk budget, blocklist, and key
  revocation still apply. Holder statements done (2026-12-12):
  `holders publish` signs the works a shelf holds complete under
  its node key (valid 7 days, explicit opt-in only — the statement
  reveals what the shelf holds to everyone gossip reaches), and
  statements relay on sync (`GET /holders`) and in catalog
  bundles, so `health` shows claimed holders from shelves never
  met. A claim is never counted as a copy — the signature proves
  who claimed, fresh keys are free — forged/expired/future-dated
  statements and replay of an older statement are refused, and
  storage is capped (256 statements, 1,000 works each). Honest
  limit: a claim is a lead to sync from, not evidence a copy
  survives; a shelf that never publishes stays invisible beyond
  its sync partners.
- [x] Spam resistance: local curator trust lists, record filtering,
  rate limits for sync peers. First slice done (2026-12-12): a local
  curator blocklist (`trust block <key>`, persisted fail-closed in
  `trust.json`) — a blocked curator's records and collections are
  refused at sync (counted rejected, never wanted for fetching or
  pinning) and at catalog-bundle import (their manifests lose their
  voucher), blocking purges what is already held and drops pending
  partials no remaining record vouches for, and `search`/the reader
  show the full key to block while blocking your own key is
  refused. Works already pinned stay pinned. Rate limits for
  sync peers done (2026-12-12): a served shelf paces each client
  IP and all clients together with token buckets — catalog-shaped
  requests (`/catalog`, `/peers`, `/info`, unknown paths) on a
  small budget (burst 20, one per two seconds per client), chunks
  on a generous one (burst 300, 30/second), global ceilings so
  address rotation cannot multiply the load, a bounded client
  table, and a cap of 32 simultaneous connections taken before a
  handler thread exists (hardened 2026-12-13: partial requests and
  TLS handshakes count against the cap, the handshake runs in the
  handler thread under a 60-second socket-inactivity bound shared
  by shelf/reader/relay instead of stalling the accept loop, and
  non-GET shelf methods answer `405` inside the limit); excess
  gets `429` (or `503` when full over plain HTTP, closed over
  HTTPS) with `Retry-After`, and this
  library's sync client waits out the pacing with bounded
  retries and capped waits, so an honest sync completes and a
  hostile peer cannot stall it with long demanded sleeps.
  Loopback is exempt by default (`serve --rate-limit-loopback`
  when a same-machine reverse proxy makes remote clients look
  local; `--no-rate-limit` for a trusted LAN). Shared signed
  blocklists done (2026-12-12): `trust export <file>` publishes
  the shelf's list as a signed file
  (`cypherlibrary-blocklist/1`); `trust import <file>` previews
  another operator's list — publisher, entry count, how many are
  new here — and blocks nothing until `--apply`, which purges as
  `trust block` does but always skips the importer's own key and
  the publisher's. Import is hostile-input ingest (2 MiB cap
  before parsing, strict fields, full 64-hex unique keys,
  future-dated refused, publisher signature or the whole file is
  refused). Honest limit: per-key for the blocklist — a spammer
  can mint a new key — and the signature proves who published a
  list, not that its entries deserve blocking, so adoption is a
  previewed operator choice and nothing auto-applies, gossips, or
  updates itself; rate limits bound request rate, not a day's
  total. Fresh-key sync budget done (2026-12-14): per sync, at
  most 256 never-seen curator keys and 10,000 newly accepted
  records/collections from them (CLI
  `--max-new-curators-per-sync` /
  `--max-new-curator-items-per-sync`, 0 = known curators only,
  -1 = no limit); known curators (held material, pinning policy,
  follow/pledge, named successor) are exempt from that budget,
  duplicates and forgeries consume nothing, and excess is
  deferred — counted in the sync report, not stored, never
  fetched — so a starter commons still bootstraps in one round
  and a larger catalog over the next syncs. Per-curator item
  budget done (2026-12-14): every curator key, known or not, may
  add at most 10,000 newly accepted records/collections combined
  per sync (CLI `--max-items-per-curator-per-sync`, 0 = no new
  items from any curator, -1 = no limit), closing the hole where
  one known or once-admitted key could add up to the
  100,000-record per-sync cap in a single round; excess defers
  the same way, counted once across both budgets
  (`deferred_curator_items` / `deferred_curators`). Honest limit:
  per-sync rate limits, not cumulative caps or bans; re-syncing
  blindly admits the flood in slices. Bundle-import intake
  budget done (2026-12-14): the same two budgets bind each
  catalog-bundle import (CLI `import-catalog --max-new-curators`
  / `--max-new-curator-items` / `--max-items-per-curator`, same
  defaults and 0/-1 semantics), so one file handed over by
  anyone cannot store up to the 100,000-record section cap in a
  single explicit import; only newly accepted items count,
  excess is deferred and counted in the import report, a
  deferred record's manifest is not kept, and importing the
  same file again admits the next slice. Honest limit: a
  per-import rate limit, not a cumulative cap or a ban.
  Intake verify-budget hardening done (2026-12-15,
  `tests/test_intake_verify_budget.py`): cheap refusals now
  precede signature verification on the remaining signed-object
  intake paths — directory import/`entries()` (expired,
  older-than-winner, not-newer-than-held, and over-cap entries
  counted without verifying; a 601-entry padded directory went
  from 603 verifications to 2, re-import to 1), bundle
  peer/holder sections (not-newer-than-held refused unverified),
  announcement/holder/key-statement intake at their storage
  caps (a revocation about a known curator is never capped),
  and sync ingest of material signed with a revoked key.
  Anything still acceptable verifies exactly as before; forged
  entries in cheap-refusal positions count under that reason,
  not as rejected. Save-skip hardening done (2026-12-15,
  `tests/test_save_skip_hardening.py`): a save no longer
  re-serializes and rewrites every state file and lstats every
  chunk when nothing changed -- an unchanged save on a
  20,000-record / 20,000-chunk shelf went from ~1.2 s rewriting
  all eight state files to ~0.02 s rewriting none, skipping a
  file only while its on-disk stamp is exactly the one the
  last write left, so anything deleted, edited, or swapped for
  a symlink since is still repaired. First-save skip done
  (2026-12-15, `tests/test_first_save_skip.py`): loading now
  seeds that memory for files it read cleanly and completely
  -- the versioned catalog/collections/manifest dicts only
  when every entry was kept exactly once and round-trips
  exactly, the smaller sections by the digest of the bytes
  read, which their serialization must hash to -- so the
  first save after loading an unchanged 5,000-record shelf
  went from ~1.1 s rewriting all eight state files to
  ~0.01 s rewriting none, while a section loading cleaned
  (dropped, pruned, or repaired entries) is still written by
  that save, and only that section. Curator-collections
  hardening done (2026-12-15,
  `tests/test_curator_collections_hardening.py`): the reader
  curator page and a series history answer from the collections
  curator index instead of deriving every fork/current version
  on the shelf (50 pages over 50,000 collections with one match
  went from ~22.3 s to ~0.001 s), and the curator collections,
  forked-series/leaders, and history-link listings cap at 100
  with an honest shown-of-total count where they previously
  rendered megabytes. Work-page hardening done (2026-12-15,
  `tests/test_work_page_hardening.py`): the work page's record
  blocks and other-editions listing cap at 100 with the same
  honest count (5,000 records + 5,000 editions previously made
  a 5.9 MB page). Reader truncation notes done (2026-12-15,
  `tests/test_reader_truncation_notes.py`): the remaining reader
  listings that capped at 100 silently -- home catalog, a
  collection's works, a curator's catalogued works, the
  collections list, "Continue reading", and both search
  headers (the catalog search claimed "100 work(s) match" when
  125 did) -- now carry the same shown-of-total note, counted
  in distinct works where records dedupe and in resolvable
  entries where reading entries without a record are skipped;
  ordering, caps, and what is shown unchanged. CLI search
  truncation notes done (2026-12-15,
  `tests/test_cli_search_truncation.py`): `search --limit` and
  `search --full-text --limit` likewise state shown-of-total
  when more matched than the limit shows (records for the
  catalog listing, which lists one block per record; matches
  found for full-text, so the count stays honest when the scan
  itself hit its cap), and stay quiet at or above the total.
  Reader home catalog paging done (2026-12-15,
  `tests/test_reader_catalog_paging.py`): the home catalog pages
  past its 100-work cap (`/?page=N`, same title order in
  consecutive slices, each page stating which works it shows of
  the distinct-work total, Previous/Next only where such a page
  exists; a malformed page number is reported like a malformed
  search filter and a number past the end clamps to the last
  page). Reader collections paging done (2026-12-15,
  `tests/test_reader_collections_paging.py`): the collections
  list pages the same way (`/collections?page=N`, same name
  order, current-collection total; forked series stay on the
  first page and later pages say where they are). Reader
  collection-works paging done (2026-12-15,
  `tests/test_reader_collection_works_paging.py`): a
  collection's works page the same way
  (`/collection/<id>?page=N`, same curator order, total
  counting works with no local catalog record, which are listed
  too; header, history, and fork notes stay on every page).
  Reader search paging done (2026-12-15,
  `tests/test_reader_search_paging.py`): catalog search results
  page the same way (`/search?q=...&page=N`, ranked order,
  distinct works deduplicated before slicing so a work
  catalogued twice never eats two slots, Previous/Next
  preserving the query and facet filters; full-text search
  then still showed its first page only, and has since paged
  too, below). Reader curator-works paging done
  (2026-12-15, `tests/test_reader_curator_works_paging.py`): a
  curator's catalogued works page the same way
  (`/curator/<key>?page=N`, same title order, distinct works
  deduplicated before slicing so the total counts works, not
  records; header, key statement, and the collections section
  stay on every page, the collections section itself then
  still capped at its first 100 with its total; it has since
  paged too, below). Reader
  continue-reading paging done (2026-12-15,
  `tests/test_reader_continue_reading_paging.py`): the home
  "Continue reading" section pages the same way
  (`/?reading_page=N` -- a separate parameter, since the home
  catalog already pages as `page`; the two page independently
  and each pager carries the other's page, same
  most-recent-first order, entries with no catalog record here
  skipped before slicing so they never eat a slot and the
  total counts resolvable works only; a malformed
  `reading_page` is reported in the section with the catalog
  still listed). Reader curator-collections paging done
  (2026-12-15,
  `tests/test_reader_curator_collections_paging.py`): a curator
  page's collections section pages the same way
  (`/curator/<key>?collections_page=N` -- a separate parameter,
  since the curator's works below already page as `page`; the
  two page independently and each pager carries the other's
  clamped page, same name order; a malformed
  `collections_page` is reported in the section with the
  header, key statement, and works still listed, a malformed
  works `page` leaves the collections listing paged, and both
  malformed report both errors). Reader work-page paging done
  (2026-12-15, `tests/test_reader_work_page_paging.py`): a
  work page's catalog records and other editions page the
  same way (`/work/<id>?page=N` in catalog order and
  `?editions_page=N` -- a separate parameter, since the
  records above already page as `page`; the two page
  independently and each pager carries the other's clamped
  page, editions deduplicated by work before slicing so the
  total counts distinct edition works; a malformed `page` is
  reported in the records section with the header,
  held/catalog-only state, progress form, and editions still
  listed, a malformed `editions_page` likewise under "Other
  editions", and both malformed report both errors; the
  title and readable-format decision still consider every
  record). Reader full-text search paging done (2026-12-15,
  `tests/test_reader_fulltext_paging.py`): the last unpaged
  capped listing pages the same way
  (`/search?q=...&full=1&page=N`, ranked order in consecutive
  slices, each page stating which hits it shows of the total,
  Previous/Next preserving the query and the full-text flag;
  the bounded scan already collects and ranks every hit
  before its limit cuts the list, so asking for all of them
  costs no extra scan; the scanned/skipped/truncated and
  catalog-only notes stay on every page, a malformed page
  number is reported, and a number past the end clamps to the
  last page). CLI list paging done (2026-12-15,
  `tests/test_cli_list_paging.py`): `list` printed every catalog
  record unbounded — up to the 100k-record cap, with no total
  and no way to walk the catalog in slices; it now shows one
  page in the same title order (deterministic author/work/
  curator/record tie-breaks, so tied titles never overlap or
  skip across pages), 100 by default like the reader listings,
  `--limit`/`--offset` to walk it, `--limit 0` for all
  remaining records, each partial page stating which records
  it shows of the total and the next offset, an offset past
  the end saying so with the total, and negative values
  refused like search's. CLI listing paging done (2026-12-15,
  `tests/test_cli_listing_paging.py`): the remaining unbounded
  CLI listings — `collection list`, `key list`, `peers` — page
  the same way (100 by default, `--limit`/`--offset`,
  `--limit 0` for all remaining, shown-of-total note with the
  next offset, offset past the end and negatives handled as
  `list` handles them) in their existing orders with
  deterministic tie-breaks (collection name then curator/
  series/version, curator key, peer announcement time then
  node key); a collection entry — current or forked series —
  and a key statement's successor/reason lines are never split
  across pages. CLI listing paging, the rest, done (2026-12-15,
  `tests/test_cli_listing_paging_rest.py`): correcting the claim
  above that no CLI listing remained unbounded -- `trust list`
  (up to 10,000 blocked keys), `pledge list`, `holders list`,
  `reputation` / `reputation list`, and the shown rows of
  `health` (catalog-sized) still printed everything; all five
  now page through the same shared helpers (100 by default,
  `--limit` / `--offset`, `--limit 0` for all remaining,
  shown-of-total note, offset past the end and negatives handled
  as `list` handles them) in their existing orders with
  deterministic tie-breaks, multi-line entries never split.
  Health pages its shown rows only: summary counts, pledge
  warnings, and the closing explanation still cover every row
  and print on every page. Per-sync fetch-byte
  budget done (2026-12-14): item budgets bounded catalog growth
  but not download size, so newly fetched verified chunk bytes
  are capped per sync too (default 2 GiB, CLI
  `--max-fetch-mb-per-sync`, 0 = catalog only, -1 = no limit); a
  work whose missing chunks would exceed the remaining budget is
  deferred whole and counted (`deferred_fetch_works` /
  `deferred_fetch_bytes`, `fetched_bytes` in the report), smaller
  works proceed, a pending partial pays only for missing chunks,
  and successive syncs fetch the next slice. Honest limit:
  per-sync rate limit, not a cumulative cap; a work larger than
  the budget needs it raised, and `--max-storage-mb` remains the
  cumulative disk bound. Local peer reputation done (2026-12-12): per-address
  catalog/chunk outcomes this shelf itself observed
  (`reputation.json`, derived state) order `sync-known` (better
  peers first, each at its best-known address) and chunk
  fetching, and an address failing three or more times in a row
  is skipped for a bounded backoff (a minute doubling to at most
  an hour; `--force` dials anyway, an explicit `sync <url>` is
  never skipped). `reputation list`/`reset` inspect and forget
  it. Deliberately never gossiped, bundled, or exported — a
  shared score would be a Sybil and defamation machine — and a
  good score buys only being asked first, never weaker
  verification. A missing chunk counts for nothing and a catalog
  failure through a proxy is not blamed on the peer.
- [x] Curator key revocation and rotation (2026-12-12): a signed
  key statement (`key revoke [--successor <key>]` / `key rotate
  <successor-key>`, persisted fail-closed in `key_statements.json`)
  gossips on sync and in catalog bundles and is applied before the
  records travelling with it. Revocation is terminal (no later
  statement un-revokes), purges and refuses everything the key
  signed, and may name a successor; rotation keeps material dated
  up to the statement and refuses/purges later-dated material;
  future-dated and stale statements are refused, stored statements
  are capped but a statement about a curator the shelf holds
  material from is never crowded out, signing with a dead key is
  refused (`add`/`add-many`/`fetch-list`), and the reader's
  curator page shows the statement and successor. Honest limit:
  whoever holds the key can sign a statement (owner or thief; first
  to arrive wins), record dates are signer-asserted so rotation
  does not stop backdated junk — revocation is the compromise tool
  — and there is no pre-committed successor/recovery key yet.
- [x] Signed collection updates (2026-12-12): a collection is a
  series (`cl1ser-...`, scoped by the curator key) of signed
  versions, each naming the version it replaces (`previous`).
  `collection publish` signs version 1, `collection update
  <series> --add/--remove` signs the next version on top of the
  current one (even when addressed by a stale version's ID, so an
  update cannot fork by accident), and only the signing key can
  update. Shelves keep every version as history; the reader and
  `collection list` show the current version, older versions say
  so and link forward, and replaying an old version never rolls a
  list back. Followers pin the follow ID
  (`cl1ser-...@<curator-key>`) in the pinning policy and receive
  updates on sync; the key in the follow ID means a series string
  copied by another key selects nothing for them, while a version
  ID (`cl1col-...`) pins that version only. Collections signed
  before versioning still verify (their payload omits the new
  fields) and can be succeeded by a series whose version 1 names
  them. Two different signed collections at the same highest
  version are a fork: flagged in the reader and CLI, neither
  counts as current, series-followers pin nothing from it, and
  updating is refused until the curator publishes a new series.
  Honest limit: a stolen key can sign a hostile update or a fork
  until revocation reaches the shelf, and a version whose
  predecessor was never seen is accepted on its signature alone
  (history may have gaps; the newest signed version still wins).

## v1.0 — Complete software (100%)

Everything below is buildable and testable without waiting for
adoption. When all of it is done, the software is complete —
whether the world uses it is the next goal, not this one.

- [ ] All of v0.2 and v0.3 above.
- [ ] A reader a non-technical person can install and use to find,
  read, and preserve works (installable app, reading progress,
  bookmarks, in-place PDF/EPUB).
- [x] Documented, tested behaviour for the bad days: hostile peers,
  poisoned catalogs, mass node loss, key compromise. First slice
  done: `doctor`, a read-only integrity audit of a volunteer's
  shelf — every held work reassembled and hash-verified (missing /
  corrupt / wrong-size chunks and non-assembling manifests
  distinguished), catalog signatures checked, pending partials and
  orphan chunks counted, unreadable state files (including the
  fail-closed ones) reported by name with a suggested next step,
  exit code 1 on problems and 0 when healthy (warnings alone exit
  0), `--json` for scheduled checks. It audits the directory
  directly, never loading a node, so it changes nothing and cannot
  silently drop the corruption it is looking for. Second slice
  done: full shelf backup/restore — `backup <file>` writes the
  state files and chunks into one archive with a size/SHA-256
  manifest (read-only on the shelf, never overwrites, unknown
  files and symlinks skipped and reported, derived index left
  out, keys only with `--include-keys`), and `restore <file>`
  treats the archive as hostile (caps before extraction, path
  allowlist, traversal/symlink/encrypted entries refused, every
  file verified in staging before anything moves into a fresh or
  empty target, restored keys owner-only, `doctor` audits the
  result). Honest limits: the archive is not
  encrypted (with keys inside it is as sensitive as the keys), and
  the manifest is unsigned, so rewriting file and manifest
  together is not detected. Third slice done: safe shelf repair
  — `repair` is the narrow fix after `doctor`, directly on the
  data directory and never loading a node, dry run by default
  (reports exactly what would change, changes nothing; only
  `--apply` mutates, state files by write-then-replace). It
  deletes only provably unusable data: orphan chunks no held or
  pending manifest references, and referenced chunks whose bytes
  no longer hash to their name (manifest, pin, and catalog record
  stay, so a later sync re-fetches the missing chunks). It
  rewrites `records.json` / `collections.json` / `peers.json` /
  `holder_statements.json` dropping only entries that fail
  structural parsing or signature verification, plus expired
  announcements/statements, keeping every valid entry as parsed,
  and drops malformed `pinned.json` entries while keeping valid
  pins even when their manifest is missing (never silently
  unpinning). Key files, the fail-closed operator-choice files,
  manifests, unknown files, and symlinks are reported, never
  touched or followed; an unparseable state file is left exactly
  as it is with the remedy named, and orphan cleanup is refused
  while any manifest is unreadable, because then "referenced by
  nothing" cannot be proven. Exit code 1 when unrepairable
  problems remain (missing chunks, unreadable files), 0 when
  there is nothing to repair or the repairs applied cleanly;
  `--json` for scripts. It suggests `backup` first and `doctor`
  after and creates no backup itself. Honest limit: repair
  cannot recover lost bytes — a work whose corrupt chunk was
  deleted stays incomplete until a sync from a peer that holds
  it, or a backup restore, and if no peer holds it that copy is
  lost. Fourth slice done: bad-days drills — `drill [--json]
  [mass-node-loss|key-compromise]` rehearses both network-shaped
  bad days end to end in temporary directories with synthetic
  works and in-process sync only (nothing dials the network, the
  operator's `--data` shelf is never opened, read, or created;
  dispatched before Node construction like `doctor`). Mass node
  loss: an origin publishes works and a collection, four shelves
  replicate, the origin and three shelves are deleted, and a fresh
  reader syncing only from the survivor must retrieve
  byte-identical verified works while replication health flags
  them at-risk on survivor and reader; a total-loss sub-case (a
  work only the origin held, its record reaching a witness by
  bundle) asserts the bytes stay honestly unavailable — `get`
  fails, health says orphan, syncing from shelves that lack it
  conjures nothing. Key compromise: junk signed with a leaked
  curator key reaches and pins on a shelf, the owner's signed
  revocation naming a successor propagates by sync and by catalog
  bundle, purges the junk (and everything else that key signed,
  as documented), is refused thereafter, leaves other curators'
  records and already-pinned bytes exactly as documented, lets
  the successor publish material that syncs, refuses signing with
  the dead key, and cannot be rotated back to life. Structured
  step results, temporary shelves cleaned up even on failure,
  exit code 0 only when every step passes. Honest limit: an
  in-process rehearsal on one machine — it proves the mechanisms
  compose, not that a living network of independent shelves
  exists; health counts sources seen serving, so a lost shelf
  keeps counting until its sighting expires. Shelf-state hardening
  (2026-12-13): the node's own state files and chunk files are
  loaded as hostile input under the same 256 MiB cap doctor/repair
  apply (nested JSON refused, never a crash; fail-closed files
  refuse startup by name), every state file is saved by atomic
  replace through an exclusively created temporary file so a
  planted symlink is replaced rather than followed and a crash
  mid-save leaves the previous file whole, chunk files must be
  regular and within the maximum chunk size, and loaded peer
  announcements obey newest-wins under the known-peer cap.
  State-symlink hardening (2026-12-13,
  `tests/test_state_symlink_hardening.py`): presence is judged by
  `lstat` and state links are refused unfollowed, so a dangling
  symlink at a fail-closed file no longer fails it open, `doctor`
  reports such links instead of silence, a dangling `relay.json`
  link no longer mints a fresh identity, and `chunks/` as a
  symlink or plain file refuses startup and saving — outside
  chunks are never served as this shelf's and the save-time prune
  never deletes files in a directory a link names.
  CLI file-path hardening (2026-12-13,
  `tests/test_cli_file_paths_hardening.py`): output writes
  (`get --out`, `export-catalog`, `trust export`,
  `export-directory`) used `Path.write_bytes`, so a symlink
  planted at the output name was followed and its target
  destroyed, a FIFO there hung the command forever, and a
  directory raised a traceback; the capped input reads and `add`
  likewise hung on a FIFO, and `add` would read a device without
  end. Writes now open with `O_NOFOLLOW`/`O_NONBLOCK` and check
  the descriptor regular before truncating (overwriting a plain
  regular file stays allowed), inputs open non-blocking and must
  be regular files, and every failure is a named refusal.
  JSON-nesting hardening (2026-12-13,
  `tests/test_json_nesting_hardening.py`): every remaining JSON
  ingest site (peer answers, bundles, fetch lists, blocklists,
  backup manifests, relay bodies and answers, the address probe,
  PCP state, `relay.json`) now shares one 100-level nesting cap,
  so over-nested JSON — including a deeply nested value inside
  an otherwise valid entry — is a named refusal or a counted
  failed peer, never a `RecursionError` traceback; `relay.json`
  is size-capped before parsing. Key-file hardening
  (2026-12-13, `tests/test_keyfile_hardening.py`): `curator.key`/
  `node.key` are loaded and created through one hardened path —
  symlinks refused rather than followed (a dangling planted
  link no longer receives the fresh secret), non-regular and
  oversized files refused unread, loose modes tightened on
  load, and a new key published atomically at 0600 by hard link
  so racing first runs mint one key and nothing existing is
  ever replaced. Reputation-address canonicalisation
  (2026-12-13, `tests/test_reputation_canonical_address.py`):
  reputation was keyed by the address as written, so a peer shed
  its backoff by re-announcing the same endpoint respelled and a
  thousand query respellings evicted every real entry; the key is
  now the canonical endpoint and query-carrying addresses are not
  recorded (folding them onto the bare address would let a
  hostile announcement poison a healthy shelf). Derived-state hardening (2026-12-13,
  `tests/test_reputation_holdings_hardening.py`): `reputation.json`
  and `holdings.json` load as hostile input — reputation
  timestamps are no longer capped like counters (which had turned
  every loaded stamp into January 1970 and erased backoff at
  every restart), newest duplicates win, zero-observation and
  inconsistent entries are dropped or restored to agreement,
  score terms saturate so a planted counter cannot pin dialing
  order, unprintable addresses are not recorded, load scans are
  bounded, holdings junk placed first cannot consume the kept
  slots, cleaned-label collisions merge newest-per-field, and
  expired sightings drop on load instead of filling the caps.
  Capped-state load hardening (2026-12-13,
  `tests/test_capped_state_load_hardening.py`): `pending.json` and
  `holder_statements.json` were sliced to their kept caps before
  validation, so junk at the front of a copied shelf consumed every
  slot and the real pending manifest / holder statement behind it
  vanished at startup; the caps now apply after validation under a
  bounded scan, and a duplicate manifest later in `manifests.json`
  no longer replaces the first valid one for a work.
  Backup/restore hardening (2026-12-13,
  `tests/test_backup_hardening.py`): a manifest `created_at` far in
  the future no longer restores and then crashes the CLI before
  the doctor audit (refused before extraction, one day of skew);
  restored `reading.json` is owner-only like the keys and the
  chunks directory is never umask-writable; a state file or the
  `chunks` directory swapped for a symlink (or a FIFO) between
  inventory and read aborts the backup instead of archiving
  outside content; the inventory streams with a bounded skipped
  report, the size cap is decided before hashing, the entry cap
  is read from the zip tail before the central directory is
  parsed, and a target that appears or fills during extraction
  is never silently replaced. Catalog-text hardening
  (2026-12-13, `tests/test_catalog_text_controls.py`): signed
  catalog/collection text carrying terminal escape sequences or
  bidirectional overrides verified, synced, and printed raw in
  `search`/`list`; structural validation now refuses controls in
  every text field (Unicode spaces and joiners stay allowed,
  license/provenance/description may be multiline), invisible-only
  titles/names/tags are refused, `add_work` validates before
  touching the shelf, and the CLI sanitizes what it prints.
- [ ] Starter-commons tooling: import and curate a public-domain /
  open-license starter collection with provenance, ready for
  shelves to pin (the collection existing is software; enough
  shelves preserving it is adoption). Tooling done (2026-12-12):
  `commons build <collection> <file>` packages one collection as
  `cypherlibrary-starter-commons/1` — signed identity, works with
  license/provenance copied from their records (build refuses a
  blank license or provenance, an unknown/forked/superseded/empty
  collection, or a work with no verified record; not-held works
  warn), totals, and an embedded catalog bundle filtered to that
  collection (all its versions, one chosen record per work,
  vouched manifests; no bytes, keys, peers, holders, or key
  statements). `commons verify` checks a hostile package without
  touching a shelf (cap before parsing, unknown fields are
  problems, signatures/header/works/totals cross-checked);
  `commons adopt [--until]` refuses a problem package whole, else
  imports the catalog and pledges the collection, dialing
  nothing. Bundled seed collection done (2026-12-13): `commons
  seed` pins four short works written for CypherLibrary (LIV) and
  dedicated to the public domain (CC0 stated in each work; why
  copies keep a library alive in English and Portuguese, a
  volunteer's shelf guide, a short story) and publishes them as a
  signed collection under the operator's curator key,
  idempotently (a stale own starter collection is updated in its
  own series, never duplicated); identical bytes on every shelf,
  so work IDs match and deduplication works, and the seeded
  collection builds a verifiable commons package. Adversarial
  hardening pass done (2026-12-13, `tests/test_commons_hardening.py`):
  strict embedded-bundle validation (unknown fields, lying
  derived IDs, malformed empty sections, forked history,
  invisible license text, boolean totals, deeply nested JSON
  reported not crashed on, bounded refusal reports), adopt
  refuses a package the shelf has moved past or holds one fork
  branch of instead of pledging a different list than described,
  and seed preflights a blocked/revoked own key and a
  forked/duplicated starter collection before touching anything
  while repairing wrong-rights records and tampered chunks.
  Verify-budget hardening done (2026-12-15,
  `tests/test_commons_verify_budget.py`): the embedded sections
  are capped by what the package describes (one record/manifest
  per listed work, one collection per version up to the
  header's, each plus one so the first extra entry is named)
  and entries that cannot belong are refused before signature
  verification or Merkle recomputation — a one-work package
  carrying thousands of forged records/collections previously
  cost thousands of verifications before refusal, now only its
  own material is verified. Curated classics list done
  (2026-12-16, `cypherlibrary/classics.py`,
  `tests/test_classics.py`): `commons classics [--json]` prints
  thirteen public-domain classics — Portuguese-language works
  (Machado de Assis, José de Alencar, Euclides da Cunha, Lima
  Barreto, Eça de Queirós) and world literature in the original
  languages — each with a curation note and a stated rights
  basis (every author died in or before 1955, so a life-plus-70
  term has expired; a modern translation or edition may still
  be copyrighted, and the list says so). It is a list, not a
  collection: no text bundled, no download addresses, no shelf
  opened or created; the operator supplies copies with
  `add`/`add-many`/`fetch-list` and checks the edition in hand.
  Coverage check done (2026-12-16,
  `tests/test_classics_check.py`): `commons classics --check
  [--json]` compares the list against this shelf's catalog by
  stated title and author (accents and case aside, subtitle
  heads and full author names matched, title alone never
  enough) and reports each classic held, catalog-only, or
  missing with the matched records shown — a match is a
  catalog claim, not proof the bytes are the classic, and a
  translation under another title does not match. Publishing
  the held classics done (2026-12-16,
  `tests/test_classics_publish.py`): `commons classics
  --publish [--json]` signs the classics this shelf actually
  holds as one followable collection ("CypherLibrary
  Classics") under the operator's curator key — one held
  edition per classic in list order (original language
  preferred, else smallest work ID, other held editions
  reported skipped), catalog-only and missing classics left
  out and counted, included works pinned and un-declined,
  description honest about partial coverage ("X of 13") and
  the edition/translation check. Idempotent like `commons
  seed`: same held set signs nothing, holding more signs the
  next version of the same series; refuses before signing or
  pinning when no classic is held, the operator's key is
  blocked/revoked/rotated, or their classics collection is
  forked, duplicated, or renamed. The published collection
  packages with `commons build` like any other. The classics
  themselves are still not bundled — a shelf curates only
  copies its operator supplies and checks — so a great
  collection on a living shelf remains adoption, not
  software; the tooling side of this item is complete.
  Shelved for real (2026-12-16): every curated source copy
  was fetched, its own stated title/author/rights checked
  against the entry (the 1905 title page for Os Sertões),
  and its sha256/size pinned in the shipped fetch list, so a
  later fetch refuses different bytes; all thirteen classics
  (seventeen works, 24,018,751 bytes) were added to a shelf,
  signed as one "CypherLibrary Classics" collection,
  replicated to a second shelf, and served hash-identically
  from it after the origin was switched off. The publish
  report now states classics and works separately instead of
  "17 of 13".
- [~] A security-review package: protocol spec, threat model, and
  adversarial tests packaged so an independent reviewer can audit
  without reverse-engineering intent. (The independent review
  itself is post-1.0: only someone else can do it.) First slice
  done (2026-12-12): `docs/SECURITY_REVIEW.md` states the scope,
  the invariants claimed with the test file proving each, how to
  reproduce the checks, and the known limits; a deterministic
  mutation fuzzer (`cypherlibrary/fuzzing.py`,
  `scripts/fuzz_parsers.py`) attacks every hostile-input parser and
  signed-object verification, and its first run found and fixed two
  real crashes (non-string key-statement `kind` raising out of
  bundle import; unsupported ZIP version raising out of EPUB
  metadata/reader extraction). Coverage-guided fuzzing done
  (2026-12-13): the byte parsers keep a per-parser corpus (capped
  at 256 inputs) of mutants that reached a package line no earlier
  input reached, mutate from the corpus with occasional splicing,
  and report lines reached and corpus size — line coverage of this
  package only, in-process, still deterministic per seed.
  Reviewer's pass done (2026-12-14): every invariant and cited
  test file checked against the code; fixed a fuzz-coverage claim
  wider than the fuzzer (targets now enumerated, unfuzzed parsers
  named), scope that omitted the relay, release-archive
  verification, bulk import, and the non-constant-time Ed25519
  fallback, rate-limit claims that hid the off switch and the
  reader's exemption, a reporting process contradicting
  SECURITY.md, and stale v0.1 labels in SPEC/THREAT_MODEL/
  ADVERSARIAL_REVIEW. `tests/test_security_review_package.py`
  now fails when a cited test, module, or fuzz target drifts out
  of the package. Still missing: the independent review itself
  (post-1.0) — a self-review pass is not an audit, so this item
  stays [~].

## Post-1.0 — A living library

The original v1.0 definition, kept as the goal after the software
is complete. No date is promised for this: it depends on people,
not code.

- [ ] Many independent volunteer nodes across jurisdictions, syncing
  without any of them being load-bearing.

- [x] Release 0.4.11 (2026-12-17): a long book can be read to
  the end. Reproduced on the exact published 0.4.10 as a user: a
  1,470,021-byte TXT stopped at about a million characters with
  only "shown in part; download..." under it, an eight-chapter
  EPUB of some three million characters never showed its eighth
  chapter, and a full-text search that found a word near the end
  led to the cut page without it -- the per-page character cap was
  bounding the book instead of the page, and the extractors' own
  two-million-character bound lost endings before the reader even
  saw them. Now the whole showing renders (extraction bounds
  raised to eight million characters, past the longest real
  novels, still hard bounds on hostile input) and splits into
  reading parts under the same per-page cap, at the book's own
  boundaries (paragraphs, chapters, PDF pages, table rows), with
  plain previous/next navigation and the part count said out loud.
  The chapter index, the book's own links, a saved place, the
  chapter form, and a searched passage all lead to the part that
  really carries them; a book that fits one page is unchanged; a
  part asked for badly clamps instead of erroring; no script, words
  escaped as before. Honest limits: a book past an extractor's
  bound still says "shown in part" at the end of its last part; a
  searched passage opens the first part carrying the most specific
  word typed, not a highlighted exact spot; a kept showing is
  rebuilt once because the old one was the cut book; no live
  volunteer network exists, the network is opt-in and off by
  default; Wine emulation does not prove real SmartScreen,
  antivirus or Edge, and the author's Windows 11 retest is the
  final proof.
- [x] Release 0.4.12 (2026-12-17): a new edition of an article
  keeps the article. Reproduced on the exact published 0.4.11 as
  a user: publishing a legal article, then opening "Publish a
  new edition", gave a form set to "a book or other work" with an
  empty text box -- kind, text, and stated license left behind,
  so a revision silently became a book written from nothing
  under the form's default license. The Portuguese write form
  also never prefilled the author (the field name was looked up
  translated), and a blank author was signed empty and shown as
  unknown. Now a revision starts from the work itself: kind,
  author, language, tags, and the stated license (listed or
  custom) come over, and so does the current text, escaped as
  words, when this shelf holds it as plain text or Markdown
  within the form's cap; when the text cannot come, the form
  says so plainly and the earlier edition stays exactly as it
  was, signed and accessible. The author is prefilled with the
  shelf pseudonym in every language, and a blank author is asked
  for in plain words with everything typed kept -- LIV signs no
  work by an unknown author. Honest limits: an edition in
  another format, not held here, or past the form's cap starts
  with an empty text box, said out loud; comments and likes stay
  on the edition they were signed on; no live volunteer network
  exists, the network is opt-in and off by default; Wine
  emulation does not prove real SmartScreen, antivirus or Edge,
  and the author's Windows 11 retest is the final proof.
- [x] Release 0.4.13 (2026-12-17): stocking a shelf says what
  it is doing. Reproduced on the exact published 0.4.12 over
  HTTP, fresh shelf: the showcase "read" click and the starter
  works click answered no byte at all until every bundled
  classic was decoded, signed and saved, then a bare redirect
  with an empty body -- the first click a new reader ever
  makes, met with a silent screen (17.418s and 9.392s to the
  first byte on a heavily loaded machine; the seconds are
  inflated, the silence until the end is the fact). The
  previous focus held: a new edition of an article still keeps
  the article. Now a token-guarded click that really has
  shelving ahead is answered at once with an honest waiting
  page with no script (meta refresh, "Continue now", no
  percentage and no exact time promised, Portuguese and
  English), and the consent that POST proved is kept on this
  machine as one single-use step under a strong random name
  (at most 8 kept, expiring in 600 seconds); the step is
  claimed before any work, so a replay or a race never stocks
  twice, and an invented, expired or used name is refused in
  plain words with nothing done. Everything already here goes
  straight on, with no wait invented -- the check only looks,
  without decoding or rehashing; removals stay removed, and
  the showcase book removed comes back alone. The waiting
  page was measured at 0.005s. Two smaller dishonesties close
  too: the book order is labelled (alphabetical by author,
  then title, only where that is true), the pager is honest
  for each order instead of claiming "by title" for all of
  them, and page links carry a non-default order instead of
  dropping it on page two; the removed page and its links say
  books and articles. Hidden rigorous clients on the exact
  built artifact then found four more, all fixed here with a
  regression each: books asked for most-recent or
  most-relevant interleaved the shelf groups under repeated
  headings carrying a whole-group count over one book, so
  headings now belong only to the grouped default order and
  the other orders are a flat list; alphabetical keys did not
  fold accents, so an author starting with an accented letter
  sorted after Z -- author and title keys now fold accents;
  the waiting pages promised "a few seconds", and now say a
  slow computer can take a minute or more and that the page
  moves on by itself, still with no invented percentage; and
  the removal confirmation says article for an article.
  Honest limits: a damaged copy in place
  goes straight to the seed that repairs it, with no waiting
  page first; in a continue-versus-refresh race one step wins
  and the other sees that the step no longer counts; the
  no live volunteer network exists, the network is
  opt-in and off by default; the installer is unsigned, Wine
  emulation does not prove real SmartScreen, antivirus or
  Edge, and the author's Windows 11 retest is the final proof.
- [ ] Next hidden-client focus, recorded not yet fixed: twin
  editions carry no seal in the lists, so two near-identical
  cards do not say how they relate; some dates are shown in
  UTC where the reader expects local time; curator jargon
  still reaches ordinary screens; shelf saves are not yet
  two-phase; fetch lists do not yet share the file gate; and
  a new verified public-domain book is still to be added.

- [x] Release 0.40.10 (2026-12-24): repeated stocking
  clicks are one stocking, its count cannot contradict
  the shelf, and the rest of the M1 terminal lot lands.
  Hidden clients on the published 0.40.9 (common 7.5
  and 8.5 in two passes, hurried 8.5, technical 7.5)
  found a triple click minting three waiting addresses
  and three stocking jobs over one shelf (the final
  shelf was always exact — confusion and tripled work,
  never corruption), a waiting page whose 15-second
  reload hid a whole 6-9 second stocking behind a frozen
  "started 0 seconds ago", and one page carrying "34
  works held here" beside "33 of 48 ready". Now a
  repeated click lands on the step or running job it
  already set in motion, two steps claimed in the same
  breath share the one job, the waiting count is read
  from the stocking marker and the shelf itself — the
  header's own source — and the reload is five seconds
  (the accessibility mitigations are unchanged). The
  M1 rest: ``export-catalog`` speaks Portuguese first
  in success and error, every ``get`` answer labels its
  English line, a damaged shelf's stderr warnings lead
  with Portuguese, and the fail-closed trust/policy
  refusal does too. An address too long for the request
  line (``parte=`` with a hundred thousand digits) now
  gets the reader's own 414 page instead of the stock
  server's bare English one. Still open, named: the
  ``stats`` output keys themselves, ``list``/``search``
  wording, and the import-catalog refusal lines (the
  technical client's wider M1 lot 2).
- [x] Release 0.42.7 (2026-12-25): every count and
  progress sentence is said once per page. Hidden
  clients on the published 0.42.6 (common 7.5, technical
  9.0, hurried 9.0) found no new high or medium failure;
  the common client's standing F2 was the repetition
  itself. (1) The stocking and full-text waiting pages
  carried the count in words twice -- in the strip and
  again as the ``<progress>`` element's fallback text,
  where text extraction and screen readers meet it a
  second time; the bar now carries only its value/max
  and the count stands once, in the strip (a count,
  never an invented percent, as before). (2) The
  reading page stated the saved progress twice -- the
  strip at the top and the line above the end progress
  form -- and printed the chapter form's whole
  explanation twice, so "kept only on this machine" was
  said three times on one page; the end form drops the
  line the strip already said (the work page, which has
  no strip, keeps it) and the end chapter form keeps the
  form but not the repeated explanation. Still open,
  named: a comment with stars shown as a "Review" (the
  signed-note kind is the signer's word -- changing it
  is a protocol decision, not a rendering fix), the
  site/programme count bridge, the honest warning said
  three times on the first screen, and a finished
  stocking address answering a friendly 400.
- [x] Release 0.42.8 (2026-12-25): the work page states
  the stopped place once, and repair never calls a
  healthy reading file damaged. Hidden clients on the
  published 0.42.7 (common 8, technical 9, hurried 9)
  found no high or medium failure; two lows remained.
  (1) The F2 residue: on the work page, "You stopped
  at: XXXIII -- O penteado." stood twice -- in the
  Continue line and at the head of the progress form --
  and the form's copy added a second full stop after a
  chapter title that already ends one. The Continue
  line now states the place and the form keeps only
  its explanation of what keeps or lets go of the
  exact chapter; no rendering adds a full stop after
  sentence punctuation. (2) F9: ``repair`` described a
  healthy ``reading.json`` -- a JSON list, the exact
  shape its own loader loads -- as "does not hold a
  JSON object / not being loaded". Repair now checks
  each derived file against the shape its own loader
  expects and names a wrong-shaped file with the shape
  it should hold. The site's bundled-classics note
  also says the true count again (45 EPUB works, not
  44). Still open, named: a comment with stars shown
  as a "Review" (a protocol decision, not a rendering
  fix), the site/programme count bridge, a channel
  download with no progress page, the honest warning
  said three times on the first screen, two identical
  chapter selectors in the reading page, and a finished
  stocking address answering a friendly 400.
- [x] Release 0.42.10 (2026-12-25): a channel download
  clicked during the starter stocking no longer waits
  behind every starter work. Hidden clients on the
  published 0.42.9 (common 7, technical 8.5, hurried 8)
  found one medium-high: the hurried reader started the
  stocking and asked the channel for its smallest book
  (79.5 KB); the book took over five minutes to land,
  against about two seconds on an idle shelf, because
  the reader held its one add lock across the whole
  seeding and the download takes that same lock. The
  seeding now takes the caller's lock as a per-work
  guard -- entered around each work's change and the
  collection step, released between works -- so another
  signing lands in a gap; inside one work nothing
  changed (same mutations, saves, and order, re-runs
  still idempotent). Still open, named: a comment with
  stars shown as a "Review" (a protocol decision), the
  site/programme count bridge, the honest warning said
  three times on the first screen, two identical
  chapter selectors in the reading page, an invented
  stocking address claiming its stocking finished, a
  finished stocking address answering a friendly 400,
  an invented HTTP method answered by the Python
  default page in English, a negative `list --limit`
  answered in English only, a huge `parte=` warning
  truncating the asked number without saying so, and
  invented shelf sort/filter values silently ignored.
- [x] Release 0.42.11 (2026-12-25): failure speaks
  Portuguese first. Hidden clients on the published
  0.42.10 (common 8.5, technical 8, hurried 9) found one
  medium: when sync or the channel failed, the CLI
  answered in English only -- a dead peer, a non-address,
  exactly the moment a Portuguese-only reader most needs
  their own language. The sync refusals (not a shelf
  address, could not reach), the announce refusals, and
  every listing's negative --limit/--offset refusal now
  lead with a plain Portuguese sentence saying what
  happened and that nothing was done, keeping the
  original English as the labelled technical detail; the
  search's expansion note ("Also searched for") leads in
  Portuguese too, saying the extra words are the plural
  or a synonym of the typed word; and an invented HTTP
  method (BREW) now gets the reader's own Portuguese
  page instead of the Python default 501 in English.
  Still open, named: a comment with stars shown as a
  "Review" (a protocol decision), the site/programme
  count bridge, the honest warning said three times on
  the first screen (count disputed between personas --
  to be measured on the exact page before touching), two
  identical chapter selectors in the reading page, an
  invented stocking address claiming its stocking
  finished, a finished stocking address answering a
  friendly 400, a huge `parte=` warning truncating the
  asked number without saying so, invented shelf
  sort/filter values silently ignored, a short
  /channel/downloading address answering a generic 404,
  and download filenames dropping accents.
- [x] Release 0.42.12 (2026-12-25): a malformed address
  is a refusal in words, never a traceback. Hidden
  clients on the published 0.42.11 (common 8.5,
  technical 7, hurried 9) found one high: `sync
  http://[::1` — an IPv6 bracket left unclosed —
  crashed with a raw `ValueError: Invalid IPv6 URL`
  from inside `urlparse`, in the very round that had
  just taught sync's other failures to lead in
  Portuguese. The audit of every sibling parse found
  the same unguarded call in the fetch-list checker
  (a list is third-party input: in the entry check,
  the format guess, the provenance line, and the
  redirect guard), in the rendezvous server check,
  in `is_public_address`, and in node's same-origin
  redirect handler (a redirect target is peer input).
  Each now names the problem instead: sync refuses
  the address in Portuguese first, a fetch list marks
  the entry, a rendezvous command gets its named
  refusal, a redirect to an unparseable address is
  refused as a redirect, and `is_public_address`
  fails closed. Still open, named: the honest warning
  repeated on the empty first screen (measured: it
  lives only there — deduplicating those blocks is
  next), two identical chapter selectors in the
  reading page, an invented stocking address claiming
  its stocking finished, a finished stocking address
  answering a friendly 400, a huge `parte=` warning
  truncating the asked number without saying so,
  invented shelf sort/filter values silently ignored,
  a short /channel/downloading address answering a
  generic 404, and download filenames dropping
  accents.
- [x] Release 0.42.21 (2026-12-31): resuming a book
  by the obvious button. Hidden clients on 0.42.20
  (manual 8.5, technical 8.5, hurried 7.5) found
  that "Read here" on the shelf, the record page
  and the search results always opened part 1 even
  with progress saved — only the home page's
  Continue block resumed — that the reading page's
  progress form opened at 0% for a book saved from
  part 7 of 29, recording "reading, 0%" beside a
  home page saying "part 7 of 29", and that the
  chapter selector opened on the first chapter, so
  one hurried save recorded chapter 1. A work card
  now carries Continue itself when the book is
  mid-reading (reading from the start stays on the
  record page); the progress form standing on the
  very part a percent-less save came from opens
  with the percent that part implies; and the
  chapter selector opens on the last chapter that
  starts in or before the part being read. Still
  open, named: a large PDF whose images the reader
  cannot extract is not yet named as image-less on
  its reading page, and the empty first screen's
  volume and repetition.
- [x] Release 0.42.27 (2026-12-31): the starter
  button carries one signing warning, in practical
  words, and an empty shelf's search answers at the
  top. Hidden clients on 0.42.26 (manual 7,
  technical 8.5, hurried 7.5) found the signing
  warning twice before the one button that unlocks
  reading -- the short sentence and the folded full
  detail, both in front of the click, in key jargon,
  without saying what signing changes in practice --
  and a search on an empty shelf buried its verdict
  under the whole placing block, beside the
  technical word-stem note. The sentence before the
  button now says the practical consequence (their
  cards will say you catalogued them), the full
  detail stands once, folded, after the button, and
  the optional/removable sentence moved below the
  button too, keeping the words before the first
  click under the standing cap. A search that finds
  nothing on a shelf that keeps nothing now states
  the short verdict at the top, before the button,
  prints no stem note over zero works, and does not
  repeat the generic no-matches paragraph at the
  bottom; a stocked shelf's miss keeps every word it
  had. Still open, named: the home page opening on
  the showcase instead of the reader's books, the
  double wait (placing, then preparing) before a
  first book, the first global full-text search
  restarting its count, and the 12-plus-destination
  top bar.
- [x] Release 0.42.37 (2027-01-01): the first
  stocking click shares the warm-up's one build,
  a tag is no longer dressed up as a title, and
  the release tag is published by the workflow
  again. Hidden clients on 0.42.36 (common 8.5,
  technical 8.5, hurried 7) named three findings.
  (1) The hurried client's first POST
  /starter-works still answered in 1.3-4.5 s
  (repeat: 0.065 s): the 0.42.36 warm-up built the
  starter list in a background thread, but
  ``_starter_works`` had no lock, so a click
  landing during the warm-up built the whole
  bundled list a second time in its own thread,
  two decoders of the same megabytes in parallel.
  The build is now single-flight under a lock --
  a second caller waits for the one build in
  flight and shares its tuple, element for
  element. (2) The common client searched
  "Guerra e Paz" -- a title this shelf does not
  hold -- and was handed Iaiá Garcia as the
  closest this shelf has, because that record
  carries the tag "Guerra do Paraguai": a partial
  that keeps one significant word, drops another
  significant word, and keeps a word answering
  only through a tag is now refused; a kept word
  answering in a title, an author, or the code
  field (year, language, format -- all printed
  on the card) still carries a partial alone.
  (3) The deterministic Publish Release Tag
  workflow had failed on every release since it
  was created (exit 141 immediately after
  printing the version): an early-exit pipe
  consumer -- ``awk '... exit'`` on the git-log
  pipe, ``head`` on the version pipes, ``grep
  -q`` on ls-remote -- kills its producer with
  SIGPIPE under ``set -o pipefail``. Every
  extraction in the workflow now either reads a
  file directly or consumes its producer's full
  output, and a test guards the workflow text
  against the pattern returning. Regressions:
  tests/test_clients_04236_fixes.py. Still open,
  named: the --help dump of technical
  subcommands; the home page opening on the
  showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole
  work in memory (no streaming yet); a peer
  dripping its headers byte by byte past the
  body's total bound (measured on 0.42.36: a
  header drip held a sync 82 s, a body drip
  142 s, both ending rc 0); slowloris inbound
  with no total bound.
- [x] Release 0.42.38 (2027-01-01): a dripping
  peer's headers meet the total bound too. The
  0.42.31 fix bounded a response's body, and
  stated its own remaining limit: a peer dripping
  its headers one byte at a time was bounded
  only by the socket inactivity timeout inside
  the HTTP parser, because the opener returns no
  control until the headers are complete --
  measured on 0.42.36 as an 82-second header
  drip ending rc 0. The open now runs under the
  same total deadline as the body: one deadline
  (``RESPONSE_TOTAL_TIMEOUT_FACTOR`` inactivity
  windows) spans headers, any redirects the
  opener follows, and the body, so a header
  drip fails the round with an integrity error
  naming the headers, and its works stay pending
  for another peer. Errors the opener raises --
  a 429 included -- travel back unchanged, and a
  slow-but-honest peer whose headers arrive in
  small pieces inside the bound syncs byte for
  byte as before. Honest limit: an abandoned
  open keeps running on a daemon worker thread
  until the peer closes or its socket times out;
  the sync no longer waits for it, but the thread
  and socket are reclaimed by the peer's
  behaviour, not by the deadline. Regressions:
  tests/test_header_drip_04238.py. Still open,
  named: the --help dump of technical
  subcommands; the home page opening on the
  showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole
  work in memory (no streaming yet); slowloris
  inbound with no total bound.
- [x] Release 0.42.42 (2027-01-01): a PDF this
  reader cannot show no longer prepares for
  ever. Hidden clients on 0.42.41 (technical,
  MÉDIA A1) measured a hostile PDF -- one Flate
  content stream inflating to ~193 MB -- stuck
  on the preparing page through 222 polls of
  ``/read/`` over 60 s and 180 s more, while the
  full-text search over the same file answered
  in 0.98 s. Reproduced on the exact artifact:
  extraction refuses the stream at the reading
  cap and the book extracts to nothing, and
  that verdict was never kept, so no showing
  reached the render cache; every ``/read/``
  started a fresh preparation job and answered
  with the preparing page again. Now the
  nothing-readable verdict of an opened PDF is
  kept like any other showing (a pure function
  of the verified bytes and the language), and
  a finished preparation job's page is served
  as the book itself when the same ask returns,
  instead of a new job preparing the same book
  again -- so any unkept showing still ends its
  opening. Measured on the client's own bomb
  file against the built shelf: polling
  ``/read/`` reaches the honest page, and the
  second opening is direct. Regressions:
  tests/test_clients_04241_fixes.py. Still open,
  named: the search resume re-scanning works
  already indexed (hurried F1); the stocking
  double-click starting two signings (hurried
  F2); the --help dump of technical
  subcommands; the home page opening on the
  showcase instead of the reader's books; the
  double wait (placing, then preparing) before
  a first book; downloads materialising the
  whole work in memory (no streaming yet);
  slowloris inbound with no total bound.
- [x] Release 0.42.43 (2027-01-01): a resumed
  full-text search no longer re-pays the word
  indexes of the books it already read. Hidden
  clients on 0.42.41 (hurried, MÉDIA F1)
  measured a Ctrl-C at 3 s keeping 13 of 49
  books' extracted text, yet the resume saved
  only ~8%: its searching phase swept all 49
  from zero, because the word index a warm
  search answers from was built only in that
  second phase. Now a freshly extracted work's
  word index is built while its verified
  segments are in hand and persisted with its
  text, so an interrupted search leaves each
  finished book fully ready. Measured on the
  49-work starter shelf: the resumed search's
  searching phase fell from ~5.4 s to ~0.4 s;
  what remains is the honest extraction of the
  books never read. Results unchanged (same
  segments, same builder, only earlier).
  Regressions: tests/test_clients_04242_fixes.py.
  Still open, named: the stocking double-click
  starting two signings (hurried F2); the
  --help dump of technical subcommands; the
  home page opening on the showcase instead of
  the reader's books; the double wait (placing,
  then preparing) before a first book; downloads
  materialising the whole work in memory (no
  streaming yet); slowloris inbound with no
  total bound.
- [ ] Release 0.42.53 (staged, not yet
  published): the top-level ``--help`` now
  leads, right after its Portuguese frame,
  with a short Portuguese quick guide to
  the few commands an ordinary reader
  needs -- open the reader, ``commons
  seed`` for the starter commons, ``search``,
  ``list``, ``stats`` and ``doctor`` --
  before the full technical list, which
  stays complete and unchanged (hidden
  clients on 0.42.45-0.42.51 kept finding
  the 359-line English wall undiscoverable:
  ``commons`` at line 152, ``read`` at
  line 301). Regressions:
  tests/test_clients_04253_fixes.py. Still
  open, named: translating the per-command
  help texts themselves; the multi-client
  slowloris and bomb battery still to be
  completed by the hidden technician.
- [x] Release 0.42.52 (2027-01-02): a starter stocking an earlier
  opening consented to and never finished
  now resumes by itself when the reader
  opens -- in the background, under the
  same job machinery as a fresh click,
  with removals respected -- instead of
  waiting forever for a Continue click on
  the shelf (hidden clients on 0.42.51,
  common F1: a shelf closed at 27 of 49
  works stayed there; the seeding itself
  measures ~2 s for all 49). The reader's
  opening line is now Portuguese only and
  carries the address itself (common F3).
  Regressions:
  tests/test_clients_04252_fixes.py.
  Still open, named: the --help dump of
  technical subcommands; the multi-client
  slowloris and bomb battery still to be
  completed by the hidden technician.
- [x] Release 0.42.51 (2027-01-01): a HEAD
  answer from the byte doors now carries
  the honest ``Allow: GET, HEAD`` header
  (200, ranged 206 and 404 alike), and
  Ctrl-C with the reader open ends it the
  same way as at startup: the server closes
  and the command returns 130 with the
  Portuguese interruption line, instead of
  exiting 0 in silence. Hidden clients on
  0.42.50 measured a HEAD download answer
  with no Allow header at all, and a
  Ctrl-C on the open reader leaving exit 0
  and no message. Regressions:
  tests/test_clients_04251_fixes.py.
  Still open, named: the reader announcing
  "open" about a second before the first
  page answers; the --help dump of
  technical subcommands; the multi-client
  slowloris and bomb battery still to be
  completed by the hidden technician.
- [x] Release 0.42.50 (2027-01-01): a
  trickling request head now loses its
  connection at a 15-second total deadline
  (it was 60 s, and the 1-byte/s trickle
  restarted the idle timeout), the 405
  Allow header is honest per route (the
  byte doors announce "GET, HEAD", the
  other addresses "GET, POST" -- HEAD is
  no longer advertised where it is
  refused), the Host guard compares an
  explicit port against the port actually
  served, and Ctrl-C on the starter seed
  before the first work now states the
  numbers ("0 de N; faltam N"). Hidden
  clients on 0.42.49 measured the slowloris
  head alive past 40 s, HEAD refused with
  Allow announcing HEAD, and a Host with
  a foreign port accepted. Regressions:
  tests/test_clients_04250_fixes.py; the
  older Allow expectations in
  test_bc_window_head_zero_and_pen_name
  and test_clients_04229_fixes updated to
  the honest per-route announcement, and
  test_reader now checks the served port.
  Still open, named: Ctrl-C during the
  interpreter's own import (~0.3 s) can
  still show a traceback -- no LIV code
  runs that early; the --help dump of
  technical subcommands; the startup
  silence before the opening line.
- [x] Release 0.42.49 (2027-01-01):
  Ctrl-C on the starter seed now
  states the numbers, and the reader says it
  is opening. Hidden clients on 0.42.48
  measured (common and hurried, MEDIA) a seed
  interrupted with 18 of 49 works ready
  printing only the generic interruption
  line, although the search on the same
  version already said its counts; and
  (hurried, MEDIA) the reader taking
  3.44-5.01 s to start with the banner only
  at ~1.95 s. The seed handler now tracks the
  last progress count and, on Ctrl-C, prints
  ready/total/remaining in Portuguese and
  returns 130; ``read`` prints "Abrindo o
  leitor..." (flushed) before the shelf
  loads. Regressions:
  tests/test_clients_04249_fixes.py; the two
  reader-startup tests now expect the opening
  line first and the URL line second. Still
  open, named: the --help dump of technical
  subcommands; HEAD answered 405 while Allow
  advertises it; the Host guard ignoring the
  port; the home page opening on the
  showcase; the double wait before a first
  book; downloads materialising the whole
  work in memory (no streaming yet); the
  cold first search (~12-21 s, progress
  visible).
- [x] Release 0.42.48 (2027-01-01): the
  full-text search now shows, while it works,
  the count that is already saved -- and a
  slow book can no longer freeze it. Hidden
  clients on 0.42.47 measured (hurried, ALTA)
  the visible count sitting at "0 de 49" for
  ~2 s and lagging the saved count (visible 4
  while 6 were saved; 30 while 33), and
  (technical, MEDIA) progress intervals of
  1.19-1.91 s with jumps 0 -> 6 -> 9 and no
  sign of life inside one book. Two causes:
  the node called progress only *before* each
  work, and the CLI printed at most once a
  second or every tenth work, so completions
  never reached the screen. The node now
  calls progress again the moment a work is
  finished -- in the reading phase, after its
  index is saved -- and repeats the call
  every half second from a heartbeat thread
  while a single work is still being read or
  searched (a heartbeat that raises never
  breaks the search); the CLI prints every
  change of count and turns a repeated count,
  once a second, into an "ainda nesta obra"
  line. Regressions:
  tests/test_clients_04248_fixes.py (the
  visible count is the saved count when each
  book lands; a 1.3 s book gets heartbeat
  calls with no gap of a second; the CLI
  prints every count, not every tenth).
  Gate fix before publishing: the call that
  moves the count names the NEXT work, never
  the finished one -- ``current`` means "the
  work now in hand" to the reader's status
  page ("Agora: ..."), and naming the
  finished book broke the sign-of-life
  status tests in the full suite; a
  regression pins the naming.
  Still open, named: the reader's cold start
  (~3.95 s to the first page with no
  "abrindo..." line) and the occupied-port
  warning taking ~2.64 s; the seed's Ctrl-C
  without numbers; the --help dump of
  technical subcommands; the home page
  opening on the showcase instead of the
  reader's books; the double wait (placing,
  then preparing) before a first book;
  downloads materialising the whole work in
  memory (no streaming yet).
- [x] Release 0.42.47 (2027-01-01): a resumed
  full-text search now says, in numbers, what
  was saved and what is left, and a hard stop
  early in the first search no longer throws
  away the books already read. Hidden clients
  on 0.42.45 (hurried, MÉDIA) measured a resume
  saving only 18-28% after an early
  interruption, while the interrupt message
  said only that the search "continues where
  it stopped". The index used to be persisted
  only every fifth fresh extraction, so a
  hard stop (kill, power, a closed terminal --
  no cleanup handler runs) could lose the
  first four books read; now every one of the
  first ten extractions is saved as it lands
  and later saves happen at least once a
  second of extraction work. The node exposes
  ``fulltext_resume_counts`` (ready, total)
  and the CLI interrupt message states them
  ("Já ficaram lidas e guardadas X de Y
  obra(s); faltam Z"), including the
  all-ready case; the CLI progress lines also
  refresh at least once a second instead of
  sitting frozen between every-tenth lines.
  Regressions: tests/test_clients_04247_fixes.py
  (a hard stop after three books loses none of
  them, with no cleanup save; counts are real;
  the CLI message states them). Still open,
  named: the technician battery A-G on the
  current release (awaiting the author's word,
  already communicated); the --help dump of
  technical subcommands; the home page opening
  on the showcase instead of the reader's
  books; the double wait (placing, then
  preparing) before a first book; downloads
  materialising the whole work in memory (no
  streaming yet); the reader's cold start.
- [x] Release 0.42.46 (2027-01-01): the
  starter stocking no longer runs in silence,
  and its result speaks Portuguese. Hidden
  clients on 0.42.45 measured a plain
  ``commons seed`` mute for 3.88 s, a repeated
  seed mute for 2.26–2.89 s, and the second
  process of a double click waiting 6.33 s
  mute on the stocking lock, while the result
  line was English-only ("Starter commons
  published / already-current"). The CLI seed
  now prints its first line before any work
  and one progress line per work; a stocking
  that has to wait on the cross-process lock
  says so once, through a ``wait_notice``
  callback on ``seed_starter`` /
  ``seed_starter_one``, and explains the
  finished work will be reused, not
  duplicated; the result line is Portuguese
  ("Acervo inicial publicado / já estava
  atual", with added/already counts in
  Portuguese). Regressions:
  tests/test_clients_04246_fixes.py (notice
  fires exactly once while the lock is held,
  never when it is free; CLI output from the
  first line). Still open, named: the --help
  dump of technical subcommands; the home
  page opening on the showcase instead of
  the reader's books; the double wait
  (placing, then preparing) before a first
  book; downloads materialising the whole
  work in memory (no streaming yet); the
  resumed search's early-interruption
  savings and its honest remaining count.
- [x] Release 0.42.45 (2027-01-01): a request
  head that never finishes now loses its
  connection, however slowly its bytes arrive.
  Hidden clients on 0.42.33 (technical, MÉDIA)
  measured a slow-loris trickle (one byte every
  few seconds, always inside the inactivity
  window) holding a serving slot past 150 s;
  re-measured on 0.42.44, a 12 s trickle still
  held the reader's only slot while a complete
  request was refused 503. Every handler on the
  bounded servers (shelf, reader, relay,
  rendezvous, punch bridge) now carries a total
  head deadline (60 s for the request line plus
  headers, ``HeadDeadline`` in httpserver.py):
  a watchdog shuts the socket down when the
  head has not completed in total time, the
  blocked read ends, and the slot frees. A
  slow-but-complete head inside the bound and
  keep-alive reuse are untouched. Regressions:
  tests/test_slowloris_head_deadline.py.
  Honest limit: the total deadline covers the
  head; a body that keeps moving inside the
  inactivity window is still bounded only by
  inactivity and the handlers' size caps.
  Still open, named: the --help dump of
  technical subcommands; the home page opening
  on the showcase instead of the reader's
  books; the double wait (placing, then
  preparing) before a first book; downloads
  materialising the whole work in memory (no
  streaming yet).
- [x] Release 0.42.44 (2027-01-01): a double
  click on the starter stocking is one job, not
  two. Hidden clients on 0.42.41 (hurried, MÉDIA
  F2) ran two stocking processes at once: each
  loaded the empty shelf, each signed its own
  starter series, and the last save silently
  discarded the other's series. Stocking now
  takes an OS file lock on the shelf
  (``stocking.lock``, released by the OS if the
  holder dies, so no stale lock can refuse a
  later stocking): the second stocking waits,
  reloads the shelf from disk, and reports the
  finished work as already here. The one-book
  showcase shelving takes the same lock.
  Regressions: tests/test_clients_04243_fixes.py
  (two stale-snapshot nodes in threads, and two
  concurrent CLI processes). Still open, named:
  the --help dump of technical subcommands; the
  home page opening on the showcase instead of
  the reader's books; the double wait (placing,
  then preparing) before a first book; downloads
  materialising the whole work in memory (no
  streaming yet); slowloris inbound with no
  total bound (closed in 0.42.45).
- [x] Release 0.42.41 (2027-01-01): the first
  full-text search from the command line is no
  longer silent, and interrupting it no longer
  throws its work away. Hidden clients on
  0.42.40 (hurried, HIGH) measured the first
  ``search --full-text`` at 13.2 s of total
  silence -- the reader's waiting page had a
  progress callback, the CLI passed none -- and
  a Ctrl-C at 2 s after which the rerun paid
  the whole cost again, because extracted text
  reached disk only at the search's very end.
  The CLI now narrates real counts on stderr
  (first line at once, then every ten works and
  at each phase's end; stdout stays the answer
  alone), the index is persisted every five
  fresh extractions, and Ctrl-C saves what was
  read, says so in Portuguese, and exits 130.
  Measured on a cold 49-work starter shelf:
  first progress line at 0.77 s, cold search
  11.73 s (same cost, now visible), an interrupt
  at 3 s leaving a 3.8 MB index on disk and the
  rerun finishing in 9.81 s from it. Hidden
  clients on 0.42.40 otherwise: common 9/10,
  technical 8/10 provisional (hostile EPUB/PDF/
  bundle/search costs all bounded; the live
  reader battery is named below). Regressions:
  tests/test_clients_04240_fixes.py. Still open,
  named: the technical client's live reader
  battery (wrong Host, tokenless POSTs, odd
  paths, isolated zip-bomb extraction cost);
  the cold cost itself behind the waiting page;
  the --help dump of technical subcommands; the
  home page opening on the showcase instead of
  the reader's books; the double wait (placing,
  then preparing) before a first book;
  downloads materialising the whole work in
  memory (no streaming yet); slowloris inbound
  with no total bound.
- [x] Release 0.42.40 (2027-01-01): the showcase's
  conditional answer no longer pays for the bytes
  it does not send. Hidden clients on 0.42.39
  (technical, LOW) measured a 304 from
  ``/showcase/book.epub`` at 33-81 ms against
  1-2 ms on the shelf download: the route unpacked
  the bundled book and hashed it before the
  If-None-Match header was ever read. The bundled
  entry already pins the exact bytes' sha256, and
  the portrait copy is pinned in the showcase
  module, so both showcase routes now answer a
  matching conditional request from the pinned tag
  alone -- nothing unpacked, decoded, or hashed --
  while a mismatched validator still earns the
  whole body, hash re-checked on the way out. The
  portrait's decoded bytes are also kept once per
  process instead of decoded on every request.
  Measured on the exact shipped file: a showcase
  304 answers in about 1.3 ms. Regressions:
  tests/test_clients_04239_fixes.py. Still open,
  named: the first full-text search and the first
  opening of each book still pay their per-work
  cold cost behind the waiting page; the --help
  dump of technical subcommands; the home page
  opening on the showcase instead of the reader's
  books; the double wait (placing, then preparing)
  before a first book; downloads materialising the
  whole work in memory (no streaming yet);
  slowloris inbound with no total bound.
- [x] Release 0.42.39 (2027-01-01): the single-file
  download's checksum sidecar tells the truth
  again. Release 0.42.38 shipped a new
  ``cypherlibrary.pyz`` whose printed fingerprint
  on the download page was correct, but the
  ``cypherlibrary.pyz.sha256`` sidecar beside it
  still carried the 0.42.37 hash, so anyone who
  verified the single file against its sidecar --
  and the automated Windows-installer verification
  on the published site -- saw a mismatch on a
  good file. The sidecar test existed and passed
  before the artefacts were assembled; it was not
  re-run after assembly, which is how the stale
  file shipped. This release rebuilds every
  artefact under the new number, regenerates all
  three sidecars from the exact shipped bytes,
  and the release gate now re-runs the sidecar
  and site checks after assembly, on the final
  tree. Still open, named: the --help dump of
  technical subcommands; the home page opening on
  the showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole
  work in memory (no streaming yet); slowloris
  inbound with no total bound.
- [x] Release 0.42.36 (2027-01-01): a copy the
  reader already holds is not sent again, and the
  first stocking click no longer pays for the
  classics' arrival. Hidden clients on 0.42.35
  (common 9, technical 9.5, hurried 9) named two
  LOW findings. (1) Every byte door sent a strong
  ETag, but an exact If-None-Match still received
  200 with the whole body (244,281 bytes in the
  measured case) instead of 304 with none; the
  ranged answer now honours If-None-Match --
  exact, in a list, weak-prefixed, or * -- before
  any Range, on the shelf download and the
  showcase download alike (RFC 9110 13.1.2 and
  13.2.2). (2) POST /starter-works answered in
  1.09-1.14 s because the first click in a fresh
  process paid the bundled classics' import
  (measured 0.67-0.73 s from the shipped .pyz
  against 0.06-0.10 s from a source checkout);
  the reader server now warms the starter-works
  build in a background thread at startup, the
  same remedy the text extractors already had,
  so the cost is normally paid while the first
  page is being read, not inside the click. A
  stocked shelf's repeat POST measured 0.045 s
  locally, and the exact .pyz's second click
  0.002 s; a click landing in the first fraction
  of a second, while the warm-up is still
  running, can still wait for its remainder
  (measured 1.032 s for a click 0.2 s after a
  cold start in the acceptance run).
  Regressions: tests/test_clients_04235_fixes.py.
  Still open, named: the --help dump of technical
  subcommands; the home page opening on the
  showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole
  work in memory (no streaming yet); a peer
  dripping its headers byte by byte past the
  body's total bound; slowloris inbound with no
  total bound.
- [x] Release 0.42.35 (2027-01-01): the home
  keeps the starter promise too, the showcase
  download sends the same hardening as the shelf's,
  and a killed key creation leaves nothing behind.
  Hidden clients on 0.42.34 (common 9, technical 9,
  hurried 9) converged on three LOW findings. (1)
  After the first book landed, the home / Showcase
  stopped offering the remaining starter works --
  only the Shelf did -- so completing the
  collection from the front door meant discovering
  the offer lived elsewhere. The offer is now one
  shared helper (_starter_offer) that both the
  Shelf and the home render while starter works
  are missing and no stocking strip is speaking.
  (2) /showcase/book.epub sent no
  Content-Security-Policy while the shelf's own
  downloads send CSP: sandbox; both doors now send
  it. (3) Killing the server mid-stocking left
  orphaned .curator.key-*.tmp files -- key material
  -- in the shelf folder; opening a shelf now
  sweeps key temporaries older than 60 seconds
  (a real creation's write+fsync+link finishes in
  well under a second, so only a dead process's
  leftovers are ever old enough), never touching a
  fresh temporary or another key's files.
  Regressions: tests/test_clients_04234_fixes.py.
  Still open, named: the home page opening on
  the showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole
  work in memory (no streaming yet); a peer
  dripping its headers byte by byte past the
  body's total bound; slowloris inbound with no
  total bound.
- [x] Release 0.42.34 (2026-12-31): the shelf
  keeps the starter promise, and a stocking only
  settles its own consent. Hidden clients on
  0.42.33 (common 7.5, technical 7.5, hurried 7.5)
  found the promise broken in two places. Common
  ALTA-1: the stocking page says the other starter
  works are "one button away, on your shelf", but
  once the first work landed the Shelf carried no
  starter-works button at all -- the form survived
  only buried in Help, so the starter collection
  went invisible. The Shelf itself now offers the
  same button, under the same name, while starter
  works are still missing and no stocking strip is
  already speaking. Hurried MEDIA-ALTA: relaunch
  with an interrupted starter consent pending,
  click the showcase book instead of continuing,
  and the finished one-book shelving cleared the
  OTHER action's consent from disk -- noting the
  new click overwrote it, and finishing cleared
  what was left -- so the continuation offer
  vanished from home and shelf in silence. A
  consent is now noted and cleared only by its
  own action; the first pending consent stands
  until its own action settles it. Regressions:
  tests/test_clients_04233_shelf_starter.py.
  Still open, named: the home page opening on
  the showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole
  work in memory (no streaming yet); a peer
  dripping its headers byte by byte past the
  body's total bound; slowloris inbound with no
  total bound.
- [x] Release 0.42.33 (2026-12-31): the stocking
  click itself starts the work. The 0.42.32 entry
  recorded the hurried client's double-click finding
  as a harness artefact because a browser following
  the waiting page's refresh lands safely -- true,
  and unchanged. What remained real underneath it
  (hurried F2, MEDIUM): the consented step was only
  claimed by that refresh, so a tab closed in the
  refresh's breath, or any answer that never led to
  the step address, silently undid the click and the
  shelf stayed empty with no error anywhere. The
  token-guarded POST now claims its own step in the
  same breath -- the click is the start, the waiting
  page only a window on work already running -- and
  regression tests stock a shelf from one click and
  from a double click without following any refresh
  at all (49 works, exactly once). Closing the
  program mid-stocking now also keeps the works
  already shelved and the interruption admission, as
  before. Still open, named: the home page opening
  on the showcase instead of the reader's books; the
  double wait (placing, then preparing) before a
  first book; downloads materialising the whole work
  in memory (no streaming yet); the first global
  full-text search's cold ~12 seconds; a peer
  dripping its headers byte by byte.
- [x] Release 0.42.32 (2026-12-31): a dripping peer
  can no longer hold a sync open. Hidden clients on
  0.42.31 (manual 8, technical 8, hurried 7.5) found
  one pathological cost (technical F1, MEDIUM): the
  sync socket timeout is an inactivity timeout that
  every arriving byte restarts, so a peer dripping
  one byte per second was refused only when it gave
  up itself (35.7 seconds), and a body drip that
  never ends would have held the round without any
  bound at all. One response now also has a total
  time bound -- six inactivity windows, checked
  between arrivals of bytes -- and a body that does
  not finish fails the round in integrity words,
  its works left pending for another peer; measured
  against the same drip server, the published
  0.42.31 was still waiting at a 20-second
  observation cap where 0.42.32 refuses in 3.5
  seconds at a half-second inactivity timeout, and
  a slow-but-honest peer at ~13 KB/s syncs byte for
  byte as before. The hurried client's headline
  finding (a double click cancelling the starter
  stocking) did not reproduce when the waiting
  page's own address is followed the way a browser
  follows it -- both clicks land on the one step,
  and the shelf fills to 49 either way; it is
  recorded as a test-harness artefact, not a flaw.
  Still open, named: a peer dripping its *headers*
  byte by byte is bounded only by the inactivity
  timeout inside the HTTP parser; the home page
  opening on the showcase instead of the reader's
  books; the double wait (placing, then preparing)
  before a first book; downloads materialising the
  whole work in memory (no streaming yet); and the
  first global full-text search's cold ~12 seconds.
- [x] Release 0.42.31 (2026-12-31): walking the
  parts saves the place, and no false interruption
  is admitted. Hidden clients on 0.42.30 (manual
  7.5, technical 7.5, hurried 6) found reading
  without "Mark here" saving no place at all
  (hurried HIGH: part 4 of 7, home, reopen -- part
  1, no Continue card); a false "starter works
  interrupted" strip on every page after the
  showcase's one-book success, whose Continue
  button would have stocked all 49 works the
  reader had just declined (manual + hurried
  MEDIUM, convergent); a one-address sync dying
  with a raw BadStatusLine traceback against a
  peer that answers non-HTTP (technical MEDIUM);
  and the showcase's own files ignoring Range with
  no validator anywhere (technical LOW x2). An
  explicit part navigation now records the place,
  forward only -- a marked place, its note, and a
  finished book are untouched, and merely opening a
  book records nothing; a finished showcase run
  settles its consent, and the strip answers a
  showcase consent about that one book only; the
  peer fetch refuses a non-HTTP answer in integrity
  words; and every byte door shares the ranged
  answer under a strong ETag, a mismatched If-Range
  earning the whole current body. Still open,
  named: the home page opening on the showcase
  instead of the reader's books, the double wait
  (placing, then preparing) before a first book,
  the stocking page's 5-second refresh, downloads
  materialising the whole work in memory (no
  streaming yet), and the 13-destination top bar.
- [x] Release 0.42.30 (2026-12-31): the showcase's
  "Read now" shelves that one book, downloads answer
  a HEAD probe, and a catalog-only book says so.
  Hidden clients on 0.42.29 (manual 7.5, technical
  8.5, hurried 6.5) found the showcase click placing
  all 49 starter works before the one book asked
  for (hurried HIGH, manual MEDIUM), HEAD refused
  405 on every route including the resumable
  download the previous release had just shipped,
  and a catalog-only work's reading/download
  addresses answering the generic "may have been
  removed". `seed_starter_one` now shelves exactly
  the showcase book under the same signing rules,
  publishing no collection (the starter collection
  still lists the whole commons when the starter
  button runs); HEAD answers the byte doors -- a
  book's download and the showcase's own files --
  with the GET's headers and no body, and stays a
  refusal elsewhere; and a catalog-only address
  answers 404 with the true state and the doors a
  copy can arrive through. Still open, named: the
  home page opening on the showcase instead of the
  reader's books, reading without "Mark here"
  saving no place, the stocking page's 5-second
  refresh against a ~2-second stocking (kept at 5
  for now: the a11y cost of faster reloads is named
  in the code, and the showcase fix removes the
  worst wait), and the 13-destination top bar.
- [x] Release 0.42.29 (2026-12-31): an empty-shelf
  search says its verdict once, and a book download
  can resume. Hidden clients on 0.42.27 (manual 8.5,
  technical 7.5, hurried 8.5) found the empty-shelf
  search repeating itself -- "No matches" twice and
  "keeps no books yet" twice, with the starter block
  in between -- and downloads with no way to resume,
  so an interrupted download of a large book started
  again from zero. The verdict now stands once at
  the top, the starter form follows without repeating
  the sentence, and the real-paths paragraph no
  longer opens with a second "No matches"; downloads
  answer `Accept-Ranges: bytes`, serve one byte
  range as 206 with `Content-Range`, refuse an
  unsatisfiable range as 416, and ignore a malformed
  or multi-range header by serving the whole verified
  book. Still open, named: the showcase "Read now"
  placing all 49 starter works before one book, and
  the home page opening on the showcase instead of
  the reader's books.
- [x] Release 0.42.28 (2026-12-31): hostile
  spellings are refused in words, and the first
  stocking waiting page no longer hammers the
  shelf. Hidden clients on 0.42.27 (manual 8.5,
  technical 7.5, hurried 8.5) found `sync` letting
  a space/tab/control character in the host, a
  non-numeric port, embedded credentials and a
  fragment past its check -- the HTTP stack then
  answered with a raw traceback, or dialed the
  credential as part of the host and echoed it;
  `check-release` dying with a raw RecursionError
  on a manifest nested thousands of levels deep,
  while the same file was refused in plain words
  by import-catalog; and the first stocking
  waiting page refreshing at zero seconds (228
  requests in 2.9 seconds for one wait). Sync now
  judges every URL with `is_valid_peer_address`,
  the judge peer announcements already use, before
  anything dials, and its refusal strips any
  userinfo it shows; the release manifest goes
  through `loads_bounded_json`, the bounded parser
  every other hostile-input importer uses; and the
  first waiting page waits one second -- still
  effectively immediate, and bounded to one
  request per second. Still open, named: the
  showcase "Read now" placing all 49 starter works
  before one book, resumable downloads (Range),
  and the empty-shelf search repeating its verdict.
- [x] Release 0.42.26 (2026-12-31): a single EPUB
  chapter past the extractor's ordinary 2 MiB byte
  cap now reads here when its markup is well-formed
  XML inside the declared element caps and the
  whole-book byte cap. Hidden clients on 0.42.25
  (manual 8, technical 8.5, hurried 7) confirmed the
  named gap with synthetic 3 MiB and 20 MiB chapters
  skipped as unreadable, leaving a one-chapter book
  with no readable text at all. The rescue is
  XML-only -- the HTML fallback stays under the
  ordinary cap, because it is far slower per
  paragraph -- and the element caps still refuse a
  crowded oversized chapter by name (measured:
  260,000 minimal paragraphs refused in 0.27 s).
  Still open, named: searching before the starter
  works are placed answers "no matches" as a first
  experience, the empty first screen's volume and
  repetition, the home page opening on the showcase
  instead of the reader's books, the double wait
  (placing, then preparing) before a first book,
  and the 12-plus-destination top bar.
- [x] Release 0.42.25 (2026-12-31): a search during
  the placing of the starter works no longer answers
  as if the missing book did not exist. Hidden
  clients on 0.42.24 (manual 6.5, technical 7.5,
  hurried 5.5) found, at high severity from two
  personas, that searching while the starter works
  were being placed -- running beside the search,
  interrupted with the reader's consent already
  given, or not yet claimed because the reader
  landed on the search page first -- answered "no
  matches" or "this shelf keeps no books yet", with
  the starter button offered as a first run over a
  consent already given. The catalog search page
  now carries the same stocking strip as the
  showcase, the shelf and the work page, before any
  result or non-result: it states the live count
  while placing, admits an interrupted placing and
  offers to continue it, and claims a consented
  step still waiting for its waiting page's refresh
  so arriving here first starts the work. The
  zero-result branch no longer contradicts or
  repeats the strip. Still open, named: a single
  EPUB chapter past the extractor's stated cap
  reads as download-only with no readable text,
  the empty first screen's volume and repetition,
  the home page opening on the showcase, the
  12-destination top bar, and the double wait
  (placing, then preparing) before a first book.
- [x] Release 0.42.24 (2026-12-31): an EPUB with no
  usable chapter list earns reading places, and the
  waiting pages are short and calm. Hidden clients
  on 0.42.23 (manual 5.5, technical 7, hurried 6)
  found, at high severity from all three, that an
  EPUB whose headings earn no index -- a single
  giant chapter, chapters with no headings at all --
  reached the reading page with no entries at all:
  zero "Mark here" controls in every part, no place
  selector, and Continue that could only land at the
  top. Such a book now earns the generated reading
  places every other format already gets (a place at
  a paragraph start every few pages, deterministic
  in the verified bytes), its selector names places
  and says they are places, and Continue lands at
  the marked place in its own part; a book with a
  real heading index keeps its chapters untouched.
  The same clients called the stacked first-read
  waits scary (medium): the preparing and stocking
  pages led with "a minute or more" and stacked
  caveat paragraphs before the book. They now lead
  with the usual case -- a few seconds, longer on a
  slow computer, no number to fear -- the closing
  warning is one short sentence, and the
  re-preparation caveats left the waiting page.
  Still open, named: the empty first screen's volume
  and repetition (805 words, the starter invitation
  said twice around its button), the home page
  opening on the showcase rather than the reader's
  own books, the 12-destination top bar, the footer
  progress form prefilled with the part's opening
  percent beside "Mark here" unexplained, and
  file-metadata years/licenses shown as the file
  states them on the simple record of a hand-added
  book.
- [x] Release 0.42.23 (2026-12-31): every part of a
  long book carries "Mark here", and marking a
  chapter keeps the part the reader stopped in.
  Hidden clients on 0.42.22 (manual 8.5, technical
  6.5, hurried 8.0) found, at high severity from the
  technical client, that the middle parts of one
  giant EPUB chapter carried no "Mark here" at all
  while the footer still promised one under a
  chapter; and that marking that chapter erased a
  part saved by the progress form, so Continue
  returned to the chapter's first part. A part with
  no chapter start of its own now opens with the
  containing chapter's (or reading place's) control
  at its top, named for that chapter; a part before
  the first chapter still gets none. Marking a
  chapter at the saved position keeps the saved
  part, and Continue prefers that really-saved part
  over the chapter's start, as the TXT/MD/PDF page
  already did. Still open, named: the stacked
  first-read wait (shelf seeding, then a long
  chapter's preparing page), the empty first
  screen's volume and repetition, and file-metadata
  years/licenses shown as the file states them on
  the simple record of a hand-added book.
- [x] Release 0.42.22 (2026-12-31): the first save
  cannot trap, the chapter selector follows the
  reading, and a PDF's unshown images are named.
  Hidden clients on 0.42.21 (manual 9.0, technical
  8.5, hurried 8.5) confirmed the 0.42.21 resume
  fixes and found their residue: with no save at
  all yet, the progress form on a reading part
  still opened at "want to read, 0%" and one click
  recorded that from part 7; after a first place
  was saved, the chapter selector stuck on that
  old chapter while the person read on; and a PDF
  whose paintings this reader cannot serve still
  promised its images "shown where the page paints
  them" with not one picture shown. The form
  standing on a reading part now opens with the
  status and percent that part implies (the stale
  base still says nothing was saved); the selector
  opens on the last chapter starting in or before
  the part being read, the saved place only when
  no chapter does; the extractor counts unshown
  paintings and the reading note names the count
  instead of promising them (renderer/11). Still
  open, named: a "Mark here" control on parts with
  no chapter start, and the empty first screen's
  volume and repetition.
- [x] Release 0.42.20 (2026-12-31): the channel's
  new-books list survives a restart. Hidden clients
  on 0.42.19 (manual 8.0, technical 8.5, hurried
  8.0) confirmed, two personas independently, that
  closing and reopening the reader emptied the
  channel page: the list a check had found lived
  only in the reader process, and only a fresh
  check brought it back. The verified list is now
  kept beside the shelf in `channel.json` — written
  by a manual check and by a network round alike,
  through the shared bounded atomic state writer —
  and read back at startup under the same row
  validation the signed catalog itself applies, so
  a damaged or planted file starts the page empty
  and invents no book; a download from the kept
  list still has to match its row's signed size
  and sha256 before anything is shelved. Still
  open, named: a large PDF whose images the reader
  cannot extract is not yet named as image-less on
  its reading page, "Read here" from the shelf or
  search still opens at part 1 despite saved
  progress, and the empty first screen's volume
  and repetition.
- [x] Release 0.42.19 (2026-12-31): a queued
  preparation says it is waiting its turn, and a
  PDF's first preparation is about a third faster.
  Hidden clients on 0.42.18 (manual 7.5, technical
  9.0, hurried 7.0) measured first readings of
  18.9 s (an EPUB) and 21.3 s (a 16 MB PDF), the
  PDF's waiting page showing the counting sentence
  at every poll and never a fraction. Profiling the
  exact books showed the extractor's count does
  flow steadily once a preparation starts -- but
  preparations run one at a time, so a book clicked
  while another was preparing sat in the queue
  under a page claiming it was already being
  counted; that page now says the book is waiting
  its turn until its preparation really begins.
  The same profiling showed PDF extraction
  tokenizing every content stream twice, once for
  the text and once to list the page's images; the
  text pass now collects the painting order in the
  same pass (pinned equal to the old derivation on
  crafted streams, and the extracted text, images
  and links of the 653-page book are byte-identical
  by digest), cutting its first preparation from
  a median 11.2 s to 7.3 s on this machine. Still
  open, named: first-reading speed on a busy
  machine (a cold large book still costs seconds of
  preparation; a prepared one opens at once), the
  channel's new-books list vanishing across a
  restart until the next check, and the empty
  first screen's volume and repetition.
- [x] Release 0.42.18 (2026-12-31): a cut search
  and an over-long header block are named on the
  page. Hidden clients on 0.42.17 (manual 8.5,
  technical 8.0, hurried 5.0) found a catalog or
  inside-the-books search longer than 500
  characters truncated by the server in silence --
  the form reflected the first 500 as if they were
  the whole ask -- and a request whose headings ran
  past the HTTP layer's own limit still answered
  with the stock server's bare English 431 page,
  quoting the internal byte limit. The cut stays,
  and both search pages now say only the first 500
  characters were searched and the rest was not
  looked for; the 431 answer is the reader's own
  page, like 414 and 501 before it, naming no
  internal limit. The same report's `parte=`
  finding did not reproduce on the exact artifact:
  out-of-range and non-numeric asks are already
  named by the part notice. Still open, named:
  first-reading speed (first opening of a large
  book still costs tens of seconds of preparation;
  prepared parts answer in 0.2-1.2 s), the
  "Read now" button stocking all 49 starter works
  before the one book asked for, cold start, and
  the empty first screen's volume and repetition.
- [x] Release 0.42.17 (2026-12-31): the first
  painting of a book's preparation page carries
  its progress, a restored book opens again, and
  search tells the truth during stocking. Hidden
  clients on 0.42.16 found the preparation page's
  first painting with neither bar nor fraction in
  45 of 45 books (the count only appeared at the
  first reload), a removed-and-restored book pinned
  on a finished preparation's page for ever through
  its reading address, and a search made while the
  starter works were being placed answering as if
  nothing were happening, starter button offered
  again. The first page now waits a short moment
  for the extractor's first count and otherwise
  shows an indeterminate bar with a plain counting
  sentence; a finished preparation is never reused
  as still preparing; and a search during stocking
  names the placing under way with its live count.
  Still open, named: first-reading speed (median
  4.35 s on 0.42.16, worst 33 s), the empty first
  screen's volume and repetition, and the low
  findings carried from 0.42.16.
- [x] Release 0.42.16 (2026-12-31): the search box
  moves to the top of the first screen, and the
  network strip stops leading it. Hidden clients on
  0.42.15 measured the plain search box at ~96% of
  the empty first screen -- after the first-run guide
  and the whole showcase card -- and the network
  strip's connect invitation before the starter
  works. The showcase page now offers the search box
  right under the counts on every shelf, and on a
  first run the network strip follows the guide that
  names the network as the last, optional door; a
  stocked shelf keeps the strip up top, where its
  live status belongs. This release also ships the
  0.42.15 open-findings fixes that reached main after
  0.42.15 was published (first-opening progress with
  section/page counts, one chapter selector, named
  invented shelf values, local anti-spam and
  content-safety controls), verified here by the full
  gate. Still open, named: the empty first screen's
  volume and repetition, the web search truncating
  at 500 results without saying so on the page, and
  the low findings carried from 0.42.15.
- [x] Release 0.42.15 (2026-12-25): the empty first
  screen has a search box. The common hidden client
  on 0.42.13 (ALTA) found no search box at all on the
  empty home, while the screen itself said search runs
  locally; the older first-screen rule had removed it
  because it arrived with six filters over zero works.
  Both findings are honoured: over zero records the
  home and the showcase offer the plain box alone —
  one field and the button, no filter fields — the
  search page answers honestly that nothing is here
  yet, and the full filtered form returns by itself
  with the first record. Still open, named: no
  progress count while the starter works stock or a
  book first opens, two identical chapter selectors,
  and the low findings carried from 0.42.13.
- [x] Release 0.42.14 (2026-12-25): the empty first
  screen stops repeating itself. Hidden clients on
  the published 0.42.13 (common 4, hurried 6,
  technical 8) measured the signing warning in three
  wordings and "nothing leaves this computer" four
  times in ~829 words before any book. The first-run
  guide's folded section no longer restates the
  visible lead and the starter form's honest detail
  almost word for word: it keeps the authors, the
  CC0 texts and the per-work rights in one short
  paragraph, and the lead no longer repeats the
  no-network fact the form states beside the button.
  Every truth the old text stated stays on the page
  (pinned by the first-screen truth tests); the page
  is 804 words. Still open, named: no search box on
  the empty first screen, no progress count while
  the starter works stock or a book first opens,
  two identical chapter selectors, and the low
  findings carried from 0.42.13.
- [x] Release 0.42.13 (2026-12-25): a redirect away from
  the named shelf is a refusal in words, never a
  traceback. Hidden clients on the published 0.42.12
  (common 7, hurried 7, technical 7) found one high
  against the 0.42.12 claim itself: `sync` against a
  peer answering `/catalog` with a redirect to another
  address dumped the same-origin handler's raw
  `IntegrityError` as a traceback -- the refusal was
  always correct and fail-closed, but the CLI's sync
  handler named only URLError/OSError/ValueError, and
  the lazy loader had not bound `IntegrityError` for
  the sync commands at all. Both are fixed, with the
  generic integrity refusal worded too. The same round
  fixes a low: `rendezvous-fetch` judged PyNaCl before
  the server URL, masking a mistyped URL behind an
  unrelated refusal; the URL is judged first now, like
  `rendezvous-lookup`. Still open, named: the honest
  warning repeated on the empty first screen
  (measured this round by two personas: the signing
  warning appears three times in six blocks, ~829
  words before any book), the starter stocking and
  the first reading of each book showing no progress
  count, no search box on the empty first screen, two
  identical chapter selectors in the reading page, an
  invented stocking address claiming its stocking
  finished, a finished stocking address answering a
  friendly 400, a huge `parte=` warning truncating the
  asked number without saying so, invented shelf
  sort/filter values silently ignored, a short
  /channel/downloading address answering a generic
  404, download filenames dropping accents, a HEAD
  request to a download refused 405, and `--help`
  opening with fifty English commands.
- [x] Release 0.42.9 (2026-12-25): a channel download
  answers at once with a waiting page, repair stops
  telling the reader to delete the one file recovery
  reads, and the stopped place punctuates the same on
  every surface. Hidden clients on the published
  0.42.8 (common 8.5, hurried 8, technical 9) found
  one medium and two new lows. (1) The medium: the
  channel download POST answered nothing until the
  whole book arrived -- 7.7 silent seconds for a
  16 MB book -- and a double click waited it out again
  and claimed the same fresh success. The download now
  runs as a background job behind a waiting page that
  reloads every two seconds and shows the real elapsed
  time (no fraction is invented); a second click on
  the same book joins the same job, and a click after
  the book is held says an earlier click already
  downloaded and verified it. (2) N1: for an unreadable
  ``reading.json``, ``repair`` said "deleting it is
  safe" against the doctor's advice on the same file;
  repair now gives the doctor's advice for that file
  (do not delete it -- opening LIV keeps the damaged
  original aside under a dated name and brings back
  the records that still check out), and still calls
  every other derived file disposable. (3) N2: a
  marked chapter title with no final punctuation
  gained its full stop on the reading page but not on
  the record page; every surface now renders the
  stopped-place sentence through the one rule. Still
  open, named: a comment with stars shown as a
  "Review" (a protocol decision, not a rendering
  fix), the site/programme count bridge, the honest
  warning said three times on the first screen, two
  identical chapter selectors in the reading page, an
  invented stocking address claiming its stocking
  finished, and a finished stocking address answering
  a friendly 400.
- [x] Release 0.42.6 (2026-12-25): a failed channel
  download speaks the check's one plain sentence, and a
  double click can no longer shelve a book twice. Hidden
  clients on the published 0.42.5 (common 7.5, technical
  8.5, hurried 8.0) found both edges. (1) The catalog
  check's failure was localised, but the same failure at
  the download step answered in English ("could not
  download 'Dom Casmurro'; nothing was shelved ...",
  technical); ``download_book`` now raises exactly the
  check's sentence, word for word, so the one localised
  entry covers both steps and no raw transport text
  reaches the reader. (2) Two concurrent clicks on
  "Download verified copy" for a large book fetched the
  bytes twice and signed two catalog records for one
  work, leaving a permanent duplicate card (hurried);
  downloads now serialise per book across every caller
  in the process, a book already held is reported
  ``already_held`` without fetching or signing again,
  and the automatic channel round does not charge the
  download budget for a book a manual click shelved
  first. Still open, named: repeated count/progress
  phrases (common F2), and the smaller F4-F8 items.
- [x] Release 0.42.5 (2026-12-25): the stale progress
  form fix now covers the page opened before the first
  save, and a failed new-books check speaks plainly.
  Hidden clients on the published 0.42.4 (common 8.5,
  technical 8.5, hurried 9.0) found the two edges. (1)
  A progress form rendered before any progress existed
  carried no base state at all, so a newer first save
  from another tab (80%) was still rewound in silence
  by that form (80 -> 50, technical F1); the form now
  carries an explicit empty base, the handler turns it
  into a base no real saved state can equal, and the
  stale check refuses the rewind with the newer
  percent named -- while a first save from a form
  whose shelf still has none lands normally. (2) A
  failed "Check for new books" answered with the raw
  transport error (``urlopen error [SSL:
  WRONG_VERSION_NUMBER] ...``), incomprehensible to
  an ordinary reader (hurried F1); channel check and
  download failures now carry one plain sentence and
  never the raw error (the cause stays chained for
  debugging), and the reader's channel page shows the
  sentence in the reader's language. Still open,
  named: repeated count/progress phrases on the
  stocking, full-text search and reading pages
  (common F2 on 0.42.4), and the smaller F4-F8 items.
- [x] Release 0.42.4 (2026-12-25): a stale progress form
  can no longer rewind a newer save, a second tab can no
  longer sign a duplicate note, the listing family leads
  in Portuguese, and ``add`` refuses symbolic links and
  works over the shared per-work cap. Hidden clients on
  the published 0.42.3 (common 8, technical 6.5, hurried
  7) confirmed the failures. (1) The progress form now
  carries the saved state it was rendered from; a form
  submitted after a newer save landed is refused with
  the newer percent named and nothing changed, while a
  form rendered from the current state may still step
  back on purpose (hurried F2, was silent data loss).
  (2) The reader refuses an exact duplicate of the
  shelf's own note about a work -- each tab renders its
  own submission id, so per-submission idempotence could
  not see the second tab (hurried F1); the words are
  handed back on the error page, never lost. (3) Every
  CLI listing (health, trust list, peers, holders list,
  note list, pledge list, key list/status, collection
  list, follow list, policy show, reputation) now leads
  in Portuguese, with the English lines unchanged under
  their label, as ``stats`` and ``doctor`` already did
  (technical F1). (4) ``add`` refuses a symbolic link
  instead of signing whatever it points at (technical
  F2), and refuses, from the size stated before any
  read, a work over the 512 MiB cap fetch-list and bulk
  import already share (technical F3); the bulk
  oversize message no longer promises ``add`` would
  take it. (5) An oversize bundle refusal now states
  the cap and the guaranteed floor separately
  (technical F5). Still open, named: the stocking count
  shown outside the stocking page can still disagree
  with the shelf header mid-stocking, and repeated
  count phrases on the stocking/search pages (common
  on 0.42.3).
- [x] Release 0.42.3 (2026-12-25): oversize refusals stop
  inventing the file's size, and the progress file LIV
  itself writes is no longer called damaged. Hidden
  clients on the published 0.42.2 (common 8.0, hurried
  7.5, technical 6.0) confirmed two reporting flaws.
  (1) ``import-directory`` and ``fetch-list`` read at
  most cap+1 bytes, then reported that truncated count
  as the file's size ("directory file is 4194305 bytes"
  for a 5 MB file); both refusals now state the cap and
  the guaranteed floor ("exceeds the cap of 4194304
  bytes; at least N bytes long"), true for a capped read
  and for whole bytes alike. (2) ``reading.json`` is a
  JSON list -- that is what ``ReadingState`` writes and
  loads -- but the ``stats`` damage check added in
  0.42.2 and the doctor's derived-file check both
  expected an object, so every healthy shelf that had
  saved reading progress was told its progress file was
  damaged and "not being loaded" while the reader loaded
  it fine; both checks now expect the list, the doctor
  counts junk entries inside the list, and a wrong-shape
  file is still named ("should hold a JSON list").
  Still open, named: the English-only listing commands
  (health, trust list, peers, and kin), cross-tab
  duplicate notes, silent progress regression from a
  stale form, and the stocking count outside the
  stocking page.
- [x] Release 0.42.2 (2026-12-25): damaged state files are
  named wherever their counts are shown, and repair's
  machine summary counts what its exit code counts.
  Hidden clients on the published 0.42.1 (common 8.0,
  hurried 7.5, technical 5.5) confirmed the technical
  residuals: (1) ``stats`` read a ``notes.json`` /
  ``holdings.json`` / ``reading.json`` holding JSON
  ``null`` (or the wrong shape, or unparseable bytes) as
  a legitimate zero in silence; it now names each damaged
  file in Portuguese, says what it held is not being
  loaded and that no book is lost, and points at
  ``doctor``. (2) ``repair --json`` reported
  ``summary.unrepairable: 0`` on runs whose exit code was
  1 because the only problem was a blocking skip; the
  summary now carries ``blocking_skipped`` and
  ``problems`` -- the count the exit code answers to --
  and a ``manifests.json`` holding ``null`` counts once,
  not twice (the per-work "pinned but no manifest"
  echoes of that one file are suppressed; the file-level
  report keeps the remedy). (3) The doctor's Portuguese
  suggestions for derived files now name the file, like
  the English detail always did. Still open, named: the
  cap+1 size wording in import-directory / fetch-list
  refusals, the English-only listing commands (health,
  trust list, peers, and kin), cross-tab duplicate notes,
  and silent progress regression from a stale form.
- [x] Release 0.42.1 (2026-12-25): the terminal's refusals
  speak Portuguese first and name the field at fault.
  Hidden clients on the published 0.42.0 (common 9.5,
  hurried 7.8, technical 6.5) agreed on the top flaw
  (F3): several real refusals arrived in English only --
  a bad search filter, a refused fetch list, a refused
  peer directory, and above all ``add``, whose catalog
  validation named no field and no problem, so a title
  with a line break and a hostile ANSI title met the
  same sentence and the person typing had nothing to
  fix. (1) ``CatalogRecord.field_problems`` names each
  signer-supplied field's problem (oversized, with the
  limit and the count; line breaks or tabs; control or
  direction-override characters; a blank title), and
  ``Node.add_work`` refuses with those names; an
  equivalence battery proves accept/reject is unchanged.
  (2) The CLI refusals -- add (validation, missing
  title, bad year), search filters (including --limit,
  the facet/full-text clash, and no query at all),
  fetch-list, and import-directory -- now lead with a
  plain Portuguese sentence saying what happened and
  that nothing was done, keeping the English as the
  labelled technical detail. (3) The search year
  message names its range (-10000 to 10000) instead of
  telling a person who typed 99999 that it "must be a
  year". The same clients verified F4 closed: a wrong
  ``parte=`` in the reader is named on the page, in
  Portuguese, never a silent landing elsewhere.
- [x] Release 0.42.0 (2026-12-25): the terminal starts by
  loading only what the command uses, Ctrl-C is a sentence
  instead of a traceback, repair's summaries count what its
  exit code counts, the doctor reads inside derived files,
  and the stocking strip speaks on the add and work pages.
  Hidden clients on the published 0.41.0 (common 8,
  hurried 6.5, technical 8): the hurried front's HIGH was
  the startup itself -- every trivial command paid 2-3 s of
  imports, while --version proved a fast path existed only
  for the version. (1) Selective per-command loading:
  building the parser now imports only the catalog (the
  drill scenario names stopped being argparse choices --
  an unknown name is refused by the drill handler with the
  known names and the same exit 2 -- because the choices
  list alone dragged in the whole shelf), and after parsing
  each command loads only its own heavy modules; measured
  in modules a fresh interpreter ends with, --help 47 -> 5,
  doctor 47 -> 15, list/stats 47 -> 28 (the shelf's own
  chain), check-release 6. (2) Ctrl-C anywhere in a command
  now prints one Portuguese sentence (nothing was deleted;
  re-running continues where that makes sense) and exits
  130 instead of a raw KeyboardInterrupt traceback with
  zipimport frames. (3) Repair on notes.json holding null
  exited 1 while its Portuguese headline said "nothing to
  repair" and its English result said "0 problem(s) repair
  cannot fix": the summaries now count blocking skips,
  through one unfixable_count the exit code also uses.
  (4) Doctor certified an object of junk inside
  holdings.json/reading.json as healthy because only the
  top-level type was checked; entries their own loaders
  drop (bad work ID, wrong value shape, a reading entry
  its validator refuses) are now named with a count.
  (5) The stocking strip, which already spoke on the home
  and the shelf, now also speaks on the add page and the
  work page -- the two pages a person lands on after
  adding their own book during a stocking.
- [x] Release 0.41.0 (2026-12-25): a central state file
  holding null no longer softens repair's verdict, and
  *Minha Formação* joins the shelf. Hidden clients on the
  published 0.40.16 (common 8.5, technical 6.5; the hurried
  front was stopped again by an execution-risk check and
  its startup focus was measured by the integrator instead:
  on the exact .pyz, --version 0.24 s, --help 1.31 s, list
  1.52 s, stats 1.77 s, search 1.47 s on a small shelf --
  and removing main's eager heavy load changed none of
  them, because building the parser itself resolves the
  lazy names; the import cost is the zip, named in the
  queue, not papered over). (1) Repair on a shelf whose
  trust.json or policy.json held the JSON value null named
  nothing at all and exited 0, while doctor reproved the
  same file and the shelf refused to start: read_state
  cannot tell an absent file from a null one, so the
  fail-closed check now names a present null object file
  as a problem repair cannot fix. (2) The central list
  files' null skip is now blocking, so repair's exit code
  and ok agree with doctor's exit 1 for the same damage;
  derived files keep their non-blocking named skip.
  (3) Doctor's unverifying-note finding now names
  notes.json. New book: *Minha Formação*, Joaquim
  Nabuco's intellectual autobiography, the Rio de Janeiro
  and Paris printing of 1900 proved on its title page and
  period cover -- no edition number stated, so no
  first-edition claim; preface, dedication and the four
  notes are the author's own, the quoted third parties
  identified all died by 1923, and every declared limit
  (quotation-sweep enumeration, unreverified Tacitus
  translator dates, reported speech of unnamed
  contemporaries) travels in the edition text, the
  piece-by-piece license and its Portuguese rendering.
  Genre tags, settled facts only: autobiografia,
  abolição, escravidão, história -- never ficção. Now
  53 classics, 58 files, 54 cards, 45 Portuguese EPUBs
  inside the program (12,179,918 bytes), starter 49.
  The signed new-books catalog still carries 51: the
  curation key lives outside the repository, so the
  seven newest books travel in the program and on the
  site, not yet through that channel. Honest limits:
  there is no living volunteer network -- the network
  is opt-in and off by default; terminal startup on the
  single-file app still pays the full module import
  (measured above), with per-command selective loading
  as the named next slice; there is no Android path
  yet; and the author's Windows 11 retest is the final
  proof of the installer.
- [x] Release 0.40.16 (2026-12-24): the doctor reads the
  notes, repair names what it skipped, and a stocking
  closed before its first work is admitted. Hidden
  clients on the published 0.40.15 (common 8.5, hurried
  blocked by an execution-risk check and re-measured by
  the integrator, technical 6.5) closed three named
  lots. (1) ``notes.json`` was read by no check anywhere:
  doctor now verifies the signed notes like records and
  collections (a wrong shape, ``null`` included, is named;
  a note whose signature no longer verifies is a problem
  with a count), and repair reads and names it too,
  without ever rewriting signed words. (2) Repair named
  nothing it skipped for holding ``null``: its list reader
  now records the skip, with the reason, for every central
  list file (records, collections, peers, pinned,
  manifests, pending, notes, and the fail-closed lists);
  ``follows.json`` is checked by repair at last (entries
  that are not curator keys are named, as doctor already
  did); and a derived file that parses into the wrong
  shape is named in the same skipped list as an unreadable
  one. Three backup fixtures that wrote ``notes.json`` as
  ``{}`` -- a shape no shelf writes -- now write the list
  a shelf writes; no assertion was weakened. (3) A
  stocking closed in its first seconds was lost whole:
  the consent lived only in the reader's memory and the
  interruption marker is written only once work begins.
  The consent now also lives on disk
  (``stocking-consented.json``: the action's name only, an
  admission, never a capability, never synced or backed
  up), minted by the waiting page and cleared by the
  stocking that finishes or is refused; reopening admits
  the interruption in words that quote no count, because
  none exists yet, and a shelf already stocked admits
  nothing. The main case already worked and was
  re-verified by the common client (7 of 48 shelved,
  reopened, admitted, resumed to exactly 48 of 48).
  Still open, named: terminal commands still pay the big
  shelf's load -- measured this cycle on a stocked
  48-work shelf, the node's own load is ~0.08 s of the
  ~0.4-1.7 s a command takes; the rest is interpreter
  and module import, most of it the single file's zip
  import, which the installed package does not pay the
  same way (hurried F3, medium, now measured); and
  *Minha Formação* still waits under the hard gate
  (design-2212).
- [x] Release 0.40.15 (2026-12-24): the open reader sees
  what the terminal adds, and a very large text waits
  honestly. The two highs the hurried client left on
  0.40.13 close. F1: the reader worked from the photograph
  it took when it opened -- a book added by the CLI beside
  it stayed invisible in shelf and search until the window
  was reopened. The node now knows the on-disk stamp of
  every state file it loaded or wrote, so a stamp it does
  not recognise can only be another process's writing:
  every reader request checks (one lstat per state file,
  no reads), and on a change the node reloads in place --
  a fresh load into a throwaway node first, transplanted
  only when it succeeds whole, with this object's locks
  kept -- while the network is syncing or a stocking,
  search, or preparation is running, the check waits for
  the next request instead of swapping under a thread.
  F2: a plain text keeps no kept showing, so a ~40 MB TXT
  paid ~9 s per part with zero bytes sent and no waiting
  page. A held TXT/MD at or above 8 MiB now prepares like
  a book: the waiting page answers at once (real elapsed
  time, no invented percent, honest words that each part
  of a very large text prepares when opened, and that the
  verified download is the whole file at once), a worker
  renders the asked part, and the job's address answers
  with that part. Below 8 MiB a text opens directly, as
  before -- the refresh would cost more than the opening.
  Also closed: the tag filter's too-long error (and every
  sibling filter-validation message) now has its
  Portuguese translation, so no programmer English leaks
  into the reader's sentence (common, low). Still open,
  named: a stocking interrupted by closing the reader is
  lost whole, with no warning on its waiting page and no
  resume (common, medium); ``notes.json`` shape is still
  unchecked by the doctor, and repair still does not
  name a skipped core file that holds ``null``
  (technical F3/F4); and every terminal command still
  pays the big shelf's load (list 4.5 s on a 40 MB shelf,
  hurried F3).
- [x] Release 0.40.14 (2026-12-24): the doctor stops
  blessing state it never really read. Hidden clients on
  the published 0.40.13 (common 8.5, hurried 5,
  technical 6.5) mapped the blind spot whole: a state file
  holding the JSON value ``null`` parses cleanly, so the
  doctor's checks -- which asked only "did it parse?" or
  "is it None?" -- stayed silent in two directions at
  once. Derived files (``holdings.json`` and siblings)
  with ``null``, a list, a number or a string at the top
  were declared healthy while their loaders loaded empty;
  worse, fail-closed files (``trust.json``,
  ``policy.json``, ``declined.json``) holding ``null``
  got a clean report on a shelf that refuses to start,
  and ``follows.json`` was read by no doctor check at
  all while its loader refuses non-lists, and
  ``pinned.json`` as ``null`` silently unpinned
  everything. The doctor now names each case with the
  severity the loader gives it: a problem (with the
  fail-closed way back) for trust/policy/declined/
  follows/pinned, a warning with the honest way back in
  both languages for the derived files -- no book is
  lost, deleting one is safe, it is rebuilt or restarted
  empty. Still open, named: ``notes.json`` shape is
  still unchecked, and repair still does not name a
  skipped core file that holds ``null``. Also open: an open reader
  never reloads, so a book the terminal adds in parallel
  stays invisible until the reader is reopened, with no
  word to the user (hurried F1, high); a 40 MB text file
  answers /read in ~9 s with no waiting page while its
  full download takes 0.6 s (hurried F2, high); a
  stocking interrupted by closing the reader is lost
  whole, with no warning on its waiting page and no
  resume (common, medium -- the reading-preparation
  page already warns; the stocking page does not); a
  2,000-character tag filter error leaks its English
  technical text into the Portuguese sentence (common,
  low); and every terminal command pays the big shelf's
  load (list 4.5 s on a 40 MB shelf, hurried F3).
- [x] Release 0.40.13 (2026-12-24): the three named
  leftovers of the 0.40.12 roadmap line close. An unreadable
  derived file (``holdings.json`` and its siblings) was named
  by the doctor only as a warning while ``repair`` said
  "nothing to repair" without ever mentioning it; repair
  still never touches derived state, but it now names the
  file in its skipped list, with why no book is lost and why
  deleting it is safe. The terminal search accepted a query
  of any length with no declared cap; it now declares the
  reader's own 500-character cap, announces the cut in
  Portuguese first, and searches with exactly the cut query.
  And the reading-preparation page never said that closing
  LIV mid-preparation loses the preparation: it says so now,
  in both languages, next to the reassurance that the book
  itself stays safe on the shelf. Still open, named: a
  preparation itself is still not resumable (the extractor
  produces a showing whole, so an interrupted one restarts;
  the loss is now announced, not silent), and the work
  page's signed license text still repeats in the record
  details for whoever opens them.
- [x] Release 0.40.12 (2026-12-24): the waiting page shows
  its clock, the first book click is already paid for, and
  a repeated ``add`` signs nothing. Hidden clients on the
  published 0.40.11 (common 7, hurried 6, technical 8.5)
  found the reading preparation page byte-identical at
  every reload for ~6 s -- it now carries the real elapsed
  time in the stocking page's own words, with no invented
  percent; the first ``/work`` visit of a session paid the
  EPUB/PDF extractors' lazy compile whole (profiled ~0.4 s
  idle, 1.6-3.2 s under load) -- the reader server now
  warms them in a background thread at startup, and the
  measured first visit fell from 0.289 s to 0.015 s on the
  same shelf. An identical repeated ``add`` minted a
  second and third signed record in silence; it now
  answers that the work is already here with that very
  record and signs nothing, while a changed field still
  adds a genuinely new record. ``check-address`` had not
  one Portuguese line and a busy port answered only in
  English: both now lead in Portuguese with the technical
  detail kept whole under its label. A ``records.json``
  holding JSON ``null`` was "damaged" to the loader but a
  legitimate empty list to the doctor; the doctor now
  names it like any other non-list, and ``[]`` still reads
  as a legitimately empty catalog. Still open, named: an
  interrupted preparation is lost when LIV closes mid-way,
  an unreadable ``holdings.json`` is only a doctor
  warning, and CLI search declares no query-size cap.
- [x] Release 0.40.11 (2026-12-24): the M1 lot 2 lands and
  a finished stocking's address stops lying. Hidden
  clients on the published 0.40.10 (common 8, hurried
  6.5, technical 6) found the terminal still half
  English: ``stats`` keys and values, the empty ``list``,
  ``search`` answers and full-text closings, the
  import-catalog refusal lines with no label, a damaged
  curator key refusing in English only with no way out
  said in Portuguese, the created-identity line
  unlabelled, and argparse errors and help stock English
  wall to wall. All now follow the house pattern --
  Portuguese first, the English kept whole under its
  label, no key or line renamed, so ``works_held: 1``
  still reads byte for byte. Revisiting a finished
  stocking's address said "nothing was done now, use the
  button again" over a full shelf; when nothing is left
  to stock it now says the shelf is already stocked.
  Still open, named: preparing-page progress, the first
  ``/work`` visit's ~2 s, duplicate ``add`` records, and
  a ``records.json`` of ``[]`` read as a legitimately
  empty catalog.
- [x] Release 0.40.9 (2026-12-24): a preparation address
  that outlives its process answers honestly. Hidden
  clients on the published 0.40.8 (common 8, hurried 7,
  technical 9) found that killing LIV mid-preparation and
  restarting left the old ``/preparing/<name>`` address
  answering the generic 404 — "may have been removed" —
  when nothing had been removed: preparations live only
  in the process's memory, so the restart ended them.
  A well-formed name whose preparation is gone now gets
  the same plain-words "no longer counts" page the
  stocking and search addresses already had (400): it
  says LIV was restarted or the address is old, that
  nothing was removed, and that opening the book again
  prepares it once more; a malformed name keeps the
  plain nothing. On the way, the part notice stopped
  lying about huge asks: ``parte=`` with more than nine
  digits was capped to 1,000,000,000 before parsing and
  the page named that cap as the part asked for; it now
  names the asker's own digits, on the last part as
  before. The suspected "Marcar aqui" off-by-one
  (XXXII→XXXI) was NOT reproduced by the technical
  client in three ways and is closed as not a bug.
- [x] Release 0.40.8 (2026-12-24): the terminal speaks
  Portuguese first. Hidden clients on the published
  0.40.6 (common 7.5, hurried 6, technical 6) confirmed
  the whole command line spoke only English, and that
  ``import-catalog`` dumped a raw Python dict. Following
  the pattern ``doctor`` and ``restore`` already set,
  ``add``, ``get``, ``import-catalog`` and ``repair``
  now lead with a plain Portuguese summary of what
  happened and what to do next — a fresh identity says
  so too, and the reader's startup line says how to
  stop it in Portuguese — while the original English
  wording follows, labelled as technical detail, so
  scripts reading it keep working; ``--json`` output is
  unchanged. ``import-catalog``'s first line is the
  counts in words, never the dict. One copied remedy
  was fixed on the way: a damaged ``pending.json`` was
  told to restore "manifests"; it now names pending
  downloads and their real way back.
- [x] Release 0.40.7 (2026-12-24): a PDF whose tail is a
  long run of digits no longer hangs the reader, and a
  part asked for in words is named too. Hidden clients on
  the published 0.40.6 (common 7.5, hurried 6, technical
  6) found that a file starting ``%PDF-`` followed by a
  hundred thousand digits held ``add`` for over 45 s and
  left the reader at 100% CPU for minutes: the object
  header pattern accepted an unbounded run of digits, at
  roughly quadratic cost. Object numbers are now capped
  at ten digits, the same bound the parser already
  enforced on their value, in both the text extractor
  and the metadata reader; a longer number is refused
  whole, never read by its tail. Measured on the same
  path: a 100k-digit tail went from over 10 s (killed)
  to 0.002 s, and 2 MB of digits to 0.035 s. The part
  notice from 0.40.6 is also complete: a non-numeric ask
  (``parte=abc``, ``-1``, ``2.5``) is now named on the
  page, escaped and length-capped, with the book's real
  part count, and part 0 says the total as well.
- [x] Release 0.40.6 (2026-12-24): a part asked for outside
  the book is named on the page. Hidden clients on the
  published 0.40.4 noted that ``?parte=999`` on a book with a
  handful of parts landed silently on the last part, and
  ``?parte=0`` silently on the first — a mistyped or stale
  link was indistinguishable from LIV losing the reader's
  place. The clamp stays (never an error page for a part
  number), but the reading page now says which part was
  asked for, how many parts the book really has, and which
  part is being shown, in the reader's language, on every
  reading path (EPUB, PDF, Markdown, and plain text, with or
  without reading places). An in-range ask says nothing.
- [x] Release 0.40.5 (2026-12-24): the named-damage promise
  covers every list-shaped state file, and the error page
  never claims a record that was not written. Hidden clients
  on the published 0.40.4 (common 8/10, hurried 7.5/10,
  technical 7.5/10, no HIGH findings) found that a damaged
  collections.json or pending.json still vanished in silence
  -- collections and half-fetched works disappeared with no
  word in the window and no preservation -- while
  manifests.json, pinned.json, and peers.json were named.
  Those two files now get the same treatment: named on every
  reader page, named by stats, and never replaced by a save
  in the process that found them damaged. The records banner
  now names records.json literally, as the other banners name
  their files. And when reader-errors.log is already over
  its cap, the 500 page no longer says the error "was
  recorded": it says it could not be recorded and asks the
  reader to tell whoever helps what they were doing.
- [x] Release 0.40.4 (2026-12-24): damaged shelf files are
  named in the window, and a reader error leaves a durable
  record. Hidden clients on the published 0.40.3 found that a
  damaged manifests.json, pinned.json, or peers.json was
  silent in the reader -- a damaged manifests.json made the
  home page present a stocked shelf as virgin and offer
  stocking again, /read answered a false "may have been
  removed", and the first save overwrote the damaged bytes
  with the empty in-memory state. Those files are now named
  on every reader page with the way onward, /read no longer
  claims removal when the pieces list is what failed, stats
  and the CLI name them, and no save in the process replaces
  them -- the same preservation records.json already had.
  The same round chased a session where every work page
  answered 500 while home, search, and download stayed fine:
  the trace died on a stderr nobody could read, so handler
  errors are now also recorded, with their traceback, in
  reader-errors.log in the shelf folder (capped), and the
  500 page says so in plain words.

- [x] Release 0.40.3 (2026-12-24): a book's first opening
  prepares in the background. Hidden clients on the
  published 0.40.2 (common and hurried personas, the round's
  first failure) measured it: the preparation page refreshed
  at 0 seconds straight into the blocking opening, so the
  browser sat on its own spinner for 3.9-5.7 seconds with no
  word from LIV and no time to read the explanation or click
  through to the shelf. The preparation is now a job like
  the searches inside the books: a worker calls read_page
  with the ask whole (part, saved place, searched passage)
  to warm the kept showing, the waiting page reloads every
  2 seconds to the job's own /preparing/<name> address, and
  that address returns the very page the worker built, or a
  plain-words page when the preparation failed -- never a
  reload for ever. One preparation runs at a time, few are
  kept, an invented name learns nothing, and a kept showing
  still opens directly with no intermediate page.

- [x] Release 0.40.2 (2026-12-24): leaving the stocking
  waiting page no longer abandons the stocking. Hidden
  clients on the published 0.40.0 (hurried persona, F1 HIGH)
  measured it: the starter stocking only started when the
  waiting page's own refresh claimed the consented step, so
  clicking through to the shelf left the work unstarted
  forever -- 180 seconds of an empty shelf with no sign
  anything was pending. The consent was already given by the
  token-guarded click, so landing on the shelf or the
  showcase now claims a waiting step, starts the work in the
  background, and shows it running there with the real count
  and the way back to its state page. Claiming stays exactly
  once: no landing restarts a running or landed stocking,
  and a landing with no waiting step stocks nothing.

- [x] Release 0.40.1 (2026-12-24): a damaged catalog file is
  named, never an empty shelf. Hidden clients on the published
  0.40.0 (common 9.0, hurried 7.5, technical 5.0) found the
  technical persona's high findings: with records.json
  corrupted, list/search/stats and the reader presented the
  shelf as new and empty with no warning, and an add overwrote
  the damaged bytes in silence. Now the node records what the
  load could not use: read commands warn on stderr and stats
  carries records_file_problem, every reader page carries a
  plain banner ("your books were not deleted"), a save in the
  process never replaces an unreadable regular records.json,
  and catalog-writing commands refuse until the operator fixes
  or deletes the file. A planted symlink is not damaged bytes:
  saves still replace it over its own name, as before.

- [x] Release 0.40.0 (2026-12-24): plurals and three measured
  synonyms have a door in the catalog. Hidden clients had
  measured the gap: "poemas", "peça" and "índio" found nothing
  (the curated words are poesia, teatro, indígena), and no
  plural found its singular ("contos" missed the conto tag).
  A query token now also answers through one conservative
  singular (a closed table of endings with length guards --
  mães, pais, francês and inglês derive nothing) and, after
  it, the closed synonym list poema->poesia, peça->teatro,
  índio->indígena. A derived form matches whole words only
  ("contos" never reaches "Contorno"), never earns the
  whole-word ranking bonus (an exact title still ranks first:
  "sertões" shows Os Sertões before the work tagged sertão),
  never applies in the author filter or inside books, and is
  named to the reader -- "Também procurei: poemas → poesia" --
  because it is a different word, not another spelling.
  Declared limits stay declared: no general stemming, no
  gender or verb forms, and each new synonym needs a measured
  case and a test.

- [x] Release 0.39.0 (2026-12-24): the catalog folds old
  Portuguese spelling, the way full-text search always did.
  Hidden clients on the published 0.38.0 (common 7.5,
  hurried 7.5, technical 8.0) confirmed the asymmetry end to
  end: inside a book, "teatro" found "theatro"; in the
  catalog, "Marília de Dirceu" found nothing, because the
  record prints "Marilia de Dirceo". The folding now lives
  in one light module (`spelling.py`) shared by both
  searches, and the catalog applies it additively -- record
  fields index each word's modern folding beside the word
  itself, and a query token answers in both spellings -- so
  every match that existed still exists: "dirceu" finds
  Dirceo, "theoria" finds a modern Teoria, the author filter
  finds Queirós under "queiroz", and a "teatro" tag filter
  meets a curator's "theatro". The whole-word table gained
  the unambiguous inglez/brazileiro families (brazileiro
  leaves the declared-miss list, stated in the code and the
  test). Declared limits stay declared: a z between vowels
  is not folded by rule, short old prefixes ("theo") still
  miss, codes and numbers (ISBN, DOI, year, cc0) are never
  expanded, and plurals/synonyms are a separate, later
  slice. The reader's genre shortcuts count an old-spelled
  tag under its modern genre, so a shortcut's number still
  agrees with its click. (Release 0.38.0, same day: running
  with no command opens the reader.)

- [x] Release 0.37.0 (2026-12-24): the first full-text
  search of a session no longer re-tokenizes the shelf.
  Measured defect from the 0.36.0 pass: even with the
  persistent text index warm, the first search paid 3.5s of
  CPU (8.1s cold) rebuilding every work's word index, because
  that index lived only in memory. The full-text index is
  now format /6: a work's word index rides beside its text
  as a second compressed blob under the same HMAC, is
  loaded — never rebuilt — by the next session, and an
  edited, replayed, or over-cap word blob verifies or
  decodes nowhere and is rebuilt from the verified text.
  /4 and /5 files migrate in place, re-authenticated,
  nothing re-extracted. Measured on the 48-work starter:
  first warm search 3.52s → 1.29s of CPU (the remainder is
  decoding the segments themselves for snippets), repeated
  searches unchanged, hit lists identical cold, warm, and
  repeated. Six new tests pin the round trip, tamper and
  replay refusal, the /5 migration, and the caps.

- [x] Release 0.36.0 (2026-12-24): an import that brings
  nothing now says so. Hidden clients on the published
  0.35.0 (common 8.5, hurried 7.0, technical 7.5) confirmed
  the queued defect end to end: `import-catalog` on a bundle
  whose every entry was rejected (97 of 97 bad signatures)
  exited 0. Now, when an import rejects at least one entry
  and accepts nothing new or already-held, the command
  prints that nothing was accepted and exits 1; a partial
  import, and a re-import of what the shelf already holds,
  still exit 0. Three regression tests cover the three
  cases. No new book. Named defects left open, from the
  same hidden-client pass: first full-text search is slow
  (13.1 s cold on the web path, 9.4 s by CLI even indexed;
  a 50,000-character search term took 21.1 s), the starter
  shelf seeding refresh waits 15 s for about 4 s of work,
  the partial-search wording still opens with a flat "0
  works found", collections CLI messages partly in English,
  an out-of-range `parte=` clamps silently, and modern
  spelling (grafia 1) still does not match directly.

- [x] Release 0.35.0 (2026-12-24): reading in parts.
  The P5 slice, done as its own named slice: the per-page
  reading cap drops from 1,000,000 to 60,000 characters, so
  a long novel opens as a light first part and reads to the
  end through the part navigation that already existed (Os
  Maias part 1 was 1,050,643 bytes; Dom Casmurro opened as
  one 409,584-character page). The 20 existing tests that
  encoded one-page whole-book behaviour (whole-book opens,
  the bundled index, saved places, passage search, reactions,
  long-book parts) were reconciled to read across every part
  in order, no assertion weakened -- several now assert more
  (more than one part, hostile markup escaped in every part,
  passages leading to each other in both directions).
  Named defects left open: collections CLI messages partly
  in English, import-catalog exit 0 when everything is
  rejected, modern-spelling catalog matching (grafia 1),
  hidden clients on the published 0.35.0 still to run.

- [x] Release 0.34.0 (2026-12-24): a checkable release.
  check-release exposed in the CLI (was library-only),
  manifest loading bounded and fail-closed. Download page
  teaches SHA-256 verification step by step. No new book.
  The reading-part cap (MAX_READ_CHARS 1,000,000 -> 60,000,
  hidden clients 2026-12-24: Os Maias part 1 was 1,050,643
  bytes, Dom Casmurro 731,854 bytes unsplit) was tried and
  reverted in-cycle: 16 existing tests encode one-page
  whole-book/places/index behaviour -- the smaller cap is
  a named slice with that reconciliation, not a rush job.
  Named defects left open: collections CLI messages partly
  in English, import-catalog exit 0 when everything is
  rejected, modern-spelling catalog matching (grafia 1).
- [x] Release 0.33.0 (2026-12-18): genre discovery and the
  named partial. All 57 curated records carry Portuguese genre
  and subject tags (settled literary facts only, one map feeding
  starter shelf, fetch list and channel downloads, so no catalog
  needs re-signing for a book shelved from now on), "Explorar por
  gênero" shortcuts whose counts are the filter's own answers,
  author suggestions from the shelf itself; measured on the
  stocked shelf, romance 30, ficção 38 (was 1), conto 7, poesia
  3, escravidão 2, where romance/poesia/teatro/escravidão were
  all zero. A catalog search zeroed by a word too many shows the
  best partial, named -- which words had to go, the real count
  under the same filters, never the network pointed at for a
  book already held; strict AND kept, stopwords alone never win,
  caps 12 words / 10,000 records, one pass per mask, reader and
  terminal. The six long-English rights statements now read in
  Portuguese, census test at zero. No new book: 52 classics, 57
  files, 44 Portuguese EPUBs, starter 48, signed catalog still
  51. Declared limits: an already-stocked shelf gains genres
  only on the reader's own stocking click (nothing re-signs
  silently), an earlier channel book keeps its three tags;
  "poemas"/"peça"/"índio" still find nothing; the English
  interface shows the signed Portuguese tags; above 12 words no
  partial, and no partial in the whole-shelf text search yet;
  the Fidalgos XV/XXV numbering is the source's own, no chapter
  lost, but the declaration is not yet on the served record
  (queued); cold EPUB extraction around 4 s of CPU queued as a
  defect; no living volunteer network (opt-in, off by default);
  no Android path yet; the author's Windows 11 retest is the
  installer's final proof.

- [x] Release 0.32.0 (2026-12-18): a shared signature-
  verification budget, the shelf search reading the book and not
  the source license, unopenable works named. One budget per
  import, sync round and automatic round verifies at most 2,000
  new signatures across key statements (first, so a revocation is
  never deferred behind the revoked key's material), records,
  collections, notes, announcements and holder statements; cheap
  refusals and exact duplicates spend nothing, the excess is
  deferred unverified and counted, never stored or called
  rejected, and repeating checks the next slice; sync-known and
  the automatic round share it, a commons package's second pass
  declared exempt. Measured: a hostile 90,000-forgery bundle
  19.38 s CPU against a projected ~590 s, 88,000 deferred,
  nothing stored; legitimate paths and covering-budget reports
  identical. The whole-shelf search reads a source EPUB between
  the reading page's strict markers (the source's own name: 55
  works / 5,394 boilerplate hits -> 3 / 3, legitimate answers
  identical, stale cached indexes corrected on the way out), and
  a held DOCX/HTML work is named with its format and the way out,
  a zero speaking only of the text searched. Book: Os Fidalgos da
  Casa Mourisca (Júlio Dinis, both volumes, Porto 1871, no edition
  number or month on the title pages, so no first-edition,
  lifetime or posthumous claim; slips, duplicated XV and skipped
  XXV kept and declared) -- 52 classics, 57 files, 53 cards, 44
  Portuguese EPUBs (11,848,991 B), starter 48; signed catalog
  still 51, six newest books in the program and on the site only.
  Declared limits: no living volunteer network (opt-in, off by
  default); stopwords-only search can still be expensive; a work
  above the index caps is scanned per search; peer directory,
  commons caps and huge on-disk shelf load still have named
  expensive paths queued; no Android path yet; the author's
  Windows 11 retest is the installer's final proof.

- [x] Release 0.31.0 (2026-12-18): restoring in the window, a
  play indexed by its acts and scenes, common words searched
  together without walking every character. The safety-copy page
  -- on an empty shelf too, the new-computer moment the hidden
  clients found hidden -- takes the copy, checks it whole before
  anything is applied (the restore engine's every rule, then the
  staged shelf really opened), shows honestly what is inside, and
  only an explicit confirmation swaps whole folders so the
  restored shelf is the one the icon opens, the previous shelf
  kept aside whole and named; upload streamed under a declared
  16 GiB cap, token checked before one byte, network always off
  after a restore. Declared: the copy is not encrypted or signed,
  a restore needs room for the copy again, a larger copy keeps
  the terminal path. A book declaring at least six scenes indexes
  acts/scenes/casts/endings (the bundled comedy 688 speech-
  chapters -> 119 divisions, anchors and blocks unchanged, a
  speech place falling back to the saved percent, many-short-
  chapter novels losing nothing). Three common words warm
  1.95 s CPU -> 0.23 s, every answer identical on the real shelf
  and a synthetic corpus against the old road; the long-book
  search test no longer depends on an idle computer. Book: Uma
  Família Inglesa (Júlio Dinis, third edition, Porto 1875, four
  years after the author's death, never a first-edition claim;
  slips and the duplicated VI kept and declared) -- 51 classics,
  56 files, 52 cards, 43 Portuguese EPUBs (11,389,629 B), starter
  47; signed catalog still 51, five newest books in the program
  and on the site only. Declared limits: no living volunteer
  network (opt-in, off by default); stopwords-only search can
  still be expensive; a work above the index caps is scanned per
  search; signature verification on a large hostile catalog
  bundle has no declared budget yet (named defect, queued); no
  Android path yet; the author's Windows 11 retest is the
  installer's final proof.

- [x] Release 0.30.0 (2026-12-18): a slow search shows it is
  alive, Continue really continues, and nothing damaged or
  hostile is invented, lost, or written whole. Whole-shelf
  full-text search past a one-second grace becomes a job with a
  real per-work count across both passes (result kept 600 s,
  honestly invalidated when the shelf changes; at most four jobs
  remembered, one running at a time). Reading places in a
  person's own TXT/MD/PDF, "Mark here", an old percentage shown
  as approximate and declared. Doctor never invents a peer --
  real ways back, Portuguese first. A damaged reading-progress
  file announced, quarantined (cap five), provable places
  restored. Text index format /5: compressed authenticated
  blobs, 80M-character cap, eviction by use (100/100 synthetic
  works indexed vs 33, zero re-extraction); the 20M scan budget
  stays, partials named. Combining marks are a class in the
  search pattern, never their length (19.9 s/423 MB -> 0.074 s/
  41 MB, snippet under cap, equivalence across 597 lines). A
  chunk larger than any chunk quarantined unwritten (268 MB ->
  23 KB). Book: Os Sonetos Completos (Antero de Quental, Porto
  1886, Oliveira Martins's preface) -- 50 classics, 55 files, 51
  cards, 42 Portuguese EPUBs (10,968,241 B), starter 46; signed
  catalog still 51, four newest books in the program and on the
  site only. Declared limits: no living volunteer network
  (opt-in, off by default); restoring still terminal-only and
  the restored shelf is not yet what the everyday icon opens;
  several common words can still take about two seconds warm; a
  work above the index caps is scanned per search; A Morgadinha
  still 688 speech-chapters; no Android path yet; the author's
  Windows 11 retest is the installer's final proof.

- [x] Release 0.29.0 (2026-12-18): the shelf remembers its
  words for the session, a damaged book stands labelled, and a
  copy cut in the middle gives back what it can prove.
  In-memory word index per work under declared caps (warm
  whole-shelf search about 2.4 s CPU -> 0.05 s on a real 46-work
  shelf, Capitú 345, equivalence with the old scan proved on
  real works and a hostile corpus; budget-cut works, non-fixed
  fold terms and over-cap works keep the scan; 16 common loose
  words 12.4 -> 4.2 s CPU, identical results; per-work progress
  callback and a cheap unprepared probe in the node, screen
  sign-of-life named next, not claimed). Damaged books first on
  the shelf under their own group, labelled in words, never
  network/catalog-only, counters honest, real way back per card,
  memory rescue offered when the copy check finds disk damage
  and the healthy bytes still verify in memory; whole-word zero;
  qualified occurrence bar. Truncated-copy salvage through the
  same landing as a whole archive (hash-proved books only,
  quarantine, unproved state/key named lost and never imported,
  decompression capped at the manifest size, Portuguese first,
  exit 0/3/1) plus survival order in new copies (catalog first,
  books together); a pre-0.29 copy cut before its catalog cannot
  name its books and says so. Book: A Morgadinha de
  Val-D'Amores / Entre a Flauta e a Viola (Camilo Castelo
  Branco, Porto 1871, comic theatre, declared slips, SCENA jump
  and popular-verse residual, Portuguese license) -- 49
  classics, 54 files, 50 cards, 41 Portuguese EPUBs
  (10,832,213 B), starter 45; signed catalog still 51, three
  newest books in the program and on the site only. Declared
  limits: no living volunteer network (opt-in, off by default);
  first whole-shelf search of a session still slow without a
  sign of life on screen; restoring still terminal-only and the
  restored shelf is not yet what the everyday icon opens; disk
  damage with the app open detected on reopen or copy check; no
  Android path yet; the author's Windows 11 retest is the
  installer's final proof.

- [x] Release 0.28.0 (2026-12-18): the safety copy checks the
  shelf, and search never swears about what it did not show.
  Backup checks every block against the hash that names it at no
  extra reading cost on the healthy path and names damaged or
  incomplete works by title before the download; confirming
  downloads the copy with the damage named. Restore quarantines
  unverified bytes in a named folder with a plain-language note
  instead of condemning the whole shelf, the final summary in
  Portuguese; traversal, unlisted entries, and damaged state or
  key files still refuse the whole archive. The backup page
  prints the exact two PowerShell lines for the installed Windows
  app, because the installer creates no cypherlibrary command;
  restoring in the window is still not done. Occurrences are
  walkable where you landed (sticky Previous/Next/Back bar, 201
  of 345 for Capitu, the list fifty at a time, numbered), and a
  book damaged on your own shelf says so on record, reading, and
  download, never a false not-found. In a book shown only in
  part -- skipped chapter, cut, unreadable PDF page, damage, the
  search's own budget -- zero, count, and list speak only of the
  text shown and name what stayed out; the shelf search counts
  whole and in-part apart; a whole book keeps its full claim
  (Capitu 345). Caches carry that truth (full-text index /4,
  renderer/9) at a declared one-time cost: the first whole-shelf
  search re-extracts, each book re-renders once. Junk inline
  styles: a style block is parsed once and indexed, a hostile
  chapter reproduced at 72.2 s of wall time down to about 1.4 s
  of CPU, byte-identical output over 453 tricky blocks and eight
  real books, so no renderer bump for that front. New book: Como
  e porque sou romancista (Alencar, Rio 1893, no edition number
  claimed, literary autobiography dated May 1873, Mario de
  Alencar's presentation, transcription slips kept and declared)
  -- 48 classics, 53 files, 49 cards, 40 Portuguese EPUBs
  (10,697,705 B), starter 44; the signed catalog still carries
  51, the curation key outside the repository and unavailable to
  this release, so the two newest books travel in the program
  and on the site only. Declared limits: no living volunteer
  network (opt-in, off by default); whole-shelf full-text search
  still slow without a sign of life (31.7 s cold, 15.1 s warm
  under load this cycle -- named queue, not fixed here);
  restoring still terminal-only; no Android path yet, said on
  the site instead of promised; and the author's Windows 11
  retest is the installer's final proof.

- [x] Release 0.27.0 (2026-12-18): the book says when it ends,
  and today's spelling finds an old edition's words. The last
  part names the end, offers one finish click, says beforehand
  what place would be lost, and a cut showing never fakes a whole
  end; LIV's own chrome left the searchable text (Dom Casmurro:
  leitura 6 to the book's 3, "copia verificada" to zero, Capitu
  345), every strip names the term, and the renderer stamp moved
  to renderer/8 so no cached showing keeps LIV's words searchable
  or a hostile book uncapped (one re-render per book read).
  Search folds old Portuguese spelling for matching only --
  teoria finds theoria (20 in Papeis Avulsos), ele finds elle,
  quoted too, the edition's words always shown, the catalog
  deliberately not folded, collisions and misses declared
  (throno, jornaes, machina escape). EPUB element caps sized from
  real books: 20,000 per chapter, 60,000 per book, refused whole
  with a note, download kept; a byte-cap hostile chapter past 90
  seconds unfinished is now refused in about a second, six real
  books byte-identical. New book: Amor de Salvacao (Camilo, Porto
  1864, no edition number claimed, FIM before the license,
  residual declared) -- 47 classics, 52 files, 48 cards, 39
  Portuguese EPUBs (10,594,487 B), starter 43; the signed catalog
  still carries 51, the curation key outside the repository and
  unavailable to this release, so the book travels in the program
  and on the site only. Declared limits: no living volunteer
  network (opt-in, off by default); whole-shelf full-text search
  still slow without a sign of life (about 6 s warm, 19.3 s under
  load); some old spellings escape; junk inline styles inside the
  caps can still open slowly (measured 87.7 s for 2,000 styled
  paragraphs -- named queue, parse a style block once); restoring
  still terminal-only; a backup is made without checking existing
  damage and restore is all-or-nothing (this cycle's rigorous
  clients, not fixed here -- named queue: check and warn on
  backup, quarantine on restore, restore in the window); and the
  author's Windows 11 retest is the installer's final proof.

- [x] Release 0.26.0 (2026-12-18): search inside the book being
  read, and every occurrence is reachable. The reading page
  carries a box for this book only, listing occurrences a page at
  a time with chapter and words, each a plain link landing on it
  past the old hundred-mark ceiling; the highlight is a window of
  a hundred around the occurrence asked for, quoted is the exact
  phrase, loose words list the places they meet, paint the words
  rather than the stretch between them, and state the exact
  phrase's own count, bounds that bite declared, the manual
  taught. Honest import: a few invalid bytes no longer demote a
  whole UTF-8 book to legacy mojibake (only the damaged places
  marked and counted; real Windows-1252/UTF-16 still reads),
  kept-but-unread formats explain themselves with the way out
  instead of a false 404, wordless plain text refused at every
  door, and a duplicate says the typed title, kind, and license
  were not applied. Consent before the button in the document, a
  heading per book card at the level true where the list stands
  with every repeated action named, a refused form as role=alert
  taking the focus in plain HTML, the stocking count keeping the
  focus on reload without a pretend live region. Response speed
  measured and three quadratic hostile costs inside the caps
  fixed in one pass each (SVG CSS comments, PDF ToUnicode
  sections and array rows, catalog apostrophe words), the old
  pattern kept in tests as oracle, plus a bounded memo for EPUB
  emphasis cleaning. No new book: 46 classics, 51 files, 47
  cards, 38 Portuguese EPUBs inside the program, starter 42,
  catalog untouched; a public-domain candidate stayed staged
  because its secondary contributors were not dated name by name
  and transcription typos show in its opening. Declared limits:
  no element cap per EPUB chapter, whole-shelf full-text search
  still slow without a sign of life, old spelling still a
  barrier, the inverted chapter outline still its own front,
  restoring still terminal-only, no living volunteer network
  (opt-in, off by default), and the author's Windows 11 retest is
  the installer's final proof.

- [x] Release 0.25.0 (2026-12-18): the place in the book is never
  lost in silence, a broken PDF or DOCX is never signed, and the
  manual can be consulted. Editing only a bookmark note keeps the
  exact chapter, the form naming it and saying before any click
  what lets it go; a real move lets it go on purpose. Saving from
  the reading page of a book in parts keeps the part stood on and
  Continue opens it (TXT/PDF/MD/EPUB without chapters alike),
  progress with no part saved walking the typed percent over the
  parts' real lengths, declared approximate, old reading files
  intact and a hostile part never loading. "Mark here" under each
  indexed chapter of the part being read, put on as the page is
  assembled (kept showing and renderer stamp untouched), and the
  chapter form understanding "capítulo 55" and its spellings while
  other kinds and signed numerals stay refused; a span-anchored
  chapter lands Continue on itself, not the top (pre-existing
  defect, regression-tested). Help carries a clickable contents
  built from the rendered headings, stable anchors in both
  languages, no script, judged by an independent parse oracle; the
  site states the proved Windows floor before the button (10 or
  11, 64-bit; 32-bit does not run it, older not promised), guarded
  against the installer target and the bundled Python. A non-book
  file is named before title or license is demanded, the starter
  collection is one tag, and an author's own comment shows and
  counts but never lifts the article in relevance. The shared add
  door refuses only the provably broken -- a PDF header with no
  whole document (scanned, encrypted, and not-seen-whole still
  enter) and a DOCX that is not its claimed package
  (password-protected enters) -- the file named in plain words,
  typed fields kept, CLI/folder/fetch-list on the same frontier,
  and a broken book signed before the gate speaking the reader's
  language instead of English operator detail. Dark buttons went
  from 1.067:1 to 7.973:1, measured on the served cascade. No new
  book: 46 classics, 51 files, 47 cards, 38 Portuguese EPUBs inside
  the program, starter 42, catalog untouched. Declared limits:
  restoring still terminal-only, the first opening of a big book
  and the full-text search still wait without a count, no
  recently-opened list, no living volunteer network (opt-in, off
  by default), and the author's Windows 11 retest is the
  installer's final proof.

- [x] Release 0.24.0 (2026-12-18): the first screen is a library,
  an article reads on its record, and an empty search offers the
  shelf's own nearest word. A new shelf leads with one plain
  sentence and the button (about 122/131 visible words against 312
  before), the signing consent said before the click with the honest
  detail folded below, no Step 1 / Step 2, the network optional with
  no living network today, no search over zero works; your curator
  page carries your pen name and the starter collection shows in
  Portuguese, signed record never rewritten. An article reads whole
  on its record when short (up to 32,768 bytes), only the beginning
  when long; a self-like is refused and never counted (an old one
  stays out of the count, undoable by signed retraction, no signed
  record rewritten), and My articles reconciles comment counts.
  "Did you mean" appears only on a catalog zero, from real title,
  author and tag words, each suggestion run before it is shown,
  hard bounds, full-text without suggestion declared; filter-year
  errors show the working shape, BC included, in Portuguese. Book
  headings stand at consecutive levels (Dom Casmurro: zero jumps,
  309 anchors and 151 index entries identical; renderer/7), the
  extraction note folded with a scanned PDF's left open, and the
  stocking refresh went from 2s to 15s, said aloud, with Update now
  and a manual view that never refreshes itself. No new book: 46
  classics, 51 files, 47 cards, 38 Portuguese EPUBs inside the
  program, starter 42, catalog untouched. Declared limits: your own
  comment still weighs in relevance, restoring still terminal-only,
  the first opening of a big book and the full-text search still wait
  without a count, no recently-opened list, no living volunteer
  network, and the author's Windows 11 retest is the installer's
  final proof.

- [x] Release 0.23.0 (2026-12-18): Help is the manual in reading
  order, the record remembers where you stopped, a resumed stocking
  never signs a twin, and publishing promises no audience that does
  not exist. Help drops the phantom search and the link to itself:
  finding and reading first (search on the shelf page, tags as
  signed claims, Continue reading as hand-saved only, comments and
  likes, collections, new books), terminal last. The safety copy is
  the twelfth navigation item; its file name carries day and time
  and is the one file page, download and restore command name (a
  tampered form name falls back fresh); restoring said honestly --
  the installed Windows app offers no folder choice, so the page
  prints the two exact commands in the file's folder. The work
  record leads with Continue reading at the exact saved chapter
  (percent and chapter named, no ghost button without progress),
  finished says 100% before the click, the tag field suggests the
  shelf's real tags (escaped, bounded datalist), and tag=cc0 matches
  the signed license field as a filter synonym, never a rewritten
  record. Resuming an interrupted stocking completes the interrupted
  work under its own existing record -- never 43 records for 42
  works again -- with an honest interruption strip and elapsed time
  from the start, naming this run. Your own article, Write and My
  articles state the real network state (off: only you see it today;
  switched on but not connected: nothing leaves now; on: no readers
  promised), and every license option reads in plain Portuguese
  before the click, signed values unchanged; the site card that said
  everyone sees your article is conditionalized the same way. No new
  book: 46 classics, 51 files, 47 cards, 38 Portuguese EPUBs inside
  the program, starter 42, catalog untouched. Declared limits:
  restoring still terminal-only, the first opening of a big book and
  the full-text search still wait without a count, no recently-opened
  list, "poesia" is not a tag (no genre field in a signed record), a
  duplicate an older version already signed is kept, never hidden or
  erased, no living volunteer network, and the author's Windows 11
  retest is the installer's final proof.

- [x] Release 0.22.0 (2026-12-18): the first stocking shows its real
  count, an ancient year enters the window, Enter never publishes,
  and Marilia de Dirceo joins the shelf. Stocking runs in the
  background behind a self-updating state page (real count of the
  planned total, the work now, a proportional bar, elapsed time, no
  estimate), the shelf and showcase carry the count and the way
  back, each work is saved when ready, and a local stocking.json
  marker cleared only by a finished stocking makes an interruption
  admitted and resumable on reopening, never a pretend first run
  (SIGKILL proved). One strict typed-year reading for window forms,
  filters and terminal ("44 a.C."/"44 BC"/-44 the same signed year,
  ranges and circa refused, era shown on cards); HEAD/PUT/DELETE/
  PATCH/OPTIONS/TRACE answered 405 by LIV with no banner, HEAD
  deliberately never running the GET; a full-text zero carries next
  steps; Write asks a pen name remembered only from this shelf's own
  works, minting no key on a visit. Hidden clients' ALTA2 closed:
  the Write form and its first button keep a draft, so Enter never
  publishes a signed, unerasable work; peer addresses stay out of
  new safety copies (older copies still restore). Marilia de Dirceo
  (Tomas Antonio Gonzaga) enters in the Lisbon copy, first two parts
  1824, third 1812 -- 1824 this copy's year, never the first edition;
  third-part authenticity not asserted -- exact EPUB, a verse per
  line, catalog re-signed: 46 classics, 51 files, 47 cards, 38
  Portuguese EPUBs inside the program, starter 42. Declared limits:
  the first opening of a big book and the full-text search still wait
  without a count, restoring terminal-only, no pagination or
  compression, no living volunteer network, independent attestation
  of the starter works still the author's decision.

- [x] Release 0.21.0 (2026-12-18): the safety copy reaches the
  window, a shelf-wide tag answers whole words, and a poem is never
  a wall again. A safety copy page (from Help and Display) names the
  real shelf folder, downloads one complete archive with the
  identity only on a form-token POST (never a plain GET, streamed,
  no-store/nosniff/CSP sandbox), warns the file carries the private
  key unencrypted, keeps network settings out so a restored shelf
  starts with the network off, and says plainly restoring is still
  one terminal command, never overwriting; every footer names the
  running version. LIV's own tags answer whole words only, shown
  words and signed code alike ("dom" is Dom Casmurro alone), a
  curator's specific tag keeps its prefixes, the tag filter holds
  the same rules per tag, a license answers only the codes and
  names a person types ("cc0"), an apostrophe may be typed away and
  an ordinal answers its bare number. A block container is a block
  in the EPUB extractor, and a container of line containers is one
  tight line group, so verse reads one line per verse with stanzas
  apart; renderer/6 rebuilds kept showings. Cantos (Antonio
  Goncalves Dias) enters in the third edition, Leipzig, 1860 --
  that edition's year, never the first; the collection prologue is
  1857 -- exact illustrated EPUB, 12,600 verses, Herculano's 1847
  article, the poet's notes, catalog re-signed: 45 classics, 50
  files, 46 cards, 37 Portuguese EPUBs inside the program, starter
  41. The site gains a short requirements/update box and the blue
  Windows warning above the button; restructuring the whole
  download page stays queued. Declared limits: restoring
  terminal-only, long first waits without progress, the window
  refuses a typed BC year, no pagination/compression, no living
  volunteer network, independent attestation of the starter works
  still the author's decision.

- [x] Release 0.20.0 (2026-12-18): react where you finish reading,
  an ancient year keeps its sign, and Inocencia joins the shelf. An
  article's last reading part carries the same like row and comments
  as its record page (one rendering each, allowlisted return), a
  short article's progress folds to one line, books gain no social
  block, every comment form says a signed comment that travelled
  cannot be called back, an article comment is text and a button
  with forged stars dropped server-side, a refused comment is its
  own visible page, article tabs fold their theory, and your own
  article's record speaks to you; self-like stays queued. The
  terminal and the folder plan name the placeholder they discarded
  (nothing typed filtered), a file dated 44 BC is no longer signed
  as AD 44, year 0 and out-of-bounds years are refused by name at
  the signing door while an old year 0 still verifies on ingest, and
  a future year is warned about and signed as stated; the window
  still shows (-44) and refuses a typed BC year, declared.
  Inocencia (Visconde de Taunay, 1872) enters in the illustrated
  1906 edition, exact EPUB, XXXVII kept, 123 notes, the source
  license never mid-novel, catalog re-signed: 44 classics, 49
  files, 45 cards, 36 Portuguese EPUBs inside the program, starter
  40; in the program most of its notes still glue the number to the
  first word. Integrator, from the hidden clients on 0.19.0: the
  book index itself now carries the section above a repeated
  chapter (renderer stamp bumped, anchors unmoved) and zero-result
  search points first to New books, not the not-yet-living network.
  Declared limits: backup terminal-only, long first waits without
  progress, no did-you-mean, no pagination/compression, independent
  attestation of the starter works still the author's decision.

- [x] Release 0.19.0 (2026-12-18): search begins words, your own
  key says you, and a repeated chapter says where. Free-text
  catalog tokens must start a word ("Eca" 48 to 8 on the starter
  shelf, only Eca; "mach" still finds Machado; one character only
  a whole word; hidden own-tag codes whole words only; whole-word
  outranks prefix-only at equal weight; the author filter follows;
  full-text already counted whole words, now proven on the trap
  words). One curator-link helper names this shelf's key "you
  (this shelf)" on cards, work page, collections and notes, and
  the honest sentence rides with the starter button itself (first
  run, help, empty search; concisely the showcase door): starter
  records are signed with this shelf's key, editions the reader
  never checked. Signing model unchanged; independent attestation
  remains a decision for the author. Only a chapter label the
  index really repeats gains the heading above its run and, when
  that still collides, its position; unique labels, anchors,
  percents and the index list untouched. The help terminal section
  carries no English leftovers in Portuguese. Declared limits: no
  pagination/compression, no search progress, articles/comments
  highs from the hidden clients queued, a staged verified
  public-domain book held for a dedicated integration front.

- [x] Release 0.18.0 (2026-12-18): a conflict is a choice, a
  placeholder declares nothing, and the book gets its column back.
  The 409 a stale draft tab meets is no longer the plain form
  again with buttons that would only meet the same 409: both
  versions stand side by side (title, moment to the second, word
  count, escaped excerpt), the submitted words and fields whole
  below, and only actions that can work -- keep them as a new
  draft, highlighted and focused, or let go of them and open the
  newer version, in words that say what that costs. Keeping as
  new is idempotent under the drafts lock: a refresh, a double
  click, or four concurrent rescues make one draft and open it by
  name, while a different text still creates its own; the draft
  list tells same-titled drafts apart with word counts and
  excerpts. Producer placeholders declare nothing in every door
  that reads EPUB/PDF metadata: an author that is only "Unknown",
  "autor desconhecido", "N/A", punctuation, or the like -- the
  whole field, folded -- is a blank the typed author fills, named
  in the report; a title that is only "untitled", "sem titulo",
  "Document1", or the like is refused in a batch and asked for
  singly, never guessed; "Anonymous"/"Anonimo" is a real
  bibliographic claim and stands; typed fields are never filtered;
  the batch author has a 500-character ceiling said aloud; and
  there is no year 0. The help page says all of this, the batch,
  and the extra-large size. And the hidden clients' column:
  pre-line is not verse -- extraction gives verse pre-wrap and
  pre-line only to author line breaks, which in the bundled
  classics is the whole running body inset 2em a side, leaving a
  360px phone about 198px of text at extra large. A pre-line
  paragraph that is not centred or set right/end now loses its
  side inset and stated measure; breaks, gap, leading, verse, and
  quotations stay the book's. Declared limits, named not fixed
  this cycle: free search still matches inside words (a short
  author name can return the whole shelf), the starter works are
  still signed by the user's own shelf key without saying so, and
  a large shelf still has no pagination or compression. And the
  shelf gains *A Queda dum Anjo* (1866) by Camilo Castelo Branco,
  the Livraria de Campos Junior edition of 1866 in the author's
  lifetime, period spelling, no first-edition claim beyond what
  the title page says, the dedication and notes the work's own,
  no third-party apparatus; the exact EPUB keeps the old
  plain-text transcription's marks, and the site page makes only
  the minimal cleanup declared there -- 43 classics, 48 works, 35
  Portuguese EPUBs bundled.

- [x] Release 0.17.0 (2026-12-18): the book index is whole
  again, and a chapter title is never smaller than the book. An
  auto-split edition cuts files at headings and names each file
  for the heading it opens with; that heading left the flow as
  the file's title and, where the showing does not print file
  titles, the chapter was in neither the reading nor any index
  built from it -- Os Maias missing III of volume I and III-VI
  and VIII of volume II, A Ilustre Casa de Ramires VIII and FIM,
  A Escrava Isaura down to one entry, A Capital Federal to none.
  The dropped heading is now kept beside the flow, whole, its
  link runs words only, and shown again as the chapter's own
  heading (render cache renderer/4, so kept showings re-render);
  measured over the shelf, 18 works gain chapters and none loses
  any (Capital Federal 0 to 15, Escrava Isaura 1 to 23), and the
  flow, search, and caps read exactly what they read before.
  Headings h4/h5/h6 scale in em like h1-h3 -- A Brasileira de
  Prazins marks chapters h6 and showed a 15.3px chapter over a
  22.9px body at extra large -- the note inside the article
  scales too and no longer takes the drop cap. The site index
  deduplicates only nearby repeats (measured: title-page repeats
  at most 831 characters apart, real repeated chapters over
  20,000), so the second III of Fradique Mendes stays. Declared
  limits: the index shows only the headings an edition carries;
  full-text search still takes seconds with no progress shown; a
  large shelf still has no pagination or compression. And the
  shelf gains *A Correspondencia de Fradique Mendes* (1900) by
  Eca de Queiros, the semi-posthumous Chardron edition, period
  spelling, the edition's repeated number III kept exactly and
  never renumbered, no third-party apparatus -- 42 classics, 47
  works, 34 Portuguese EPUBs bundled.

- [x] Release 0.16.0 (2026-12-18): a stale tab no longer eats
  your work, the reading size reaches the book, and a batch knows
  whose files these are. A draft form carries a stamp of the version
  it opened; if the draft changed since, saving, previewing,
  publishing or discarding from the old tab answers with a plain
  conflict that keeps both versions safe, returns the submitted
  words intact, and offers saving them as a new draft (eight
  concurrent saves: one succeeds, seven conflict, none overwrites).
  An unknown draft is spoken aloud instead of silently created, a
  refresh does not duplicate, and reading progress accepts the ways
  a person writes it (42,5, 42.5, 42%). Extra-large text and the
  sans-serif font now reach the article itself, preformatted text
  grows too, and the display sample sits inside a real article, so
  it shows the book, not a promise; long words wrap, focus stays
  visible, and inputs fit their form. A batch takes an optional
  author and year for all its files: TXT/MD receive them, what an
  EPUB or PDF declares always wins, the batch only fills blanks,
  and the report says which was used and how many entered without
  an author; a batch error (more than 50 files included) preserves
  every field, speaks at the form with the rights box deliberately
  unchecked and said so, and validation speaks Portuguese on a
  Portuguese form. Declared limits: no autosave, because the page
  runs no script; a signed record without an author cannot be
  edited in place; and a large shelf still has no pagination or
  compression. And the shelf gains *A Brasileira de Prazins* (1882)
  by Camilo Castelo Branco, his last great novel, in the undated
  Livraria Lelo Coleccao Lusitania edition, old spelling; the
  edition carries no year on its title page and the year the source
  catalogues is not confirmed by it, declared on the book page;
  introduction, footnotes and P.S. the author's own, no third-party
  apparatus, no interior illustrations -- 41 classics, 46 works, 33
  Portuguese EPUBs bundled.

- [x] Release 0.15.0 (2026-12-18): a library arrives in
  one pass, a forked collection has a way out, and duplicates ask
  first. Add a book gains adding many files at once: up to 50
  EPUB/PDF/TXT/MD files under one rights claim you type and tick
  for the whole batch, then a per-file report of what was added,
  what was already here, and what was refused and why; EPUB/PDF
  titles come from the file itself (one stating no title is
  refused, never guessed), TXT/MD titles from the filename, said
  in the report, and no other format rides along. A collection of
  your own that forks -- the same list edited on a second computer
  -- is no longer a dead end: each version offers continuing from
  it as a new signed collection, deleting nothing and forging no
  winner, while a follower of the old list sees the follow paused
  by the fork and can stop. A duplicate collection name asks first
  (case and accents let no twin through), twins carry their counts
  and descriptions on a work's page, and a double click there is a
  success, not an error after success. Declared limits: a batch
  fits the page's 128 MiB, so a very large library comes in a few
  batches; no folder pick, no preview screen, and no local archive
  for a mistaken collection yet. And the shelf gains *Prosas
  Barbaras* (1903) by Eca de Queiros, the posthumous youthful
  feuilletons with Jayme Batalha Reis's introduction (itself
  public domain in Brazil since 2006), in the 1903 Chardron
  edition, period spelling; the source copy's two notes (printed
  errata and punctuation/spelling problems corrected by the
  source), the missing frontispiece image and the unfinished 'A
  Morte de Jesus' declared on the book page, no interior
  illustrations -- 40 classics, 45 works, 32 Portuguese EPUBs
  bundled.

- [x] Release 0.14.0 (2026-12-18): writing with a
  safety net, and someone who only writes is no longer greeted as
  an empty shelf. Drafts are many and named, each with its own
  identity, so keeping a second piece never silently overwrites
  the first, a forged identity never overwrites anything, and an
  older single draft still loads; the writing page lists the kept
  drafts without snippets, starts a new one cleanly, and reopens
  any of them. Preview renders the same closed, safe Markdown the
  published article will use -- and keeping is part of previewing,
  so looking never loses the words -- with formatting help on the
  page; even a stale form refused for safety gives the typed text
  back, escaped, with no live token in it. Publishing clears only
  the draft that was published. Declared limit, on screen and in
  the spec: there is no autosave while you type, because the page
  runs no script at all; keeping a draft and previewing are the
  explicit saves. A shelf holding only your own articles or drafts
  is not an empty shelf and gets no empty-shelf onboarding. And
  the shelf gains *A Ilustre Casa de Ramires* (1900) by Eca de
  Queiros, the semi-posthumous novel of Goncalo Mendes Ramires and
  the thousand-year-old house, in the 1900 Chardron edition,
  period spelling, the edition's own note kept that the proof
  revision from page 417 was not the author's; the old source copy
  marks no paragraphs, so the site page separates them by the
  copy's own double breaks without touching a word, transcription
  slips and the missing title-page ornament declared on the book
  page, no interior illustrations -- 39 classics, 44 works, 31
  Portuguese EPUBs bundled.

- [x] Release 0.13.0 (2026-12-18): your own
  collections in the window, a search that leads on, and the tag on
  screen searchable. Collections stops being a read-only showcase:
  create a signed list of your own from the works kept here (empty
  allowed), edit it as the next version of the same series the CLI
  always had, add or remove one work from its own page; no delete,
  because a signed list that travelled cannot be called back, and
  the starter collection LIV maintains by name is protected from
  edits the next stocking would revert or refuse. Following is the
  node's preservation pledge, not the pinning policy's narrowing
  filter: later syncs bring and keep the current version's works,
  a followed work cannot be removed by accident, nothing downloads
  or switches the network on by itself. Zero in the catalog offers
  the same query inside the books kept here (a quoted phrase above
  all), or the starter works on a shelf keeping no books yet. LIV's
  own tags are indexed by the Portuguese words shown for them, from
  the display map itself, so `clássico` and `domínio público` find
  `classic` and `public-domain` in the tag filter and in free text.
  And the shelf gains *O Mandarim* (1880) by Eca de Queiros,
  the fantastic novella of the bell and the millions, in the 1880
  Ernesto Chardron edition, period spelling; the old source copy
  marks no paragraphs, so the site page separates them by the
  copy's own double breaks without touching a word, transcription
  slips and the missing title-page ornament declared on the book
  page, no interior illustrations -- 38 classics, 43 works, 30
  Portuguese EPUBs bundled.

- [x] Release 0.12.0 (2026-12-18): Markdown reads as an article,
  your own work enters as yours, and Historias sem Data joins the
  shelf. Markdown now reads rendered -- headings, emphasis, lists,
  quotations, tables, code, rules, footnotes -- through a closed
  renderer that generates every tag itself and escapes every word
  of the work: raw HTML in an article replicated from a stranger
  is shown as words, never run; links only to public http/https
  addresses or a fragment of the same work, images never loaded
  (a server never learns what someone is reading), every lookahead
  bounded. The rights rule is one sentence everywhere: a work of
  yours, or one in the public domain. Add a book takes your own
  book or article in any format and asks the same question Write
  asks -- book, or opinion, legal, or academic article -- so an
  article file lands under its tab with likes and a comment box;
  a DOCX/ODT is kept with its limit said; a typed language must
  normalize to a real code or the form explains; a comment error
  speaks Portuguese. The shelf gains *Histórias sem Data* (1884)
  by Machado de Assis, eighteen stories of his maturity including
  'A Egreja do Diabo' and 'As Academias de Siao', in the 1884
  B. L. Garnier edition, period spelling; the printed errata kept
  as issued and not applied, transcription slips and the source
  copy's page markers declared on the book page and kept exactly,
  no interior illustrations -- 37 classics, 42 works, 29
  Portuguese EPUBs bundled. Honest limits: no live volunteer
  network exists, the network is opt-in and off by default; the
  installer is unsigned, and the author's Windows 11 retest is
  the final proof of the installer.
- [x] Release 0.11.0 (2026-12-18): the remembered sentence wins,
  the shelf gets its own order, and Reliquias de Casa Velha joins
  the shelf. Searching inside held books now ranks by adjacency:
  the words together and in order come first, the count is honest
  (exact phrase, nearby words, or scattered -- never a sum of
  common words dressed as relevance), the snippet contains what
  was searched, and the place named is the real chapter. The
  books shelf can be ordered by author, title, year, or most
  recent. Small frictions closed: a non-book repeats its warning
  on its own page, an empty search invites instead of reporting
  zero works, a chapter that does not exist is refused with an
  explanation, and the trash shows one size, not two roundings.
  The shelf gains *Relíquias de Casa Velha* (1906) by Machado de
  Assis, his penultimate book -- the sonnet to Carolina, the
  stories including 'Pae contra mae', critical pages and two
  comedies -- in the 1906 H. Garnier edition, the year of the
  original publication, period spelling; the source copy's two
  transcription notes (obvious publisher errors corrected by the
  source, index moved to the front) declared on the book page
  and kept exactly, the publisher's advertisement before the
  title page kept as issued, no interior illustrations, only the
  typographic 1906 title page (even as an anonymous ornament, the
  Brazilian anonymous-work term expired long ago; no
  identification was found, which is not proof none ever existed)
  -- 36 classics, 41 works, 28 Portuguese EPUBs bundled. Honest
  limits: no live volunteer network exists, the network is opt-in
  and off by default; the installer is unsigned, and the author's
  Windows 11 retest is the final proof of the installer.
- [x] Release 0.10.0 (2026-12-18): honest words, the reader's
  appearance wins, and Iaia Garcia joins the shelf. A bundled
  classic never placed on the shelf is no longer called an
  incomplete copy (the states are proven, not guessed); /info
  answers only name and protocol; a peer address may be pasted
  without its scheme, and one's own address is refused with an
  explanation; an invite while the network is off says so; sizes
  read as people read them, language carries a badge, a missing
  page offers the way back, and a non-book stays out of the
  article tabs. In reading, the reader's Appearance now wins
  over a book's inline style in running text (surgical
  !important), while the book's own emphases are preserved; the
  starter-works text no longer pins a number that ages. The shelf
  gains *Iaiá Garcia* (1878) by Machado de Assis, his last
  romantic-phase novel, in the posthumous 1919 Garnier edition --
  not the first edition, period spelling, the copy's 'Yayá
  Garcia' declared on the book page and kept exactly in the text,
  shelved under today's title so readers find it; no transcription
  notes and no interior illustrations in the source copy, only the
  typographic 1919 title page (even as an anonymous ornament, the
  Brazilian anonymous-work term expired long ago; no
  identification was found, which is not proof none ever existed)
  -- 35 classics, 40 works, 27 Portuguese EPUBs bundled. Honest
  limits: no live volunteer network exists, the network is opt-in
  and off by default; the installer is unsigned, and the author's
  Windows 11 retest is the final proof of the installer.
- [x] Release 0.9.1 (2026-12-18): the non-book question now also
  guards the receiving side. A work declared in a non-book format
  replicates as catalog only: no automatic sync downloads its
  bytes, not even for a followed curator, a pinning policy, or a
  pledge, and downloading it from the network takes the same
  separate confirmation the importer saw. The network screen now
  says out loud that each sync round also checks the signed site
  catalog and that no live volunteer network exists yet, and the
  shelf counter counts the shelves a person can see, manual peers
  included. Honest limits: the declared format is the cataloguer's
  claim and may be wrong, so this is a question before fetching,
  not a security gate, and LIV never runs what it downloads; no
  live volunteer network exists, the network is opt-in and off by
  default; the installer is unsigned, and the author's Windows 11
  retest is the final proof of the installer.
- [x] Release 0.9.0 (2026-12-18): a file that is not a book
  never enters in silence, and Helena joins the shelf. A known
  book or document format still enters with no extra friction,
  but a program (by name or by its program signature, so a
  program renamed .docx is caught), an archive, a photo, or a
  file with no extension makes the reader ask first: the file
  and everything typed are kept on this machine under a
  one-time expiring name, and nothing is signed until the
  separate confirmation box is ticked. The CLI add warns on
  stderr and obeys the operator, the card and the work page
  label the real format honestly ("not a known book format"),
  and downloads of such a file stay a plain .bin attachment.
  Refusals a person meets are now pages in their language: a
  stale form or a foreign host is still a 403, with what
  happened and a way back, and a file over the page limit says
  the limit and what to bring instead, with no terminal on the
  common path. Under the standing public-domain rule, the shelf
  gains *Helena* (1876) by Machado de Assis, first edition
  (B. L. Garnier), original spelling, with one probable
  transcription slip in chapter I kept exactly as in the copy
  and declared on the book page, never silently corrected — no
  interior illustrations in the source copy, only the
  typographic 1876 title page (even as an anonymous ornament,
  the Brazilian anonymous-work term expired at the end of 1946;
  no identification was found, which is not proof none ever
  existed) — 214,606 bytes pinned by sha256, 34 classics, 39
  works, 26 Portuguese EPUBs bundled, re-signed catalog.
  Honest limits: the confirmation is a question before signing,
  not a security gate, since a determined rename of something
  that is not a program still enters as a document; no live
  volunteer network exists, the network is opt-in and off by
  default; the installer is unsigned, and the author's Windows
  11 retest is the final proof of the installer.
- [x] Release 0.8.0 (2026-12-18): unlinked twins say so, and
  A Escrava Isaura joins the shelf. When two books share title
  and author but nobody signed a link between them, the card
  carries a "pode haver outra edição aqui" seal — no signed
  link, only the same title and author — with up to three links,
  and the work page lists the others in a paged "Título e autor
  iguais" section: they may be other editions or different
  works, nothing is merged automatically, the reader decides.
  A blank author never seals, the whole signed family is
  excluded, and lookups go through a title-and-author index.
  Under the standing public-domain rule, the shelf gains
  *A Escrava Isaura* (1875) by Bernardo Guimarães, first edition
  (B. L. Garnier), spelling of the period with the source
  transcription's declared corrections said out loud on the book
  page — not a letter-for-letter reproduction of the print — no
  interior illustrations in the source copy, only the typographic
  1875 title page (even as an anonymous ornament, the Brazilian
  anonymous-work term expired at the end of 1945; no
  identification was found, which is not proof none ever
  existed), 280,373 bytes pinned by sha256 — 33 classics, 38
  works, 25 Portuguese EPUBs bundled, re-signed catalog. Honest
  limits: the CLI add still accepts a blank license — closing
  that is its own slice, because it breaks most existing test
  invocations and examples and conflicts with the documented
  rights prefill from file metadata, a design question to settle
  first; no live volunteer network exists, the network is
  opt-in and off by default; the author's Windows 11 retest is
  the final proof of the installer.
- [x] Release 0.7.0 (2026-12-18): reading gets real shelves,
  and A Intrusa joins the shelf. A book marked "want to read"
  sits on a visible Quero ler shelf, finished books have their
  own, the opening page shows what you are reading one click
  from the chapter where you stopped, marking where you stopped
  is also at the end of the book, a blank percentage never
  erases saved progress, progress errors are plain Portuguese
  pages with navigation (no raw 400), and importing a book now
  requires your own signed license declaration — a file's claim
  about itself is not the signer's declaration. Under the
  standing public-domain rule, the shelf gains *A Intrusa*
  (1908) by Júlia Lopes de Almeida (died 1934, public domain in
  Brazil since 2005), the 1908 book edition of the 1905
  newspaper serial, original spelling, 323,037 bytes pinned by
  sha256, no interior illustrations in the source copy — the
  only image is the typographic 1908 title page (anonymous
  ornament at most, term expired at the end of 1978; absence of
  identification found, not proof one was never named) — 32
  classics, 37 works, 24 Portuguese EPUBs bundled, re-signed
  catalog. Honest limits: the CLI add still accepts a blank
  license (operator surface); no live volunteer network exists,
  the network is opt-in and off by default; the author's
  Windows 11 retest is the final proof of the installer.
- [x] Release 0.6.0 (2026-12-18): searching inside the books
  takes you to the real passage, and Era uma vez... joins the
  shelf. Whole-word matching, accent-insensitive, no stemming
  (Capitú no longer matches CAPÍTULO), exact phrases in quotes,
  the passage marked on the page with a hit counter and
  navigation, no JavaScript, and a fair scan budget so one giant
  book cannot blind the search of the rest — partial and
  unsearched works are named, never hidden. Under the standing
  public-domain rule, the shelf gains its first Portuguese
  children's book, *Era uma vez...* (1917) by Júlia Lopes de
  Almeida (died 1934, public domain in Brazil since 2005;
  epigraph verses by Filinto de Almeida, died 1945), 1917
  edition, original spelling, 79,506 bytes pinned by sha256, no
  interior illustrations in the source copy — only the unsigned
  1917 cover inside the EPUB (anonymous work, term expired at
  the end of 1987; no source consulted names the cover artist,
  which is an absence found, not proof one was never named) —
  31 classics, 36 works, 23 Portuguese EPUBs bundled, re-signed
  catalog. Honest limits: no stemming or fuzzy search; no live
  volunteer network exists, the network is opt-in and off by
  default; the author's Windows 11 retest is the final proof of
  the installer.
- [x] Release 0.5.0 (2026-12-17): writing keeps a local draft,
  and Amor de Perdição joins the shelf. An explicit draft stays
  only on this machine (never published, signed or synced; no
  autosave yet, one draft per context, publishing clears it), a
  double click never posts a comment or like twice
  (submission identity), backups now carry notes and follows
  instead of losing comments, likes and follows in silence,
  and deleting a trash copy for good asks first and shows its
  size. Under the standing public-domain rule, Camilo Castelo
  Branco's Amor de Perdição (1862; the author died in 1890,
  public domain in Brazil since 1961) entered in the first
  edition of 1862, original spelling, no translator or modern
  apparatus, 201,115 bytes pinned by sha256, the source
  transcription's plain-text marks stated out loud: 30
  classics / 35 works, 22 Portuguese EPUB works in the
  software, re-signed catalog. Honest limits: no autosave;
  a chapter heading that opens a source-edition file can still
  be swallowed as the chunk title inside the program (the site
  reading page restores it; queued, not faked); no live
  volunteer network exists, the network is opt-in and off by
  default; the author's Windows 11 retest is the final proof of
  the installer.
- [x] Release 0.4.15 (2026-12-17): removal keeps the only copy,
  and A Falência joins the shelf. Hidden clients reproduced a
  high flaw: removing your own article pruned its only copy while
  the screen promised a way back, and bringing it back returned
  catalog only. App removal now stashes the hash-verified copy in
  a local trash (never synced, served or searched) before pruning;
  restore returns the text itself, trash bytes are believed only
  when they hash to the work ID, and deleting the trash copy for
  good is the explicit act that frees the space. The terminal
  unpin keeps its old meaning. Articles written in quick
  succession no longer tie inside one second (monotonic per signing
  key), relevance ties come newest first and its explanation says
  what it counts, and twin editions are labelled in lists. Under
  the standing public-domain rule, Júlia Lopes de Almeida's
  A Falência (1901; the author died in 1934, public domain in
  Brazil since 2005) entered in the second edition of 1901,
  original spelling, no translator or modern apparatus, 266,917
  bytes pinned by sha256: 29 classics / 34 works, 21 Portuguese
  EPUB works in the software, re-signed catalog. Honest limits:
  the trash is local, so it does not survive losing the computer;
  no live volunteer network exists, the network is opt-in and off
  by default; the author's Windows 11 retest is the final proof of
  the installer.
- [x] Release 0.4.14 (2026-12-17): O Ateneu joins the shelf.
  Under the standing public-domain rule, one verified work
  entered: Raul Pompeia's O Ateneu (1888; the author died in
  1895, so a life-plus-70 term has long expired), the
  definitive second edition of 1905 in the original Portuguese
  and original spelling, no translator and no modern editorial
  apparatus, 275,672 bytes pinned by sha256. Modern editions
  with protected apparatus and a modern translation stayed
  out. It ships in the bundled starter shelf (now 20
  Portuguese EPUB works, about 5.1 MB of books; 28 classics /
  33 works curated), on the site with a reading page and the
  original-spelling label, and in the re-signed collection
  catalog, so installed copies can receive it only on the
  reader's confirmation and only if the bytes match the signed
  hash. Honest limits: the 1905 spelling is kept, not
  modernised; this source copy carries only the cover image,
  not the edition's internal illustrations; no live volunteer
  network exists, the network is opt-in and off by default;
  the author's Windows 11 retest is the final proof of the
  installer.
- [x] Release 0.4.10 (2026-12-17): a book's record page speaks
  to its reader. Reproduced on the exact published 0.4.9: Dom
  Casmurro's page said language "pt", format "epub", "227.279
  bytes", and showed the license, provenance and tags as raw
  English template prose -- the first book a Brazilian reader
  opened greeted them with bureaucracy. Display now translates
  only what is known: language and format codes spelled out, a
  human size, LIV's own tags, and the exact license / provenance /
  edition templates LIV itself signs, matched whole or not at all,
  with a provenance address carried over byte for byte. Words a
  curator wrote freely are never translated, summarised, or
  hidden -- an unknown language, license, provenance or edition
  appears exactly as written, escaped, with no invented rights
  claim -- and every signed value a plain line stood in for, plus
  ISBN/DOI and the exact byte count, waits untouched under
  "Record details". The shelf card agrees (EPUB, not epub).
  Honest limits: a reading aid, not verification -- a curator who
  signs a LIV-shaped template gets the same plain rendering of
  their own claim, and the signed original in the details is what
  was actually asserted; templates LIV does not write stay in
  their own language; no live volunteer network exists, the
  network is opt-in and off by default; Wine emulation does not
  prove real SmartScreen, antivirus or Edge, and the author's
  Windows 11 retest is the final proof.
- [x] Release 0.4.9 (2026-12-17): a file is what its name says,
  and a removed book's card tells the truth. A photo renamed
  `book.epub` used to walk onto the shelf whenever the person
  typed a title -- signed, pinned, and replicable, a book that
  would never open on any shelf. Every door a person adds a file
  through (the reader's Add a book, the CLI `add`, bulk
  `add-many`) now shares one structural gate, the reader's own:
  only a false claim is refused, in plain words, keeping what was
  typed; any other file still enters under its real name. Text is
  judged binary-or-not, never by failing UTF-8, so a Portuguese
  text saved years ago in Windows-1252 or a Notepad Unicode file
  reads and searches correctly instead of as replacement
  characters. Search also still found a removed work but its card
  pretended the reader's decision had never happened, offering a
  network download; the card now says "you removed this book" and
  points at the record page, where the way back lives, and an
  empty search offers real paths instead of telling a
  non-technical reader to sync from more peers. Honest limits: a
  structural gate, not a promise the book is good -- an EPUB with
  an empty spine or a PDF with nothing readable after its header
  still meets the reader's honest page; UTF-16 without a
  byte-order mark is refused as binary; no live volunteer network
  exists, the network is opt-in and off by default; Wine emulation
  does not prove real SmartScreen, antivirus or Edge, and the
  author's Windows 11 retest is the final proof.
- [x] Release 0.4.8 (2026-12-17): a big book's index tells the
  truth. Reproduced on the exact 0.4.7 showing of the bundled
  Memorias Posthumas de Braz Cubas: the edition's own contents
  links I through CLX collapsed into seven file anchors, so CLX
  landed near CAPITULO CXL, and the LIV index listed 163 correct
  links with no chapter numeral, no search, and title-page junk.
  Extraction now keeps the block each anchor name carries and vets
  every fragment against it: a link leaves with a generated anchor
  number, never the book's own name; a fragment that is absent,
  duplicated, cut by the caps, or past the display budget reads as
  words only instead of landing wrong; a fragment-less file link
  still jumps to that chapter. The index joins a division the body
  declares (CAPITULO CXXIX, a bare numeral) to the title it
  introduces, invents no numeral, drops only a narrow title-page
  cluster, and a plain GET form goes to a chapter by number, Roman
  numeral, or part of the title, with no script. The showing
  changed, so the renderer stamp moves to renderer/2: the first
  opening after this update prepares each kept book once more,
  rather than serving the old page with wrong links. A bundled
  classic left incomplete by a deleted chunk or a full disk also
  comes back in one click from its own page, with no terminal
  jargon, and a book removed on purpose stays removed. Honest
  limits: an anchor in loose body text or on a lone image still
  reads as words only; a chapter whose edition mistypes its own
  heading gets no invented numeral; no live volunteer network
  exists, the network is opt-in and off by default; Wine emulation
  does not prove real SmartScreen, antivirus or Edge, and the
  author's Windows 11 retest is the final proof.
- [x] Release 0.4.7 (2026-12-17): stocking does only the work
  there is, and an update no longer charges the first opening
  again. Reproduced against 0.4.6: the starter-works button cost
  the same with nothing to do as on a fresh shelf -- about 2.2
  seconds of CPU either way in a fresh process -- because seeding
  decoded every bundled classic three times (to name it, to
  compare it, and to total its bytes), saved the whole shelf twice
  per added work, and restoring one removed classic decoded the
  classics listed before it too. A bundled classic already travels
  with its pinned hash and size, and the hash is the work ID, so a
  work already here is checked by re-hashing the shelf's own copy
  (a manifest planted under a classic's ID never counts), only a
  work really shelved or repaired is decoded, once, under its
  pinned hash check, and the whole stocking saves once -- a failure
  halfway leaves the disk as it was. Measured after: nothing to do
  about 0.04 seconds of CPU, a fresh stocking about 0.8. Kept
  reading showings now carry a renderer version instead of the
  software version, so an unrelated patch keeps every book opening
  right away; the 0.4.4-0.4.6 stamps name that same renderer and
  still load, authenticated as before, and the preparation page
  says so plainly. Honest limits: a first stocking and a first
  opening still take their real seconds (the opening now says what
  it is doing; the stocking click is simply much shorter, not
  instant, and shows no percentage); going back to an older
  release re-renders kept books once; no live volunteer network
  exists, the network is opt-in and off by default; Wine emulation
  does not prove real SmartScreen, antivirus or Edge, and the
  author's Windows 11 retest is the final proof.
- [x] Release 0.4.6 (2026-12-17): a shelf cannot block itself.
  Reproduced by a hidden rigorous client against 0.4.5: an article
  page offered Follow and Block beside the reader's own comment,
  and the one-click Block -- no confirmation saying what would
  leave -- purged everything the shelf's own key had signed (two
  articles, two books, the comment and a like: "4 records" became
  "0 records"), with no unblock anywhere in the interface and, the
  network off, no copy for anything to come back from. The server
  and the core now refuse to block or follow the shelf's own key,
  the buttons do not appear on your own content, and blocking
  someone else goes through a confirmation page counting exactly
  what leaves and what stays, which the block request must confirm.
  A blocked list in the interface unblocks, the shelf's own key
  included for shelves blocked before the guard. Honest limits: the
  confirmation counts are the counts at that moment; what was
  purged does not come back by itself -- unblocking stops refusing
  the key, it does not restore records, and with no live volunteer
  network (the network is opt-in and off by default) there may be
  no other copy; Wine emulation does not prove real SmartScreen,
  antivirus or Edge, and the author's Windows 11 retest is the
  final proof.
- [x] Release 0.4.5 (2026-12-17): the first opening says what it
  is doing. A first EPUB/PDF opening rebuilds the whole showing --
  measured by the hidden rigorous clients at roughly four to seven
  seconds of CPU on the bundled classics -- and the reader answered
  no byte until the book was ready, so the screen sat silent, again
  for every new book and again after an update (the kept showing is
  keyed by software version). A held EPUB/PDF with no kept showing
  now answers at once with a plain preparation page in the reader's
  language, saying the first opening can take a few seconds, that
  nothing needs doing, and honestly that an update or a cleared
  showing can prepare it again; it moves on to the real opening by
  meta refresh (no script runs in this reader), with a plain "open
  now" link if the refresh does not happen. The preparation check
  looks the showing up under the same key the bodies use (one shared
  helper), never runs the extractor, and a kept showing, plain
  text, and a work not held here go straight to their honest
  answers. A continue-reading destination survives the intermediate
  page through an allowlist, never reflected query text. Honest
  limits: the preparation itself is not faster and shows no
  percentage; stocking the starter shelf before the first book can
  still take seconds before this page; an unopenable EPUB/PDF is
  never kept, so it prepares briefly before its honest error each
  time.
- [x] Release 0.4.4 (2026-12-17): a book opens fast the second
  time. Opening rebuilt the whole showing (stylesheet cascade per
  element, emphasis, layout, images, internal links) in silence,
  every time -- roughly three to five seconds of CPU on the bundled
  classics, and marking a chapter paid it again. The showing is now
  kept beside the shelf (render_cache.json: at most 24 showings /
  16M characters, owner-only, derived data only), keyed by the
  content hash, language, record context, and software version,
  each entry HMAC-authenticated under a local key that never travels
  with it. It is consulted only after the book's bytes re-verify, so
  tampered bytes are refused before any kept showing could be
  served; a planted, edited, corrupt, or other-version cache is
  ignored and the book rendered again; removing a book drops its
  showing with its bytes, never a shadow copy. Measured on three
  bundled classics: second opening 2.9-4.4s of CPU before, about
  0.002s after, page identical, also after a restart. Honest limit:
  the first opening of a book (and the first after an upgrade) still
  pays the whole rendering; no progress is shown while it runs.
- [x] Release 0.4.3 (2026-12-17): a removed book stays removed.
  Doors found by the hidden rigorous client and reproduced on
  0.4.2: the signed channel listed a removed book as new again
  (with automatic download on, it came back with no click; the
  automatic round now also rechecks mid-round), the app's starter
  button re-pinned every removed classic, a sync round could pin
  a work removed after its wanted list was computed or while its
  chunks were in flight, and unpin accepted any string, so one
  terminal typo in declined.json made the fail-closed load refuse
  the whole shelf. Semantics decided: removing is the reader's
  decision -- the starter button stocks what is missing, never
  resurrects what was removed, and says on screen, with real
  plurals, how many removals it respected, pointing at Books you
  removed as the individual way back. Only the reader's own click
  undoes a removal; the showcase Read still works even when a
  removal outlived its catalog record. The operator CLI seed
  keeps its explicit restore-everything meaning.
- [x] Release 0.4.2 (2026-12-17): counts on screen speak real
  Portuguese, never programmer plural. The app showed "0 obra(s)
  guardada(s)": a parenthesised suffix doing the work of grammar in
  every count. One reusable mechanism in i18n.format_template marks
  each agreeing stretch against the placeholder that carries the
  count, so nouns, adjectives, and verbs agree in Portuguese and
  English for 0, 1, and 2 or more, irregular forms written out
  (colecao/colecoes, shelf/shelves), counts already written for the
  reader still agreeing. All reader counts and the like/comment
  counters converted; a test pins that no lazy plural survives in
  the translation catalog. The CLI keeps its operator English, as
  documented.
- [x] Release 0.4.1 (2026-12-17): the first search inside the books
  no longer builds the reading showing. Full-text search reused the
  whole EPUB showing (stylesheet cascade per element, emphasis,
  layout, images, links) to recover only words: measured about 68
  seconds of CPU on the 19 bundled classics before the first answer.
  Search now walks for words under the same hostile-input bounds
  (caps, spine confined to the archive, entity declarations refused,
  script/style/chrome never searchable, inline hiding honoured) in
  about 1.7 seconds of CPU for the same shelf, same chapter titles,
  and the same words apart from the showing's generated list markers
  and table separators; chapter headings are now searchable too.
  Honest limit: hiding that lives only in a stylesheet class may be
  findable in search while the reading page withholds it — the book's
  own inert words either way. PDF extraction is unchanged.
- [x] Release 0.4.0 (2026-12-17): continue reading lands on the
  chapter, and marking the place needs no typed percent. The
  Continue-reading card used to open the book at the top, progress
  was only a percent typed by hand at the bottom of a whole book,
  and every card carried the record's long English legal paragraph.
  The reading page now offers "Mark where you stopped": one
  collapsed choice of the book's own indexed chapters, no script,
  the percent and label recomputed server-side from the verified
  book (the form carries only the anchor, token-guarded), the note
  kept, an unknown chapter refused. The card shows the chapter and
  links straight to it; a typed percent still lands honestly
  approximately; a work whose copy is not here never promises
  reading. The legal text lives on the work page only. Limits:
  chapter marking needs an EPUB heading index (PDF/text keep the
  typed percent), and no scroll position is tracked, by design.
- [x] Release 0.3.0 (2026-12-17): a book can leave your shelf,
  inside the app. Until now the only way to stop keeping a work
  was the terminal (`unpin`), so a person who installed the LIV
  as software could add books and never take one off. The work
  page now offers removal with a confirmation step that says
  plainly what it does and does not do: the copy on this computer
  goes and the book leaves the shelf listings, the catalog record
  stays, sync does not quietly bring it back, nobody else's shelf
  is touched, and reading progress is kept. "Books you removed"
  is the way back -- a bundled starter classic returns at once
  from the bytes that ship with the software, under the record
  already here (no duplicate signature); any other book is
  allowed again and its copy returns only from a source online
  or the file again. A pledged work refuses in plain words, with
  no terminal in the path; every state change is a token-guarded
  POST, and the help page now says that no delete switch means
  nobody erases a book from every shelf -- your own shelf is
  yours.
- [x] Release 0.2.7 (2026-12-17): reading inside the app opens
  with the book. Every bundled classic used to greet the reader
  with the source edition's English opening notes and a contents
  list of auto-split chunks ("Cover", the source's title line,
  random mid-book titles, the full license). When the strict
  source markers are present, the opening notes and the license
  now sit folded in "Fonte e direitos" at the end -- full text
  preserved, cover and book untouched, chunk headings gone,
  chapter anchors kept. The contents is the edition's own
  headings (Dom Casmurro: 151 parts and chapters, the same count
  as the site), collapsible, with the honest note that old
  editions mark only part of their chapters; a book without
  reliable headings keeps its real spine contents, never a fake
  index. Saved progress shows at the top of the reading page,
  with an approximate "continue from where you stopped" jump to
  the nearest heading -- approximate because the percent is the
  one the reader typed, not tracked scrolling. No scripts, no
  new state; progress stays on the machine.
- [x] Release 0.2.6 (2026-12-17): syncing no longer crashes the
  pages you are looking at. Network threads mutated the same
  dictionaries /catalog and the reader home were iterating
  (RuntimeError, cut connection); node state now lives in locked
  containers -- one reentrant lock per node, every listing a
  snapshot taken under it, no network or disk I/O while held --
  and any unexpected failure answers cleanly instead of cutting:
  a plain-Portuguese error page in the reader, a short JSON 500
  to peers, never a traceback. Malformed requests (oversized
  forms, 5000-digit or non-ASCII numbers) get clean 404/413
  answers; redirects carrying credentials or an impossible port
  are refused. Gossip still accepts signed announcements on
  80/443 on purpose: a shelf behind a reverse proxy is a
  documented, legitimate address (the DHT filter stays, its
  entries are unsigned). On the site, reading pages remember
  where you stopped -- in your own browser only, nothing leaves
  the machine -- and offer "Continuar" without ever scrolling on
  their own; the classics search answers Portuguese titles
  (Guerra e Paz, Crime e Castigo, Dom Quixote...), the
  how-it-works cards finally have style, and the shelf counters
  say exactly what they count (27 classics, 28 cards, 32 files).
- [x] Release 0.2.5 (2026-12-17): the command line stops loading
  every command module (node, sync, NAT, TLS, drills, relay,
  rendezvous) just to answer --version, and its helpers now work
  without main() instead of dying with NameError (module
  __getattr__ never resolves internal globals; a substituted
  cli.<name> is no longer clobbered). Honest scope: the installed
  app already bypassed the CLI, so its opening is unchanged. What
  the reader gains is visible: when the shelf is connected (or
  switched on), the network strip on the home page carries the
  token-guarded disconnect button itself -- switching off is one
  click from where you see you are connected, not a trip to the
  network page. A load-flaky bulk-import test (rebuilt EPUB, fresh
  zip timestamps, no longer a duplicate) now copies exact bytes.
- [x] Release 0.2.4 (2026-12-17): lazy startup. Every launch --
  even --version and the reader home page -- compiled the EPUB/PDF
  extractors and the bundled classics first (single-file app took
  ~7s to open). The package surface is now lazy (PEP 562), starter
  works build on first use, full-text and reader extractors load on
  first rendering; measured --version 6.8s -> 2.2s and reader home
  7s -> 3s in the published .pyz. Regression tests pin that
  importing the package/reader loads no extractors or classics.
- [x] Release 0.2.3 (2026-12-17): recursive self-improvement,
  hidden clients in rotation (common 7/10, hurried 6/10,
  technician 7/10 on 0.2.1; previous disconnect/token fixes
  verified intact). Gravest flaw: the installer's no-PowerShell
  fallback force-killed every Python app that had loaded _bz2
  (the sister app VOX included) just to upgrade LIV -- closing
  LIV is now scoped strictly to processes inside the install
  dir (path passed by environment variable, literal prefix),
  in installer and uninstaller, with the Portuguese retry
  dialog as the only fallback. Same promise, neighbours: the
  collection channel stops downloading when disconnected
  mid-round and respects the reader's download limit; a
  sync_now queued behind the lock refuses after disconnect;
  a planted non-ASCII full-text index mac loads empty instead
  of crashing node opening. Common reader: site reading pages
  open with the book, not the English Gutenberg header --
  provenance/license folded into "Fonte e direitos" at the
  end, one clean white/emerald theme; language filter accepts
  "português"/"pt-BR" for works recorded as "pt". Integrated
  with the parallel 0.2.2 public-domain release (version
  collision resolved by merging, never renumbering published
  software). Startup: importing the package, the reader, or the
  starter shelf no longer compiles the EPUB/PDF extractors or the
  bundled classics first (lazy PEP 562 package surface, lazy
  starter works, extractors load on first rendering), so the
  single-file app opens in a fraction of the previous time.
- [x] Release 0.2.2 (2026-12-17): the public-domain rule said
  out loud. The bring-your-own invitation (empty shelf), the
  Add-a-book page (notice before the form, not only small print),
  the Write page (your own text is the natural exception;
  third-party work only if public domain), and the site
  how-it-works section now state explicitly, in Portuguese and
  English, that a book brought in must be in the public domain —
  a modern translation or editor's notes can still be protected.
  The license field remains the curator's signed claim.
- [x] Release 0.2.1 (2026-12-17): recursive self-improvement,
  third cycle, hidden clients in rotation (common 6.5/10,
  hurried 6.5/10, technician 7/10 on 0.1.4; their top flaw —
  no Portuguese classics on the first shelf — was closed by
  the 0.2.0 showcase release, verified on the published tree).
  From the technician's revisit: disconnecting now stops
  serving before saving the preference, so a save failure
  (full disk, read-only) can no longer leave the shelf serving
  after the user switched the network off, and the reader
  explains that in plain Portuguese instead of dropping the
  connection; a non-ASCII form token gets a clean 403 instead
  of crashing the handler, on every form including the new
  article ones. Site: SmartScreen warning timed to running
  the installer, single-file button says it needs Python,
  README version corrected.
- [x] Release 0.2.0 (2026-12-17): interactive article library
  (opinion/legal/academic kinds, tabs, portal cards, signed
  likes and comments, relevance ranking, author inbox),
  showcase home (Machado de Assis), 14 new Portuguese
  public-domain classics (27 classics / 32 works), Portuguese
  classics bundled in the starter shelf, labelled shelves,
  and the signed collection channel for new books.
- [x] Release 0.1.4 (2026-12-17): recursive self-improvement,
  second cycle, rigorous-technician focus on the opt-in network.
  Two grave flaws fixed: connecting with a damaged node identity
  file failed yet left the shelf server serving while the page
  said the network was off (identity is now validated before
  anything binds, any failed start stops whatever started, and
  the error is plain Portuguese); and a hostile public peer could
  redirect an automatic sync to loopback/LAN or downgrade HTTPS
  (sync redirects now stay on the named origin, environment
  proxies never reroute a sync). Sisters: hostile network
  settings are read under their cap with counters clamped, and
  search-filter errors keep what was typed, open, with a
  "Limpar filtros" path and an honest empty-results message.
- [x] Release 0.1.3 (2026-12-17): recursive self-improvement,
  first cycle. Judged from real screenshots as the hurried user:
  six empty search-filter boxes pushed the books below the fold.
  Filters now start folded behind a native "Filtros" summary
  (no script) and unfold by themselves when one is actually
  narrowing the results, so the books are the first screen and a
  narrowed search never hides why it is narrow.
- [x] Release 0.1.2 (2026-12-17): the Windows installer now closes
  a running LIV before writing over it (and the uninstaller does the
  same), after a real upgrade hit the raw NSIS locked-file dialog on
  the bundled Python's _bz2.pyd. If a file is still locked, the user
  gets a plain-Portuguese explanation with retry, never
  Abort/Retry/Ignore. The installer is now 64-bit (the payload
  always was amd64 Python), tested installing and reopening under
  Wine in Windows 11 mode. Same release, small visible gains: the
  empty shelf welcomes in two numbered steps (stock the shelf,
  then optionally connect), and "/" focuses search from any page.
- [x] Release 0.1.1 (2026-12-17): the opt-in network connection,
  the premium reader redesign, and the hidden-client fixes ship as
  version 0.1.1 — corrected the same morning from an initial 0.1.0
  publication, because different software must never carry the same
  version or file name. Versioning discipline (patch for fixes,
  minor for features, major for breaks) is recorded in
  docs/RELEASE.md.
- [x] Automatic opt-in network connection in the reader: off by
  default, one switch ("Conectar à rede") to announce, discover
  (distributed discovery table with replaceable entry points,
  gossip introductions, manual peer/meeting-point/invite paths),
  serve within limits, and sync the catalog periodically from
  several peers in rotation, transitively (A -> B -> C proven in
  tests), with on-demand verified download. What remains post-1.0
  is people: a living volunteer network, reachable shelves behind
  carrier-grade NAT without an operator relay, and independent
  review.
- [ ] Independent security review of the protocol and reference code.
- [ ] A starter commons preserved by enough shelves that losing any
  ten changes nothing.
