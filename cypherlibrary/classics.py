"""A curated list of public-domain classics for the starter commons.

The commons tooling can package, verify, and adopt a curated
collection, and ``commons seed`` pins a few short works written for
CypherLibrary (LIV) itself — but the starter commons still lacked
the thing a library is for: great books a volunteer can recognize.
This module is the curation step that was missing. It names a
small, deliberate shelf of classics, says why each one is on the
list, and states the rights basis for each: every author here died
in or before 1955, so even a life-plus-70-years copyright term has
expired everywhere that term applies.

The Portuguese-language EPUB classics on this list are also
bundled with the software itself (see ``classics_bundled`` and
``starter``), so a fresh shelf reads real books offline; the
16 MB scan of Os Sertões and the non-Portuguese classics stay
site/channel downloads, declared as such. Nothing is fetched
by this module. What it now also carries is one curated
public-domain source copy per classic (five for the five tomes of
Les Misérables), as a ready ``fetch-list`` document
(``classics_fetch_list``, shipped as ``classics-fetch-list.json``):
the operator reviews the list, fetches with ``fetch-list --apply``,
checks the edition in hand, and signs with
``commons classics --publish``. A modern translation, a modern
editor's notes and apparatus, or a modern typesetting can still be
under copyright even when the underlying work is not, so each
source states its edition or translation and its rights basis in
the record's license and provenance, so the next volunteer can
check the claim instead of trusting it. The two Russian classics
are sourced in named public-domain English translations, stated
as such; every other source is the original language. Every
source carries the sha256 and size of the exact copy that was
fetched, checked against its stated edition, and shelved on
2026-12-16 (13 classics, 17 works) and extended on 2026-12-17
with 14 more Portuguese-language classics (15 works: Machado,
Alencar, Eça, Coelho Neto, Aluísio Azevedo), each fetched from
its stated address and pinned from the exact bytes in hand, so a later fetch refuses different bytes instead
of silently signing whatever the address serves that day. A
source that legitimately re-issues its file will fail the pin
until a curator re-checks the new copy and updates it.

The list mixes Portuguese-language classics with world literature
in its original languages. It is a starting shelf, not a canon:
curators are expected to argue with it and publish their own
collections; that argument, signed and replicated, is the point of
the software.

``publish_classics`` is the step from list to shelf: it takes the
classics whose bytes this shelf actually holds (matched by stated
title and author, as in ``check_classics``), one edition per
classic — one per volume for a multi-volume classic — and signs
them as a followable collection under the operator's curator
key. Publishing asserts the operator checked the edition in
hand; the signature proves the curator's claim, never that the
bytes are the classic.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Life plus 70 years is the longest common copyright term for a
# named author. An author who died in or before this year is out
# of copyright under that term in 2026, with margin to spare.
MAX_AUTHOR_DEATH_YEAR = 1955

LANGUAGE_NAMES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "pt": "Portuguese",
    "ru": "Russian",
}


def _rights_basis(author_death_year: int) -> str:
    return (
        f"Author died in {author_death_year}; a life-plus-70-years "
        "copyright term has expired, so the original text is in "
        "the public domain. A modern translation or edition may "
        "still be copyrighted: use the original text or a "
        "public-domain translation, and check the copy in hand."
    )


@dataclass(frozen=True)
class ClassicEntry:
    """One curated classic: what it is, why it is here, and why
    its original text may be copied freely."""

    title: str
    author: str
    author_death_year: int
    first_published_year: int
    language: str  # original language, as a short code
    rights_basis: str
    curation_note: str
    volumes: int = 1  # >1 when the work is shelved volume by volume

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "author": self.author,
            "author_death_year": self.author_death_year,
            "first_published_year": self.first_published_year,
            "language": self.language,
            "rights_basis": self.rights_basis,
            "curation_note": self.curation_note,
        }


def _entry(title, author, death, published, language, note,
           volumes=1):
    return ClassicEntry(
        title=title,
        author=author,
        author_death_year=death,
        first_published_year=published,
        language=language,
        rights_basis=_rights_basis(death),
        curation_note=note,
        volumes=volumes,
    )


CLASSICS: tuple[ClassicEntry, ...] = (
    _entry(
        "Dom Casmurro", "Machado de Assis", 1908, 1899, "pt",
        "The great Brazilian novel of jealousy and unreliable "
        "memory; short, rereadable, and the first book many "
        "Portuguese-language readers would look for on the shelf.",
    ),
    _entry(
        "Iracema", "José de Alencar", 1877, 1865, "pt",
        "A founding romance of Brazilian literature, written in "
        "a deliberately Brazilian Portuguese; the starter shelf "
        "should show the language being made, not only used.",
    ),
    _entry(
        "Os Sertões", "Euclides da Cunha", 1909, 1902, "pt",
        "Part reportage, part epic, on the Canudos war and the "
        "Brazilian backlands; proof the commons is for documents "
        "and history, not only novels.",
    ),
    _entry(
        "Triste Fim de Policarpo Quaresma", "Lima Barreto",
        1922, 1915, "pt",
        "A satire of patriotism and bureaucracy that still reads "
        "as current affairs; keeps the Portuguese shelf honest "
        "about power, not only lyrical about landscape.",
    ),
    _entry(
        "Os Maias", "Eça de Queirós", 1900, 1888, "pt",
        "The Portuguese realist novel at its sharpest, included "
        "so the Portuguese-language shelf spans both sides of "
        "the Atlantic.",
    ),
    _entry(
        "Memórias Póstumas de Brás Cubas", "Machado de Assis", 1908, 1881, "pt",
        "A dead narrator tells his life with no illusions left; the founding joke and wound of Brazilian realism.",
    ),
    _entry(
        "Papéis Avulsos", "Machado de Assis", 1908, 1882, "pt",
        "Short stories including 'O Alienista', Machado at his most surgical about power and madness.",
    ),
    _entry(
        "Quincas Borba", "Machado de Assis", 1908, 1891, "pt",
        "'To the winner, the potatoes': ambition, philosophy and ruin in the Empire's capital.",
    ),
    _entry(
        "Memorial de Aires", "Machado de Assis", 1908, 1908, "pt",
        "Machado's last novel, a diary of old age and quiet observation; the shelf keeps the whole arc.",
    ),
    _entry(
        "Cinco minutos", "José de Alencar", 1877, 1856, "pt",
        "A five-minute delay, a veiled woman, a chase: Alencar's first romance, short enough to finish tonight.",
    ),
    _entry(
        "O Guarani", "José de Alencar", 1877, 1857, "pt",
        "Peri and Cecília in colonial Brazil; the founding adventure romance of Brazilian literature, in two volumes.",
        volumes=2,
    ),
    _entry(
        "A Pata da Gazela", "José de Alencar", 1877, 1870, "pt",
        "A lost shoe, two suitors, and Rio society under Alencar's romantic microscope.",
    ),
    _entry(
        "Ubirajara", "José de Alencar", 1877, 1874, "pt",
        "A Tupi legend of love and honour before the Europeans arrived.",
    ),
    _entry(
        "O Primo Basílio", "Eça de Queirós", 1900, 1878, "pt",
        "Adultery and blackmail in Lisbon; Eça's scalpel on bourgeois respectability.",
    ),
    _entry(
        "A Cidade e as Serras", "Eça de Queirós", 1900, 1901, "pt",
        "Parisian civilisation against the Portuguese hills; Eça's late, warm answer to his own realism.",
    ),
    _entry(
        "Contos (Eça de Queirós)", "Eça de Queirós", 1900, 1902, "pt",
        "Eça's short stories, from 'Singularidades de uma rapariga loira' onward, in the posthumous collection.",
    ),
    _entry(
        "A Capital Federal", "Coelho Neto", 1934, 1893, "pt",
        "A sertanejo's impressions of the new federal capital; Brazil looking at itself after the Republic.",
    ),
    _entry(
        "Mistério do Natal", "Coelho Neto", 1934, 1900, "pt",
        "Christmas tales by the most prolific Brazilian writer of his generation.",
    ),
    _entry(
        "O Cortiço", "Aluísio Azevedo", 1913, 1890, "pt",
        "A Rio tenement as a living organism; the great Brazilian naturalist novel.",
    ),
    _entry(
        "O Ateneu", "Raul Pompeia", 1895, 1888, "pt",
        "A boarding school remembered as a small, cruel world; "
        "the great Brazilian novel of school, memory and "
        "disillusion, shelved in the definitive 1905 edition "
        "with its original spelling.",
    ),
    _entry(
        "A Falência", "Júlia Lopes de Almeida", 1934, 1901, "pt",
        "Bourgeois Rio in the coffee years after Abolition: a "
        "merchant's ruin and the autonomy of the women who "
        "outlive it; the great novel of one of Brazil's most "
        "read writers at the turn of the century, shelved in "
        "the second edition of 1901 with its original spelling.",
    ),
    _entry(
        "Amor de Perdição", "Camilo Castelo Branco", 1890, 1862, "pt",
        "Simão and Teresa in love against two enemy families: "
        "the Portuguese nineteenth-century novel every reader "
        "knows, written in a Porto prison cell from a real case "
        "in the author's own family, shelved in the first "
        "edition of 1862 with its original spelling.",
    ),
    _entry(
        "Era uma vez...", "Júlia Lopes de Almeida", 1934, 1917, "pt",
        "A Brazilian fairy tale: Princess Edeltrudes, raised "
        "without ever hearing a 'no', learns to look at other "
        "people — the worst blind person is the one who will "
        "not see. The first children's book in Portuguese on "
        "this shelf, shelved in the 1917 edition with its "
        "original spelling.",
    ),
    _entry(
        "A Intrusa", "Júlia Lopes de Almeida", 1934, 1908, "pt",
        "Argemiro, a widower who swore never to marry again, "
        "hires the governess Alice to run his house and raise "
        "his children — and the whole house receives her as an "
        "intruder. First a newspaper serial in 1905, shelved "
        "here in the 1908 book edition with its original "
        "spelling.",
    ),
    _entry(
        "A Escrava Isaura", "Bernardo Guimarães", 1884, 1875, "pt",
        "Brazil's best-known abolitionist novel: Isaura, enslaved "
        "and raised as a daughter of the house, is hounded by her "
        "master Leoncio, who will not let her go. Published in "
        "1875, thirteen years before abolition, shelved here in "
        "the first edition with the spelling of the period -- the "
        "source transcription declares its corrections in its own "
        "notes.",
    ),
    _entry(
        "Helena", "Machado de Assis", 1908, 1876, "pt",
        "Machado de Assis in his romantic phase: the will of "
        "Conselheiro Vale acknowledges a daughter the family never "
        "knew, Helena is taken into the house, and Estacio, the "
        "son, falls for the one person he cannot love. Shelved "
        "here in the first edition, 1876, original spelling -- "
        "with one probable transcription slip in chapter I kept "
        "exactly as in the copy and declared on the book page.",
    ),
    _entry(
        "Iaiá Garcia", "Machado de Assis", 1908, 1878, "pt",
        "Machado de Assis's last romantic-phase novel: Luiz "
        "Garcia, a withdrawn widower living for his daughter "
        "Iaia, is steered by Valeria into marrying Estela, the "
        "young woman she raised, to keep her from her own son "
        "Jorge. Shelved here in the posthumous 1919 Garnier "
        "edition, period spelling, which spells the title "
        "'Yaya Garcia' -- declared on the book page, text exact.",
    ),
    _entry(
        "Relíquias de Casa Velha", "Machado de Assis", 1908, 1906, "pt",
        "Machado de Assis's penultimate book: the sonnet to "
        "Carolina, the stories -- among them 'Pae contra mae', "
        "Brazilian literature's hardest portrait of slavery --, "
        "critical pages and two comedies. Shelved here in the "
        "1906 H. Garnier edition, period spelling, the source "
        "copy's two transcription notes declared on the book "
        "page and kept exactly in the text.",
    ),
    _entry(
        "Histórias sem Data", "Machado de Assis", 1908, 1884, "pt",
        "Eighteen stories from Machado de Assis's maturity -- "
        "'A Egreja do Diabo', 'Capitulo dos Chapeos', 'Conto "
        "Alexandrino', 'As Academias de Siao'. Shelved here in "
        "the 1884 B. L. Garnier edition, period spelling, the "
        "printed errata kept as issued and nothing corrected "
        "here, as declared on the book page.",
    ),
    _entry(
        "O Mandarim", "Eça de Queirós", 1900, 1880, "pt",
        "Eca's fantastic novella: a poor Lisbon clerk can kill "
        "a distant mandarin in China by ringing a bell and "
        "inherit his millions, and spends the rest of the book "
        "learning the price. Shelved here in the 1880 Ernesto "
        "Chardron edition, period spelling, the old source "
        "copy's limits declared on the book page.",
    ),
    _entry(
        "A Ilustre Casa de Ramires", "Eça de Queirós", 1900,
        1900, "pt",
        "Goncalo Mendes Ramires, last of a thousand-year-old "
        "house, writes a historical novella about his "
        "ancestors while trying, through debts, elections "
        "and imagination, to be someone again -- Eca's "
        "semi-posthumous novel, and the friends' closing "
        "verdict on whom he resembles. Shelved here in the "
        "1900 Chardron edition, period spelling, the old "
        "source copy's limits declared on the book page.",
    ),
    _entry(
        "Prosas Bárbaras", "Eça de Queirós", 1900,
        1903, "pt",
        "The young Eca before the novels: the Gazeta de "
        "Portugal feuilletons of 1866-1867 and kin texts "
        "-- Notas Marginais, Macbeth, O Senhor Diabo, "
        "Memorias de uma Forca, the unfinished A Morte "
        "de Jesus -- gathered after his death with Jayme "
        "Batalha Reis's long biographical introduction. "
        "Shelved here in the 1903 Chardron edition, "
        "period spelling, the copy's limits declared on "
        "the book page.",
    ),
    _entry(
        "A Brasileira de Prazins", "Camilo Castelo Branco", 1890,
        1882, "pt",
        "Camilo's last great novel: Marta de Prazins, the "
        "'brasileira', loses her mind for love of Jose "
        "Dias and spends decades awaiting the dead "
        "beloved, amid the Maria da Fonte, priests, "
        "fidalgos and the whole Minho -- with the "
        "author's own introduction, footnotes and P.S. "
        "Shelved here in the undated Livraria Lelo "
        "edition, old spelling, the copy's limits "
        "declared on the book page.",
    ),
    _entry(
        "A Correspondência de Fradique Mendes", "Eça de Queirós",
        1900, 1900, "pt",
        "The dandy invented in 1869 with Antero and Jaime "
        "Batalha Reis, here in the narrator friend's "
        "'Memorias e Notas' and sixteen letters -- the best "
        "tailor in London, Guerra Junqueiro, Ramalho Ortigao, "
        "the immense talent of Pacheco, Madame de Jouarre "
        "and Clara. Shelved here in the semi-posthumous 1900 "
        "Chardron edition, period spelling, its repeated "
        "number III kept and the copy's limits declared on "
        "the book page.",
    ),
    _entry(
        "A Queda dum Anjo", "Camilo Castelo Branco",
        1890, 1866, "pt",
        "The parliamentary satire: Calisto Eloy, the upright "
        "morgado of Caçarelhos, is elected deputy, goes to "
        "Lisbon and falls -- chapter by chapter, from 'O "
        "heroe do conto' to baron, between the chamber, the "
        "salons and Iphigenia. Shelved here in the 1866 "
        "Campos Junior edition, period spelling, the old "
        "transcription's marks and the copy's limits declared "
        "on the book page.",
    ),
    _entry(
        "Inocência", "Visconde de Taunay",
        1899, 1872, "pt",
        "The novel of the Mato Grosso sertao: Inocencia, "
        "promised to Manecao, loves Cirino, the pharmacy "
        "practitioner passing for a doctor, while the "
        "naturalist Meyer hunts the butterfly that will carry "
        "her name. Shelved here in the posthumous 1906 "
        "N. Falcone edition, period spelling, its anonymous "
        "1905 preface, Norfini's illustrations, the copy's "
        "XXXVII slip and its limits declared on the book page.",
    ),
    _entry(
        "Cantos", "Antônio Gonçalves Dias",
        # 1860 is the third edition's year, the only year of
        # the collection the copy proves -- the gathering
        # predates it (prologue of 1857) and no first-edition
        # or first-gathering year is claimed; see the edition
        # line of its source copy below.
        1864, 1860, "pt",
        "The gathered poetry of Goncalves Dias: the Canca\u0327o "
        "do Exilio, Y-Juca-Pyrama, the Cancao do Tamoyo, the "
        "Sextilhas de Frei Antao, Herculano's 1847 article and "
        "the poet's own notes. Shelved here in the third edition, "
        "Leipzig, 1860, in his lifetime -- 1860 is this edition's "
        "year, never a first-edition claim -- period spelling "
        "with the source transcription's declared consistency, a "
        "verse per line, and the copy's limits declared on the "
        "book page.",
    ),
    _entry(
        "Marilia de Dirceo", "Tomás António Gonzaga",
        # 1824 is the year of this copy's first two Lisbon
        # parts (third part 1812), proved on its title pages
        # -- never a first-edition claim; see edition below.
        1810, 1824, "pt",
        "Dirceu's liras to Marilia, the arcadian love poetry tied "
        "to the Inconfidencia Mineira: the free pastor of the "
        "first part, the prisoner of the second, and the third "
        "part with sonnets and odes as printed in 1812. Shelved "
        "here in the Lisbon copy whose first two parts are dated "
        "1824 and third 1812 -- 1824 is this copy's year, never a "
        "first-edition claim -- period spelling, a verse per "
        "line, transcription marks and limits declared.",
    ),
    _entry(
        "Amor de Salvação", "Camilo Castelo Branco",
        # 1864 is the year of this Porto edition, in the
        # author's lifetime; its title page states no edition
        # number -- never a first-edition claim; see below.
        1890, 1864, "pt",
        "The declared counterpoint of Amor de Perdição, already "
        "on this shelf: Affonso de Teive is lost by his passion "
        "for Theodora and saved by Mafalda's love, as the "
        "author's own OBSERVAÇÃO explains the title. Shelved "
        "here in the Porto edition of 1864, in his lifetime -- "
        "the title page states no edition number, so no "
        "first-edition claim is made -- period spelling, the "
        "dedication and the OBSERVAÇÃO his own, and the copy's "
        "limits declared on the book page.",
    ),
    _entry(
        "Como e porque sou romancista", "José de Alencar",
        # 1893 is the year of this Rio de Janeiro edition; its
        # title page states no edition number -- never a
        # first-edition claim; see below.
        1877, 1893, "pt",
        "Alencar's literary autobiography in letter form, not a "
        "novel: dated and signed May 1873, he tells how O "
        "Guarani, Cinco minutos and Iracema, already on this "
        "shelf, and Lucíola were born, and the edition's own "
        "note "
        "declares the final sentence left interrupted. Shelved "
        "here in the Rio de Janeiro edition of 1893, with the "
        "short presentation by his son Mário de Alencar -- the "
        "title page states no edition number, so no "
        "first-edition claim is made -- period spelling, "
        "transcription slips kept exactly, and the copy's "
        "limits declared on the book page.",
    ),
    _entry(
        "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola",
        "Camilo Castelo Branco",
        # 1871 is the year of this Porto edition, in the
        # author's lifetime; its title page states no edition
        # number -- never a first-edition claim; see below.
        1890, 1871, "pt",
        "Camilo's comic theatre, two plays in one volume, not a "
        "novel: a three-act comedy -- the morgadinha D. Joanna, "
        "the clerk Frederico, a popular revolt, the songs of "
        "the Minho and the village Auto of the Three Wise Men "
        "staged inside the play -- and a one-act farce, José "
        "Pimenta's flute against Guterres' viola. Shelved here "
        "in the Porto edition of 1871, in the author's "
        "lifetime, with his own ADVERTENCIA -- the title page "
        "states no edition number, so no first-edition claim is "
        "made -- period spelling, transcription slips kept "
        "exactly, and the copy's limits declared on the book "
        "page.",
    ),
    _entry(
        "Os Sonetos Completos",
        "Antero de Quental",
        # 1886 is the year of this Porto edition, in the
        # poet's lifetime; its title page states no edition
        # number -- never a first-edition claim; see below.
        1891, 1886, "pt",
        "The philosophical sonnets of Antero de Quental -- "
        "'Homo', 'Elogio da Morte', 'O Inconsciente', 'Na mão "
        "de Deus' -- poetry, not a novel, with five longer "
        "opening poems and Oliveira Martins' signed preface. "
        "Shelved here in the Porto edition of 1886, in the "
        "poet's lifetime -- the title page states no edition "
        "number, so no first-edition claim is made, and "
        "'completos' is that title's own word, not a promise "
        "of sonnets written after it -- period spelling, "
        "transcription slips kept exactly, and the copy's "
        "limits declared on the book page.",
    ),
    _entry(
        "Uma Família Inglesa",
        "Júlio Dinis",
        # 1875 is the third edition, Porto, four years after
        # the author's death -- not a printing he revised,
        # never a first-edition claim; see below.
        1871, 1875, "pt",
        "The Porto novel of Júlio Dinis: the English "
        "commercial house of the Whitestones -- Mr. Richard, "
        "Jenny, Carlos -- against the Porto life of Manoel "
        "Quentino and Cecilia, in the middle of the Crimean "
        "War, 39 titled chapters and the printed index. "
        "Shelved here in the third edition, Porto, 1875, four "
        "years after the author's death, so not a printing he "
        "revised and never a first-edition claim; no preface "
        "or apparatus, period spelling ('INGLEZA' on the "
        "title page), transcription slips kept exactly, the "
        "body numbering 'Revista da noite' VI a second time "
        "declared and never renumbered, and the copy's limits "
        "declared on the book page.",
    ),
    _entry(
        "Os Fidalgos da Casa Mourisca",
        "Júlio Dinis",
        # 1871 is the Porto printing, both volumes, proved on
        # both title pages; no edition number and no month is
        # stated, so neither first edition nor lifetime nor
        # posthumous is claimed; see below.
        1871, 1871, "pt",
        "The rural novel of Júlio Dinis: the Negrões of "
        "Villar de Corvos -- D. Luiz and his sons Jorge and "
        "Mauricio -- in the indebted manor everyone calls the "
        "Casa Mourisca, against Thomé da Povoa, Bertha and "
        "the baroness Gabriella: fidalga decay against work "
        "and agricultural reform, 37 chapters and a "
        "conclusion across both volumes. Shelved here in the "
        "Porto printing of 1871, proved on both title pages "
        "-- they state no edition number, so no first-edition "
        "claim is made, and 1871 is the year of the author's "
        "death, the copy saying no month; no preface or "
        "apparatus, period spelling ('CHRONICA' on the title "
        "page), transcription slips kept exactly, the body's "
        "duplicated XV and skipped XXV declared and never "
        "renumbered, and the copy's limits declared on the "
        "book page.",
    ),
    _entry(
        "Minha Formação",
        "Joaquim Nabuco",
        # 1900 is the Rio de Janeiro and Paris printing,
        # proved on its own title page and period cover;
        # no edition number is stated, so no first-edition
        # claim is made; see below.
        1910, 1900, "pt",
        "The intellectual autobiography of Joaquim Nabuco, the "
        "abolitionist: school and academy, Bagehot, Paris in 1873-74 "
        "and Renan, London, New York and the diary of 1877, his father, "
        "Massangana, abolition, the audience with Leo XIII, and the "
        "last ten years, 1889-1899 -- a memoir, not a novel, in a "
        "preface and 26 chapters. Shelved here in the Rio de Janeiro "
        "and Paris printing of 1900, proved on its own title page and "
        "period cover -- they state no edition number, so no "
        "first-edition claim is made; preface and notes are the "
        "author's own, "
        "period spelling ('auctor', 'collegio'), transcription slips "
        "kept exactly, the heading-versus-index divergences and the "
        "copy's limits declared on the book page.",
    ),
    _entry(
        "Don Quijote de la Mancha", "Miguel de Cervantes",
        1616, 1605, "es",
        "The first modern novel and still the funniest argument "
        "for keeping books: a reader remade by what he read, "
        "preserved by copies for four centuries.",
    ),
    _entry(
        "Hamlet", "William Shakespeare", 1616, 1603, "en",
        "The most quoted play in English; a shelf without it "
        "would have to explain itself, and short works replicate "
        "cheaply on small shelves.",
    ),
    _entry(
        "Pride and Prejudice", "Jane Austen", 1817, 1813, "en",
        "Comedy of manners with a steel core; among the most "
        "reread novels in any language and a gentle first pin "
        "for a new reader.",
    ),
    _entry(
        "Frankenstein; or, The Modern Prometheus", "Mary Shelley",
        1851, 1818, "en",
        "Science fiction begins here, written by a teenager; "
        "also a standing warning to creators about abandoning "
        "what they made — a fair motto for a library.",
    ),
    _entry(
        "Les Misérables", "Victor Hugo", 1885, 1862, "fr",
        "The novel of the outcast and the law, vast and humane; "
        "included in the original French so the shelf is not "
        "only translations of other people's classics.",
        volumes=5,
    ),
    _entry(
        "Crime and Punishment", "Fyodor Dostoevsky", 1881, 1866,
        "ru",
        "A murderer argues with his own conscience for six "
        "hundred pages; the psychological novel's founding "
        "document.",
    ),
    _entry(
        "War and Peace", "Leo Tolstoy", 1910, 1869, "ru",
        "The long shelf anchor: history, family, and war at a "
        "scale that tests chunking, replication, and a reader's "
        "winter alike.",
    ),
    _entry(
        "Adventures of Huckleberry Finn", "Mark Twain", 1910,
        1884, "en",
        "A boy, a raft, and a country arguing with itself about "
        "freedom; the American classic most often challenged "
        "and most worth keeping in circulation.",
    ),
)



@dataclass(frozen=True)
class ClassicSource:
    """One curated public-domain source copy of one classic.

    ``classic_title`` names the list entry this copy shelves;
    ``title`` is the record title the fetched copy is signed
    under (a volume title for a multi-volume classic). The
    edition, license, and provenance state exactly which copy
    this is and why it may be copied, so the operator checks a
    named edition instead of trusting a bare address."""

    classic_title: str
    title: str
    author: str
    year: int
    language: str
    edition: str
    license: str
    provenance: str
    url: str
    format: str
    sha256: str = ""
    size: int = 0

    def to_fetch_entry(self) -> dict:
        from .curated_tags import curated_tags
        return {
            "url": self.url,
            "title": self.title,
            "author": self.author,
            "year": self.year,
            "language": self.language,
            "edition": self.edition,
            "license": self.license,
            "provenance": self.provenance,
            # Genre and subject from the one curated map the
            # starter shelf and the channel also read, so the
            # three doors can never tag the same book three ways.
            "tags": ["classic", "public-domain",
                     "starter-commons",
                     *curated_tags(self.title, self.author)],
            "format": self.format,
            "sha256": self.sha256,
            "size": self.size,
        }


def _source_license(death_year: int) -> str:
    return (
        "Public domain: the author died in "
        f"{death_year}, so a life-plus-70-years term has "
        "expired, and the source catalog states this copy is "
        "public domain in the USA. The operator checks the "
        "edition in hand before signing.")


def _epub_source(classic, title, author, year, language,
                 edition, license_text, ebook_no, sha256, size,
                 illustrated=False):
    # The illustrated copy is a different file at the source,
    # with different bytes: the address must name the copy
    # the pin was taken from, or a fetch refuses its own book.
    variant = "-images" if illustrated else ""
    url = (f"https://www.gutenberg.org/cache/epub/{ebook_no}"
           f"/pg{ebook_no}{variant}.epub")
    return ClassicSource(
        classic_title=classic, title=title, author=author,
        year=year, language=language, edition=edition,
        license=license_text,
        provenance=(
            "Curated public-domain source copy, source eBook "
            f"#{ebook_no} (catalog page "
            f"https://www.gutenberg.org/ebooks/{ebook_no}); "
            "fetched from the stated address and checked by "
            "the operator before signing."),
        url=url, format="epub", sha256=sha256, size=size)


# One source copy per classic, in classics-list order, except
# Les Misérables, whose French text is shelved as its five
# tomes. Every address was checked against its source catalog
# page on 2026-12-16: title, author, language, and the
# catalog's public-domain statement; then every copy was
# fetched, its own stated title/author/rights (the 1905 title
# page for Os Sertões) checked against the entry, and the
# sha256/size below pinned from those exact bytes.
CLASSIC_SOURCES: tuple[ClassicSource, ...] = (
    _epub_source(
        "Dom Casmurro", "Dom Casmurro", "Machado de Assis",
        1899, "pt",
        "Original Portuguese text, source eBook #55752",
        _source_license(1908), 55752, "f829e8a0f8bae2d3072929c8c337d7771a919ab3756521e717d82e510fe82b48", 227279),
    _epub_source(
        "Iracema", "Iracema", "José de Alencar", 1865, "pt",
        "Original Portuguese text (1890 edition with a "
        "biographical notice), source eBook #67740",
        _source_license(1877), 67740, "85e31def78c9fabcae19ea56f1cfd6969a70c1145e5eea45927a41d027bbb8de", 153682),
    ClassicSource(
        classic_title="Os Sertões", title="Os Sertões",
        author="Euclides da Cunha", year=1902, language="pt",
        edition="Original Portuguese text, third corrected "
                "edition scan (1905)",
        license=_source_license(1909),
        provenance=(
            "Curated public-domain source copy: a mechanical "
            "scan of the 1905 third edition, stated public "
            "domain in Brazil and the USA on its file page "
            "https://commons.wikimedia.org/wiki/"
            "File:Os_sert%C3%B5es_1905.pdf; fetched from the "
            "stated address and checked by the operator "
            "before signing."),
        url=("https://commons.wikimedia.org/wiki/"
             "Special:FilePath/Os_sert%C3%B5es_1905.pdf"),
        format="pdf", sha256="1d9161bd687b5c57464a8f1f68bd9d74260ea4797f1fb93afd5260edb33099e3", size=16078088),
    _epub_source(
        "Triste Fim de Policarpo Quaresma",
        "Triste Fim de Policarpo Quaresma", "Lima Barreto",
        1915, "pt",
        "Original Portuguese text (1915 edition, old "
        "spelling 'Polycarpo' on its title page), source "
        "eBook #67535",
        _source_license(1922), 67535, "15ab0aba93bbedcb45d1128becd3c9fc8419b8e9efaa0909bd23fa40cac785f0", 255261),
    _epub_source(
        "Os Maias", "Os Maias", "Eça de Queirós", 1888, "pt",
        "Original Portuguese text ('episodios da vida "
        "romantica', both volumes in one file), source "
        "eBook #40409",
        _source_license(1900), 40409, "2ce710fe2255186a9b8c1fcb944b234a972d66a0baf4cb89f6b52c92ac01f450", 691272),
    _epub_source(
        "Memórias Póstumas de Brás Cubas", "Memórias Póstumas de Brás Cubas", "Machado de Assis", 1881, "pt",
        "Original Portuguese text, source eBook #54829",
        _source_license(1908), 54829, "a7f5d0fd047b90cb7464862eb674129ef0ba058111ff257b2ae914cfe14ff4e4", 244281),
    _epub_source(
        "Papéis Avulsos", "Papéis Avulsos", "Machado de Assis", 1882, "pt",
        "Original Portuguese text, source eBook #57001",
        _source_license(1908), 57001, "3d537f19319678fd5f8cdc82f0d193307d8ae537111a42e1ca2a3208c4924e39", 212311),
    _epub_source(
        "Quincas Borba", "Quincas Borba", "Machado de Assis", 1891, "pt",
        "Original Portuguese text, source eBook #55682",
        _source_license(1908), 55682, "31bbd56b8ff0651a264e1fe7955819c7f2ee2f9d4a4d0c47194434485ba4cbf6", 269310),
    _epub_source(
        "Memorial de Aires", "Memorial de Aires", "Machado de Assis", 1908, "pt",
        "Original Portuguese text, source eBook #55797",
        _source_license(1908), 55797, "b7a3b1a8cfdf8c744af7ea609f65632c816ea8a8c500ec893974fc04b4680832", 195809),
    _epub_source(
        "Cinco minutos", "Cinco minutos", "José de Alencar", 1856, "pt",
        "Original Portuguese text, source eBook #44540",
        _source_license(1877), 44540, "2991b7f6e5ecca9daccb6a05059ab5b00f19e55f295988acbede0045e4c55713", 103513),
    _epub_source(
        "O Guarani", "O Guarani — volume 1", "José de Alencar", 1857, "pt",
        "Original Portuguese text, source eBook #67724",
        _source_license(1877), 67724, "54fcaac89defc937d364487aab4f6eeabbe14e609b3f21a9d92d881c346cba22", 254093),
    _epub_source(
        "O Guarani", "O Guarani — volume 2", "José de Alencar", 1857, "pt",
        "Original Portuguese text, source eBook #67725",
        _source_license(1877), 67725, "b6f9a56debcae8fed60401acf22986231d21de741669c9367226203b67df6536", 236590),
    _epub_source(
        "A Pata da Gazela", "A Pata da Gazela", "José de Alencar", 1870, "pt",
        "Original Portuguese text, source eBook #67831",
        _source_license(1877), 67831, "48da895cd73e86ba68c6401f3d6918e9efc14c6542f7a1e6ed02fc58d8c8f65e", 200020),
    _epub_source(
        "Ubirajara", "Ubirajara", "José de Alencar", 1874, "pt",
        "Original Portuguese text, source eBook #38496",
        _source_license(1877), 38496, "c2f3b14396da62efda65e04398d9caf6d9b66b5c18459d6338218a29531e8639", 128784),
    _epub_source(
        "O Primo Basílio", "O Primo Basílio", "Eça de Queirós", 1878, "pt",
        "Original Portuguese text, source eBook #42942",
        _source_license(1900), 42942, "58d54f5d9994adb52e349a8cd09d612d8a13a2e3d81fd87ff44ffbed7c3c278b", 441115),
    _epub_source(
        "A Cidade e as Serras", "A Cidade e as Serras", "Eça de Queirós", 1901, "pt",
        "Original Portuguese text, source eBook #18220",
        _source_license(1900), 18220, "c793b25a51c213365f5196b3459dda7e48ae0f66f38c59c7046a95392874f0a7", 284908),
    _epub_source(
        "Contos (Eça de Queirós)", "Contos", "Eça de Queirós", 1902, "pt",
        "Original Portuguese text, source eBook #31347",
        _source_license(1900), 31347, "fb3db62978cabf2241609a305827d07991dfb6dfbdd337453b7037af9045139d", 257615),
    _epub_source(
        "A Capital Federal", "A Capital Federal", "Coelho Neto", 1893, "pt",
        "Original Portuguese text, source eBook #70121",
        _source_license(1934), 70121, "3e7b21d6429a0d4572c9eb14875db42f3ddb5e4be467f7478e9c2f17dfca38f2", 257121),
    _epub_source(
        "Mistério do Natal", "Mistério do Natal", "Coelho Neto", 1900, "pt",
        "Original Portuguese text, source eBook #34750",
        _source_license(1934), 34750, "38c2645f65b015ea17f3721b447ae1166d1655c67f9a4f2fa1cb0ebf32c6febb", 124118),
    _epub_source(
        "O Cortiço", "O Cortiço", "Aluísio Azevedo", 1890, "pt",
        "Original Portuguese text, source eBook #69187",
        _source_license(1913), 69187, "26705e9badb4eebfdb2f28633bdace2e73f0f689e214cbcc25474e3b020ee54a", 276728),
    _epub_source(
        "O Ateneu", "O Ateneu", "Raul Pompeia", 1888, "pt",
        "Original Portuguese text, definitive second edition "
        "(1905), original spelling ('O Atheneu (chronica de "
        "saudades)' on its title page; no translator and no "
        "modern editorial apparatus), source eBook #68541",
        _source_license(1895), 68541, "ab11ca06741c73a586d41017176b840da56bd4a73e712828200340200838e6eb", 275672),
    _epub_source(
        "A Falência", "A Falência", "Júlia Lopes de Almeida",
        1901, "pt",
        "Original Portuguese text, second edition (1901, the "
        "year of first publication), original spelling ('A "
        "Fallencia' on its title page; no translator and no "
        "modern editorial apparatus), source eBook #69229",
        _source_license(1934), 69229, "8a63e91cb2f39c0030c466b1ebe51902794686ff78777693282a215f13a1bd6a", 266917),
    _epub_source(
        "Amor de Perdição", "Amor de Perdição",
        "Camilo Castelo Branco",
        1862, "pt",
        "Original Portuguese text, first edition (Porto, 1862, "
        "in the author's lifetime), original spelling ('Amor de "
        "Perdição (Memorias d'uma familia)' on its title page; "
        "no translator and no modern editorial apparatus; the "
        "source transcription keeps its plain-text marks, e.g. "
        "'v. s.^a'), source eBook #16425",
        _source_license(1890), 16425, "a7aacc7332296867b8263b0fdb0d2c2ba48730719b164ff0b78a85921d2a19c3", 201115),
    _epub_source(
        "Era uma vez...", "Era uma vez...",
        "Júlia Lopes de Almeida",
        1917, "pt",
        "Original Portuguese text, 1917 edition (Rio de "
        "Janeiro, Jacintho Ribeiro dos Santos, in the author's "
        "lifetime), original spelling (no translator and no "
        "modern editorial apparatus; the epigraph verses are "
        "by Filinto de Almeida, died 1945; the copy carries no "
        "interior illustrations, only the unsigned 1917 "
        "cover), source eBook #69239",
        _source_license(1934), 69239, "5284d2c831a2c1411fe4411d5184d6be24e88550ff44e95bfb4eeb8d116f9ece", 79506),
    _epub_source(
        "A Intrusa", "A Intrusa",
        "Júlia Lopes de Almeida",
        1908, "pt",
        "Original Portuguese text, 1908 edition (Livraria "
        "Francisco Alves, in the author's lifetime; first a "
        "newspaper serial in the Jornal do Commercio, Rio de "
        "Janeiro, 1905, as the edition's own note says), "
        "original spelling (no translator and no modern "
        "editorial apparatus; the copy carries no interior "
        "illustrations, only the typographic 1908 title page), "
        "source eBook #67594",
        _source_license(1934), 67594, "4a3e72e6e89a9c6bf13155dc75822e557fda11d59303c74f0c99b55de974aaea", 323037),
    _epub_source(
        "A Escrava Isaura", "A Escrava Isaura",
        "Bernardo Guimarães",
        1875, "pt",
        "Original Portuguese text, first edition, 1875 (B. L. Garnier, "
        "Rio de Janeiro, in the author's lifetime), spelling of the "
        "period -- the source transcription declares, in its own notes "
        "at the end of the copy, that punctuation, spelling and evident "
        "typographical errors were corrected and inconsistent spellings "
        "were unified to the most frequent form, so this is not a "
        "letter-for-letter reproduction of the print (no translator "
        "and no modern editorial apparatus; the copy carries no "
        "interior illustrations, only the typographic 1875 title "
        "page), source eBook #74475",
        _source_license(1884), 74475, "c25d379521577093bd3ec9957a0a97491b50fb7c397595587449b682f9decdf4", 280373),
    _epub_source(
        "Helena", "Helena",
        "Machado de Assis",
        1876, "pt",
        "Original Portuguese text, first edition, 1876 (B. L. Garnier, "
        "Rio de Janeiro, in the author's lifetime), original spelling "
        "-- the source copy carries no transcription notes and has at "
        "least one probable transcription slip already in chapter I "
        "('acompanharam o fim do até a morada ultima', where the sense "
        "asks for 'finado'), kept exactly as in the copy and declared "
        "on the book page, never silently corrected (no translator and "
        "no modern editorial apparatus; the copy carries no interior "
        "illustrations, only the typographic 1876 title page), source "
        "eBook #67162",
        _source_license(1908), 67162, "b6265299a1d2c7de9186f4a3867509307cc06b4e0bc7d96a28d29512993fda6b", 214606),
    _epub_source(
        "Iaiá Garcia", "Iaiá Garcia",
        "Machado de Assis",
        1878, "pt",
        "Original Portuguese text, the posthumous 1919 'nova edição' "
        "(Livraria Garnier, Rio de Janeiro--Paris, Collecção dos "
        "Autores Celebres da Litteratura Brasileira), not the first "
        "edition of 1878, period spelling -- the copy spells the "
        "title 'Yayá Garcia', shelved here under today's 'Iaiá "
        "Garcia' so readers find it, with the 1919 spelling declared "
        "on the book page and kept exactly in the text; the source "
        "copy carries no transcription notes (no translator and no "
        "modern editorial apparatus; no interior illustrations, only "
        "the typographic 1919 title page), source eBook #67780",
        _source_license(1908), 67780, "e0d483e3e64cbe715e842898428b5c629d4a2ea5b94df003db6f6e55375c2a52", 290271),
    _epub_source(
        "Relíquias de Casa Velha", "Relíquias de Casa Velha",
        "Machado de Assis",
        1906, "pt",
        "Original Portuguese text, the 1906 H. Garnier, "
        "Livreiro-Editor edition (Rio de Janeiro--Paris), the year "
        "of the original publication and in the author's lifetime, "
        "period spelling -- the title page spells 'Reliquias de "
        "Casa Velha', shelved here under today's 'Relíquias de Casa "
        "Velha'; the source copy carries two transcription notes, "
        "kept at the end of the book exactly as they stand: obvious "
        "publisher errors were corrected by the source and the index "
        "was moved to the front -- nothing else was corrected here "
        "(no translator, no modern editorial apparatus, no interior "
        "illustrations, only the typographic 1906 title page, and "
        "even the publisher's advertisement for another book before "
        "it, as issued), source eBook #67935",
        _source_license(1908), 67935, "76ba5c1bd802823674e8307acfa86dc96ba29709fc145ae7bdc1d788dac99c24", 250032),
    _epub_source(
        "Histórias sem Data", "Histórias sem Data",
        "Machado de Assis",
        1884, "pt",
        "Original Portuguese text, the 1884 B. L. Garnier, "
        "Livreiro-Editor edition (Rio de Janeiro), the year of "
        "the original publication and in the author's lifetime, "
        "period spelling -- the title page spells 'Historias "
        "sem Data', shelved here under today's 'Histórias sem "
        "Data'; the printed errata is kept as issued and the "
        "errors it lists were not corrected here, nor the "
        "transcription slips (one story is 'SACHRISTAO' in the "
        "body and 'SACRISTAO' in the index), and the source "
        "copy's {n} page markers stay in the text (no "
        "translator, no modern editorial apparatus, no interior "
        "illustrations, only the source-generated cover), "
        "source eBook #33056",
        _source_license(1908), 33056, "2520939c677fb93bf8bf274187affc16f951d35aac7213488d2190f7bcec2b2c", 208478),
    _epub_source(
        "O Mandarim", "O Mandarim",
        "Eça de Queirós",
        1880, "pt",
        "Original Portuguese text, the 1880 Livraria "
        "Internacional de Ernesto Chardron edition (Porto e "
        "Braga), in the author's lifetime -- the novella ran as "
        "a serial in July 1880 and came out enlarged in book "
        "form the same year; period spelling ('Theodoro', "
        "'QUEIROZ' on the title page, 'phantasia'), the "
        "printer's colophon kept at the end; the source copy is "
        "old HTML with no marked paragraphs, so the site page "
        "separates them by the copy's own double breaks without "
        "touching a word, transcription slips kept exactly, and "
        "the title page's typographic ornament did not come as "
        "an image in the copy, only an empty marker (no "
        "translator, no modern editorial apparatus, no interior "
        "illustrations, only the source-generated cover), "
        "source eBook #16384",
        _source_license(1900), 16384, "3262e7b16c0e7c08e971b6532be35851a7196067f64fb3ad9f508bdead318735", 142837),
    _epub_source(
        "A Ilustre Casa de Ramires",
        "A Ilustre Casa de Ramires",
        "Eça de Queirós",
        1900, "pt",
        "Original Portuguese text, the 1900 Livraria Chardron "
        "(Lello & Irmão, Porto) edition, semi-posthumous -- "
        "the serial ran unfinished in the Revista Moderna "
        "(1897-1899) and the book came out in 1900, shortly "
        "after the author's death, its own printed note "
        "stating that the proof revision from page 417 to "
        "the end was not his and followed the original "
        "strictly; period spelling ('A Illustre Casa de "
        "Ramires' and 'Queiroz' on the title page, 'aldêa'), "
        "the Brazil property notice and the publisher's "
        "catalogue kept as printed; the source copy is old "
        "HTML with no marked paragraphs, so the site page "
        "separates them by the copy's own double breaks "
        "without touching a word, transcription slips kept "
        "exactly, and the title page's ornament did not come "
        "as an image in the copy, only an empty marker (no "
        "translator, no modern editorial apparatus, no "
        "interior illustrations, only the source-generated "
        "cover), source eBook #23145",
        _source_license(1900), 23145, "787d5ff380a66aa6b47e891b76cd9b3a1be33c2ed2cdb3fe1110b317c73d9120", 384807),
    _epub_source(
        "Prosas Bárbaras",
        "Prosas Bárbaras",
        "Eça de Queirós",
        1903, "pt",
        "Original Portuguese text, the 1903 Livraria Chardron "
        "(Lello & Irmão, Porto) edition, posthumous -- the "
        "young Eca's Gazeta de Portugal feuilletons and kin "
        "texts, with the long biographical introduction by "
        "Jayme Batalha Reis (1847-1935; the introduction is "
        "itself public domain in Brazil since 2006); period "
        "spelling ('Prosas Barbaras' unaccented on the title "
        "page, 'auctor', 'marginaes'), the publisher's "
        "catalogue and the Brazil property notice kept as "
        "printed; the source copy's two notes declared: the "
        "source corrected the printed errata's problems "
        "(the errata itself kept) and punctuation and "
        "spelling problems, nothing corrected here; the "
        "frontispiece monument did not come as an image, "
        "only its caption, and 'A Morte de Jesus' stayed "
        "unfinished, as the editors' printed note says (no "
        "translator, no interior illustrations, only the "
        "1903 title page), source eBook #68986",
        "Public domain: the author died in 1900 and the "
        "introduction author, Jaime Batalha Reis, in "
        "1935, so life-plus-70-years terms have expired "
        "(the introduction in Brazil since 2006), and "
        "the source catalog states this copy is public "
        "domain in the USA. The operator checks the "
        "edition in hand before signing.", 68986,
        "adb83ee9da8e25755652f4ccb2263672df13ed11d0707f1152f20fbb140ca4ca", 298541),
    _epub_source(
        "A Brasileira de Prazins",
        "A Brasileira de Prazins",
        "Camilo Castelo Branco",
        1882, "pt",
        "Original Portuguese text, the Livraria Lelo, "
        "Limitada (Porto) edition, Coleccao Lusitania, "
        "undated on its title page -- 'edicao conforme a "
        "1.a, revista pelo Auctor'; the source catalogues "
        "it as 1890, a year the title page does not confirm, "
        "so only what the title page says is claimed here; "
        "old spelling ('A Brazileira', 'Camillo Castello "
        "Branco', 'scenas do Minho'), the printed index kept, "
        "and the introduction, the footnotes and the P.S. "
        "are the author's own (dated S. Miguel de Seide, "
        "December 1882); no preface or notes by anyone else, "
        "modern or not, nothing corrected here (no "
        "translator, no interior illustrations, only the "
        "bound cover and the title page), source eBook #68905",
        _source_license(1890), 68905,
        "6f21d5dba2067ffea8e80cb97a46c36e1842b78ed94afe5e88ac66c99ca80a9e", 430515),
    _epub_source(
        "A Correspondência de Fradique Mendes",
        "A Correspondência de Fradique Mendes",
        "Eça de Queirós",
        1900, "pt",
        "Original Portuguese text, the 1900 Livraria Chardron "
        "(Lello & Irmão, Porto) edition, semi-posthumous -- "
        "the author died in 1900 and did not publish the book "
        "in his lifetime, and only what the title page says is "
        "claimed here (no first-edition or author-revision "
        "claim); period spelling ('A CORRESPONDENCIA DE "
        "FRADIQUE MENDES (MEMORIAS E NOTAS)' and 'Queiroz' on "
        "the title page, 'Paschoa', 'hontem'), the Brazil "
        "property notice and the publisher's catalogue kept "
        "as printed; the edition repeats the number III in "
        "the Memorias (I, II, III, III, IV, V, VI, VII, the "
        "two III distinct) and it is kept exactly, never "
        "renumbered; the letters' '(Trad.)' marks are the "
        "work's own fiction, as its note [2] says, and the "
        "three final notes are the narrator's -- no "
        "translator, no preface or notes by anyone else, "
        "modern or not; no printed index and no 'FIM' in the "
        "copy, completeness checked by its marked pages "
        "([2]-[244], only the 'AS CARTAS' divider missing) "
        "and the letter list, one declared slip ('joujarre', "
        "once, letter VII) kept; the source copy is old HTML "
        "with no marked paragraphs, so the site page "
        "separates them by the copy's own double breaks "
        "without touching a word, and the title page's "
        "ornament did not come as an image in the copy, only "
        "an empty marker (no interior illustrations, only the "
        "source-generated cover, not a period cover), source "
        "eBook #27637",
        _source_license(1900), 27637,
        "8f2a69e9ee9a59d2773b7dfe3075c0c10eed76136b8b2544806534af29d1ff70", 235671),
    _epub_source(
        "A Queda dum Anjo",
        "A Queda dum Anjo", "Camilo Castelo Branco",
        1866, "pt",
        "Original Portuguese text, the 1866 Livraria de "
        "Campos Junior (Lisboa) edition, in the author's "
        "lifetime -- only what the title page says is claimed "
        "here (no first-edition claim); period spelling ('A "
        "QUEDA D'UM ANJO' and 'Camillo Castello Branco' on "
        "the title page, 'heroe', 'pae', 'egreja', 'hontem'); "
        "the dedication to Antonio Rodrigues Sampaio and "
        "notes [1]-[21] are the work's own -- no translator, "
        "no preface or notes by anyone else; no page markers "
        "in the copy, completeness checked by the printed "
        "index (dedication, chapters I-XXXVI with their "
        "subtitles and Conclusão, matching exactly), the FIM "
        "and the paired notes, not by pagination; the source "
        "copy is an old plain-text transcription and keeps "
        "its marks in the exact bytes (asterisks around the "
        "chapter subtitles, 'v. ex.^a' superscripts, '[~q]' "
        "abbreviations in note [6]) -- the site page removes "
        "only the subtitle asterisks, joins each subtitle to "
        "its numeral as the printed index does, and renders "
        "the caret superscripts as superscripts, declared "
        "there, without rewriting a word; the notes carry no "
        "anchors, so they are not clickable; transcription "
        "slips may exist and were not audited page by page "
        "against the printed edition; no interior "
        "illustrations, only the source-generated cover, not "
        "a period cover, source eBook #17927",
        _source_license(1890), 17927,
        "8686ba92a1dc56311818c65fc8e8db8b12029a0e35a4b842469f281c1a21b453", 212396),
    _epub_source(
        "Inocência",
        "Inocência", "Visconde de Taunay",
        1872, "pt",
        "Original Portuguese text, the 1906 N. Falcone & Cia. "
        "(S. Paulo) edition, 'Decimo Primeiro Milheiro' on "
        "the title page, posthumous (the author died in 1899) "
        "-- not a first edition, and only what the title page "
        "says is claimed here; the card's 1872 is the "
        "conventional year (the author's dedication is dated "
        "8 July 1872) and this copy's own preface says the "
        "novel 'appareceu em 1873'; period spelling "
        "('INNOCENCIA', 'Matto-Grosso', 'hospedes', "
        "'morphetico', 'IDYLLIO'); the apparatus is all of "
        "the period, nothing modern: an unsigned preface "
        "dated S. Paulo, December 1905, which declares slight "
        "editorial touches ('ligeiros retoques') to the first "
        "chapters from originals the author left, a quotation "
        "from Francisco Octaviano (1825-1889), the chapter "
        "epigraphs and their unnamed translations as printed "
        "in the work and this edition, and 123 "
        "sertao-glossary notes with paired anchors and no "
        "modern signature; six period illustrations by "
        "Alfredo Norfini (1867-1944) with their captions "
        "(captions repeat a body sentence, as printed) and "
        "the scanned 1906 title page as cover, a real title "
        "page, not a generated or colour period cover; "
        "chapter I carries its own subsections II and III "
        "before chapter II, so a generated index shows them "
        "between chapters I and II, as the edition sets them; "
        "where the printed index asks XXVII the copy heads "
        "the chapter 'CAPITULO XXXVII SCENAS INTIMAS' -- kept "
        "exactly in the EPUB and on the site page, never "
        "silently renumbered, declared there; the site page's "
        "only cleanup is declared there; no page markers, "
        "completeness checked by the printed index "
        "(dedication, preface, chapters I-XXX with that one "
        "slip, epilogue), the FIM and the 123 paired notes, "
        "not by pagination; transcription slips beyond the "
        "XXXVII may exist and were not audited page by page "
        "against the printed edition; source eBook #68635",
        "Public domain: the author died in 1899 and the "
        "illustrator Alfredo Norfini in 1944, so "
        "life-plus-70-years terms have expired; the unsigned "
        "1905 preface, published in 1906, is anonymous on the "
        "face of the copy, so under article 43 of Brazilian "
        "Law 9.610/1998 (70 years from 1 January of the year "
        "after first publication) its term ended in 1977 -- "
        "residual risk declared: if its author were ever "
        "shown to have made himself known and to have died "
        "after 1955, that article's sole paragraph would "
        "reopen the preface alone, and nothing in the copy or "
        "the catalog points that way. The source catalog "
        "states this copy is public domain in the USA. The "
        "operator checks the edition in hand before signing.",
        68635, "aae8733f55017efc1234d0846bbc6e91aadad2d0be812d65c9c2cf5b3b9590ed", 737915, illustrated=True),
    _epub_source(
        "Cantos",
        "Cantos", "Antônio Gonçalves Dias",
        1860, "pt",
        "Original Portuguese text, the third edition, Leipzig, "
        "1860 ('TERCEIRA EDICÇÃO.' on the title page), in the "
        "author's lifetime, dedicated to Dr. G. S. de Capanema; "
        "the card's 1860 is this edition's year, the only year "
        "the copy proves for it -- not a first edition and not "
        "the first gathering: it gathers Primeiros (prologue Rio, "
        "July 1846), Segundos, Novos and Ultimos Cantos (footnote "
        "[4]: printed in 1851), the gathering's 'Sirva de "
        "Prologo' is dated Dresden, 30 March 1857, so the "
        "gathering predates 1860, and the copy does not give the "
        "first gathering's year, not invented here; period "
        "spelling ('seo', 'meo', 'Deos', 'céo', 'Y-Juca-Pyrama', "
        "'exilio' unaccented, 'sabiá' accented), with Herculano's "
        "1847 article and the poet's own notes; the source "
        "transcription declares, in its NOTAS DE TRANSCRIÇÃO kept "
        "at the close, evident errors corrected and spelling, "
        "punctuation and hyphenization made consistent where a "
        "predominant preference was found -- untouched "
        "orthography is not claimed; the foreign epigraphs are "
        "the edition's, the marked translations the poet's; "
        "repeated headings stay repeated as printed ('PRIMEIROS "
        "CANTOS.', 'POESIAS AMERICANAS.', 'POESIAS DIVERSAS.' and "
        "'HYMNOS.' twice each; 'TABYRA.', 'AOS PERNAMBUCANOS.' "
        "and 'TABYRA. (POESIA AMERICANA.)' where the index lists "
        "two), an untitled 'IV. ——' stays untitled, and the "
        "Ultimos dedication to A. T. de Carvalho Leal has no "
        "heading, so a generated index may miss it; the scanned "
        "real 1860 title page as cover and the portrait it "
        "announces; no printed FIM, and none invented; "
        "completeness by printed index, printed pagination "
        "(vii-xx and 3-422 in order, only blank leaves 114, 168 "
        "and 270 missing) and the close (last poem, notes, four "
        "paired footnotes, Leipzig colophon), not page by page "
        "against a facsimile; slips may exist ('nossas ores' in "
        "the dedication, likely truncated 'flores'), kept "
        "exactly; a verse per line, the stanzas separated, in "
        "program and site page, whose only cleanup is declared "
        "there; source eBook #74854",
        "Public domain, piece by piece: the author died in 1864, "
        "Alexandre Herculano, whose 1847 article the edition "
        "carries, in 1877, and Carlos Guido, quoted in part in "
        "the poet's own 'Retractação' note, in 1918, so "
        "life-plus-70-years terms have expired; the epigraphs and "
        "the citations in the notes were all printed in this 1860 "
        "edition, their identifiable authors dead in the "
        "nineteenth century (the latest identified, Zorrilla, in "
        "1893) -- residual honesty declared: two or three "
        "abbreviated epigraph attributions were not identified "
        "name by name, short quotations printed in 1860 by then "
        "adult, published authors, no modern apparatus; the "
        "portrait engraving is anonymous on the face of the copy "
        "(only the poet's facsimile signature), published in "
        "1860, so under article 43 of Brazilian Law 9.610/1998 "
        "its term ended in 1931. The source catalog states this "
        "copy is public domain in the USA. The operator checks "
        "the edition in hand before signing.",
        74854, "76d884cae9fffc1b3a0f5f939132ce41781c83ee7903ba254a3caadc396ca7fe", 600437, illustrated=True),
    _epub_source(
        "Marilia de Dirceo",
        "Marilia de Dirceo", "Tomás António Gonzaga",
        1824, "pt",
        "Original Portuguese text, the Lisbon copy proved on its "
        "own title pages: first and second parts 'POR T.A.G.', "
        "Lisbon, Typ. de J.F.M. de Campos, 1824, and a third "
        "part, Lisbon, Impressao Regia, 1812, 'Com licenca', "
        "bound in the same source copy; the card's 1824 is this "
        "copy's year for its first two parts, not a first edition "
        "and no earlier year claimed from outside the copy; "
        "period spelling as transcribed ('hum', 'Deos', 'Lyra', "
        "'bella', 'ceo' with its accents as set), no modern "
        "apparatus, notes or introduction -- only the anonymous "
        "1812 editor's 'AO LEITOR.', which warns that another "
        "third part then in print was by another hand; the third "
        "part's attribution is the 1812 edition's, its title page "
        "transcribed 'POR F.A.G.' exactly as the copy has it, and "
        "authenticity of every third-part poem, sonnet and ode is "
        "not asserted here; the marked 'Traduccao.' lira stays as "
        "printed in 1812; transcription marks stay visible "
        "('[~q]', '[~u]', 'FIM DA 1.^a PARTE.'), no cleanup "
        "claimed; printed closes kept ('FIM DA 1.^a PARTE.', "
        "'FIM.' after the second part, 'FIM' at the end), none "
        "invented; repeated 'LYRA' headings stay repeated by "
        "part, so a generated index must qualify them; no "
        "illustrations, only the source-generated cover, not a "
        "period cover; completeness by the three title pages, the "
        "part closes and the final ode, not page by page against "
        "a facsimile, and transcription slips may exist, kept "
        "exactly; a verse per line in the program; source eBook "
        "#18082",
        "Public domain, piece by piece: the author died in 1810 "
        "(the source catalog's dates), so a life-plus-70-years "
        "term expired long ago; every other piece in the copy was "
        "printed in 1812 or 1824 -- the anonymous 1812 editor's "
        "'AO LEITOR.' (anonymous on the face of the copy, article "
        "43 of Brazilian Law 9.610/1998 term ended in 1883), the "
        "marked translation and any third-part poem whose hand is "
        "disputed, all by then-published authors of the early "
        "nineteenth century at the latest, no modern edition, "
        "translation, notes or apparatus; the source "
        "transcription credits and license in the exact bytes are "
        "the source's own, and the source catalog states this "
        "copy is public domain in the USA. The operator checks "
        "the edition in hand before signing.",
        18082, "02c37e86c08b76b4c4ff54b96b39e88847999480fb971f2f14746b5b463d9ec2", 138701),
    _epub_source(
        "Amor de Salvação",
        "Amor de Salvação", "Camilo Castelo Branco",
        1864, "pt",
        "Original Portuguese text, the Porto edition of 1864, "
        "in the author's lifetime, proved on its own title "
        "page ('AMOR DE SALVAÇÃO / POR / CAMILLO "
        "CASTELLO-BRANCO', Porto, 1864); the title page states "
        "no edition number, so 1864 is this edition's year, "
        "not a first edition and none claimed from outside the "
        "copy; period spelling as transcribed ('céo', 'mez', "
        "'ella', 'Affonso', 'Theodora', 'humilimamente', "
        "'sosinha'), no cleanup claimed; the dedication 'A "
        "JOSÉ GOMES MONTEIRO' and the OBSERVAÇÃO are the "
        "author's own, signed in the copy; the title-page "
        "epigraphs are Byron (Don Juan, died 1824) and Victor "
        "Hugo (Les Misérables, died 1885), and the short "
        "quotations found inside are Almeida Garrett (died "
        "1854) and António Feliciano de Castilho (died 1875); "
        "declared limit: that enumeration of internal "
        "quotations comes from directed sweeps (likely author "
        "names, attribution verbs, quoted passages, headings) "
        "plus sampling, not a line-by-line reading of the "
        "whole novel -- an unnoticed short quotation would "
        "still be text printed in this 1864 edition; no "
        "translator, no illustrations and no modern editorial "
        "apparatus, notes or introduction; chapters I to XXIII "
        "and the CONCLUSÃO whole and in order, the printed "
        "'FIM' kept where the edition prints it, none "
        "invented; the title stands twice at the front "
        "(half-title and title page), kept twice; only the "
        "source-generated cover, not a period cover; "
        "completeness by the title page, the chapter sequence, "
        "the printed pagination and the FIM, not page by page "
        "against a facsimile, and transcription slips may "
        "exist, kept exactly; source eBook #26988",
        "Public domain, piece by piece: the author died in "
        "1890, so under Brazilian Law 9.610/1998, article 41 "
        "(life plus 70 years), his text -- novel, dedication "
        "and OBSERVAÇÃO, in an edition of his lifetime -- has "
        "been public domain since 1961; the title-page "
        "epigraphs are Byron (died 1824) and Victor Hugo "
        "(died 1885), the short quotations found inside are "
        "Almeida Garrett (died 1854) and António Feliciano de "
        "Castilho (died 1875), every term long expired; that "
        "enumeration is by directed sweeps plus sampling, not "
        "a line-by-line reading, declared here rather than "
        "hidden, and any unnoticed short quotation was in any "
        "case printed in 1864; no modern edition, translation, "
        "notes or apparatus; the source transcription credits "
        "and license in the exact bytes are the source's own, "
        "and the source catalog states this copy is public "
        "domain in the USA. The operator checks the edition "
        "in hand before signing.",
        26988, "f6f7e9e4f7407823c95a9184328a9542db39103fdb78d10d5cf91587135e7a76", 208850),
    _epub_source(
        "Como e porque sou romancista",
        "Como e porque sou romancista", "José de Alencar",
        1893, "pt",
        "Original Portuguese text, the Rio de Janeiro edition "
        "of 1893 proved on its own title page ('JOSÉ DE "
        "ALENCAR / Como e porque sou romancista', Rio de "
        "Janeiro, Typ. de G. Leuzinger & Filhos, Rua d'Ouvidor "
        "31, 1893), the title standing twice at the front, "
        "kept twice; the title page states no edition number, "
        "so 1893 is this edition's year, not a first edition "
        "and none claimed from outside the copy; a literary "
        "autobiography in letter form, not a novel, dated and "
        "signed May 1873, its final sentence left interrupted "
        "as the edition's own note [3] declares, kept "
        "interrupted; the short presentation is signed Mario "
        "Alencar, Rio, April 1893 (Mário de Alencar, the "
        "author's son, died 1925); period spelling as "
        "transcribed ('litteraria', 'author', 'edictor', "
        "'Guarany', 'Luciola'), no cleanup claimed, and "
        "transcription slips observed and kept exactly "
        "('trimphante', 'tom a rota asperrima' in chapter "
        "VIII); the only quotations in guillemets are two "
        "sentences by José da Silva Mendes Leal (died 1886), "
        "from the introduction to Calabar, and a one-sentence "
        "anonymous newspaper notice, all printed in 1893; "
        "declared limit: that enumeration comes from directed "
        "sweeps (the guillemets exhaustively, likely author "
        "names, attribution verbs) plus sampling, not a "
        "line-by-line reading -- an unnoticed short quotation "
        "would still be text printed in this 1893 edition; no "
        "translator, no illustrations and no modern editorial "
        "apparatus; chapters I to VIII whole and in order and "
        "the edition's three footnotes; only the "
        "source-generated cover, not a period cover; "
        "completeness by the title page, the chapter sequence "
        "and the signature, not page by page against a "
        "facsimile; source eBook #29040",
        "Public domain, piece by piece: the author died in "
        "1877, so under Brazilian Law 9.610/1998, article 41 "
        "(life plus 70 years), his letter and his signed note "
        "[1] have been public domain since 1948; the 1893 "
        "presentation is by Mário de Alencar, the author's "
        "son, who died in 1925, public domain since 1996; the "
        "unsigned notes [2] and [3] were printed in this 1893 "
        "edition, and even as anonymous work their term "
        "(article 43, 70 years from publication) long expired; "
        "the only quotations in guillemets are two sentences "
        "by José da Silva Mendes Leal (died 1886) and a "
        "one-sentence anonymous newspaper notice, all printed "
        "in 1893; that enumeration is by directed sweeps plus "
        "sampling, not a line-by-line reading, declared here "
        "rather than hidden, and any unnoticed short quotation "
        "was in any case printed in 1893; no modern edition, "
        "translation, notes or apparatus; the source "
        "transcription credits and license in the exact bytes "
        "are the source's own, and the source catalog states "
        "this copy is public domain in the USA. The operator "
        "checks the edition in hand before signing.",
        29040, "bdea5ed796db87b91445963d149105c7be18cc6996b593582d4b94e696a65703", 103218),
    _epub_source(
        "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola",
        "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola",
        "Camilo Castelo Branco",
        1871, "pt",
        "Original Portuguese text, the Porto edition of 1871 "
        "proved on its own title page, in the "
        "author's lifetime; the title page states no edition "
        "number, so 1871 is this edition's year, not a first "
        "edition and none claimed from outside the copy; comic "
        "theatre, two plays, not a novel -- a three-act comedy "
        "and a one-act farce -- with the author's own "
        "ADVERTENCIA and his signed performance-rights notice "
        "of 3 February 1871 kept exactly at the end, a "
        "historical reservation long expired with the author's "
        "term, not a modern license; the composer named in the "
        "ADVERTENCIA, Francisco de Sá Noronha (died 1881), did "
        "not in the end collaborate, and no music or score is "
        "in the copy, only tune titles as stage directions; the "
        "sung verses are, by the author's own declaration, made "
        "or copied from popular songs, the village Auto of the "
        "Minho included, no author named anywhere in the copy "
        "and printed in 1871; declared limit: that enumeration "
        "comes from directed sweeps plus sampling, not a "
        "line-by-line reading, and no "
        "verse-by-verse proof is claimed that every copied folk "
        "verse was anonymous -- the basis is the author's own "
        "declaration, no author named and printing in 1871; "
        "period spelling as transcribed ('theatro', 'comedia', "
        "'scena', 'noute'), no cleanup claimed, and "
        "transcription slips observed and kept exactly ('Vigor "
        "Hugo' for Victor, 'rewolver', 'cicumstantes' in a "
        "stage direction); the farce's scene numbering "
        "jumps from SCENA X to SCENA XII with no visible gap in "
        "the action -- a likely numbering slip of the edition "
        "or of the transcription, which of the two not proved "
        "-- kept as found, never renumbered; no translator, no "
        "illustrations and no modern editorial apparatus; both "
        "plays whole, acts, scenes and both printed endings; "
        "only the source-generated cover, not a period cover; "
        "completeness by the title page, the act and scene "
        "sequence and the printed endings, not page by page "
        "against a facsimile; source eBook #30461",
        "Public domain, piece by piece (source eBook #30461): "
        "the author died in 1890, so under Brazilian Law "
        "9.610/1998, article 41 (life plus 70 years), both "
        "plays, the ADVERTENCIA and the signed 1871 notice have "
        "been public domain since 1961, and that notice's "
        "historical reservation of performance rights expired "
        "with the author's term; the composer named in the "
        "ADVERTENCIA, Francisco de Sá Noronha (died 1881), did "
        "not collaborate and no music or score of his is in the "
        "copy, only tune titles as stage directions; the folk "
        "verses and the Minho village auto are, by the author's "
        "own declaration, made or copied from popular songs, no "
        "author named, printed in 1871, and even as anonymous "
        "work their term (article 43, 70 years from "
        "publication) long expired; declared limit, here rather "
        "than hidden: no verse-by-verse proof is claimed that "
        "every copied folk verse was anonymous, and the "
        "enumeration of quotations is by directed sweeps plus "
        "sampling, not a line-by-line reading -- any unnoticed "
        "short quotation was in any case printed in 1871; no "
        "modern edition, translation, notes or apparatus; the "
        "source transcription credits and license in the exact "
        "bytes are the source's own, and the source catalog "
        "states this copy is public domain in the USA. The "
        "operator checks the edition in hand before signing.",
        30461, "cc297e687a3d0053ee87e19b06f39b5c86e9cd1851eb747c300224b329466e5b", 134508),
    _epub_source(
        "Os Sonetos Completos",
        "Os Sonetos Completos",
        "Antero de Quental",
        1886, "pt",
        "Original Portuguese text, the Porto edition of 1886 "
        "proved on its own title page ('OS SONETOS COMPLETOS "
        "/ DE / Anthero de Quental / publicados por / J. P. "
        "Oliveira Martins', Porto, 1886), in the poet's "
        "lifetime; the title page states no edition number, "
        "so 1886 is this edition's year, not a first edition "
        "and none claimed from outside the copy; poetry, not "
        "a novel -- Oliveira Martins' signed preface, five "
        "longer opening poems (Os Captivos, Os Vencidos, "
        "Entre Sombras, Hymno da Manhã, A Fada Negra), then "
        "the sonnets in five dated series, 1860-1862 to "
        "1880-1884, closing with 'Na mão de Deus' and the "
        "printed first-line index, 109 entries, each matched "
        "to the body; 'completos' is the 1886 title's own "
        "word, not a claim that sonnets written after this "
        "edition are here; other hands: that preface "
        "(Oliveira Martins, died 1894), two ancient epigraphs "
        "-- the Latin 'Dixit insipiens in corde suo: non est "
        "Deus' and 'Morrer é ser iniciado', credited in the "
        "copy only to the Greek Anthology, no translator "
        "named -- and dedications that are names only; the "
        "preface quotes the poet's own verses and one unnamed "
        "friend's short question; declared limit: that "
        "enumeration is by directed sweeps (guillemets, "
        "epigraphs, dedications, likely author names) plus "
        "sampling, not a line-by-line reading; period "
        "spelling as transcribed ('céo', 'lucta', "
        "'philosophia'), no cleanup claimed, and "
        "transcription slips observed and kept exactly -- the "
        "last sonnet closes 'Dorme na não de Deus' for 'mão', "
        "and the printed index differs from the body here and "
        "there ('Ardentes filhas do prazer' against "
        "'Ausentes', 'para dar nasceste' against 'dor'); "
        "plain-text marks kept in the exact bytes ('C.^a', "
        "'Ex.^{ma}', '[pag. 121]' in the index); no "
        "illustrations and no modern editorial apparatus; "
        "only the source-generated cover, not a period cover; "
        "completeness by title page, dated series, closing "
        "sonnet and printed index matched entry by entry, not "
        "page by page against a facsimile; source eBook "
        "#20142",
        "Public domain, piece by piece (source eBook #20142): "
        "the poet died in 1891, so under Brazilian Law "
        "9.610/1998, article 41 (life plus 70 years), the "
        "poems and sonnets have been public domain since "
        "1962; the signed preface is by J. P. Oliveira "
        "Martins (died 1894), public domain since 1965 under "
        "the same article, and it quotes the poet's own "
        "verses and one unnamed friend's short question, "
        "printed in 1886; the two epigraphs are ancient -- a "
        "Latin psalm line and 'Morrer é ser iniciado', "
        "credited in the copy only to the Greek Anthology "
        "with no translator named, as printed in 1886; "
        "dedications are names only; declared limit, here "
        "rather than hidden: the enumeration of quotations is "
        "by directed sweeps plus sampling, not a line-by-line "
        "reading -- any unnoticed short quotation was in any "
        "case printed in 1886; no modern edition, "
        "translation, notes or apparatus; the source "
        "transcription credits and license in the exact bytes "
        "are the source's own, and the source catalog states "
        "this copy is public domain in the USA. The operator "
        "checks the edition in hand before signing.",
        20142, "61d1e5d32760f5369587d4a0e341c4e56947248f8aed1999f89cd117d1bf622f", 136028),
    _epub_source(
        "Uma Família Inglesa",
        "Uma Família Inglesa",
        "Júlio Dinis",
        1875, "pt",
        "Original Portuguese text, the third edition, Porto, "
        "1875, proved on its own title page ('UMA FAMILIA "
        "INGLEZA / SCENAS DA VIDA DO PORTO / POR / JULIO "
        "DINIZ / Terceira Edição'), four years after the "
        "author's death, so not a printing he revised and "
        "never a first-edition claim; the card's title uses "
        "today's spelling, the copy's own is INGLEZA; no "
        "preface, introduction, illustrator or modern "
        "editorial apparatus -- the title page goes straight "
        "to chapter I, and the only note is the author's own "
        "('[1] Paul Feval.'); the English songs and the "
        "Breton legend quoted inside the novel appear in the "
        "author's own Portuguese versions, their named "
        "authors long in the public domain (Mackay died 1889, "
        "Morris 1864, Féval 1887), no music or score in the "
        "copy, and a few short unattributed fragments of the "
        "period remain unattributed; declared limit: that "
        "enumeration is by verse blocks, quotation marks and "
        "likely names, not a line-by-line reading, and three "
        "fragments have no identified author -- period "
        "inference, not name-by-name dating; period spelling "
        "as transcribed, no cleanup claimed, transcription "
        "slips observed and kept exactly; the body numbers "
        "'Revista da noite' VI a second time where the "
        "printed index says VII, kept as found and never "
        "renumbered; only the source-generated cover, not a "
        "period cover; completeness by title page, the 39 "
        "titled chapters against the printed index and the "
        "printed ending, not page by page against a "
        "facsimile; source eBook #16443",
        "Public domain, piece by piece (source eBook #16443): "
        "the author died in 1871, so under Brazilian Law "
        "9.610/1998, article 41 (life plus 70 years), the "
        "novel has been public domain since 1942; this third "
        "edition of 1875 carries no preface, introduction, "
        "editor's note or illustrator -- nothing editorial to "
        "date beyond the 1875 printing itself, and the only "
        "note is the author's own; the songs and legend he "
        "translates inside the novel are by Mackay (died "
        "1889), Morris (died 1864) and Féval (died 1887), all "
        "public domain under the same article, in the "
        "author's own Portuguese versions, with no music or "
        "score in the copy; declared limit, here rather than "
        "hidden: a few short quoted fragments of the period "
        "have no identified author, and the enumeration is by "
        "verse blocks and quotation sweeps, not a "
        "line-by-line reading -- everything in any case "
        "printed in 1875; no modern edition, translation, "
        "notes or apparatus; the source transcription credits "
        "and license in the exact bytes are the source's own, "
        "and the source catalog states this copy is public "
        "domain in the USA. The operator checks the edition "
        "in hand before signing.",
        16443, "ad809ea02aaf903effd26e665da927328168c326af68c2aa461b4e0e8e53408d", 421388),
    _epub_source(
        "Os Fidalgos da Casa Mourisca",
        "Os Fidalgos da Casa Mourisca",
        "Júlio Dinis",
        1871, "pt",
        "Original Portuguese text, both volumes of the Porto "
        "printing of 1871, proved on their own title pages "
        "('OS FIDALGOS / DA / CASA MOURISCA / CHRONICA DA "
        "ALDEIA / POR / JULIO DINIZ / VOLUME I', volume II "
        "opening at chapter XIX); the title pages state no "
        "edition number, so no first-edition claim is made, "
        "and 1871 is the year of the author's death -- the "
        "copy states no month, so neither 'in his lifetime' "
        "nor 'posthumous' is claimed from it; no preface, "
        "introduction, notes, illustrator or modern editorial "
        "apparatus, and no printed index in this copy; the "
        "only quoted matter found is two French verses of "
        "Victor Hugo (died 1885) and one phrase the dialogue "
        "itself credits to Almeida Garrett (died 1854), the "
        "indented blocks otherwise the characters' own "
        "fictional letters, no music or score; declared "
        "limit: that enumeration is by indented blocks, "
        "quotation marks and likely names, not a line-by-line "
        "reading; period spelling as transcribed, no cleanup "
        "claimed, transcription slips observed and kept "
        "exactly ('pupular' in the last sentence); the body "
        "numbers XV a second time and skips the label XXV, "
        "the two lapses cancelling to the 37 chapters plus "
        "conclusion an outside contents list also counts, "
        "kept as found and never renumbered, whether the "
        "lapse is the 1871 printing's or the transcription's "
        "not proved; only the source-generated cover, not a "
        "period cover; completeness by both title pages, the "
        "37 numbered chapters, the conclusion and the printed "
        "ending, not page by page against a facsimile; source "
        "eBook #16428",
        "Public domain, piece by piece (source eBook #16428): "
        "the author died in 1871, so under Brazilian Law "
        "9.610/1998, article 41 (life plus 70 years), the "
        "novel has been public domain since 1942; this Porto "
        "printing of 1871, both volumes, carries no preface, "
        "introduction, editor's note, notes or illustrator -- "
        "nothing editorial to date beyond the 1871 printing "
        "itself; the quoted verses are Victor Hugo's (died "
        "1885) and the one credited phrase Almeida Garrett's "
        "(died 1854), both public domain under the same "
        "article; declared limit, here rather than hidden: "
        "the enumeration is by indented blocks and quotation "
        "sweeps, not a line-by-line reading -- everything in "
        "any case printed in 1871; no modern edition, "
        "translation, notes or apparatus; the source "
        "transcription credits and license in the exact bytes "
        "are the source's own, and the source catalog states "
        "this copy is public domain in the USA. The operator "
        "checks the edition in hand before signing.",
        16428, "17834c8038a90539725e9d01989f922be264a6155d37e3285e7286329ae88e46", 459362),
    _epub_source(
        "Minha Formação",
        "Minha Formação",
        "Joaquim Nabuco",
        1900, "pt",
        "Original Portuguese text, the Rio de Janeiro and Paris "
        "printing of 1900, proved on its own title page ('MINHA / "
        "FORMAÇÃO / POR / JOAQUIM NABUCO', dated 1900, with the note of "
        "50 numbered copies on Holland paper) and its typographic "
        "period cover; the title page states no edition number, so no "
        "first-edition claim is made; the preface (signed and dated 8 "
        "April 1900), dedication and four footnotes are the author's "
        "own, no other preface, introduction, illustrator or modern "
        "editorial apparatus, and the bookseller's catalogue of 1900 "
        "rides along in the exact bytes; the quoted matter is mostly "
        "the author's own diary, journalism and letters, the identified "
        "third parties all dead by 1923 (the long passages Bagehot's, "
        "Renan's, André Rebouças's and the author's father's, all dead "
        "by 1898), one anonymous English review article of 1890 in the "
        "author's translation, one Tacitus passage in the "
        "nineteenth-century translation the copy itself credits, "
        "no music or "
        "score; declared limits: that enumeration is by quotation "
        "marks, indented blocks and notes, not a line-by-line reading, "
        "short reported speech of unnamed contemporaries comes in the "
        "author's own 1900 wording and cannot be dated person by "
        "person, and the Tacitus translator's dates were not "
        "reverified; period spelling as transcribed, no cleanup "
        "claimed, transcription slips observed and kept exactly ('un "
        "mestre'; the cover's 'BRAZILEIRA' against the title page's "
        "'BRASILEIRA'; chapter headings differing slightly from the "
        "printed index, kept as found); completeness by the title page, "
        "the copy's own printed index, the 26 numbered chapters and the "
        "printed ending, not page by page against a facsimile; source "
        "eBook #76030",
        "Public domain, piece by piece (source eBook #76030): the "
        "author died in 1910, so under Brazilian Law 9.610/1998, "
        "article 41 (life plus 70 years), the memoir, its preface and "
        "its notes have been public domain since 1981; this Rio de "
        "Janeiro and Paris printing of 1900 carries no preface or notes "
        "by anyone else and no illustrator, and its typographic cover, "
        "bookseller's catalogue and colophon are anonymous editorial "
        "matter of 1900, public domain under article 43; the identified "
        "people quoted in it all died by 1923, the long quoted passages "
        "by 1898, and the one anonymous review article quoted is of "
        "1890, article 43 again; declared limits, here rather than "
        "hidden: the enumeration is by quotation sweeps, not a "
        "line-by-line reading, short reported speech of unnamed "
        "contemporaries "
        "is in the author's own 1900 wording, and the credited Tacitus "
        "translator's dates were not reverified; no modern edition, "
        "translation, notes or apparatus; the source transcription "
        "credits and license in the exact bytes are the source's own, "
        "and the source catalog states this copy is public domain in "
        "the USA. The operator checks the edition in hand before "
        "signing.",
        76030, "c95491633249a5cdf4632dcfe5de0441906de7204b4aaf8f07238825c2cfb1c4", 330927),
    _epub_source(
        "Don Quijote de la Mancha",
        "Don Quijote de la Mancha", "Miguel de Cervantes",
        1605, "es",
        "Original Spanish text (both parts; source title "
        "'Don Quijote'), source eBook #2000",
        _source_license(1616), 2000, "0609e0b6ca462bfcf7d0c3798f67e542664198c10b403ed3764fb0ba8213c8b9", 983401),
    _epub_source(
        "Hamlet", "Hamlet", "William Shakespeare", 1603,
        "en", "Original English text, source eBook #1524",
        _source_license(1616), 1524, "d792610dc371e61f6b4514565a958bc96d417a0ca3dd896dd87b01e2fbe58d99", 214077),
    _epub_source(
        "Pride and Prejudice", "Pride and Prejudice",
        "Jane Austen", 1813, "en",
        "Original English text, source eBook #1342",
        _source_license(1817), 1342, "cb0d439ee71c4a14f18249759ad5bf1f753b201a298ccb0b10b53536bf5818b6", 609131),
    _epub_source(
        "Frankenstein; or, The Modern Prometheus",
        "Frankenstein; or, The Modern Prometheus",
        "Mary Shelley", 1818, "en",
        "Original English text, source eBook #84",
        _source_license(1851), 84, "4af39abf2fce568360b493c01d3d1a1be8cdf01ab2d819cac58c32b9320af4d6", 294205),
    _epub_source(
        "Les Misérables", "Les Misérables Tome I: Fantine",
        "Victor Hugo", 1862, "fr",
        "Original French text, Tome I of five, source "
        "eBook #17489",
        _source_license(1885), 17489, "72d637f17434491184c483d8f426d787a2eea82f4697946a6bacc964443e3666", 362791),
    _epub_source(
        "Les Misérables", "Les Misérables Tome II: Cosette",
        "Victor Hugo", 1862, "fr",
        "Original French text, Tome II of five, source "
        "eBook #17493",
        _source_license(1885), 17493, "937b99bc39be3b4da6af37046eca7877293e3486488b996e933c9dfeb664af86", 329549),
    _epub_source(
        "Les Misérables", "Les Misérables Tome III: Marius",
        "Victor Hugo", 1862, "fr",
        "Original French text, Tome III of five, source "
        "eBook #17494",
        _source_license(1885), 17494, "fe1e74a7e559c2341de80b947d1e02076276ee31c058c26ce92a4ea4dafb8a92", 295816),
    _epub_source(
        "Les Misérables",
        "Les Misérables Tome IV: L'idylle rue Plumet et "
        "l'épopée rue Saint-Denis",
        "Victor Hugo", 1862, "fr",
        "Original French text, Tome IV of five, source "
        "eBook #17518",
        _source_license(1885), 17518, "e60bda3a603a4a5973614374ff47721cc89b0a901a930ae1c062262ffb1d8945", 397343),
    _epub_source(
        "Les Misérables",
        "Les Misérables Tome V: Jean Valjean",
        "Victor Hugo", 1862, "fr",
        "Original French text, Tome V of five, source "
        "eBook #17519",
        _source_license(1885), 17519, "a1ad1d652d88a1da3d59354c592cb17095b86b00e9e25f94635baa8158af13a8", 349750),
    _epub_source(
        "Crime and Punishment", "Crime and Punishment",
        "Fyodor Dostoevsky", 1866, "en",
        "English translation by Constance Garnett (1914), "
        "itself in the public domain; not the Russian "
        "original, source eBook #2554",
        "Public domain: the author died in 1881 and this "
        "named English translation is itself in the public "
        "domain; the source catalog states this copy is "
        "public domain in the USA. A modern translation "
        "would not be: the operator checks the edition in "
        "hand before signing.", 2554, "1cde50fdc6b23cb0733380078d2a0f9fd01d62126284dcdd90fdc21d2bf5c1b0", 627089),
    _epub_source(
        "War and Peace", "War and Peace", "Leo Tolstoy",
        1869, "en",
        "English translation by Louise and Aylmer Maude "
        "(1922-1923), itself in the public domain; not "
        "the Russian original, source eBook #2600",
        "Public domain: the author died in 1910 and this "
        "named English translation is itself in the public "
        "domain; the source catalog states this copy is "
        "public domain in the USA. A modern translation "
        "would not be: the operator checks the edition in "
        "hand before signing.", 2600, "5d361cf994b5846958aed0f0ee3edcaa732dfc26670a483545b8129aceadc19e", 1802784),
    _epub_source(
        "Adventures of Huckleberry Finn",
        "Adventures of Huckleberry Finn", "Mark Twain",
        1884, "en",
        "Original English text, source eBook #76",
        _source_license(1910), 76, "86dfe26d0b6e3adff51ead29456157e7b4a552d0129314fd1195c03b499008ef", 347233),
)

FETCH_LIST_FORMAT = "cypherlibrary-fetch-list/1"


def classics_fetch_list(
        sources: tuple[ClassicSource, ...] = CLASSIC_SOURCES
        ) -> dict:
    """The curated sources as a fetch-list document.

    The operator reviews it, fetches every classic onto the
    shelf with ``fetch-list classics-fetch-list.json --apply``
    (the shipped file is this document), checks the editions
    in hand, and signs them with ``commons classics
    --publish``. Fetching dials the stated addresses only on
    ``--apply``; planning dials and signs nothing."""
    return {
        "format": FETCH_LIST_FORMAT,
        "works": [source.to_fetch_entry() for source in sources],
    }


def validate_classic_sources(
        entries: tuple[ClassicEntry, ...] = CLASSICS,
        sources: tuple[ClassicSource, ...] = CLASSIC_SOURCES
        ) -> list[str]:
    """Check the sources keep the curation's word.

    Every classic has exactly one source copy per volume, in
    list order; every address is HTTPS with no credentials,
    fragment, or query; title, author, edition, license, and
    provenance are stated; the copy's language is the
    original unless the edition names a public-domain
    translation; and no two sources share an address or a
    record title. Empty means the list is shelf-ready."""
    problems: list[str] = []
    by_classic: dict[str, list[ClassicSource]] = {}
    for source in sources:
        by_classic.setdefault(source.classic_title,
                              []).append(source)
    expected_titles = [entry.title for entry in entries]
    seen_order: list[str] = []
    for source in sources:
        if not seen_order or seen_order[-1] != source.classic_title:
            seen_order.append(source.classic_title)
    if seen_order != expected_titles:
        problems.append(
            "sources are not grouped in classics-list order "
            f"covering every classic: {seen_order}")
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    for entry in entries:
        copies = by_classic.get(entry.title, [])
        if len(copies) != entry.volumes:
            problems.append(
                f"{entry.title!r}: {len(copies)} source "
                f"copies for {entry.volumes} volume(s)")
        for source in copies:
            label = f"{source.title!r} ({entry.title!r})"
            for field in ("title", "author", "edition",
                          "license", "provenance", "url",
                          "format"):
                if not getattr(source, field).strip():
                    problems.append(f"{label}: {field} is empty")
            if source.author != entry.author:
                problems.append(
                    f"{label}: author {source.author!r} is "
                    f"not the listed {entry.author!r}")
            if source.year != entry.first_published_year:
                problems.append(
                    f"{label}: year {source.year} is not the "
                    "first-publication year "
                    f"{entry.first_published_year}")
            if source.language != entry.language and                     "translation" not in source.edition.lower():
                problems.append(
                    f"{label}: language {source.language!r} "
                    "is not the original "
                    f"{entry.language!r} and the edition "
                    "does not name a translation")
            if len(source.sha256) != 64 or any(
                    ch not in "0123456789abcdef"
                    for ch in source.sha256):
                problems.append(
                    f"{label}: sha256 pin is not 64 hex "
                    "characters of a checked copy")
            if source.size <= 0:
                problems.append(
                    f"{label}: size pin is not positive")
            if "public domain" not in source.license.lower():
                problems.append(
                    f"{label}: license does not state the "
                    "public-domain basis")
            if not source.url.startswith("https://") or                     any(mark in source.url
                        for mark in ("@", "#", "?", " ")):
                problems.append(
                    f"{label}: address is not a plain HTTPS "
                    f"address: {source.url!r}")
            if source.format not in ("epub", "pdf", "txt",
                                     "md"):
                problems.append(
                    f"{label}: unsupported format "
                    f"{source.format!r}")
            if source.url in seen_urls:
                problems.append(
                    f"{label}: duplicate source address")
            seen_urls.add(source.url)
            folded = _fold(source.title)
            if folded in seen_titles:
                problems.append(
                    f"{label}: duplicate record title")
            seen_titles.add(folded)
    return problems


def classics_as_dicts(
        entries: tuple[ClassicEntry, ...] = CLASSICS) -> list[dict]:
    """The curated list as plain dictionaries, in shelf order."""
    return [entry.to_dict() for entry in entries]


def validate_classics(entries=CLASSICS) -> list[str]:
    """Check the invariants the curation promises.

    Returns a list of problems; empty means the list keeps its
    word. The checks are the ones a skeptical volunteer would
    make: no duplicates, every author long enough dead for a
    life-plus-70 term to have expired, a stated rights basis
    that names the death year and warns about translations and
    editions, sane years, a known original language, and no
    download addresses smuggled into any field — this list
    points at works, never at copies.
    """
    problems: list[str] = []
    seen: set[tuple[str, str]] = set()
    for entry in entries:
        label = f"{entry.title!r} by {entry.author!r}"
        for field in ("title", "author", "language",
                      "rights_basis", "curation_note"):
            value = getattr(entry, field)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"{label}: {field} is empty")
                continue
            lowered = value.lower()
            if "http://" in lowered or "https://" in lowered \
                    or "www." in lowered:
                problems.append(
                    f"{label}: {field} carries a download address; "
                    "the list names works, not copies")
        key = (entry.title.casefold().strip(),
               entry.author.casefold().strip())
        if key in seen:
            problems.append(f"{label}: duplicate title and author")
        seen.add(key)
        death = entry.author_death_year
        published = entry.first_published_year
        if not isinstance(death, int) or isinstance(death, bool):
            problems.append(f"{label}: author death year is not "
                            "a year")
            continue
        if death > MAX_AUTHOR_DEATH_YEAR:
            problems.append(
                f"{label}: author died in {death}, after "
                f"{MAX_AUTHOR_DEATH_YEAR}; a life-plus-70 term "
                "may not have expired")
        if not isinstance(published, int) \
                or isinstance(published, bool):
            problems.append(f"{label}: first published year is "
                            "not a year")
        elif not 1 <= published <= death + 50:
            problems.append(
                f"{label}: first published in {published} does "
                f"not sit sanely beside a death in {death}")
        if death < 1:
            problems.append(f"{label}: author death year is not "
                            "sane")
        if entry.language not in LANGUAGE_NAMES:
            problems.append(
                f"{label}: unknown original language "
                f"{entry.language!r}")
        if str(death) not in entry.rights_basis:
            problems.append(
                f"{label}: rights basis does not name the "
                "author's death year")
        if "translation" not in entry.rights_basis.lower():
            problems.append(
                f"{label}: rights basis does not warn that a "
                "modern translation or edition may still be "
                "copyrighted")
    if not entries:
        problems.append("the classics list is empty")
    return problems


def _fold(text: str) -> str:
    """Lowercase, strip accents, and collapse every run of
    non-alphanumeric characters to one space, so a catalog record
    stating 'OS SERTÕES' or 'Os Sertoes' matches the list entry
    'Os Sertões'. Catalog fields are untrusted claims; folding
    only decides whether two stated names are the same name."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in decomposed
                     if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", folded).strip()


def _title_forms(title: str) -> set[str]:
    """The folded forms a record may state for one classic: the
    full title, and the part before a ';' subtitle separator, so
    a record titled 'Frankenstein' matches the list entry
    'Frankenstein; or, The Modern Prometheus'."""
    forms = {_fold(title)}
    head, separator, _tail = title.partition(";")
    if separator:
        forms.add(_fold(head))
    return {form for form in forms if form}


_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5,
          "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
_VOLUME_WORDS = {"tome", "volume", "vol", "part", "parte",
                 "livro", "book"}


def _volume_number(stated_title: str,
                   entry: ClassicEntry) -> int | None:
    """The volume a record title states for a multi-volume
    classic ('Les Misérables Tome III: Marius' is volume 3),
    or None when it states none. Only a volume word plus a
    number within the classic's volume count counts, directly
    after the classic's title — a sequel or a commentary that
    merely starts with the title does not match, and a
    single-volume classic never gains volumes this way."""
    if entry.volumes <= 1:
        return None
    folded = _fold(stated_title)
    for form in _title_forms(entry.title):
        if not folded.startswith(form + " "):
            continue
        rest = folded[len(form) + 1:].split(" ")
        if len(rest) < 2 or rest[0] not in _VOLUME_WORDS:
            continue
        number = _ROMAN.get(rest[1])
        if number is None and rest[1].isascii() \
                and rest[1].isdigit() and len(rest[1]) <= 9:
            number = int(rest[1])
        if number is not None and 1 <= number <= entry.volumes:
            return number
    return None


def _authors_match(stated: str, listed: str) -> bool:
    """True when a record's stated author names the listed
    author: equal after folding, or one is the other with extra
    leading names ('Joaquim Maria Machado de Assis' for 'Machado
    de Assis'). An empty stated author matches nobody — a record
    that does not say who wrote the work cannot claim a place on
    the curated shelf by title alone."""
    stated_folded = _fold(stated)
    listed_folded = _fold(listed)
    if not stated_folded or not listed_folded:
        return False
    return (stated_folded == listed_folded
            or stated_folded.endswith(" " + listed_folded)
            or listed_folded.endswith(" " + stated_folded))


def check_classics(records, held_work_ids,
                   entries: tuple[ClassicEntry, ...] = CLASSICS
                   ) -> dict:
    """Compare the curated list against one shelf's catalog.

    ``records`` is an iterable of catalog records (objects with
    ``work_id``, ``title``, ``author``, and ``language``
    attributes); ``held_work_ids`` is the set of work IDs whose
    bytes this shelf actually holds. Each classic is reported
    as ``held`` (a matching record whose bytes are here),
    ``catalog-only`` (a matching record, bytes not here — sync
    or supply a copy), or ``missing`` (no matching record).

    Matching is by stated title and author, accent- and
    case-insensitively. That is an honest, bounded claim: it
    proves the shelf's catalog *says* it has the classic, not
    that the bytes are the classic, and a translation cataloged
    under a different title will not match — the matched
    records' stated titles and languages are reported so the
    operator can see exactly what matched and judge it.
    """
    held = set(held_work_ids)
    records = list(records)
    by_title: dict[str, list] = {}
    by_first_word: dict[str, list] = {}
    for record in records:
        folded = _fold(record.title)
        by_title.setdefault(folded, []).append(record)
        if folded:
            by_first_word.setdefault(
                folded.split(" ", 1)[0], []).append(record)
    checked = []
    counts = {"held": 0, "catalog-only": 0, "missing": 0}
    for entry in entries:
        matched = []
        seen_work_ids = set()
        candidates = []
        for form in _title_forms(entry.title):
            candidates.extend(by_title.get(form, []))
        if entry.volumes > 1:
            # Volume titles ('... Tome III: Marius') share the
            # classic title's first word; only they are scanned
            # beyond the exact-title index.
            first = _fold(entry.title).split(" ", 1)[0]
            candidates.extend(by_first_word.get(first, []))
        for record in candidates:
            if record.work_id in seen_work_ids:
                continue
            volume = _volume_number(record.title, entry)
            if _fold(record.title) not in _title_forms(entry.title) \
                    and volume is None:
                continue
            if not _authors_match(record.author, entry.author):
                continue
            seen_work_ids.add(record.work_id)
            matched.append({
                "work_id": record.work_id,
                "title": record.title,
                "author": record.author,
                "language": record.language,
                "held": record.work_id in held,
                "volume": volume,
            })
        matched.sort(key=lambda item: item["work_id"])
        if any(item["held"] for item in matched):
            status = "held"
        elif matched:
            status = "catalog-only"
        else:
            status = "missing"
        counts[status] += 1
        checked.append({
            "title": entry.title,
            "author": entry.author,
            "language": entry.language,
            "status": status,
            "matched": matched,
        })
    return {
        "classics": checked,
        "held": counts["held"],
        "catalog_only": counts["catalog-only"],
        "missing": counts["missing"],
        "total": len(entries),
        "note": "Matched by stated title and author, accents "
                "and case aside. A match proves the catalog "
                "says the classic is here, not that the bytes "
                "are the classic; a translation cataloged "
                "under another title does not match; a "
                "multi-volume classic also matches its stated "
                "volume titles. Supply "
                "missing copies with add, add-many, or a "
                "reviewed fetch-list, checking the edition "
                "in hand.",
    }


CLASSICS_COLLECTION_NAME = "CypherLibrary Classics"


def classics_collection_description(included: int,
                                    total: int = len(CLASSICS)) -> str:
    """The signed description: honest about partial coverage and
    about what public domain does not settle."""
    partial = (
        " This collection is partial until all of them are held."
        if included < total else "")
    return (
        "Curated public-domain classics held on this shelf: "
        f"{included} of {total} from the CypherLibrary classics "
        "list. The originals are in the public domain, but the "
        "edition or translation in hand must be checked — a "
        "modern translation or edition may still be copyrighted; "
        "each work's record states its license and provenance."
        + partial)


def _language_matches(stated: str, original: str) -> bool:
    """True when a record's stated language is the classic's
    original language, allowing a regional tag ('pt-BR' states
    Portuguese). An unstated language matches nothing."""
    stated = (stated or "").strip().lower()
    return bool(stated) and stated.split("-")[0] == original


def publish_classics(node, identity) -> dict:
    """Sign the classics this shelf holds as one collection.

    Only held matches are included, one edition per classic
    per volume, in classics-list and volume order: a held
    edition stating the original
    language is preferred, otherwise the smallest work ID wins
    deterministically; other held editions are reported as
    skipped, never silently dropped. Catalog-only and missing
    classics are counted and left out — a collection must not
    claim a shelf holds what it does not.

    Idempotent, like ``seed_starter``: an own current collection
    with this name listing exactly these works under exactly
    this description signs nothing ("already-current"); a
    different list signs the next version of the same series;
    no such collection publishes a new one. Included works are
    pinned and un-declined, because publishing is the operator
    saying this shelf keeps them.

    Refuses (ValueError, before signing or pinning anything)
    when no classic is held, when the operator's key is blocked,
    revoked, or rotated away on this shelf, or when their own
    classics collection is forked, duplicated across series, or
    renamed — publishing must not silently start a second series
    with the same name and call it the classics.
    """
    own_key = identity.public_key_hex
    # Preflight, before any signing or pinning: a refusal must
    # leave the shelf exactly as it was.
    if node.trust_list.is_blocked(own_key):
        raise ValueError(
            "your curator key is on this shelf's blocklist; "
            "unblock it ('trust unblock') or publish with "
            "another key — nothing was signed or pinned")
    statement = node.key_statement_for(own_key)
    if statement is not None:
        successor = (
            f" Publish with the successor key "
            f"{statement.successor} "
            f"({statement.successor_pseudonym}) instead."
            if statement.successor else "")
        raise ValueError(
            f"your curator key is "
            f"{'revoked' if statement.kind == 'revoke' else 'rotated away'}"
            f" on this shelf; refusing to sign the classics "
            f"collection with it.{successor} Nothing was signed "
            "or pinned")
    own_named = [
        collection for collection in node.collections.values()
        if collection.curator == own_key
        and collection.name == CLASSICS_COLLECTION_NAME
    ]
    own_series = {c.series for c in own_named if c.series}
    legacy = [c for c in own_named if not c.series]
    if len(own_series) > 1 or len(legacy) > 1 or (own_series and legacy):
        raise ValueError(
            "this shelf holds more than one classics collection "
            f"under your key ({len(own_series)} series"
            f"{', plus a legacy one' if legacy else ''}); "
            "publishing cannot tell which one is the classics "
            "collection — resolve that first; nothing was "
            "signed or pinned")
    existing = [
        collection
        for collection in node.current_collections()
        if collection.curator == own_key
        and collection.name == CLASSICS_COLLECTION_NAME
    ]
    if own_named and not existing:
        # Named classics history exists but nothing current
        # carries the name: the series is forked at its newest
        # version, or was renamed. A fresh series would
        # duplicate the name and hide the fork/rename.
        raise ValueError(
            "your classics collection on this shelf is forked "
            "at its newest version or was renamed, so no "
            "current version carries its name; resolve that "
            "first (a fork needs a new series) — publishing "
            "will not silently start a second one; nothing "
            "was signed or pinned")

    records = list(node.records.values())
    held_ids = {record.work_id for record in records
                if node.has_work(record.work_id)}
    check = check_classics(records, held_ids)
    included = []
    skipped = []
    chosen_ids: set[str] = set()
    classics_included = 0
    for item in check["classics"]:
        held_matches = [match for match in item["matched"]
                        if match["held"]]
        if not held_matches:
            continue
        # One edition per volume: a multi-volume classic
        # shelves every held volume, in volume order, while
        # duplicate editions of one volume are skipped and
        # reported. A classic stated without a volume is
        # volume group 0.
        groups: dict[int, list] = {}
        for match in held_matches:
            groups.setdefault(match.get("volume") or 0,
                              []).append(match)
        chosen_any = False
        for volume in sorted(groups):
            group = groups[volume]
            preferred = [
                match for match in group
                if _language_matches(match["language"],
                                     item["language"])]
            pool = preferred or group
            chosen = min(pool,
                         key=lambda match: match["work_id"])
            for match in group:
                if match is not chosen:
                    skipped.append({
                        "title": item["title"],
                        "author": item["author"],
                        "work_id": match["work_id"],
                        "stated_title": match["title"],
                        "stated_language": match["language"],
                    })
            if chosen["work_id"] in chosen_ids:
                # One work cannot stand for two classics; the
                # duplicate match is reported, not listed twice.
                skipped.append({
                    "title": item["title"],
                    "author": item["author"],
                    "work_id": chosen["work_id"],
                    "stated_title": chosen["title"],
                    "stated_language": chosen["language"],
                })
                continue
            chosen_ids.add(chosen["work_id"])
            chosen_any = True
            included.append({
                "title": item["title"],
                "author": item["author"],
                "language": item["language"],
                "work_id": chosen["work_id"],
                "stated_title": chosen["title"],
                "stated_language": chosen["language"],
                "volume": volume or None,
            })
        if chosen_any:
            classics_included += 1
    if not included:
        raise ValueError(
            "no curated classic is held on this shelf yet "
            f"({check['catalog_only']} catalog-only, "
            f"{check['missing']} missing, of {check['total']}); "
            "supply copies first with add, add-many, or a "
            "reviewed fetch-list, checking the edition in "
            "hand — nothing was signed or pinned")

    work_ids = [item["work_id"] for item in included]
    description = classics_collection_description(
        classics_included, check["total"])
    if existing and existing[0].series \
            and existing[0].work_ids == work_ids \
            and existing[0].description == description:
        collection = existing[0]
        action = "already-current"
    elif existing:
        # A legacy (unversioned) classics collection updates
        # into a series even when its list already matches, so
        # the report always carries a follow ID to hand on.
        collection = node.update_collection(
            identity,
            existing[0].collection_id,
            work_ids=work_ids,
            description=description,
        )
        action = "updated"
    else:
        collection = node.publish_collection(
            identity,
            CLASSICS_COLLECTION_NAME,
            work_ids,
            description=description,
        )
        action = "created"

    # Publishing is the operator saying this shelf keeps these
    # works: pin them and clear any earlier decline, even on an
    # already-current re-run that signed nothing.
    changed = False
    for work_id in work_ids:
        if work_id not in node.pinned:
            node.pinned.add(work_id)
            changed = True
        if work_id in node.declined:
            node.declined.discard(work_id)
            changed = True
    if changed:
        node._save()

    return {
        "collection_action": action,
        "name": collection.name,
        "description": description,
        "collection_id": collection.collection_id,
        "follow_id": collection.follow_id,
        "version": collection.version,
        "included": included,
        "included_count": len(included),
        "classics_included": classics_included,
        "held": check["held"],
        "catalog_only": check["catalog_only"],
        "missing": check["missing"],
        "total": check["total"],
        "skipped_editions": skipped,
        "note": "Matched by stated title and author, accents "
                "and case aside, and only held works are "
                "listed. Publishing asserts the operator "
                "checked the edition or translation in hand; "
                "the signature proves the curator's claim, "
                "not that the bytes are the classic. Each "
                "record states its license and provenance.",
    }
