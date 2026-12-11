/* Shared helpers: fetch, escaping, formatting and the browser beep. */
const RS = (() => {
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const time = (iso) => (iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "–");
  const dist = (m) => (m === null || m === undefined ? "–" : `${m} m`);

  async function getJSON(url) {
    const res = await fetch(url, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  function csrf() {
    const el = document.querySelector("[name=csrfmiddlewaretoken]");
    return el ? el.value : "";
  }

  let audio = null;
  function enableSound() {
    if (!audio) audio = new (window.AudioContext || window.webkitAudioContext)();
    if (audio.state === "suspended") audio.resume();
    return audio;
  }
  function beep() {
    if (!audio) return false;            // browsers need a user click first
    const osc = audio.createOscillator();
    const gain = audio.createGain();
    osc.frequency.value = 1000;
    gain.gain.value = 0.2;
    osc.connect(gain).connect(audio.destination);
    osc.start();
    osc.stop(audio.currentTime + 0.3);
    return true;
  }

  /* Beep when the server's beep counter increases (not for the value present at page load). */
  function makeBeepWatcher() {
    let last = null;
    return (seq, enabled) => {
      if (last !== null && seq > last && enabled) beep();
      last = seq;
    };
  }

  function setBadge(el, cls, text) {
    el.className = `badge ${cls}`;
    el.textContent = text;
  }

  function wireSoundButtons() {
    for (const id of ["sound-btn", "test-beep"]) {
      const btn = document.getElementById(id);
      if (btn) btn.addEventListener("click", () => { enableSound(); beep(); if (id === "sound-btn") btn.textContent = "Browser beep enabled"; });
    }
  }
  document.addEventListener("DOMContentLoaded", wireSoundButtons);

  return { esc, time, dist, getJSON, csrf, beep, enableSound, makeBeepWatcher, setBadge };
})();
