(() => {
  const $ = (id) => document.getElementById(id);
  const watch = RS.makeBeepWatcher();
  const stateClass = { connected: "ok", error: "bad", disabled: "off" };

  function renderSensors(sensors) {
    const names = { thermal: "Thermal camera", range: "Range sensor", gps: "GPS", imu: "Accelerometer (IMU)", ground: "Ground sensor" };
    $("sensor-rows").innerHTML = Object.entries(sensors).map(([key, s]) =>
      `<tr><td>${RS.esc(names[key] || key)}</td><td><span class="badge ${stateClass[s.state] || "off"}">${RS.esc(s.state)}</span></td>` +
      `<td>${s.simulated ? '<span class="badge warn">Simulated</span>' : "Real"}</td><td>${RS.esc(s.message)}</td></tr>`).join("");
  }

  function render(d) {
    const sim = d.mode === "simulation";
    $("source-line").textContent = sim ? "Data source: SIMULATED sensors (no real hardware readings)" : "Data source: real hardware";
    const sensors = d.sensors || {};
    const anyError = Object.values(sensors).some((s) => s.state === "error");
    RS.setBadge($("sys-badge"), !d.started ? "off" : anyError ? "bad" : "ok", !d.started ? "Starting" : anyError ? "Sensor problem" : "System running");
    renderSensors(sensors);

    const cam = sensors.thermal || { state: "disabled" };
    $("cam-state").textContent = cam.state === "connected" ? "Connected" : cam.state === "error" ? "Error" : "Disabled";
    RS.setBadge($("cam-badge"), cam.simulated ? "warn" : stateClass[cam.state], cam.simulated ? "Simulated feed" : "Real camera");

    const g = d.gps || {};
    $("gps-state").textContent = g.has_fix ? `Fix${g.satellites ? ` · ${g.satellites} sats` : ""}` : "No fix";
    RS.setBadge($("gps-badge"), g.simulated ? "warn" : g.has_fix ? "ok" : "off", g.simulated ? "Simulated position" : g.state || "–");
    $("gps-pos").textContent = g.has_fix ? `${g.latitude.toFixed(5)}, ${g.longitude.toFixed(5)}` : "";

    const t = d.thermal || {};
    const active = !!t.alert_active;
    $("alert-count").textContent = active ? 1 : 0;
    RS.setBadge($("alert-badge"), active ? "bad" : "off", active ? "Within target range" : "Clear");
    $("alert-banner").classList.toggle("hidden", !active);
    const det = (t.detections || [])[0];
    if (active && det) $("alert-text").textContent = `Possible living object ~${RS.dist(det.distance_m)} (${det.distance_source === "range_sensor" ? "measured" : "estimated"}${sim ? ", simulated" : ""})`;
    watch(t.beep_seq || 0, t.browser_beep);

    $("hazard-count").textContent = d.hazard_count;
    $("event-rows").innerHTML = d.latest_events.map((e) =>
      `<tr><td>${RS.time(e.started_at)}</td><td>${RS.esc(e.label)}${e.is_simulated ? " (sim)" : ""}</td><td>${RS.dist(e.distance_m)}</td><td>${e.confidence}</td><td>${e.alert_count}</td></tr>`).join("")
      || '<tr><td colspan="5" class="mut">No detections yet</td></tr>';
    $("hazard-rows").innerHTML = d.latest_hazards.map((h) =>
      `<tr><td>${RS.time(h.detected_at)}</td><td>${RS.esc(h.type_label)}${h.is_simulated ? " (sim)" : ""}</td>` +
      `<td>${h.latitude === null ? "no GPS fix" : `${h.latitude.toFixed(5)}, ${h.longitude.toFixed(5)}`}</td><td>${h.confidence}%</td></tr>`).join("")
      || '<tr><td colspan="4" class="mut">No hazards recorded yet</td></tr>';
  }

  async function tick() {
    try { render(await RS.getJSON("/api/status/")); }
    catch (e) { RS.setBadge($("sys-badge"), "bad", "Server unreachable"); }
  }
  tick();
  setInterval(tick, 1000);
})();
