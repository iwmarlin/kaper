import { escapeHtml, humanize, PERIOD_ORDER, periodValues } from "./core.js?v=156b76062b";

// The map page and the build both list the documented places from this module,
// so the list printed for a reader without JavaScript matches the interactive one.

const PRECISION_META = Object.freeze({
  address_level: {
    label: "Address-level coordinates",
    shortLabel: "Address level",
    markerClass: "point",
  },
  venue_level: {
    label: "Venue-level coordinates",
    shortLabel: "Venue level",
    markerClass: "point",
  },
  site_approximate: {
    label: "Approximate historical site",
    shortLabel: "Approximate site",
    markerClass: "approximate",
  },
  district_level: {
    label: "District-level reference point",
    shortLabel: "District level",
    markerClass: "area",
  },
  city_level: {
    label: "City-level reference point",
    shortLabel: "City level",
    markerClass: "area",
  },
});

export function precisionMeta(place) {
  return PRECISION_META[place.mapPrecision] || {
    label: "Coordinate precision not specified",
    shortLabel: "Precision not specified",
    markerClass: "unspecified",
  };
}

export function normalizedPeriod(place) {
  return periodValues(place)[0] || "";
}

export function eventCount(place) {
  return (place.timelineEventIds || []).length;
}

export function sortPlaces(places) {
  return [...places].sort((a, b) => (
    eventCount(b) - eventCount(a)
    || PERIOD_ORDER.indexOf(normalizedPeriod(a)) - PERIOD_ORDER.indexOf(normalizedPeriod(b))
    || String(a.displayName).localeCompare(String(b.displayName))
  ));
}

/* Forty-four of the forty-five places carry dated events. The forty-fifth,
   the Morskie Oko revue theatre, is on the map because a song of Kaper's was
   sung there, which three sources attest and no timeline event records — so
   saying "0 linked events" about it stated an absence instead of the evidence
   there is. */
export function evidenceSummary(place) {
  const events = eventCount(place);
  if (events) return `${events} linked ${events === 1 ? "event" : "events"}`;
  const sources = (place.sourceIds || []).length;
  if (sources) return `no dated event; ${sources} linked ${sources === 1 ? "source" : "sources"}`;
  return "no linked records";
}

// The row is named by its own visible text, so that what a reader sees and what
// a voice command or a screen reader is given are the same words.
export function placeListContent(place) {
  const linkedEvents = eventCount(place);
  const location = [place.city, place.country].filter(Boolean).join(", ");
  // A city marked at city level, or a venue at its address, is what a reader
  // expects. The row speaks up only where the marker is less exact than that.
  const { markerClass, shortLabel } = precisionMeta(place);
  const expected = markerClass === "point" || (markerClass === "area" && ["city", "district"].includes(place.placeType));
  const precision = expected ? "" : `
                  <span class="place-list__precision">${escapeHtml(shortLabel)}</span>`;
  return `
                <span class="place-list__main">
                  <strong>${escapeHtml(place.displayName)}</strong>
                  <small>${escapeHtml([location, humanize(place.placeType)].filter(Boolean).join(" · "))}</small>${precision}
                </span>
                <span class="place-list__count"><span aria-hidden="true">${linkedEvents || "·"}</span><span class="sr-only">${escapeHtml(evidenceSummary(place))}</span></span>`;
}
