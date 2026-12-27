/**
 * Pure helper functions and centralized data source configuration for kāma website.
 */

export const DATA_CONFIG = {
  owner: "shawnfeds",
  repo: "kama",
  branch: "main",
  rawBaseUrl: "https://raw.githubusercontent.com/shawnfeds/kama/main/data",
  localBaseUrls: ["../data", "./data"],
  pageSize: 10,
};

export function resolveDataUrls(hostname = "") {
  const isLocal =
    !hostname ||
    hostname === "localhost" ||
    hostname === "127.0.0.1" ||
    hostname === "::1";
  if (isLocal) {
    return [...DATA_CONFIG.localBaseUrls, DATA_CONFIG.rawBaseUrl];
  }
  return [DATA_CONFIG.rawBaseUrl, "./data"];
}

export function resolveAssetUrl(ref, dataBase = DATA_CONFIG.rawBaseUrl) {
  if (!ref || typeof ref !== "string") return "";
  const trimmed = ref.trim();
  if (!trimmed) return "";
  if (/^(https?:\/\/|data:|blob:)/i.test(trimmed)) {
    return trimmed;
  }
  const base = (dataBase || DATA_CONFIG.rawBaseUrl).replace(/\/+$/, "");
  const cleanRef = trimmed.replace(/^\/+/, "");
  return `${base}/${cleanRef}`;
}

export function isValidEditionFeed(feed) {
  return Boolean(
    feed &&
      typeof feed === "object" &&
      typeof feed.schemaVersion === "string" &&
      feed.edition &&
      typeof feed.edition.publicationDate === "string" &&
      Array.isArray(feed.jobs)
  );
}

export function resolveTheme(mode = "system", systemPrefersDark = false) {
  if (mode === "dark") return "dark";
  if (mode === "light") return "light";
  return systemPrefersDark ? "dark" : "light";
}

export function getIndiaTodayIso(date = new Date()) {
  try {
    return new Intl.DateTimeFormat("en-CA", {
      timeZone: "Asia/Kolkata",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(date);
  } catch {
    const istOffsetMs = 5.5 * 60 * 60 * 1000;
    return new Date(date.getTime() + istOffsetMs).toISOString().slice(0, 10);
  }
}

export function sanitizeSavedJobsMap(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return {};
  }
  const clean = {};
  for (const [id, job] of Object.entries(raw)) {
    if (
      job &&
      typeof job === "object" &&
      !Array.isArray(job) &&
      typeof job.id === "string" &&
      job.id.trim() !== "" &&
      typeof job.title === "string" &&
      job.title.trim() !== "" &&
      typeof job.publicationDate === "string"
    ) {
      clean[id] = job;
    }
  }
  return clean;
}

export function paginateJobs(jobs, page = 1, pageSize = DATA_CONFIG.pageSize) {
  const list = Array.isArray(jobs) ? jobs : [];
  const size = Math.max(1, Number(pageSize) || DATA_CONFIG.pageSize);
  const totalItems = list.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / size));
  const currentPage = Math.min(Math.max(1, Math.floor(Number(page) || 1)), totalPages);
  const start = (currentPage - 1) * size;
  const items = list.slice(start, start + size);

  return {
    items,
    currentPage,
    totalPages,
    totalItems,
    hasPrev: currentPage > 1,
    hasNext: currentPage < totalPages,
  };
}

export function formatJobCopyText(job) {
  if (!job) return "";
  const contact =
    job.contactPhone?.[0] || job.contactEmail?.[0] || job.sourceUrl || "";
  return `${job.title} - ${job.company || "Goa"}${contact ? ` | ${contact}` : ""}`;
}

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function filterAndSortJobs(jobs, criteria) {
  const {
    query = "",
    location = "",
    category = "",
    fresherOnly = false,
    salaryOnly = false,
    walkInOnly = false,
    sortBy = "latest",
  } = criteria || {};

  const q = query.trim().toLowerCase();
  const filtered = (jobs || []).filter((job) => {
    if (location && !(job.location || "").toLowerCase().includes(location.toLowerCase())) {
      return false;
    }
    if (category && (job.category || "").toLowerCase() !== category.toLowerCase()) {
      return false;
    }
    if (fresherOnly && !job.isFresherFriendly) return false;
    if (salaryOnly && !job.salaryAvailable) return false;
    if (walkInOnly && !job.isWalkIn) return false;
    if (q) {
      const haystack = [
        job.title,
        job.company,
        job.location,
        job.category,
        job.qualification,
        job.description,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });

  if (sortBy === "oldest") {
    return [...filtered].sort((a, b) =>
      (a.publicationDate || "").localeCompare(b.publicationDate || "")
    );
  }
  if (sortBy === "relevance" && q) {
    const score = (j) =>
      ((j.title || "").toLowerCase().includes(q) ? 3 : 0) +
      ((j.company || "").toLowerCase().includes(q) ? 2 : 0) +
      ((j.location || "").toLowerCase().includes(q) ? 1 : 0);
    return [...filtered].sort((a, b) => score(b) - score(a));
  }
  return [...filtered].sort((a, b) =>
    (b.publicationDate || "").localeCompare(a.publicationDate || "")
  );
}
