import {
  certaintyBadge,
  escapeHtml,
  externalMediaActionLabel,
  formatDate,
  humanize,
  mediaIsFairUse,
  mediaPreview,
  mediaRightsBadge,
  periodAttribute,
  periodBadge,
  recordUrl,
  renderMediaDisclosure,
  safeExternalUrl,
  scopeBadge,
  sourceDateRoleLabel,
  sourceTypeIconFamily,
  sourceTypeLabel,
  typeBadge,
  responsiveImage,
  registerImageDerivatives,
} from "./core.js?v=81a2cb0fd7";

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

function compareMedia(itemA, itemB) {
  return Number(itemA.sortOrder || 99999) - Number(itemB.sortOrder || 99999)
    || String(itemA.title).localeCompare(String(itemB.title));
}

export function curatedMediaOrder(items) {
  const collections = items.filter((item) => item.mediaType === "document_gallery").sort(compareMedia);
  const images = items.filter((item) => item.mediaType === "image").sort(compareMedia);
  const references = items.filter((item) => ["video", "audio", "sheet music"].includes(item.mediaType)).sort(compareMedia);
  const other = items.filter((item) => !["document_gallery", "image", "video", "audio", "sheet music"].includes(item.mediaType)).sort(compareMedia);
  const result = [...collections];
  let imageIndex = 0;
  let referenceIndex = 0;
  while (imageIndex < images.length || referenceIndex < references.length) {
    result.push(...images.slice(imageIndex, imageIndex + 2));
    imageIndex += 2;
    if (referenceIndex < references.length) result.push(references[referenceIndex++]);
  }
  return [...result, ...other];
}

export function sortMediaIndex(items) {
  return [...items].sort(compareMedia);
}

export function renderMediaResultsCount({ shown, matched, scope, publicTotal, filtered = false }) {
  const noun = (() => {
    if (scope === "selected") {
      return `${filtered ? "matching " : ""}curated ${matched === 1 ? "item" : "items"}`;
    }
    if (scope === "external_link_only") {
      return `${filtered ? "matching " : ""}external ${matched === 1 ? "reference" : "references"}`;
    }
    if (filtered) return `matching ${matched === 1 ? "record" : "records"}`;
    return `public media ${matched === 1 ? "record" : "records"}`;
  })();
  const total = scope !== "all" || filtered
    ? `<span class="results-bar__scope">${publicTotal} public media ${publicTotal === 1 ? "record" : "records"} in total</span>`
    : "";
  return `<strong>Showing ${shown}</strong> of ${matched} ${noun}${total ? ` ${total}` : ""}`;
}

export function renderMediaIndexCard(item) {
  const external = safeExternalUrl(item.externalUrl);
  const isGallery = item.mediaType === "document_gallery" && Array.isArray(item.assetPaths) && item.assetPaths.length > 1;
  const isLocalVisual = Boolean(item.assetPath && item.storageType !== "external" && item.mediaType !== "audio");
  const isFairUse = mediaIsFairUse(item);
  const preview = mediaPreview(item, {
    sizes: "(max-width: 680px) calc(100vw - 2rem), (max-width: 1100px) 46vw, 27rem",
  });
  const previewMarkup = isGallery
    ? `<a class="media-card__image-link" href="${recordUrl("media", item.id)}">${preview}<span>Open gallery · ${item.assetPaths.length} images</span></a>`
    : (isLocalVisual
      ? `<a class="media-card__preview-link" href="${recordUrl("media", item.id)}" aria-label="View media record: ${escapeHtml(item.title)}">${preview}</a>`
      : preview);
  return `<article class="media-card" data-media-id="${escapeHtml(item.id)}">
    <figure>${previewMarkup}</figure>
    <div class="media-card__body">
      <div class="meta-row">${typeBadge(item.mediaType)}${periodBadge(item.periods || item.period)}${mediaRightsBadge(item)}</div>
      <h2><a href="${recordUrl("media", item.id)}">${escapeHtml(item.title)}</a></h2>
      <p>${escapeHtml(item.publicCaption || item.description || "")}</p>
      ${isFairUse ? renderMediaDisclosure(item, item.sourceRefs || [], {
        compact: true,
        fairUseResolutionLabel: "Low-resolution copy",
        includeTitle: false,
        includeCaption: false,
        includeRightsBadge: false,
        includeFullRightsNote: false,
      }) : ""}
      <div class="card__footer"><span>${escapeHtml(humanize(item.category || item.mediaType))}</span><span>${escapeHtml(item.id)}</span></div>
      <div class="media-card__actions">
        <a href="${recordUrl("media", item.id)}">${isGallery ? `Open gallery (${item.assetPaths.length})` : "View record"} <span aria-hidden="true">→</span></a>
        ${external ? `<a href="${escapeHtml(external)}" target="_blank" rel="noreferrer">${escapeHtml(externalMediaActionLabel(item))} <span aria-hidden="true">↗</span></a>` : ""}
      </div>
    </div>
  </article>`;
}
