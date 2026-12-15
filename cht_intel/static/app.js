const state = {
  events: [],
  allStaticEvents: [],
  selectedId: null,
  staticMode: false,
};

const map = L.map("map").setView([22.45, 92.15], 8);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

const markerLayer = L.layerGroup().addTo(map);

function statusColor(status) {
  switch (status) {
    case "confirmed": return "#22c55e";
    case "corroborated": return "#38bdf8";
    case "dismissed": return "#ef4444";
    default: return "#f59e0b";
  }
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function showToast(msg) {
  const el = document.getElementById("status-toast");
  el.textContent = msg;
  setTimeout(() => { if (el.textContent === msg) el.textContent = ""; }, 4500);
}

async function fetchJSON(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  return res.json();
}

async function detectMode() {
  try {
    const res = await fetch("/api/health");
    state.staticMode = !res.ok;
  } catch {
    state.staticMode = true;
  }

  if (state.staticMode) {
    ["btn-seed", "btn-ingest", "btn-manual"].forEach((id) => {
      const btn = document.getElementById(id);
      if (btn) btn.style.display = "none";
    });
    document.getElementById("link-csv").setAttribute("href", "./data/cht_events.csv");
    document.getElementById("link-geojson").setAttribute("href", "./data/events.geojson");
    showToast("Static snapshot mode (updated via GitHub Actions)");
  }
}

async function loadSummary() {
  const summary = state.staticMode
    ? await fetchJSON("./data/summary.json")
    : await fetchJSON("/api/analytics/summary");
  document.getElementById("kpi-events").textContent = summary.total_events;
  document.getElementById("kpi-reports").textContent = summary.total_raw_reports;
  document.getElementById("kpi-confidence").textContent = Number(summary.average_confidence).toFixed(2);
  const verified = (summary.by_status || [])
    .filter((s) => s.status === "corroborated" || s.status === "confirmed")
    .reduce((acc, s) => acc + s.count, 0);
  document.getElementById("kpi-verified").textContent = verified;
}

function currentFilters() {
  return {
    q: document.getElementById("f-query").value.trim().toLowerCase(),
    district: document.getElementById("f-district").value,
    event_type: document.getElementById("f-type").value,
    status: document.getElementById("f-status").value,
  };
}

function currentFilterParams() {
  const f = currentFilters();
  const params = new URLSearchParams();
  if (f.q) params.set("q", f.q);
  if (f.district) params.set("district", f.district);
  if (f.event_type) params.set("event_type", f.event_type);
  if (f.status) params.set("status", f.status);
  return params.toString();
}

async function loadEvents() {
  if (state.staticMode) {
    if (!state.allStaticEvents.length) {
      const data = await fetchJSON("./data/events.json");
      state.allStaticEvents = data.events || [];
    }
    const f = currentFilters();
    state.events = state.allStaticEvents.filter((ev) => {
      if (f.district && ev.district !== f.district) return false;
      if (f.event_type && ev.event_type !== f.event_type) return false;
      if (f.status && ev.status !== f.status) return false;
      if (f.q) {
        const hay = `${ev.title} ${ev.summary} ${ev.location_name || ""}`.toLowerCase();
        if (!hay.includes(f.q)) return false;
      }
      return true;
    });
  } else {
    const qs = currentFilterParams();
    const data = await fetchJSON(`/api/events${qs ? `?${qs}` : ""}`);
    state.events = data.events || [];
  }

  document.getElementById("event-count").textContent = state.events.length;
  renderMap();
  renderTimeline();
}

function renderMap() {
  markerLayer.clearLayers();
  state.events.forEach((ev) => {
    if (ev.lat == null || ev.lon == null) return;
    const marker = L.circleMarker([ev.lat, ev.lon], {
      radius: 7 + Math.min(5, ev.source_count),
      color: statusColor(ev.status),
      fillColor: statusColor(ev.status),
      fillOpacity: 0.65,
      weight: 2,
    });
    marker.bindPopup(
      `<strong>${escapeHtml(ev.location_name || ev.district || "CHT")}</strong><br/>` +
      `${escapeHtml(ev.title)}<br/>` +
      `<small>${escapeHtml(ev.event_type)} · conf ${ev.confidence.toFixed(2)} (${ev.source_count} src)</small>`
    );
    marker.on("click", () => selectEvent(ev.id));
    marker.addTo(markerLayer);
  });
}

function renderTimeline() {
  const container = document.getElementById("event-list");
  if (!state.events.length) {
    container.innerHTML = `<div class="empty-detail"><p>No matching events. Try "Seed Demo" or "Run Live Ingest".</p></div>`;
    return;
  }

  container.innerHTML = state.events
    .map((ev) => {
      const activeClass = ev.id === state.selectedId ? "active" : "";
      const loc = ev.location_name || ev.district || "CHT";
      return `
        <div class="event-row ${activeClass}" data-id="${ev.id}">
          <div class="event-row-top">
            <span class="badge status-${escapeHtml(ev.status)}">${escapeHtml(ev.status)}</span>
            <span class="event-meta">${escapeHtml(ev.occurred_at.slice(0, 10))} · conf ${ev.confidence.toFixed(2)} · ${ev.source_count} src</span>
          </div>
          <div class="event-title">${escapeHtml(ev.title)}</div>
          <div class="event-meta">
            <span>${escapeHtml(loc)}${ev.district ? ` (${escapeHtml(ev.district)})` : ""}</span>
            <span>${escapeHtml(ev.event_type)}</span>
            ${ev.actors.length ? `<span>Orgs: ${escapeHtml(ev.actors.join(", "))}</span>` : ""}
          </div>
        </div>
      `;
    })
    .join("");

  container.querySelectorAll(".event-row").forEach((row) => {
    row.addEventListener("click", () => selectEvent(Number(row.dataset.id)));
  });
}

async function selectEvent(eventId) {
  state.selectedId = eventId;
  renderTimeline();
  const detail = state.staticMode
    ? state.allStaticEvents.find((e) => e.id === eventId)
    : await fetchJSON(`/api/events/${eventId}`);
  if (!detail) return;

  const pane = document.getElementById("detail-pane");
  const sourcesHtml = (detail.sources || [])
    .map(
      (s) => `
      <div class="source-item">
        <div><strong>${escapeHtml(s.source_name)}</strong> <small>(${escapeHtml(s.source_tier)})</small></div>
        <div><a href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(s.title)}</a></div>
        <div class="event-meta">${escapeHtml(s.published_at)} · lang: ${escapeHtml(s.language)}</div>
      </div>`
    )
    .join("");

  const reviewsHtml = (detail.reviews || []).length
    ? detail.reviews
        .map(
          (r) => `
        <div class="review-item">
          <div><strong>${escapeHtml(r.reviewer)}</strong>: ${escapeHtml(r.previous_status)} → <strong>${escapeHtml(r.new_status)}</strong></div>
          <div>${escapeHtml(r.notes || "No notes")}</div>
          <div class="event-meta">${escapeHtml(r.reviewed_at)}</div>
        </div>`
        )
        .join("")
    : `<p class="event-meta">No manual analyst reviews recorded yet.</p>`;

  const reviewFormHtml = state.staticMode
    ? `<p class="event-meta">Analyst review writes require a live FastAPI backend (local or Render/Docker deployment).</p>`
    : `
      <form class="review-form" id="review-form">
        <label>Verification Status
          <select name="status">
            <option value="unverified" ${detail.status === "unverified" ? "selected" : ""}>Unverified</option>
            <option value="corroborated" ${detail.status === "corroborated" ? "selected" : ""}>Corroborated</option>
            <option value="confirmed" ${detail.status === "confirmed" ? "selected" : ""}>Confirmed</option>
            <option value="dismissed" ${detail.status === "dismissed" ? "selected" : ""}>Dismissed</option>
          </select>
        </label>
        <label>Analyst Name
          <input name="reviewer" required placeholder="e.g. Duty Analyst" value="Duty Analyst" />
        </label>
        <label>Notes
          <textarea name="notes" rows="2" placeholder="Corroboration basis or assessment..."></textarea>
        </label>
        <button type="submit" class="btn btn-primary">Save Review</button>
      </form>`;

  pane.innerHTML = `
    <div>
      <span class="badge status-${escapeHtml(detail.status)}">${escapeHtml(detail.status)}</span>
      <h3 style="margin:8px 0 6px;">${escapeHtml(detail.title)}</h3>
      <p style="font-size:13px;color:var(--muted);margin:0 0 10px;">${escapeHtml(detail.summary)}</p>
      <div class="event-meta">
        <span>Location: <strong>${escapeHtml(detail.location_name || detail.district || "Unspecified")}</strong></span>
        <span>Type: <strong>${escapeHtml(detail.event_type)}</strong></span>
        <span>Confidence: <strong>${detail.confidence.toFixed(2)}</strong></span>
      </div>
      ${detail.actors.length ? `<div class="event-meta" style="margin-top:6px;">Referenced organizations: ${escapeHtml(detail.actors.join(", "))}</div>` : ""}
    </div>

    <div class="detail-section">
      <h4>Source Provenance (${(detail.sources || []).length})</h4>
      ${sourcesHtml}
    </div>

    <div class="detail-section">
      <h4>Analyst Review</h4>
      ${reviewFormHtml}
    </div>

    <div class="detail-section">
      <h4>Audit Trail</h4>
      ${reviewsHtml}
    </div>
  `;

  if (!state.staticMode) {
    document.getElementById("review-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = new FormData(e.target);
      await fetchJSON(`/api/events/${eventId}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: form.get("status"),
          reviewer: form.get("reviewer"),
          notes: form.get("notes"),
        }),
      });
      showToast("Review saved.");
      await refreshAll();
      await selectEvent(eventId);
    });
  }
}

async function refreshAll() {
  await Promise.all([loadSummary(), loadEvents()]);
}

document.getElementById("btn-seed").addEventListener("click", async () => {
  const res = await fetchJSON("/api/ingest/seed", { method: "POST" });
  showToast(`Seeded ${res.relevant_count} reports (${res.created_events} new events).`);
  await refreshAll();
});

document.getElementById("btn-ingest").addEventListener("click", async () => {
  showToast("Fetching live RSS + GDELT...");
  try {
    const res = await fetchJSON("/api/ingest/live", { method: "POST" });
    const created = (res.runs || []).reduce((a, r) => a + r.created_events, 0);
    const relevant = (res.runs || []).reduce((a, r) => a + r.relevant_count, 0);
    showToast(`Live ingest done: ${relevant} relevant reports, ${created} new events.`);
    await refreshAll();
  } catch (err) {
    showToast(`Ingest failed: ${err.message}`);
  }
});

const manualModal = document.getElementById("manual-modal");
document.getElementById("btn-manual").addEventListener("click", () => manualModal.showModal());
document.getElementById("close-manual").addEventListener("click", () => manualModal.close());
document.getElementById("manual-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  await fetchJSON("/api/ingest/manual", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: fd.get("title"),
      source_name: fd.get("source_name"),
      source_tier: fd.get("source_tier"),
      language: fd.get("language"),
      url: fd.get("url"),
      summary: fd.get("summary"),
      force_relevant: true,
    }),
  });
  manualModal.close();
  e.target.reset();
  showToast("Manual public report ingested.");
  await refreshAll();
});

const sitrepModal = document.getElementById("sitrep-modal");
document.getElementById("btn-sitrep").addEventListener("click", async () => {
  const url = state.staticMode ? "./data/SITREP.md" : "/api/export/sitrep";
  const res = await fetch(url);
  document.getElementById("sitrep-content").textContent = await res.text();
  sitrepModal.showModal();
});
document.getElementById("close-sitrep").addEventListener("click", () => sitrepModal.close());

["f-query", "f-district", "f-type", "f-status"].forEach((id) => {
  document.getElementById(id).addEventListener("input", () => loadEvents());
  document.getElementById(id).addEventListener("change", () => loadEvents());
});

document.getElementById("btn-clear-filters").addEventListener("click", () => {
  document.getElementById("f-query").value = "";
  document.getElementById("f-district").value = "";
  document.getElementById("f-type").value = "";
  document.getElementById("f-status").value = "";
  loadEvents();
});

(async () => {
  await detectMode();
  await refreshAll();
})();
