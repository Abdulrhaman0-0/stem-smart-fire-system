/* Firebase web configuration is supplied by the public firebase-public-config.js file. */
(() => {
  const $ = (id) => document.getElementById(id);
  const fmt = (value, digits = 1) =>
    value === null || value === undefined || !Number.isFinite(Number(value))
      ? "—" : Number(value).toFixed(digits);
  const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
  const prettyTime = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
  };
  const showToast = (message) => {
    const toast = $("toast");
    toast.textContent = message;
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3500);
  };

  let environmentChart;
  let signalChart;
  let firebaseDb;

  function chartOptions() {
    return {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#9aadc3", usePointStyle: true, boxWidth: 7, font: { size: 10 } } },
        tooltip: { backgroundColor: "#0b1726", borderColor: "#2a405b", borderWidth: 1, titleColor: "#edf3fb", bodyColor: "#c4d2e2" }
      },
      scales: {
        x: { ticks: { color: "#71859d", maxTicksLimit: 6, font: { size: 9 } }, grid: { color: "rgba(142,162,187,.08)" } },
        y: { ticks: { color: "#71859d", font: { size: 9 } }, grid: { color: "rgba(142,162,187,.08)" } }
      }
    };
  }

  function initCharts() {
    if (!window.Chart) return;
    environmentChart = new Chart($("environment-chart"), {
      type: "line",
      data: { labels: [], datasets: [
        { label: "Temperature °C", data: [], borderColor: "#ffb978", backgroundColor: "#ffb97822", tension: .32, pointRadius: 0, borderWidth: 2, yAxisID: "y" },
        { label: "Humidity %", data: [], borderColor: "#65baff", backgroundColor: "#65baff22", tension: .32, pointRadius: 0, borderWidth: 2, yAxisID: "y1" }
      ] },
      options: { ...chartOptions(), scales: {
        ...chartOptions().scales,
        y: { ...chartOptions().scales.y, position: "left", title: { display: true, text: "°C", color: "#ffb978" } },
        y1: { position: "right", grid: { drawOnChartArea: false }, ticks: { color: "#71859d", font: { size: 9 } }, title: { display: true, text: "%", color: "#65baff" } }
      } }
    });
    signalChart = new Chart($("signal-chart"), {
      type: "line",
      data: { labels: [], datasets: [
        { label: "MQ-2 estimated AO (V)", data: [], borderColor: "#f1c36e", tension: .32, pointRadius: 0, borderWidth: 2 },
        { label: "Sharp estimated AO mean (V)", data: [], borderColor: "#a9b8ca", tension: .32, pointRadius: 0, borderWidth: 2 }
      ] },
      options: chartOptions()
    });
  }

  function renderLatest(row) {
    $("temperature").innerHTML = fmt(row.temperature_c) + "<small>°C</small>";
    $("humidity").innerHTML = fmt(row.humidity_pct) + "<small>%</small>";
    $("mq2").innerHTML = fmt(row.mq2_estimated_ao_v, 3) + "<small>V</small>";
    $("sharp").innerHTML = fmt(row.sharp_estimated_ao_mean_v, 3) + "<small>V</small>";
    $("flame").textContent = row.flame_detected === 1 ? "DETECTED" : row.flame_detected === 0 ? "CLEAR" : "UNKNOWN";
    $("vision").textContent = row.vision_fire_active === true ? "FIRE" : row.vision_fire_active === false ? "CLEAR" : "STALE";
    $("vision-confidence").textContent = "Fire confidence " + fmt(row.vision_fire_confidence, 2);
    $("system-state").textContent = row.fusion_state || "UNKNOWN";
    $("system-state").className = "state-" + String(row.fusion_state || "fault").toLowerCase();
    $("state-reason").textContent = row.fusion_reason || "No decision reason reported.";
    $("degraded-badge").textContent = row.fusion_degraded ? "DEGRADED INPUT" : "INPUTS AVAILABLE";
    $("degraded-badge").className = "health-badge " + (row.fusion_degraded ? "warn" : "");
    $("sensor-ai").textContent = row.sensor_ai_state || "—";
    $("model").textContent = row.sensor_ai_model || "—";
    $("fire-confidence").textContent = fmt(row.vision_fire_confidence, 2);
    $("vision-age").textContent = row.vision_age_s == null ? "Unavailable" : fmt(row.vision_age_s, 1) + " s";
    $("fusion-degraded").textContent = row.fusion_degraded ? "YES" : "NO";
    $("sample-index").textContent = row.sample_index == null ? "—" : String(row.sample_index);
    $("last-updated").textContent = prettyTime(row.timestamp_utc);
  }

  function renderReadings(data) {
    if (!data) return;
    const rows = Object.values(data).sort((a, b) =>
      String(a.timestamp_utc || "").localeCompare(String(b.timestamp_utc || "")));
    const labels = rows.map((r) => {
      const d = new Date(r.timestamp_utc);
      return Number.isNaN(d.getTime()) ? "" : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    });
    if (environmentChart) {
      environmentChart.data.labels = labels;
      environmentChart.data.datasets[0].data = rows.map((r) => r.temperature_c ?? null);
      environmentChart.data.datasets[1].data = rows.map((r) => r.humidity_pct ?? null);
      environmentChart.update("none");
    }
    if (signalChart) {
      signalChart.data.labels = labels;
      signalChart.data.datasets[0].data = rows.map((r) => r.mq2_estimated_ao_v ?? null);
      signalChart.data.datasets[1].data = rows.map((r) => r.sharp_estimated_ao_mean_v ?? null);
      signalChart.update("none");
    }
  }

  function renderEvents(data) {
    const target = $("events");
    if (!data) {
      target.innerHTML = '<div class="empty-state">No events received yet.</div>';
      return;
    }
    const events = Object.values(data).sort((a, b) =>
      String(b.timestamp_utc || "").localeCompare(String(a.timestamp_utc || ""))).slice(0, 20);
    if (!events.length) {
      target.innerHTML = '<div class="empty-state">No state changes received yet.</div>';
      return;
    }
    target.innerHTML = events.map((event) => {
      const state = String(event.state || "UNKNOWN").toUpperCase();
      const safeState = ["NORMAL", "WARNING", "FIRE", "FAULT", "WARMUP"].includes(state) ? state : "UNKNOWN";
      const title = safeState === "NORMAL" ? "System recovered to NORMAL" : "System entered " + safeState;
      return '<div class="event-row"><span class="event-dot ' + safeState + '"></span>' +
        '<div><div class="event-title">' + escapeHtml(title) + '</div><div class="event-reason">' +
        escapeHtml(event.reason || "State change") + '</div></div><time class="event-time">' +
        escapeHtml(prettyTime(event.timestamp_utc)) + '</time></div>';
    }).join("");
  }

  function start() {
    const cfg = window.smartFireFirebaseConfig;
    if (!cfg || !cfg.apiKey || !cfg.databaseURL || !cfg.projectId) {
      showToast("Add your Firebase web settings to web/firebase-public-config.js.");
      $("connection").textContent = "Setup required";
      $("connection").className = "connection offline";
      return;
    }
    $("device-id").textContent = cfg.deviceId || "raspberry-pi-5";
    initCharts();
    try {
      const { deviceId: configuredDeviceId, ...firebaseOptions } = cfg;
      firebase.initializeApp(firebaseOptions);
      firebaseDb = firebase.database();
      const deviceId = configuredDeviceId || "raspberry-pi-5";
      let connected = false, latestRow = null, readFailed = false, serverOffset = 0;
      function refreshStatus() {
        const age = Date.now() + serverOffset - Date.parse(latestRow?.timestamp_utc || "");
        const fresh = connected && !readFailed && Number.isFinite(age) && age >= -5000 && age <= 15000;
        $("connection").textContent = readFailed ? "Read error" : !connected ? "Reconnecting" : fresh ? "Live telemetry" : "Device offline / stale";
        $("connection").className = "connection " + (fresh ? "online" : "offline");
        if (latestRow) {
          $("system-state").textContent = (fresh ? "" : "STALE — ") + (latestRow.fusion_state || "UNKNOWN");
          $("system-state").className = fresh ? "state-" + String(latestRow.fusion_state || "fault").toLowerCase() : "state-fault";
          $("state-reason").textContent = fresh ? (latestRow.fusion_reason || "No decision reason reported.") : "Last reported state only. Fresh device telemetry unavailable.";
        }
      }
      firebaseDb.ref(".info/serverTimeOffset").on("value", s => { serverOffset = Number(s.val()) || 0; refreshStatus(); });
      firebaseDb.ref(".info/connected").on("value", s => { connected = s.val() === true; refreshStatus(); });
      firebaseDb.ref("devices/" + deviceId + "/latest").on("value", s => {
        latestRow = s.val();
        readFailed = false;
        if (latestRow) renderLatest(latestRow);
        else {
          $("system-state").textContent = "WAITING FOR DATA";
          $("system-state").className = "state-fault";
          $("state-reason").textContent = "No telemetry received.";
        }
        refreshStatus();
      }, error => { readFailed = true; refreshStatus(); showToast("Latest telemetry: " + error.message); });
      firebaseDb.ref("devices/" + deviceId + "/readings").limitToLast(120).on("value", s => renderReadings(s.val()), error => showToast("History: " + error.message));
      firebaseDb.ref("devices/" + deviceId + "/events").limitToLast(20).on("value", s => renderEvents(s.val()), error => showToast("Events: " + error.message));
      window.setInterval(refreshStatus, 1000);
    } catch (error) {
      $("connection").textContent = "Configuration error";
      $("connection").className = "connection offline";
      showToast(error.message);
    }
  }

  document.addEventListener("DOMContentLoaded", start);
})();
