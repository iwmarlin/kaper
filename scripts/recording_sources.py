#!/usr/bin/env python3
"""Canonical normalization rules for recording and discographic sources.

The citation identifies the recording, issue and access copy.  Interpretation
of conflicting dates, identities, incomplete labels or later reissues belongs
in a typed research note.  Access dates are structured fields and are not
repeated in the citation.  An online transfer without an identified historical
carrier is an ``online_audio_source``, not a discographic source.  A specific
disc identification reported by an uploader may be retained, but must not
silently acquire a confirmed date or label attribution.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from filmographic_sources import strip_redundant_access_statement


# Individually examined publisher evidence, not a general ban on using labels
# to document publishing. Roehr is printed on its label; Coda is expressly
# named by Phonobase. An empty tuple means that this source supports no
# organization-linked publisher credit, not that the work has no publisher.
REVIEWED_RECORDING_PUBLISHER_CREDITS = {
    "SRC0008": (),
    "SRC0115": (),  # Echo is preserved literally; Salabert is the record imprint.
    "SRC0695": ("CON-S007-PUB-ORG118",),
    "SRC0705": ("CON-S112-PUB-ORG030",),
    "SRC0710": (),
    "SRC0712": (),
    "SRC0716": (),
    "SRC0717": (),
    "SRC0718": (),
    "SRC0753": (),
    "SRC0754": (),
}

REVIEWED_PRINTED_NUMBERS = {
    "SRC0717": "60-1740", "M356": "60-1740",
    "SRC0718": "60-1496", "M357": "60-1496",
    "SRC0731": "60-1853", "M369": "60-1853",
}


def reviewed_publisher_evidence_errors(
    source: dict[str, Any], contributions_by_id: dict[str, dict[str, Any]]
) -> list[str]:
    """Check both directions against the individually reviewed publisher scope."""
    source_id = source.get("id")
    if source_id not in REVIEWED_RECORDING_PUBLISHER_CREDITS:
        return []
    source_links = set(source.get("contributionIds") or [])
    actual = {
        cid for cid, credit in contributions_by_id.items()
        if credit.get("role") == "publisher"
        and (cid in source_links or source_id in (credit.get("sourceIds") or []))
    }
    expected = set(REVIEWED_RECORDING_PUBLISHER_CREDITS[source_id])
    if actual == expected:
        return []
    return [
        f"{source_id}: publisher evidence {sorted(actual)} differs from the "
        f"individually reviewed label/catalogue evidence {sorted(expected)}"
    ]


def reviewed_printed_number_errors(record: dict[str, Any]) -> list[str]:
    """Do not silently promote these printed/supplied numbers to matrices."""
    number = REVIEWED_PRINTED_NUMBERS.get(record.get("id"))
    if not number:
        return []
    pattern = re.compile(r"\bmatrix\s+" + re.escape(number) + r"\b", re.I)
    return [
        f"{record['id']}.{field}: {number} is not an independently verified matrix"
        for field in ("fullCitation", "description", "publicCaption")
        if pattern.search(str(record.get(field) or ""))
    ]


REVIEWED_RECORDING_CATALOGUES = frozenset({
    "SRC0001", "SRC0743", "SRC0744", "SRC0750", "SRC0760", "SRC0773",
    "SRC0807", "SRC0939",
    "SRC0300", "SRC0583", "SRC0625", "SRC0633", "SRC0741", "SRC0742",
    "SRC0801", "SRC0802", "SRC0805", "SRC0829",
})

# These library entries do not contain the work-level authorship statements
# previously attributed to them. Other independent witnesses remain linked.
CATALOGUE_UNSUPPORTED_AUTHORSHIP = {
    "SRC0300": {"CON-S096-C-P009", "CON-S096-C-P077", "CON-S096-L-P049"},
    "SRC0805": {"CON-S114-C-P009", "CON-S114-C-P077"},
}


def recording_catalogue_evidence_errors(
    source: dict[str, Any], contributions_by_id: dict[str, dict[str, Any]]
) -> list[str]:
    """Preserve reviewed catalogue identity, dating and credit boundaries."""
    sid = source.get("id")
    if sid not in REVIEWED_RECORDING_CATALOGUES:
        return []
    errors = []
    if source.get("sourceType") != "sound_recording_catalogue":
        errors.append(f"{sid}: reviewed recording catalogue has an inconsistent sourceType")
    for cid in CATALOGUE_UNSUPPORTED_AUTHORSHIP.get(sid, set()):
        if (cid in (source.get("contributionIds") or [])
                or sid in (contributions_by_id.get(cid, {}).get("sourceIds") or [])):
            errors.append(f"{sid}: catalogue does not support authorship credit {cid}")
    if sid == "SRC0583" and source.get("primaryUrl") != "https://d-nb.info/380669366":
        errors.append("SRC0583: Ninon must use its linked DNB record, not the Oh Madonna side")
    if sid == "SRC0625" and (source.get("date"), source.get("dateRole")) != (
        "1937-06-23", "recording"
    ):
        errors.append("SRC0625: use the explicit recording date; DL 1940 is legal deposit, not issue")
    return errors


def reviewed_digital_authorship_errors(
    source: dict[str, Any], contributions_by_id: dict[str, dict[str, Any]]
) -> list[str]:
    """The Bamboodi fields repeat both roles, not a reliable music/words split."""
    if source.get("id") != "SRC0815":
        return []
    links = set(source.get("contributionIds") or [])
    return [
        f"SRC0815: duplicated digital role fields do not establish {cid}; use SRC0275"
        for cid, credit in contributions_by_id.items()
        if credit.get("role") in {"composer", "lyricist"}
        and (cid in links or "SRC0815" in (credit.get("sourceIds") or []))
    ]


RECORDING_ORGANIZATION_BY_HOST = {
    "archive.org": "ORG067",
    "catalogue.bnf.fr": "ORG062",
    "katalogi.bn.org.pl": "ORG063",
    "www.discogs.com": "ORG094",
    "www.kppg.waw.pl": "ORG098",
    "www.youtube.com": "ORG093",
}


# Individually verified digital releases and remasters.  Their public Source
# date describes the cited modern edition, never the year of the underlying
# work or performance.  Keeping the mapping here makes the distinction survive
# a fresh export instead of relying on a one-off edit to canonical JSON.
AUDITED_DIGITAL_AUDIO_FIELDS: dict[str, dict[str, Any]] = {
    "SRC0301": {
        "sourceType": "online_audio_source",
        "shortCitation": (
            "Joséphine Baker, “J’ai un message pour toi” (Jube Pops digital "
            "remaster, 2014)"
        ),
        "title": (
            "J’ai un message pour toi — Joséphine Baker, Jube Pops digital "
            "remaster"
        ),
        "date": "2014-11-04",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "researchNote": (
            "The date identifies the Jube Pops digital issue released on 4 "
            "November 2014. The supplied metadata does not identify the "
            "original recording session, label, catalogue number or matrix; "
            "this source therefore documents the modern reissue and provides "
            "a listening reference, not evidence for a historical carrier."
        ),
        "researchNoteType": "discographic_note",
    },
    "SRC0749": {
        "sourceType": "online_audio_source",
        "shortCitation": "Allan Jones, “A Message from the Man in the Moon” — MGM outtake, 2006 remaster",
        "title": "A Message from the Man in the Moon — Allan Jones, MGM outtake, 2006 remaster",
        "date": "2021-05-06",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "researchNote": "The WaterTower Music-supplied title explicitly identifies the track as an outtake from A Day at the Races and a “2006 Remaster”; the description names Allan Jones, Georgie Stoll and Maurice DePackh. This supports a recording made for the film but not an appearance of the number in the finished film. The structured date is publication of this YouTube access copy on 6 May 2021. The remaster designation does not by itself establish the anthology’s issue date, and the ℗ 1937 notice is not an exact session date. The automated composer fields repeat Kaper and Gus Kahn and do not distinguish music from lyrics; they are not used to revise the work’s authorship credits, which rest on separate sources.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26"
    },
    "SRC0751": {
        "sourceType": "online_audio_source",
        "shortCitation": (
            "Allan Jones, “Tomorrow Is Another Day” (Blue Mood digital "
            "reissue, 2016)"
        ),
        "title": (
            "Tomorrow Is Another Day — Allan Jones, Blue Mood digital reissue"
        ),
        "date": "2016-07-12",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "researchNote": "The date identifies the Blue Mood digital issue released on 12 July 2016. The release credits Allan Jones with chorus but identifies no original session, label, catalogue number or matrix. It does not independently establish that this access copy reproduces a performance recorded for, or heard in, A Day at the Races. The song’s film association does not identify the provenance or date of this particular performance.",
        "researchNoteType": "discographic_note",
    },
    "SRC0756": {
        "sourceType": "online_audio_source",
        "shortCitation": (
            "Richard Tauber, “Schade, daß Liebe ein Märchen ist” (Membran "
            "Music digital reissue, 2010)"
        ),
        "title": (
            "Schade, daß Liebe ein Märchen ist — Richard Tauber, Membran "
            "Music digital reissue"
        ),
        "date": "2010-04-15",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "creator": "Richard Tauber; Paul Dessau (featured artist)",
        "fullCitation": "Richard Tauber. “Schade, dass Liebe ein Märchen ist”, from Melodie der Liebe. On Richard Tauber, vol. 1. Membran Music Ltd., released 15 April 2010; distributed by Kontor New Media. The digital listing names Paul Dessau as featured artist. Digital audio reference.",
        "researchNote": (
            "The date identifies the Membran Music digital issue released on "
            "15 April 2010. The listing names Paul Dessau as featured artist "
            "but does not specify his role, the historical recording date, "
            "original label, catalogue number or matrix. It does not establish "
            "whether the digital track reproduces the particular Parlophone "
            "recording documented separately in SRC0788."
        ),
        "researchNoteType": "discographic_note",
    },
    "SRC0815": {
        "sourceType": "online_audio_source",
        "shortCitation": (
            "Allan Jones, “The Show Must Go On” (Bamboodi digital reissue, "
            "2018)"
        ),
        "title": (
            "The Show Must Go On — Allan Jones, Bamboodi digital reissue"
        ),
        "accessDate": "2026-10-26",
        "date": "2018-01-29",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "researchNote": "The date identifies the Bamboodi digital issue released on 29 January 2018. The release credits Allan Jones but identifies no original session, label, catalogue number or matrix. It does not independently establish that this access copy reproduces a performance recorded for, or heard in, Everybody Sing. It replaces the former Audiomack access link; that replacement does not establish the identity of the historical recording. The automated credits assign both Author and Composer to each of Edens, Jurmann, Kahn and Kaper; they do not reliably distinguish music from words. The specific composer and lyricist roles follow the independent copyright entry in SRC0275, not these duplicated digital fields.",
        "researchNoteType": "discographic_note",
    },
}


RECORDING_FIELDS: dict[str, dict[str, Any]] = {
    "SRC0300": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "dateDisplay": "[1934]",
        "researchNote": "The BnF publication statement gives [1934], explicitly reconstructed from Répertoire phonographique, 3e supplément annuel 1934. This is a catalogue-supplied issue date, not a session date or a date transcribed from the photographed disc. The older encoded year 1932 remains in UNIMARC field 100; the explicit publication statement in field 210 and its supporting note in field 306 are followed here. The catalogue assigns Kaper the role Direction d’orchestre. The title calls him “compositeur”, but supplies no work-level Kaper–Jurmann composer statement or Poterat lyricist credit. Those authorship credits rest on separate sources. The two matrix numbers are listed together, without an explicit title-by-title assignment.",
        "researchNoteType": "discographic_note",
        "fullCitation": "Henri Garat, vocal; orchestra conducted by Bronisław Kaper. “À Paris, tiguidiguidi” / “Le plus petit baiser,” from the film Une femme au volant. [Paris]: [Nouveau Disque Salabert], [1934]. 1 disc: 78 rpm, 25 cm. Commercial reference Salabert 3382; matrices S.S. 1727 and S.S. 1728. Bibliothèque nationale de France, Catalogue général, notice no. FRBNF38020911, ARK ark:/12148/cb380209111."
    },
    "SRC0583": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "title": "Ninon, lach mir einmal zu — Odeon O-4661, catalogue and matrix evidence",
        "shortCitation": "DNB / GHT, Jan Kiepura, “Ninon”, Odeon O-4661",
        "fullCitation": "Deutsche Nationalbibliothek. “Ninon.” Jan Kiepura, tenor, with orchestra directed by Dr. Weissmann. Odeon O-4661, matrix Be.10221-4; coupled with “Oh Madonna!”. Catalogue record 380669366. Supplementary recording data: Gesellschaft für Historische Tonträger, Odeon matrix discography, Be 10000 series, entry Be 10221, Berlin, 7 February 1933.",
        "creator": "Jan Kiepura",
        "repository": "Deutsche Nationalbibliothek / Deutsches Musikarchiv",
        "publication": "Odeon",
        "primaryUrl": "https://d-nb.info/380669366",
        "researchNote": "The directly consulted DNB record identifies Kiepura, orchestral direction by Dr. Weissmann, Odeon O-4661 and matrix Be.10221-4. Its linked “Oh Madonna!” side is a separate entry with matrix Be.10220-2. The previously cited GHT matrix discography supplies Be 10221 and the Berlin session date 7 February 1933; its full PDF could not be consulted during this review. The structured date describes that reported session, not a DNB issue date. The session has not been independently matched to the -4 take catalogued by DNB, or to the separate YouTube transfer.",
        "researchNoteType": "discographic_note",
        "sourceStatus": "verified_with_attribution_note",
        "additionalLinks": [
            {
                "label": "DNB — coupled “Oh Madonna!” side, with explicit link to “Ninon”",
                "url": "https://d-nb.info/380669358",
                "role": "catalogue_entry"
            },
            {
                "label": "GHT — Odeon matrix discography, Be 10000 series (historical reference)",
                "url": "https://discography.phonomuseum.at/odeon/odmxBe10000.pdf",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0741": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "fullCitation": "Henry König, compiler. “Labelliste von ‘Electrola’ (1930–1934), Labelcode 00193: EG 2000–EG 2990.” musiktiteldb.de. Continuously revised discographic label list, n.d.",
        "dateRole": "publication",
        "dateQualifier": "unknown",
        "researchNote": "The historical span 1930–1934 describes catalogue coverage, not the publication date of the webpage. The list separates general year, recording/session information, release date, matrix and parallel issues where documented, and cites evidence at row level. Those fields are not interchangeable, and an empty release-date cell is not proof of an issue year. A changing total of indexed titles is not included in the bibliographic citation. The heading’s copyright stamp is not treated as an independently verified publication or update date.",
        "researchNoteType": "discographic_note"
    },
    "SRC0742": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "fullCitation": "Henry König, compiler. “Labelliste von ‘Odeon’ (1928–1933), Labelcode 00287: O-11000–O-11999.” musiktiteldb.de. Continuously revised discographic label list, n.d.",
        "dateRole": "publication",
        "dateQualifier": "unknown",
        "researchNote": "The historical span 1928–1933 describes catalogue coverage, not the publication date of the webpage. The list separates general year, recording/session information, release date, matrix and parallel issues where documented, and cites evidence at row level. Those fields are not interchangeable, and an empty release-date cell is not proof of an issue year. A changing total of indexed titles is not included in the bibliographic citation. The heading’s copyright stamp is not treated as an independently verified publication or update date.",
        "researchNoteType": "discographic_note"
    },
    "SRC0801": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "title": "Les nuits moscovites / On n’aime qu’une fois — Columbia DF 1622",
        "fullCitation": "Tino Rossi, voice, with Orchestre de Tango Rafaelo. “Les nuits moscovites,” sung waltz, and “On n’aime qu’une fois,” sung tango, from Les nuits moscovites; music by Bronisław Kaper and Walter Jurmann. Columbia DF 1622, matrices CL 5068 and CL 5093. One 25 cm 78 rpm disc. Bibliothèque nationale de France, Catalogue général, notice FRBNF37826068, ARK ark:/12148/cb378260686."
    },
    "SRC0802": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "title": "Vivons l’amour, vivons la vie / Un baiser de femme sous un ciel de feu — Columbia DF 1606",
        "fullCitation": "Tino Rossi, voice. “Vivons l’amour, vivons la vie”, with orchestra conducted by Pierre Chagnon / “Un baiser de femme sous un ciel de feu”, with orchestra conducted by Marcel Cariven; both from Parade de France. The catalogue transcribes “Jurmann-Kaber, paroles de Varna, Lelievre & Marc-Cab”. [S.l.]: [s.n.], [193.]. Columbia DF 1606, matrices CL 5022 and CL 5038. One 25 cm 78 rpm disc. Bibliothèque nationale de France, Catalogue général, FRBNF37826058, ARK ark:/12148/cb37826058w.",
        "researchNote": "The BnF catalogue supplies only the decade as [193.]. The structured year 1934 remains supplied and uncertain, not transcribed from the catalogue. The Internet Archive collection lists DF 1606 under 1934 without distinguishing recording from issue; the specialist discography Tino Rossi – Le Site places the issue in November 1934. The BnF catalogue lists matrices CL 5022 and CL 5038 without assigning them to individual titles in the displayed metadata. The spelling “Jurmann-Kaber” and the surname-only “Lelievre” are catalogue transcriptions, not newly examined label readings. The record supplies no forename for Lelievre and does not resolve the father–son identity question.",
        "researchNoteType": "date_assessment"
    },
    "SRC0805": {
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "title": "Si je n’écoutais que mon cœur / C’est ton amour — Columbia DF 1610",
        "fullCitation": "Tino Rossi, voice. “Si je n’écoutais que mon cœur”, from Nous ne sommes plus des enfants, with orchestra conducted by Pierre Chagnon / “C’est ton amour”, from Parade de France, with orchestra conducted by Marcel Cariven. Columbia DF 1610, matrices CL 5023 and CL 5039. One 25 cm 78 rpm disc. France: Columbia Graphophone, [1934]. Bibliothèque nationale de France, Catalogue général, FRBNF37826061, ARK ark:/12148/cb37826061s.",
        "researchNote": "The BnF catalogue supplies [1934] as the issue date, reconstructed from Répertoire phonographique, 3e supplément, 1934. This is a catalogue-supported issue year, not a recording-session date or a date transcribed from the label. The record therefore retains the bracketed display while distinguishing the basis of the dating. The catalogue lists matrices CL 5023 and CL 5039 together without an explicit title-by-title assignment. It names Rossi, Chagnon and Cariven but supplies no Kaper–Jurmann composer statement. The other title is retained in the bibliographic description; no additional Kaper work is inferred merely because it appears on the same disc."
    },
    "SRC0754": {
        "researchNote": "The uploader dates the issue to 1932 and associates the side with Hochzeitsreise zu dritt. The filmed label directly confirms Odeon O-11768 b, matrix Be 10147, Dajos Béla, Fred Lustig and the Kaper–Jurmann–Marischka credits, but carries no year. The Odeon label list gives 1933 in its general year column and its separate release-date column is empty. The structured date retains the uploader’s 1932 as disputed, not confirmed: the catalogue’s 1933 does not by itself establish a precise issue or session date. The examined label does not name Monopol-Liederverlag; that publisher credit rests on a separate printed source.",
        "accessDate": "2026-10-26",
        "fullCitation": "Tanz-Orchester Dajos Béla, vocal by Luigi Bernauer, credited on the label as Fred Lustig. “Signorina, ich liebe dich.” Tango; label credits Walter Jurmann, Bronislaw Kaper and Ernst Marischka. Odeon, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube."
    },
    "SRC0731": {
        "fullCitation": "Dolly Haas with a chamber orchestra directed by Hans Sommer. “’S wird schon wieder besser.” YouTube transfer published by Marconiphone; the upload identifies His Master’s Voice E.G. 2481, gives the additional number 60-1853, credits the music to Jurmann and Kaper, associates the song with Liebe mit Bewährungsfrist and dates the recording to Berlin, 1932.",
        "researchNote": "The disc identification, additional number 60-1853, performers, film association, music credits and recording year are supplied by the upload description; a record is visible on the gramophone, but its label could not be read in the examined frame. The description lists 60-1853 without identifying its function. That number is retained without an independently established matrix or take identification. No independent label or session record has been matched to this transfer. The source retains the uploader’s specific disc identification as reported, not verified, and 1932 is not treated as an established issue date.",
        "accessDate": "2026-10-26"
    },
    "SRC0001": {
        "fullCitation": "Katalog Polskich Płyt Gramofonowych, record no. 38213. Syrena Record (a)532a, 1926: “Jak się da, to się zrobi!” (side number 17919), coupled with “A zresztą, niech pan zadzwoni!” (side number 17921); both credited to Bruno Asper. Conductor: Zygmunt Wiehler.",
        "researchNote": "The catalogue displays (a)532a as the disc designation, dates the disc to 1926 and lists 17919 and 17921 as its two side numbers; it does not separately identify them as matrix numbers. The displayed label in the Stare Melodie transfer independently names the Perskie Oko theatre orchestra and conductor Z. Wiehler. The KPPG entry does not identify a lyricist or sheet-music publisher; those credits are supported by separate printed sources.",
        "researchNoteType": "discographic_note",
        "dateQualifier": "reported",
        "accessDate": "2026-10-26"
    },
    "SRC0002": {
        "shortCitation": "Polydor 21768, “Miss Annabelle Lee”",
        "fullCitation": "Hermann Bick and Dr. Kaper. “Miss Annabelle Lee.” Novelty piano duet. Polydor 21768, Germany, n.d. YouTube transfer published by Tim Gracyk, 22 April 2021; the description credits the sound file to Rainer E. Lotz.",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "slug": "src0002-polydor-21768-miss-annabelle-lee",
        "researchNote": "The upload title gives 1927 without distinguishing the composition, recording or issue. The earlier editorial date [1928] was inferred from nearby catalogue numbers, not from a dated entry for Polydor 21768 itself; it is not retained as an established issue date. The label and transfer identify the two-piano partnership, but an exact session or issue date remains unverified.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26"
    },
    "SRC0003": {
        "fullCitation": "Ilja Livschakoff Tanz-Orchester, with German refrain vocal by L. Monosson. “Süße Mamsell, denkst du noch an das kleine Hotel.” Tango by Fritz Rotter and Dr. Bronislaw Kaper. Grammophon B 51043, Bestell-Nr. 23179, side 2. YouTube transfer published by Radiomuseum Hardthausen, 30 September 2019.",
        "date": "1930",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "researchNote": "The uploader explicitly reports a Berlin recording in 1930; the structured date describes that reported session year, not an independently established issue date. The displayed label identifies the orchestra, vocal refrain, title and authors. It does not support a sheet-music-publisher credit.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26"
    },
    "SRC0007": {
        "fullCitation": "Victor Silvester and His Ballroom Orchestra. “Someone to Care for Me” / “My Day Begins and Ends with You.” Parlophone A6766, Australian pressing, 10-inch 78 rpm shellac disc. Discogs release 28032108, dated 1937 in the catalogue.",
        "dateQualifier": "reported",
        "researchNote": "The photographed label confirms Parlophone A6766, manufacture in Australia, the orchestra and the “Someone to Care for Me” side’s Kaper–Jurmann credit. The year 1937 is supplied by Discogs, not printed on that label; it is treated as a reported issue date, not a recording-session date. Neither Gus Kahn’s lyricist credit nor Leo Feist’s sheet-music-publisher credit is established by this label. This is a separate orchestral recording, not Deanna Durbin’s film performance.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26"
    },
    "SRC0493": {
        "shortCitation": "Adler Electro 5713, “Ich weiß, daß du einst meinen Mund vergißt” / “Du lieber Geiger, spiel einen Tango für mich”",
        "fullCitation": "Jazzorchester John Morris, with vocal refrain by Erik Garell. “Ich weiß, daß du einst meinen Mund vergißt” (2216), music by K. M. May and Dr. B. Kaper, words by Fr. Rotter and K. Brüll / “Du lieber Geiger, spiel einen Tango für mich” (2222), music by Dr. B. Kaper and German, words by Fritz Rotter. Both from Seitensprünge. Adler Electro, Bestell-Nr. 5713, 10-inch 78 rpm shellac disc, Germany, n.d. Discogs release 2950735; photographs of both labels.",
        "creator": "Jazzorchester John Morris; Erik Garell, vocal refrain",
        "repository": "Discogs",
        "publication": "Adler Electro",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "slug": "src0493-adler-electro-5713-seitenspruenge",
        "researchNote": "Both photographed labels identify the performers and authors, Bestell-Nr. 5713 and the additional side numbers 2216 and 2222. The Discogs record supplies no issue date; the film’s 1931 date does not establish when this disc was released. The labels do not identify Edition Karl Brüll as publisher. References to Gloria and an unrelated YouTube transfer have been removed: this source documents the photographed Adler Electro issue.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26"
    },
    "SRC0553": {
        "sourceType": "recording_discographic_source",
        "shortCitation": "Polydor 10237-B, “Song is ended” — Hermann Bick and Dr. Kaper",
        "fullCitation": "Hermann Bick and Dr. Kaper (two pianos). “Song is ended” / “唄ひ終わりて.” Boston; music credited to Berlin. Polydor 10237-B, label matrix 1774 BK, manufactured in Japan by Nippon Polydor Chikuonki Co., Ltd., Tokio, n.d. Label reproduced in the YouTube transfer published by 梅園 真澄, 25 June 2026.",
        "creator": "Hermann Bick and Dr. Kaper",
        "publication": "Polydor",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "researchNote": "The readable label directly identifies the two pianists, title, Berlin credit, catalogue number 10237-B, matrix 1774 BK and Japanese manufacturer. It does not supply a session or issue date. 25 June 2026 dates the YouTube access copy, not the historical disc. M231 remains a documentary still of the label, not an audio asset.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26"
    },
    "SRC0736": {
        "fullCitation": "Orkiestra teatru „Perskie Oko”, conducted by Z. Wiehler. “A zresztą… niech pan zadzwoni.” Shimmy. Syrena Grand Record, no. 17921. Transfer from a privately held disc published by Stare Melodie on YouTube, 10 April 2025.",
        "dateQualifier": "reported",
        "researchNote": "The displayed label confirms the title, orchestra, conductor Z. Wiehler and number 17921. The uploader reports 1926 and calls 17921 the matrix as well as the disc number; the label image alone does not establish a separate matrix number. KPPG record 38213 independently dates the coupled 17919/17921 disc to 1926. The upload description credits Henryk Chwast under the pseudonym Bruno Asper; both forms are independently documented as Kaper’s pseudonyms.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "KPPG record 38213 — coupled Syrena sides 17919 and 17921",
                "url": "http://www.kppg.waw.pl/2022/record.php?plyta=38213",
                "role": "catalogue_entry"
            }
        ],
        "accessDate": "2026-10-26"
    },
    "SRC0737": {
        "fullCitation": "Orkiestra teatru „Perskie Oko”, conducted by Z. Wiehler. “Jak się da, to się zrobi!” Shimmy. Syrena Grand Record, no. 17919. Transfer from a privately held disc published by Stare Melodie on YouTube, 9 April 2025.",
        "dateQualifier": "reported",
        "researchNote": "The displayed label confirms the title, orchestra, conductor Z. Wiehler and number 17919. The uploader reports 1926 and calls 17919 the matrix as well as the disc number; the label image alone does not establish a separate matrix number. KPPG record 38213 independently dates the coupled 17919/17921 disc to 1926. The upload description credits Henryk Chwast under the pseudonym Bruno Asper; both forms are independently documented as Kaper’s pseudonyms. This transfer shares M001 with the separate catalogue source SRC0001; no second Media record is needed.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "KPPG record 38213 — coupled Syrena sides 17919 and 17921",
                "url": "http://www.kppg.waw.pl/2022/record.php?plyta=38213",
                "role": "catalogue_entry"
            }
        ],
        "accessDate": "2026-10-26"
    },
    "SRC0745": {
        "researchNote": "The description identifies Marek Weber mit seinem Tanz-Orchester, Siegfried Arno and Electrola, and gives 1930 without specifying recording or issue. It supplies no catalogue or matrix number. The separate discographic source SRC0743 documents Electrola EG 2135 A, matrix BD 9264-2, issued in January 1931; that entry does not identify the pressing or take reproduced in this upload. No claim that Arno made only one performance of the song is established here.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "fullCitation": "HeadHunter131, uploader. “Siegfried Arno: Ach Otto Otto!” YouTube audio reference, uploaded 11 August 2008."
    },
    "SRC0314": {
        "title": "The Duchess Has a Twinkle in Her Eye — modern stage performance, YouTube",
        "shortCitation": "YouTube, “The Duchess Has a Twinkle in Her Eye” — stage performance",
        "fullCitation": "“The Duchess Has a Twinkle in Her Eye.” Stage performance attributed to Christoph Wagner-Trenkwitz with Ensemble Albero Verde, in Die letzte Nacht at Theater und Kabarett “Die Hölle”, Theater an der Wien, 2014. Video published by jerzabinka on YouTube, 29 March 2019.",
        "sourceType": "online_video_source",
        "date": "2019-03-29",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "sourceStatus": "verified_with_attribution_note",
        "researchNote": "The video shows a staged live performance, not a historical film excerpt or an audio-only upload. Its description names Christoph Wagner-Trenkwitz and Ensemble Albero Verde and dates the production to 2014; those performance details are uploader-supplied. The structured date is the YouTube publication date, not the performance year or the 1935 date of the song’s film context, Kind Lady. The earlier claim that the upload did not identify the performers was incorrect. No new People records are created for this one-off modern performance.",
        "researchNoteType": "object_context"
    },
    "SRC0693": {
        "title": "Du warst mir ein Roman — Richard Tauber, Jube Classic digital reissue",
        "shortCitation": "Richard Tauber, “Du warst mir ein Roman” — Jube Classic digital reissue",
        "fullCitation": "Richard Tauber with the Odeon Künstlerorchester, conducted by Frieder Weissmann. “Die grosse Attraktion: Du warst mir ein Roman.” Track on The Richard Tauber Collection, vol. 12: Film Songs (Recordings 1928–1932). Jube Classic, digital release, 2 July 2013. Distributed to YouTube by Naxos Digital Services.",
        "creator": "Richard Tauber; Odeon Künstlerorchester; Frieder Weissmann",
        "publication": "Jube Classic / YouTube",
        "date": "2013-07-02",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "reliability": "medium",
        "researchNote": "The distributor-supplied description gives “Released on: 2013-07-02”; YouTube separately gives publication on 11 February 2015. The structured date identifies the digital issue, not the later upload or an original recording session. The release metadata names Tauber, the orchestra and Weissmann but supplies no historical catalogue number or matrix; the album’s 1928–1932 span is not the date of this individual performance.",
        "researchNoteType": "discographic_note"
    },
    "SRC0761": {
        "title": "Signorina, signorina — Odeon O.236842 b",
        "shortCitation": "Odeon O.236842 b, “Signorina, Signorina”",
        "fullCitation": "Jan Kiepura with the Odeon symphony orchestra. “Signorina, Signorina”, from Zdobyć cię muszę; label credit “B. Kaper, W. Jurmann, M. Halicz”. Sung in Polish. Odeon O.236842 b, printed number 137013, n.d. Disc label shown in the YouTube transfer published by andrzej2392.",
        "creator": "Jan Kiepura; Odeon symphony orchestra",
        "sourceType": "recording_discographic_source",
        "publication": "Odeon",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "accessDate": "2026-10-26",
        "reliability": "high",
        "researchNote": "The label is clearly visible: O.236842 b, number 137013, Jan Kiepura, the Odeon symphony orchestra and “Śpiew polski”. It prints the three credited names and the Polish film title. The number 137013 is transcribed as printed, without assigning an unverified matrix prefix or take. SRC0633 independently catalogues the coupled disc O.236842 and supplies only [post 1930], not an exact session or issue date; the issue of the photographed copy remains undated here. The upload was published on 12 September 2023. The earlier caption’s claim that the recording could not be identified from discographic detail was incorrect. The label lists the three names without assigning their roles; the composer/lyricist allocation follows the Biblioteka Narodowa catalogue in SRC0633, not the order of names alone.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "YouTube transfer — readable Polish Odeon O.236842 b label",
                "url": "https://i.ytimg.com/vi/2hGtJsKdBQ4/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0762": {
        "title": "Someone to Care for Me — Deanna Durbin, Smith & Co digital reissue",
        "shortCitation": "Deanna Durbin, “Someone to Care for Me” — Smith & Co digital reissue",
        "fullCitation": "Deanna Durbin. “Someone to Care for Me.” Track on The Best of Deanna Durbin. Smith & Co, digital release, 13 June 2012. Distributed to YouTube by The Orchard Enterprises.",
        "creator": "Deanna Durbin; The Orchard Enterprises (distributor)",
        "publication": "Smith & Co / YouTube",
        "date": "2012-06-13",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The distributor-supplied description gives “Released on: 2012-06-13”; YouTube publication is separately dated 20 November 2014. The structured date is the digital issue date, not a historical recording or film-production date. The album artwork and release metadata name Durbin but identify no original label, catalogue number, matrix or session. The digital “Music Publisher” field is not used to establish the historical sheet-music publisher.",
        "researchNoteType": "discographic_note"
    },
    "SRC0763": {
        "shortCitation": "YouTube, Jan Kiepura, “Ninon, ach uśmiechnij się!”",
        "fullCitation": "“Ninon, ach uśmiechnij się!”, attributed to Jan Kiepura. Polish-language audio transfer published by jurek46pink on YouTube, 10 December 2007.",
        "date": "2007-12-10",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "sourceStatus": "verified_with_attribution_note",
        "researchNote": "The upload identifies Kiepura, Polish Odeon and a Berlin recording, but supplies no catalogue or matrix number. The consulted images are typed title cards, not a disc label. The structured date is YouTube publication; the description’s 1933 refers to the film context and does not independently date this transfer or its carrier. SRC0633 documents a Polish Odeon O.236842 issue, but that catalogue number and its coupling are not assigned to this upload without matching label or matrix evidence.",
        "researchNoteType": "discographic_note"
    },
    "SRC0764": {
        "title": "Le plus petit baiser — Salabert 3382, label and transfer",
        "shortCitation": "Salabert 3382, “Le plus petit baiser”",
        "fullCitation": "Henri Garat, printed as “Henry Garat”, with orchestra conducted by Kaper. “Le plus petit baiser”, from Une femme au volant. Waltz; words by L. Poterat, music by Kaper and Jurmann. Salabert 3382, matrix S.S.1728, n.d. Disc label photograph and audio transfer published by lysgauty1 collection disques David Silvestre on YouTube.",
        "creator": "Henri Garat; orchestra conducted by Kaper",
        "sourceType": "recording_discographic_source",
        "publication": "Salabert",
        "date": "1933-10-03",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "accessDate": "2026-10-26",
        "reliability": "high",
        "sourceStatus": "verified_with_attribution_note",
        "researchNote": "The readable label identifies Salabert 3382, S.S.1728, Henry Garat, the composers and lyricist, and “Orch. sous la dir. du compositeur Kaper”. It also prints Éditions Echo; that wording is not treated as a synonym of the Salabert record imprint. The uploader attaches 3 October 1933 to the disc without explicitly distinguishing a recording date from an issue date, so it is retained only as a reported date of the described item. SRC0300 records the BnF description of the coupled Salabert 3382 issue as [1934]; the exact photographed pressing is not dated from that entry. The upload was published on 18 October 2021. The earlier phrase identifying it as the same physical pressing held by BnF was not supported.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "YouTube transfer — readable Salabert 3382, S.S.1728 label",
                "url": "https://i.ytimg.com/vi/ybyZ6qnw0gU/maxresdefault.jpg",
                "role": "additional_evidence"
            },
            {
                "label": "BnF catalogue — the coupled Salabert 3382 issue (SRC0300)",
                "url": "https://catalogue.bnf.fr/ark:/12148/cb380209111",
                "role": "catalogue_entry"
            }
        ]
    },
    "SRC0765": {
        "shortCitation": "Henri Garat, “À Paris tiguidiguidi” — YouTube / DMI compilation",
        "fullCitation": "Henri Garat. “À Paris tiguidiguidi.” Track from Deluxe: Chansons de Paris, vol. 2; production credited to DMI. Published by Chansons, Folklore et Variété on YouTube, 27 September 2018.",
        "date": "2018-09-27",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The upload identifies a modern compilation and credits production to DMI. Its album artwork and description supply no original disc label, catalogue number, matrix or session. The structured date is publication of this YouTube copy, not an independently verified album-release date or historical session. SRC0300 independently documents Garat’s Salabert 3382, but the compilation track has not been matched to that particular issue by label or matrix evidence.",
        "researchNoteType": "discographic_note"
    },
    "SRC0766": {
        "shortCitation": "Parlophon B 4502, “Gib nur acht, über Nacht kommt die Liebe”",
        "fullCitation": "Saxophon-Orchester Dobbri, with Max Mensing singing. “Gib nur acht, über Nacht kommt die Liebe.” Valse Boston; label credits Dr. B. Kaper. Parlophon B 4502, printed number 38185, n.d. Label photograph and audio transfer published by Musicaviennensis on YouTube, 1 May 2016.",
        "sourceType": "recording_discographic_source",
        "title": "Gib nur acht, über Nacht kommt die Liebe — Parlophon B 4502",
        "creator": "Saxophon-Orchester Dobbri; Max Mensing; Musicaviennensis (uploader)",
        "publication": "Parlophon / YouTube",
        "reliability": "medium",
        "date": "2016-05-01",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-11-02",
        "sourceStatus": "verified_with_attribution_note",
        "researchNote": "The label shown at the start of the video identifies Parlophon B 4502, prints the number 38185 and names Saxophon-Orchester Dobbri, singer Max Mensing and Dr. B. Kaper. The number 38185 is not treated here as an independently verified matrix or take. The uploader reports a Berlin recording in January 1930; the label does not establish its date or the manufacture date of the photographed copy. The structured date is the YouTube publication date. The label and upload describe the German song W-S008, not the Polish-language version.",
        "researchNoteType": "discographic_note"
    },
    "SRC0796": {
        "title": "Wenn ich ’mal eine Dummheit mach’ — Paul O’Montis, Jube Pops digital reissue",
        "researchNote": "The distributor-supplied description gives the digital release date as 5 February 2013 and separately dates YouTube publication to 11 February 2015. It names Paul O’Montis, the Paul Godwin Orchestra and conductor Paul Godwin, but identifies no original disc label, catalogue number, matrix or exact session. The album’s 1929–1936 span is not the date of this individual recording. The structured date describes the digital issue only.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "fullCitation": "Paul O’Montis with the Paul Godwin Orchestra, conducted by Paul Godwin. “Hochzeitsreise zu dritt: Wenn ich mal eine Dummheit mach’.” Track on Schlager und Filmmelodien von Walter Jurmann, vol. 2 (Recordings 1929–1936). Jube Pops, digital release, 5 February 2013. Distributed to YouTube by Naxos Digital Services."
    },
    "SRC0797": {
        "title": "Wie schön ist diese Welt — Wolfgang Schmidt, Jube Pops digital reissue",
        "researchNote": "The distributor-supplied description gives the digital release date as 5 February 2013 and separately dates YouTube publication to 11 February 2015. It names Wolfgang Schmidt, the Bernhard Etté Orchestra and conductor Bernhard Etté, but identifies no original disc label, catalogue number, matrix or exact session. The album’s 1930–1938 span is not the date of this individual recording. The structured date describes the digital issue only.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "fullCitation": "Wolfgang Schmidt with the Bernhard Etté Orchestra, conducted by Bernhard Etté. “Abenteuer am Lido: Wie schön ist diese Welt.” Track on Schlager und Filmmelodien von Walter Jurmann, vol. 1 (Recordings 1930–1938). Jube Pops, digital release, 5 February 2013. Distributed to YouTube by Naxos Digital Services."
    },
    "SRC0808": {
        "title": "My Heart Is Singing — Deanna Durbin, Fantastic Voyage digital reissue",
        "shortCitation": "Deanna Durbin, “My Heart Is Singing” — Fantastic Voyage digital reissue",
        "fullCitation": "Deanna Durbin. “My Heart Is Singing.” Track on My Heart Is Singing. Fantastic Voyage, digital release, 10 July 2008. Distributed to YouTube by The Orchard Enterprises.",
        "creator": "Deanna Durbin; The Orchard Enterprises (distributor)",
        "publication": "Fantastic Voyage / YouTube",
        "date": "2008-07-10",
        "dateRole": "digital_publication",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The distributor-supplied description gives “Released on: 2008-07-10”; YouTube publication is separately dated 19 January 2015. The earlier structured year 1936 described the song’s film context, Three Smart Girls, not this digital source. The release metadata does not identify an original disc, matrix, session or a specific soundtrack extraction. The digital “Music Publisher” field is not used as evidence for the historical sheet-music publisher.",
        "researchNoteType": "discographic_note"
    },
    "SRC0883": {
        "shortCitation": "Polydor 47019 B, Lys Gauty, “Le bistro du port”",
        "fullCitation": "Lys Gauty, with orchestra. “Le bistro du port” (In der Hafenschänke). Polydor 47019 B, n.d. Disc-label photograph and audio transfer uploaded by Jan Bus114 to Internet Archive, 31 July 2024.",
        "sourceType": "recording_discographic_source",
        "title": "Le bistro du port — Lys Gauty, Polydor 47019 B",
        "creator": "Lys Gauty; Jan Bus114 (uploader)",
        "repository": "Internet Archive",
        "publication": "Polydor / Internet Archive",
        "primaryUrl": "https://archive.org/details/lys-gauty-le-bistro-du-port",
        "slug": "src0883-lys-gauty-le-bistro-du-port-polydor-47019",
        "reliability": "medium",
        "accessDate": "2026-11-02",
        "sourceStatus": "verified_with_attribution_note",
        "researchNote": "The photographed label identifies Polydor 47019 B, Lys Gauty with orchestral accompaniment, and the credit Candel–Groener–Saudmont; it does not name the orchestra or conductor. The uploader associates the transfer with Polydor 47019 or 522987 and gives matrix 1444 1/2 WPP; that matrix is not independently transcribed from the photograph. The item gives 1933 and asks ‘Paris 1933?’; these do not establish the session or issue date. Frémeaux & Associés’ discography (SRC0884) lists Polydor 522987, matrix 1444 WPP, with a Paris session on 18 October 1934. A BnF catalogue entry for a different reissue gives 28 September 1934 without a matrix number; see SRC0884. The relation between the reissued recordings, the matrix notation and the exact take of this transfer remains unverified. The structured date is the Internet Archive upload date, not the date of the historical disc.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Frémeaux & Associés FA 5033 — historical Gauty discography (SRC0884)",
                "url": "https://www.fremeaux.com/en/218-lys-gauty-3700368475249-fa5033.html",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0884": {
        "researchNote": "The FA 5033 discography dates the Polydor 522987 recording, matrix 1444 WPP, to 18 October 1934. The BnF catalogue dates a Lys Gauty performance with Wal Berg’s orchestra on the separate compilation Jean-Christophe Averty présente les Cinglés du Music-Hall: 1934 to 28 September 1934, but does not give a matrix number. The descriptions do not establish whether the two reissues use the same recording or take; the differing dates should not be treated as a resolved conflict.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "BnF catalogue — Les Cinglés du Music-Hall: 1934, track 18",
                "url": "https://catalogue.bnf.fr/ark:/12148/cb38342163g",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0708": {
        "shortCitation": "Electrola E.G. 2271, “Du lieber Geiger, spiel’ einen Tango für mich”",
        "fullCitation": "Marek Weber und sein Orchester. “Du lieber Geiger, spiel’ einen Tango für mich.” Tango; label credits Dr. Kaper and German, with words by Fritz Rotter. Electrola E.G. 2271, label number 60-1520; issued June 1931. Disc label shown in the YouTube transfer published by 78rpm Musik.",
        "date": "1931-06",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The displayed label reads “Tanz-Orchester mit Refraingesang”, identifies Marek Weber und sein Orchester and gives E.G. 2271 and 60-1520. The earlier statement that no label was shown was incorrect. Henry König’s Electrola label list supplies matrix OD267-1, a session at the Berlin Electrola studio on 24 March 1931 and release in June 1931, citing Discographie der deutschen Tanzmusik, p. 2526. The list marks this side “Instr.”, but also uses that designation elsewhere alongside an explicitly credited vocal refrain; it does not by itself establish that this recording is purely instrumental. No refrain singer is identified here. The structured date describes the catalogue issue, not a session or the manufacture of the photographed copy; the catalogued take is not confirmed from the visible runout.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Electrola label list — catalogue, session and issue data",
                "url": "http://musiktiteldb.de/Label/EMI_EG02.html",
                "role": "catalogue_entry"
            },
            {
                "label": "YouTube transfer — E.G. 2271 label and its refrain-vocal wording",
                "url": "https://i.ytimg.com/vi/WuLkSvYs1qA/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0743": {
        "shortCitation": "Electrola EG 2135, “Ach, Otto, Otto…!”",
        "fullCitation": "Marek Weber und sein Orchester, refrain by Siegfried Arno. “Ach, Otto, Otto…!” Foxtrot. Electrola EG 2135 A, matrix BD 9264-2; issued January 1931. Discographic entry in Henry König’s Electrola label list, citing Discographie der deutschen Kleinkunst, vol. 1, p. 27.",
        "date": "1931-01",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The primary link leads directly to Henry König’s Electrola label list. Its EG 2135 A entry names Marek Weber and Siegfried Arno, matrix BD 9264-2, duration 3:12, the Beethoven-Saal in Berlin, release in January 1931 and the alternative issue HMV AM 3450. It cites Discographie der deutschen Kleinkunst, vol. 1, p. 27. The session field supplies a venue but no recording date; January 1931 is therefore an issue month, not a session date. The corresponding listening reference does not independently establish the pressing or take reproduced.",
        "researchNoteType": "discographic_note"
    },
    "SRC0748": {
        "title": "Cosi Cosa — RCA Victor 4381-B",
        "shortCitation": "RCA Victor 4381-B, “Cosi Cosa”",
        "publication": "RCA Victor",
        "fullCitation": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “Cosi Cosa”, from Everybody Sing; label credit “Washington–Kaper–Jurmann”. RCA Victor Red Seal 4381-B, made in U.S.A., n.d. Disc label shown in the YouTube transfer.",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "accessDate": "2026-10-26",
        "reliability": "high",
        "sourceStatus": "verified",
        "researchNote": "The transfer shows a readable red RCA Victor label, numbered 4381-B, naming Allan Jones and Nathaniel Shilkret, the film Everybody Sing and the Washington–Kaper–Jurmann credit. The earlier statement that no label was shown was incorrect. The uploader gives 13 January 1938 as the recording date, but that claim does not establish the issue or manufacture date of this pressing; no date is printed on the label, so the structured issue date remains unknown. SRC0784 documents a different physical issue, British HMV B.8724; neither the same master nor a particular take is inferred solely from these labels. This source is retained as evidence for the American RCA Victor issue, without restoring a second listening Media.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "YouTube transfer — displayed U.S. RCA Victor Red Seal 4381-B label",
                "url": "https://i.ytimg.com/vi/tfZbfbB192E/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0487": {
        "title": "Oh Madonna! — Odeon O-4707 a",
        "shortCitation": "Odeon O-4707 a, “Oh Madonna!”",
        "slug": "src0487-odeon-o-4707a-oh-madonna",
        "fullCitation": "Jan Kiepura with the Odeon-Künstler-Orchester conducted by Dr. Weissmann. “Oh Madonna!”, from Ein Lied für dich; label credits music to B. Kaper and Walter Jurmann and words to Fritz Rotter and Ernst Marischka. Odeon O-4707 a, matrix Be 10220, take 2; recorded 11 February 1933. Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
        "date": "1933-02-11",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "repository": "Internet Archive, Great 78 Project",
        "researchNote": "The photograph identifies Odeon O-4707 a, matrix Be 10220, and the runout shows take 2. Christian Zwarg’s Odeon matrix discography lists Be 10220-2 under 11 February 1933, Berlin, Schlesische Straße 26, room 2, with Jan Kiepura and Frieder Weissmann. The indexed PDF text was consulted; the complete file could not be retrieved during this review. Internet Archive instead supplies 1932 without a stated basis; that year conflicts with the matrix chronology and is not adopted. The structured date describes the recording session, not the issue or manufacture of this copy. Henry König’s Odeon label list separately lists O-4707 under 1933 but leaves the release-date column empty. The label does not identify Wiener Boheme-Verlag as the sheet-music publisher.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Great 78 Project — photograph of Odeon O-4707 a",
                "url": "https://archive.org/download/78_oh-madonna_jan-kiepura-odeon-knstler-orchester-b-kaper-und-walter-jurmann-fritz_gbia7014687a/78_oh-madonna_jan-kiepura-odeon-knstler-orchester-b-kaper-und-walter-jurmann-fritz_gbia7014687a_itemimage.jpg",
                "role": "additional_evidence"
            },
            {
                "label": "Christian Zwarg, Odeon matrix discography — Be 10220-2 (indexed text)",
                "url": "https://discography.phonomuseum.at/odeon/odmxBe10000.pdf",
                "role": "additional_evidence"
            },
            {
                "label": "Henry König, Odeon label list — O-4707 A",
                "url": "http://musiktiteldb.de/Label/Ode_04.html",
                "role": "catalogue_entry"
            }
        ],
        "contributionIds": [
            "CON-S078-C-P009",
            "CON-S078-C-P077",
            "CON-S078-L-P017",
            "CON-S078-L-P020",
            "CON-S078-LAB-ORG128",
            "CON-S078-P-ORG120",
            "CON-S078-P-P117"
        ]
    },
    "SRC0697": {
        "shortCitation": "Odeon O-11811, “Mein Gorilla hat ’ne Villa im Zoo”",
        "fullCitation": "Hans Albers. “Mein Gorilla hat ’ne Villa im Zoo.” Paso doble. YouTube transfer published by jonjamg; the description identifies Odeon O-11811, matrix Be 10227, and accompaniment by the Odeon-Künstler-Orchester under Otto Dobrindt. The catalogue issue is dated April 1933 in Henry König’s Odeon label list.",
        "date": "1933-04",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "Henry König’s Odeon label list identifies Hans Albers, Odeon O-11811, matrix Be 10227-2, a session in Berlin, room 2, on 13 February 1933, and release in April 1933. Christian Zwarg’s Odeon matrix discography separately names Otto Dobrindt as musical director with orchestra and Hans Albers for Be 10227 and Be 10227-2; it does not name the orchestra. The upload description gives Be 10227 without a take suffix, identifies the Odeon-Künstler-Orchester and names Dobrindt. The label is not shown, so the transferred copy and take are not independently established. The filmed label of the coupled title in SRC0699 is evidence for that side, not this performance. The structured date describes the catalogue issue, not the recording session or manufacture of the transferred copy.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Odeon label list — O-11811, Be 10227-2",
                "url": "http://musiktiteldb.de/Label/Ode_11.html",
                "role": "catalogue_entry"
            },
            {
                "label": "Christian Zwarg, Odeon matrix discography — Be 10227",
                "url": "https://discography.phonomuseum.at/odeon/odmxBe10000.pdf#page=51",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0699": {
        "shortCitation": "Odeon O-11811 a, “Immer wenn ich glücklich bin”",
        "fullCitation": "Hans Albers with the Odeon-Künstler-Orchester under Otto Dobrindt. “Immer wenn ich glücklich bin.” Foxtrot from Heut’ kommt’s drauf an; label credits music to Walter Jurmann and B. Kaper and words to Fritz Rotter. Odeon O-11811 a, matrix Be 10226; issued April 1933. Filmed-label transfer published by Schellackplatte on YouTube.",
        "date": "1933-04",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The video’s label identifies Hans Albers, the Odeon-Künstler-Orchester under Otto Dobrindt, O-11811 a and Be 10226. Henry König’s Odeon label list independently documents the session in Berlin, room 2, on 13 February 1933 and the issue in April 1933, citing Discographie der deutschen Kleinkunst, vol. 1. The structured date describes that issue, not the February session. The companion title, “Mein Gorilla hat ’ne Villa im Zoo”, is catalogued as Be 10227-2 and documented at SRC0697. The filmed copy carries a C. A. Klemm dealer sticker and a notice prohibiting radio transmission without permission.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Odeon label list — O-11811, Be 10226",
                "url": "http://musiktiteldb.de/Label/Ode_11.html",
                "role": "catalogue_entry"
            }
        ]
    },
    "SRC0790": {
        "title": "Du liebst mich nicht mehr — Dajos Béla, YouTube",
        "shortCitation": "YouTube, Dajos Béla, “Du liebst mich nicht mehr”",
        "slug": "src0790-youtube-dajos-bela-du-liebst-mich-nicht-mehr",
        "sourceType": "online_audio_source",
        "publication": "YouTube",
        "reliability": "low",
        "fullCitation": "“Du liebst mich nicht mehr.” Slow-fox. YouTube transfer published by Radiomuseum Hardthausen; the uploader identifies Tanz-Orchester Dajos Béla, reports a Berlin recording in 1932 and gives the music credit “Bob Henders”.",
        "date": "1932",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "accessDate": "2026-10-26",
        "researchNote": "The upload reports a music credit to Bob Henders, a Berlin recording in 1932 and an Odeon first issue, but supplies no catalogue or matrix number. It shows a portrait from a Funk-Almanach rather than the label. Henry König’s Odeon label list assigns Be 9946 to this title and also to the coupled “Heute Nacht oder nie!”. The indexed text of Christian Zwarg’s Odeon matrix discography instead lists Be 9946 for “Heute Nacht oder nie!” and Be 9947 for “Du liebst mich nicht mehr”, the latter on Odeon O-11667 b; it dates both sessions to 10 June 1932 in Berlin. The sources therefore differ on this title’s matrix number; the photographed runout or an independent primary witness has not been examined. Neither the disc number nor the exact session date is assigned to the upload without a verified match. The structured year remains the uploader-reported recording year, not a confirmed issue date. The name Bob Henders in these recording descriptions does not by itself resolve the work’s authorship.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Odeon label list — O-11667 and conflicting Be 9946 entries",
                "url": "http://musiktiteldb.de/Label/Ode_11.html",
                "role": "catalogue_entry"
            },
            {
                "label": "Christian Zwarg, Odeon matrix discography — Be 9946 and Be 9947 (comparison)",
                "url": "https://discography.phonomuseum.at/odeon/odmxBe00250.pdf#page=994",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0783": {
        "fullCitation": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “The One I Love”, from Everybody Sing; label credit “Kaper, Jurmann & Kahn”. His Master’s Voice B.8724, matrix OA.09934, 1938. Manufactured in England by The Gramophone Co. Ltd. Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
        "accessDate": "2026-10-26",
        "date": "1938",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "researchNote": "The Internet Archive item includes a readable photograph of the English-manufactured HMV B.8724 label. It identifies Allan Jones, Nathaniel Shilkret, matrix OA.09934 and the film Everybody Sing. SRC0784 documents the coupled side, “Cosi Cosa”, matrix OA.09937. A contemporary notice in Practical and Amateur Wireless, 7 May 1938, lists both titles on HMV B 8724; its indexed text was consulted, while the complete PDF could not be retrieved during this review. This supports the 1938 issue year, not an exact recording-session date. The earlier precise January-session claim is not asserted on the basis of this label or the Internet Archive metadata. The issue year does not date the manufacture of the particular copy photographed.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Great 78 Project — photograph of the disc label",
                "url": "https://archive.org/download/78_the-one-i-love_allan-jones-kaper-jurmann-kahn-nathaniel-shilkret_gbia7024889a/78_the-one-i-love_allan-jones-kaper-jurmann-kahn-nathaniel-shilkret_gbia7024889a_itemimage.jpg",
                "role": "additional_evidence"
            },
            {
                "label": "Practical and Amateur Wireless, 7 May 1938 — contemporary notice of HMV B.8724 (indexed text)",
                "url": "https://www.worldradiohistory.com/UK/Practical-Wireless/30s/Practical-Wireless-1938-05-S-OCR.pdf",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0784": {
        "fullCitation": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “Cosi Cosa”, from Everybody Sing; label credit “Washington, Kaper & Jurmann”. His Master’s Voice B.8724, matrix OA.09937, 1938. Manufactured in England by The Gramophone Co. Ltd. Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
        "accessDate": "2026-10-26",
        "date": "1938",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "researchNote": "The Internet Archive item includes a readable photograph of the English-manufactured HMV B.8724 label. It identifies Allan Jones, Nathaniel Shilkret, matrix OA.09937 and the film Everybody Sing. SRC0783 documents the coupled side, “The One I Love”, matrix OA.09934. The film association is printed on the label and refers to this later use of the song; it does not replace the work’s earlier association with A Night at the Opera. A contemporary notice in Practical and Amateur Wireless, 7 May 1938, lists both titles on HMV B 8724; its indexed text was consulted, while the complete PDF could not be retrieved during this review. This supports the 1938 issue year, not the previously asserted session date of 13 January 1938. The issue year does not date the manufacture of the particular copy photographed.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Great 78 Project — photograph of the disc label",
                "url": "https://archive.org/download/78_cosi-cosa_allan-jones-washington-kaper-jurmann-nathaniel-shilkret_gbia7024889b/78_cosi-cosa_allan-jones-washington-kaper-jurmann-nathaniel-shilkret_gbia7024889b_itemimage.jpg",
                "role": "additional_evidence"
            },
            {
                "label": "Practical and Amateur Wireless, 7 May 1938 — contemporary notice of HMV B.8724 (indexed text)",
                "url": "https://www.worldradiohistory.com/UK/Practical-Wireless/30s/Practical-Wireless-1938-05-S-OCR.pdf",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0788": {
        "fullCitation": "Richard Tauber, tenor, with orchestra conducted by Paul Dessau. “Love Is a Fairy Tale”, from The Right to Happiness; label credit “Kaper–Jurmann–Rotter”. Sung in German. Parlophone AR 206, matrix Be 9887, n.d. Australian pressing, labelled “Made in Australia for Parlophone Co. Ltd.” Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
        "accessDate": "2026-10-26",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "researchNote": "The Internet Archive item includes a photograph of the Australian Parlophone AR 206 label. It names Richard Tauber and conductor Paul Dessau, prints matrix Be 9887 and explicitly states “Sung in German”, despite the English song and film titles. The runout identifies take 2. The item links the reverse side as “Once There Was a Baby”. No issue date is printed or supplied in the item metadata. The earlier year 1932 and the date of the German recording session do not establish when this Australian pressing was issued; its issue date remains unknown. Patent dates around the rim are not issue dates.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Great 78 Project — photograph of the disc label",
                "url": "https://archive.org/download/78_love-is-a-fairy-tale_richard-tauber-kaper-jurmann-rotter-paul-dessau_gbia3031401a/78_love-is-a-fairy-tale_richard-tauber-kaper-jurmann-rotter-paul-dessau_gbia3031401a_itemimage.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0694": {
        "researchNote": "The filmed label identifies Ben Berlin und sein Orchester, Grammophon B 51823, order no. 23042, and the Rotter–Kaper credit. The uploader names Alexander Fleßburg as the refrain singer and gives 1930 as the recording year; neither statement is printed on the label. No independently documented session or issue date has been established for this transfer. Dates of other recordings of the song are not used to date this disc.",
        "fullCitation": "Ben Berlin und sein Orchester, with German refrain vocal. “Auf Wiederseh’n, Herr Doktor!” Fox-trot; label credit “(Rotter-Kaper)”. Grammophon, electrical recording, catalogue B 51823, order no. 23042, side 2, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube."
    },
    "SRC0695": {
        "researchNote": "The filmed label identifies Ben Berlin und sein Orchester, Grammophon B 50959, order no. 22222, and the Kaper–Rotter and Roehr credits. The uploader places the recording and first release in Berlin in 1929; the year is not printed on the label. The structured date retains that reported recording year, not a separately verified issue date. The composition’s publication chronology does not establish the session or release date of this disc. The explicit “Verlag: Roehr A.-G., Berlin” wording independently supports the Roehr publisher credit; it is distinct from the Grammophon record imprint.",
        "fullCitation": "Ben Berlin und sein Orchester. “Nimm diesen Strauß Vergißmeinnicht.” Fox-trot; label credits “(Kaper – Rotter)” and “(Verlag: Roehr A.-G., Berlin)”. Grammophon, electrical recording, Polyfar “R” Orchester series, catalogue B 50959, order no. 22222, side 2, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
        "accessDate": "2026-10-26"
    },
    "SRC0716": {
        "researchNote": "The filmed label identifies Parlophone 80.235, matrix B 38451, Saxophon Orchester Dobbri and Max Mensing. R. Pfau’s Lexikon der deutschen Tanzmusik, part 8, printed p. 926, independently lists this song with “B 38451 Dobbri Saxophon Orch.” Its general year 1930 does not specify a session or issue date. The Berlin session in 1930 and the description of the copy as a French issue remain uploader-supplied; neither is printed on the label. The examined label does not name Wiener Boheme-Verlag; the publisher credit is supported by separate sources.",
        "additionalLinks": [
            {
                "label": "R. Pfau, Lexikon der deutschen Tanzmusik, part 8, p. 926",
                "url": "https://www.db-thueringen.de/servlets/MCRFileNodeServlet/dbt_derivate_00060580/Pfau_Lexikon_deutschen_Tanzmusik_008.pdf#page=68",
                "role": "additional_evidence"
            }
        ],
        "fullCitation": "Saxophon Orchester Dobbri, vocal by Max Mensing. “Was macht jede Nacht so ein kleines Baby in der Bar.” Slow fox; label credit “Fritz Rotter & Dr. B. Kaper”. Parlophone 80.235, matrix B 38451, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
        "accessDate": "2026-10-26"
    },
    "SRC0717": {
        "researchNote": "The filmed label identifies Marek Weber und sein Orchester, Electrola E.G. 2406 and the printed number 60-1740. That number is transcribed as a label number, not an independently verified matrix or take. R. Pfau’s Lexikon der deutschen Tanzmusik, part 6, printed p. 736, independently lists “EG 2406 Marek Weber” under “Margarethe wander mit mir”. Its general year 1931 is not a separately documented session or issue date. The source retains 1931 as the uploader-reported recording year. The uploader’s link to an Italian version does not identify or date this pressing. The examined label does not name Edition Karl Brüll; the publisher credit rests on a separate printed source.",
        "additionalLinks": [
            {
                "label": "R. Pfau, Lexikon der deutschen Tanzmusik, part 6, p. 736",
                "url": "https://www.db-thueringen.de/servlets/MCRFileNodeServlet/dbt_derivate_00060562/Pfau_Lexikon_deutschen_Tanzmusik_006.pdf#page=82",
                "role": "additional_evidence"
            }
        ],
        "fullCitation": "Marek Weber und sein Orchester, dance orchestra with refrain vocal. “Margarete, wander mit mir ….” Fox-trot; label credits music and text to Fritz Rotter and Dr. B. Kaper. Electrola E.G. 2406, label number 60-1740, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
        "accessDate": "2026-10-26"
    },
    "SRC0004": {
        "title": "Blaue Jungs von der Marine — Kristall 3098",
        "shortCitation": "Kristall 3098, “Blaue Jungs von der Marine”",
        "slug": "src0004-kristall-3098-blaue-jungs-von-der-marine",
        "fullCitation": "Bernard Etté und sein Orchester, refrain by Kurt Mühlhardt. “Blaue Jungs von der Marine.” Marschlied from Korvettenkapitän; label credit “Dr. Kaper / Rotter / Robinson”. Kristall, order no. 3098, n.d. YouTube transfer by Wunschkonzert.",
        "date": "1930",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "accessDate": "2026-10-25",
        "researchNote": "The label image accompanying the upload reads “Best.-Nr. 3098”, not “78 N”, and names Bernard Etté und sein Orchester and refrain singer Kurt Mühlhardt. SRC0758 shows the other title on the same catalogue issue, also numbered 3098; this does not establish that the transfers came from the same physical copy. “Aufnahme 1930” is the uploader’s recording-year statement, not an independently established issue date. SRC0471 documents the composition’s copyright registration, not the disc or its publisher; the record label does not name Alrobi.",
        "researchNoteType": "discographic_note",
        "contributionIds": [
            "CON-S017-C-P009",
            "CON-S017-L-P020",
            "CON-S017-L-P083",
            "CON-S017-LAB-ORG129",
            "CON-S017-P-ORG121"
        ]
    },
    "SRC0725": {
        "date": "1931-05",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-25",
        "fullCitation": "Austin Egen, accompanied by the Odeon-Tango-Orchester. “Ich weiß ein kleines Café.” Tango; label credits Dr. B. Kaper and Austin Egen, with words by Fritz Rotter. Odeon O-11439 a, matrix Be 9409; issued May 1931. Label filmed in the YouTube upload by Ilja Livschakoff.",
        "researchNote": "Wolfgang Stanicek’s dissertation Austin Egen (2010), p. 156, lists Odeon O-11439a, matrix Be 9409, with Austin Egen and the Odeon-Tango-Orchester: “NE 05/1931” and a Berlin session on 12 March 1931, citing Weihermüller’s Egen discography, p. 380. The structured date describes the May 1931 issue, not the March session. The label in the transfer independently matches the catalogue number, matrix and performers; it also prints “Auch als Tanzplatte geeignet”, B.I.E.M. and Carl Lindström A.-G.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Wolfgang Stanicek, Austin Egen (2010), p. 156 — session and issue chronology",
                "url": "https://grammophon-platten.de/e107_files/public/1353002785_232_FT5904_austin_egen_dr_stanicek.pdf#page=156",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0782": {
        "fullCitation": "Orchestra Mascotte. “Moonlight at Sanssouci.” Waltz; label credit “Rotter–Kaper”. Parlophone A3436, matrix Be 9615, n.d. Australian pressing, labelled “Made in Australia for Parlophone Co. Ltd.” Disc label photograph and digital transfer published by the Great 78 Project, Internet Archive.",
        "accessDate": "2026-10-25",
        "researchNote": "The Internet Archive item includes a photograph of the disc, not audio alone. The label identifies Orchestra Mascotte, Parlophone A3436 and Australia; the runout shows Be 9615, also transcribed in the item metadata. The patent dates printed around the label rim are not recording or issue dates. No independently documented issue date has been established for this Australian pressing; dates assigned to other Parlophone issues are not transferred to A3436. Orchestra Mascotte is a house name and does not identify the individual players.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Great 78 Project — photograph of the Australian Parlophone A3436 label",
                "url": "https://archive.org/download/78_moonlight-at-sanssouci_orchestra-mascotte-rotter-kaper_gbia3007402a/78_moonlight-at-sanssouci_orchestra-mascotte-rotter-kaper_gbia3007402a_itemimage.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0811": {
        "date": "1937",
        "dateRole": "described_item",
        "dateQualifier": "uncertain",
        "accessDate": "2026-10-25",
        "fullCitation": "“Blue Venetian Waters”, attributed to Allan Jones. Audio transfer uploaded by Archiveradio1930 to YouTube; the title describes it as a 1937 broadcast.",
        "researchNote": "The upload title calls this a 1937 broadcast, but its description ends with “ALLAN JONES SINGS MY HEAVEN ON EARTH 1939 RADIO SHOW”, naming a different song and year. No programme documentation, exact broadcast date, label or matrix resolves this inconsistency; 1937 is retained only as an uncertain date of the described item. Jasmine Records’ official listing for Allan Jones: There’s a Song in the Air (JASCD110, released 10 January 1998) includes “Blue Venetian Waters” as track 8, independently documenting a Jones performance, but does not establish that this upload reproduces the same performance. The singer attribution for this particular transfer remains qualified.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Jasmine Records, Allan Jones: There’s a Song in the Air — JASCD110, track 8",
                "url": "https://jasmine-records.co.uk/shop/jones-allan/allan-jones-theres-a-song-in-the-air/",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0710": {
        "accessDate": "2026-10-26",
        "researchNote": "The uploader identifies the singer credited as Leo Moll as Leo Monosson and reports 1931 as the Electrola issue year. Neither that identification nor the issue year is printed on the filmed label; the year remains reported, without a newly established session date. The accompanying 1930 photograph depicts Brioni and does not date the disc. Discographic entries for other performers’ recordings of this song are not used to date Electrola E.G. 2400. The examined label names no sheet-music publisher; Edition Karl Brüll is documented by a separate printed source.",
        "researchNoteType": "discographic_note",
        "fullCitation": "Marek Weber und sein Orchester, refrain credited as Leo Moll. “Signorina aus Brioni.” Tango; label credits Fritz Rotter and Dr. Kaper for music and text. Electrola E.G. 2400, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube."
    },
    "SRC0712": {
        "date": "1932",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "fullCitation": "Tanzorchester J. Geiger, refrain sung by Hans Rotter. “Du bist verrückt, mein Schatz, du denkst an Liebe.” Lied und foxtrot; label credits music and text to Fritz Rotter and Dr. B. Kaper. Novaphon Electro Record B 4051, made in Austria, n.d.; matrix 2647 identified in Discographie der österreichischen Populärmusik. Flexible disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
        "researchNote": "Discographie der österreichischen Populärmusik, pp. 53–54, lists “Du bist verückt mein Schatz, denn du denkst ...”, matrix 2647, on Novaphon 4051 under “Tanzorchester J. Geiger” and the recording-group heading “Wien, 1932”. The structured date follows that year-level recording chronology, not a separately documented issue date. It supersedes the uploader’s approximate 1931 issue dating; no month or day is inferred. The matrix is only partly legible in the filmed label, so 2647 is identified from the discography rather than presented as a complete label reading. The uploader’s expansion of J. Geiger to Isy Geiger is not silently substituted for the label wording. The examined label does not name Wiener Boheme-Verlag; that publisher credit rests on a separate printed source.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Discographie der österreichischen Populärmusik, pp. 53–54 — J. Geiger, matrix 2647",
                "url": "https://web.archive.org/web/20260902222700/https://www.phonomuseum.at/includes/content/disko/discographie_oesterreich.pdf#page=53",
                "role": "catalogue_entry"
            }
        ]
    },
    "SRC0718": {
        "date": "1931-03-11",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "fullCitation": "Jack Hylton und sein Orchester, refrain sung by Siegfried Arno. “Das verliebte Orchester.” Fox-trot; label credits text and music to Fritz Rotter and Dr. B. Kaper. Electrola E.G. 2259, label number 60-1496; recorded 11 March 1931, issue date not established. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
        "researchNote": "The Jack Hylton website’s MP3 Downloads discography lists this title, Electrola EG-2259 and Siegfried Arno, with 11/03/31 in the “Recording Date” column. The structured date therefore identifies the session on 11 March 1931, not the commercial issue date. The label prints 60-1496, retained here as a label number rather than an independently verified matrix or take; the Hylton listing does not specify a take. The uploader’s general statement that Electrola issued the disc in 1931 remains distinct from this session evidence. The examined label does not name Alrobi; the sheet-music-publisher credit rests on a separate printed source.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Jack Hylton — MP3 Downloads discography, “Das Verliebte Orchester”",
                "url": "https://www.jackhylton.com/mp3-downloads",
                "role": "catalogue_entry"
            }
        ]
    },
    "SRC0724": {
        "date": "1930-10",
        "dateRole": "described_item",
        "dateQualifier": "uncertain",
        "accessDate": "2026-10-25",
        "researchNote": "The Derby 20 cm discography at Lotz-Verlag independently lists Karkoff-Orchester mit Refraingesang, “In der Laubenkolonie”, Derby 5710-A, with the incomplete matrix designation “..6 RB2” and “1930-10-?” in its “Datum” column. The structured date preserves this month-level discographic dating without inventing a day or treating the column as a separately established commercial issue date. The table does not label this row’s date as mechanical copyright; that wording appears on neighbouring rows and is not carried over. Its incomplete matrix designation is not expanded. The uploader’s 1930 issue dating remains an upload statement, not independent proof of first publication.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Lotz-Verlag — Derby 20 cm discography, 5710-A",
                "url": "https://www.lotz-verlag.de/Derby-20.htm",
                "role": "catalogue_entry"
            }
        ],
        "fullCitation": "Karkoff-Orchester mit Refraingesang. “In der Laubenkolonie.” Foxtrot from the sound film In der Laubenkolonie; label credit “(Kaper)”. Derby D.O. 5710 a, marked “Nur für Deutschland”, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube."
    },
    "SRC0719": {
        "date": "1932-05",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "dateDisplay": "c. May 1932",
        "accessDate": "2026-10-25",
        "fullCitation": "Ilja Livschakoff Tanzorchester. “Ein Lied aus meiner Heimat.” Slowfox from Melodie der Liebe. YouTube transfer; the uploader identifies Polydor 24604, matrix 4735 BD VII, and reports a Berlin recording session around May 1932.",
        "researchNote": "The catalogue number, matrix, performer and film identification are supplied by the uploader; they have not been independently corroborated for this transfer. The description explicitly says “Aufnahme: Berlin, ca. Mai 1932”, so the source date describes an approximate reported recording session, not an issue date. Other recordings of the song, including the Rosvaenge/Livschakoff master 4733 ½ BD, are not evidence for matrix 4735 BD VII.",
        "researchNoteType": "discographic_note"
    },
    "SRC0729": {
        "date": "1935-05-06",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-25",
        "fullCitation": "Ted Fio Rito and his orchestra. “Love Song of Tahiti.” Brunswick 7446, matrix C971; recorded 6 May 1935. YouTube transfer published by Croonr1, who identifies the vocals as Muzzy Marcellino with The Debutantes and credits music to Bronislaw Kaper and Walter Jurmann and words to Gus Kahn.",
        "researchNote": "The independent Brunswick 7300 Series Numerical Listing identifies “Love Song of Tahiti” by Ted Fio Rito on Brunswick 7446, matrix C971, dated 6 May 1935; the coupled side is “You’re All I Need”, matrix C972, from the same session. The source date describes that recording session, not the commercial issue date. The upload identifies the transfer as Brunswick 7446, but does not show the label; the particular transferred copy and take remain unverified. The vocal identification and authorship statement are supplied by the uploader, not by that numerical listing.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Brunswick 7300 Series Numerical Listing — 7446, matrix C971",
                "url": "https://www.78discography.com/BRN7300.htm",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0746": {
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "accessDate": "2026-10-25",
        "fullCitation": "Melody Gents with orchestra. “Wer weint heut’ aus Liebe Tränen?” Slowfox from Ehe mit beschränkter Haftung. YouTube transfer; the uploader identifies Gloria G.O. 10197 b, matrix Bi 412, and gives 1932 in the video title.",
        "researchNote": "The label, matrix, performer and authorship details are supplied by the uploader; they have not been independently corroborated for this transfer. The description credits music to Dr. Bronislaw Kaper and Walter Jurmann and words to Fritz Rotter. The year 1932 appears in the video title without specifying a recording or issue date, so it is retained only as a reported date of the described item. Entries for other performers and matrices of this song are not used to date or identify this transfer.",
        "researchNoteType": "discographic_note"
    },
    "SRC0755": {
        "date": "1932-03",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "dateDisplay": "c. March 1932",
        "accessDate": "2026-10-25",
        "fullCitation": "Marek Weber und sein Orchester. “Ganz ohne Liebe wär’ das Leben so bescheiden.” Fox-trot with refrain vocal; music by Walter Jurmann and Bronislaw Kaper, words by Fritz Rotter. Electrola E.G. 2532. YouTube transfer by Underlabelcrack; the uploader reports matrix OD 879-2 and a Berlin recording session around March 1932.",
        "researchNote": "R. Pfau’s Lexikon der deutschen Tanzmusik, part 3, printed p. 321, independently lists this title, its Kaper–Jurmann/Rotter credit, the film Skandal in der Parkstraße and “EG 2532 Marek Weber”. Its general year 1932 is not a separately documented issue or session date. The approximate March 1932 Berlin session and matrix OD 879-2 remain uploader-supplied. The uploader tentatively names the refrain singer as “John Hendrick”; this is not treated as a confirmed singer identification. The particular transferred pressing and take remain unverified.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "R. Pfau, Lexikon der deutschen Tanzmusik, part 3, p. 321",
                "url": "https://www.db-thueringen.de/servlets/MCRFileNodeServlet/dbt_derivate_00060559/Pfau_Lexikon_deutschen_Tanzmusik_003.pdf#page=54",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0758": {
        "dateRole": "recording",
        "dateQualifier": "reported",
        "accessDate": "2026-10-25",
        "fullCitation": "Bernard Etté und sein Orchester, refrain by Kurt Mühlhardt. “Sagen kleine Mädels ‘nein’.” Waltz from Korvettenkapitän; label credit “Dr. Kaper / Rotter / Robinson”. Kristall, order no. 3098, n.d. YouTube transfer by Wunschkonzert.",
        "researchNote": "The label image accompanying the upload reads “Best.-Nr. 3098” and names Bernard Etté und sein Orchester and refrain singer Kurt Mühlhardt. It corrects the upload description’s “Kristall 78N”; the earlier claim that no label was shown was incorrect. SRC0004 shows the other title on the same catalogue issue, also numbered 3098; this does not establish that the transfers came from the same physical copy. The description’s “Aufnahme 1930” remains a reported recording year, not a separately established issue date.",
        "researchNoteType": "discographic_note",
        "title": "Sagen kleine Mädels “nein” — Kristall 3098",
        "shortCitation": "Kristall 3098, “Sagen kleine Mädels ‘nein’”",
        "slug": "src0758-kristall-3098-sagen-kleine-madels-nein",
        "date": "1930"
    },
    "SRC0633": {
        "sourceType": "sound_recording_catalogue",
        "date": "1930",
        "dateRole": "issue",
        "dateQualifier": "after",
        "dateDisplay": "[post 1930]",
        "researchNote": "The Biblioteka Narodowa publication statement supplies only [post 1930], meaning after 1930, and gives no exact issue or recording date. The structured date preserves that catalogue boundary; it does not assert an issue in 1933. Dates assigned to the film, a recording session or a different pressing are not substituted for the dating of Odeon O. 236842.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0773": {
        "title": "Fiesta (Bianca) — Ultraphon 20040 A",
        "fullCitation": "National Museum, Prague, Discographic Database. “Fiesta (Bianca),” rumba. Efim Schachmeister, conductor, with jazz orchestra; music by W. G. Samuels and L. Whitcup. Ultraphon 20040 A, matrix 18145. One 25 cm standard gramophone disc. Individual recording entry.",
        "publication": "Ultraphon",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "primaryUrl": "https://diskografie.nm.cz/nahravky/fiesta-bianca/",
        "researchNote": "The individual recording entry identifies Ultraphon 20040 A, matrix 18145, but supplies no recording or issue date. Its note places the orchestral recording in Ultraphon catalogues of 1932–1933; those years describe catalogue appearance, not a dated session or an established first issue. No year is inferred from that note. The catalogue credits Samuels and Whitcup for the music but does not name Kaper or establish that this recording uses his transcription; it is evidence for the underlying composition and a historical recording, not for the transcription itself.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-25",
        "additionalLinks": [
            {
                "label": "National Museum — L. Whitcup index",
                "url": "https://diskografie.nm.cz/osoby/l-whitcup/",
                "role": "alternate_access"
            }
        ]
    },
    "SRC0829": {
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "researchNote": "The DNB MARC record supplies no historical recording or issue year: field 264 has no publication-date subfield, and field 008 leaves the historical year blank. The film association does not date this pressing. Field 028 identifies Ultraphon A 744 and repeats matrix 15875; repetition is not interpreted as a second matrix or assigned to the coupling. The personnel wording is “Alfred Beres mit Orchester, Refraingesang: Eric Helgar”. Field 777 links the coupling “Wenn du mal in Hawaii bist …” as record 381098273; that title does not by itself establish Kaper’s authorship of the other side. A Decca F 40007 / FGB 2355 reference concerns a different recording and is not used to identify or date the Ultraphon issue.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "sourceType": "sound_recording_catalogue",
        "title": "Nur Tango, nur Tango — Ultraphon A 744",
        "fullCitation": "Alfred Beres mit Orchester, with refrain sung by Eric Helgar. “Nur Tango, nur Tango,” tango from the sound film Alraune; music by Dr. B. Kaper, words by Fr. Rotter. Ultraphon A 744, matrix 15875, coupled with “Wenn du mal in Hawaii bist …”. One 25 cm shellac disc at 78 rpm, issued by N.V. Küchenmeister’s Internationale Ultraphoon Maatschappij, Amsterdam and Berlin. Deutsche Nationalbibliothek, Deutsches Musikarchiv, record 381098265."
    },
    "SRC0008": {
        "date": "1937-06-08",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "researchNote": "The Internet Archive item metadata gives 1937-06-08. The Dooji Collection discography independently identifies Master MA 137, matrix M519-1, with the New York session of 8 June 1937. The structured date describes that recording session, not an independently established commercial release date. The photographed Master label names the writers but not Robbins Music Corporation; the Robbins publishing credit rests on separate printed sources.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "additionalLinks": [
            {
                "label": "Dooji Collection — Master MA 137, matrix M519-1",
                "url": "https://ellingtonweb.ca/Hostedpages/DoojiCollection/DoojiCollection-1937-38.html",
                "role": "catalogue_entry"
            }
        ],
        "fullCitation": "Duke Ellington and His Famous Orchestra. “All God’s Chillun Got Rhythm.” Words by Gus Kahn; music by Bronisław Kaper and Walter Jurmann; from A Day at the Races. Master MA 137, matrix M 519-1. Recorded New York, 8 June 1937. Internet Archive, digitized 78 rpm recording."
    },
    "SRC0705": {
        "date": "1934-10",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "researchNote": "Phonobase explicitly gives the recording date as 1934-10-xx; the structured date therefore retains month precision and does not identify the disc’s commercial issue date. The transfer date is separately given as 4 February 2023. The record additionally states that Tino Rossi created the song in 1934, that Mireille, Guy Berry and Priolet also performed it, and that Coda / Heugel published it in Paris in 1934. The Coda publisher credit is supported by that explicit catalogue statement, independently of the Pathé record imprint.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "fullCitation": "Guy Berry. “Vivons l’amour, vivons la vie”, from the Casino de Paris revue Parade de France. Music-hall song by Walter Jurmann, Bronisław Kaper, Henri Varna and Marc Cab. Pathé PA362, matrix cpt-1514-1, 25 cm needle-cut electrical disc, 78 rpm, recorded October 1934. Phonobase record 15273; transfer made 4 February 2023 from the Christian Declerck collection, Dunkirk."
    },
    "SRC0744": {
        "date": "1931-03-15",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "fullCitation": "Mitja Nikisch und sein Orchester, refrain sung by Paul Dorn. “Ich steh’ im Schnee und wart’ auf Dich.” Foxtrot from Die grosse Attraktion. Electrola E.G. 2228, matrix OD106-2, recorded Berlin, 15 March 1931; also issued as His Master’s Voice AM 3411 and HMV R 14602. Electrola label and title lists at musiktiteldb.de, following the Discographie der deutschen Tanzmusik, vol. 4.",
        "researchNote": "The discographic entry assigns both words and music to Bronisław Kaper. Hofmeister (February 1931, p. 35) registers the song under Kaper with words by Fritz Rotter and Armin Robinson; the discographic lyric credit is not used to replace that. The Electrola label list gives 15 March 1931 in its recording-date column and leaves the release-date column empty. HMV R 14602 is a parallel record issue, not a U.S. copyright renewal identifier.",
        "researchNoteType": "evidence_note",
        "accessDate": "2026-10-25"
    },
    "SRC0750": {
        "date": "1935-03-23",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "researchNote": "The title-list entry gives Los Angeles, 23 March 1935, as the recording place and date and leaves the release-date column empty; the structured date therefore describes the session, not the issue of Decca 466. It lists “Adamson/Kaper/Jurmann” together in the composer field and leaves the lyricist field blank. The roles of Kaper and Jurmann as composers and Harold Adamson as lyricist are established by separate sources, not by a role-by-role distinction in this entry.",
        "researchNoteType": "evidence_note",
        "accessDate": "2026-11-05"
    },
    "SRC0753": {
        "date": "1931-09-15",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "researchNote": "The filmed label confirms the title and authorship credit. The uploader supplies the Berlin and film context; the catalogue number and session date are independently supplied by musiktiteldb.de. Its title-list entry dates the Berlin recording to 15 September 1931 and leaves the release-date column empty. The structured date identifies that session, not the commercial issue of Kristall 3229. The examined label does not name Edition Karl Brüll; the publisher credit rests on a separate printed source.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "musiktiteldb.de — Kristall 3229 session entry",
                "url": "http://musiktiteldb.de/musiktitel/titel_I_Want_To-Ich_trink.html",
                "role": "catalogue_entry"
            }
        ],
        "accessDate": "2026-10-26",
        "fullCitation": "George Nettelmann und sein Orchester, refrain sung by Walter Jurmann. “Ich frag’, Madame, wann kommen wir zusamm’?” Foxtrot; label credits Bronislaw Kaper, Walter Jurmann and Fritz Rotter. Kristall 3229, recorded Berlin, 15 September 1931. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube. Session data from the title list at musiktiteldb.de."
    },
    "SRC0760": {
        "date": "1931-04-29",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "researchNote": "The title-list entry gives 29 April 1931 as the recording date and leaves the release-date column empty. The structured date therefore identifies the session, not the commercial issue of Gloria G.O. 10155. No publicly accessible transfer of this disc was located during the recording-link audit.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-25"
    },
    "SRC0767": {
        "date": "1930-03",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "fullCitation": "Stare Melodie. “O tym już wróble świergocą na dachu.” Tadeusz Faliszewski with the orchestra of Towarzystwo Syrena Record; recording dated March 1930 in the listening-entry metadata. Syrena-Electro 3461, matrix 20876.",
        "researchNote": "The Stare Melodie listening entry dates the recording to March 1930. An embedded YouTube title instead gives 1929; the site’s editor explicitly corrects that year to March 1930 in the comments. The structured date follows the site’s catalogue entry and identifies the recording, not a separately established issue date.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0005": {
        "fullCitation": "Marek Weber und sein Orchester, refrain by Leo Moll. “Spiel’ mir auf der Balalaika einen russischen Tango.” Tango; label credits Dr. B. Kaper and Fritz Rotter. Electrola E.G. 2392, label number 60-1717; issued October 1931. Disc label shown in the YouTube transfer published by Grammophonics – 78Upm.",
        "repository": "YouTube / musiktiteldb.de",
        "researchNote": "The displayed label identifies Marek Weber und sein Orchester, refrain singer Leo Moll, Electrola E.G. 2392 and number 60-1717. Henry König’s Electrola label list supplies matrix “00499-1”, a Berlin session on 18 August 1931 and release in October 1931, citing Discographie der deutschen Tanzmusik, vol. 2; it also lists HMV AM 3741. The structured date describes the catalogue issue, not the session or manufacture of this copy. The earlier archive caption’s 1932 was incorrect. No Wiener Boheme-Verlag publisher credit appears on the displayed label.",
        "researchNoteType": "discographic_note",
        "shortCitation": "Electrola E.G. 2392, “Spiel’ mir auf der Balalaika einen russischen Tango”",
        "date": "1931-10",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "additionalLinks": [
            {
                "label": "Henry König, Electrola label list — catalogue, session and issue data",
                "url": "http://musiktiteldb.de/Label/EMI_EG02.html",
                "role": "catalogue_entry"
            },
            {
                "label": "YouTube transfer — displayed Electrola E.G. 2392 label",
                "url": "https://i.ytimg.com/vi/Oq4sWv9khw4/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ],
        "contributionIds": [
            "CON-S045-C-P009",
            "CON-S045-CON-P165",
            "CON-S045-L-P020",
            "CON-S045-LAB-ORG126",
            "CON-S045-P-ORG119",
            "CON-S045-P-P166"
        ]
    },
    "SRC0006": {
        "fullCitation": "Eddy Duchin and His Orchestra, vocal by Lew Sherwood. “You’re All I Need.” Words by Gus Kahn; music by Bronisław Kaper and Walter Jurmann. Victor 25029, catalogued matrix BS-89700-1; recorded in New York, 29 April 1935; issued 8 May 1935. Digital transfer published by The78Prof on YouTube.",
        "repository": "Discography of American Historical Recordings / YouTube",
        "shortCitation": "Victor 25029, “You’re All I Need”",
        "date": "1935-05-08",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "John R. Bolig, The Victor Black Label Discography: Victor 25000, 26000, 27000 Series (2017), printed p. 5 (PDF p. 20), lists Victor 25029, BS-89700-1, Eddy Duchin and Lew Sherwood, the session on 29 April 1935 at New York studio 2, and release on 8 May 1935. The complete PDF supplied by the American Discography Project, UCSB Library, was checked; the DAHR website itself was unavailable during this review. The upload independently names Victor 25029 and the session date but displays a stylized title card, not an inspectable runout. The catalogued master and issue chronology are documented; the particular transferred copy and take are not independently established. This record does not document the publisher of the printed sheet music.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "John R. Bolig, The Victor Black Label Discography (2017), p. 5 — Victor 25029",
                "url": "https://adp-assets.library.ucsb.edu/VictorBlackLabelDiscography_v5.pdf#page=20",
                "role": "additional_evidence"
            }
        ],
        "contributionIds": [
            "CON-S119-C-P009",
            "CON-S119-C-P077",
            "CON-S119-L-P025",
            "CON-S119-P-P133"
        ]
    },
    "SRC0115": {
        "fullCitation": "Henry Garat, vocal; orchestra conducted by Bronisław Kaper. “Pourvu qu’on ait vingt ans,” from Une femme au volant. Music by Bronisław Kaper and Walter Jurmann; words by Louis Poterat. Salabert 3384, 78 rpm disc, with “Éditions Echo” printed as publisher; recorded Paris, 7 November 1933. Digital transfer from David Silvestre’s private collection, published by lysgauty1 on YouTube, video JA57rCoKoyI. Gérard Roig, “Discographie d’Henry Garat,” Phonoscopies 5 (January 1994): 10–11, lists matrix SS 1729 and the coupled side “Ninon, quand tu me souris,” matrix SS 1730, as Salabert 3384.",
        "repository": "YouTube / private collection of David Silvestre",
        "date": "1933-11-07",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "researchNote": "Roig’s discography places SS 1729 under the Paris session heading of 7 November 1933, continuing onto the next printed page with the coupled side SS 1730. It also mentions a dated test pressing of SS 1729B. The date therefore describes a recording session, not the commercial release of Salabert 3384; no particular take is assigned to the YouTube transfer from that note alone. The readable label separately prints “Éditions Echo” and the Salabert record imprint. It supports Echo as the named publisher, not a Salabert sheet-music-publisher credit. No corporate identity or relationship between the two businesses is inferred from this disc.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Phonoscopies 5 — Garat discography, printed pp. 10–11",
                "url": "https://www.old.archeophone.org/Phonoscopies/Phonoscopies-005.pdf#page=6",
                "role": "catalogue_entry"
            }
        ],
        "accessDate": "2026-10-26"
    },
    "SRC0625": {
        "fullCitation": "Tihoti-re et son ensemble tahitien, with vocal duo by Mlle Maéva and Tihoti; presented by E. Ventrillon. “O chant d’amour de Tahiti !”, from Les révoltés du Bounty, credited to B. Kaper, W. Jurmann and G. Rey, composers / “Ho’i-maï”, credited to G. Rey, composer and lyricist. [Paris]: [Industries Musicales et Electriques Pathé-Marconi], [DL 1940]. One 25 cm 78 rpm disc, Pathé PA 1234, matrices CPT 3351 and CPT 3352. Recording date given as 23 June 1937. Bibliothèque nationale de France, Catalogue général, FRBNF37963787, ARK ark:/12148/cb37963787p.",
        "repository": "Bibliothèque nationale de France / Catalogue général",
        "researchNote": "The BnF publication statement is [DL 1940]: this denotes legal deposit, not an independently established commercial issue date. The catalogue separately states “Enregistrement : 19370623”; the structured date follows that recording date, 23 June 1937. UNIMARC field 101 gives language code tah, Tahitian, for the disc; the French title alone does not establish the language of the sung text. The catalogue lists Rey as a composer alongside Kaper and Jurmann for “O chant d’amour de Tahiti !”; the 1935 copyright entry and 1936 French sheet-music catalogue name Kaper and Jurmann as composers. Rey’s contribution and the reason for the discrepancy remain unresolved. BnF separately credits him as composer and lyricist of the coupling “Ho’i-maï”. The two matrices are listed together without an explicit title-by-title assignment.",
        "researchNoteType": "discographic_note",
        "sourceType": "sound_recording_catalogue",
        "accessDate": "2026-10-26",
        "title": "O chant d’amour de Tahiti ! / Ho’i-maï — Pathé PA 1234",
        "shortCitation": "BnF, “O chant d’amour de Tahiti !” / “Ho’i-maï”, Pathé PA 1234",
        "date": "1937-06-23",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "identifiers": [
            {
                "scheme": "ark",
                "value": "ark:/12148/cb37963787p"
            }
        ]
    },
    "SRC0658": {
        "fullCitation": (
            "Stare Melodie. “Może tak, może nie.” Polish-language song entry with "
            "words by Julian Tuwim and a recording by Zofia Terné, Columbia DM "
            "1624 a, matrix WJ 277, 1932; linked on the page to “Gib nur acht, "
            "über Nacht kommt die Liebe.”"
        ),
        "researchNote": (
            "Stare Melodie gives 1932 for this entry but does not specify whether "
            "the year dates the recording or the issue. The structured date "
            "therefore records the year reported for the disc without assigning "
            "it to either event. "
            "The page groups Fritz Rotter and Bronisław Kaper under music. The "
            "work-level credits follow contemporary German registrations, which "
            "assign the music to Kaper and the German words to Rotter."
        ),
        "researchNoteType": "evidence_note",
    },
    "SRC0749": {
        "fullCitation": "Allan Jones, vocal; Georgie Stoll, conductor; Maurice DePackh, orchestration. “A Message from the Man in the Moon (from A Day at the Races) (Outtake) (2006 Remaster).” On That’s Entertainment (The Ultimate Soundtrack Anthology of MGM Musicals). Provided to YouTube by WaterTower Music, published 6 May 2021. Phonogram notice: ℗ 1937 Turner Entertainment Co."
    },
    "SRC0785": {
        "fullCitation": "Eric Harden’s danseorkester, refrain sung by Carljohann Volbach. “Wie gern möcht’ ich dich verwöhnen.” From the sound film Melodie der Liebe; catalogue number D 4431, matrix Bi 644, n.d. Digital transfer published by the Internet Archive from the 78 rpm collection of Leif Druedahl.",
        "researchNote": "The Internet Archive metadata supplies catalogue number D 4431 and matrix Bi 644 but no label or date; only an audio transfer is supplied, not a photograph of the physical label. The title-list entry for Gloria G.O. 10303 identifies the same title, performers and matrix, dates the master to Berlin, studio 4, on 11 June 1932 and gives November 1932 as the German issue date. The structured date identifies the shared recording session. Neither November 1932 nor the year of the film is assigned as the issue date of D 4431; that pressing’s label and issue date remain unestablished. The Danish performer wording is transcribed from the Internet Archive metadata.",
        "researchNoteType": "discographic_note",
        "shortCitation": "D 4431, “Wie gern möcht’ ich dich verwöhnen” (master recorded 1932)",
        "date": "1932-06-11",
        "dateRole": "recording",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-25",
        "additionalLinks": [
            {
                "label": "musiktiteldb.de — Bi 644 session and Gloria G.O. 10303 issue",
                "url": "http://musiktiteldb.de/musiktitel/titel_wi-wirf.html",
                "role": "catalogue_entry"
            }
        ],
        "organizationIds": [
            "ORG067",
            "ORG148"
        ],
        "contributionIds": [
            "CON-S060-C-P009",
            "CON-S060-C-P077",
            "CON-S060-L-P020",
            "CON-S060-P-ORG148"
        ]
    },
    "SRC0807": {
        "shortCitation": "Grammophon 885, “Eine Sommernacht am Meer” (Fred Marley Orchestra, 1932)",
        "title": "Eine Sommernacht am Meer — Grammophon 885",
        "primaryUrl": "http://musiktiteldb.de/musiktitel/titel_Ein_Aben-Eko.html",
        "accessDate": "2026-11-05",
        "fullCitation": (
            "Fred Marley und sein Tanz-Orchester, with Leo Monosson identified as "
            "refrain vocalist. “Eine Sommernacht am Meer.” Grammophon 885, "
            "matrix 1703 BN3; recorded at the Schumannsaal, Berlin, 15 August "
            "1932. Music credited to Bob Handers; words by Fritz Rotter. "
            "Title list at musiktiteldb.de, citing Discographie der deutschen "
            "Tanzmusik, vol. 8."
        ),
        "researchNote": (
            "The title-list entry identifies Grammophon 885, matrix 1703 BN3, "
            "and names Leo Monosson as refrain vocalist from a discography; it "
            "does not specify a disc side or an issue date. A separate row lists "
            "Polydor 24622 with matrix 1704 BN3 and does not name the vocalist. "
            "Bob Handers was the joint recording pseudonym used by Bronisław "
            "Kaper and Walter Jurmann."
        ),
        "researchNoteType": "identity_assessment",
    },
}


# These corrections concern citation syntax, not the date of a modern issue.
# Keep uploader-reported recording dates distinct from upload dates.
AUDITED_RECORDING_CITATIONS = {
    "SRC0300": "Henri Garat, vocal; orchestra conducted by Bronisław Kaper. “À Paris, tiguidiguidi” / “Le plus petit baiser,” from the film Une femme au volant. [Paris]: [Nouveau Disque Salabert], [1934]. 1 disc: 78 rpm, 25 cm. Commercial reference Salabert 3382; matrices S.S. 1727 and S.S. 1728. Bibliothèque nationale de France, Catalogue général, notice no. FRBNF38020911, ARK ark:/12148/cb380209111.",
    "SRC0583": "Deutsche Nationalbibliothek. “Ninon.” Jan Kiepura, tenor, with orchestra directed by Dr. Weissmann. Odeon O-4661, matrix Be.10221-4; coupled with “Oh Madonna!”. Catalogue record 380669366. Supplementary recording data: Gesellschaft für Historische Tonträger, Odeon matrix discography, Be 10000 series, entry Be 10221, Berlin, 7 February 1933.",
    "SRC0625": "Tihoti-re et son ensemble tahitien, with vocal duo by Mlle Maéva and Tihoti; presented by E. Ventrillon. “O chant d’amour de Tahiti !”, from Les révoltés du Bounty, credited to B. Kaper, W. Jurmann and G. Rey, composers / “Ho’i-maï”, credited to G. Rey, composer and lyricist. [Paris]: [Industries Musicales et Electriques Pathé-Marconi], [DL 1940]. One 25 cm 78 rpm disc, Pathé PA 1234, matrices CPT 3351 and CPT 3352. Recording date given as 23 June 1937. Bibliothèque nationale de France, Catalogue général, FRBNF37963787, ARK ark:/12148/cb37963787p.",
    "SRC0741": "Henry König, compiler. “Labelliste von ‘Electrola’ (1930–1934), Labelcode 00193: EG 2000–EG 2990.” musiktiteldb.de. Continuously revised discographic label list, n.d.",
    "SRC0742": "Henry König, compiler. “Labelliste von ‘Odeon’ (1928–1933), Labelcode 00287: O-11000–O-11999.” musiktiteldb.de. Continuously revised discographic label list, n.d.",
    "SRC0801": "Tino Rossi, voice, with Orchestre de Tango Rafaelo. “Les nuits moscovites,” sung waltz, and “On n’aime qu’une fois,” sung tango, from Les nuits moscovites; music by Bronisław Kaper and Walter Jurmann. Columbia DF 1622, matrices CL 5068 and CL 5093. One 25 cm 78 rpm disc. Bibliothèque nationale de France, Catalogue général, notice FRBNF37826068, ARK ark:/12148/cb378260686.",
    "SRC0802": "Tino Rossi, voice. “Vivons l’amour, vivons la vie”, with orchestra conducted by Pierre Chagnon / “Un baiser de femme sous un ciel de feu”, with orchestra conducted by Marcel Cariven; both from Parade de France. The catalogue transcribes “Jurmann-Kaber, paroles de Varna, Lelievre & Marc-Cab”. [S.l.]: [s.n.], [193.]. Columbia DF 1606, matrices CL 5022 and CL 5038. One 25 cm 78 rpm disc. Bibliothèque nationale de France, Catalogue général, FRBNF37826058, ARK ark:/12148/cb37826058w.",
    "SRC0805": "Tino Rossi, voice. “Si je n’écoutais que mon cœur”, from Nous ne sommes plus des enfants, with orchestra conducted by Pierre Chagnon / “C’est ton amour”, from Parade de France, with orchestra conducted by Marcel Cariven. Columbia DF 1610, matrices CL 5023 and CL 5039. One 25 cm 78 rpm disc. France: Columbia Graphophone, [1934]. Bibliothèque nationale de France, Catalogue général, FRBNF37826061, ARK ark:/12148/cb37826061s.",
    "SRC0829": "Alfred Beres mit Orchester, with refrain sung by Eric Helgar. “Nur Tango, nur Tango,” tango from the sound film Alraune; music by Dr. B. Kaper, words by Fr. Rotter. Ultraphon A 744, matrix 15875, coupled with “Wenn du mal in Hawaii bist …”. One 25 cm shellac disc at 78 rpm, issued by N.V. Küchenmeister’s Internationale Ultraphoon Maatschappij, Amsterdam and Berlin. Deutsche Nationalbibliothek, Deutsches Musikarchiv, record 381098265.",
    "SRC0008": "Duke Ellington and His Famous Orchestra. “All God’s Chillun Got Rhythm.” Words by Gus Kahn; music by Bronisław Kaper and Walter Jurmann; from A Day at the Races. Master MA 137, matrix M 519-1. Recorded New York, 8 June 1937. Internet Archive, digitized 78 rpm recording.",
    "SRC0115": "Henry Garat, vocal; orchestra conducted by Bronisław Kaper. “Pourvu qu’on ait vingt ans,” from Une femme au volant. Music by Bronisław Kaper and Walter Jurmann; words by Louis Poterat. Salabert 3384, 78 rpm disc, with “Éditions Echo” printed as publisher; recorded Paris, 7 November 1933. Digital transfer from David Silvestre’s private collection, published by lysgauty1 on YouTube, video JA57rCoKoyI. Gérard Roig, “Discographie d’Henry Garat,” Phonoscopies 5 (January 1994): 10–11, lists matrix SS 1729 and the coupled side “Ninon, quand tu me souris,” matrix SS 1730, as Salabert 3384.",
    "SRC0705": "Guy Berry. “Vivons l’amour, vivons la vie”, from the Casino de Paris revue Parade de France. Music-hall song by Walter Jurmann, Bronisław Kaper, Henri Varna and Marc Cab. Pathé PA362, matrix cpt-1514-1, 25 cm needle-cut electrical disc, 78 rpm, recorded October 1934. Phonobase record 15273; transfer made 4 February 2023 from the Christian Declerck collection, Dunkirk.",
    "SRC0753": "George Nettelmann und sein Orchester, refrain sung by Walter Jurmann. “Ich frag’, Madame, wann kommen wir zusamm’?” Foxtrot; label credits Bronislaw Kaper, Walter Jurmann and Fritz Rotter. Kristall 3229, recorded Berlin, 15 September 1931. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube. Session data from the title list at musiktiteldb.de.",
    "SRC0754": "Tanz-Orchester Dajos Béla, vocal by Luigi Bernauer, credited on the label as Fred Lustig. “Signorina, ich liebe dich.” Tango; label credits Walter Jurmann, Bronislaw Kaper and Ernst Marischka. Odeon, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0731": "Dolly Haas with a chamber orchestra directed by Hans Sommer. “’S wird schon wieder besser.” YouTube transfer published by Marconiphone; the upload identifies His Master’s Voice E.G. 2481, gives the additional number 60-1853, credits the music to Jurmann and Kaper, associates the song with Liebe mit Bewährungsfrist and dates the recording to Berlin, 1932.",
    "SRC0001": "Katalog Polskich Płyt Gramofonowych, record no. 38213. Syrena Record (a)532a, 1926: “Jak się da, to się zrobi!” (side number 17919), coupled with “A zresztą, niech pan zadzwoni!” (side number 17921); both credited to Bruno Asper. Conductor: Zygmunt Wiehler.",
    "SRC0002": "Hermann Bick and Dr. Kaper. “Miss Annabelle Lee.” Novelty piano duet. Polydor 21768, Germany, n.d. YouTube transfer published by Tim Gracyk, 22 April 2021; the description credits the sound file to Rainer E. Lotz.",
    "SRC0003": "Ilja Livschakoff Tanz-Orchester, with German refrain vocal by L. Monosson. “Süße Mamsell, denkst du noch an das kleine Hotel.” Tango by Fritz Rotter and Dr. Bronislaw Kaper. Grammophon B 51043, Bestell-Nr. 23179, side 2. YouTube transfer published by Radiomuseum Hardthausen, 30 September 2019.",
    "SRC0007": "Victor Silvester and His Ballroom Orchestra. “Someone to Care for Me” / “My Day Begins and Ends with You.” Parlophone A6766, Australian pressing, 10-inch 78 rpm shellac disc. Discogs release 28032108, dated 1937 in the catalogue.",
    "SRC0493": "Jazzorchester John Morris, with vocal refrain by Erik Garell. “Ich weiß, daß du einst meinen Mund vergißt” (2216), music by K. M. May and Dr. B. Kaper, words by Fr. Rotter and K. Brüll / “Du lieber Geiger, spiel einen Tango für mich” (2222), music by Dr. B. Kaper and German, words by Fritz Rotter. Both from Seitensprünge. Adler Electro, Bestell-Nr. 5713, 10-inch 78 rpm shellac disc, Germany, n.d. Discogs release 2950735; photographs of both labels.",
    "SRC0553": "Hermann Bick and Dr. Kaper (two pianos). “Song is ended” / “唄ひ終わりて.” Boston; music credited to Berlin. Polydor 10237-B, label matrix 1774 BK, manufactured in Japan by Nippon Polydor Chikuonki Co., Ltd., Tokio, n.d. Label reproduced in the YouTube transfer published by 梅園 真澄, 25 June 2026.",
    "SRC0736": "Orkiestra teatru „Perskie Oko”, conducted by Z. Wiehler. “A zresztą… niech pan zadzwoni.” Shimmy. Syrena Grand Record, no. 17921. Transfer from a privately held disc published by Stare Melodie on YouTube, 10 April 2025.",
    "SRC0737": "Orkiestra teatru „Perskie Oko”, conducted by Z. Wiehler. “Jak się da, to się zrobi!” Shimmy. Syrena Grand Record, no. 17919. Transfer from a privately held disc published by Stare Melodie on YouTube, 9 April 2025.",
    "SRC0745": "HeadHunter131, uploader. “Siegfried Arno: Ach Otto Otto!” YouTube audio reference, uploaded 11 August 2008.",
    "SRC0314": "“The Duchess Has a Twinkle in Her Eye.” Stage performance attributed to Christoph Wagner-Trenkwitz with Ensemble Albero Verde, in Die letzte Nacht at Theater und Kabarett “Die Hölle”, Theater an der Wien, 2014. Video published by jerzabinka on YouTube, 29 March 2019.",
    "SRC0693": "Richard Tauber with the Odeon Künstlerorchester, conducted by Frieder Weissmann. “Die grosse Attraktion: Du warst mir ein Roman.” Track on The Richard Tauber Collection, vol. 12: Film Songs (Recordings 1928–1932). Jube Classic, digital release, 2 July 2013. Distributed to YouTube by Naxos Digital Services.",
    "SRC0761": "Jan Kiepura with the Odeon symphony orchestra. “Signorina, Signorina”, from Zdobyć cię muszę; label credit “B. Kaper, W. Jurmann, M. Halicz”. Sung in Polish. Odeon O.236842 b, printed number 137013, n.d. Disc label shown in the YouTube transfer published by andrzej2392.",
    "SRC0762": "Deanna Durbin. “Someone to Care for Me.” Track on The Best of Deanna Durbin. Smith & Co, digital release, 13 June 2012. Distributed to YouTube by The Orchard Enterprises.",
    "SRC0763": "“Ninon, ach uśmiechnij się!”, attributed to Jan Kiepura. Polish-language audio transfer published by jurek46pink on YouTube, 10 December 2007.",
    "SRC0764": "Henri Garat, printed as “Henry Garat”, with orchestra conducted by Kaper. “Le plus petit baiser”, from Une femme au volant. Waltz; words by L. Poterat, music by Kaper and Jurmann. Salabert 3382, matrix S.S.1728, n.d. Disc label photograph and audio transfer published by lysgauty1 collection disques David Silvestre on YouTube.",
    "SRC0765": "Henri Garat. “À Paris tiguidiguidi.” Track from Deluxe: Chansons de Paris, vol. 2; production credited to DMI. Published by Chansons, Folklore et Variété on YouTube, 27 September 2018.",
    "SRC0766": "Saxophon-Orchester Dobbri, with Max Mensing singing. “Gib nur acht, über Nacht kommt die Liebe.” Valse Boston; label credits Dr. B. Kaper. Parlophon B 4502, printed number 38185, n.d. Label photograph and audio transfer published by Musicaviennensis on YouTube, 1 May 2016.",
    "SRC0796": "Paul O’Montis with the Paul Godwin Orchestra, conducted by Paul Godwin. “Hochzeitsreise zu dritt: Wenn ich mal eine Dummheit mach’.” Track on Schlager und Filmmelodien von Walter Jurmann, vol. 2 (Recordings 1929–1936). Jube Pops, digital release, 5 February 2013. Distributed to YouTube by Naxos Digital Services.",
    "SRC0797": "Wolfgang Schmidt with the Bernhard Etté Orchestra, conducted by Bernhard Etté. “Abenteuer am Lido: Wie schön ist diese Welt.” Track on Schlager und Filmmelodien von Walter Jurmann, vol. 1 (Recordings 1930–1938). Jube Pops, digital release, 5 February 2013. Distributed to YouTube by Naxos Digital Services.",
    "SRC0808": "Deanna Durbin. “My Heart Is Singing.” Track on My Heart Is Singing. Fantastic Voyage, digital release, 10 July 2008. Distributed to YouTube by The Orchard Enterprises.",
    "SRC0883": "Lys Gauty, with orchestra. “Le bistro du port” (In der Hafenschänke). Polydor 47019 B, n.d. Disc-label photograph and audio transfer uploaded by Jan Bus114 to Internet Archive, 31 July 2024.",
    "SRC0005": "Marek Weber und sein Orchester, refrain by Leo Moll. “Spiel’ mir auf der Balalaika einen russischen Tango.” Tango; label credits Dr. B. Kaper and Fritz Rotter. Electrola E.G. 2392, label number 60-1717; issued October 1931. Disc label shown in the YouTube transfer published by Grammophonics – 78Upm.",
    "SRC0006": "Eddy Duchin and His Orchestra, vocal by Lew Sherwood. “You’re All I Need.” Words by Gus Kahn; music by Bronisław Kaper and Walter Jurmann. Victor 25029, catalogued matrix BS-89700-1; recorded in New York, 29 April 1935; issued 8 May 1935. Digital transfer published by The78Prof on YouTube.",
    "SRC0708": "Marek Weber und sein Orchester. “Du lieber Geiger, spiel’ einen Tango für mich.” Tango; label credits Dr. Kaper and German, with words by Fritz Rotter. Electrola E.G. 2271, label number 60-1520; issued June 1931. Disc label shown in the YouTube transfer published by 78rpm Musik.",
    "SRC0743": "Marek Weber und sein Orchester, refrain by Siegfried Arno. “Ach, Otto, Otto…!” Foxtrot. Electrola EG 2135 A, matrix BD 9264-2; issued January 1931. Discographic entry in Henry König’s Electrola label list, citing Discographie der deutschen Kleinkunst, vol. 1, p. 27.",
    "SRC0748": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “Cosi Cosa”, from Everybody Sing; label credit “Washington–Kaper–Jurmann”. RCA Victor Red Seal 4381-B, made in U.S.A., n.d. Disc label shown in the YouTube transfer.",
    "SRC0487": "Jan Kiepura with the Odeon-Künstler-Orchester conducted by Dr. Weissmann. “Oh Madonna!”, from Ein Lied für dich; label credits music to B. Kaper and Walter Jurmann and words to Fritz Rotter and Ernst Marischka. Odeon O-4707 a, matrix Be 10220, take 2; recorded 11 February 1933. Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
    "SRC0697": "Hans Albers. “Mein Gorilla hat ’ne Villa im Zoo.” Paso doble. YouTube transfer published by jonjamg; the description identifies Odeon O-11811, matrix Be 10227, and accompaniment by the Odeon-Künstler-Orchester under Otto Dobrindt. The catalogue issue is dated April 1933 in Henry König’s Odeon label list.",
    "SRC0699": "Hans Albers with the Odeon-Künstler-Orchester under Otto Dobrindt. “Immer wenn ich glücklich bin.” Foxtrot from Heut’ kommt’s drauf an; label credits music to Walter Jurmann and B. Kaper and words to Fritz Rotter. Odeon O-11811 a, matrix Be 10226; issued April 1933. Filmed-label transfer published by Schellackplatte on YouTube.",
    "SRC0783": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “The One I Love”, from Everybody Sing; label credit “Kaper, Jurmann & Kahn”. His Master’s Voice B.8724, matrix OA.09934, 1938. Manufactured in England by The Gramophone Co. Ltd. Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
    "SRC0784": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “Cosi Cosa”, from Everybody Sing; label credit “Washington, Kaper & Jurmann”. His Master’s Voice B.8724, matrix OA.09937, 1938. Manufactured in England by The Gramophone Co. Ltd. Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
    "SRC0788": "Richard Tauber, tenor, with orchestra conducted by Paul Dessau. “Love Is a Fairy Tale”, from The Right to Happiness; label credit “Kaper–Jurmann–Rotter”. Sung in German. Parlophone AR 206, matrix Be 9887, n.d. Australian pressing, labelled “Made in Australia for Parlophone Co. Ltd.” Disc label photograph and audio transfer published by the Great 78 Project, Internet Archive.",
    "SRC0694": "Ben Berlin und sein Orchester, with German refrain vocal. “Auf Wiederseh’n, Herr Doktor!” Fox-trot; label credit “(Rotter-Kaper)”. Grammophon, electrical recording, catalogue B 51823, order no. 23042, side 2, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0695": "Ben Berlin und sein Orchester. “Nimm diesen Strauß Vergißmeinnicht.” Fox-trot; label credits “(Kaper – Rotter)” and “(Verlag: Roehr A.-G., Berlin)”. Grammophon, electrical recording, Polyfar “R” Orchester series, catalogue B 50959, order no. 22222, side 2, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0716": "Saxophon Orchester Dobbri, vocal by Max Mensing. “Was macht jede Nacht so ein kleines Baby in der Bar.” Slow fox; label credit “Fritz Rotter & Dr. B. Kaper”. Parlophone 80.235, matrix B 38451, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0717": "Marek Weber und sein Orchester, dance orchestra with refrain vocal. “Margarete, wander mit mir ….” Fox-trot; label credits music and text to Fritz Rotter and Dr. B. Kaper. Electrola E.G. 2406, label number 60-1740, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0004": "Bernard Etté und sein Orchester, refrain by Kurt Mühlhardt. “Blaue Jungs von der Marine.” Marschlied from Korvettenkapitän; label credit “Dr. Kaper / Rotter / Robinson”. Kristall, order no. 3098, n.d. YouTube transfer by Wunschkonzert.",
    "SRC0725": "Austin Egen, accompanied by the Odeon-Tango-Orchester. “Ich weiß ein kleines Café.” Tango; label credits Dr. B. Kaper and Austin Egen, with words by Fritz Rotter. Odeon O-11439 a, matrix Be 9409; issued May 1931. Label filmed in the YouTube upload by Ilja Livschakoff.",
    "SRC0782": "Orchestra Mascotte. “Moonlight at Sanssouci.” Waltz; label credit “Rotter–Kaper”. Parlophone A3436, matrix Be 9615, n.d. Australian pressing, labelled “Made in Australia for Parlophone Co. Ltd.” Disc label photograph and digital transfer published by the Great 78 Project, Internet Archive.",
    "SRC0811": "“Blue Venetian Waters”, attributed to Allan Jones. Audio transfer uploaded by Archiveradio1930 to YouTube; the title describes it as a 1937 broadcast.",
    "SRC0710": "Marek Weber und sein Orchester, refrain credited as Leo Moll. “Signorina aus Brioni.” Tango; label credits Fritz Rotter and Dr. Kaper for music and text. Electrola E.G. 2400, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0712": "Tanzorchester J. Geiger, refrain sung by Hans Rotter. “Du bist verrückt, mein Schatz, du denkst an Liebe.” Lied und foxtrot; label credits music and text to Fritz Rotter and Dr. B. Kaper. Novaphon Electro Record B 4051, made in Austria, n.d.; matrix 2647 identified in Discographie der österreichischen Populärmusik. Flexible disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0718": "Jack Hylton und sein Orchester, refrain sung by Siegfried Arno. “Das verliebte Orchester.” Fox-trot; label credits text and music to Fritz Rotter and Dr. B. Kaper. Electrola E.G. 2259, label number 60-1496; recorded 11 March 1931, issue date not established. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0724": "Karkoff-Orchester mit Refraingesang. “In der Laubenkolonie.” Foxtrot from the sound film In der Laubenkolonie; label credit “(Kaper)”. Derby D.O. 5710 a, marked “Nur für Deutschland”, n.d. Shellac disc, Radiomuseum Hardthausen / Schallarchiv; filmed-label transfer on YouTube.",
    "SRC0715": "“Ich hab’ heut grad Geburtstag.” YouTube audio reference published by Jan van den Belt on 24 June 2011. The upload identifies Theo Mackeben mit seinem Jazz-Orchester and Walter Jurmann as refrain singer.",
    "SRC0727": "“Ich steh im Schnee und wart auf dich.” YouTube audio reference published by Brillantspecial, presented by the uploader as Gloria-Tanz-Orchester mit Refraingesang.",
    "SRC0738": "“Zgaś lampę!” Shimmy. YouTube audio reference published by jurek46pink; the upload identifies Henryk Gold and his ensemble.",
    "SRC0790": "“Du liebst mich nicht mehr.” Slow-fox. YouTube transfer published by Radiomuseum Hardthausen; the uploader identifies Tanz-Orchester Dajos Béla, reports a Berlin recording in 1932 and gives the music credit “Bob Henders”.",
    "SRC0713": "Marek Weber und sein Orchester, with vocal refrain. “Du bist in meinem Leben die erste Sensation.” Tango; label credits Jurmann and Kaper, with words by Fritz Rotter. Electrola E.G. 2508, label number 60-1903. Disc label shown in the YouTube transfer published by Brillantspecial; the uploader identifies the vocalist as John Hendrik.",
    "SRC0719": "Ilja Livschakoff Tanzorchester. “Ein Lied aus meiner Heimat.” Slowfox from Melodie der Liebe. YouTube transfer; the uploader identifies Polydor 24604, matrix 4735 BD VII, and reports a Berlin recording session around May 1932.",
    "SRC0729": "Ted Fio Rito and his orchestra. “Love Song of Tahiti.” Brunswick 7446, matrix C971; recorded 6 May 1935. YouTube transfer published by Croonr1, who identifies the vocals as Muzzy Marcellino with The Debutantes and credits music to Bronislaw Kaper and Walter Jurmann and words to Gus Kahn.",
    "SRC0730": "Jan Kiepura with the Odeon-Künstler-Orchester under Dr. Weissmann. “Ninon”, from Ein Lied für dich; music by Walter Jurmann and Dr. Bronislaw Kaper, words by Fritz Rotter and Ernst Marischka. YouTube transfer published by 78Upm; the upload describes an Odeon red-label issue and gives the year as 1933.",
    "SRC0735": "Bernhard Etté mit seinem Tanz-Orchester, vocal by Wolfgang Schmidt. “Adieu es ist zu schön um wahr zu sein.” Tango by Walter Jurmann, Bronislaw Kaper and Fritz Rotter from Abenteuer am Lido. YouTube transfer published by Radiomuseum Hardthausen; the upload dates the recording to 1933.",
    "SRC0746": "Melody Gents with orchestra. “Wer weint heut’ aus Liebe Tränen?” Slowfox from Ehe mit beschränkter Haftung. YouTube transfer; the uploader identifies Gloria G.O. 10197 b, matrix Bi 412, and gives 1932 in the video title.",
    "SRC0755": "Marek Weber und sein Orchester. “Ganz ohne Liebe wär’ das Leben so bescheiden.” Fox-trot with refrain vocal; music by Walter Jurmann and Bronislaw Kaper, words by Fritz Rotter. Electrola E.G. 2532. YouTube transfer by Underlabelcrack; the uploader reports matrix OD 879-2 and a Berlin recording session around March 1932.",
    "SRC0758": "Bernard Etté und sein Orchester, refrain by Kurt Mühlhardt. “Sagen kleine Mädels ‘nein’.” Waltz from Korvettenkapitän; label credit “Dr. Kaper / Rotter / Robinson”. Kristall, order no. 3098, n.d. YouTube transfer by Wunschkonzert.",
    "SRC0707": "Marek Weber und sein Orchester, refrain sung by Austin Egen. “Tränen weint jede Frau so gern.” Tango. Digital transfer on YouTube; the upload identifies His Master’s Voice / Electrola and gives the year as 1929.",
    "SRC0759": "Orkiestra taneczna. “San Francisco.” Foxtrot. Digital transfer on YouTube; the upload identifies Syrena Record, gives the year as 1937 and credits Bronisław Kaper and Walter Jurmann with music and Emanuel Schlechter with Polish words.",
}


# A conflicting catalogue number must not become a verified disc description.
AUDITED_PRIVATE_UPLOAD_FIELDS = {
    "SRC0728": {
        "researchNote": "The upload gives no label, catalogue or matrix number and does not show the disc. Its title differs slightly from the title used for the linked work. The indexed text of Christian Zwarg’s Parlophon matrix discography lists “I’m Sure, I’m Sure” / “Wer weiß, wer weiß, ob du mich auch liebst” with Barnabás von Géczy and Hans Emmé-Schuhardt, Parlophon B 12471-II, matrix 133049, recorded in Berlin on 18 March 1931. The matching title and performers do not establish the pressing or take used for this upload.",
        "additionalLinks": [
            {
                "label": "Christian Zwarg, Parlophon matrix discography — 133049 (comparison)",
                "url": "https://discography.phonomuseum.at/parlo/parlo133000.pdf#page=10",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0732": {
        "researchNote": "The upload identifies Ina Aristid as Irene Ambrus but gives no label, catalogue or matrix number and does not show the disc. The identity statement remains uploader-supplied metadata. The indexed text of Henner Pfau’s Lexikon der deutschen Tanzmusik lists a Fred Bird recording of the title as HO 4382 but does not name its singers in that entry. The listing does not establish that this is the recording or pressing reproduced in the upload.",
        "additionalLinks": [
            {
                "label": "Henner Pfau, Lexikon der deutschen Tanzmusik, vol. 8 — Fred Bird, HO 4382 (comparison)",
                "url": "https://www.db-thueringen.de/servlets/MCRFileNodeServlet/dbt_derivate_00060580/Pfau_Lexikon_deutschen_Tanzmusik_008.pdf",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0790": {
        "researchNote": "The upload reports a music credit to Bob Henders, a Berlin recording in 1932 and an Odeon first issue, but supplies no catalogue or matrix number. It shows a portrait from a Funk-Almanach rather than the label. Henry König’s Odeon label list assigns Be 9946 to this title and also to the coupled “Heute Nacht oder nie!”. The indexed text of Christian Zwarg’s Odeon matrix discography instead lists Be 9946 for “Heute Nacht oder nie!” and Be 9947 for “Du liebst mich nicht mehr”, the latter on Odeon O-11667 b; it dates both sessions to 10 June 1932 in Berlin. The sources therefore differ on this title’s matrix number; the photographed runout or an independent primary witness has not been examined. Neither the disc number nor the exact session date is assigned to the upload without a verified match. The structured year remains the uploader-reported recording year, not a confirmed issue date. The name Bob Henders in these recording descriptions does not by itself resolve the work’s authorship.",
        "title": "Du liebst mich nicht mehr — Dajos Béla, YouTube",
        "shortCitation": "YouTube, Dajos Béla, “Du liebst mich nicht mehr”",
        "slug": "src0790-youtube-dajos-bela-du-liebst-mich-nicht-mehr",
        "sourceType": "online_audio_source",
        "publication": "YouTube",
        "reliability": "low",
        "fullCitation": "“Du liebst mich nicht mehr.” Slow-fox. YouTube transfer published by Radiomuseum Hardthausen; the uploader identifies Tanz-Orchester Dajos Béla, reports a Berlin recording in 1932 and gives the music credit “Bob Henders”.",
        "date": "1932",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "accessDate": "2026-10-26",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Odeon label list — O-11667 and conflicting Be 9946 entries",
                "url": "http://musiktiteldb.de/Label/Ode_11.html",
                "role": "catalogue_entry"
            },
            {
                "label": "Christian Zwarg, Odeon matrix discography — Be 9946 and Be 9947 (comparison)",
                "url": "https://discography.phonomuseum.at/odeon/odmxBe00250.pdf#page=994",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0713": {
        "sourceType": "recording_discographic_source",
        "title": "Du bist in meinem Leben die erste Sensation — Electrola E.G. 2508",
        "shortCitation": "Electrola E.G. 2508, “Du bist in meinem Leben die erste Sensation”",
        "date": None,
        "dateRole": "recording",
        "dateQualifier": "unknown",
        "reliability": "high",
        "researchNote": "The label displayed in the video identifies the title, Jurmann and Kaper, lyricist Fritz Rotter, Marek Weber und sein Orchester, Electrola E.G. 2508 and the printed number 60-1903. It indicates a vocal refrain but does not name the singer. John Hendrik is named in the upload title, not on the label. An earlier archive note gave matrix E-OD 795 / I and the recording date 17 February 1932, but these details are not established by the displayed label and require independent verification. Henry König’s Electrola list associates E.G. 2508 with other titles; the displayed label is direct evidence for this side, but the discrepancy in the list has not been resolved. The Tangos78rpm entry links to this same upload and is not independent evidence for the transfer.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Electrola label list — conflicting catalogue-number evidence",
                "url": "http://musiktiteldb.de/Label/EMI_EG02.html",
                "role": "catalogue_entry"
            },
            {
                "label": "Tangos78rpm — entry using the same YouTube upload",
                "url": "https://www.tangos78rpm.com/du-bist-in-meinem-leben-die-erste-sensation-electrola-no-e-g-2508/",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0707": {
        "title": "Tränen weint jede Frau so gern — Marek Weber, YouTube",
        "shortCitation": "YouTube, Marek Weber and Austin Egen, “Tränen weint jede Frau so gern”",
        "date": "1929",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "researchNote": "The upload identifies Marek Weber und sein Orchester with Austin Egen, a His Master’s Voice / Electrola issue and the year 1929, but supplies no catalogue or matrix number and does not show the disc label. It does not distinguish recording from issue year. Wolfgang Stanicek’s Austin Egen discography separately lists the title with Weber’s orchestra and Egen singing, matrix BLR 5163-1, dated approximately April 1929; its two entries give different E.G. catalogue numbers, 1247 and 1257. Neither number is assigned to this transfer without further evidence. Nico Dostal’s arrangement credit, Kaper’s music credit and Fritz Rotter’s words credit in the upload are not label transcriptions. The separate Tauber session documented for the same song does not identify this Weber transfer.",
        "sourceType": "online_audio_source",
        "researchNoteType": "discographic_note"
    },
    "SRC0730": {
        "title": "Ninon — Jan Kiepura, YouTube",
        "shortCitation": "YouTube, Jan Kiepura, “Ninon”",
        "date": "1933",
        "dateRole": "issue",
        "dateQualifier": "reported",
        "researchNote": "The upload describes a red-label Odeon issue of 1933 with Jan Kiepura and the Odeon-Künstler-Orchester under Dr. Weissmann, but gives no catalogue or matrix number and does not show the disc label. These remain uploader-supplied issue and credit details. A separate catalogue source documents Kiepura’s Odeon O-4661, matrix Be 10221; without matching label or matrix evidence, that pressing is not assigned to this transfer.",
        "sourceType": "online_audio_source",
        "researchNoteType": "discographic_note"
    },
    "SRC0735": {
        "title": "Adieu, es ist zu schön, um wahr zu sein — Bernhard Etté, YouTube",
        "shortCitation": "YouTube, Bernhard Etté and Wolfgang Schmidt, “Adieu, es ist zu schön, um wahr zu sein”",
        "date": "1933",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "researchNote": "The upload description identifies a 1933 recording by Bernhard Etté mit seinem Tanz-Orchester with Wolfgang Schmidt, issued by Lindström on Gloria in Germany and Odeon elsewhere, but gives no catalogue or matrix number and does not show the disc label. The structured year refers to the uploader-reported recording, not an independently established release date. The separate Alfred Piccaver film performance does not identify this transfer or its carrier.",
        "sourceType": "online_audio_source",
        "researchNoteType": "discographic_note"
    },
    "SRC0738": {
        "title": "Zgaś lampę! — Henryk Gold ensemble, YouTube",
        "shortCitation": "YouTube, Henryk Gold ensemble, “Zgaś lampę!”",
        "date": "1926",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "researchNote": "The upload description dates the recording to 1926, identifies Henryk Gold and his ensemble in an acoustically recorded instrumental Syrena version and associates the composition with the name Bruno Asper. The project researcher identifies the disc as Syrena 17901; this number is not given in the upload, and its label and matrix have not been independently checked. The 1927 Actuelle Record catalogue separately lists ‘Zgaś lampę’ by Br. Asper, with Gold’s orchestra and a vocal refrain, on Actuelle 7061 r; the Katalog Polskich Płyt Gramofonowych also lists this issue. A relationship between the Actuelle and Syrena recordings has not been established. Narodowe Archiwum Cyfrowe catalogues an orchestral recording under reference 3/33/0/1/4266 but names neither conductor nor label; its stated 1908–1914 date is inconsistent with the song’s chronology and is not adopted here. The upload’s recording date remains unverified.",
        "additionalLinks": [
            {
                "label": "Actuelle Record catalogue, 1927 — 7061 r (searchable text)",
                "url": "https://staremelodie.pl/katalogi/actuelle-record_1927.pdf",
                "role": "additional_evidence"
            },
            {
                "label": "Katalog Polskich Płyt Gramofonowych — Actuelle 7061",
                "url": "http://www.kppg.waw.pl/2022/record.php?plyta=57456",
                "role": "additional_evidence"
            },
            {
                "label": "Narodowe Archiwum Cyfrowe — Zgaś lampę, 3/33/0/1/4266",
                "url": "https://www.szukajwarchiwach.gov.pl/ru/web/guest/jednostka/-/jednostka/16593491?refererPlid=20136",
                "role": "additional_evidence"
            }
        ],
        "sourceType": "online_audio_source",
        "researchNoteType": "discographic_note"
    },
    "SRC0759": {
        "title": "San Francisco — Polish-language recording, YouTube",
        "shortCitation": "YouTube, “San Francisco” — Polish-language recording",
        "date": "1937",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "researchNote": "The upload identifies an unnamed dance orchestra and a Syrena Record issue, gives the year as 1937 and attributes the Polish words to Emanuel Schlechter. It supplies no catalogue or matrix number, does not show the disc label and does not distinguish recording from issue year. These details remain uploader-supplied, not a verified description of a historical pressing.",
        "sourceType": "online_audio_source",
        "researchNoteType": "discographic_note"
    },
    "SRC0731": {
        "date": "1932",
        "dateRole": "recording",
        "dateQualifier": "reported",
        "fullCitation": "Dolly Haas with a chamber orchestra directed by Hans Sommer. “’S wird schon wieder besser.” YouTube transfer published by Marconiphone; the upload identifies His Master’s Voice E.G. 2481, matrix 60-1853, credits the music to Jurmann and Kaper, associates the song with Liebe mit Bewährungsfrist and dates the recording to Berlin, 1932.",
        "researchNote": "The catalogue and matrix numbers, performers, film association, music credits and recording year are supplied by the upload description; the disc label is not shown. No independent label or session record has been matched to this transfer. The source retains the uploader’s specific disc identification as reported, not verified, and 1932 is not treated as an established issue date.",
        "researchNoteType": "discographic_note"
    }
}


# Individually checked catalogue and reissue chronology; no session date is inferred
# from a film year, a file name or the first release of a later compilation.
VERIFIED_RECORDING_CHRONOLOGY: dict[str, dict[str, Any]] = {
    "SRC0005": {
        "shortCitation": "Electrola E.G. 2392, “Spiel’ mir auf der Balalaika einen russischen Tango”",
        "fullCitation": "Marek Weber und sein Orchester, refrain by Leo Moll. “Spiel’ mir auf der Balalaika einen russischen Tango.” Tango; label credits Dr. B. Kaper and Fritz Rotter. Electrola E.G. 2392, label number 60-1717; issued October 1931. Disc label shown in the YouTube transfer published by Grammophonics – 78Upm.",
        "date": "1931-10",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The displayed label identifies Marek Weber und sein Orchester, refrain singer Leo Moll, Electrola E.G. 2392 and number 60-1717. Henry König’s Electrola label list supplies matrix “00499-1”, a Berlin session on 18 August 1931 and release in October 1931, citing Discographie der deutschen Tanzmusik, vol. 2; it also lists HMV AM 3741. The structured date describes the catalogue issue, not the session or manufacture of this copy. The earlier archive caption’s 1932 was incorrect. No Wiener Boheme-Verlag publisher credit appears on the displayed label.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Electrola label list — catalogue, session and issue data",
                "url": "http://musiktiteldb.de/Label/EMI_EG02.html",
                "role": "catalogue_entry"
            },
            {
                "label": "YouTube transfer — displayed Electrola E.G. 2392 label",
                "url": "https://i.ytimg.com/vi/Oq4sWv9khw4/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ],
        "contributionIds": [
            "CON-S045-C-P009",
            "CON-S045-CON-P165",
            "CON-S045-L-P020",
            "CON-S045-LAB-ORG126",
            "CON-S045-P-ORG119",
            "CON-S045-P-P166"
        ]
    },
    "SRC0006": {
        "shortCitation": "Victor 25029, “You’re All I Need”",
        "fullCitation": "Eddy Duchin and His Orchestra, vocal by Lew Sherwood. “You’re All I Need.” Words by Gus Kahn; music by Bronisław Kaper and Walter Jurmann. Victor 25029, catalogued matrix BS-89700-1; recorded in New York, 29 April 1935; issued 8 May 1935. Digital transfer published by The78Prof on YouTube.",
        "date": "1935-05-08",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "John R. Bolig, The Victor Black Label Discography: Victor 25000, 26000, 27000 Series (2017), printed p. 5 (PDF p. 20), lists Victor 25029, BS-89700-1, Eddy Duchin and Lew Sherwood, the session on 29 April 1935 at New York studio 2, and release on 8 May 1935. The complete PDF supplied by the American Discography Project, UCSB Library, was checked; the DAHR website itself was unavailable during this review. The upload independently names Victor 25029 and the session date but displays a stylized title card, not an inspectable runout. The catalogued master and issue chronology are documented; the particular transferred copy and take are not independently established. This record does not document the publisher of the printed sheet music.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "John R. Bolig, The Victor Black Label Discography (2017), p. 5 — Victor 25029",
                "url": "https://adp-assets.library.ucsb.edu/VictorBlackLabelDiscography_v5.pdf#page=20",
                "role": "additional_evidence"
            }
        ],
        "contributionIds": [
            "CON-S119-C-P009",
            "CON-S119-C-P077",
            "CON-S119-L-P025",
            "CON-S119-P-P133"
        ]
    },
    "SRC0708": {
        "shortCitation": "Electrola E.G. 2271, “Du lieber Geiger, spiel’ einen Tango für mich”",
        "fullCitation": "Marek Weber und sein Orchester. “Du lieber Geiger, spiel’ einen Tango für mich.” Tango; label credits Dr. Kaper and German, with words by Fritz Rotter. Electrola E.G. 2271, label number 60-1520; issued June 1931. Disc label shown in the YouTube transfer published by 78rpm Musik.",
        "date": "1931-06",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The displayed label reads “Tanz-Orchester mit Refraingesang”, identifies Marek Weber und sein Orchester and gives E.G. 2271 and 60-1520. The earlier statement that no label was shown was incorrect. Henry König’s Electrola label list supplies matrix OD267-1, a session at the Berlin Electrola studio on 24 March 1931 and release in June 1931, citing Discographie der deutschen Tanzmusik, p. 2526. The list marks this side “Instr.”, but also uses that designation elsewhere alongside an explicitly credited vocal refrain; it does not by itself establish that this recording is purely instrumental. No refrain singer is identified here. The structured date describes the catalogue issue, not a session or the manufacture of the photographed copy; the catalogued take is not confirmed from the visible runout.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Henry König, Electrola label list — catalogue, session and issue data",
                "url": "http://musiktiteldb.de/Label/EMI_EG02.html",
                "role": "catalogue_entry"
            },
            {
                "label": "YouTube transfer — E.G. 2271 label and its refrain-vocal wording",
                "url": "https://i.ytimg.com/vi/WuLkSvYs1qA/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0743": {
        "shortCitation": "Electrola EG 2135, “Ach, Otto, Otto…!”",
        "fullCitation": "Marek Weber und sein Orchester, refrain by Siegfried Arno. “Ach, Otto, Otto…!” Foxtrot. Electrola EG 2135 A, matrix BD 9264-2; issued January 1931. Discographic entry in Henry König’s Electrola label list, citing Discographie der deutschen Kleinkunst, vol. 1, p. 27.",
        "date": "1931-01",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "accessDate": "2026-10-26",
        "researchNote": "The primary link leads directly to Henry König’s Electrola label list. Its EG 2135 A entry names Marek Weber and Siegfried Arno, matrix BD 9264-2, duration 3:12, the Beethoven-Saal in Berlin, release in January 1931 and the alternative issue HMV AM 3450. It cites Discographie der deutschen Kleinkunst, vol. 1, p. 27. The session field supplies a venue but no recording date; January 1931 is therefore an issue month, not a session date. The corresponding listening reference does not independently establish the pressing or take reproduced.",
        "researchNoteType": "discographic_note"
    },
    "SRC0748": {
        "title": "Cosi Cosa — RCA Victor 4381-B",
        "shortCitation": "RCA Victor 4381-B, “Cosi Cosa”",
        "publication": "RCA Victor",
        "fullCitation": "Allan Jones, tenor, with orchestra conducted by Nathaniel Shilkret. “Cosi Cosa”, from Everybody Sing; label credit “Washington–Kaper–Jurmann”. RCA Victor Red Seal 4381-B, made in U.S.A., n.d. Disc label shown in the YouTube transfer.",
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "accessDate": "2026-10-26",
        "reliability": "high",
        "sourceStatus": "verified",
        "researchNote": "The transfer shows a readable red RCA Victor label, numbered 4381-B, naming Allan Jones and Nathaniel Shilkret, the film Everybody Sing and the Washington–Kaper–Jurmann credit. The earlier statement that no label was shown was incorrect. The uploader gives 13 January 1938 as the recording date, but that claim does not establish the issue or manufacture date of this pressing; no date is printed on the label, so the structured issue date remains unknown. SRC0784 documents a different physical issue, British HMV B.8724; neither the same master nor a particular take is inferred solely from these labels. This source is retained as evidence for the American RCA Victor issue, without restoring a second listening Media.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "YouTube transfer — displayed U.S. RCA Victor Red Seal 4381-B label",
                "url": "https://i.ytimg.com/vi/tfZbfbB192E/maxresdefault.jpg",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0300": {
        "researchNote": "The BnF publication statement gives [1934], explicitly reconstructed from Répertoire phonographique, 3e supplément annuel 1934. This is a catalogue-supplied issue date, not a session date or a date transcribed from the photographed disc. The older encoded year 1932 remains in UNIMARC field 100; the explicit publication statement in field 210 and its supporting note in field 306 are followed here. The catalogue assigns Kaper the role Direction d’orchestre. The title calls him “compositeur”, but supplies no work-level Kaper–Jurmann composer statement or Poterat lyricist credit. Those authorship credits rest on separate sources. The two matrix numbers are listed together, without an explicit title-by-title assignment.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "sourceType": "sound_recording_catalogue",
        "dateDisplay": "[1934]",
        "fullCitation": "Henri Garat, vocal; orchestra conducted by Bronisław Kaper. “À Paris, tiguidiguidi” / “Le plus petit baiser,” from the film Une femme au volant. [Paris]: [Nouveau Disque Salabert], [1934]. 1 disc: 78 rpm, 25 cm. Commercial reference Salabert 3382; matrices S.S. 1727 and S.S. 1728. Bibliothèque nationale de France, Catalogue général, notice no. FRBNF38020911, ARK ark:/12148/cb380209111."
    },
    "SRC0714": {
        "date": "2000",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "fullCitation": "The Jack Hylton Orchestra, directed by Jack Hylton. “Herr Lehmann, Herr Lehmann, Was Macht Die Frau Gemahlin In Marienbad?” On Hot Hylton 1926–1930. Retrieval RTR 79024, CD compilation, first issued 2000; distributed by Challenge Records International. YouTube art track supplied by The Orchard Enterprises and published 10 February 2015.",
        "researchNote": "The date identifies the compilation’s first issue in 2000, not its digital publication or a historical recording session. Challenge Records identifies the format as CD, states “First release in 2000” and separately lists 21 November 2005 as the release date of its catalogue product. The YouTube access copy was published on 10 February 2015. Digital album metadata lists Jack Jackson, Philippe Brun and Leo Vauchant alongside Hylton and his orchestra across the track list; this does not by itself establish each musician’s participation in this particular recording. The reissue metadata cited here does not identify the label, catalogue number or matrix of the original disc.",
        "researchNoteType": "discographic_note",
        "additionalLinks": [
            {
                "label": "Challenge Records — Hot Hylton, Retrieval RTR 79024",
                "url": "https://www.challengerecords.com/products/1182852218",
                "role": "catalogue_entry"
            },
            {
                "label": "Presto Music — compilation track list and digital performer metadata",
                "url": "https://www.prestomusic.com/jazz/products/8057966--hot-hylton-1926-1930",
                "role": "additional_evidence"
            }
        ]
    },
    "SRC0754": {
        "date": "1932",
        "dateRole": "issue",
        "dateQualifier": "uncertain",
        "researchNote": "The uploader dates the issue to 1932 and associates the side with Hochzeitsreise zu dritt. The filmed label directly confirms Odeon O-11768 b, matrix Be 10147, Dajos Béla, Fred Lustig and the Kaper–Jurmann–Marischka credits, but carries no year. The Odeon label list gives 1933 in its general year column and its separate release-date column is empty. The structured date retains the uploader’s 1932 as disputed, not confirmed: the catalogue’s 1933 does not by itself establish a precise issue or session date. The examined label does not name Monopol-Liederverlag; that publisher credit rests on a separate printed source.",
        "researchNoteType": "date_assessment",
        "additionalLinks": [
            {
                "label": "Odeon label list — O-11768 B, matrix Be 10147",
                "url": "http://musiktiteldb.de/Label/Ode_11.html",
                "role": "catalogue_entry"
            }
        ]
    },
    "SRC0801": {
        "dateRole": "issue",
        "dateQualifier": "unknown",
        "researchNote": "The BnF publication statement is “S.l. : s.n., s.d.” and supplies no issue year. The film’s 1934 release does not establish the disc’s release date. The Internet Archive collection associates DF 1622 with 1934 without distinguishing recording from issue; the specialist discography Tino Rossi – Le Site instead places the issue in January 1935. No year is entered as a confirmed or inferred BnF issue date. The catalogue lists matrices CL 5068 and CL 5093 but does not assign each matrix to a title in the displayed metadata, so no side-level matrix assignment is inferred here.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-26",
        "additionalLinks": [
            {
                "label": "Tino Rossi – Le Site — DF 1622 issue chronology",
                "url": "https://www.tinorossi.fr/discographie-78t-partie-1/",
                "role": "catalogue_entry"
            }
        ],
        "sourceType": "sound_recording_catalogue",
        "title": "Les nuits moscovites / On n’aime qu’une fois — Columbia DF 1622",
        "fullCitation": "Tino Rossi, voice, with Orchestre de Tango Rafaelo. “Les nuits moscovites,” sung waltz, and “On n’aime qu’une fois,” sung tango, from Les nuits moscovites; music by Bronisław Kaper and Walter Jurmann. Columbia DF 1622, matrices CL 5068 and CL 5093. One 25 cm 78 rpm disc. Bibliothèque nationale de France, Catalogue général, notice FRBNF37826068, ARK ark:/12148/cb378260686."
    },
    "SRC0802": {
        "researchNote": "The BnF catalogue supplies only the decade as [193.]. The structured year 1934 remains supplied and uncertain, not transcribed from the catalogue. The Internet Archive collection lists DF 1606 under 1934 without distinguishing recording from issue; the specialist discography Tino Rossi – Le Site places the issue in November 1934. The BnF catalogue lists matrices CL 5022 and CL 5038 without assigning them to individual titles in the displayed metadata. The spelling “Jurmann-Kaber” and the surname-only “Lelievre” are catalogue transcriptions, not newly examined label readings. The record supplies no forename for Lelievre and does not resolve the father–son identity question.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-26",
        "additionalLinks": [
            {
                "label": "Tino Rossi – Le Site — DF 1606 issue chronology",
                "url": "https://www.tinorossi.fr/discographie-78t-partie-1/",
                "role": "catalogue_entry"
            }
        ],
        "sourceType": "sound_recording_catalogue",
        "title": "Vivons l’amour, vivons la vie / Un baiser de femme sous un ciel de feu — Columbia DF 1606",
        "fullCitation": "Tino Rossi, voice. “Vivons l’amour, vivons la vie”, with orchestra conducted by Pierre Chagnon / “Un baiser de femme sous un ciel de feu”, with orchestra conducted by Marcel Cariven; both from Parade de France. The catalogue transcribes “Jurmann-Kaber, paroles de Varna, Lelievre & Marc-Cab”. [S.l.]: [s.n.], [193.]. Columbia DF 1606, matrices CL 5022 and CL 5038. One 25 cm 78 rpm disc. Bibliothèque nationale de France, Catalogue général, FRBNF37826058, ARK ark:/12148/cb37826058w."
    },
    "SRC0805": {
        "date": "1934",
        "dateRole": "issue",
        "dateQualifier": "confirmed",
        "researchNote": "The BnF catalogue supplies [1934] as the issue date, reconstructed from Répertoire phonographique, 3e supplément, 1934. This is a catalogue-supported issue year, not a recording-session date or a date transcribed from the label. The record therefore retains the bracketed display while distinguishing the basis of the dating. The catalogue lists matrices CL 5023 and CL 5039 together without an explicit title-by-title assignment. It names Rossi, Chagnon and Cariven but supplies no Kaper–Jurmann composer statement. The other title is retained in the bibliographic description; no additional Kaper work is inferred merely because it appears on the same disc.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-26",
        "sourceType": "sound_recording_catalogue",
        "title": "Si je n’écoutais que mon cœur / C’est ton amour — Columbia DF 1610",
        "fullCitation": "Tino Rossi, voice. “Si je n’écoutais que mon cœur”, from Nous ne sommes plus des enfants, with orchestra conducted by Pierre Chagnon / “C’est ton amour”, from Parade de France, with orchestra conducted by Marcel Cariven. Columbia DF 1610, matrices CL 5023 and CL 5039. One 25 cm 78 rpm disc. France: Columbia Graphophone, [1934]. Bibliothèque nationale de France, Catalogue général, FRBNF37826061, ARK ark:/12148/cb37826061s."
    },
    "SRC0800": {
        "title": "Tino Rossi — Nuits moscovites — Internet Archive",
        "shortCitation": "Internet Archive, Tino Rossi, “Nuits moscovites”",
        "fullCitation": "Tino Rossi. “Nuits moscovites.” Audio transfer in Tino Rossi Collection 1933–1939. The Popular Jazz Archive, Internet Archive.",
        "date": "1934",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "researchNote": "The collection description associates this file with Columbia DF 1622; 1934 appears in the file name and collection disc list. The uploader does not distinguish the recording year from the issue year or supply a recording-session date, so 1934 is retained as a reported year for the described recording, not a confirmed session date. BnF independently catalogues the same title, singer and disc with Orchestre de Tango Rafaelo. BnF supplies no issue year; the specialist discography Tino Rossi – Le Site places DF 1622 in January 1935, which must not be confused with a recording year. The Internet Archive file is used as the external access copy.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-25"
    },
    "SRC0803": {
        "title": "Tino Rossi — Vivons l’amour, vivons la vie — Internet Archive",
        "shortCitation": "Internet Archive, Tino Rossi, “Vivons l’amour, vivons la vie”",
        "fullCitation": "Tino Rossi. “Vivons l’amour, vivons la vie.” Audio transfer in Tino Rossi Collection 1933–1939. The Popular Jazz Archive, Internet Archive.",
        "date": "1934",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "researchNote": "The collection description associates this file with Columbia DF 1606; 1934 appears in the file name and collection disc list. The uploader does not distinguish the recording year from the issue year or supply a recording-session date, so 1934 is retained as a reported year for the described recording, not a confirmed session date. BnF independently catalogues the disc but dates it only to the 1930s. The Internet Archive file is used as the external access copy.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-25"
    },
    "SRC0804": {
        "title": "Tino Rossi — Un baiser de femme sous un ciel de feu — Internet Archive",
        "shortCitation": "Internet Archive, Tino Rossi, “Un baiser de femme sous un ciel de feu”",
        "fullCitation": "Tino Rossi. “Un baiser de femme sous un ciel de feu.” Audio transfer in Tino Rossi Collection 1933–1939. The Popular Jazz Archive, Internet Archive.",
        "date": "1934",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "researchNote": "The collection description associates this file with Columbia DF 1606; 1934 appears in the file name and collection disc list. The uploader does not distinguish the recording year from the issue year or supply a recording-session date, so 1934 is retained as a reported year for the described recording, not a confirmed session date. BnF independently catalogues the disc but dates it only to the 1930s. The Internet Archive file is used as the external access copy.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-25"
    },
    "SRC0806": {
        "title": "Tino Rossi — C’est ton amour — Internet Archive",
        "shortCitation": "Internet Archive, Tino Rossi, “C’est ton amour”",
        "fullCitation": "Tino Rossi. “C’est ton amour.” Audio transfer in Tino Rossi Collection 1933–1939. The Popular Jazz Archive, Internet Archive.",
        "date": "1934",
        "dateRole": "described_item",
        "dateQualifier": "reported",
        "researchNote": "The collection description associates this file with Columbia DF 1610; 1934 appears in the file name and collection disc list. The uploader does not distinguish the recording year from the issue year or supply a recording-session date, so 1934 is retained as a reported year for the described recording, not a confirmed session date. BnF independently catalogues the disc and supplies [1934] as its issue year, not its recording-session date. The Internet Archive file is used as the external access copy.",
        "researchNoteType": "discographic_note",
        "accessDate": "2026-10-25"
    }
}

VERIFIED_RECORDING_FIELD_REMOVALS: dict[str, list[str]] = {
    "SRC0583": [
        "accessUrl"
    ],
    "SRC0741": [
        "date",
        "dateEnd",
        "dateDisplay"
    ],
    "SRC0742": [
        "date",
        "dateEnd",
        "dateDisplay"
    ],
    "SRC0829": [
        "date",
        "dateDisplay"
    ],
    "SRC0002": [
        "date",
        "dateDisplay"
    ],
    "SRC0493": [
        "date",
        "dateDisplay"
    ],
    "SRC0553": [
        "date",
        "dateDisplay"
    ],
    "SRC0748": [
        "date",
        "dateDisplay"
    ],
    "SRC0801": [
        "date",
        "dateDisplay"
    ]
}


PRIVATE_UPLOAD_FIELD_REMOVALS: dict[str, list[str]] = {
    "SRC0707": [
        "publication"
    ],
    "SRC0730": [
        "publication"
    ],
    "SRC0735": [
        "publication"
    ],
    "SRC0738": [
        "publication"
    ],
    "SRC0759": [
        "publication"
    ]
}


# Corrections grounded in labels visible in the linked transfers.
REVIEWED_SHOWN_LABEL_FIELDS = {
    "SRC0719": {
        "shortCitation": "Polydor 24604, “Une chanson de mon pays”",
        "title": "Une chanson de mon pays — Polydor 24604",
        "fullCitation": "Ilja Livschakoff et son Orchestre. “Une chanson de mon pays.” Slowfox from Mélodie d’amour; label credit “Kaper–Jurmann–Rotter”. Polydor 24604, label number A 24604. Disc label shown in the YouTube transfer published by Ilja Livschakoff.",
        "creator": "Ilja Livschakoff et son Orchestre",
        "accessDate": "2026-11-02",
        "reliability": "high",
        "researchNote": "The label shown identifies the French title “Une chanson de mon pays”, the film Mélodie d’amour, Ilja Livschakoff et son Orchestre, Polydor 24604 and the printed number A 24604. The uploader gives the German title “Ein Lied aus meiner Heimat”, matrix 4735 BD VII and a Berlin session around May 1932. The matrix and approximate recording date are not visible on the label; the date is not an established issue date. The separate Rosvaenge/Livschakoff master 4733 ½ BD is not evidence for this transfer’s matrix."
    },
    "SRC0727": {
        "shortCitation": "Gloria G-10027 a, “Ich steh im Schnee und wart auf dich”",
        "title": "Ich steh im Schnee und wart auf dich — Gloria G-10027 a",
        "fullCitation": "Gloria-Tanz-Orchester mit Refraingesang. “Ich steh im Schnee und wart auf dich.” Fox-trot; label credit “Kaper–Rotter–Robinson”. Gloria, Bestell-Nr. G-10027 a, marked “Nur für Deutschland”. Disc label shown in the YouTube transfer published by Brillantspecial.",
        "sourceType": "recording_discographic_source",
        "publication": "Gloria",
        "accessDate": "2026-11-02",
        "reliability": "high",
        "researchNote": "The displayed label identifies Gloria G-10027 a, the Gloria-Tanz-Orchester with vocal refrain and the credit “Kaper–Rotter–Robinson”. It does not name the singer or conductor. The upload identifies John Hendrik and Otto Dobrindt and gives 30 January 1931 as the recording date; those details are not established by the label. No matrix number is legible on the displayed label."
    },
    "SRC0730": {
        "shortCitation": "Odeon O-4707 b, Jan Kiepura, “Ninon”",
        "title": "Ninon — Jan Kiepura, Odeon O-4707 b",
        "fullCitation": "Jan Kiepura with the Odeon-Künstler-Orchester, directed by Dr. Weissmann. “Ninon”, from Ein Lied für dich; label credits music to B. Kaper and Walter Jurmann and words to Fritz Rotter and Ernst Marischka. Odeon O-4707 b, printed matrix Be 10221. Disc label shown in the YouTube transfer published by 78Upm.",
        "sourceType": "recording_discographic_source",
        "publication": "Odeon",
        "accessDate": "2026-11-02",
        "reliability": "high",
        "researchNote": "The displayed label identifies Odeon O-4707 b, matrix Be 10221, Jan Kiepura and the Odeon-Künstler-Orchester under Dr. Weissmann. The label does not specify a take or an issue date. The year 1933 remains the uploader’s description. A separate DNB entry documents Odeon O-4661, matrix Be 10221-4; the common base matrix does not establish which take is heard in this transfer."
    },
    "SRC0735": {
        "shortCitation": "Odeon A 169240 a, Bernhard Etté, “Adieu, es ist zu schön, um wahr zu sein”",
        "title": "Adieu, es ist zu schön, um wahr zu sein — Odeon A 169240 a",
        "fullCitation": "Bernhard Etté mit seinem Tanz-Orchester, vocal by Wolfgang Schmidt. “Adieu, es ist zu schön, um wahr zu sein.” Tango from Abenteuer am Lido; label credits music to Jurmann and Kaper and words to Fritz Rotter. Odeon A 169240 a, printed matrix Bi 1641. Disc label shown in the YouTube transfer published by Radiomuseum Hardthausen.",
        "sourceType": "recording_discographic_source",
        "publication": "Odeon",
        "accessDate": "2026-11-02",
        "reliability": "high",
        "researchNote": "The displayed label is Odeon A 169240 a, with matrix Bi 1641, Bernhard Etté’s dance orchestra and Wolfgang Schmidt. The upload describes a 1933 Lindström recording issued on Gloria in Germany and Odeon abroad; the displayed copy itself bears an Odeon label. The year remains the uploader-reported recording year, not an independently established issue date. The label does not establish a take or the relationship between particular Gloria and Odeon pressings.",
        "organizationIds": [
            "ORG093",
            "ORG121",
            "ORG150"
        ]
    },
    "SRC0746": {
        "fullCitation": "Melody Gents, modernes Schlager-Quartett mit Orchester. “Wer weint heut’ aus Liebe Tränen?” Slowfox from Ehe mit beschränkter Haftung; label credits music to Dr. B. Kaper and W. Jurmann, arrangement to Rud. Goehr and words to Fritz Rotter. Gloria G.O. 10197 b, printed matrix Bi 412. Disc label shown in the YouTube transfer published by Ilja Livschakoff.",
        "accessDate": "2026-11-02",
        "reliability": "high",
        "researchNote": "The displayed Gloria label identifies G.O. 10197 b, matrix Bi 412, the Melody Gents with orchestra, the composers, lyricist and arranger “Rud. Goehr”. The year 1932 appears in the video title without specifying a recording or issue date; it remains a reported date of the described item. The label does not identify a recording session or a take."
    }
}


def private_upload_semantic_errors(source: dict[str, Any]) -> list[str]:
    """Validate reviewed access/issue distinctions, not guessed text patterns.

    A catalogue number alone is not proof of identification, and a printed
    discography need not have one in its short citation.  Only individually
    reviewed records are constrained here; new cases require evidence review.
    """
    source_id = str(source.get("id", ""))
    expected = {**AUDITED_PRIVATE_UPLOAD_FIELDS.get(source_id, {}), **REVIEWED_SHOWN_LABEL_FIELDS.get(source_id, {})}
    errors = []
    for field in ("sourceType", "date", "dateRole", "dateQualifier"):
        if field in expected and source.get(field) != expected[field]:
            errors.append(
                f"reviewed upload evidence requires {field}={expected[field]!r}, "
                f"not {source.get(field)!r}"
            )
    for field in PRIVATE_UPLOAD_FIELD_REMOVALS.get(source_id, []):
        if field in source and field not in REVIEWED_SHOWN_LABEL_FIELDS.get(source_id, {}):
            errors.append(
                f"unverified historical {field} belongs in the upload note, "
                "not in the access source's publication metadata"
            )
    return errors


def recording_hostname(source: dict[str, Any]) -> str:
    url = str(source.get("primaryUrl") or source.get("url") or "").strip()
    return urlparse(url).netloc.casefold()


def normalize_recording_source(source: dict[str, Any]) -> None:
    """Normalize one recording source in place."""
    source_id = str(source.get("id", ""))
    source.update(VERIFIED_RECORDING_CHRONOLOGY.get(source_id, {}))
    for field in VERIFIED_RECORDING_FIELD_REMOVALS.get(source_id, []):
        source.pop(field, None)
    if source_id in {"SRC0707", "SRC0759", "SRC0719", "SRC0729", "SRC0730", "SRC0735", "SRC0746", "SRC0755", "SRC0758"}:
        source["dateQualifier"] = "reported"
    source.update(AUDITED_PRIVATE_UPLOAD_FIELDS.get(source_id, {}))
    for field in PRIVATE_UPLOAD_FIELD_REMOVALS.get(source_id, []):
        source.pop(field, None)
    citation = AUDITED_RECORDING_CITATIONS.get(source_id)
    if citation:
        source["fullCitation"] = citation
    source.update(REVIEWED_SHOWN_LABEL_FIELDS.get(source_id, {}))
    is_audited_digital_audio = source_id in AUDITED_DIGITAL_AUDIO_FIELDS
    if (
        source.get("sourceType") != "recording_discographic_source"
        and not is_audited_digital_audio
        and source_id not in RECORDING_FIELDS
        and source_id not in REVIEWED_RECORDING_CATALOGUES
    ):
        return

    if source.get("accessDate"):
        source["fullCitation"] = strip_redundant_access_statement(
            source.get("fullCitation")
        )

    fields = RECORDING_FIELDS.get(source_id)
    if fields:
        source.update(fields)

    digital_fields = AUDITED_DIGITAL_AUDIO_FIELDS.get(source_id)
    if digital_fields:
        source.update(digital_fields)

    source.update(REVIEWED_SHOWN_LABEL_FIELDS.get(source_id, {}))

    organization = RECORDING_ORGANIZATION_BY_HOST.get(recording_hostname(source))
    if organization:
        source["organizationIds"] = sorted(
            set(source.get("organizationIds", [])) | {organization}
        )
    if source_id in REVIEWED_RECORDING_CATALOGUES:
        source["sourceType"] = "sound_recording_catalogue"
