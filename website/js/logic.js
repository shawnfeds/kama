/**
 * Pure helper functions and centralized data source configuration for kāma website.
 */

export const DATA_CONFIG = {
  owner: "shawnfeds",
  repo: "kama",
  branch: "main",
  rawBaseUrl: "https://raw.githubusercontent.com/shawnfeds/kama/main/data",
  localBaseUrls: ["../data", "./data"],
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
