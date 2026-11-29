/* Shared Leaflet choropleth for district basket cost (MYDS palette). */
const KHK_COLORS = ["#DBEAFE", "#93C5FD", "#3B82F6", "#1D4ED8", "#1E3A8A"];

async function initDistrictMap(elId, opts = {}) {
  const el = document.getElementById(elId);
  if (!el) return null;

  const [geo, rows] = await Promise.all([
    fetch("/static/geo/malaysia_districts.geojson").then((r) => r.json()),
    fetch("/api/districts").then((r) => r.json()),
  ]);

  const byKey = new Map(rows.map((r) => [`${r.state}|${r.district}`, r]));
  const costs = rows
    .map((r) => Number(r.cost))
    .filter((v) => v > 0)
    .sort((a, b) => a - b);
  const q = (p) => costs[Math.floor(p * (costs.length - 1))];
  const breaks = [q(0), q(0.2), q(0.4), q(0.6), q(0.8), q(1)];

  function colorFor(value) {
    if (!value) return "#E4E4E7";
    for (let i = 0; i < KHK_COLORS.length; i++) {
      if (value <= breaks[i + 1]) return KHK_COLORS[i];
    }
    return KHK_COLORS[KHK_COLORS.length - 1];
  }

  const map = L.map(el, {
    zoomControl: opts.zoomControl !== false,
    scrollWheelZoom: opts.scrollWheelZoom === true,
    attributionControl: true,
  }).setView([4.2, 102.4], opts.zoom || 6);

  el._khkMap = map;

  L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    { attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ", maxZoom: 16 }
  ).addTo(map);

  const rm = (v) =>
    Number(v).toLocaleString("ms-MY", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const layers = new Map();
  const selection = { a: opts.selected?.a || null, b: opts.selected?.b || null };

  function paint() {
    layers.forEach((lyr, key) => {
      const base = { color: "#FFFFFF", weight: 0.8, fillOpacity: 0.9 };
      if (key === selection.a) {
        lyr.setStyle({ ...base, color: "#2563EB", weight: 3, dashArray: null });
        lyr.bringToFront();
      } else if (key === selection.b) {
        lyr.setStyle({ ...base, color: "#CA8A04", weight: 3, dashArray: "6 3" });
        lyr.bringToFront();
      } else {
        lyr.setStyle({ ...base, color: "#FFFFFF", weight: 0.8, dashArray: null });
      }
    });
  }

  const layer = L.geoJSON(geo, {
    style: (feature) => {
      const key = `${feature.properties.state}|${feature.properties.district}`;
      const row = byKey.get(key);
      return {
        color: "#FFFFFF",
        weight: 0.8,
        fillColor: colorFor(row ? Number(row.cost) : null),
        fillOpacity: 0.9,
      };
    },
    onEachFeature: (feature, lyr) => {
      const key = `${feature.properties.state}|${feature.properties.district}`;
      const row = byKey.get(key);
      layers.set(key, lyr);
      if (!row) {
        lyr.bindTooltip(`<strong>${feature.properties.district}</strong><br><span class="muted">Tiada data</span>`);
        return;
      }
      const share = row.income_median ? (row.cost / row.income_median) * 100 : null;
      lyr.bindTooltip(
        `<strong>${row.district}</strong><br>` +
          `<span class="muted">${row.state}</span><br>` +
          `Bakul asas: <strong>RM${rm(row.cost)}</strong><br>` +
          `Pendapatan median: RM${Number(row.income_median).toLocaleString("ms-MY")}<br>` +
          (share ? `Beban bakul: ${share.toFixed(1)}%` : "")
      );
      lyr.on("click", () => {
        if (opts.onDistrictClick) {
          opts.onDistrictClick(row);
        } else {
          window.location.href = `/kawasan/${encodeURIComponent(row.state)}/${encodeURIComponent(row.district)}`;
        }
      });
      lyr.on("mouseover", () => lyr.setStyle({ weight: 2.2, color: "#1D4ED8" }));
      lyr.on("mouseout", paint);
    },
  }).addTo(map);

  if (opts.fit !== false) map.fitBounds(layer.getBounds(), { padding: [12, 12] });
  paint();

  if (opts.legendId) {
    const legend = document.getElementById(opts.legendId);
    if (legend) {
      legend.innerHTML = KHK_COLORS.map(
        (color, i) =>
          `<span><i class="legend-swatch" style="background:${color}"></i> ` +
          `RM${Math.round(breaks[i])}–${Math.round(breaks[i + 1])}</span>`
      ).join("");
    }
  }

  const ctl = {
    map,
    layers,
    setSelection(a, b) {
      selection.a = a || null;
      selection.b = b || null;
      paint();
    },
    focusSelection() {
      const chosen = [selection.a, selection.b]
        .map((key) => layers.get(key))
        .filter(Boolean);
      if (chosen.length) {
        const group = L.featureGroup(chosen);
        map.fitBounds(group.getBounds(), {
          padding: [50, 50],
          maxZoom: 9,
          animate: false,
        });
      }
    },
  };
  el._khkCtl = ctl;
  return ctl;
}
