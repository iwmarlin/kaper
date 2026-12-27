import {
  compareText,
  debounce,
  humanize,
  loadSiteIndex,
  matchesPeriod,
  mountSiteChrome,
  PERIOD_ORDER,
  periodLabel,
  periodValues,
  renderError,
  sortKey,
} from "./core.js?v=06b6424498";
import { createCatalogueFilters, createListDepth } from "./catalogue-filters.js?v=06b6424498";
import {
  LIST_SEARCH_TEXT,
  readQuery,
  showCorrection,
  suggestOtherLists,
} from "./search.js?v=06b6424498";
import { renderWorkIndexRow } from "./catalogue-results.js?v=06b6424498";

mountSiteChrome("works");

const controls = {
  search: document.querySelector("#work-search"),
  type: document.querySelector("#work-type"),
  period: document.querySelector("#work-period"),
  year: document.querySelector("#work-year"),
  certainty: document.querySelector("#work-certainty"),
  sort: document.querySelector("#work-sort"),
};
const target = document.querySelector("#work-results");
const countTarget = document.querySelector("#work-results-count");
const loadMore = document.querySelector("#load-more");
const showAll = document.querySelector("#show-all");
const resetButton = document.querySelector("#reset-filters");
const filterToggle = document.querySelector("#work-filter-toggle");
const advancedFilters = document.querySelector("#work-filter-options");
const activeFilters = document.querySelector("#work-active-filters");
const filterCount = document.querySelector("#work-filter-count");
const filterOptions = [
  { key: "type", label: "Type", defaultValue: "" },
  { key: "period", label: "Period", defaultValue: "" },
  { key: "year", label: "Year", defaultValue: "" },
  { key: "certainty", label: "Certainty", defaultValue: "" },
  { key: "sort", label: "Sort", defaultValue: "year-asc" },
];
const PAGE_SIZE = 36;
let visibleCount = PAGE_SIZE;
let showingAll = false;
let filtered = [];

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
  const { records: works } = await loadSiteIndex("works");

  addOptions(controls.type, works.map((work) => work.workType));
  const availablePeriods = new Set(works.flatMap(periodValues));
  addOptions(controls.period, PERIOD_ORDER.filter((value) => availablePeriods.has(value)), periodLabel, true);
  // Years come from the records themselves, in order, so a year nothing was
  // documented in never appears as a choice that returns nothing.
  addOptions(
    controls.year,
    works.map((work) => (work.year ? String(work.year) : "")).sort(),
    (value) => value,
    true,
  );
  addOptions(controls.certainty, works.map((work) => work.certainty));
  const indexedWorks = works.map((work) => ({
    ...work,
    _search: LIST_SEARCH_TEXT.works(work),
  }));

  const searchTexts = indexedWorks.map((work) => work._search);
  let filterController;

  function render() {
    filterController.update();
    const query = readQuery(searchTexts, controls.search.value);
    filtered = indexedWorks.filter((work) => (
      query.matches(work._search)
      && (!controls.type.value || work.workType === controls.type.value)
      && matchesPeriod(work, controls.period.value)
      && (!controls.year.value || String(work.year) === controls.year.value)
      && (!controls.certainty.value || work.certainty === controls.certainty.value)
    ));

    filtered.sort((a, b) => {
      const byTitle = compareText(sortKey(a), sortKey(b));
      if (controls.sort.value === "title") return byTitle;
      const yearDifference = Number(a.year || 9999) - Number(b.year || 9999);
      return controls.sort.value === "year-desc" ? -yearDifference || byTitle : yearDifference || byTitle;
    });

    const shown = filtered.slice(0, showingAll ? filtered.length : visibleCount);
    countTarget.innerHTML = `<strong>Showing ${shown.length}</strong> of ${filtered.length} ${filtered.length === 1 ? "record" : "records"}`;
    const remaining = filtered.length - shown.length;
    loadMore.hidden = remaining <= 0;
    showAll.hidden = remaining <= 0;
    if (remaining > 0) {
      const nextCount = Math.min(PAGE_SIZE, remaining);
      loadMore.textContent = `Load ${nextCount} more`;
      loadMore.setAttribute("aria-label", `Load ${nextCount} more records`);
      showAll.textContent = `Show all ${filtered.length}`;
      showAll.setAttribute("aria-label", `Show all ${filtered.length} records`);
    }
    showCorrection(target, controls.search.value, shown.length ? query.corrected : "");
    if (!shown.length) {
      target.innerHTML = `<div class="empty-state"><h2>No matching works</h2><p>Try removing a filter or using a broader search term.</p></div>`;
      suggestOtherLists(target, "works", controls.search.value);
      filterController.write();
      return;
    }

    target.innerHTML = shown.map(renderWorkIndexRow).join("");
    target.dataset.prerendered = "false";
    filterController.write();
  }

  function resetAndRender() {
    visibleCount = PAGE_SIZE;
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
    indexType: "work",
  });
  filterController.read();
  const listDepth = createListDepth("work", target);
  visibleCount = listDepth.visible(PAGE_SIZE);
  showingAll = listDepth.showingAll();
  listDepth.watch(() => ({ visible: visibleCount, showingAll }));
  controls.search.addEventListener("input", debounce(resetAndRender));
  for (const control of [controls.type, controls.period, controls.year, controls.certainty, controls.sort]) {
    control.addEventListener("change", resetAndRender);
  }
  function revealFrom(firstNewIndex) {
    const firstNewRecord = target.children[firstNewIndex];
    if (firstNewRecord) {
      firstNewRecord.setAttribute("tabindex", "-1");
      firstNewRecord.focus({ preventScroll: true });
      firstNewRecord.scrollIntoView({
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        block: "start",
      });
    }
  }
  loadMore.addEventListener("click", () => {
    const firstNewIndex = Math.min(visibleCount, filtered.length);
    visibleCount += PAGE_SIZE;
    render();
    revealFrom(firstNewIndex);
  });
  showAll.addEventListener("click", () => {
    const firstNewIndex = Math.min(visibleCount, filtered.length);
    showingAll = true;
    render();
    revealFrom(firstNewIndex);
  });
  resetButton.addEventListener("click", () => {
    controls.search.value = "";
    controls.type.value = "";
    controls.period.value = "";
    controls.year.value = "";
    controls.certainty.value = "";
    controls.sort.value = "year-asc";
    filterController.close();
    resetAndRender();
  });
  render();
  listDepth.restorePlace();
} catch (error) {
  if (!hasPrerenderedResults) {
    countTarget.textContent = "Catalogue unavailable";
    renderError(target, error);
  }
}
