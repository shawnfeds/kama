import test from "node:test";
import assert from "node:assert/strict";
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
} from "../js/logic.js";

test("escapeHtml neutralizes XSS payloads", () => {
  const escaped = escapeHtml(`<script>alert("xss")</script>`);
  assert.equal(escaped.includes("<script>"), false);
  assert.equal(escaped, "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;");
});

test("resolveDataUrls prioritizes raw GitHub on Pages and local paths in dev", () => {
  const pagesUrls = resolveDataUrls("shawnfeds.github.io");
  assert.equal(pagesUrls[0], DATA_CONFIG.rawBaseUrl);
  assert.equal(pagesUrls[1], "./data");

  const localUrls = resolveDataUrls("localhost");
  assert.deepEqual(localUrls, ["../data", "./data", DATA_CONFIG.rawBaseUrl]);
});

test("resolveAssetUrl resolves relative crops without altering external URLs", () => {
  assert.equal(
    resolveAssetUrl("crops/2026-12-26/ad-01.jpg", DATA_CONFIG.rawBaseUrl),
    "https://raw.githubusercontent.com/shawnfeds/kama/main/data/crops/2026-12-26/ad-01.jpg"
  );
  assert.equal(
    resolveAssetUrl("/crops/2026-12-26/ad-01.jpg", "./data"),
    "./data/crops/2026-12-26/ad-01.jpg"
  );
  assert.equal(
    resolveAssetUrl("https://epaper.heraldgoa.in/img.jpg", DATA_CONFIG.rawBaseUrl),
    "https://epaper.heraldgoa.in/img.jpg"
  );
  assert.equal(resolveAssetUrl(null, DATA_CONFIG.rawBaseUrl), "");
});

test("isValidEditionFeed validates schemaVersion, edition, and jobs array", () => {
  assert.equal(
    isValidEditionFeed({
      schemaVersion: "1.0.0",
      edition: { publicationDate: "2026-12-26" },
      jobs: [],
    }),
    true
  );
  assert.equal(isValidEditionFeed({ schemaVersion: "1.0.0", jobs: [] }), false);
  assert.equal(isValidEditionFeed(null), false);
});

test("getIndiaTodayIso uses Asia/Kolkata calendar date", () => {
  // 2026-12-27T20:00:00Z is already 2026-12-28 01:30:00 in Asia/Kolkata
  const utcEvening = new Date("2026-12-27T20:00:00Z");
  assert.equal(getIndiaTodayIso(utcEvening), "2026-12-28");
});

test("sanitizeSavedJobsMap recovers gracefully from malformed or partial entries", () => {
  assert.deepEqual(sanitizeSavedJobsMap(null), {});
  assert.deepEqual(sanitizeSavedJobsMap(["bad"]), {});
  const cleaned = sanitizeSavedJobsMap({
    "job-1": { id: "job-1", title: "Accountant", publicationDate: "2026-12-27" },
    "bad-1": { id: "", title: "No ID", publicationDate: "2026-12-27" },
    "bad-2": "not-an-object",
  });
  assert.deepEqual(Object.keys(cleaned), ["job-1"]);
});

test("paginateJobs slices 10 items per page and clamps out-of-range pages", () => {
  const sample = Array.from({ length: 23 }, (_, i) => ({
    id: `job-${i + 1}`,
    title: `Role ${i + 1}`,
    publicationDate: "2026-12-27",
  }));

  const p1 = paginateJobs(sample, 1, 10);
  assert.equal(p1.items.length, 10);
  assert.equal(p1.currentPage, 1);
  assert.equal(p1.totalPages, 3);
  assert.equal(p1.hasPrev, false);
  assert.equal(p1.hasNext, true);

  const p3 = paginateJobs(sample, 99, 10);
  assert.equal(p3.currentPage, 3);
  assert.equal(p3.items.length, 3);
  assert.equal(p3.hasPrev, true);
  assert.equal(p3.hasNext, false);

  const empty = paginateJobs([], 2, 10);
  assert.equal(empty.currentPage, 1);
  assert.equal(empty.totalPages, 1);
  assert.equal(empty.items.length, 0);
});

test("formatJobCopyText formats clean plain text without HTML", () => {
  const text = formatJobCopyText({
    title: "Accountant",
    company: "Goa Resorts",
    contactPhone: ["+919822012345"],
    sourceUrl: "https://epaper.heraldgoa.in/p10",
  });
  assert.equal(text, "Accountant - Goa Resorts | +919822012345");
});

test("resolveTheme handles light, dark, and system modes", () => {
  assert.equal(resolveTheme("light", true), "light");
  assert.equal(resolveTheme("dark", false), "dark");
  assert.equal(resolveTheme("system", true), "dark");
  assert.equal(resolveTheme("system", false), "light");
});

test("filterAndSortJobs filters by query, location, fresher, salary, walk-in", () => {
  const jobs = [
    {
      id: "1",
      title: "Accountant",
      company: "Goa Resorts",
      location: "Panjim, Goa",
      category: "Finance & Accounts",
      salaryAvailable: true,
      isFresherFriendly: false,
      isWalkIn: false,
      publicationDate: "2026-12-26",
    },
    {
      id: "2",
      title: "Receptionist",
      company: "Calangute Inn",
      location: "Calangute, Goa",
      category: "Hospitality",
      salaryAvailable: false,
      isFresherFriendly: true,
      isWalkIn: true,
      publicationDate: "2026-12-25",
    },
  ];

  const res = filterAndSortJobs(jobs, {
    query: "receptionist",
    location: "Calangute",
    fresherOnly: true,
    walkInOnly: true,
  });
  assert.equal(res.length, 1);
  assert.equal(res[0].id, "2");

  const oldest = filterAndSortJobs(jobs, { sortBy: "oldest" });
  assert.equal(oldest[0].id, "2");
});
