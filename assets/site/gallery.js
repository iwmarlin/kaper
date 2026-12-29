import { IMAGE_DERIVATIVES } from "./image-derivatives.js?v=250c9e6c09";
import {
  debounce,
  humanize,
  loadSiteIndex,
  matchesPeriod,
  mountSiteChrome,
  normalizeSearch,
  PERIOD_ORDER,
  periodLabel,
  periodValues,
  renderError,
  resultsCount,
  rightsLabel,
} from "./core.js?v=250c9e6c09";
import { createCatalogueFilters, createListDepth } from "./catalogue-filters.js?v=250c9e6c09";
import {
  LIST_SEARCH_TEXT,
  readQuery,
  showCorrection,
  suggestOtherLists,
} from "./search.js?v=250c9e6c09";
import {
  MEDIA_GROUPS,
  registerCatalogueImageDerivatives,
  renderMediaList,
  renderMediaOverview,
} from "./catalogue-results.js?v=250c9e6c09";

registerCatalogueImageDerivatives(IMAGE_DERIVATIVES);
mountSiteChrome("media");

const controls = {
  search: document.querySelector("#media-search"),
  kind: document.querySelector("#media-kind"),
  period: document.querySelector("#media-period"),
  rights: document.querySelector("#media-rights"),
};

const EARLIER_CATEGORIES = {
  "portrait": "people",
  "event photograph": "people",
  "press clipping": "press",
  "trade advertisement": "press",
  "place / context image": "places",
  "film poster": "posters",
  "film-periodical cover": "posters",
  "film still / publicity card": "posters",
  "lobby card / title card": "posters",
  "audio/video reference": "recordings",
  "sheet music": "music",
  "archival document": "documents",
};
// The rights filter lists every status the data uses, most reusable first,
// so that each item is reachable by the label its own badge shows.
const RIGHTS_ORDER = [
  "public_domain",
  "open_licence",
  "provider_terms",
  "permission_granted",
  "own_work",
  "copyright_undetermined",
  "restricted",
  "mixed_rights",
  "permission_needed_or_fair_use_claimed",
  "external_content_not_rehosted",
];
const filterToggle = document.querySelector("#media-filter-toggle");
const advancedFilters = document.querySelector("#media-filter-options");
const activeFilters = document.querySelector("#media-active-filters");
const filterCount = document.querySelector("#media-filter-count");
const resetButton = document.querySelector("#media-reset");
const filterOptions = [
  { key: "kind", label: "Kind", defaultValue: "" },
  { key: "period", label: "Period", defaultValue: "" },
  { key: "rights", label: "Rights", defaultValue: "" },
];
const target = document.querySelector("#media-results");
const countTarget = document.querySelector("#media-count");
const more = document.querySelector("#media-more");
const showAll = document.querySelector("#media-show-all");
const PAGE_SIZE = 30;
let visible = PAGE_SIZE;
let showingAll = false;
let current = [];
const hasPrerenderedResults = target?.dataset.prerendered === "true";


function addOptions(select, values, labeler = humanize, preserveOrder = false) {
  const uniqueValues = [...new Set(values.filter(Boolean))];
  for (const value of preserveOrder ? uniqueValues : uniqueValues.sort()) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = labeler(value);
    select.append(option);
  }
}

try {
  const { records: media } = await loadSiteIndex("media");
  for (const group of MEDIA_GROUPS) {
    const option = document.createElement("option");
    option.value = group.key;
    option.textContent = `${group.label} (${media.filter((item) => item.group === group.key).length})`;
    controls.kind.append(option);
  }
  const availablePeriods = new Set(media.flatMap(periodValues));
  addOptions(controls.period, PERIOD_ORDER.filter((value) => availablePeriods.has(value)), periodLabel, true);
  const rightsCounts = new Map();
  for (const item of media) {
    if (item.rightsStatus) rightsCounts.set(item.rightsStatus, (rightsCounts.get(item.rightsStatus) || 0) + 1);
  }
  addOptions(
    controls.rights,
    [
      ...RIGHTS_ORDER.filter((value) => rightsCounts.has(value)),
      ...[...rightsCounts.keys()].filter((value) => !RIGHTS_ORDER.includes(value)).sort(),
    ],
    (value) => `${rightsLabel(value)} (${rightsCounts.get(value)})`,
    true,
  );
  const indexed = media.map((item) => ({
    ...item,
    _search: LIST_SEARCH_TEXT.media(item),
  }));
  const searchTexts = indexed.map((item) => item._search);
  let filterController;

  function render() {
    filterController.update();
    const query = normalizeSearch(controls.search.value.trim());
    const reading = readQuery(searchTexts, controls.search.value);
    // Without a search or a filter the page shows a few items of each kind;
    // any choice opens the list of what matches it.
    const overview = !query && !controls.kind.value && !controls.period.value && !controls.rights.value;
    target.classList.toggle("media-overview", overview);
    target.classList.toggle("gallery-grid", !overview);
    if (overview) {
      current = [];
      more.hidden = true;
      showAll.hidden = true;
      countTarget.innerHTML = resultsCount(indexed.length, indexed.length, ["item", "items"]);
      showCorrection(target, "", "");
      target.innerHTML = renderMediaOverview(indexed);
      target.dataset.prerendered = "false";
      filterController.write();
      return;
    }
    current = indexed
      .filter((item) => (
        reading.matches(item._search)
        && (!controls.kind.value || item.group === controls.kind.value)
        && matchesPeriod(item, controls.period.value)
        && (!controls.rights.value || item.rightsStatus === controls.rights.value)
      ));
    const shown = current.slice(0, showingAll ? current.length : visible);
    countTarget.innerHTML = resultsCount(shown.length, current.length, ["item", "items"]);
    const remaining = current.length - shown.length;
    more.hidden = remaining <= 0;
    showAll.hidden = remaining <= 0;
    if (remaining > 0) {
      const nextCount = Math.min(PAGE_SIZE, remaining);
      more.textContent = `Load ${nextCount} more`;
      more.setAttribute("aria-label", `Load ${nextCount} more media items`);
      showAll.textContent = `Show all ${current.length}`;
      showAll.setAttribute("aria-label", `Show all ${current.length} media items`);
    }
    showCorrection(target, controls.search.value, shown.length ? reading.corrected : "");
    if (!shown.length) {
      target.innerHTML = `<div class="empty-state"><h2>No matching media</h2><p>Try a broader search or another kind.</p></div>`;
      suggestOtherLists(target, "media", controls.search.value);
      filterController.write();
      return;
    }
    const group = MEDIA_GROUPS.find((entry) => entry.key === controls.kind.value);
    target.innerHTML = `${group && !query ? `<p class="media-list__note">${group.description}</p>` : ""}${renderMediaList(shown)}`;
    target.dataset.prerendered = "false";
    filterController.write();
  }

  function resetAndRender() {
    visible = PAGE_SIZE;
    showingAll = false;
    render();
  }
  filterController = createCatalogueFilters({
    controls,
    options: filterOptions,
    toggle: filterToggle,
    panel: advancedFilters,
    activeFilters,
    count: filterCount,
    resetButton,
    onChange: resetAndRender,
    toggleLabel: "Filters",
    indexType: "media",
  });
  // Bookmarks made before the page was arranged by kind.
  const initialUrl = new URL(window.location.href);
  const earlier = initialUrl.searchParams.get("category");
  if (earlier || initialUrl.searchParams.has("scope")) {
    const group = EARLIER_CATEGORIES[earlier];
    if (group && !initialUrl.searchParams.has("kind")) initialUrl.searchParams.set("kind", group);
    initialUrl.searchParams.delete("category");
    initialUrl.searchParams.delete("scope");
    window.history.replaceState(window.history.state, "", initialUrl);
  }
  filterController.read();
  const listDepth = createListDepth("media", target);
  visible = listDepth.visible(PAGE_SIZE);
  showingAll = listDepth.showingAll();
  listDepth.watch(() => ({ visible, showingAll }));
  controls.search.addEventListener("input", debounce(resetAndRender));
  for (const control of [controls.kind, controls.period, controls.rights]) control.addEventListener("change", resetAndRender);
  resetButton.addEventListener("click", () => {
    controls.search.value = "";
    controls.kind.value = "";
    controls.period.value = "";
    controls.rights.value = "";
    filterController.close();
    resetAndRender();
  });
  function revealFrom(firstNewIndex) {
    const firstNewCard = target.children[firstNewIndex];
    if (firstNewCard) {
      firstNewCard.setAttribute("tabindex", "-1");
      firstNewCard.focus({ preventScroll: true });
      firstNewCard.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        block: "start",
      });
    }
  }
  more.addEventListener("click", () => {
    const firstNewIndex = Math.min(visible, current.length);
    visible += PAGE_SIZE;
    render();
    revealFrom(firstNewIndex);
  });
  showAll.addEventListener("click", () => {
    const firstNewIndex = Math.min(visible, current.length);
    showingAll = true;
    render();
    revealFrom(firstNewIndex);
  });
  render();
  listDepth.restorePlace();
} catch (error) {
  if (!hasPrerenderedResults) {
    countTarget.textContent = "Media unavailable";
    renderError(target, error);
  }
}
