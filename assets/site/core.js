const DATA_ROOT = "data/public/v1/";
const SITE_INDEX_ROOT = "data/site/indexes/";
let imageDerivatives = Object.freeze({});

export function registerImageDerivatives(mapping) {
  imageDerivatives = mapping && typeof mapping === "object" ? mapping : Object.freeze({});
}

export const TABLE_FILES = Object.freeze({
  people: "people.json",
  organizations: "organizations.json",
  sources: "sources.json",
  media: "media.json",
  works: "works.json",
  films: "films.json",
  songs: "songs.json",
  otherWorks: "other-works.json",
  titleVariants: "title-variants.json",
  workRelations: "work-relations.json",
  timelineEvents: "timeline-events.json",
  places: "places.json",
  contributions: "contributions.json",
  personNameVariants: "person-name-variants.json",
});

const tableCache = new Map();
const siteIndexCache = new Map();
let manifestPromise;

const SITE_INDEX_FILES = Object.freeze({
  works: "works.json",
  people: "people.json",
  media: "media.json",
  sources: "sources.json",
  timeline: "timeline.json",
});

export function loadManifest() {
  if (!manifestPromise) {
    const url = new URL(`${DATA_ROOT}manifest.json`, document.baseURI);
    // The manifest is the small, mutable pointer to the current public data
    // release. Revalidate it on every page load; individual tables can then be
    // cached safely under a content-derived URL.
    manifestPromise = fetch(url, { cache: "no-cache" }).then(async (response) => {
      if (!response.ok) throw new Error(`Could not load public manifest (${response.status})`);
      return response.json();
    });
  }
  return manifestPromise;
}

function tableVersion(manifest, filename) {
  const file = manifest?.files?.find((item) => item.file === filename);
  return typeof file?.sha256 === "string" ? file.sha256.slice(0, 12) : "";
}

export async function loadTable(name) {
  if (!TABLE_FILES[name]) throw new Error(`Unknown public table: ${name}`);
  if (!tableCache.has(name)) {
    const filename = TABLE_FILES[name];
    tableCache.set(
      name,
      loadManifest().then(async (manifest) => {
        const url = new URL(`${DATA_ROOT}${filename}`, document.baseURI);
        const version = tableVersion(manifest, filename);
        if (version) url.searchParams.set("v", version);
        const response = await fetch(url);
        if (!response.ok) {
          throw new Error(`Could not load ${filename} (${response.status})`);
        }
        const payload = await response.json();
        if (!Array.isArray(payload.records)) {
          throw new Error(`${filename} has an invalid public payload`);
        }
        return payload.records;
      }),
    );
  }
  return tableCache.get(name);
}

export async function loadTables(names) {
  const entries = await Promise.all(
    names.map(async (name) => [name, await loadTable(name)]),
  );
  return Object.fromEntries(entries);
}

/** Load the small, presentation-oriented payload for one browse page. */
export async function loadSiteIndex(name) {
  const filename = SITE_INDEX_FILES[name];
  if (!filename) throw new Error(`Unknown site index: ${name}`);
  if (!siteIndexCache.has(name)) {
    const url = new URL(`${SITE_INDEX_ROOT}${filename}`, document.baseURI);
    siteIndexCache.set(name, fetch(url, { cache: "no-cache" }).then(async (response) => {
      if (!response.ok) throw new Error(`Could not load catalogue index ${filename} (${response.status})`);
      const payload = await response.json();
      if (!Array.isArray(payload.records) || payload.count !== payload.records.length) {
        throw new Error(`${filename} has an invalid catalogue-index payload`);
      }
      return payload;
    }));
  }
  return siteIndexCache.get(name);
}

export function indexById(records) {
  return new Map(records.map((record) => [record.id, record]));
}

export function escapeHtml(value = "") {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function safeExternalUrl(value) {
  if (!value) return null;
  if (/[\r\n]/.test(String(value))) return null;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}

export function recordUrl(type, id) {
  return `records/${encodeURIComponent(type)}/${encodeURIComponent(id)}/`;
}

// Research and credit notes name other records by identifier — “SRC0758”,
// “M060”. Each identifier of a type that has its own page becomes a link to
// it. A matrix number such as M519-1 is not a Media record, so an identifier
// joined to a hyphen or a further character is left as text;
// tests/test_note_record_links.py checks that every one that is linked exists.
const NOTE_RECORD_ID = /(?<![\w-])(SRC\d{4}|ORG\d{3}|W-[SFO]\d{3}|M\d{3}|P\d{3})(?![\w-])/g;
const NOTE_RECORD_TYPES = [
  ["SRC", "source"], ["ORG", "organization"], ["W-", "work"], ["M", "media"], ["P", "person"],
];

export function linkRecordIds(text = "") {
  return escapeHtml(text).replace(NOTE_RECORD_ID, (id) => {
    const type = NOTE_RECORD_TYPES.find(([prefix]) => id.startsWith(prefix))[1];
    return `<a href="${recordUrl(type, id)}">${id}</a>`;
  });
}

// Letters are matched as Unicode, so “České Budějovice” keeps its own capitals.
export function humanize(value = "") {
  return String(value)
    .replaceAll("_", " ")
    .replace(/(^|[^\p{L}\p{N}_’'])(\p{L})/gu, (_, before, letter) => before + letter.toUpperCase());
}

export function certaintyBadge(certainty) {
  if (!certainty) return "";
  const key = String(certainty).toLowerCase().replaceAll(" ", "_");
  return `<span class="badge badge--certainty badge--${escapeHtml(key)}">${escapeHtml(humanize(certainty))}</span>`;
}

export const PERIOD_META = Object.freeze({
  warsaw: Object.freeze({ label: "Warsaw", range: "1902–1926" }),
  european: Object.freeze({ label: "European", range: "1926–1934" }),
  hollywood: Object.freeze({ label: "Hollywood", range: "1935–1939" }),
});
export const PERIOD_ORDER = Object.freeze(Object.keys(PERIOD_META));

export function periodValues(value) {
  const raw = Array.isArray(value)
    ? value
    : (value && typeof value === "object"
      ? (value.periods || [value.period])
      : [value]);
  return [...new Set(raw
    .filter(Boolean)
    .map((item) => String(item).toLowerCase().replaceAll(" ", "_")))];
}

export function periodLabel(period) {
  const key = periodValues(period)[0];
  const meta = PERIOD_META[key];
  return meta ? `${meta.label}, ${meta.range}` : humanize(period);
}

export function matchesPeriod(record, selectedPeriod) {
  return !selectedPeriod || periodValues(record).includes(selectedPeriod);
}

// Written on a row or card so that its year takes the colour of the period.
// A record that spans two periods has no single colour and gets none.
export function periodAttribute(period) {
  const keys = periodValues(period);
  return keys.length === 1 ? ` data-period="${escapeHtml(keys[0])}"` : "";
}

export function periodBadge(period) {
  return periodValues(period)
    .map((key) => {
      const meta = PERIOD_META[key];
      const label = meta?.label || humanize(key);
      const fullLabel = periodLabel(key);
      return `<span class="badge badge--period" data-period="${escapeHtml(key)}" title="${escapeHtml(fullLabel)}">${escapeHtml(label)}</span>`;
    })
    .join("");
}

// A language was being drawn with the period badge — the one that says Warsaw,
// European, Hollywood. Given "de" it produced a period plaque reading "De", with
// "De" as its accessible name too, so a reader was told a two-letter word and
// nothing about what it meant. Languages get their own mark, and it says the
// language in full.
const LANGUAGE_NAMES = Object.freeze({
  de: "German",
  en: "English",
  fr: "French",
  pl: "Polish",
  it: "Italian",
  es: "Spanish",
  cs: "Czech",
  hu: "Hungarian",
  nl: "Dutch",
  ru: "Russian",
  sv: "Swedish",
  da: "Danish",
  yi: "Yiddish",
});

export function languageName(code) {
  const key = String(code || "").toLowerCase().trim();
  return LANGUAGE_NAMES[key] || humanize(code);
}

export function languageBadge(code) {
  if (!code) return "";
  const name = languageName(code);
  return `<span class="badge badge--language" title="${escapeHtml(name)}">${escapeHtml(name)}</span>`;
}

export function typeBadge(type) {
  if (!type) return "";
  return `<span class="badge badge--type">${escapeHtml(humanize(type))}</span>`;
}

// The five headings the timeline sorts its events under, and the key each
// stored category belongs to.
const CATEGORY_GROUPS = {
  birth_family: "life", family: "life", religion_identity: "life", military: "life", citizenship: "life",
  education: "education", law_studies: "education", music_education: "education",
  composition: "music", warsaw_music: "music", concert_life: "music", recording: "music",
  publication: "music", performance: "music", berlin: "music",
  film_career: "career", hollywood: "career", professional_network: "career",
  collaboration: "career", paris: "career", reception: "career",
  migration: "migration", refugee_support: "migration",
};
export const GROUP_LABELS = {
  life: "Life & family",
  education: "Education",
  music: "Music & performance",
  career: "Film & career",
  migration: "Migration",
};
export const GROUP_ORDER = ["life", "education", "music", "career", "migration"];

export function eventGroup(event) {
  return CATEGORY_GROUPS[event.category] || (event.eventType === "life" ? "life" : "career");
}

// The badge names the kind of item: a portrait, a press clipping, a poster.
// Two categories say less than the medium does, so there the medium stands.
const MEDIA_KIND_LABELS = Object.freeze({
  "document gallery": "Gallery",
  "film still / publicity card": "Film still or card",
  "place / context image": "",
  "audio/video reference": "",
});

export function mediaKindBadge(item) {
  const category = item?.category || "";
  return typeBadge(MEDIA_KIND_LABELS[category] ?? category) || typeBadge(item?.mediaType);
}

export function scopeBadge(scope) {
  if (scope !== "context_only") return "";
  return '<span class="badge badge--context">Context record</span>';
}

// Every source in the archive carries an assessment of how much weight it can
// bear and whether its own attribution was accepted without reservation. Both
// judgements were recorded and neither was ever shown, so a YouTube upload and
// a National Digital Archive negative were cited on identical rows. The
// assessment is stated in full on the source's own record, where a reader is
// weighing that source; in the citation lists on other records only the
// exception is flagged, because a mark carried by three quarters of the rows
// tells a reader nothing.
const SOURCE_RELIABILITY_LABELS = Object.freeze({
  high: "High",
  medium: "Medium",
  low: "Low",
});
const SOURCE_STATUS_LABELS = Object.freeze({
  verified: "Verified",
  verified_with_attribution_note: "Verified, with an attribution note",
});

export function sourceReliabilityLabel(reliability) {
  if (!reliability) return "";
  const key = String(reliability).toLowerCase().trim();
  return SOURCE_RELIABILITY_LABELS[key] || humanize(reliability);
}

export function sourceStatusLabel(status) {
  if (!status) return "";
  const key = String(status).toLowerCase().trim();
  return SOURCE_STATUS_LABELS[key] || humanize(status);
}

// Authority control was recorded as a stack of "SCHEME: url" lines, one string
// per record, and every reader of it had to parse that string. It is now a list
// of {scheme, url}, so the label a reader sees is held in one place instead of
// being retyped into the data — which is how the same Library of Congress
// provider register came to sit in the field under two different names.
export const AUTHORITY_SCHEME_LABELS = Object.freeze({
  lcnaf: "LCNAF",
  gnd: "GND",
  bnf: "BnF",
  bn: "BN",
  nukat: "NUKAT",
  nta: "NTA",
  lc_providers: "LC Providers",
  viaf: "VIAF",
  isni: "ISNI",
  wikidata: "Wikidata",
  musicbrainz: "MusicBrainz",
});

function linkList(value, labelFor) {
  return (Array.isArray(value) ? value : [])
    .map((entry) => {
      if (!entry) return null;
      const url = safeExternalUrl(entry.url);
      const label = labelFor(entry);
      return url && label ? { label, url } : null;
    })
    .filter(Boolean);
}

export function authorityLinkList(value) {
  return linkList(
    value,
    (entry) => AUTHORITY_SCHEME_LABELS[entry.scheme] || humanize(entry.scheme),
  );
}

// A contextual link carries its own label, because what the page is — an
// official website, a finding aid — does not follow from its host.
export function referenceLinkList(value) {
  return linkList(value, (entry) => String(entry.label || "").trim());
}

export function sourceReliabilityBadge(reliability) {
  if (String(reliability || "").toLowerCase().trim() !== "low") return "";
  return '<span class="badge badge--reliability badge--reliability-low" title="Cited for what it shows; not relied on alone.">Low reliability</span>';
}

// One vocabulary for source types, carrying both grammatical numbers. The
// singular names a single record — the badge on its card, the filter option and
// the catalogue row; the plural heads a group of them in the source ledger. The
// two lived in separate modules until now and had drifted apart in more than
// number: one spelled "Sheet-music catalogue" and the other "Sheet music
// catalogues". Four pairs are not mechanical, so both forms are written out
// rather than derived, and no type can acquire one form without the other.
export const SOURCE_TYPES = Object.freeze({
  archival_digital_record: { one: "Archival digital record", many: "Archival digital records" },
  archival_document: { one: "Archival document", many: "Archival documents" },
  archival_manuscript_holding: { one: "Archival manuscript holding", many: "Archival manuscript holdings" },
  archival_photograph: { one: "Archival photograph", many: "Archival photographs" },
  authority_record: { one: "Authority record", many: "Authority records" },
  book: { one: "Book", many: "Books" },
  copyright_catalogue: { one: "Copyright catalogue", many: "Copyright catalogues" },
  digital_collection_item: { one: "Digital collection item", many: "Digital collection items" },
  filmographic_database: { one: "Filmographic database", many: "Filmographic databases" },
  image_or_photograph: { one: "Image or photograph", many: "Images and photographs" },
  online_audio_source: { one: "Online audio", many: "Online audio" },
  online_database: { one: "Online database", many: "Online databases" },
  online_video_source: { one: "Online video", many: "Online video" },
  other: { one: "Other source", many: "Other sources" },
  periodical_article: { one: "Periodical article", many: "Periodical articles" },
  press_item: { one: "Press item", many: "Press items" },
  // A catalogued disc heard on an upload is not the same kind of source as an
  // upload with no disc behind it, so the group keeps the shorter heading.
  recording_discographic_source: { one: "Recording or discographic source", many: "Recordings" },
  secondary_literature: { one: "Secondary literature", many: "Secondary literature" },
  sheet_music: { one: "Sheet music", many: "Sheet music" },
  sheet_music_catalogue: { one: "Sheet-music catalogue", many: "Sheet-music catalogues" },
  sound_recording_catalogue: { one: "Sound-recording catalogue", many: "Sound-recording catalogues" },
  soundtrack_database: { one: "Soundtrack database", many: "Soundtrack databases" },
  visual_document: { one: "Visual document", many: "Visual documents" },
  web_page: { one: "Web page", many: "Web pages" },
  wikimedia_article_page: { one: "Wikipedia article", many: "Wikipedia articles" },
  wikimedia_commons_file: { one: "Wikimedia Commons file", many: "Wikimedia Commons files" },
});

// The source index uses ten deliberately broad visual families, not one icon
// per technical type. The written type remains visible, while the icon makes a
// list of hundreds of records easier to scan. Keep the mapping beside the
// source vocabulary so a type cannot acquire a public label without also
// acquiring a visual family. "other" is retained as a defensive fallback; it
// is not currently used by a published Source record.
export const SOURCE_TYPE_ICON_FAMILIES = Object.freeze({
  archival_digital_record: "archive",
  archival_document: "archive",
  archival_manuscript_holding: "archive",
  archival_photograph: "visual",
  authority_record: "authority",
  book: "publication",
  copyright_catalogue: "register",
  digital_collection_item: "archive",
  filmographic_database: "film",
  image_or_photograph: "visual",
  online_audio_source: "audio",
  online_database: "web",
  online_video_source: "film",
  other: "register",
  periodical_article: "publication",
  press_item: "press",
  recording_discographic_source: "audio",
  secondary_literature: "publication",
  sheet_music: "score",
  sheet_music_catalogue: "register",
  sound_recording_catalogue: "register",
  soundtrack_database: "film",
  visual_document: "visual",
  web_page: "web",
  wikimedia_article_page: "web",
  wikimedia_commons_file: "visual",
});

export function sourceTypeIconFamily(value) {
  return SOURCE_TYPE_ICON_FAMILIES[value || "other"] || SOURCE_TYPE_ICON_FAMILIES.other;
}

export function sourceTypeLabel(value) {
  return SOURCE_TYPES[value || "other"]?.one || humanize(value);
}

export function sourceTypePluralLabel(value) {
  return SOURCE_TYPES[value || "other"]?.many || humanize(value);
}

// A source record used the generic type badge, which builds its text from the
// technical name: "Image Or Photograph", "Recording Discographic Source". The
// curated wording already existed for the same values in the catalogue and the
// ledger, so the card disagreed with every other surface that named its type.
export function sourceTypeBadge(value) {
  if (!value) return "";
  return `<span class="badge badge--type">${escapeHtml(sourceTypeLabel(value))}</span>`;
}

// What the recorded date represents. Held here for the same reason as the type
// vocabulary: the catalogue and the record card each carried a copy, and three
// of the eleven entries had already drifted.
export const SOURCE_DATE_ROLE_LABELS = Object.freeze({
  catalogue_volume: "Catalogue volume",
  creation: "Creation of the object",
  data_currency: "Currency of the described data",
  described_item: "Described item",
  digital_publication: "Digital publication",
  digitization: "Digitization",
  issue: "Issue or edition",
  publication: "Publication",
  record_creation: "Creation of the catalogue record",
  record_update: "Update of the catalogue record",
  recording: "Recording",
});

export function sourceDateRoleLabel(value) {
  return SOURCE_DATE_ROLE_LABELS[value] || humanize(value || "");
}

const RIGHTS_LABELS = Object.freeze({
  public_domain: "Public domain",
  open_licence: "Open licence",
  provider_terms: "Reuse under provider terms",
  permission_granted: "Permission granted",
  own_work: "Own work",
  permission_needed_or_fair_use_claimed: "Rights not cleared",
  external_content_not_rehosted: "External content, not hosted",
  copyright_undetermined: "Copyright undetermined",
  restricted: "Restricted use",
  mixed_rights: "Mixed rights",
});

export function rightsLabel(status, note = "") {
  if (!status) return "Rights information";
  const key = String(status).toLowerCase().trim().replaceAll(" ", "_");
  const normalizedNote = String(note).toLowerCase();
  if (key === "permission_needed_or_fair_use_claimed" && /fair[ -]use/.test(normalizedNote)) return "Fair use";
  return RIGHTS_LABELS[key] || humanize(status);
}

export function rightsBadge(status, note = "") {
  if (!status) return "";
  const key = String(status).toLowerCase().trim().replaceAll(" ", "_");
  return `<span class="badge badge--rights badge--${escapeHtml(key)}">${escapeHtml(rightsLabel(status, note))}</span>`;
}

export function mediaIsFairUse(media) {
  return Boolean(
    media?.assetPath
    && String(media.rightsStatus || "").toLowerCase().trim().replaceAll(" ", "_") === "permission_needed_or_fair_use_claimed"
    && /fair[ -]use/i.test(String(media.rightsNote || ""))
  );
}

export function mediaRightsLabel(media) {
  if (mediaIsFairUse(media)) return "Fair use";
  return rightsLabel(media?.rightsStatus, media?.rightsNote);
}

export function mediaRightsBadge(media) {
  if (!media?.rightsStatus) return "";
  const key = String(media.rightsStatus).toLowerCase().trim().replaceAll(" ", "_");
  return `<span class="badge badge--rights badge--${escapeHtml(key)}">${escapeHtml(mediaRightsLabel(media))}</span>`;
}

function conciseRightsRationale(note = "") {
  const sentences = String(note).match(/[^.!?]+[.!?]+|[^.!?]+$/g)?.map((sentence) => sentence.trim()).filter(Boolean) || [];
  const preferred = sentences.find((sentence) => (
    /low[- ]resolution|reduced[- ]resolution/i.test(sentence)
    && /scholarly|contextual|identification|criticism|commentary|documentation|discussion/i.test(sentence)
    && /use|used|published|approved|reproduce|shown|treat/i.test(sentence)
  ));
  return preferred || sentences.find((sentence) => (
    /fair[ -]use|low[- ]resolution|reduced[- ]resolution|scholarly|contextual|identification|criticism|documentation/i.test(sentence)
    && /use|used|published|approved|reproduce|shown|treat/i.test(sentence)
  )) || sentences[0] || "";
}

function creditIncludesFairUseRationale(credit = "") {
  return /low[- ]resolution|reduced[- ]resolution/i.test(credit)
    && /scholarly|contextual|identification|criticism|commentary|documentation|discussion/i.test(credit);
}

export function renderMediaDisclosure(media, sources = [], {
  compact = false,
  fairUseResolutionLabel = "Reduced copy",
  includeCaption = true,
  includeCredit = true,
  includeFullRightsNote = true,
  includeRationale = true,
  includeResolutionLabel = true,
  includeRightsBadge = true,
  includeTitle = true,
  includeSource = true,
} = {}) {
  if (!media) return "";
  const source = sources.find((item) => item?.id) || null;
  const sourceExternal = safeExternalUrl(media.externalUrl)
    || safeExternalUrl(source?.primaryUrl)
    || safeExternalUrl(source?.accessUrl);
  const sourceRecordHref = source?.id ? recordUrl("source", source.id) : "";
  const caption = media.publicCaption || media.description || "";
  const credit = media.publicCreditLine || "";
  const rationale = media.rightsNote || "";
  const conciseRationale = mediaIsFairUse(media) && !creditIncludesFairUseRationale(credit)
    ? conciseRightsRationale(rationale)
    : "";
  const fullRationale = rationale && rationale !== conciseRationale;
  const metaContent = [
    includeRightsBadge ? mediaRightsBadge(media) : "",
    mediaIsFairUse(media) && includeResolutionLabel ? `<span class="media-disclosure__resolution">${escapeHtml(fairUseResolutionLabel)}</span>` : "",
    includeSource && sourceRecordHref ? `<a href="${escapeHtml(sourceRecordHref)}">Source ${escapeHtml(source.id)}</a>` : "",
    includeSource && sourceExternal ? `<a href="${escapeHtml(sourceExternal)}" target="_blank" rel="noreferrer">${sourceRecordHref ? "Open source" : "Original source"} <span aria-hidden="true">↗</span></a>` : "",
  ].filter(Boolean).join("");
  return `<div class="media-disclosure${compact ? " media-disclosure--compact" : ""}">
    ${includeTitle ? `<a class="media-disclosure__title" href="${recordUrl("media", media.id)}">${escapeHtml(media.title || media.id)}</a>` : ""}
    ${includeCaption && caption && caption !== media.title ? `<p class="media-disclosure__caption">${escapeHtml(caption)}</p>` : ""}
    ${includeCredit && credit ? `<p class="media-disclosure__credit"><strong>Credit:</strong> ${escapeHtml(credit)}</p>` : ""}
    ${metaContent ? `<div class="media-disclosure__meta">${metaContent}</div>` : ""}
    ${compact && includeRationale && conciseRationale ? `<p class="media-disclosure__rationale"><strong>Use rationale:</strong> ${escapeHtml(conciseRationale)}</p>` : ""}
    ${compact && includeRationale && includeFullRightsNote && fullRationale ? `<details class="media-disclosure__details"><summary>Full rights and use note</summary><p>${escapeHtml(rationale)}</p></details>` : ""}
    ${!compact && includeRationale && rationale ? `<p class="media-disclosure__rationale">${mediaIsFairUse(media) ? "<strong>Use rationale:</strong> " : ""}${escapeHtml(rationale)}</p>` : ""}
  </div>`;
}

export function storageLabel(storageType) {
  const labels = {
    local: "Copy kept in the archive",
    multi_local_assets: "Gallery of copies kept in the archive",
    external: "External reference",
  };
  return labels[storageType] || humanize(storageType);
}

export function galleryScopeLabel(status) {
  const labels = {
    selected: "Curated selection",
    eligible: "Available in the archive",
    detail_only: "Shown on its own record only",
    external_link_only: "External reference",
  };
  return labels[status] || humanize(status);
}

export function formatDate(value) {
  if (!value) return "";
  const match = String(value).match(/^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?/);
  if (!match) return value;
  const [, year, month, day] = match;
  if (!month) return year;
  const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day || 1)));
  return new Intl.DateTimeFormat("en-GB", {
    day: day ? "numeric" : undefined,
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}

const UNDECOMPOSED_LETTERS = Object.freeze({
  "\u0142": "l",
  "\u0111": "d",
  "\u00f8": "o",
  "\u0153": "oe",
  "\u00e6": "ae",
});

export function normalizeSearch(value = "") {
  // Search must not turn on punctuation: a reader types "cosi cosa" for
  // "Così, cosa" and "gods chillun" for "God's Chillun". Apostrophes close up,
  // every other separator becomes one break, and diacritics are stripped.
  // Letters that carry their mark as part of the glyph do not decompose, so
  // they are folded by hand: without it "Wlast" never found Włast.
  return String(value)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[\u0142\u0111\u00f8\u0153\u00e6]/g, (letter) => UNDECOMPOSED_LETTERS[letter])
    .replace(/['’‘`´]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

// German titles are written both ways: Vergi\u00dfmeinnicht and Vergissmeinnicht,
// M\u00fchlhardt and Muehlhardt. Stripping the diacritic answers only half of that,
// so an index carries the transliterated form beside the plain one and a reader
// finds the record whichever spelling is typed.
const GERMAN_FOLDINGS = [
  [/\u00df/g, "ss"],
  [/\u00e4/g, "ae"],
  [/\u00f6/g, "oe"],
  [/\u00fc/g, "ue"],
  [/\u00c4/g, "Ae"],
  [/\u00d6/g, "Oe"],
  [/\u00dc/g, "Ue"],
];

export function indexText(value = "") {
  const plain = normalizeSearch(value);
  let transliterated = String(value);
  for (const [pattern, replacement] of GERMAN_FOLDINGS) {
    transliterated = transliterated.replace(pattern, replacement);
  }
  const folded = normalizeSearch(transliterated);
  return folded === plain ? plain : `${plain} ${folded}`;
}

// One ordering for the whole archive. The material is German, French, Polish
// and English at once, so browsing lists must not each fall back to a
// different collation: names and titles are compared with the same rules, and
// punctuation — the apostrophes, commas and guillemets that open many of these
// titles — is ignored rather than allowed to decide the order.
const TEXT_COLLATOR = new Intl.Collator("pl", {
  numeric: true,
  ignorePunctuation: true,
});

export function compareText(left, right) {
  return TEXT_COLLATOR.compare(String(left ?? ""), String(right ?? ""));
}

/** Filing title: the sort form when one is recorded, the display title otherwise. */
export function sortKey(record) {
  return String(record?.sortTitle || record?.title || "");
}

/** Filing name: the inverted form when one is recorded, the display name otherwise. */
export function nameKey(record) {
  return String(record?.sortName || record?.displayName || "");
}

/** Works by year, then by filing title, as the Works list prints them. */
export function compareWorks(left, right) {
  return Number(left?.year || 9999) - Number(right?.year || 9999)
    || compareText(sortKey(left), sortKey(right));
}

/** Events in the order of the timeline. */
export function compareEvents(left, right) {
  return String(left?.sortDate || left?.dateStart || "9999")
    .localeCompare(String(right?.sortDate || right?.dateStart || "9999"))
    || Number(left?.sortOrder || 0) - Number(right?.sortOrder || 0);
}

/** People under their surnames, as the People list prints them. */
export function comparePeople(left, right) {
  return compareText(nameKey(left), nameKey(right));
}

export function compareOrganizations(left, right) {
  return compareText(left?.displayName, right?.displayName);
}

/**
 * Free-text index for one Work.
 *
 * A reader searches for what the record shows: the title in any of the forms
 * the sources print, and everyone credited on it — the singer and the
 * conductor as much as the composer, and the publisher, label, ensemble or
 * studio. The archives that hold a manuscript are left out: they had no part
 * in the work. scripts/build_catalogue_indexes.py builds the index the page
 * loads by the same rule.
 */
const SEARCHABLE_HOUSE_ROLES = new Set([
  "publisher", "record_label", "production_company", "performer", "copyright_claimant",
]);

export function workSearchText(work, lookup = {}) {
  const {
    peopleById = new Map(),
    subtypeByWorkId = new Map(),
    contributionsById = new Map(),
    titleVariantsById = new Map(),
    organizationsById = new Map(),
  } = lookup;
  const subtype = subtypeByWorkId.get(work.id) || {};
  const variantIds = [
    ...getIds(work, "titleVariantIds"),
    ...getIds(subtype, "titleVariantIds"),
  ];
  const variantTitles = [...new Set(variantIds)]
    .map((id) => titleVariantsById.get(id))
    .filter(Boolean)
    .flatMap((variant) => [variant.variantTitle, variant.titleAsSource]);

  const creditNames = [];
  for (const contributionId of getIds(work, "contributionIds")) {
    const contribution = contributionsById.get(contributionId);
    const personIds = getIds(contribution, "personIds");
    const houseIds = SEARCHABLE_HOUSE_ROLES.has(contribution?.role)
      ? getIds(contribution, "organizationIds")
      : [];
    if (!personIds.length && !houseIds.length) continue;
    creditNames.push(contribution.nameAsPrinted);
    for (const houseId of houseIds) creditNames.push(organizationsById.get(houseId)?.displayName);
    for (const personId of personIds) {
      const person = peopleById.get(personId);
      if (person) creditNames.push(person.displayName, person.authorizedName);
    }
  }
  for (const person of getIds(work, "personIds").map((id) => peopleById.get(id))) {
    if (person) creditNames.push(person.displayName);
  }

  return indexText([
    work.title,
    work.sortTitle,
    ...variantTitles,
    work.year,
    work.workType,
    ...periodValues(work),
    ...creditNames,
    subtype.genre,
    subtype.lyricistAsPrinted,
  ].filter(Boolean).join(" "));
}

// How a person enters this archive. The role fields describe who someone was;
// these families describe what the sources credit them with here, which is what
// a reader filters by. People documented only through dated events — a teacher,
// a relative, a studio head Kaper worked under — keep a family of their own so
// that no filter hides them.
export const PERSON_FUNCTIONS = Object.freeze({
  creators: Object.freeze({
    label: "Creators",
    roles: Object.freeze([
      "composer",
      "lyricist",
      "arranger",
      "music_contributor_role_unresolved",
    ]),
    described: Object.freeze([
      "composer",
      "lyricist",
      "arranger",
      "poet",
      "satirist",
      "screenwriter",
      "writer",
    ]),
  }),
  performers: Object.freeze({
    label: "Performers",
    roles: Object.freeze(["performer", "conductor", "actor"]),
    described: Object.freeze([
      "performer",
      "singer",
      "pianist",
      "violinist",
      "conductor",
      "bandleader",
      "actor",
      "comedian",
    ]),
  }),
  film: Object.freeze({
    label: "Film production",
    roles: Object.freeze([
      "film_director",
      "music_director",
      "producer",
      "associate_producer",
      "dialogue_director",
    ]),
    described: Object.freeze([
      "film director",
      "producer",
      "studio executive",
      "studio founder",
      "animator",
      "talent agent",
    ]),
  }),
  documented: Object.freeze({
    label: "Family",
    roles: Object.freeze([]),
    described: Object.freeze([]),
  }),
});

export const PERSON_FUNCTION_ORDER = Object.freeze(Object.keys(PERSON_FUNCTIONS));

const FUNCTION_BY_ROLE = new Map(
  Object.entries(PERSON_FUNCTIONS).flatMap(([key, family]) =>
    family.roles.map((role) => [role, key])),
);

const FUNCTION_BY_DESCRIBED_ROLE = new Map(
  Object.entries(PERSON_FUNCTIONS).flatMap(([key, family]) =>
    family.described.map((role) => [role, key])),
);

/** "Showing 36 of 315 works", "5 works" once all are on the page. */
export function resultsCount(shown, total, [singular, plural]) {
  const noun = total === 1 ? singular : plural;
  if (shown >= total) return `<strong>${total}</strong> ${noun}`;
  return `<strong>Showing ${shown}</strong> of ${total} ${noun}`;
}

export function functionLabel(key) {
  return PERSON_FUNCTIONS[key]?.label || humanize(key);
}

/**
 * The families a person belongs to, in a stable order.
 *
 * Credits come first, because they are what the sources prove. Someone the
 * archive holds only through a dated event still has a place: a pianist who
 * played at the school concert, a producer Kaper worked under, are filed by
 * the role their record states. Only a person with neither — a family member,
 * say — falls to the residual family, which exists so that no filter hides
 * anybody.
 */
export function personFunctions(person, contributionsById = new Map()) {
  const credited = new Set();
  for (const contributionId of getIds(person, "contributionIds")) {
    const contribution = contributionsById.get(contributionId);
    if (!contribution) continue;
    const family = FUNCTION_BY_ROLE.get(contribution.role);
    if (family) credited.add(family);
  }
  if (credited.size) return PERSON_FUNCTION_ORDER.filter((key) => credited.has(key));

  const described = new Set();
  const roles = person?.roles?.length
    ? person.roles
    : [person?.primaryRole].filter(Boolean);
  for (const role of roles) {
    const family = FUNCTION_BY_DESCRIBED_ROLE.get(role);
    if (family) described.add(family);
  }
  if (!described.size) described.add("documented");
  return PERSON_FUNCTION_ORDER.filter((key) => described.has(key));
}

export function debounce(callback, delay = 120) {
  let timer;
  return (...args) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => callback(...args), delay);
  };
}

export function getIds(record, key) {
  return Array.isArray(record?.[key]) ? record[key] : [];
}

export function resolveIds(record, key, index) {
  return getIds(record, key).map((id) => index.get(id)).filter(Boolean);
}

export function renderLoading(target, label = "Loading public data…") {
  target.innerHTML = `<div class="loading" role="status"><span class="loading__mark" aria-hidden="true"></span><span>${escapeHtml(label)}</span></div>`;
}

export function renderError(target, error) {
  console.error(error);
  target.innerHTML = `
    <section class="notice notice--error" role="alert">
      <p class="eyebrow">Data unavailable</p>
      <h2>This section could not be loaded.</h2>
      <p>${escapeHtml(error?.message || "Unknown error")}</p>
      <p>When viewing locally, run the site through a static web server rather than opening the HTML file directly.</p>
    </section>`;
}

export function updateMeta({ title, description }) {
  if (title) {
    document.title = `${title} — Bronisław Kaper, 1902–1939`;
    const ogTitle = document.querySelector('meta[property="og:title"]');
    if (ogTitle) ogTitle.content = document.title;
  }
  if (description) {
    const meta = document.querySelector('meta[name="description"]');
    if (meta) meta.content = description;
    const ogDescription = document.querySelector('meta[property="og:description"]');
    if (ogDescription) ogDescription.content = description;
  }
}

export function setCanonicalRecordUrl(type, id) {
  const canonicalUrl = `https://iwmarlin.github.io/kaper/${recordUrl(type, id)}`;
  let canonical = document.querySelector('link[rel="canonical"]');
  if (!canonical) {
    canonical = document.createElement("link");
    canonical.rel = "canonical";
    document.head.append(canonical);
  }
  canonical.href = canonicalUrl;
  let ogUrl = document.querySelector('meta[property="og:url"]');
  if (!ogUrl) {
    ogUrl = document.createElement("meta");
    ogUrl.setAttribute("property", "og:url");
    document.head.append(ogUrl);
  }
  ogUrl.content = canonicalUrl;
}

const NAV_ITEMS = [
  ["home", "index.html", "Home"],
  ["works", "works.html", "Works"],
  ["people", "people.html", "People"],
  ["timeline", "life.html", "Timeline"],
  ["map", "map.html", "Map"],
  ["media", "media.html", "Media"],
];

// The source catalogue is not a sixth way into the archive. As the footer says
// in its own words, sources are cited at record level: a reader meets them on
// the record they support, and reaches the catalogue from there. It stays out
// of the header for that reason — but it is a browsable index like the others,
// so it belongs in the footer list a reader scans for one.
const FOOTER_EXPLORE_ITEMS = [
  ...NAV_ITEMS.slice(1),
  ["sources", "sources.html", "Sources"],
];

/* The menu and the footer are printed into every page when the site is built,
   from these same two templates, so a page read without JavaScript has both and
   nothing moves when the script arrives. */
export function siteHeaderMarkup(activePage = "") {
  return `
    <div class="site-header__inner shell">
      <a class="brand" href="index.html">
        <span class="brand__text">
          <strong>Bronisław Kaper</strong>
          <small>A source-based archive, 1902–1939</small>
        </span>
      </a>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-navigation">
        <span></span><span></span><span></span><span class="sr-only">Toggle navigation</span>
      </button>
      <nav class="site-nav" id="site-navigation" aria-label="Primary navigation">
        ${NAV_ITEMS.map(
          ([key, href, label]) => `<a href="${href}"${key === activePage ? ' aria-current="page"' : ""}>${label}</a>`,
        ).join("")}
      </nav>
    </div>`;
}

export function siteFooterMarkup({ address = "", year = "" } = {}) {
  return `
    <div class="shell site-footer__grid">
      <div>
        <p class="eyebrow">Research archive</p>
        <p class="site-footer__title">Bronisław Kaper, documented through 1939</p>
        <p>The data can be downloaded as JSON files. Data and texts may be reused with credit, under <a href="cite.html#licence">CC BY 4.0</a>.</p>
      </div>
      <div>
        <p class="site-footer__heading">Explore</p>
        <ul class="plain-list">
          ${FOOTER_EXPLORE_ITEMS.map(([, href, label]) => `<li><a href="${href}">${label}</a></li>`).join("")}
        </ul>
      </div>
      <div>
        <p class="site-footer__heading">Editorial scope</p>
        <p>Uncertain attributions are marked as such. Rights are stated with each picture and recording.</p>
        <ul class="plain-list">
          <li><a href="cite.html">Cite and reuse</a></li>
          <li><a href="data/public/v1/manifest.json">Data manifest</a></li>
        </ul>
      </div>
    </div>
    <div class="shell site-footer__bottom">
      <span>© ${year ? `${year} ` : ""}Bronisław Kaper Research Archive</span>
      <span>Every record names its sources</span>
    </div>
    <p class="print-citation">Bronisław Kaper research archive, ${escapeHtml(address)}</p>`;
}

export function mountSiteChrome(activePage) {
  const header = document.querySelector("[data-site-header]");
  if (header) {
    if (!header.querySelector(".nav-toggle")) header.innerHTML = siteHeaderMarkup(activePage);

    const button = header.querySelector(".nav-toggle");
    const nav = header.querySelector(".site-nav");
    if (button && nav) {
      const mobileNavigation = window.matchMedia?.("(max-width: 680px)");
      const isOpen = () => button.getAttribute("aria-expanded") === "true";
      const setOpen = (open, { returnFocus = false } = {}) => {
        button.setAttribute("aria-expanded", String(open));
        nav.classList.toggle("site-nav--open", open);
        if (returnFocus) button.focus();
      };

      button.addEventListener("click", () => setOpen(!isOpen()));

      nav.addEventListener("click", (event) => {
        if (event.target?.closest?.("a")) setOpen(false);
      });

      document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape" || !isOpen()) return;
        event.preventDefault();
        setOpen(false, { returnFocus: true });
      });

      const closeAboveMobileWidth = (event) => {
        if (!event.matches) setOpen(false);
      };
      if (mobileNavigation?.addEventListener) {
        mobileNavigation.addEventListener("change", closeAboveMobileWidth);
      } else {
        mobileNavigation?.addListener?.(closeAboveMobileWidth);
      }
    }
  }

  // A closed note cannot be opened on paper, so printing opens them all and the
  // page goes back to the reader's own state afterwards.
  let openedForPrint = [];
  window.addEventListener("beforeprint", () => {
    openedForPrint = [...document.querySelectorAll("#main-content details:not([open])")];
    openedForPrint.forEach((details) => { details.open = true; });
  });
  window.addEventListener("afterprint", () => {
    openedForPrint.forEach((details) => { details.open = false; });
    openedForPrint = [];
  });

  const footer = document.querySelector("[data-site-footer]");
  if (footer) {
    footer.innerHTML = siteFooterMarkup({
      address: document.querySelector('link[rel="canonical"]')?.href || location.href,
      year: new Date().getFullYear(),
    });
  }
}

export function renderSourceCitation(source) {
  const external = safeExternalUrl(source.primaryUrl) || safeExternalUrl(source.accessUrl);
  return `
    <li class="citation" id="source-${escapeHtml(source.id)}">
      <a class="citation__id" href="${recordUrl("source", source.id)}" aria-label="Open source record ${escapeHtml(source.id)}">${escapeHtml(source.id)}</a>
      <div>
        <p>${escapeHtml(source.fullCitation || source.shortCitation || source.title)}</p>
        ${external ? `<a href="${escapeHtml(external)}" target="_blank" rel="noreferrer">Open source <span aria-hidden="true">↗</span></a>` : ""}
      </div>
    </li>`;
}

export function responsiveImage(assetPath, alt, {
  className = "",
  eager = false,
  sizes = "(max-width: 680px) calc(100vw - 2rem), (max-width: 1100px) 48vw, 28rem",
  position = "",
} = {}) {
  const title = escapeHtml(alt || "Image");
  const imageClass = `${className ? ` class="${escapeHtml(className)}"` : ""}${position ? ` style="object-position: ${escapeHtml(position)}"` : ""}`;
  const profile = imageDerivatives[assetPath];
  if (!profile) {
    return `<img${imageClass} src="${escapeHtml(assetPath)}" alt="${title}" ${eager ? 'fetchpriority="high"' : 'loading="lazy"'} decoding="async">`;
  }
  const srcset = profile.variants.map((item) => `${escapeHtml(item.path)} ${item.width}w`).join(", ");
  return `<img${imageClass} src="${escapeHtml(profile.default)}" srcset="${srcset}" sizes="${escapeHtml(sizes)}" width="${profile.width}" height="${profile.height}" alt="${title}" ${eager ? 'fetchpriority="high"' : 'loading="lazy"'} decoding="async">`;
}

/**
 * Return the largest generated derivative suitable for an in-page enlargement.
 *
 * The lightbox deliberately never links to the source asset.  Some catalogue
 * records may display a local research copy under restricted or undetermined
 * rights, and opening that original as a separate browser resource would make
 * a larger file available than the record presentation requires.  Reusing the
 * generated derivative keeps the enlargement useful while preserving the
 * archive's existing rights boundary.  If no derivative exists, the caller
 * must omit the enlargement control rather than fall back to the original.
 */
export function imageEnlargement(assetPath) {
  const variants = imageDerivatives[assetPath]?.variants || [];
  return variants.reduce((largest, item) => (
    !largest || Number(item.width || 0) > Number(largest.width || 0) ? item : largest
  ), null);
}


export function mediaPreview(media, { eager = false, sizes } = {}) {
  const title = escapeHtml(media.altText || media.title || "Media item");
  if (media.assetPath && media.storageType !== "external") {
    if (media.mediaType === "audio") {
      return `<div class="media-preview media-preview--audio">
        <div class="media-preview__audio-mark"><span aria-hidden="true">♪</span><strong>Audio sample</strong></div>
        <audio controls preload="metadata" src="${escapeHtml(media.assetPath)}" aria-label="Play ${title}">Your browser does not support audio.</audio>
      </div>`;
    }
    return responsiveImage(media.assetPath, media.altText || media.title, { eager, sizes });
  }
  const external = safeExternalUrl(media.externalUrl);
  const label = externalMediaActionLabel(media);
  if (external) {
    return `<a class="media-preview media-preview--external" href="${escapeHtml(external)}" target="_blank" rel="noreferrer" aria-label="${escapeHtml(label)}: ${title}"><span aria-hidden="true">↗</span><span>${escapeHtml(label)}</span></a>`;
  }
  return `<div class="media-preview media-preview--external media-preview--unavailable"><span aria-hidden="true">—</span><span>External reference unavailable</span></div>`;
}

export function externalMediaActionLabel(media) {
  if (media?.mediaType === "audio") return "Listen to recording";
  if (media?.mediaType === "video") return "Watch video";
  return "Open external media";
}
