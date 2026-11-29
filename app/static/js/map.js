/* Shared Leaflet choropleth for district basket cost. */
const KHK_COLORS = ["#1f7a5c", "#6aa84f", "#d9b64a", "#d98b3a", "#b34a3a"];

async function initDistrictMap(elId, opts = {}) {
  const el = document.getElementById(elId);
  if (!el) return;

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
    if (!value) return "#d8d2c4";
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

  L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    {
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
      maxZoom: 16,
    }
  ).addTo(map);

  const rm = (v) =>
    Number(v).toLocaleString("ms-MY", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const layer = L.geoJSON(geo, {
    style: (feature) => {
      const key = `${feature.properties.state}|${feature.properties.district}`;
      const row = byKey.get(key);
      return {
        color: "#fffdf7",
        weight: 0.8,
        fillColor: colorFor(row ? Number(row.cost) : null),
        fillOpacity: 0.88,
      };
    },
    onEachFeature: (feature, lyr) => {
      const key = `${feature.properties.state}|${feature.properties.district}`;
      const row = byKey.get(key);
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
        window.location.href = `/kawasan/${encodeURIComponent(row.state)}/${encodeURIComponent(row.district)}`;
      });
      lyr.on("mouseover", () => lyr.setStyle({ weight: 2, color: "#0b6b4f" }));
      lyr.on("mouseout", () => lyr.setStyle({ weight: 0.8, color: "#fffdf7" }));
    },
  }).addTo(map);

  if (opts.fit !== false) map.fitBounds(layer.getBounds(), { padding: [12, 12] });
  if (opts.legendId) {
    const legend = document.getElementById(opts.legendId);
    if (legend) {
      legend.innerHTML = breaks
        .slice(0, 5)
        .map(
          (b, i) =>
            `<span><i class="legend-swatch" style="background:${KHK_COLORS[i]}"></i> ` +
            `RM${Math.round(b)}–${Math.round(breaks[i + 1])}</span>`
        )
        .join("");
    }
  }
  return map;
}
