"""Configuration constants for the kāma newspaper processing pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Tuple


BASE_URL = "https://epaper.heraldgoa.in"
EDITION_SLUG = "oheraldo"
NEWSPAPER_SOURCE = "O Heraldo"
EDITION_REGION = "Goa"
SCHEMA_VERSION = "1.0.0"

# Processing delay after first edition detection (30 minutes)
PROCESSING_DELAY_SECONDS = 30 * 60

# Network retry settings
REQUEST_TIMEOUT_SECONDS = 25
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2.0

# Optional Gemini shadow-mode settings (never alters production decisions)
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_MAX_REQUESTS = 10
HARD_MAX_GEMINI_REQUESTS = 10
GEMINI_TIMEOUT_SECONDS = 20
GEMINI_MAX_RETRIES = 0

# OCR & confidence thresholds
LOW_CONFIDENCE_THRESHOLD = 0.60
MIN_DETECTION_CONFIDENCE = 0.50
MIN_CLASSIFICATION_CONFIDENCE = 0.60
MIN_EXTRACTION_CONFIDENCE = 0.50
MIN_SECTION_KEYWORD_MATCHES = 1

# Redistribution policy:
# "metadata_with_source_link" publishes extracted structured job metadata + sourceUrl
# without redistributing full raw newspaper text or copyrighted ad images.
# "crops_if_permitted" additionally stores local/repo crop references.
DEFAULT_REDISTRIBUTION_MODE = os.environ.get(
    "KAMA_REDISTRIBUTION_MODE", "metadata_with_source_link"
)

JOB_SECTION_KEYWORDS: Tuple[str, ...] = (
    "situations vacant",
    "job vacancies",
    "career opportunities",
    "staff required",
    "urgently required",
    "classified jobs",
    "walk-in interview",
    "walk in interview",
    "walk-in",
    "appointments",
    "recruitment",
    "employment",
    "vacancies",
    "wanted",
    "hiring",
    "jobs",
)

# Headings that frequently contain non-job classifieds (property, matrimonial, services).
# Never classify an entire section as jobs merely because these headings match.
AMBIGUOUS_SECTION_HEADINGS: Tuple[str, ...] = (
    "wanted",
    "services",
    "classified",
    "classifieds",
)

SECONDARY_JOB_SIGNALS: Tuple[str, ...] = (
    "apply within",
    "send resume",
    "send cv",
    "email cv",
    "walk-in interview",
    "salary commensurate",
    "qualification:",
    "experience:",
    "immediate requirement",
    "applications are invited",
    "eligible candidates",
    "contact hr",
)

GOA_LOCATIONS: Tuple[str, ...] = (
    "Panaji",
    "Panjim",
    "Margao",
    "Madgaon",
    "Vasco",
    "Vasco da Gama",
    "Mapusa",
    "Ponda",
    "Porvorim",
    "Calangute",
    "Candolim",
    "Anjuna",
    "Baga",
    "Siolim",
    "Bicholim",
    "Sanquelim",
    "Valpoi",
    "Quepem",
    "Curchorem",
    "Sanguem",
    "Canacona",
    "Chaudi",
    "Pernem",
    "Verna",
    "Cuncolim",
    "Colva",
    "Benaulim",
    "Cortalim",
    "Dabolim",
    "Bambolim",
    "Dona Paula",
    "Taleigao",
    "Miramar",
    "Old Goa",
    "Kundaim",
    "Pilerne",
    "Nuvem",
    "Fatorda",
    "Salcete",
    "Bardez",
    "Tiswadi",
    "Mormugao",
    "North Goa",
    "South Goa",
    "Goa",
)

CATEGORY_KEYWORDS: dict[str, Tuple[str, ...]] = {
    "Hospitality": (
        "hotel", "resort", "chef", "cook", "waiter", "steward", "housekeeping",
        "front office", "bartender", "kitchen", "f&b", "hospitality", "receptionist",
    ),
    "Finance & Accounts": (
        "accountant", "accounts", "tally", "gst", "audit", "finance", "ca ",
        "chartered accountant", "billing", "cashier", "bookkeeper",
    ),
    "IT & Software": (
        "software", "developer", "programmer", "it ", "web", "network", "system admin",
        "data entry", "computer operator", "tech support", "ui/ux",
    ),
    "Sales & Marketing": (
        "sales", "marketing", "business development", "telecaller", "retail",
        "showroom", "field executive", "area manager", "promoter",
    ),
    "Administration": (
        "admin", "office assistant", "clerk", "secretary", "coordinator",
        "back office", "peon", "storekeeper", "hr ", "human resource",
    ),
    "Healthcare": (
        "nurse", "doctor", "pharmacist", "lab technician", "medical", "clinic",
        "hospital", "dental", "physiotherapist", "staff nurse",
    ),
    "Education": (
        "teacher", "lecturer", "professor", "tutor", "school", "college",
        "principal", "trainer", "faculty", "librarian",
    ),
    "Engineering & Technical": (
        "engineer", "technician", "electrician", "plumber", "mechanic",
        "supervisor", "site", "civil", "autocad", "welder", "fitter", "maintenance",
    ),
    "Logistics & Driving": (
        "driver", "delivery", "dispatch", "warehouse", "logistics", "courier",
        "heavy vehicle", "chauffeur",
    ),
}


@dataclass(frozen=True)
class PipelineConfig:
    """Runtime configuration for a pipeline execution."""

    base_url: str = BASE_URL
    edition_slug: str = EDITION_SLUG
    processing_delay_seconds: int = PROCESSING_DELAY_SECONDS
    request_timeout: int = REQUEST_TIMEOUT_SECONDS
    max_retries: int = MAX_RETRIES
    retry_backoff: float = RETRY_BACKOFF_SECONDS
    redistribution_mode: str = DEFAULT_REDISTRIBUTION_MODE
    low_confidence_threshold: float = LOW_CONFIDENCE_THRESHOLD
    min_detection_confidence: float = MIN_DETECTION_CONFIDENCE
    min_classification_confidence: float = MIN_CLASSIFICATION_CONFIDENCE
    min_extraction_confidence: float = MIN_EXTRACTION_CONFIDENCE
    user_agent: str = (
        "KamaJobDiscoveryBot/1.0 (+https://github.com/shawnfeds/kama; "
        "Goa daily newspaper job index)"
    )
    tesseract_cmd: str | None = field(
        default_factory=lambda: os.environ.get("TESSERACT_CMD")
    )
    gemini_api_key: str | None = field(
        default_factory=lambda: os.environ.get("GEMINI_API_KEY") or None
    )
    gemini_model: str = field(
        default_factory=lambda: os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    )
    gemini_max_requests: int = field(
        default_factory=lambda: min(
            HARD_MAX_GEMINI_REQUESTS,
            max(0, int(os.environ.get("GEMINI_MAX_REQUESTS", str(DEFAULT_GEMINI_MAX_REQUESTS)))),
        )
    )
