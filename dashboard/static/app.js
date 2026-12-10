const POLL_INTERVAL_MS = 600;

let latestSnapshot = null;

function colorForMetric(metric, val) {
  let norm = 0;
  if (metric === "turbidity") norm = (val - 10) / 35;
  else if (metric === "tds") norm = (val - 220) / 180;
  else if (metric === "ph") norm = Math.abs(val - 7.2) / 1.5;
  else if (metric === "temp") norm = (val - 22) / 8;

  norm = Math.max(0, Math.min(1, norm));
  const r = Math.round(16 + norm * 210);
  const g = Math.round(165 - norm * 120);
  const b = Math.round(120 - norm * 90);
  return `rgb(${r}, ${g}, ${b})`;
}

function drawBoatMap(snapshot) {
  const canvas = document.getElementById("boat-map");
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  // Subtle water background
  ctx.fillStyle = "#eef6fa";
  ctx.fillRect(0, 0, w, h);

  const wps = snapshot.waypoints || [];
  const readings = snapshot.readings || [];

  const allLats = [...wps.map((p) => p.lat), ...readings.map((p) => p.lat)];
  const allLons = [...wps.map((p) => p.lon), ...readings.map((p) => p.lon)];

  if (allLats.length === 0) {
    ctx.fillStyle = "#475569";
    ctx.font = "14px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Waiting for GPS coordinates...", w / 2, h / 2);
    return;
  }

  let minLat = Math.min(...allLats);
  let maxLat = Math.max(...allLats);
  let minLon = Math.min(...allLons);
  let maxLon = Math.max(...allLons);

  const dLat = maxLat - minLat || 0.001;
  const dLon = maxLon - minLon || 0.001;
  minLat -= dLat * 0.14;
  maxLat += dLat * 0.14;
  minLon -= dLon * 0.14;
  maxLon += dLon * 0.14;

  const pad = 38;
  const plotW = w - pad * 2;
  const plotH = h - pad * 2;
  const scale = Math.min(plotW / (maxLon - minLon), plotH / (maxLat - minLat));
  const offX = pad + (plotW - (maxLon - minLon) * scale) / 2;
  const offY = pad + (plotH - (maxLat - minLat) * scale) / 2;

  const toX = (lon) => offX + (lon - minLon) * scale;
  const toY = (lat) => h - (offY + (lat - minLat) * scale);

  // Gridlines
  ctx.strokeStyle = "#d8e6ef";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const gx = pad + (plotW * i) / 4;
    const gy = pad + (plotH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(gx, pad);
    ctx.lineTo(gx, h - pad);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(pad, gy);
    ctx.lineTo(w - pad, gy);
    ctx.stroke();
  }

  // Planned zigzag waypoints
  if (wps.length > 0) {
    ctx.save();
    ctx.strokeStyle = "#0284c7";
    ctx.lineWidth = 1.8;
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    wps.forEach((wp, i) => {
      const x = toX(wp.lon);
      const y = toY(wp.lat);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.restore();

    wps.forEach((wp) => {
      const x = toX(wp.lon);
      const y = toY(wp.lat);
      ctx.fillStyle = "#0284c7";
      ctx.beginPath();
      ctx.arc(x, y, 4, 0, Math.PI * 2);
      ctx.fill();
    });
  }

  // Recorded trail colored by chosen water metric
  const metric = document.getElementById("map-metric").value;
  readings.forEach((r) => {
    const x = toX(r.lon);
    const y = toY(r.lat);
    ctx.fillStyle = colorForMetric(metric, r[metric]);
    ctx.beginPath();
    ctx.arc(x, y, 4.5, 0, Math.PI * 2);
    ctx.fill();
  });

  // Oriented boat marker at latest position
  if (readings.length > 0) {
    const latest = readings[readings.length - 1];
    const bx = toX(latest.lon);
    const by = toY(latest.lat);
    const rad = ((latest.heading || 0) * Math.PI) / 180;

    ctx.save();
    ctx.translate(bx, by);
    ctx.rotate(rad);
    ctx.fillStyle = "#0a2b3c";
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, -13);
    ctx.lineTo(9, 10);
    ctx.lineTo(0, 5);
    ctx.lineTo(-9, 10);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }
}

function drawSensorChart(snapshot) {
  const canvas = document.getElementById("sensor-chart");
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  ctx.fillStyle = "#f9fbfc";
  ctx.fillRect(0, 0, w, h);

  const readings = (snapshot.readings || []).slice(-80);
  const metric = document.getElementById("chart-metric").value;
  const labels = {
    ph: "pH",
    turbidity: "Turbidity (NTU)",
    tds: "TDS (ppm)",
    temp: "Water Temp (°C)",
  };

  if (readings.length < 2) {
    ctx.fillStyle = "#475569";
    ctx.font = "14px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Waiting for at least 2 samples to plot...", w / 2, h / 2);
    return;
  }

  const vals = readings.map((r) => r[metric]);
  let yMin = Math.min(...vals);
  let yMax = Math.max(...vals);
  const dy = yMax - yMin || 1;
  yMin -= dy * 0.12;
  yMax += dy * 0.12;

  const padL = 56;
  const padR = 20;
  const padT = 26;
  const padB = 34;
  const pw = w - padL - padR;
  const ph = h - padT - padB;

  ctx.strokeStyle = "#e2e8f0";
  ctx.lineWidth = 1;
  ctx.fillStyle = "#475569";
  ctx.font = "11px sans-serif";
  ctx.textAlign = "right";

  for (let i = 0; i <= 4; i++) {
    const frac = i / 4;
    const y = padT + ph - frac * ph;
    const val = yMin + frac * (yMax - yMin);
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + pw, y);
    ctx.stroke();
    ctx.fillText(val.toFixed(metric === "tds" ? 0 : 1), padL - 6, y + 4);
  }

  // Line plot
  ctx.strokeStyle = "#0e7490";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  vals.forEach((v, idx) => {
    const x = padL + (idx / (vals.length - 1)) * pw;
    const y = padT + ph - ((v - yMin) / (yMax - yMin)) * ph;
    if (idx === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  // Points
  ctx.fillStyle = "#0a2b3c";
  vals.forEach((v, idx) => {
    const x = padL + (idx / (vals.length - 1)) * pw;
    const y = padT + ph - ((v - yMin) / (yMax - yMin)) * ph;
    ctx.beginPath();
    ctx.arc(x, y, 2.5, 0, Math.PI * 2);
    ctx.fill();
  });

  ctx.fillStyle = "#0a2b3c";
  ctx.font = "bold 12px sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(`${labels[metric]} — last ${vals.length} samples`, padL, 16);
}

function updateUI(snapshot) {
  latestSnapshot = snapshot;
  const count = snapshot.count || 0;
  document.getElementById("sample-count").textContent = `${count} samples`;

  const badge = document.getElementById("status-badge");
  if (snapshot.replay_running) {
    badge.textContent = "Demo Streaming";
    badge.className = "badge badge-live";
  } else if (snapshot.latest) {
    badge.textContent = "Connected";
    badge.className = "badge badge-live";
  } else {
    badge.textContent = "Waiting for data";
    badge.className = "badge badge-idle";
  }

  const latest = snapshot.latest;
  const alertBanner = document.getElementById("alert-banner");
  if (latest) {
    document.getElementById("kpi-ph").textContent = latest.ph.toFixed(2);
    document.getElementById("kpi-turbidity").innerHTML =
      `${latest.turbidity.toFixed(1)} <span class="unit">NTU</span>`;
    document.getElementById("kpi-tds").innerHTML =
      `${latest.tds.toFixed(0)} <span class="unit">ppm</span>`;
    document.getElementById("kpi-temp").innerHTML =
      `${latest.temp.toFixed(1)} <span class="unit">°C</span>`;
    document.getElementById("kpi-gps").textContent =
      `${latest.lat.toFixed(5)}, ${latest.lon.toFixed(5)}`;
    document.getElementById("kpi-time").textContent =
      `Time: ${latest.time || "--"} | Heading: ${(latest.heading || 0).toFixed(0)}°`;

    if (latest.alerts && latest.alerts.length > 0) {
      alertBanner.classList.remove("hidden");
      document.getElementById("alert-text").textContent = latest.alerts.join(" • ");
    } else {
      alertBanner.classList.add("hidden");
    }
  } else {
    alertBanner.classList.add("hidden");
  }

  // Update recent table (newest first)
  const tbody = document.getElementById("log-tbody");
  const recent = (snapshot.readings || []).slice(-12).reverse();
  if (recent.length === 0) {
    tbody.innerHTML =
      '<tr><td colspan="8" class="empty">No telemetry received yet. Click "Start Demo Stream" or POST to /api/readings.</td></tr>';
  } else {
    tbody.innerHTML = recent
      .map((r) => {
        const hasAlert = r.alerts && r.alerts.length > 0;
        const statusHtml = hasAlert
          ? `<span class="status-alert">${r.alerts.join("; ")}</span>`
          : '<span class="status-ok">Normal</span>';
        return `<tr>
          <td>${r.time}</td>
          <td>${r.lat.toFixed(6)}</td>
          <td>${r.lon.toFixed(6)}</td>
          <td>${r.ph.toFixed(2)}</td>
          <td>${r.turbidity.toFixed(2)}</td>
          <td>${r.tds.toFixed(1)}</td>
          <td>${r.temp.toFixed(2)}</td>
          <td>${statusHtml}</td>
        </tr>`;
      })
      .join("");
  }

  drawBoatMap(snapshot);
  drawSensorChart(snapshot);
}

async function pollReadings() {
  try {
    const res = await fetch("/api/readings?limit=250");
    if (res.ok) {
      const data = await res.json();
      updateUI(data);
    }
  } catch (err) {
    // Retry on next interval
  }
}

document.getElementById("btn-start").addEventListener("click", async () => {
  await fetch("/api/replay/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ interval_sec: 0.3 }),
  });
  pollReadings();
});

document.getElementById("btn-stop").addEventListener("click", async () => {
  await fetch("/api/replay/stop", { method: "POST" });
  pollReadings();
});

document.getElementById("btn-reset").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" });
  pollReadings();
});

document.getElementById("map-metric").addEventListener("change", () => {
  if (latestSnapshot) drawBoatMap(latestSnapshot);
});

document.getElementById("chart-metric").addEventListener("change", () => {
  if (latestSnapshot) drawSensorChart(latestSnapshot);
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(btn.dataset.tab).classList.add("active");
  });
});

pollReadings();
setInterval(pollReadings, POLL_INTERVAL_MS);
