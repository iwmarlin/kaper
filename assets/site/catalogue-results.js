import {
  certaintyBadge,
  escapeHtml,
  externalMediaActionLabel,
  formatDate,
  humanize,
  mediaIsFairUse,
  mediaKindBadge,
  mediaPreview,
  mediaRightsBadge,
  periodAttribute,
  periodBadge,
  recordUrl,
  registerImageDerivatives,
  renderMediaDisclosure,
  responsiveImage,
  resultsCount,
  safeExternalUrl,
  scopeBadge,
  sourceDateRoleLabel,
  sourceTypeIconFamily,
  sourceTypeLabel,
  typeBadge,
} from "./core.js?v=d1790e534d";

// Build-time prerendering and browser rendering must configure the exact same
// core module instance. Query-stamped ES module URLs are distinct module keys
// in Node as well as in browsers, so expose this small bridge here.
export function registerCatalogueImageDerivatives(mapping) {
  registerImageDerivatives(mapping);
}

// The source type and date-role vocabularies live in the core module, so the
// catalogue, the record card and the source ledger cannot name the same value
// differently. Re-exported here because the catalogue pages import them by way
// of this module.
export { sourceTypeLabel, sourceDateRoleLabel as dateRoleLabel };

export function sourceDateDisplay(source) {
  if (source.dateDisplay) return source.dateDisplay;
  const qualifier = source.dateQualifier || "confirmed";
  if (qualifier === "unknown") return "n.d.";
  if (qualifier === "forthcoming" && !source.date) return "forthcoming";
  if (!source.date) return "n.d.";
  const start = formatDate(source.date);
  const end = source.dateEnd ? formatDate(source.dateEnd) : "";
  const range = end && end !== start ? `${start}–${end}` : start;
  const prefix = {
    after: "after ",
    approximate: "c. ",
    before: "before ",
    not_before: "not before ",
  }[qualifier] || "";
  if (qualifier === "forthcoming") return `${range} (forthcoming)`;
  if (qualifier === "reported") return `${range} (reported)`;
  if (qualifier === "uncertain") return `${range}?`;
  return `${prefix}${range}`;
}

export function sourceYear(source) {
  const match = String(source.date || "").match(/^(\d{4})(?:-|$)/);
  return match ? Number(match[1]) : null;
}

export function sourceTitle(source) {
  return source.title || source.shortCitation || source.fullCitation || source.id;
}

function principalCreditText(work) {
  const labels = {
    film_director: "Directed by",
    composer: work.workType === "Film" ? "Music credits" : "Music",
    lyricist: "Words",
    arranger: "Arrangement",
  };
  return (work.principalCredits || []).map((group) => {
    const people = (group.people || []).map((person) => (
      `${person.name}${person.certainty ? ` (${humanize(person.certainty)})` : ""}`
    )).join(", ");
    if (!people) return "";
    const label = labels[group.role] || humanize(group.role);
    return group.role === "film_director" ? `${label} ${people}` : `${label}: ${people}`;
  }).filter(Boolean).join(" \u00b7 ");
}

export function renderWorkIndexRow(work) {
  const qualificationBadges = [
    work.publicScope === "context_only" ? scopeBadge(work.publicScope) : "",
    work.certainty && work.certainty !== "confirmed" ? certaintyBadge(work.certainty) : "",
  ].join("");
  const credits = principalCreditText(work);
  return `<article class="work-row"${periodAttribute(work.periods || work.period)}>
    <div class="work-row__year">${escapeHtml(work.year || "—")}</div>
    <div class="work-row__identity">
      <h2><a href="${recordUrl("work", work.id)}">${escapeHtml(work.title)}</a></h2>
      ${credits ? `<p class="work-row__credits" title="${escapeHtml(credits)}">${escapeHtml(credits)}</p>` : ""}
      <div class="meta-row" role="group" aria-label="Work classification">${typeBadge(work.workType)}${qualificationBadges}</div>
    </div>
    <div class="work-row__period">${periodBadge(work.periods || work.period)}</div>
  </article>`;
}

function initials(name = "") {
  const parts = String(name).trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  const first = [...parts[0]][0] || "";
  const last = parts.length > 1 ? [...parts[parts.length - 1]][0] || "" : "";
  return (first + last).toUpperCase();
}

export function renderPersonIndexRow(person) {
  // A portrait here is somebody else's photograph, shown small and with no room
  // for a credit line. Link it to its media record, which carries the
  // photographer, the source and the licence, so the attribution is one step
  // away rather than nowhere.
  const portraitImage = person.portrait
    ? responsiveImage(person.portrait.assetPath, person.portrait.altText || person.displayName, {
      className: "person-row__portrait",
      sizes: "4rem",
      position: person.portrait.position || "",
    })
    : "";
  const avatar = person.portrait
    ? (person.portrait.mediaId
      ? `<a class="person-row__portrait-link" href="${recordUrl("media", person.portrait.mediaId)}" aria-label="Portrait source and rights: ${escapeHtml(person.displayName)}">${portraitImage}</a>`
      : portraitImage)
    : `<span class="person-row__monogram" aria-hidden="true">${escapeHtml(initials(person.displayName))}</span>`;
  const workCount = Number(person.workCount || 0);
  const timelineEventCount = Number(person.timelineEventCount || 0);
  // Zero is accurate as a count but misleading as a description: teachers,
  // relatives and institutional figures can be strongly documented without
  // receiving an authorship or production credit for a Work. Name the route
  // by which the record is documented instead of presenting it as empty.
  const documentationLabel = workCount > 0
    ? `${workCount} documented ${workCount === 1 ? "work" : "works"}`
    : timelineEventCount > 0
      ? "Documented in the timeline"
      : "Contextual record";
  return `<article class="person-row">
    <div class="person-row__avatar">${avatar}</div>
    <div class="person-row__identity">
      <h2><a href="${recordUrl("person", person.id)}">${escapeHtml(person.displayName)}</a></h2>
      <div class="meta-row" role="group" aria-label="Documented roles">${(person.roles || []).map(typeBadge).join("")}</div>
    </div>
    <div class="person-row__context">
      <span class="person-row__documentation">${documentationLabel}</span>
      ${(person.periods || []).length
        ? `<div class="person-row__period" role="group" aria-label="Documented periods">${periodBadge(person.periods)}</div>`
        : ""}
    </div>
  </article>`;
}

export function renderSourceIndexRow(source) {
  const external = safeExternalUrl(source.externalUrl);
  const iconFamily = sourceTypeIconFamily(source.sourceType);
  return `<article class="source-index-row">
    <div class="source-index-row__rail">
      <svg class="source-type-icon" aria-hidden="true" focusable="false" width="16" height="16"><use href="#source-icon-${escapeHtml(iconFamily)}"></use></svg>
      <span class="source-index-row__id">${escapeHtml(source.id)}</span>
      <span class="source-index-row__date">${escapeHtml(sourceDateDisplay(source))}</span>
    </div>
    <div class="source-index-row__identity">
      <h2><a href="${recordUrl("source", source.id)}">${escapeHtml(sourceTitle(source))}</a></h2>
      <p class="source-index-row__citation">${escapeHtml(source.fullCitation || source.shortCitation || "")}</p>
    </div>
    <div class="source-index-row__context">
      <span class="badge badge--type">${escapeHtml(sourceTypeLabel(source.sourceType))}</span>
      ${source.repository ? `<span class="source-index-row__repository">${escapeHtml(source.repository)}</span>` : ""}
      ${external ? `<a href="${escapeHtml(external)}" target="_blank" rel="noreferrer">Open source <span aria-hidden="true">↗</span></a>` : ""}
    </div>
  </article>`;
}

/* The Media page is arranged by kind of material. Which item belongs to which
   group, and the order inside a group, is decided in scripts/media_groups.py;
   here are the names of the groups and the items the overview shows of each. */
export const MEDIA_GROUPS = [
  {
    key: "kaper",
    label: "Photographs of Kaper",
    description: "Kaper from his student days to 1936, and Eleonora Kaper.",
    shown: ["M048", "M195", "M235"],
  },
  {
    key: "documents",
    label: "Documents",
    description: "Registers, university and immigration papers, catalogue entries and other records, by date.",
    shown: ["M205", "M227", "M124"],
  },
  {
    key: "press",
    label: "Press",
    description: "Articles, reviews, notices and advertisements, by date.",
    shown: ["M083", "M062", "M210"],
  },
  {
    key: "music",
    label: "Sheet music",
    description: "Covers and pages of printed songs, and one title page in manuscript.",
    shown: ["M468", "M200", "M199"],
  },
  {
    key: "recordings",
    label: "Recordings",
    description: "Links to recordings of the songs, and computer renderings of three early works, by year of the work.",
    shown: ["M011", "M334", "M008"],
  },
  {
    key: "video",
    label: "Film and video",
    description: "Links to films and film excerpts, most of them with Kaper’s music, by year of the film.",
    shown: ["M016", "M328", "M326"],
  },
  {
    key: "posters",
    label: "Film posters and programmes",
    description: "Posters, programme covers and lobby cards of the films.",
    shown: ["M036", "M513", "M081"],
  },
  {
    key: "people",
    label: "People",
    description: "Portraits of the people named in the archive, by surname.",
    shown: ["M233", "M229", "M238"],
  },
  {
    key: "places",
    label: "Places and contexts",
    description: "Places where Kaper lived, studied and worked, and other views, by town.",
    shown: ["M093", "M451", "M286"],
  },
];

export function mediaGroupAddress(key) {
  return `media.html?kind=${encodeURIComponent(key)}`;
}

/** The page as it opens: a list of the kinds, then a few items of each. */
export function renderMediaOverview(items) {
  const byId = new Map(items.map((item) => [item.id, item]));
  const totals = new Map(MEDIA_GROUPS.map((group) => [
    group.key,
    items.filter((item) => item.group === group.key).length,
  ]));
  const index = `<nav class="media-index" aria-label="Kinds of material">
      <ul>${MEDIA_GROUPS.map((group) => `<li><a href="${mediaGroupAddress(group.key)}"><span>${escapeHtml(group.label)}</span> <span class="media-index__count">${totals.get(group.key)}</span></a></li>`).join("")}</ul>
    </nav>`;
  return index + MEDIA_GROUPS.map((group) => {
    const total = totals.get(group.key);
    const shown = group.shown.map((id) => byId.get(id)).filter(Boolean);
    const all = `<a class="button button--ghost button--small" href="${mediaGroupAddress(group.key)}" aria-label="See all ${total}: ${escapeHtml(group.label)}">See all ${total}</a>`;
    return `<section class="media-group" aria-labelledby="media-group-${group.key}">
      <div class="media-group__heading">
        <div>
          <h2 id="media-group-${group.key}"><a href="${mediaGroupAddress(group.key)}">${escapeHtml(group.label)}</a></h2>
          <p>${escapeHtml(group.description)}</p>
        </div>
        ${all}
      </div>
      <div class="gallery-grid">${renderMediaList(shown, 3)}</div>
    </section>`;
  }).join("");
}

/* Recordings and films have no picture of their own here, so they stand in rows,
   as works do: the year of the work, the title, who plays or sings, and where
   the link leads. */
const isMediaRow = (item) => item.group === "recordings" || item.group === "video";

const MEDIA_HOSTS = {
  "www.youtube.com": "on YouTube",
  "open.spotify.com": "on Spotify",
  "archive.org": "at the Internet Archive",
  "staremelodie.pl": "at Stare Melodie",
  "www.filmportal.de": "at filmportal.de",
  "digitaler-lesesaal.bundesarchiv.de": "at the Bundesarchiv",
  "www.pbs.org": "at PBS",
};

function mediaRowAction(item) {
  const external = safeExternalUrl(item.externalUrl);
  if (external) {
    const verb = item.mediaType === "video" ? "Watch" : "Listen";
    const label = [verb, MEDIA_HOSTS[new URL(external).hostname]].filter(Boolean).join(" ");
    return `<a href="${escapeHtml(external)}" target="_blank" rel="noreferrer" aria-label="${escapeHtml(`${label}: ${item.title}`)}">${escapeHtml(label)} <span aria-hidden="true">↗</span></a>`;
  }
  if (item.mediaType === "audio" && item.assetPath) {
    return `<audio controls preload="metadata" src="${escapeHtml(item.assetPath)}" aria-label="Play ${escapeHtml(item.title)}">Your browser does not support audio.</audio>`;
  }
  return "";
}

/** The caption without the title it opens with: “Zgaś lampę!” played by… */
function mediaRowText(item) {
  const caption = item.publicCaption || item.description || "";
  const rest = caption.match(/^“[^”]*”,? ((?:played|sung)\b.*)$/s)?.[1];
  return rest ? rest[0].toUpperCase() + rest.slice(1) : caption;
}

function renderMediaRow(item, headingLevel) {
  const title = item.mediaType === "image" ? item.title : item.title.split(" — ")[0];
  const action = mediaRowAction(item);
  return `<article class="media-row"${periodAttribute(item.periods || item.period)} data-media-id="${escapeHtml(item.id)}">
    <div class="media-row__year">${escapeHtml(item.year || "")}</div>
    <div class="media-row__identity">
      <h${headingLevel}><a href="${recordUrl("media", item.id)}">${escapeHtml(title)}</a></h${headingLevel}>
      <p>${escapeHtml(mediaRowText(item))}</p>
      <div class="meta-row">${mediaKindBadge(item)}${periodBadge(item.periods || item.period)}${safeExternalUrl(item.externalUrl) ? "" : mediaRightsBadge(item)}</div>
    </div>
    ${action ? `<div class="media-row__action">${action}</div>` : ""}
  </article>`;
}

/** Cards for what can be seen, rows for what is heard or watched elsewhere. */
export function renderMediaList(items, headingLevel = 2) {
  let markup = "";
  let rows = "";
  const closeRows = () => {
    if (rows) markup += `<div class="media-rows">${rows}</div>`;
    rows = "";
  };
  for (const item of items) {
    if (isMediaRow(item)) rows += renderMediaRow(item, headingLevel);
    else {
      closeRows();
      markup += renderMediaIndexCard(item, headingLevel);
    }
  }
  closeRows();
  return markup;
}

export function renderMediaIndexCard(item, headingLevel = 2) {
  const heading = headingLevel === 3 ? "h3" : "h2";
  const external = safeExternalUrl(item.externalUrl);
  const isLocalVisual = Boolean(item.assetPath && item.storageType !== "external" && item.mediaType !== "audio");
  const isFairUse = mediaIsFairUse(item);
  const preview = mediaPreview(item, {
    sizes: "(max-width: 680px) calc(100vw - 2rem), (max-width: 1100px) 46vw, 27rem",
  });
  const previewMarkup = isLocalVisual
    ? `<a class="media-card__preview-link" href="${recordUrl("media", item.id)}" aria-label="View media record: ${escapeHtml(item.title)}">${preview}</a>`
    : preview;
  return `<article class="media-card" data-media-id="${escapeHtml(item.id)}">
    <figure>${previewMarkup}</figure>
    <div class="media-card__body">
      <div class="meta-row">${mediaKindBadge(item)}${periodBadge(item.periods || item.period)}${mediaRightsBadge(item)}</div>
      <${heading} class="media-card__title"><a href="${recordUrl("media", item.id)}">${escapeHtml(item.title)}</a></${heading}>
      <p>${escapeHtml(item.publicCaption || item.description || "")}</p>
      ${isFairUse ? renderMediaDisclosure(item, item.sourceRefs || [], {
        compact: true,
        fairUseResolutionLabel: "Low-resolution copy",
        includeTitle: false,
        includeCaption: false,
        includeRightsBadge: false,
        includeFullRightsNote: false,
      }) : ""}
      <div class="media-card__actions">
        <a href="${recordUrl("media", item.id)}">View record</a>
        ${external ? `<a href="${escapeHtml(external)}" target="_blank" rel="noreferrer">${escapeHtml(externalMediaActionLabel(item))} <span aria-hidden="true">↗</span></a>` : ""}
        <span class="media-card__id">${escapeHtml(item.id)}</span>
      </div>
    </div>
  </article>`;
}
