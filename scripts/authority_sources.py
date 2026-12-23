#!/usr/bin/env python3
"""Canonical normalization rules for authority-record sources."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from filmographic_sources import strip_redundant_access_statement


AUTHORITY_REPOSITORY_BY_HOST = {
    "catalogue.bnf.fr": "Bibliothèque nationale de France (BnF)",
    "data.bnf.fr": "Bibliothèque nationale de France (BnF)",
    "dbn.bn.org.pl": "Biblioteka Narodowa (Deskryptory BN)",
    "d-nb.info": "Deutsche Nationalbibliothek (GND)",
    "id.loc.gov": "Library of Congress (LCNAF)",
    "isni.org": "ISNI International Agency",
    "www.isni.org": "ISNI International Agency",
}

AUTHORITY_ORGANIZATION_BY_HOST = {
    "catalogue.bnf.fr": "ORG062",
    "data.bnf.fr": "ORG062",
    "dbn.bn.org.pl": "ORG063",
    "d-nb.info": "ORG074",
    "id.loc.gov": "ORG066",
}

# Multi-agency records use the primary URL to select the public repository,
# while these additional links preserve every authority file actually cited.
# ISNI is intentionally not represented by an Organization card: SRC0623 is
# the only ISNI-led source in this collection and the registry remains fully
# identified in the structured source metadata.
AUTHORITY_EXTRA_ORGANIZATIONS = {
    "SRC0628": ("ORG066",),
    "SRC0817": ("ORG066", "ORG074"),
    "SRC0847": ("ORG074",),
}

# Authority records do not all make the same assertion.  Most describe the
# accepted identity of a Person, but one describes a Work, one records only a
# candidate identification and one controls a pseudonym separately.  Keeping
# this distinction in the Source record lets the exporter, validator and UI
# follow the evidence instead of relying on hidden ID exceptions.
AUTHORITY_SOURCE_SEMANTICS = {
    "SRC0532": ("work", None),
    "SRC0632": ("person", "candidate"),
    "SRC0686": ("person", "alternate"),
    # The heading is for the printed name, and the Library of Congress does not
    # say who stands behind it; the identification with Rotter is the archive's.
    "SRC0892": ("person", "candidate"),
}

# An authority record can document a person, a work or a corporate body. The
# third was missing while 86 Organizations carried register identifiers and
# none could cite the register that documents them.
# What an authority record documents, and the link field that names it. An
# authority source always carries the register's own organization, added by
# host below, so the subject is what the record is *about*, not what it links.
AUTHORITY_SUBJECT_LINK_FIELDS = {
    "person": "personIds",
    "work": "workIds",
    "organization": "organizationIds",
}
AUTHORITY_SUBJECTS = set(AUTHORITY_SUBJECT_LINK_FIELDS)
IDENTITY_RELATIONS = {"same", "alternate", "candidate"}

AUTHORITY_FIELDS: dict[str, dict[str, Any]] = {
    "SRC0532": {
        "shortCitation": "BnF, “Coup de feu à l’aube (film),” FRBNF14664260",
        "fullCitation": (
            "Bibliothèque nationale de France. “Coup de feu à l’aube (film).” "
            "Notice de titre conventionnel, FRBNF14664260, "
            "ark:/12148/cb14664260c."
        ),
        "researchNote": (
            "The record identifies the film as a French-German production directed "
            "by Serge de Poligny, filmed in 1932 and released in France on 17 "
            "August 1932."
        ),
        "researchNoteType": "evidence_note",
    },
    "SRC0548": {
        "shortCitation": "GND, “Gilbert, Robert,” 128793481",
        "fullCitation": (
            "Deutsche Nationalbibliothek. “Gilbert, Robert.” Gemeinsame "
            "Normdatei, GND 128793481. Record modified 14 April 2026."
        ),
        "researchNote": (
            "The record gives the preferred name Robert Gilbert, birth on 29 September 1899 and death on 20 March 1978, and links VIAF 61733693, ISNI 0000 0001 0907 8267 and Library of Congress n83134785."
        ),
        "researchNoteType": "authority_note",
    },
    "SRC0549": {
        "shortCitation": (
            "BnF, authority record “Mauprey, Didier (18..?-1944),” "
            "FRBNF16515781"
        ),
        "fullCitation": (
            "Bibliothèque nationale de France. Notice de personne “Mauprey, "
            "Didier (18..?-1944)”, FRBNF16515781, "
            "ark:/12148/cb165157811."
        ),
        "researchNote": (
            "The notice identifies Didier Mauprey as an author-composer, "
            "records the name as a pseudonym of Didier Bloch, and gives his "
            "death date as 23 December 1944."
        ),
        "researchNoteType": "authority_note",
    },
    "SRC0588": {
        "shortCitation": "BnF, authority record “Marc-Cab (1901–1978)”",
        "fullCitation": (
            "Bibliothèque nationale de France. “Marc-Cab (1901–1978).” "
            "data.bnf.fr, ark:/12148/cb11914372q."
        ),
        "researchNote": (
            "Marc-Cab was a pseudonym. The BnF’s records for La belle de Cadix and La belle Arabelle credit the lyrics to Marcel Cabridens."
        ),
        "researchNoteType": "authority_note",
    },
    "SRC0623": {
        "shortCitation": "ISNI, Andrzej Włast, 0000 0000 7143 777X",
        "fullCitation": (
            "ISNI International Agency. “Włast, Andrzej.” "
            "ISNI 0000 0000 7143 777X."
        ),
        "researchNote": (
            "The record gives the forms Włast; Włast, A.; and Włast, Andrzej, and links them with Gustaw Baumritter and Willy as names of the same person. ISNI, VIAF and the Library of Congress give 1895 as the year of birth, which is followed here; the GND (1203212704) and Wikidata give 17 March 1885."
        ),
        "researchNoteType": "date_assessment",
    },
    "SRC0626": {
        "shortCitation": "BnF, authority record “Georges Rey (1908–2011)”",
        "fullCitation": (
            "Bibliothèque nationale de France. Notice de personne “Rey, Georges "
            "(1908–2011)”, FRBNF16974300, ark:/12148/cb16974300s."
        ),
        "researchNote": (
            "The notice gives 27 May 1908 in Papeete, Tahiti, and 6 January 2011 in "
            "Bazas, Gironde. It describes Rey as a Tahitian composer, singer and "
            "musician and records Tihoti-Ré and Tihoti-Re as pseudonymous forms. "
            "Its cited sources include the Pathé disc of “O chant d’amour de "
            "Tahiti !” and Claude Lestrade’s 1992 article in the Journal de la "
            "Société des océanistes."
        ),
        "researchNoteType": "authority_note",
    },
    "SRC0627": {
        "shortCitation": "GND, authority record “Mann, Paul,” 133442284",
        "fullCitation": (
            "Deutsche Nationalbibliothek. “Mann, Paul.” Gemeinsame Normdatei, "
            "GND 133442284."
        ),
        "researchNote": (
            "The GND gives his birth in Vienna on 3 October 1910 and his death in New York on 27 May 1983; LexM gives 3 September 1910 for the birth and the same date of death. The Library of Congress heading reads “Mann, Paul, 1910–1983”. The GND records the variants Wechselmann, Paul; Mawersky, Paul Stephan; Bachinger, Alois; Marois, Jean; and Walden, Peter."
        ),
        "researchNoteType": "date_assessment",
    },
    "SRC0628": {
        "shortCitation": "GND and Library of Congress authority records for Robert Péguy",
        "fullCitation": (
            "Deutsche Nationalbibliothek. “Péguy, Robert.” Gemeinsame Normdatei, "
            "GND 1061685829. Library of Congress. “Péguy, Robert, 1883–1968.” "
            "LCNAF no2009019373."
        ),
        "researchNote": (
            "The GND gives 14 December 1883 – 21 July 1968, with the variants Péguy, Marcel Robert and Robert, Marcel; the Library of Congress agrees on the years. French Wikipedia gives his birth name as Marcel Robert Péguy and places his birth and death in the 17th arrondissement of Paris. The spelling Pégy, printed in the credits of Son altesse l’amour, is not in either authority file."
        ),
        "researchNoteType": "identity_assessment",
    },
    "SRC0629": {
        "fullCitation": (
            "Bibliothèque nationale de France. “Charlie Davson.” Authority record "
            "FRBNF13792811, ark:/12148/cb137928110."
        ),
    },
    "SRC0631": {
        "fullCitation": (
            "Bibliothèque nationale de France. Notice de personne “Steinhof, "
            "Ninon”, FRBNF14700943, ark:/12148/cb14700943p."
        ),
    },
    "SRC0632": {
        "fullCitation": (
            "Bibliothèque nationale de France. Notice de personne “Roubier "
            "d’Hérembault, André-Paul (18..–1961)”, FRBNF14842949, "
            "ark:/12148/cb148429497. ISNI 0000 0000 1013 0301."
        ),
    },
    "SRC0634": {
        "fullCitation": (
            "Biblioteka Narodowa. Deskryptory BN, personal descriptor “Halicz, "
            "Marcella”, identifier (PL)a0000002111045, control number p 2016350890, "
            "MMS ID 9810691594205606. VIAF 302995408; NUKAT n2014185547; ISNI "
            "0000 0004 0939 6902."
        ),
    },
    "SRC0686": {
        "shortCitation": "Library of Congress authority file, “Marylis, Guy, 1880–1944,” n2017060192",
        "fullCitation": (
            "Library of Congress. “Marylis, Guy, 1880–1944.” Library of Congress "
            "Name Authority File, LCCN n2017060192."
        ),
        "researchNote": (
            "The BnF describes “Marylis, Guy (1880–1944)” (ark:/12148/cb16557102j) as a pseudonym of Joseph Bonnal, known as Ermend-Bonnal, who has his own record (ark:/12148/cb14793454j)."
        ),
        "researchNoteType": "identity_assessment",
    },
    "SRC0817": {
        "fullCitation": (
            "Bibliothèque nationale de France. “Léo Lelièvre (1899–1966).” "
            "data.bnf.fr, ark:/12148/cb147911725. Library of Congress. “Lelièvre, "
            "Léo.” LCNAF n2010078826. Deutsche Nationalbibliothek. “Lelièvre, "
            "Léo.” GND 140364778X. Wikidata Q110225870."
        ),
    },
    "SRC0845": {
        "fullCitation": (
            "Library of Congress. “Whitcup, Leonard, 1903–1979.” Library of "
            "Congress Name Authority File, LCCN n88172772."
        ),
    },
    "SRC0847": {
        "shortCitation": "Library of Congress and GND authority records for Helmuth Wolfes",
        "fullCitation": (
            "Library of Congress. “Wolfes, Helmuth, 1901–1971.” LCNAF n2009033210. "
            "Deutsche Nationalbibliothek. “Wolfes, Helmut.” Gemeinsame Normdatei, "
            "GND 117446882."
        ),
        "researchNote": (
            "The GND gives his birth in Hanover on 22 April 1901 and his death in Cleveland, Ohio, on 4 September 1971, calls him a conductor and composer and names the United States as his place of exile. Variant forms are Wolfes, Helmut Ernst and Wolfes, Helmuth. The form Helmut, used before his emigration, follows the GND; the Library of Congress spells the name Helmuth."
        ),
        "researchNoteType": "authority_note",
    },
}


def authority_hostname(source: dict[str, Any]) -> str:
    url = str(source.get("primaryUrl") or source.get("url") or "").strip()
    return urlparse(url).netloc.casefold()


def normalize_authority_source(source: dict[str, Any]) -> None:
    """Normalize an authority source in place without collapsing its assessment."""
    source_id = str(source.get("id", ""))
    if source.get("sourceType") != "authority_record":
        return

    if source.get("accessDate"):
        source["fullCitation"] = strip_redundant_access_statement(
            source.get("fullCitation")
        )

    fields = AUTHORITY_FIELDS.get(source_id)
    if fields:
        source.update(fields)

    subject, relation = AUTHORITY_SOURCE_SEMANTICS.get(
        source_id,
        (
            "person"
            if source.get("personIds")
            else "work"
            if source.get("workIds")
            else "organization"
            if source.get("organizationIds")
            else "person",
            "same" if source.get("personIds") else None,
        ),
    )
    source["authoritySubject"] = subject
    if relation:
        source["identityRelation"] = relation
    else:
        source.pop("identityRelation", None)

    host = authority_hostname(source)
    repository = AUTHORITY_REPOSITORY_BY_HOST.get(host)
    if repository:
        source["repository"] = repository

    organization_ids = list(source.get("organizationIds", []))
    primary_organization = AUTHORITY_ORGANIZATION_BY_HOST.get(host)
    if primary_organization:
        organization_ids.append(primary_organization)
    organization_ids.extend(AUTHORITY_EXTRA_ORGANIZATIONS.get(source_id, ()))
    if organization_ids:
        source["organizationIds"] = sorted(set(organization_ids))

    if host in {"catalogue.bnf.fr", "data.bnf.fr"}:
        source["creator"] = "Bibliothèque nationale de France"
        source["publication"] = (
            "data.bnf.fr" if host == "data.bnf.fr" else "Catalogue général de la BnF"
        )
    elif host == "dbn.bn.org.pl":
        source["creator"] = "Biblioteka Narodowa"
        source["publication"] = "Deskryptory Biblioteki Narodowej"
    elif host == "d-nb.info":
        source["creator"] = "Deutsche Nationalbibliothek"
        source["publication"] = "Gemeinsame Normdatei (GND)"
    elif host == "id.loc.gov":
        source["creator"] = "Library of Congress"
        source["publication"] = "Library of Congress Name Authority File (LCNAF)"
    elif host in {"isni.org", "www.isni.org"}:
        source["creator"] = "ISNI International Agency"
        source["publication"] = "ISNI registry"


def authority_source_semantic_errors(source: dict[str, Any]) -> list[str]:
    """Validate the assertion made by one authority-record Source."""

    if source.get("sourceType") != "authority_record":
        return []
    errors: list[str] = []
    subject = source.get("authoritySubject")
    relation = source.get("identityRelation")
    if subject not in AUTHORITY_SUBJECTS:
        errors.append("authoritySubject must be 'person', 'work' or 'organization'")
    if relation is not None and relation not in IDENTITY_RELATIONS:
        errors.append("identityRelation is not controlled")
    if subject == "person":
        if not source.get("personIds"):
            errors.append("person authority has no personIds")
        if relation not in IDENTITY_RELATIONS:
            errors.append("person authority requires identityRelation")
    else:
        if relation is not None:
            errors.append("non-person authority must not carry identityRelation")
        field = AUTHORITY_SUBJECT_LINK_FIELDS.get(subject)
        if field and not source.get(field):
            errors.append(f"{subject} authority has no {field}")
        if subject == "work" and source.get("personIds"):
            errors.append(
                "work authority must not carry direct personIds; "
                "link person credits through contributionIds"
            )
    return errors
