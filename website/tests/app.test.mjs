import test from "node:test";
import assert from "node:assert/strict";
import {
  DATA_CONFIG,
  escapeHtml,
  filterAndSortJobs,
  formatJobCopyText,
  isValidEditionFeed,
  resolveAssetUrl,
  resolveDataUrls,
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

test("formatJobCopyText formats clean plain text without HTML", () => {
  const text = formatJobCopyText({
    title: "Accountant",
    company: "Goa Resorts",
    contactPhone: ["+919822012345"],
    sourceUrl: "https://epaper.heraldgoa.in/p10",
  });
  assert.equal(text, "Accountant - Goa Resorts | +919822012345");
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
