(() => {
  const $ = (id) => document.getElementById(id);
  const canvas = $("thermal");
  const ctx = canvas.getContext("2d");
  const watch = RS.makeBeepWatcher();
  const stops = [[0, [15, 10, 60]], [0.35, [140, 30, 110]], [0.7, [240, 120, 20]], [1, [255, 245, 170]]];

  function color(x) {
    for (let i = 1; i < stops.length; i++) {
      if (x <= stops[i][0]) {
        const [a, ca] = stops[i - 1], [b, cb] = stops[i], f = (x - a) / (b - a);
        return `rgb(${ca.map((v, k) => Math.round(v + (cb[k] - v) * f)).join(",")})`;
      }
    }
    return "rgb(255,245,170)";
  }

  function draw(s) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!s.frame) return;
    const flat = s.frame.flat(), lo = Math.min(...flat), hi = Math.max(...flat);
    const sx = canvas.width / s.cols, sy = canvas.height / s.rows;
    s.frame.forEach((row, r) => row.forEach((t, c) => {
      ctx.fillStyle = color((t - lo) / Math.max(hi - lo, 0.1));
      ctx.fillRect(c * sx, r * sy, sx + 0.5, sy + 0.5);
    }));
    s.detections.forEach((d) => {
      const [r0, c0, r1, c1] = d.bbox;
      ctx.lineWidth = 3;
      ctx.strokeStyle = d.in_range ? "#FF4D4D" : "#FFFFFF";
      ctx.strokeRect(c0 * sx, r0 * sy, (c1 - c0 + 1) * sx, (r1 - r0 + 1) * sy);
    });
    $("frame-info").textContent = `Frame range ${lo.toFixed(1)}–${hi.toFixed(1)} °C · ${s.cols}×${s.rows} px · colours scaled per frame.`;
  }

  function render(s) {
    const cam = s.camera || { state: "disabled", message: "" };
    const cls = cam.state === "connected" ? (s.simulated ? "warn" : "ok") : cam.state === "error" ? "bad" : "off";
    RS.setBadge($("cam-badge"), cls, cam.state === "connected" ? (s.simulated ? "Simulated camera" : "Camera connected") : cam.state === "error" ? "Camera error" : "Camera disabled");
    $("sim-tag").classList.toggle("hidden", !s.simulated);
    draw(s);

    const target = s.target_distance_m;
    const det = (s.detections || [])[0];
    $("dist-hint").textContent = `Target range: ${target ?? "–"} m. Distance is ${det && det.distance_source === "range_sensor" ? "measured by the range sensor" : "an estimate from object size"}; accuracy is low.`;
    if (det) {
      $("dist").textContent = RS.dist(det.distance_m);
      const bar = $("dist-bar");
      bar.style.width = `${Math.min(100, Math.max(5, 100 * (1 - det.distance_m / (target * 2))))}%`;
      bar.className = `fill ${det.in_range ? "bad" : ""}`;
      RS.setBadge($("det-badge"), det.in_range ? "bad" : "info", "Likely living object");
      $("det-detail").textContent = `Score ${det.confidence}/100 · mean ${det.mean_temp_c} °C · +${det.contrast_c} °C above background${det.clipped ? " · fills frame edge (very close)" : ""}`;
    } else {
      $("dist").textContent = "–";
      $("dist-bar").style.width = "0";
      RS.setBadge($("det-badge"), "off", cam.state === "error" ? "No data" : "No detection");
      $("det-detail").textContent = cam.message || "";
    }
    RS.setBadge($("alert-badge"), s.alert_active ? "bad" : "off", s.alert_active ? "ALERT" : "No alert");
    $("alert-banner").classList.toggle("hidden", !s.alert_active);
    if (s.alert_active && det) $("alert-text").textContent = `Possible living object ~${RS.dist(det.distance_m)} (within ${target} m)`;
    watch(s.beep_seq || 0, s.browser_beep);
  }

  async function history() {
    try {
      const d = await RS.getJSON("/thermal/api/events/");
      $("history-rows").innerHTML = d.results.map((e) =>
        `<tr><td>${RS.time(e.started_at)}</td><td>${RS.esc(e.label)}</td><td>${RS.dist(e.min_distance_m)}</td><td>${e.confidence}</td>` +
        `<td>${e.entered_range ? "Yes" : "No"}</td><td>${e.alert_count}</td><td>${e.is_simulated ? '<span class="badge warn">Simulated</span>' : "Real"}</td></tr>`).join("")
        || '<tr><td colspan="7" class="mut">No detections yet</td></tr>';
    } catch (e) { /* keep last table */ }
  }

  async function tick() {
    try { render(await RS.getJSON("/thermal/api/state/")); }
    catch (e) { RS.setBadge($("cam-badge"), "bad", "Server unreachable"); }
  }
  tick(); history();
  setInterval(tick, 700);
  setInterval(history, 4000);
})();
