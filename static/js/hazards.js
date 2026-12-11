(() => {
  const $ = (id) => document.getElementById(id);
  const styles = { speed_bump: ["#B45309", "●"], pothole: ["#7C3AED", "▲"], road_edge: ["#B91C1C", "■"], other: ["#334155", "◆"] };
  let filter = "", map = null, layer = null, fitted = false, me = null;

  if (window.L) {
    map = L.map("map").setView([31.4165, 31.8133], 13);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors" }).addTo(map);
    layer = L.layerGroup().addTo(map);
  } else {
    $("map").textContent = "Map library could not load (internet needed). The table still works.";
  }

  function icon(type) {
    const [color, glyph] = styles[type] || styles.other;
    return L.divIcon({ className: "", iconSize: [26, 26], html: `<div style="width:26px;height:26px;border-radius:50%;background:#fff;border:2px solid ${color};color:${color};display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700">${glyph}</div>` });
  }

  function render(d) {
    $("hazard-rows").innerHTML = d.results.map((h) =>
      `<tr><td>${RS.esc(h.type_label)}</td><td>${h.latitude === null ? "no GPS fix" : `${h.latitude.toFixed(5)}, ${h.longitude.toFixed(5)}`}</td>` +
      `<td>${new Date(h.detected_at).toLocaleString()}</td><td>${h.confidence}%</td><td>${h.is_simulated ? '<span class="badge warn">Simulated</span>' : h.source === "manual" ? "Manual" : "Real"}</td></tr>`).join("")
      || '<tr><td colspan="5" class="mut">No hazards recorded yet</td></tr>';
    if (!map) return;
    layer.clearLayers();
    const pts = [];
    d.results.filter((h) => h.latitude !== null).forEach((h) => {
      L.marker([h.latitude, h.longitude], { icon: icon(h.type), title: h.type_label })
        .bindPopup(`<strong>${RS.esc(h.type_label)}</strong><br>${h.latitude.toFixed(5)}, ${h.longitude.toFixed(5)}<br>${h.confidence}% · ${new Date(h.detected_at).toLocaleString()}${h.is_simulated ? "<br><em>Simulated</em>" : ""}`)
        .addTo(layer);
      pts.push([h.latitude, h.longitude]);
    });
    if (pts.length && !fitted) { map.fitBounds(pts, { padding: [30, 30], maxZoom: 17 }); fitted = true; }
  }

  async function load() {
    try { render(await RS.getJSON(`/hazards/api/${filter ? `?type=${filter}` : ""}`)); } catch (e) { /* keep old data */ }
  }

  async function gps() {
    try {
      const d = await RS.getJSON("/api/status/");
      const g = d.gps || {};
      RS.setBadge($("gps-badge"), g.simulated ? "warn" : g.has_fix ? "ok" : "off", g.has_fix ? `GPS: ${g.simulated ? "simulated " : ""}fix` : "GPS: no fix");
      if (map && g.has_fix) {
        if (!me) me = L.circleMarker([g.latitude, g.longitude], { radius: 7, color: "#0E7490", fillOpacity: 0.9 }).addTo(map);
        me.setLatLng([g.latitude, g.longitude]);
      }
    } catch (e) { /* ignore */ }
  }

  $("filters").addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-type]");
    if (!btn) return;
    filter = btn.dataset.type;
    document.querySelectorAll("#filters .chip").forEach((b) => b.classList.toggle("on", b === btn));
    load();
  });

  $("report-btn").addEventListener("click", async () => {
    const msg = $("report-msg");
    msg.classList.remove("hidden");
    const res = await fetch("/hazards/api/manual/", {
      method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": RS.csrf() },
      body: JSON.stringify({ hazard_type: filter || "other" }),
    });
    const data = await res.json();
    msg.textContent = res.ok ? `Recorded ${data.type_label} at ${data.latitude.toFixed(5)}, ${data.longitude.toFixed(5)}.` : `Not recorded: ${typeof data.error === "string" ? data.error : JSON.stringify(data.error)}`;
    load();
  });

  load(); gps();
  setInterval(load, 5000);
  setInterval(gps, 2000);
})();
