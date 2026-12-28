import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

function createClassList(el) {
  const set = new Set();
  return {
    add: (...cls) => cls.forEach((c) => set.add(c)),
    remove: (...cls) => cls.forEach((c) => set.delete(c)),
    toggle: (c, force) => (force === undefined ? (set.has(c) ? set.delete(c) : set.add(c)) : force ? set.add(c) : set.delete(c)),
    contains: (c) => set.has(c),
    toArray: () => [...set],
  };
}

function makeElement(id, tagName = "div") {
  const listeners = new Map();
  const el = {
    id,
    tagName: tagName.toUpperCase(),
    dataset: {},
    value: "",
    checked: false,
    textContent: "",
    open: false,
    className: "",
    classList: null,
    children: [],
    _innerHTML: "",
    style: {},
    addEventListener: (type, fn) => {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    dispatchEvent: (event) => {
      const ev = { target: el, preventDefault: () => {}, key: "", ...event };
      for (const fn of listeners.get(ev.type) || []) fn(ev);
    },
    click: () => el.dispatchEvent({ type: "click" }),
    showModal: () => { el.open = true; },
    close: () => { el.open = false; },
    appendChild: (child) => { el.children.push(child); return child; },
    scrollIntoView: () => {},
    closest: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
    set innerHTML(html) {
      el._innerHTML = String(html);
      el._cards = [];
      const cardMatches = [...el._innerHTML.matchAll(/data-job-id="([^"]+)"/g)];
      for (const m of cardMatches) {
        const card = makeElement("", "article");
        card.dataset.jobId = m[1];
        const saveBtn = makeElement("", "button");
        const copyBtn = makeElement("", "button");
        const badgeRow = makeElement("", "div");
        card.querySelector = (sel) => {
          if (sel === ".save-btn") return saveBtn;
          if (sel === ".card-copy-btn") return copyBtn;
          if (sel === ".card-badges") return badgeRow;
          return null;
        };
        card._saveBtn = saveBtn;
        card._badgeRow = badgeRow;
        el._cards.push(card);
      }
      const pageMatches = [...el._innerHTML.matchAll(/data-page="(\d+)"/g)];
      el._pageBtns = pageMatches.map((m) => {
        const btn = makeElement("", "button");
        btn.dataset.page = m[1];
        return btn;
      });
    },
    get innerHTML() {
      return el._innerHTML;
    },
  };
  el.classList = createClassList(el);
  if (id === "savedGrid" || id === "jobGrid") {
    el.querySelectorAll = (sel) => (sel === ".job-card" ? el._cards || [] : []);
  } else if (id === "paginationControls") {
    el.querySelectorAll = (sel) => (sel === ".page-btn" ? el._pageBtns || [] : []);
  }
  return el;
}

function buildAppHarness(initialStorage = {}) {
  const store = new Map(Object.entries(initialStorage));
  const elements = new Map();
  const ids = [
    "searchInput", "editionSelect", "locationFilter", "categoryFilter",
    "fresherFilter", "salaryFilter", "walkInFilter", "sortSelect",
    "themeSelect", "resetFiltersBtn", "editionMeta", "resultsSummary",
    "lastUpdatedMeta", "indexWarning", "availabilityBanner", "heroStatCount",
    "apkDownloadBtn", "releaseVersionLabel", "jobGrid", "paginationControls",
    "savedNavLink", "savedCount", "savedModal", "closeSavedBtn", "savedGrid",
    "backToAllBtn", "jobModal", "modalTitle", "modalCompany", "modalBody",
    "modalActions", "closeModalBtn", "toastNotification",
  ];
  for (const id of ids) elements.set(id, makeElement(id));
  elements.get("sortSelect").value = "latest";
  elements.get("editionSelect").value = "latest";
  elements.get("themeSelect").value = "system";

  const navLinks = [makeElement("navListings", "a"), makeElement("navTop", "a")];
  const modalSaveBtn = makeElement("modalSaveBtn", "button");
  const modalCopyBtn = makeElement("modalCopyBtn", "button");
  elements.set("modalSaveBtn", modalSaveBtn);
  elements.set("modalCopyBtn", modalCopyBtn);

  const sampleJobs = Array.from({ length: 12 }, (_, i) => ({
    id: `job-${i + 1}`,
    title: `Role ${i + 1}`,
    company: `Company ${i + 1}`,
    location: i % 2 === 0 ? "Panjim, Goa" : "Margao, Goa",
    category: "General",
    salaryAvailable: i % 2 === 0,
    isFresherFriendly: i === 0,
    isWalkIn: false,
    publicationDate: "2026-12-27",
    description: `Description ${i + 1}`,
    contactPhone: ["+919822123456"],
    contactEmail: [],
    pageNumber: 1,
    sourceUrl: "https://epaper.heraldgoa.in",
  }));

  const latestFeed = {
    schemaVersion: "1.0.0",
    generatedAt: "2026-12-27T06:00:00Z",
    edition: { publicationDate: "2026-12-27", editionLabel: "27-12-2026", pagesProcessed: 1, jobPages: [1] },
    source: { newspaper: "O Heraldo", region: "Goa", baseUrl: "https://epaper.heraldgoa.in" },
    jobs: sampleJobs,
  };

  let fetchCalls = 0;
  const document = {
    documentElement: { dataset: {} },
    getElementById: (id) => elements.get(id) || null,
    createElement: (tag) => makeElement("", tag),
    querySelectorAll: (sel) => (sel.includes(".header-nav") ? navLinks : []),
  };

  const windowObj = {
    location: { hostname: "localhost" },
    matchMedia: () => ({ matches: false, addEventListener: () => {} }),
  };

  const localStorageObj = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
  };

  const fetchFn = async (url) => {
    fetchCalls++;
    if (String(url).includes("latest.json")) {
      return { ok: true, json: async () => latestFeed };
    }
    if (String(url).includes("index.json")) {
      return { ok: true, json: async () => ({ editions: [{ publicationDate: "2026-12-27", jobCount: 12 }] }) };
    }
    return { ok: false, json: async () => ({}) };
  };

  const logicSrc = fs.readFileSync(path.resolve("website/js/logic.js"), "utf8");
  const appSrc = fs.readFileSync(path.resolve("website/js/app.js"), "utf8");

  // Strip ES module import/export to evaluate cleanly in vm
  const combined =
    logicSrc.replace(/^export\s+/gm, "") +
    "\n" +
    appSrc.replace(/import\s*\{[\s\S]*?\}\s*from\s*"\.\/logic\.js";/, "");

  const context = {
    console,
    setTimeout,
    clearTimeout,
    Intl,
    Date,
    Math,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Set,
    Map,
    JSON,
    URL,
    document,
    window: windowObj,
    localStorage: localStorageObj,
    navigator: {},
    fetch: fetchFn,
  };
  vm.runInNewContext(combined, context);

  return {
    elements,
    navLinks,
    store,
    getFetchCalls: () => fetchCalls,
    resetFetchCalls: () => { fetchCalls = 0; },
    flush: () => new Promise((r) => setTimeout(r, 20)),
  };
}

test("Saved Jobs modal opens non-destructively, preserves filters/pagination/edition, and closes cleanly", async () => {
  const h = buildAppHarness({
    kama_saved_jobs_v1: JSON.stringify({
      "stale-old-1": { id: "stale-old-1", title: "Old Role", publicationDate: "2026-12-20", description: "Old" },
    }),
  });
  await h.flush();

  const { elements, navLinks, store } = h;
  assert.equal(elements.get("savedCount").textContent, "1");
  assert.equal(elements.get("jobGrid")._cards.length, 10); // Page 1 of 12

  // Apply search & save a job from page 1
  elements.get("searchInput").value = "Role";
  elements.get("searchInput").dispatchEvent({ type: "input" });
  elements.get("jobGrid")._cards[0]._saveBtn.click();
  assert.equal(elements.get("savedCount").textContent, "2");

  // Open Saved
  h.resetFetchCalls();
  elements.get("savedNavLink").click();
  assert.equal(elements.get("savedModal").open, true);
  // Underlying jobGrid and pagination remain intact (not hidden)
  assert.equal(elements.get("jobGrid").classList.contains("hidden"), false);
  assert.equal(elements.get("jobGrid")._cards.length, 10);

  // Stale saved job gets earlier-edition badge
  const staleCard = elements.get("savedGrid")._cards.find((c) => c.dataset.jobId === "stale-old-1");
  assert.ok(staleCard);
  assert.equal(staleCard._badgeRow.children[0].textContent, "From 2026-12-20 edition");

  // Open saved job details -> close details -> Saved remains open
  staleCard.dispatchEvent({ type: "click", target: staleCard });
  assert.equal(elements.get("jobModal").open, true);
  elements.get("closeModalBtn").click();
  assert.equal(elements.get("jobModal").open, false);
  assert.equal(elements.get("savedModal").open, true);

  // Unsave one job -> other saved job remains
  staleCard._saveBtn.click();
  assert.equal(elements.get("savedCount").textContent, "1");

  // Close Saved via Back to all jobs -> no network calls, search & jobs intact, no blocking modal
  elements.get("backToAllBtn").click();
  assert.equal(elements.get("savedModal").open, false);
  assert.equal(h.getFetchCalls(), 0);
  assert.equal(elements.get("searchInput").value, "Role");
  assert.equal(elements.get("jobGrid")._cards.length, 10);

  // Reopen via Saved and close via Browse Jobs header link & backdrop
  elements.get("savedNavLink").click();
  assert.equal(elements.get("savedModal").open, true);
  navLinks[0].click();
  assert.equal(elements.get("savedModal").open, false);

  // Theme switch works cleanly
  elements.get("themeSelect").value = "dark";
  elements.get("themeSelect").dispatchEvent({ type: "change" });
  assert.equal(store.get("kama_theme_v1"), "dark");

  // Refresh simulation preserves saved job
  const h2 = buildAppHarness({ kama_saved_jobs_v1: store.get("kama_saved_jobs_v1") });
  await h2.flush();
  assert.equal(h2.elements.get("savedCount").textContent, "1");
});

test("Empty saved list renders clean empty state and closes without affecting job listings", async () => {
  const h = buildAppHarness();
  await h.flush();
  h.elements.get("savedNavLink").click();
  assert.equal(h.elements.get("savedModal").open, true);
  assert.match(h.elements.get("savedGrid").innerHTML, /No saved jobs yet/);
  h.elements.get("closeSavedBtn").click();
  assert.equal(h.elements.get("savedModal").open, false);
  assert.equal(h.elements.get("jobGrid")._cards.length, 10);
});
