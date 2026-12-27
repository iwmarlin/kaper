import {
  debounce,
  escapeHtml,
  humanize,
  indexText,
  loadTables,
  mountSiteChrome,
  PERIOD_ORDER,
  periodLabel,
  periodValues,
  recordUrl,
  renderError,
} from "./core.js?v=81a2cb0fd7";
import { readQuery } from "./search.js?v=81a2cb0fd7";
import { createQueryState } from "./catalogue-filters.js?v=81a2cb0fd7";
import { HISTORICAL_PLATE_VARIANTS } from "./map-plate.js?v=81a2cb0fd7";
import {
  eventCount,
  evidenceSummary,
  normalizedPeriod,
  placeListContent,
  precisionMeta,
  sortPlaces,
} from "./map-places.js?v=81a2cb0fd7";

mountSiteChrome("map");

const listTarget = document.querySelector("#place-list");
const countTarget = document.querySelector("#place-count");
const resetButton = document.querySelector("#map-reset");
const totalTarget = document.querySelector("#map-total");
// The records name cities in English. A reader may also type the local
// name, which the documents of the time print.
const CITY_NAMES_ELSEWHERE = Object.freeze({
  Warsaw: "Warszawa",
  Vienna: "Wien",
});
const search = document.querySelector("#place-search");
const selectionPanel = document.querySelector("#place-selection");
const selectionKicker = document.querySelector("#place-selection-kicker");
const selectionTitle = document.querySelector("#place-selection-title");
const selectionMeta = document.querySelector("#place-selection-meta");
const selectionFacts = document.querySelector("#place-selection-facts");
const selectionPrecision = document.querySelector("#place-selection-precision");
const selectionPeriods = document.querySelector("#place-selection-periods");
const selectionNote = document.querySelector("#place-selection-note");
const selectionLink = document.querySelector("#place-selection-link");
const selectionClose = document.querySelector("#place-selection-close");
const placeListToggle = document.querySelector("#place-list-toggle");
const toggleJourney = document.querySelector("#toggle-journey");
const layerStatus = document.querySelector("#map-layer-status");
const layerStatusLabel = document.querySelector("#map-layer-status-label");
const layerStatusDetail = document.querySelector("#map-layer-status-detail");

let map;
let markerLayer;
let historicalBasemap;
let referenceBasemap;
let historicalBasemapAvailable = true;
let selectedId = null;
let mapQueryState;
const markerById = new Map();
const compactMapLayout = window.matchMedia?.("(max-width: 760px)") || null;
const COLLAPSED_PLACE_LIMIT = 8;
let placeListExpanded = false;

const HISTORICAL_FULL_ZOOM = 3;
// Below this width of the map frame the whole route needs a zoom under 2.
const ROUTE_FITS_WIDTH = 450;
let routePadding = [48, 48];
const REFERENCE_FULL_ZOOM = 5;
const HISTORICAL_ATTRIBUTION = '<a href="https://www.davidrumsey.com/luna/servlet/detail/RUMSEY~8~1~363901~90131510%3AThe-world-on-Mercator-s-projection-" target="_blank" rel="noopener">Edward Stanford Ltd., 1926</a> · David Rumsey Map Collection';
const REFERENCE_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';
const STANFORD_MAP_BOUNDS = [[-70.1, -195.5], [84.5, 183.2]];
const HISTORICAL_PLATE = "assets/images/maps/world-1926-stanford-mercator.jpg";
const HISTORICAL_PLATE_FULL = "assets/images/maps/world-1926-stanford-mercator.webp";

/* The 1926 sheet is 2200px and was sent whole to every device, 633KB of it to
   a 353px phone canvas. It now takes the same derivatives as every other image
   in the archive, and the plate is chosen for the canvas it will be drawn on:
   at the opening view Leaflet draws it about a third wider than the canvas,
   and a screen asks for it again per device pixel. A desktop at 2x still gets
   the full sheet, which is the right answer for that screen. */
function historicalPlateUrl(container) {
  const width = container?.clientWidth || 900;
  const needed = width * 1.35 * Math.min(window.devicePixelRatio || 1, 2);
  const variant = HISTORICAL_PLATE_VARIANTS.find((candidate) => candidate.width >= needed);
  return variant ? variant.path : HISTORICAL_PLATE_FULL;
}

function linkedPeriodLabel(place) {
  return periodValues(place).map(periodLabel).join(" · ");
}

function historicalOpacity(zoom) {
  if (zoom <= HISTORICAL_FULL_ZOOM) return 1;
  if (zoom >= REFERENCE_FULL_ZOOM) return 0;
  return (REFERENCE_FULL_ZOOM - zoom) / (REFERENCE_FULL_ZOOM - HISTORICAL_FULL_ZOOM);
}

function updateAttribution(showHistorical, showReference) {
  if (!map?.attributionControl) return;
  map.attributionControl.removeAttribution(HISTORICAL_ATTRIBUTION);
  map.attributionControl.removeAttribution(REFERENCE_ATTRIBUTION);
  if (showHistorical) map.attributionControl.addAttribution(HISTORICAL_ATTRIBUTION);
  if (showReference) map.attributionControl.addAttribution(REFERENCE_ATTRIBUTION);
}

function updateBasemap(zoom = map?.getZoom()) {
  if (!map || !Number.isFinite(zoom) || !referenceBasemap) return;

  const historical = historicalBasemapAvailable ? historicalOpacity(zoom) : 0;
  const reference = 1 - historical;
  historicalBasemap?.setOpacity(historical);
  if (reference > 0.02) {
    if (!map.hasLayer(referenceBasemap)) referenceBasemap.addTo(map);
    referenceBasemap.setOpacity(reference);
  } else if (map.hasLayer(referenceBasemap)) {
    map.removeLayer(referenceBasemap);
  }
  updateAttribution(historical > 0.02, reference > 0.02);

  if (!layerStatus || !layerStatusLabel || !layerStatusDetail) return;
  if (historical >= 0.75) {
    layerStatus.dataset.mode = "historical";
    layerStatusLabel.textContent = "Historical map · 1926";
    layerStatusDetail.textContent = "Edward Stanford Ltd.";
  } else if (historical > 0.02) {
    layerStatus.dataset.mode = "transition";
    layerStatusLabel.textContent = "Historical map + geographic reference";
    layerStatusDetail.textContent = "The reference layer appears as you zoom in";
  } else {
    layerStatus.dataset.mode = "reference";
    layerStatusLabel.textContent = "Present-day geographic reference";
    layerStatusDetail.textContent = "Whole route returns to the 1926 map";
  }
}

function markerIcon(place, selected = false) {
  const periodKey = periodValues(place).join("_") || normalizedPeriod(place);
  const precision = precisionMeta(place);
  const size = Math.min(24, 14 + Math.sqrt(Math.max(eventCount(place), 1)) * 2.2);
  return window.L.divIcon({
    className: "map-place-icon-shell",
    html: `<span class="map-place-marker map-place-marker--${escapeHtml(periodKey)} map-place-marker--precision-${escapeHtml(precision.markerClass)}${selected ? " is-selected" : ""}" style="--marker-size:${size}px" aria-hidden="true"></span>`,
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  });
}

// The reset offers to put down whatever the address is carrying, so what it
// watches is the state itself: a search, a chosen place, or both. Reading the
// rule only while the list redrew left the button hidden for a place chosen
// from the map, from the list, or by a shared "?place=…" address — three of
// the four ways the map is ever in a state worth resetting.
function updateResetVisibility() {
  if (resetButton) resetButton.hidden = !search.value.trim() && !selectedId;
}

function nameClusters() {
  for (const shell of document.querySelectorAll(".map-cluster-shell")) {
    const count = Number(shell.textContent.trim());
    if (!Number.isFinite(count) || count < 1) continue;
    const label = `${count} ${count === 1 ? "place" : "places"} grouped here; open to separate them`;
    shell.setAttribute("aria-label", label);
    shell.setAttribute("title", label);
  }
}

function resetSelection({ syncUrl = true } = {}) {
  if (selectedId) {
    const previous = markerById.get(selectedId);
    const previousPlace = previous?.options?.placeRecord;
    if (previous && previousPlace) {
      previous.setIcon(markerIcon(previousPlace));
      previous.setZIndexOffset(0);
    }
  }
  selectedId = null;
  if (selectionPanel) selectionPanel.dataset.state = "empty";
  document.querySelectorAll("#place-list button").forEach((button) => {
    button.setAttribute("aria-current", "false");
  });
  selectionKicker.textContent = "Explore the map";
  selectionTitle.textContent = "Select a place";
  selectionMeta.textContent = "Choose a marker or a place from the list to see what happened there.";
  if (selectionFacts) selectionFacts.hidden = true;
  if (selectionNote) {
    selectionNote.textContent = "";
    selectionNote.hidden = true;
  }
  selectionLink.hidden = true;
  if (selectionClose) selectionClose.hidden = true;
  updateResetVisibility();
  if (syncUrl) mapQueryState?.write();
}

/* Where the cluster plugin reveals a marker is wherever the group happened to
   open: a place chosen from the list landed 280px below the centre of the
   canvas and 106px to the right of it, near the bottom edge. On a wide screen
   the chosen place is simply centred. On a phone the details card covers the
   lower part of the map, which is what keepMarkerAboveSelection is for. */
function centreOnMarker(marker) {
  if (!map || !marker || compactMapLayout?.matches) return;
  window.requestAnimationFrame(() => {
    if (compactMapLayout?.matches) return;
    map.panTo(marker.getLatLng(), {
      animate: !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
    });
  });
}

function keepMarkerAboveSelection(marker) {
  if (!map || !marker || !selectionPanel || !compactMapLayout?.matches) return;
  window.requestAnimationFrame(() => {
    if (!compactMapLayout.matches || selectionPanel.dataset.state !== "selected") return;
    const panelHeight = Math.min(selectionPanel.offsetHeight, map.getContainer().clientHeight * 0.42);
    map.panInside(marker.getLatLng(), {
      paddingTopLeft: [24, 24],
      paddingBottomRight: [24, panelHeight + 24],
      animate: !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
    });
  });
}

function selectPlace(place, { moveMap = true, syncUrl = true } = {}) {
  if (selectedId && selectedId !== place.id) {
    const previous = markerById.get(selectedId);
    const previousPlace = previous?.options?.placeRecord;
    if (previous && previousPlace) {
      previous.setIcon(markerIcon(previousPlace));
      previous.setZIndexOffset(0);
    }
  }

  selectedId = place.id;
  if (selectionPanel) selectionPanel.dataset.state = "selected";
  document.querySelectorAll("#place-list button").forEach((button) => {
    button.setAttribute("aria-current", String(button.dataset.id === place.id));
  });

  selectionKicker.textContent = humanize(place.placeType || "Documented place");
  selectionTitle.textContent = place.displayName;
  const location = [place.city, place.country].filter(Boolean).join(", ");
  selectionMeta.textContent = [location, humanize(place.placeType), evidenceSummary(place)]
    .filter(Boolean)
    .join(" · ");
  if (selectionFacts && selectionPrecision && selectionPeriods) {
    selectionPrecision.textContent = precisionMeta(place).label;
    selectionPeriods.textContent = linkedPeriodLabel(place) || "No linked event period";
    selectionFacts.hidden = false;
  }
  if (selectionNote) {
    if (place.publicNote) {
      selectionNote.textContent = place.publicNote;
      selectionNote.hidden = false;
    } else {
      selectionNote.textContent = "";
      selectionNote.hidden = true;
    }
  }
  selectionLink.href = recordUrl("place", place.id);
  selectionLink.hidden = false;
  if (selectionClose) selectionClose.hidden = false;

  const marker = markerById.get(place.id);
  if (marker) {
    marker.setIcon(markerIcon(place, true));
    marker.setZIndexOffset(1000);
    if (map && moveMap) {
      if (markerLayer?.zoomToShowLayer) {
        markerLayer.zoomToShowLayer(marker, () => {
          marker.setIcon(markerIcon(place, true));
          marker.setZIndexOffset(1000);
          marker.openTooltip();
          centreOnMarker(marker);
          keepMarkerAboveSelection(marker);
        });
      } else {
        const zoom = place.placeType === "city" ? 8 : place.placeType === "district" ? 11 : 13;
        map.once("moveend", () => keepMarkerAboveSelection(marker));
        const stillness = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
        map.flyTo([place.latitude, place.longitude], Math.max(map.getZoom(), zoom), {
          duration: 0.65,
          animate: !stillness,
        });
        marker.openTooltip();
        keepMarkerAboveSelection(marker);
      }
    } else {
      centreOnMarker(marker);
      keepMarkerAboveSelection(marker);
    }
  }
  updateResetVisibility();
  if (syncUrl) mapQueryState?.write();
}

try {
  const { places, timelineEvents } = await loadTables(["places", "timelineEvents"]);
  const publicPlaces = places;
  totalTarget.textContent = String(publicPlaces.length);

  if (window.L) {
    // The zoom ceiling belongs to the map, not to whichever layer happens to
    // be attached. While the reference tiles were added at startup, Leaflet
    // took the ceiling from them; deferring that layer left the map with no
    // maximum, and the clustering plugin refuses to work without one.
    // Whole zoom steps cannot fit Hollywood and Warsaw on a phone: at step 2 the
    // two ends of the route lie outside the frame, and step 1 shrinks it to a
    // strip. Quarter steps let the opening view hold the whole route there.
    const narrow = document.querySelector("#research-map").clientWidth < ROUTE_FITS_WIDTH;
    if (narrow) routePadding = [30, 30];
    map = window.L.map("research-map", {
      scrollWheelZoom: false,
      zoomControl: true,
      preferCanvas: true,
      minZoom: narrow ? 1 : 2,
      maxZoom: 18,
      zoomSnap: narrow ? 0.25 : 1,
    });
    // The reference tiles are invisible until the historical sheet starts to
    // fade, so they are not asked for until then: at world zoom the page used
    // to fetch fifteen tiles nobody could see, and send a reader's address to
    // a third party for them.
    referenceBasemap = window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      opacity: 0,
    });

    map.createPane("historicalBasemap");
    const historicalPane = map.getPane("historicalBasemap");
    historicalPane.classList.add("historical-basemap-pane");
    historicalPane.style.zIndex = "250";
    historicalPane.style.pointerEvents = "none";
    historicalBasemap = window.L.imageOverlay(
      historicalPlateUrl(document.querySelector("#research-map")),
      STANFORD_MAP_BOUNDS,
      {
        pane: "historicalBasemap",
        opacity: 1,
        alt: "Edward Stanford’s 1926 political world map in Mercator projection",
      },
    ).addTo(map);
    let historicalFallbackTried = false;
    historicalBasemap.on("error", () => {
      // A browser that cannot read WebP still gets the plate.
      if (!historicalFallbackTried) {
        historicalFallbackTried = true;
        historicalBasemap.setUrl(HISTORICAL_PLATE);
        return;
      }
      historicalBasemapAvailable = false;
      updateBasemap(map.getZoom());
    });
    map.on("zoomanim", (event) => updateBasemap(event.zoom));
    map.on("zoomend", () => updateBasemap(map.getZoom()));
    markerLayer = window.L.markerClusterGroup
      ? window.L.markerClusterGroup({
          showCoverageOnHover: false,
          maxClusterRadius: 48,
          spiderfyOnMaxZoom: true,
          iconCreateFunction(cluster) {
            const count = cluster.getChildCount();
            return window.L.divIcon({
              className: "map-cluster-shell",
              html: `<span class="map-cluster" aria-hidden="true">${count}</span>`,
              iconSize: [44, 44],
              iconAnchor: [22, 22],
            });
          },
        }).addTo(map)
      : window.L.layerGroup().addTo(map);
    // Every place marker carries its own name, and a cluster carried a
    // numeral: the plugin makes the shell role="button" and tabbable, so a
    // screen reader announced "12, button". The label has to sit on that
    // shell, not on the span inside it, and the shells are rebuilt whenever
    // the map moves — so this runs after every move, and after every redraw.
    for (const event of ["zoomend", "moveend"]) map.on(event, nameClusters);
    markerLayer.on?.("animationend", nameClusters);
  } else {
    document.querySelector("#research-map").innerHTML = `<div class="map-fallback"><div><h2>Interactive map unavailable</h2><p>Use the complete searchable place list alongside the map.</p></div></div>`;
  }

  // The itinerary is data, not a literal in this file. Every stage is a timeline
  // event that carries an ordered routePlaceIds, so its dates, description and
  // sources come from the same record the rest of the archive cites, and the
  // route cannot drift from the chronology.
  //
  // Stages are drawn as separate polylines rather than one continuous line.
  // Kaper reached Los Angeles in October 1934 and re-entered at Calexico in
  // November 1935; joining those points would draw a leg no source documents.
  // The earlier stages are moves between places of residence years apart, which
  // is a different kind of claim from a single Atlantic crossing, and separate
  // segments keep them from reading as one continuous trip.
  const placeById = new Map(publicPlaces.map((place) => [place.id, place]));
  const routeStages = (timelineEvents || [])
    .filter((event) => Array.isArray(event.routePlaceIds) && event.routePlaceIds.length > 1)
    .sort((a, b) => String(a.dateStart).localeCompare(String(b.dateStart)))
    .map((event) => ({
      event,
      places: event.routePlaceIds
        .map((id) => placeById.get(id))
        .filter((place) => place && Number.isFinite(place.latitude) && Number.isFinite(place.longitude)),
    }))
    .filter((stage) => stage.places.length > 1);

  let journeyPoints = routeStages.flatMap((stage) => stage.places.map((place) => [place.latitude, place.longitude]));
  let routeLayer = null;
  let routeVisible = true;
  if (map && window.L && routeStages.length) {
    routeLayer = window.L.layerGroup(routeStages.map((stage) => {
      const line = window.L.polyline(
        stage.places.map((place) => [place.latitude, place.longitude]),
        { color: "#8a5a2b", weight: 3, opacity: 0.9, dashArray: "2 6", lineCap: "round", lineJoin: "round" },
      );
      line.bindTooltip(
        `${escapeHtml(stage.event.title)} · ${escapeHtml(stage.event.displayDate || stage.event.dateStart)}`,
        { sticky: true },
      );
      return line;
    }));
  }

  function renderRouteStages() {
    const list = document.querySelector("#route-stages");
    if (!list) return;
    if (!routeStages.length) {
      list.innerHTML = "";
      return;
    }
    list.innerHTML = routeStages.map((stage) => `
      <li class="route-stage">
        <p class="route-stage__date">${escapeHtml(stage.event.displayDate || stage.event.dateStart)}</p>
        <p class="route-stage__path">${stage.places.map((place) => `<a href="${recordUrl("place", place.id)}">${escapeHtml(place.displayName)}</a>`).join(' <span aria-hidden="true">→</span> ')}</p>
        <p class="route-stage__note">${escapeHtml(stage.event.shortDescription || "")}</p>
        <p class="route-stage__links"><a href="${recordUrl("event", stage.event.id)}">${escapeHtml(stage.event.title)}</a></p>
      </li>`).join("");
  }
  renderRouteStages();

  function applyRoute() {
    if (!toggleJourney) return;
    if (!routeLayer || !map) {
      toggleJourney.hidden = true;
      return;
    }
    if (routeVisible) routeLayer.addTo(map);
    else map.removeLayer(routeLayer);
    toggleJourney.dataset.routeVisible = String(routeVisible);
    toggleJourney.textContent = routeVisible ? "Hide route" : "Show route";
    const stagesPanel = document.querySelector("#route-stages-panel");
    if (stagesPanel) stagesPanel.hidden = false;
  }

  mapQueryState = createQueryState({
    search,
    place: {
      getValue: () => selectedId || "",
      setValue: (value) => {
        selectedId = publicPlaces.some((place) => place.id === value) ? value : null;
      },
    },
    route: {
      getValue: () => routeVisible ? "shown" : "hidden",
      setValue: (value) => { routeVisible = value !== "hidden"; },
    },
  }, {
    defaults: { search: "", place: "", route: "shown" },
    indexType: "place",
    onRestore: () => {
      applyRoute();
      render();
      const selectedPlace = publicPlaces.find((place) => place.id === selectedId);
      if (selectedPlace) selectPlace(selectedPlace, { moveMap: false, syncUrl: false });
      else resetSelection({ syncUrl: false });
    },
  });
  mapQueryState.read();

  if (toggleJourney) {
    toggleJourney.addEventListener("click", () => {
      routeVisible = !routeVisible;
      applyRoute();
      mapQueryState.write();
    });
  }
  applyRoute();

  // Choosing a cluster or a place brings the map closer than the zoom at which
  // the 1926 plate runs out of pixels, so the historical map gives way to the
  // present-day reference, and getting it back took several zoom-outs. The
  // opening view of the whole route is where the plate is sharp again, and this
  // control returns there in one step without clearing the selection.
  function showWholeRoute() {
    map.fitBounds(journeyPoints, {
      padding: routePadding,
      maxZoom: HISTORICAL_FULL_ZOOM,
      animate: !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
    });
  }

  if (map && window.L && journeyPoints.length > 1) {
    const WholeRouteControl = window.L.Control.extend({
      options: { position: "topleft" },
      onAdd() {
        const container = window.L.DomUtil.create("div", "leaflet-bar map-overview-control");
        const button = window.L.DomUtil.create("button", "map-overview-control__button", container);
        button.type = "button";
        button.textContent = "Whole route";
        button.setAttribute("aria-label", "Show the whole route on the 1926 map");
        window.L.DomEvent.disableClickPropagation(container);
        window.L.DomEvent.on(button, "click", showWholeRoute);
        return container;
      },
    });
    new WholeRouteControl().addTo(map);
  }

  if (selectionClose) {
    selectionClose.addEventListener("click", () => {
      resetSelection();
      map?.getContainer()?.focus({ preventScroll: true });
    });
  }

  // Escape closes a selection in every layout. It used to act only on compact
  // screens, where the selection is a sheet over the map, and did nothing on a
  // desktop panel that offers the same close button.
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || selectionPanel?.dataset.state !== "selected") return;
    const focusWasInSelection = selectionPanel.contains(document.activeElement);
    resetSelection();
    if (focusWasInSelection) map?.getContainer()?.focus({ preventScroll: true });
  });

  if (placeListToggle) {
    placeListToggle.addEventListener("click", () => {
      placeListExpanded = !placeListExpanded;
      updatePlaceListDisclosure();
    });
  }

  // The opening view frames the documented stages on the historical map.
  let firstView = true;

  // Compact screens keep the selected place with its marker: the selection
  // becomes a non-modal sheet over the foot of the map, while the legend moves
  // into the document flow. Tablets retain the side-by-side desktop model so
  // the map and the place directory remain visible at the same time.
  function bindResponsivePlacement() {
    var selection = document.getElementById('place-selection');
    var legend = document.getElementById('map-legend');
    var canvas = document.querySelector('.map-canvas');
    var panel = document.querySelector('.map-panel');
    if (!selection || !legend || !canvas || !panel || !compactMapLayout) return;
    var wasCompact = compactMapLayout.matches;
    function place() {
      var isCompact = compactMapLayout.matches;
      var selTarget = isCompact ? canvas : panel;
      if (selection.parentElement !== selTarget) {
        if (selTarget === canvas) selTarget.appendChild(selection);
        else selTarget.insertBefore(selection, selTarget.firstElementChild);
      }
      var legTarget = isCompact ? panel : canvas;
      if (legend.parentElement !== legTarget) {
        if (legTarget === canvas) legTarget.appendChild(legend);
        else legTarget.insertBefore(legend, legTarget.firstElementChild);
      }
      legend.open = !isCompact;
      if (isCompact && !wasCompact) placeListExpanded = false;
      wasCompact = isCompact;
      updatePlaceListDisclosure();
      window.requestAnimationFrame(() => {
        map?.invalidateSize({ pan: false });
        if (isCompact && selectedId) keepMarkerAboveSelection(markerById.get(selectedId));
      });
    }
    place();
    if (typeof compactMapLayout.addEventListener === 'function') compactMapLayout.addEventListener('change', place);
    else if (typeof compactMapLayout.addListener === 'function') compactMapLayout.addListener(place);
  }

  function updatePlaceListDisclosure() {
    if (!placeListToggle || !listTarget) return;
    const items = [...listTarget.children].filter((item) => !item.classList.contains("place-list__empty"));
    const queryActive = Boolean(search.value.trim());
    const canCollapse = Boolean(compactMapLayout?.matches && !queryActive && items.length > COLLAPSED_PLACE_LIMIT);
    const expanded = canCollapse && placeListExpanded;
    items.forEach((item, index) => {
      item.hidden = canCollapse && !expanded && index >= COLLAPSED_PLACE_LIMIT;
    });
    placeListToggle.hidden = !canCollapse;
    placeListToggle.setAttribute("aria-expanded", String(expanded));
    placeListToggle.textContent = expanded ? "Show fewer places" : `Show all ${items.length} places`;
  }

  const placeTexts = new Map(publicPlaces.map((place) => [place.id, indexText([
    place.id,
    place.displayName,
    place.city,
    CITY_NAMES_ELSEWHERE[place.city],
    place.region,
    place.country,
    place.placeType,
  ].filter(Boolean).join(" "))]));

  function render() {
    const query = readQuery([...placeTexts.values()], search.value);
    const searching = Boolean(search.value.trim());
    const filtered = sortPlaces(publicPlaces.filter((place) => query.matches(placeTexts.get(place.id))));

    countTarget.textContent = String(filtered.length);
    // The map carries a search and a chosen place in its address like every
    // other listing, and was the only one with no way to put them down.
    updateResetVisibility();
    const correction = query.corrected
      ? `<li class="place-list__empty">Nothing here matches “${escapeHtml(search.value.trim())}”. These results are for “${escapeHtml(query.corrected)}”.</li>`
      : "";
    listTarget.innerHTML = filtered.length
      ? correction + filtered.map((place) => `
            <li>
              <button type="button" data-id="${escapeHtml(place.id)}" aria-current="${String(place.id === selectedId)}">${placeListContent(place)}
              </button>
            </li>`).join("")
      : `<li class="place-list__empty">No places match your search.</li>`;
    listTarget.dataset.prerendered = "false";
    updatePlaceListDisclosure();

    if (selectedId && !filtered.some((place) => place.id === selectedId)) resetSelection();

    markerById.clear();
    markerLayer?.clearLayers();
    const bounds = [];
    for (const place of filtered) {
      if (!map || !Number.isFinite(place.latitude) || !Number.isFinite(place.longitude)) continue;
      const precision = precisionMeta(place);
      const periods = linkedPeriodLabel(place);
      const accessibleLabel = `${place.displayName} — ${precision.label}${periods ? `; linked-event periods: ${periods}` : ""}`;
      const marker = window.L.marker([place.latitude, place.longitude], {
        icon: markerIcon(place, place.id === selectedId),
        keyboard: true,
        title: accessibleLabel,
        alt: accessibleLabel,
        placeRecord: place,
      });
      marker.bindTooltip(
        `<strong>${escapeHtml(place.displayName)}</strong><span class="leaflet-tooltip__meta">${escapeHtml(precision.shortLabel)}</span>`,
        { direction: "top", offset: [0, -14], opacity: 0.96 },
      );
      marker.on("click", () => selectPlace(place, { moveMap: false }));
      // Leaflet maps Enter on a focused marker only to a popup, and these markers
      // carry tooltips, so a keyboard reader reached a labelled button that did
      // nothing when pressed.
      marker.on("keydown", (event) => {
        const key = event.originalEvent?.key;
        if (key !== "Enter" && key !== " ") return;
        event.originalEvent.preventDefault();
        selectPlace(place, { moveMap: false });
      });
      marker.addTo(markerLayer);
      markerById.set(place.id, marker);
      bounds.push([place.latitude, place.longitude]);
    }
    requestAnimationFrame(nameClusters);

    // Typing used to refit the view on every keystroke, and because a zoom
    // change swaps the 1926 sheet for the modern reference layer, the basemap
    // flickered underneath the search box. The map now holds still while a
    // query is being typed and moves only when the result is specific enough
    // to be worth flying to, or when the field is cleared.
    if (map && bounds.length) {
      const selectedPlace = filtered.find((place) => place.id === selectedId);
      if (selectedPlace && Number.isFinite(selectedPlace.latitude) && Number.isFinite(selectedPlace.longitude)) {
        const zoom = selectedPlace.placeType === "city" ? 8 : selectedPlace.placeType === "district" ? 11 : 13;
        // A selected place restored from the URL must be positioned before the
        // cluster plugin is asked to expose its marker. Calling
        // zoomToShowLayer during Leaflet's first layout can otherwise run
        // before the cluster tree has a map and abort the rest of the render.
        map.setView([selectedPlace.latitude, selectedPlace.longitude], zoom, { animate: false });
      } else if (firstView && !searching && journeyPoints.length > 1) {
        map.fitBounds(journeyPoints, { padding: routePadding, maxZoom: HISTORICAL_FULL_ZOOM });
      } else if (!searching) {
        map.fitBounds(bounds, { padding: [42, 42], maxZoom: filtered.length > 8 ? 5 : 10 });
      } else if (bounds.length === 1) {
        map.setView(bounds[0], 11);
      } else if (bounds.length <= 4) {
        map.fitBounds(bounds, { padding: [42, 42], maxZoom: 9 });
      }
      updateBasemap(map.getZoom());
      firstView = false;
    }

    listTarget.querySelectorAll("button").forEach((button) => {
      button.addEventListener("click", () => {
        const place = filtered.find((item) => item.id === button.dataset.id);
        if (!place) return;
        selectPlace(place);
        revealMap();
      });
    });
  }

  // On a phone the place list sits below the map, so a place chosen from it was
  // selected on a map several hundred pixels above the screen. The page now
  // brings the map back into view, clear of the sticky site header.
  function revealMap() {
    // On a phone the list sits below the map. On a wide screen it sits below
    // the details panel, in the same column — so reaching any entry scrolls
    // that panel off the top, and choosing a place then answered 193px above
    // the window: the name, the precision, the periods, the note and the link
    // to the record, all out of sight, on a map only two thirds in view. The
    // whole explorer is brought back either way; there is nothing to choose
    // from once it is on screen.
    const target = compactMapLayout?.matches
      ? document.querySelector(".map-canvas")
      : document.querySelector(".map-explorer");
    if (!target) return;
    const header = document.querySelector("[data-site-header]");
    const offset = header ? header.getBoundingClientRect().height : 0;
    const box = target.getBoundingClientRect();
    const alreadyInView = box.top >= offset && box.bottom <= window.innerHeight;
    if (alreadyInView) return;
    window.scrollTo({
      top: box.top + window.scrollY - offset - 8,
      behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
    });
  }

  search.addEventListener("input", debounce(() => {
    render();
    mapQueryState.write();
  }));
  resetButton?.addEventListener("click", () => {
    search.value = "";
    resetSelection();
    render();
    mapQueryState.write();
    search.focus({ preventScroll: true });
  });
  bindResponsivePlacement();
  render();
  const initialPlace = publicPlaces.find((place) => place.id === selectedId);
  if (initialPlace) selectPlace(initialPlace, { moveMap: false, syncUrl: false });
  mapQueryState.write();
} catch (error) {
  // The printed list is the fallback this section promises, so a failed data
  // request must not replace it with an error.
  if (listTarget?.dataset.prerendered !== "true") {
    countTarget.textContent = "—";
    renderError(listTarget, error);
  }
}
