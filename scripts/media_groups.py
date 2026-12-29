"""Where each media item stands on the Media page.

Every item belongs to one group, by the kind of material it is, and inside a
group the items run by date. People stand under their surnames and places by
town, in the order in which Kaper came to them.
"""

from __future__ import annotations

import re
import unicodedata

# The order of the groups on the page. Labels and the three items shown first
# are MEDIA_GROUPS in assets/site/catalogue-results.js.
GROUPS = (
    "kaper", "documents", "press", "music", "recordings",
    "video", "posters", "people", "places",
)
GROUP_OF_CATEGORY = {
    "archival document": "documents",
    "press clipping": "press",
    "trade advertisement": "press",
    "sheet music": "music",
    "film poster": "posters",
    "film-periodical cover": "posters",
    "film still / publicity card": "posters",
    "portrait": "people",
    "event photograph": "people",
    "place / context image": "places",
}
# Items whose subject, not their category, decides.
GROUP_OF_ITEM = {
    "M046": "kaper",  # Kaper and Walter Jurmann
    "M048": "kaper",
    "M102": "kaper",  # his portrait in a newspaper, with the news of the MGM contract
    "M135": "kaper",
    "M195": "kaper",  # with Eleonora at the reception for Jan Kiepura
    "M235": "kaper",
    "M272": "kaper",  # Eleonora Kaper
    "M297": "people",  # Herbert Stothart with Ramon Novarro
    "M468": "music",  # title page of a song in manuscript
    "M513": "posters",  # programme of a film
}
# Items whose title and caption give another year than their own, or none.
YEAR_OF_ITEM = {
    "M048": 1920,
    "M135": 1920,
    "M114": 1936,
    "M115": 1936,
    "M054": 1934,
    "M002": 1928,
    "M231": 1928,
    "M070": 1920,
    "M464": 1917,
}
MONTHS = {
    name: number
    for number, name in enumerate(
        ("January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"),
        start=1,
    )
}
DATE = re.compile(
    rf"(?:(?P<day>\d{{1,2}}) )?(?:(?P<month>{'|'.join(MONTHS)}) )?(?P<year>1[89]\d\d|20\d\d)\b"
)
TOWNS = (
    "Warsaw", "Berlin", "Babelsberg", "Hamborn", "Vienna", "Paris", "Montrouge",
    "Joinville", "London", "Champlain", "French Line", "New York", "North River",
    "Mexicali", "Calexico", "Culver City", "Metro-Goldwyn-Mayer", "MGM",
    "Hollywood", "Los Angeles",
)


# Two Polish recruiting posters of 1920 name no town.
TOWN_OF_ITEM = {"M070": "Warsaw", "M096": "Warsaw"}
# People whose names the title gives in another form than the People list.
FILED_UNDER = {
    "M232": "Pogorzelska, Zula",
    "M263": "Chantrier, Albert",
    "M268": "Pothier, Charles-Louis",
    "M297": "Stothart, Herbert",
    "M315": "Boyer, Lucien",
    "M382": "Arno, Siegfried",
    "M427": "Mittmann, Leopold",
    "M454": "Robinson, Armin",
    "M459": "Canard aux Navets",
}


def group_of(media: dict) -> str:
    if media["id"] in GROUP_OF_ITEM:
        return GROUP_OF_ITEM[media["id"]]
    if media.get("category") == "audio/video reference":
        return "video" if media.get("mediaType") == "video" else "recordings"
    return GROUP_OF_CATEGORY[media["category"]]


def work_year(media: dict, works: dict[str, dict]) -> int | None:
    """The year of the song or piece recorded, and of the film for a film excerpt."""
    if media["id"] in YEAR_OF_ITEM:
        return YEAR_OF_ITEM[media["id"]]
    linked = [works[key] for key in media.get("workIds") or [] if works[key].get("year")]
    films = [work for work in linked if work["id"].startswith("W-F")]
    others = [work for work in linked if work not in films]
    chosen = (films or others) if group_of(media) == "video" else (others or films)
    return min((int(work["year"]) for work in chosen), default=None)


def date_of(media: dict, works: dict[str, dict]) -> tuple[int, int, int]:
    """Year, month and day, with 0 for what is not known."""
    if media["id"] in YEAR_OF_ITEM:
        return YEAR_OF_ITEM[media["id"]], 0, 0
    title, caption = (
        [
            (int(match["year"]), MONTHS.get(match["month"], 0), int(match["day"] or 0) if match["month"] else 0)
            for match in DATE.finditer(text)
        ]
        for text in (media["title"], media.get("publicCaption") or "")
    )
    if group_of(media) in {"recordings", "video"}:
        return work_year(media, works) or 9999, 0, 0
    if group_of(media) == "music" and not title and work_year(media, works):
        return work_year(media, works), 0, 0
    if title:
        # A title often gives the year alone and the caption the day.
        same_year = [date for date in caption if date[0] == title[0][0]]
        return max(title[:1] + same_year, key=lambda date: (bool(date[2]), bool(date[1])))
    return caption[0] if caption else (9999, 0, 0)


def town_of(media: dict) -> int:
    if media["id"] in TOWN_OF_ITEM:
        return TOWNS.index(TOWN_OF_ITEM[media["id"]])
    for text in (media["title"], media.get("publicCaption") or ""):
        for position, town in enumerate(TOWNS):
            if town in text:
                return position
    return len(TOWNS)


def surname_of(media: dict, names: list[tuple[str, str]]) -> str:
    """The filing name of the first person the title names."""
    if media["id"] in FILED_UNDER:
        return FILED_UNDER[media["id"]]
    found = [(media["title"].find(name), sort) for name, sort in names if name in media["title"]]
    return min(found)[1] if found else media["title"]


def plain(text: str) -> str:
    """Letters without their marks, so that Śmidowicz stands under S."""
    decomposed = unicodedata.normalize("NFD", text.replace("ł", "l").replace("Ł", "L"))
    return "".join(letter for letter in decomposed if not unicodedata.combining(letter)).casefold()


def order_key(media: dict, works: dict[str, dict], names: list[tuple[str, str]]) -> tuple:
    group = group_of(media)
    if group == "people":
        middle: tuple = (plain(surname_of(media, names)),)
    elif group == "places":
        middle = (town_of(media), *date_of(media, works))
    else:
        middle = date_of(media, works)
    return (GROUPS.index(group), *middle, plain(media["title"]), media["id"])
