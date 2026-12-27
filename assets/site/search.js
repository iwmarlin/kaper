import { dateRoleLabel } from "./catalogue-results.js?v=7024f16860";
import {
  escapeHtml,
  indexText,
  loadSiteIndex,
  normalizeSearch,
  periodValues,
  sourceTypeLabel,
} from "./core.js?v=7024f16860";

/* What a list can be searched by. The fields are declared in one place because
   an empty list also looks in the other four, and must count there exactly what
   the reader will find on arriving. */
export const LIST_SEARCH_TEXT = Object.freeze({
  works: (work) => indexText([
    work.id,
    work.title,
    work.sortTitle,
    work.searchVariants,
    work.year,
    work.workType,
    ...periodValues(work),
    work.searchSupplement,
  ].filter(Boolean).join(" ")),
  people: (person) => indexText([
    person.id,
    person.displayName,
    person.searchSupplement,
  ].filter(Boolean).join(" ")),
  sources: (source) => indexText([
    source.id,
    source.title,
    source.fullCitation,
    source.repository,
    source.sourceType,
    sourceTypeLabel(source.sourceType),
    source.date,
    source.dateDisplay,
    dateRoleLabel(source.dateRole),
    source.searchSupplement,
  ].filter(Boolean).join(" ")),
  media: (item) => indexText([
    item.id,
    item.title,
    item.category,
    item.publicCaption,
    item.description,
    item.publicCreditLine,
    ...periodValues(item),
  ].filter(Boolean).join(" ")),
  timeline: (event) => indexText([
    event.id,
    event.title,
    event.displayDate,
    event.placeDisplay,
    event.shortDescription,
    event.longDescription,
    event.searchPeople,
  ].filter(Boolean).join(" ")),
});

const LISTS = Object.freeze([
  { name: "works", file: "works.html", label: "Works", extra: "" },
  { name: "people", file: "people.html", label: "People", extra: "" },
  { name: "timeline", file: "life.html", label: "Timeline", extra: "&view=all" },
  { name: "media", file: "media.html", label: "Media", extra: "&scope=all" },
  { name: "sources", file: "sources.html", label: "Sources", extra: "" },
]);

const MIN_CORRECTED_LENGTH = 5;

/** One letter added, dropped, changed, or swapped with its neighbour. */
export function differsByOneLetter(left, right) {
  if (left === right) return false;
  if (Math.abs(left.length - right.length) > 1) return false;
  let start = 0;
  while (start < left.length && left[start] === right[start]) start += 1;
  let endLeft = left.length;
  let endRight = right.length;
  while (endLeft > start && endRight > start && left[endLeft - 1] === right[endRight - 1]) {
    endLeft -= 1;
    endRight -= 1;
  }
  const a = left.slice(start, endLeft);
  const b = right.slice(start, endRight);
  if (a.length <= 1 && b.length <= 1) return true;
  return a.length === 2 && b.length === 2 && a[0] === b[1] && a[1] === b[0];
}

const holdsAll = (text, words) => words.every((word) => ` ${text}`.includes(` ${word}`));

/**
 * Decide how a query is read against one list.
 *
 * The words as typed, in that order, come first. Only when no record has them
 * are they looked for separately, so "night opera" finds A Night at the Opera.
 * Only when that fails too is one wrong letter allowed in a longer word, and
 * then `corrected` names the spelling used, because a reader must be told.
 */
export function readQuery(texts, value) {
  const query = normalizeSearch(String(value ?? "").trim());
  if (!query) return { matches: () => true, corrected: "" };
  if (texts.some((text) => text.includes(query))) {
    return { matches: (text) => text.includes(query), corrected: "" };
  }
  const words = query.split(" ");
  if (words.length > 1 && texts.some((text) => holdsAll(text, words))) {
    return { matches: (text) => holdsAll(text, words), corrected: "" };
  }

  const counts = new Map();
  for (const text of texts) {
    for (const word of new Set(text.split(" "))) counts.set(word, (counts.get(word) || 0) + 1);
  }
  const known = [...counts.keys()];
  let changed = false;
  const spelled = words.map((word) => {
    if (known.some((item) => item.startsWith(word))) return word;
    if (word.length < MIN_CORRECTED_LENGTH || /\d/.test(word)) return null;
    const [closest] = known
      .filter((item) => !/\d/.test(item) && differsByOneLetter(word, item))
      // A letter is more often left out than added: "franciso" is Francisco
      // before it is Francis.
      .sort((a, b) => (
        Number(b.length >= word.length) - Number(a.length >= word.length)
        || counts.get(b) - counts.get(a)
        || a.localeCompare(b)
      ));
    if (closest) changed = true;
    return closest || null;
  });
  if (changed && !spelled.includes(null) && texts.some((text) => holdsAll(text, spelled))) {
    return { matches: (text) => holdsAll(text, spelled), corrected: spelled.join(" ") };
  }
  return { matches: () => false, corrected: "" };
}

/** Say above a list that it answers a corrected spelling, or take that back. */
export function showCorrection(target, typed, corrected) {
  const previous = target.previousElementSibling;
  if (previous?.classList.contains("search-correction")) previous.remove();
  if (!corrected) return;
  target.insertAdjacentHTML(
    "beforebegin",
    `<p class="search-correction">Nothing here matches “${escapeHtml(typed.trim())}”. These results are for “${escapeHtml(corrected)}”.</p>`,
  );
}

let elsewhereRequest = 0;

/** On an empty list, say which of the others have what the reader typed. */
export async function suggestOtherLists(target, listName, typed) {
  elsewhereRequest += 1;
  const request = elsewhereRequest;
  const query = String(typed ?? "").trim();
  const empty = target.querySelector(".empty-state");
  if (!normalizeSearch(query) || !empty) return;
  const found = await Promise.all(LISTS.filter((list) => list.name !== listName).map(async (list) => {
    try {
      const { records } = await loadSiteIndex(list.name);
      const texts = records.map(LIST_SEARCH_TEXT[list.name]);
      const reading = readQuery(texts, query);
      return { ...list, count: reading.corrected ? 0 : texts.filter(reading.matches).length };
    } catch {
      return { ...list, count: 0 };
    }
  }));
  const useful = found.filter((list) => list.count);
  // The reader may have typed on while the other lists were being read.
  if (request !== elsewhereRequest || !empty.isConnected || !useful.length) return;
  empty.insertAdjacentHTML("beforeend", `<p class="empty-state__elsewhere">Found elsewhere: ${
    useful.map((list) => `<a href="${list.file}?search=${encodeURIComponent(query)}${list.extra}">${list.label} (${list.count})</a>`).join(" ")
  }</p>`);
}
