import { escapeHtml, filterAndSortJobs, resolveDataUrls } from "./logic.js";

const STORAGE_KEY = "kama_saved_jobs_v1";

const state = {
  dataBase: "./data",
  feed: null,
  jobs: [],
  index: [],
  saved: loadSavedJobs(),
};

const els = {
  banner: document.getElementById("availabilityBanner"),
  searchInput: document.getElementById("searchInput"),
  editionSelect: document.getElementById("editionSelect"),
  sortSelect: document.getElementById("sortSelect"),
  locationFilter: document.getElementById("locationFilter"),
  categoryFilter: document.getElementById("categoryFilter"),
  fresherFilter: document.getElementById("fresherFilter"),
  salaryFilter: document.getElementById("salaryFilter"),
  walkInFilter: document.getElementById("walkInFilter"),
  resetBtn: document.getElementById("resetFiltersBtn"),
  resultsSummary: document.getElementById("resultsSummary"),
  heroStatCount: document.getElementById("heroStatCount"),
  apkDownloadBtn: document.getElementById("apkDownloadBtn"),
  releaseVersionLabel: document.getElementById("releaseVersionLabel"),
  editionMeta: document.getElementById("editionMeta"),
  jobGrid: document.getElementById("jobGrid"),
  savedNavLink: document.getElementById("savedNavLink"),
  savedCount: document.getElementById("savedCount"),
  savedSection: document.getElementById("saved"),
  savedGrid: document.getElementById("savedGrid"),
  backToAllBtn: document.getElementById("backToAllBtn"),
  modal: document.getElementById("jobModal"),
  modalTitle: document.getElementById("modalTitle"),
  modalCompany: document.getElementById("modalCompany"),
  modalBody: document.getElementById("modalBody"),
  modalActions: document.getElementById("modalActions"),
  closeModalBtn: document.getElementById("closeModalBtn"),
};

function loadSavedJobs() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

function persistSavedJobs() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.saved));
  } catch {
    // Ignore storage quota errors
  }
  updateSavedCount();
}

function updateSavedCount() {
  els.savedCount.textContent = String(Object.keys(state.saved).length);
}

async function fetchJsonWithFallback(relativeFile) {
  for (const base of resolveDataUrls()) {
    try {
      const resp = await fetch(`${base}/${relativeFile}`, { cache: "no-cache" });
      if (resp.ok) {
        state.dataBase = base;
        return await resp.json();
      }
    } catch {
      // Try next base path
    }
  }
  throw new Error(`Unable to load ${relativeFile}`);
}

async function init() {
  updateSavedCount();
  bindEvents();
  fetchLatestReleaseMeta();
  try {
    const [latestFeed, indexData] = await Promise.all([
      fetchJsonWithFallback("latest.json"),
      fetchJsonWithFallback("index.json").catch(() => ({ editions: [] })),
    ]);
    state.index = indexData.editions || [];
    populateEditionSelect(state.index);
    applyFeed(latestFeed);
  } catch {
    els.resultsSummary.textContent = "Unable to load job listings right now.";
    els.jobGrid.innerHTML = `<div class="empty-state">No published edition data found yet. Check back after the daily pipeline runs.</div>`;
  }
}

function populateEditionSelect(editions) {
  els.editionSelect.innerHTML = `<option value="latest">Latest edition</option>`;
  editions.forEach((ed) => {
    const opt = document.createElement("option");
    opt.value = ed.publicationDate;
    opt.textContent = `${ed.publicationDate} (${ed.jobCount} jobs)`;
    els.editionSelect.appendChild(opt);
  });
}

function applyFeed(feed) {
  state.feed = feed;
  state.jobs = Array.isArray(feed.jobs) ? feed.jobs : [];
  const pubDate = feed.edition?.publicationDate || "";
  const todayIso = new Date().toISOString().slice(0, 10);

  if (pubDate && pubDate !== todayIso) {
    els.banner.textContent = `Today's O Heraldo edition (${todayIso}) is not yet available. Showing latest available edition: ${pubDate}.`;
    els.banner.classList.remove("hidden");
  } else {
    els.banner.classList.add("hidden");
  }

  els.editionMeta.textContent = pubDate ? `Edition: ${pubDate} • O Heraldo` : "";
  if (els.heroStatCount) {
    els.heroStatCount.textContent = `${state.jobs.length} Jobs (${pubDate || "Latest"})`;
  }
  populateFilterOptions(state.jobs);
  renderJobs();
}

async function fetchLatestReleaseMeta() {
  try {
    const resp = await fetch("https://api.github.com/repos/shawnfeds/kama/releases/latest", {
      headers: { Accept: "application/vnd.github+json" },
    });
    if (!resp.ok) return;
    const rel = await resp.json();
    if (rel.tag_name && els.releaseVersionLabel) {
      els.releaseVersionLabel.textContent = `Latest release: ${rel.tag_name}`;
    }
    const apk = (rel.assets || []).find((a) => (a.name || "").endsWith(".apk"));
    if (apk && apk.browser_download_url && els.apkDownloadBtn) {
      els.apkDownloadBtn.href = apk.browser_download_url;
      els.apkDownloadBtn.textContent = `Download ${apk.name}`;
    }
  } catch {
    // Keep default GitHub Releases fallback link
  }
}

function populateFilterOptions(jobs) {
  const locations = [...new Set(jobs.map((j) => j.location).filter(Boolean))].sort();
  const categories = [...new Set(jobs.map((j) => j.category).filter(Boolean))].sort();

  const prevLoc = els.locationFilter.value;
  els.locationFilter.innerHTML = `<option value="">All Goa locations</option>`;
  locations.forEach((loc) => {
    const opt = document.createElement("option");
    opt.value = loc;
    opt.textContent = loc;
    els.locationFilter.appendChild(opt);
  });
  els.locationFilter.value = prevLoc;

  const prevCat = els.categoryFilter.value;
  els.categoryFilter.innerHTML = `<option value="">All categories</option>`;
  categories.forEach((cat) => {
    const opt = document.createElement("option");
    opt.value = cat;
    opt.textContent = cat;
    els.categoryFilter.appendChild(opt);
  });
  els.categoryFilter.value = prevCat;
}

function renderJobs() {
  const filtered = filterAndSortJobs(state.jobs, {
    query: els.searchInput.value,
    location: els.locationFilter.value,
    category: els.categoryFilter.value,
    fresherOnly: els.fresherFilter.checked,
    salaryOnly: els.salaryFilter.checked,
    walkInOnly: els.walkInFilter.checked,
    sortBy: els.sortSelect.value,
  });

  els.resultsSummary.textContent = `${filtered.length} job${filtered.length === 1 ? "" : "s"} shown`;
  renderGrid(els.jobGrid, filtered);
}

function renderGrid(container, jobs) {
  if (!jobs.length) {
    container.innerHTML = `<div class="empty-state">No matching job advertisements found.</div>`;
    return;
  }
  container.innerHTML = jobs.map((job) => renderJobCardHtml(job)).join("");
  container.querySelectorAll(".job-card").forEach((card) => {
    card.addEventListener("click", (e) => {
      if (e.target.closest(".save-btn")) return;
      const job = jobs.find((j) => j.id === card.dataset.jobId);
      if (job) openJobModal(job);
    });
    const saveBtn = card.querySelector(".save-btn");
    if (saveBtn) {
      saveBtn.addEventListener("click", () => {
        const job = jobs.find((j) => j.id === card.dataset.jobId);
        if (job) {
          toggleSave(job);
          renderJobs();
          if (!els.savedSection.classList.contains("hidden")) {
            renderSaved();
          }
        }
      });
    }
  });
}

function renderJobCardHtml(job) {
  const isSaved = Boolean(state.saved[job.id]);
  const badges = [];
  if (job.isWalkIn) badges.push(`<span class="badge">Walk-in</span>`);
  if (job.isFresherFriendly) badges.push(`<span class="badge">Fresher friendly</span>`);
  if (job.employmentType) badges.push(`<span class="badge">${escapeHtml(job.employmentType)}</span>`);

  return `
    <article class="job-card" data-job-id="${escapeHtml(job.id)}" tabindex="0">
      <div class="job-card-top">
        <div>
          <h3 class="job-title">${escapeHtml(job.title)}</h3>
          ${job.company ? `<p class="job-company">${escapeHtml(job.company)}</p>` : ""}
        </div>
        <button type="button" class="icon-btn save-btn" aria-label="${isSaved ? "Remove saved job" : "Save job"}">
          ${isSaved ? "★" : "☆"}
        </button>
      </div>
      <div class="job-meta">
        ${escapeHtml(job.location || "Goa")} · ${escapeHtml(job.category)} · ${escapeHtml(job.publicationDate)}
      </div>
      ${job.salary ? `<div class="job-salary">${escapeHtml(job.salary)}</div>` : ""}
      ${badges.length ? `<div class="badges">${badges.join("")}</div>` : ""}
    </article>
  `;
}

function toggleSave(job) {
  if (state.saved[job.id]) {
    delete state.saved[job.id];
  } else {
    state.saved[job.id] = job;
  }
  persistSavedJobs();
}

function openJobModal(job) {
  els.modalTitle.textContent = job.title;
  els.modalCompany.textContent = job.company || "";

  const rows = [
    ["Location", job.location || "Goa"],
    ["Category", job.category],
    ["Source Reference", `${job.newspaperSource} • ${job.publicationDate} • Page ${job.pageNumber}`],
    job.salary ? ["Salary", job.salary] : null,
    job.experience ? ["Experience", job.experience] : null,
    job.qualification ? ["Qualification", job.qualification] : null,
    job.walkInDetails ? ["Walk-in", job.walkInDetails] : null,
    job.applicationDeadline ? ["Deadline", job.applicationDeadline] : null,
    job.occurrenceCount > 1
      ? ["History", `Seen ${job.occurrenceCount} times (${job.firstSeenDate} to ${job.lastSeenDate})`]
      : null,
  ].filter(Boolean);

  const cropHtml = job.adCropRef
    ? `<div class="ad-crop-preview"><img src="${escapeHtml(`${state.dataBase}/${job.adCropRef}`)}" alt="Original newspaper advertisement crop" loading="lazy" style="max-width:100%;border-radius:8px;border:1px solid var(--border);margin-top:8px;" /></div>`
    : "";

  els.modalBody.innerHTML =
    rows.map(([k, v]) => `<div><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</div>`).join("") +
    `<p>${escapeHtml(job.description)}</p>` +
    cropHtml;

  const actions = [];
  if (job.contactPhone?.length) {
    actions.push(`<a class="btn-primary" href="tel:${escapeHtml(job.contactPhone[0])}">CALL</a>`);
  }
  if (job.contactEmail?.length) {
    actions.push(`<a class="btn-primary" href="mailto:${escapeHtml(job.contactEmail[0])}">EMAIL</a>`);
  }
  const isSaved = Boolean(state.saved[job.id]);
  actions.push(`<button type="button" class="btn-secondary" id="modalSaveBtn">${isSaved ? "SAVED" : "SAVE"}</button>`);
  if (job.sourceUrl && job.sourceUrl.startsWith("https://")) {
    actions.push(`<a class="btn-secondary" href="${escapeHtml(job.sourceUrl)}" target="_blank" rel="noopener noreferrer">VIEW AD</a>`);
  }
  actions.push(`<button type="button" class="btn-secondary" id="modalCopyBtn">COPY</button>`);

  els.modalActions.innerHTML = actions.join("");
  document.getElementById("modalSaveBtn")?.addEventListener("click", () => {
    toggleSave(job);
    openJobModal(job);
    renderJobs();
  });
  document.getElementById("modalCopyBtn")?.addEventListener("click", async () => {
    const summary = `${job.title} - ${job.company || "Goa"} | ${job.contactPhone?.[0] || job.contactEmail?.[0] || job.sourceUrl}`;
    await navigator.clipboard?.writeText(summary);
  });

  els.modal.showModal();
}

function renderSaved() {
  const savedList = Object.values(state.saved);
  renderGrid(els.savedGrid, savedList);
}

function bindEvents() {
  [els.searchInput, els.locationFilter, els.categoryFilter, els.fresherFilter, els.salaryFilter, els.walkInFilter, els.sortSelect]
    .forEach((el) => el.addEventListener("input", renderJobs));

  els.editionSelect.addEventListener("change", async () => {
    const val = els.editionSelect.value;
    const file = val === "latest" ? "latest.json" : `editions/${val}.json`;
    try {
      const feed = await fetchJsonWithFallback(file);
      applyFeed(feed);
    } catch {
      els.resultsSummary.textContent = `Unable to load edition ${val}.`;
    }
  });

  els.resetBtn.addEventListener("click", () => {
    els.searchInput.value = "";
    els.locationFilter.value = "";
    els.categoryFilter.value = "";
    els.fresherFilter.checked = false;
    els.salaryFilter.checked = false;
    els.walkInFilter.checked = false;
    els.sortSelect.value = "latest";
    renderJobs();
  });

  els.savedNavLink.addEventListener("click", (e) => {
    e.preventDefault();
    els.jobGrid.classList.add("hidden");
    els.savedSection.classList.remove("hidden");
    renderSaved();
  });

  els.backToAllBtn.addEventListener("click", () => {
    els.savedSection.classList.add("hidden");
    els.jobGrid.classList.remove("hidden");
  });

  els.closeModalBtn.addEventListener("click", () => els.modal.close());
  els.modal.addEventListener("click", (e) => {
    if (e.target === els.modal) els.modal.close();
  });
}

init();
