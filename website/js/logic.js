/**
 * Pure helper functions for kāma website (shared between browser UI and Node tests).
 */

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function resolveDataUrls(pathname = "./") {
  // Works both on GitHub Pages (./data/...) where data/ is copied into the site root,
  // and when opening website/ locally where ../data/ sits one level up.
  return ["./data", "../data"];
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
