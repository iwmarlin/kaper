"""Reviewed editorial rules for online database and lexicon entries.

A citation identifies an entry; its biographical contents and identity
assessment belong in researchNote. Explicit reviewed notes preserve the
existing evidence instead of discarding it during citation normalization.
"""

from typing import Any


REVIEWED_DATABASE_FIELDS: dict[str, dict[str, Any]] = {
    "SRC0816": {
        "fullCitation": "Józef Kański. “Śmidowicz, Józef.” Encyklopedia, Polska Biblioteka Muzyczna. Polskie Wydawnictwo Muzyczne, 2023.",
        "researchNote": "Entry for the pianist and teacher (Zhytomyr, 2 September 1888 – Warsaw, 10 June 1962): pupil of Aleksander Michałowski at the Warsaw Music Institute, 1905–13; professor of piano at the school of the Warsaw Music Society from 1918, from 1919 the Fryderyk Chopin Higher School of Music, a post he held until 1950; professor at the State Higher School of Music in Warsaw from 1951 and dean of its piano faculty 1953–59; juror of the first three International Chopin Competitions. The entry names Kaper among Śmidowicz’s pupils, beside Władysław Szpilman, Witold Lutosławski, Leon Boruński and Wacław Grzybowski."
    },
    "SRC0818": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Léo Lelièvre (fils).” Musée SACEM, Les créateurs, creator record 3449.",
        "researchNote": "Born in Paris on 9 June 1899, died in Prague on 21 June 1966; admitted to SACEM as author on 13 November 1919 and as composer on 21 April 1927, full member in 1927; Prix Ferny, 1939. The society distinguishes the son by the word “fils”."
    },
    "SRC0819": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Jean Féline.” Musée SACEM, Les créateurs, creator record 3854.",
        "researchNote": "Lyricist, screenwriter and dialogue writer, born in Saumur on 30 October 1908, died in Paris on 17 January 1945; admitted to SACEM as author on 1 May 1935. The Paris death certificate agrees on the date of birth; the BnF heading gives 1912. The date of admission is not the beginning of his professional songwriting career.",
        "accessDate": "2026-10-25"
    },
    "SRC0822": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Jacques Monteux.” Musée SACEM, Les créateurs, creator record 3868.",
        "researchNote": "Dialogue writer and lyricist, born in Paris on 5 November 1899, died on 7 April 1979; admitted to SACEM on 2 March 1926, full member on 8 April 1933. The text of the record spells the surname “Monteaux”; its heading, the photograph and the authority files read Monteux."
    },
    "SRC0823": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Henri Varna.” Musée SACEM, Les créateurs, creator record 2689.",
        "researchNote": "Author, born in Marseille on 31 October 1887, died in Paris on 10 April 1969. The register dates his election as a full member to 30 August 1918, nine years before he took over the Casino de Paris."
    },
    "SRC0824": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “André de Badet.” Musée SACEM, Les créateurs, creator record 2993.",
        "researchNote": "Author, born at Escos on 30 June 1891, died at Clamart on 7 April 1977; full member of SACEM as author on 29 April 1933; Prix Célestin Joubert, 1964."
    },
    "SRC0825": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Louis Poterat.” Musée SACEM, Les créateurs, creator record 3842.",
        "researchNote": "Author, born at Troyes on 2 June 1901, died at Geneva on 6 January 1982; full member of SACEM on 27 April 1928, later its administrator, and vice-president and secretary general of the SDRM; Prix Albert Willemetz, 1946."
    },
    "SRC0826": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Marc Cab.” Musée SACEM, Les créateurs, creator record 3141.",
        "researchNote": "Author, born at Nice on 11 December 1901, died at Bandol on 18 October 1978; admitted to SACEM as author on 21 November 1923; Prix Albert Willemetz, 1949. The society spells the name without a hyphen."
    },
    "SRC0827": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “René Nazelles.” Musée SACEM, Les créateurs, creator record 4243.",
        "researchNote": "Author and composer, born in Paris on 8 October 1888, died on 11 September 1975; full member of SACEM on 13 September 1911; Prix Salabert, 1958. The BnF heading leaves his dates open."
    },
    "SRC0828": {
        "fullCitation": "Société des auteurs, compositeurs et éditeurs de musique. “Charles-Louis Pothier.” Musée SACEM, Les créateurs, creator record 3084.",
        "researchNote": "Author, born at Bordeaux on 18 April 1881, died at Clichy on 3 November 1962; full member of SACEM on 17 February 1912; Prix Trebitsch, 1943; Prix Albert Willemetz, 1947; Prix Centenaire, 1950; Prix Célestin Joubert, 1956; Grand Prix de la Chanson, 1958."
    },
    "SRC0684": {
        "fullCitation": "Uwe Harten. “Gmeindl, Walter.” Oesterreichisches Musiklexikon online. Vienna: Verlag der Österreichischen Akademie der Wissenschaften. Last content update 25 April 2003. doi:10.1553/0x0001cf41.",
        "date": "2003-04-25",
        "dateRole": "record_update",
        "dateQualifier": "confirmed",
        "dateDisplay": "25 April 2003 (content update)",
        "accessDate": "2026-10-25",
        "researchNote": "The article gives Gmeindl’s dates as 31 December 1890 – 1 September 1958, both at Hainburg an der Donau. He was at the Munich Hofoper from 1915. Schreker brought him to Berlin as a lecturer in 1922; in 1929 he became professor of composition and head of the orchestra school at the Musikhochschule, and later took the conducting class. Sergiu Celibidache and Ernst Pepping were among his pupils. The lexicon spells his forename Walter, without the h. The date given is that of the last content update (“Letzte inhaltliche Änderung”), 25 April 2003."
    }
}


REVIEWED_DATABASE_ACCESS_FIELDS: dict[str, dict[str, Any]] = {
    "SRC0141": {
        "title": "A Day at the Races"
    },
    "SRC0147": {
        "title": "Everybody Sing"
    },
    "SRC0587": {
        "title": "Trouble for Two"
    },
    "SRC0452": {
        "title": "Voyage de noces — Unifrance",
        "date": "1932",
        "dateRole": "described_item",
        "dateQualifier": "confirmed",
        "dateDisplay": "1932 (production)",
        "researchNote": "Unifrance gives 1932 as the year of production, which is the date recorded here, and 6 January 1933 as the date of the French release. It credits the music to Walter Jurmann, Kaper and Jean Boyer, and names Germain Fried, Erich Schmidt and Joe May as directors.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-12-24"
    },
    "SRC0478": {
        "date": "1931",
        "dateEnd": "1932",
        "dateRole": "described_item",
        "dateQualifier": "confirmed",
        "dateDisplay": "1931/1932 (film)",
        "researchNote": "filmportal.de dates the film “Deutschland 1931/1932” and gives the German premiere as 31 December 1931. Its censorship records include decisions of 11 and 30 December 1931 and 15 January 1932. The dates given are those of the film.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0479": {
        "date": "1930",
        "dateRole": "described_item",
        "dateQualifier": "confirmed",
        "researchNote": "filmportal.de lists the film as a German feature of 1930. The year given is that of the film.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0480": {
        "date": "1937",
        "dateRole": "described_item",
        "dateQualifier": "confirmed",
        "researchNote": "The AFI Catalog gives 29 January 1937 as the release date. The year given is that of the film.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0481": {
        "title": "Wings of the Morning",
        "date": "1937",
        "dateRole": "described_item",
        "dateQualifier": "confirmed",
        "researchNote": "The AFI Catalog gives 19 February 1937 as the release date and dates production to mid-June–mid-August 1936. The year given is that of the release.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0482": {
        "date": "1938",
        "dateRole": "described_item",
        "dateQualifier": "confirmed",
        "researchNote": "The AFI Catalog gives 9 January 1938 as the release date. The year given is that of the film.",
        "researchNoteType": "date_assessment",
        "accessDate": "2026-10-25"
    },
    "SRC0357": {
        "primaryUrl": "https://www.imagesmusicales.be/browse/item/18420/150/",
        "accessDate": "2026-10-25"
    },
    "SRC0358": {
        "primaryUrl": "https://www.imagesmusicales.be/browse/item/14336/150/",
        "accessDate": "2026-10-25"
    },
    "SRC0359": {
        "primaryUrl": "https://www.imagesmusicales.be/browse/item/4742/150/",
        "accessDate": "2026-10-25"
    },
    "SRC0360": {
        "primaryUrl": "https://www.imagesmusicales.be/browse/item/19315/150/",
        "accessDate": "2026-10-25"
    }
}


def normalize_database_source(source: dict[str, Any]) -> None:
    """Restore item-specific, reviewed fields without inferring new evidence."""
    source_id = str(source.get("id", ""))
    for reviewed in (REVIEWED_DATABASE_FIELDS, REVIEWED_DATABASE_ACCESS_FIELDS):
        fields = reviewed.get(source_id)
        if fields:
            source.update(fields)

