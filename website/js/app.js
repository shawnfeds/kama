import {
  DATA_CONFIG,
  escapeHtml,
  filterAndSortJobs,
  formatJobCopyText,
  getIndiaTodayIso,
  isValidEditionFeed,
  paginateJobs,
  resolveAssetUrl,
  resolveDataUrls,
  resolveTheme,
  sanitizeSavedJobsMap,
} from "./logic.js";

const STORAGE_KEY = "kama_saved_jobs_v1";
const CACHED_FEED_KEY = "kama_cached_latest_feed_v1";
const THEME_KEY = "kama_theme_v1";

const CHECKMARK_ICON = `<svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true" style="margin-right:5px;vertical-align:-2px;"><path d="M3 8.5L6.5 12L13 4.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const COPY_ICON = `<svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true" style="margin-right:5px;vertical-align:-2px;"><rect x="5" y="5" width="8" height="9" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M3 11V3.5A1.5 1.5 0 0 1 4.5 2H10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>`;

const state = {
  dataBase: DATA_CONFIG.rawBaseUrl,
  feed: null,
  jobs: [],
  index: [],
  currentEdition: "latest",
  currentPage: 1,
  saved: loadSavedJobs(),
  isFetching: false,
  toastTimer: null,
};

const copyTimers = new WeakMap();

const els = {
  banner: document.getElementById("availabilityBanner"),
  indexWarning: document.getElementById("indexWarning"),
  themeSelect: document.getElementById("themeSelect"),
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
  lastUpdatedMeta: document.getElementById("lastUpdatedMeta"),
  heroStatCount: document.getElementById("heroStatCount"),
  apkDownloadBtn: document.getElementById("apkDownloadBtn"),
  releaseVersionLabel: document.getElementById("releaseVersionLabel"),
  editionMeta: document.getElementById("editionMeta"),
  jobGrid: document.getElementById("jobGrid"),
  pagination: document.getElementById("paginationControls"),
  savedNavLink: document.getElementById("savedNavLink"),
  savedCount: document.getElementById("savedCount"),
  savedModal: document.getElementById("savedModal"),
  closeSavedBtn: document.getElementById("closeSavedBtn"),
  savedGrid: document.getElementById("savedGrid"),
  backToAllBtn: document.getElementById("backToAllBtn"),
  modal: document.getElementById("jobModal"),
  modalTitle: document.getElementById("modalTitle"),
  modalCompany: document.getElementById("modalCompany"),
  modalBody: document.getElementById("modalBody"),
  modalActions: document.getElementById("modalActions"),
  closeModalBtn: document.getElementById("closeModalBtn"),
  toast: document.getElementById("toastNotification"),
};

function loadSavedJobs() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    return sanitizeSavedJobsMap(JSON.parse(raw));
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

function loadCachedLatestFeed() {
  try {
    const raw = localStorage.getItem(CACHED_FEED_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return isValidEditionFeed(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

function saveCachedLatestFeed(feed) {
  if (!isValidEditionFeed(feed)) return;
  try {
    localStorage.setItem(CACHED_FEED_KEY, JSON.stringify(feed));
  } catch {
    // Ignore storage quota errors
  }
}

function updateSavedCount() {
  els.savedCount.textContent = String(Object.keys(state.saved).length);
}

function showLoadingState() {
  if (!state.feed) {
    els.resultsSummary.textContent = "Loading latest job listings...";
    els.jobGrid.innerHTML = `
      <div class="skeleton-card" aria-hidden="true"></div>
      <div class="skeleton-card" aria-hidden="true"></div>
      <div class="skeleton-card" aria-hidden="true"></div>
    `;
    els.pagination?.classList.add("hidden");
  } else {
    els.resultsSummary.textContent = "Refreshing listings...";
  }
}

async function fetchJsonWithFallback(relativeFile, forceBust = false) {
  const hostname = typeof window !== "undefined" ? window.location.hostname : "";
  const bases = resolveDataUrls(hostname);
  const bustQuery = forceBust ? `?t=${Date.now()}` : "";

  for (const base of bases) {
    try {
      const resp = await fetch(`${base}/${relativeFile}${bustQuery}`, {
        cache: "no-store",
      });
      if (!resp.ok) continue;
      const data = await resp.json();
      if (relativeFile === "index.json") {
        if (data && Array.isArray(data.editions)) {
          return { data, base };
        }
        continue;
      }
      if (isValidEditionFeed(data)) {
        return { data, base };
      }
    } catch {
      // Try next base URL
    }
  }
  throw new Error(`Unable to load ${relativeFile}`);
}

async function loadLatestData(forceBust = false) {
  if (state.isFetching) return;
  state.isFetching = true;
  showLoadingState();
  els.banner.classList.remove("banner-error");

  try {
    const [latestRes, indexRes] = await Promise.all([
      fetchJsonWithFallback("latest.json", forceBust),
      fetchJsonWithFallback("index.json", forceBust)
        .then((res) => ({ ok: true, res }))
        .catch(() => ({ ok: false, res: null })),
    ]);

    state.dataBase = latestRes.base;
    state.currentEdition = "latest";
    state.currentPage = 1;

    if (indexRes.ok && indexRes.res) {
      state.index = indexRes.res.data.editions || [];
      populateEditionSelect(state.index);
      els.indexWarning?.classList.add("hidden");
    } else if (els.indexWarning) {
      els.indexWarning.textContent =
        "Historical edition index is temporarily unavailable. Showing latest edition.";
      els.indexWarning.classList.remove("hidden");
    }

    saveCachedLatestFeed(latestRes.data);
    applyFeed(latestRes.data, { isCached: false });
  } catch {
    if (state.feed) {
      showErrorBanner(
        "Could not refresh job listings. Showing currently loaded edition.",
        () => loadLatestData(true)
      );
      renderJobs();
      return;
    }
    const cached = loadCachedLatestFeed();
    if (cached) {
      applyFeed(cached, { isCached: true });
    } else {
      renderLoadError(
        "Unable to load the latest job listings right now. Please check your connection and try again.",
        () => loadLatestData(true)
      );
    }
  } finally {
    state.isFetching = false;
  }
}

function showErrorBanner(message, onRetry) {
  els.banner.className = "banner banner-error";
  els.banner.innerHTML = `
    <span>${escapeHtml(message)}</span>
    <button type="button" class="btn-secondary" id="bannerRetryBtn">Retry</button>
  `;
  els.banner.classList.remove("hidden");
  document.getElementById("bannerRetryBtn")?.addEventListener("click", onRetry);
}

function renderLoadError(message, onRetry) {
  els.resultsSummary.textContent = "Unable to load job listings.";
  if (els.lastUpdatedMeta) els.lastUpdatedMeta.textContent = "";
  els.banner.classList.add("hidden");
  els.pagination?.classList.add("hidden");
  els.jobGrid.innerHTML = `
    <div class="empty-state" role="alert">
      <p>${escapeHtml(message)}</p>
      <div class="error-state-actions">
        <button type="button" class="btn-primary" id="retryLoadBtn">Retry</button>
      </div>
    </div>
  `;
  document.getElementById("retryLoadBtn")?.addEventListener("click", onRetry);
}

function loadThemeMode() {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === "light" || saved === "dark" || saved === "system" ? saved : "system";
  } catch {
    return "system";
  }
}

function applyThemeMode(mode) {
  const prefersDark =
    typeof window !== "undefined" &&
    window.matchMedia &&
    window.matchMedia("(prefers-color-scheme: dark)").matches;
  const resolved = resolveTheme(mode, prefersDark);
  document.documentElement.dataset.theme = resolved;
  if (els.themeSelect) {
    els.themeSelect.value = mode;
  }
}

function initTheme() {
  const mode = loadThemeMode();
  applyThemeMode(mode);
  els.themeSelect?.addEventListener("change", () => {
    const next = els.themeSelect.value;
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch {
      // Ignore storage errors
    }
    applyThemeMode(next);
  });
  window.matchMedia?.("(prefers-color-scheme: dark)").addEventListener?.("change", () => {
    if (loadThemeMode() === "system") {
      applyThemeMode("system");
    }
  });
}

async function init() {
  initTheme();
  updateSavedCount();
  bindEvents();
  fetchLatestReleaseMeta();
  await loadLatestData(false);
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

function applyFeed(feed, { isCached = false } = {}) {
  state.feed = feed;
  state.jobs = Array.isArray(feed.jobs) ? feed.jobs : [];
  const pubDate = feed.edition?.publicationDate || "";
  const generatedAt = feed.generatedAt || feed.edition?.processedAt || "";
  const todayIst = getIndiaTodayIso();

  if (isCached) {
    showErrorBanner(
      `Could not fetch fresh data. Showing cached listings from ${pubDate || "previous session"} (not live).`,
      () => loadLatestData(true)
    );
  } else if (pubDate && pubDate !== todayIst) {
    els.banner.className = "banner";
    els.banner.textContent = `Today's O Heraldo edition (${todayIst}) is not yet available. Showing latest available edition: ${pubDate}.`;
    els.banner.classList.remove("hidden");
  } else {
    els.banner.classList.add("hidden");
  }

  els.editionMeta.textContent = pubDate ? `Edition: ${pubDate} • O Heraldo` : "";
  if (els.lastUpdatedMeta) {
    els.lastUpdatedMeta.textContent = generatedAt
      ? `Feed generated: ${generatedAt.replace("T", " ").replace("Z", " UTC")}`
      : "";
  }
  if (els.heroStatCount) {
    els.heroStatCount.textContent = `${state.jobs.length} Jobs (${pubDate || "Latest"})`;
  }
  populateFilterOptions(state.jobs);
  renderJobs();
}

async function fetchLatestReleaseMeta() {
  try {
    const resp = await fetch(
      `https://api.github.com/repos/${DATA_CONFIG.owner}/${DATA_CONFIG.repo}/releases/latest`,
      { headers: { Accept: "application/vnd.github+json" } }
    );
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

  const paged = paginateJobs(filtered, state.currentPage, DATA_CONFIG.pageSize);
  state.currentPage = paged.currentPage;

  if (paged.totalItems === 0) {
    els.resultsSummary.textContent = "0 jobs shown";
  } else {
    const startIdx = (paged.currentPage - 1) * DATA_CONFIG.pageSize + 1;
    const endIdx = startIdx + paged.items.length - 1;
    els.resultsSummary.textContent = `Showing ${startIdx}–${endIdx} of ${paged.totalItems} job${paged.totalItems === 1 ? "" : "s"}`;
  }

  renderGrid(els.jobGrid, paged.items);
  renderPagination(paged);
}

function renderPagination(paged) {
  if (!els.pagination) return;
  if (paged.totalItems <= DATA_CONFIG.pageSize) {
    els.pagination.classList.add("hidden");
    els.pagination.innerHTML = "";
    return;
  }

  els.pagination.classList.remove("hidden");
  const buttons = [];
  buttons.push(
    `<button type="button" class="page-btn" data-page="${paged.currentPage - 1}" ${paged.hasPrev ? "" : "disabled"} aria-label="Previous page">Previous</button>`
  );

  for (let p = 1; p <= paged.totalPages; p++) {
    buttons.push(
      `<button type="button" class="page-btn ${p === paged.currentPage ? "active" : ""}" data-page="${p}" aria-label="Page ${p}" ${p === paged.currentPage ? 'aria-current="page"' : ""}>${p}</button>`
    );
  }

  buttons.push(
    `<button type="button" class="page-btn" data-page="${paged.currentPage + 1}" ${paged.hasNext ? "" : "disabled"} aria-label="Next page">Next</button>`
  );
  buttons.push(
    `<span class="page-status">Page ${paged.currentPage} of ${paged.totalPages}</span>`
  );

  els.pagination.innerHTML = buttons.join("");
  els.pagination.querySelectorAll(".page-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = Number(btn.dataset.page);
      if (target >= 1 && target <= paged.totalPages && target !== state.currentPage) {
        state.currentPage = target;
        renderJobs();
        document.getElementById("listings")?.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
  });
}

function renderGrid(container, jobs) {
  if (!jobs.length) {
    container.innerHTML = `<div class="empty-state">No matching job advertisements found.</div>`;
    return;
  }
  container.innerHTML = jobs.map((job) => renderJobCardHtml(job)).join("");
  container.querySelectorAll(".job-card").forEach((card) => {
    const openCard = () => {
      const job = jobs.find((j) => j.id === card.dataset.jobId);
      if (job) openJobModal(job);
    };

    card.addEventListener("click", (e) => {
      if (e.target.closest(".save-btn") || e.target.closest(".card-copy-btn")) return;
      openCard();
    });

    card.addEventListener("keydown", (e) => {
      if (e.target.closest(".save-btn") || e.target.closest(".card-copy-btn")) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openCard();
      }
    });

    const saveBtn = card.querySelector(".save-btn");
    if (saveBtn) {
      saveBtn.addEventListener("click", () => {
        const job = jobs.find((j) => j.id === card.dataset.jobId);
        if (job) {
          toggleSave(job);
          syncSavedAndJobsViews();
        }
      });
    }

    const copyBtn = card.querySelector(".card-copy-btn");
    if (copyBtn) {
      copyBtn.addEventListener("click", () => {
        const job = jobs.find((j) => j.id === card.dataset.jobId);
        if (job) {
          handleCopyClick(copyBtn, formatJobCopyText(job));
        }
      });
    }
  });
}

function syncSavedAndJobsViews() {
  renderJobs();
  if (els.savedModal?.open) {
    renderSaved();
  }
}

function renderJobCardHtml(job) {
  const isSaved = Boolean(state.saved[job.id]);
  const badges = [];
  if (job.isWalkIn) badges.push(`<span class="badge">Walk-in</span>`);
  if (job.isFresherFriendly) badges.push(`<span class="badge">Fresher friendly</span>`);
  if (job.employmentType) badges.push(`<span class="badge">${escapeHtml(job.employmentType)}</span>`);

  return `
    <article class="job-card" data-job-id="${escapeHtml(job.id)}" tabindex="0" role="button" aria-label="View details for ${escapeHtml(job.title)}">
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
      <div class="job-card-footer">
        <span class="job-meta">${escapeHtml(job.newspaperSource)} · Pg ${escapeHtml(job.pageNumber)}</span>
        <button type="button" class="btn-secondary btn-inline-copy card-copy-btn" aria-label="Copy job details">${COPY_ICON}Copy</button>
      </div>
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

async function copyTextToClipboard(text) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const ok = document.execCommand && document.execCommand("copy");
  document.body.removeChild(textarea);
  if (!ok) {
    throw new Error("Clipboard copy unavailable");
  }
}

function showToast(message, isError = false) {
  if (!els.toast) return;
  if (state.toastTimer) clearTimeout(state.toastTimer);
  els.toast.textContent = message;
  els.toast.className = isError ? "toast toast-error" : "toast";
  state.toastTimer = setTimeout(() => {
    els.toast.classList.add("hidden");
  }, 2400);
}

async function handleCopyClick(button, text) {
  if (!button.dataset.originalHtml) {
    button.dataset.originalHtml = button.innerHTML;
  }
  try {
    await copyTextToClipboard(text);
    button.innerHTML = `${CHECKMARK_ICON}✓ Copied!`;
    button.classList.add("btn-copy-success");
    showToast("Copied to clipboard");

    const prevTimer = copyTimers.get(button);
    if (prevTimer) clearTimeout(prevTimer);
    const timer = setTimeout(() => {
      button.innerHTML = button.dataset.originalHtml;
      button.classList.remove("btn-copy-success");
      copyTimers.delete(button);
    }, 2000);
    copyTimers.set(button, timer);
  } catch {
    showToast("Unable to copy. Please try again.", true);
  }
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

  const cropUrl = resolveAssetUrl(job.adCropRef, state.dataBase);
  const cropHtml = cropUrl
    ? `<div class="ad-crop-preview"><img src="${escapeHtml(cropUrl)}" alt="Original newspaper advertisement crop" loading="lazy" style="max-width:100%;border-radius:8px;border:1px solid var(--border);margin-top:8px;" onerror="this.parentElement.style.display='none'" /></div>`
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
  actions.push(`<button type="button" class="btn-secondary" id="modalCopyBtn">${COPY_ICON}Copy</button>`);

  els.modalActions.innerHTML = actions.join("");
  document.getElementById("modalSaveBtn")?.addEventListener("click", () => {
    toggleSave(job);
    openJobModal(job);
    syncSavedAndJobsViews();
  });
  const modalCopyBtn = document.getElementById("modalCopyBtn");
  modalCopyBtn?.addEventListener("click", () => {
    handleCopyClick(modalCopyBtn, formatJobCopyText(job));
  });

  if (!els.modal.open) {
    els.modal.showModal();
  }
}

function renderSaved() {
  const savedList = Object.values(state.saved);
  if (!savedList.length) {
    els.savedGrid.innerHTML = `<div class="empty-state">No saved jobs yet. Click the ★ icon on any job listing to save it here.</div>`;
    return;
  }
  const activeIds = new Set((state.feed?.jobs || []).map((j) => j.id));
  renderGrid(els.savedGrid, savedList);
  els.savedGrid.querySelectorAll(".job-card").forEach((card) => {
    const jid = card.dataset.jobId;
    if (jid && state.feed && !activeIds.has(jid)) {
      const pub = state.saved[jid]?.publicationDate;
      const badgeRow = card.querySelector(".card-badges");
      if (badgeRow) {
        const tag = document.createElement("span");
        tag.className = "badge badge-muted";
        tag.textContent = pub ? `From ${pub} edition` : "From earlier edition";
        badgeRow.appendChild(tag);
      }
    }
  });
}

function openSaved() {
  renderSaved();
  if (els.savedModal && !els.savedModal.open) {
    els.savedModal.showModal();
  }
}

function closeSaved() {
  if (els.savedModal?.open) {
    els.savedModal.close();
  }
}

async function loadSelectedEdition(val) {
  if (state.isFetching) return;
  const file = val === "latest" ? "latest.json" : `editions/${val}.json`;
  state.isFetching = true;
  showLoadingState();
  try {
    const res = await fetchJsonWithFallback(file, val === "latest");
    state.dataBase = res.base;
    state.currentEdition = val;
    state.currentPage = 1;
    applyFeed(res.data, { isCached: false });
  } catch {
    els.editionSelect.value = state.currentEdition;
    if (state.feed) {
      showErrorBanner(
        `Unable to load edition ${val}. Showing previous edition.`,
        () => loadSelectedEdition(val)
      );
      renderJobs();
    } else {
      renderLoadError(`Unable to load edition ${val}. Please try again.`, () =>
        loadSelectedEdition(val)
      );
    }
  } finally {
    state.isFetching = false;
  }
}

function bindEvents() {
  [els.searchInput, els.locationFilter, els.categoryFilter, els.fresherFilter, els.salaryFilter, els.walkInFilter, els.sortSelect]
    .forEach((el) =>
      el.addEventListener("input", () => {
        state.currentPage = 1;
        renderJobs();
      })
    );

  els.editionSelect.addEventListener("change", () => {
    loadSelectedEdition(els.editionSelect.value);
  });

  els.resetBtn.addEventListener("click", () => {
    els.searchInput.value = "";
    els.locationFilter.value = "";
    els.categoryFilter.value = "";
    els.fresherFilter.checked = false;
    els.salaryFilter.checked = false;
    els.walkInFilter.checked = false;
    els.sortSelect.value = "latest";
    state.currentPage = 1;
    renderJobs();
  });

  els.savedNavLink.addEventListener("click", (e) => {
    e.preventDefault();
    openSaved();
  });

  els.closeSavedBtn?.addEventListener("click", closeSaved);
  els.backToAllBtn.addEventListener("click", closeSaved);
  els.savedModal?.addEventListener("click", (e) => {
    if (e.target === els.savedModal) closeSaved();
  });

  document.querySelectorAll('.header-nav a[href="#listings"], .header-nav a[href="#top"]').forEach((link) => {
    link.addEventListener("click", closeSaved);
  });

  els.closeModalBtn.addEventListener("click", () => els.modal.close());
  els.modal.addEventListener("click", (e) => {
    if (e.target === els.modal) els.modal.close();
  });
}

init();
