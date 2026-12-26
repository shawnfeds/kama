import test from "node:test";
import assert from "node:assert/strict";
import { escapeHtml, filterAndSortJobs, resolveDataUrls } from "../js/logic.js";

test("escapeHtml neutralizes XSS payloads", () => {
  const escaped = escapeHtml(`<script>alert("xss")</script>`);
  assert.equal(escaped.includes("<script>"), false);
  assert.equal(escaped, "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;");
});

test("resolveDataUrls supports GitHub Pages subpath and local dev", () => {
  const urls = resolveDataUrls("/kama/");
  assert.deepEqual(urls, ["./data", "../data"]);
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
