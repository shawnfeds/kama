# kāma Central JSON Data Schema

Version: `1.0.0`

Both the **kāma** Android application and the **kāma** companion website consume the same JSON files stored under `data/` in this repository.

---

## 1. Directory Layout

```text
data/
├── latest.json                  # Latest available edition feed (always points to most recent valid edition)
├── index.json                   # Index of all available editions, dates, and summary counts
├── state/
│   └── availability.json        # Persisted edition detection timestamp and processing state
├── editions/
│   └── YYYY-MM-DD.json          # Full edition feed for a specific publication date
└── history/
    └── ad_history.json          # Deduplicated advertisement occurrence history across editions
```

---

## 2. `data/latest.json` and `data/editions/YYYY-MM-DD.json`

Both files share the identical **Edition Feed Schema**:

```json
{
  "schemaVersion": "1.0.0",
  "generatedAt": "2026-12-26T04:15:00Z",
  "source": {
    "name": "O Heraldo",
    "edition": "Goa",
    "baseUrl": "https://epaper.heraldgoa.in",
    "editionUrl": "https://epaper.heraldgoa.in/epaper/oheraldo/26-12-2026",
    "redistributionMode": "metadata_with_source_link"
  },
  "edition": {
    "publicationDate": "2026-12-26",
    "editionLabel": "26-12-2026",
    "detectedAt": "2026-12-26T02:05:00Z",
    "processedAt": "2026-12-26T02:38:12Z",
    "totalPages": 14,
    "pagesProcessed": 14,
    "jobPagesDetected": [10, 11],
    "status": "complete"
  },
  "metrics": {
    "pagesProcessed": 14,
    "adsDetected": 8,
    "vacanciesExtracted": 11,
    "duplicatesIdentified": 2,
    "lowConfidenceCount": 1,
    "errors": []
  },
  "advertisements": [
    {
      "adId": "ad-2026-12-26-p10-01",
      "pageNumber": 10,
      "sourceUrl": "https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
      "sectionHeading": "WANTED / APPOINTMENTS",
      "cropPath": null,
      "thumbnailPath": null,
      "rawText": null,
      "ocrConfidence": 0.89,
      "firstSeenDate": "2026-12-24",
      "lastSeenDate": "2026-12-26",
      "publicationDates": ["2026-12-24", "2026-12-25", "2026-12-26"],
      "occurrenceCount": 3,
      "fingerprint": "a1b2c3d4e5f6..."
    }
  ],
  "jobs": [
    {
      "id": "job-2026-12-26-p10-01-01",
      "adId": "ad-2026-12-26-p10-01",
      "title": "Accountant",
      "company": "Goa Coastal Resorts Pvt. Ltd.",
      "location": "Panjim, Goa",
      "category": "Finance & Accounts",
      "experience": "2-4 years",
      "qualification": "B.Com / M.Com with Tally",
      "salary": "₹22,000 - ₹28,000 per month",
      "salaryAvailable": true,
      "employmentType": "Full-time",
      "isFresherFriendly": false,
      "isWalkIn": false,
      "walkInDetails": null,
      "description": "Vacancy for an experienced Accountant proficient in Tally and GST filing.",
      "responsibilities": ["Daily accounting", "GST & TDS returns"],
      "requirements": ["B.Com degree", "Tally Prime proficiency"],
      "contactPhone": ["+919822012345"],
      "contactEmail": ["hr@example.com"],
      "applicationDeadline": "2027-01-05",
      "publicationDate": "2026-12-26",
      "newspaperSource": "O Heraldo",
      "pageNumber": 10,
      "sourceUrl": "https://epaper.heraldgoa.in/epaper/oheraldogoa/2026-12-26/page/10",
      "adCropRef": null,
      "thumbnailRef": null,
      "ocrConfidence": 0.89,
      "isLowConfidence": false,
      "firstSeenDate": "2026-12-24",
      "lastSeenDate": "2026-12-26",
      "publicationDates": ["2026-12-24", "2026-12-25", "2026-12-26"],
      "occurrenceCount": 3
    }
  ]
}
```

### Field Definitions

#### Root Object
| Field | Type | Required | Description |
|---|---|---|---|
| `schemaVersion` | string | Yes | Semantic version of the schema (`"1.0.0"`). |
| `generatedAt` | string (ISO-8601 UTC) | Yes | Timestamp when JSON was generated. |
| `source` | object | Yes | Source newspaper metadata and redistribution mode. |
| `edition` | object | Yes | Edition date, detection time, processing time, and page info. |
| `metrics` | object | Yes | Pipeline execution metrics for observability. |
| `advertisements` | array | Yes | Extracted advertisement blocks on the edition's pages. |
| `jobs` | array | Yes | Individual job vacancies extracted from advertisements. |

#### `jobs[]` Item Fields
| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | Yes | Unique deterministic ID (`job-YYYY-MM-DD-p{page}-{ad}-{role}`). |
| `adId` | string | Yes | Foreign key referencing `advertisements[].adId`. |
| `title` | string | Yes | Extracted job role/title. |
| `company` | string \| null | No | Employer or organization name (`null` if not stated). |
| `location` | string \| null | No | Goa locality/city (e.g., `Panjim`, `Margao`, `Verna`, `Goa`). |
| `category` | string | Yes | Normalized job category (e.g., `Hospitality`, `Finance & Accounts`, `IT & Software`, `Sales & Marketing`, `Administration`, `Healthcare`, `Education`, `Engineering & Technical`, `Logistics & Driving`, `General`). |
| `experience` | string \| null | No | Required experience text, or `null` if unspecified. |
| `qualification` | string \| null | No | Required educational qualification, or `null` if unspecified. |
| `salary` | string \| null | No | Salary/pay text if explicitly mentioned, else `null`. |
| `salaryAvailable` | boolean | Yes | `true` iff `salary` is non-empty. |
| `employmentType` | string \| null | No | `Full-time`, `Part-time`, `Contract`, `Internship`, or `null`. |
| `isFresherFriendly` | boolean | Yes | `true` if advertisement mentions freshers welcome / no experience required. |
| `isWalkIn` | boolean | Yes | `true` if walk-in interview is mentioned. |
| `walkInDetails` | string \| null | No | Walk-in date/time/venue details if mentioned. |
| `description` | string | Yes | Cleaned summary/body of the vacancy. |
| `responsibilities` | string[] | Yes | List of responsibilities (empty array if none extracted). |
| `requirements` | string[] | Yes | List of requirements (empty array if none extracted). |
| `contactPhone` | string[] | Yes | Validated phone numbers (empty array if none). |
| `contactEmail` | string[] | Yes | Validated email addresses (empty array if none). |
| `applicationDeadline` | string \| null | No | ISO date `YYYY-MM-DD` or text if specified, else `null`. |
| `publicationDate` | string (`YYYY-MM-DD`) | Yes | Actual newspaper publication date. |
| `newspaperSource` | string | Yes | `"O Heraldo"`. |
| `pageNumber` | integer | Yes | 1-indexed newspaper page number. |
| `sourceUrl` | string | Yes | Direct HTTPS link to the original ePaper page. |
| `adCropRef` | string \| null | No | Relative path to advertisement crop image (only when redistribution is permitted). |
| `thumbnailRef` | string \| null | No | Relative path to thumbnail image (only when permitted). |
| `ocrConfidence` | number (0.0–1.0) | Yes | Mean OCR confidence score for the source advertisement. |
| `isLowConfidence` | boolean | Yes | `true` when `ocrConfidence < 0.60`. |
| `firstSeenDate` | string (`YYYY-MM-DD`) | Yes | First edition date this advertisement was seen. |
| `lastSeenDate` | string (`YYYY-MM-DD`) | Yes | Most recent edition date this advertisement was seen. |
| `publicationDates` | string[] | Yes | Sorted list of all edition dates where this advertisement appeared. |
| `occurrenceCount` | integer | Yes | Total number of editions in which this advertisement appeared. |

---

## 3. `data/index.json`

Lists all available historical editions so clients can browse by date without fetching missing files.

```json
{
  "schemaVersion": "1.0.0",
  "updatedAt": "2026-12-26T04:15:00Z",
  "latestPublicationDate": "2026-12-26",
  "editions": [
    {
      "publicationDate": "2026-12-26",
      "file": "editions/2026-12-26.json",
      "jobCount": 11,
      "adCount": 8,
      "status": "complete"
    }
  ]
}
```

---

## 4. `data/state/availability.json`

Tracks edition detection and 30-minute processing delay state across scheduled GitHub Actions runs.

```json
{
  "lastCheckedAt": "2026-12-26T02:05:00Z",
  "latestAvailableDate": "2026-12-26",
  "editions": {
    "2026-12-26": {
      "editionDate": "2026-12-26",
      "editionUrl": "https://epaper.heraldgoa.in/epaper/oheraldo/26-12-2026",
      "firstDetectedAt": "2026-12-26T02:05:00Z",
      "processed": false,
      "processedAt": null,
      "lastError": null,
      "attemptCount": 0
    }
  }
}
```

---

## 5. Validation Rules

Before any JSON file is written to `data/latest.json` or `data/editions/YYYY-MM-DD.json`:
1. `schemaVersion` must be `"1.0.0"`.
2. `edition.publicationDate` must match `^\d{4}-\d{2}-\d{2}$`.
3. Every job must have a non-empty `id`, `adId`, `title`, `publicationDate`, `newspaperSource`, and `sourceUrl`.
4. `ocrConfidence` must be between `0.0` and `1.0`.
5. `contactEmail` entries must match standard email syntax.
6. `contactPhone` entries must contain 7–15 digits.
7. An invalid or incomplete feed must **never** overwrite an existing valid `latest.json` or `editions/YYYY-MM-DD.json`.
