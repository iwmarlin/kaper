"""Individually verified archival source descriptions; no inferred entities."""
from copy import deepcopy

# These fields follow inspected document images and explicitly scoped existing
# archive consultations, not a type-wide rule that rewrites all archival records.
REVIEWED_ARCHIVAL_FIELDS = {
    "SRC0012": {
        "title": "Bronisław Kaper — baptism entry no. 482, St Alexander’s parish, Warsaw, 1920",
        "shortCitation": "St Alexander’s parish, Warsaw, baptism entry no. 482 (1920)",
        "fullCitation": "Roman Catholic parish of St Alexander, Warsaw. Birth/baptism register, 1920 (U-1920), entry no. 482, Bronisław Kaper. Digitized scan 479–482, record set id3-sy150. Metryki.Genealodzy.pl / Polskie Towarzystwo Genealogiczne.",
        "primaryUrl": "https://metryki.genealodzy.pl/index.php?op=pg&id=3&sy=150&kt=1&plik=479-482.jpg",
        "additionalLinks": [
            {
                "label": "Parish register U-1920 — record set id3-sy150",
                "url": "https://metryki.genealodzy.pl/id3-sy150",
                "role": "collection_record"
            }
        ],
        "accessDate": "2026-10-26",
        "researchNote": "The entry records both Kaper’s birth and his baptism as an adult in 1920. Its number in the register is 482. The numbers “479–482” refer to the scan.",
        "researchNoteType": "evidence_note"
    },
    "SRC0110": {
        "fullCitation": "Archiwum Uniwersytetu Warszawskiego. Bronisław Kaper student file, RP 6854. Archival file; consulted in the archive.",
        "researchNote": "The file holds portraits, matriculation and study records, and a police certificate of 21 April 1920 that gives Kaper’s religion as Mosaic. The student record book is on fols. 38–39. The year 1920 is that of these papers, not of the whole file. According to the matura certificate in the file, he entered the fifth class on 1 September 1915 with a certificate from Skrynnikow’s former school.",
        "researchNoteType": "evidence_note"
    },
    "SRC0313": {
        "title": "Marriage-register name index, Standesamt Berlin I — Kaper and Sirot, 1927",
        "shortCitation": "Standesamt Berlin I, marriage-register name index, 1927, no. 273 — Kaper / Sirot",
        "fullCitation": "Landesarchiv Berlin, P Rep. 800, Nr. 284. Namensverzeichnis Heiratsregister 1927, Standesamt Berlin I. Alphabetical entries for Bronisław Kaper and Eleonora Sirot, both referring to marriage-register no. 273, 30 June 1927; PDF pp. 15 and 28.",
        "primaryUrl": "https://content.landesarchiv-berlin.de/labsa/pdf/P_Rep_800_0284.pdf#page=15",
        "dateRole": "described_item",
        "dateDisplay": "30 June 1927 (marriage indexed)",
        "accessDate": "2026-10-26",
        "researchNote": "This is a name index to the marriage register, not the marriage record itself. The cover reads Standesamt Berlin I, P Rep. 800, Nr. 284, 1927. Kaper is on PDF p. 15 and Sirot on p. 28, both under 30 June and register no. 273. P Rep. 800 is the former Berlin I district registry for Mitte, not the registry for marriages abroad that later bore the same name.",
        "researchNoteType": "verification_note",
        "additionalLinks": [
            {
                "label": "Landesarchiv Berlin — official registry holdings (P Rep. 800, Berlin I)",
                "url": "https://landesarchiv-berlin.de/app/uploads/2026/07/Standesaemter_Berlin_Bestaende.pdf",
                "role": "contextual_reference"
            }
        ]
    },
    "SRC0678": {
        "date": "1941-05-01",
        "dateEnd": "1942-04-30",
        "dateRole": "described_item",
        "dateDisplay": "1 May 1941–30 April 1942 (donation period)",
        "accessDate": "2026-10-26",
        "primaryUrl": "https://kuenste-im-exil.de/KIE/Content/DE/Bilder/Themen/european-film-fund.html",
        "additionalLinks": [
            {
                "label": "Digitized donor list — first sheet",
                "url": "https://kuenste-im-exil.de/KIE/Content/DE/Bilder/Themen/european-film-fund.jpg?__blob=zoom&v=1",
                "role": "facsimile"
            },
            {
                "label": "European Film Fund — exhibition page",
                "url": "https://kuenste-im-exil.de/KIE/Content/DE/Themen/european-film-fund.html",
                "role": "contextual_reference"
            }
        ],
        "researchNote": "The list covers donations from members between 1 May 1941 and 30 April 1942. The date on which it was drawn up is not known. On the first sheet are Kaper with $120 and Kohner with $213. The institution describes the whole as an alphabetical list of 69 people.",
        "researchNoteType": "date_assessment"
    }
}

def normalize_archival_source(source):
    fields = REVIEWED_ARCHIVAL_FIELDS.get(source.get("id"))
    if fields:
        source.update(deepcopy(fields))

