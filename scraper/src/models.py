"""Typed data models for the kāma pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class EditionInfo:
    """Represents a discovered newspaper edition."""

    publication_date: str  # YYYY-MM-DD
    edition_label: str     # DD-MM-YYYY
    edition_url: str
    detected_at: str       # ISO-8601 UTC


@dataclass
class PageInfo:
    """Represents a single page in an edition."""

    page_number: int
    page_url: str
    image_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    local_image_path: Optional[str] = None


@dataclass
class AdBlock:
    """Represents a detected advertisement block on a newspaper page."""

    ad_id: str
    page_number: int
    source_url: str
    section_heading: Optional[str]
    raw_text: str
    ocr_confidence: float
    bbox: Optional[tuple[int, int, int, int]] = None
    crop_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    image_hash: Optional[str] = None
    fingerprint: str = ""
    first_seen_date: str = ""
    last_seen_date: str = ""
    publication_dates: List[str] = field(default_factory=list)
    occurrence_count: int = 1
    ad_category: str = "uncertain_review"
    detection_confidence: float = 0.0
    classification_confidence: float = 0.0
    extraction_confidence: float = 0.0
    review_status: str = "confirmed"
    classification_reasons: List[str] = field(default_factory=list)

    def to_dict(self, include_raw_text: bool = False, include_crops: bool = False) -> Dict[str, Any]:
        return {
            "adId": self.ad_id,
            "pageNumber": self.page_number,
            "sourceUrl": self.source_url,
            "sectionHeading": self.section_heading,
            "cropPath": self.crop_path if include_crops else None,
            "thumbnailPath": self.thumbnail_path if include_crops else None,
            "rawText": self.raw_text if include_raw_text else None,
            "ocrConfidence": round(self.ocr_confidence, 4),
            "detectionConfidence": round(self.detection_confidence, 4),
            "classificationConfidence": round(self.classification_confidence, 4),
            "extractionConfidence": round(self.extraction_confidence, 4),
            "adCategory": self.ad_category,
            "reviewStatus": self.review_status,
            "classificationReasons": self.classification_reasons,
            "firstSeenDate": self.first_seen_date,
            "lastSeenDate": self.last_seen_date,
            "publicationDates": self.publication_dates,
            "occurrenceCount": self.occurrence_count,
            "fingerprint": self.fingerprint,
        }


@dataclass
class JobVacancy:
    """Represents an individual job vacancy extracted from an advertisement."""

    id: str
    ad_id: str
    title: str
    company: Optional[str]
    location: Optional[str]
    category: str
    experience: Optional[str]
    qualification: Optional[str]
    salary: Optional[str]
    salary_available: bool
    employment_type: Optional[str]
    is_fresher_friendly: bool
    is_walk_in: bool
    walk_in_details: Optional[str]
    description: str
    responsibilities: List[str]
    requirements: List[str]
    contact_phone: List[str]
    contact_email: List[str]
    application_deadline: Optional[str]
    publication_date: str
    newspaper_source: str
    page_number: int
    source_url: str
    ad_crop_ref: Optional[str]
    thumbnail_ref: Optional[str]
    ocr_confidence: float
    is_low_confidence: bool
    ad_category: str = "job_vacancy"
    detection_confidence: float = 0.0
    classification_confidence: float = 0.0
    extraction_confidence: float = 0.0
    review_status: str = "confirmed"
    first_seen_date: str = ""
    last_seen_date: str = ""
    publication_dates: List[str] = field(default_factory=list)
    occurrence_count: int = 1

    def to_dict(self, include_crops: bool = False) -> Dict[str, Any]:
        return {
            "id": self.id,
            "adId": self.ad_id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "category": self.category,
            "experience": self.experience,
            "qualification": self.qualification,
            "salary": self.salary,
            "salaryAvailable": self.salary_available,
            "employmentType": self.employment_type,
            "isFresherFriendly": self.is_fresher_friendly,
            "isWalkIn": self.is_walk_in,
            "walkInDetails": self.walk_in_details,
            "description": self.description,
            "responsibilities": self.responsibilities,
            "requirements": self.requirements,
            "contactPhone": self.contact_phone,
            "contactEmail": self.contact_email,
            "applicationDeadline": self.application_deadline,
            "publicationDate": self.publication_date,
            "newspaperSource": self.newspaper_source,
            "pageNumber": self.page_number,
            "sourceUrl": self.source_url,
            "adCropRef": self.ad_crop_ref if include_crops else None,
            "thumbnailRef": self.thumbnail_ref if include_crops else None,
            "ocrConfidence": round(self.ocr_confidence, 4),
            "isLowConfidence": self.is_low_confidence,
            "adCategory": self.ad_category,
            "detectionConfidence": round(self.detection_confidence, 4),
            "classificationConfidence": round(self.classification_confidence, 4),
            "extractionConfidence": round(self.extraction_confidence, 4),
            "reviewStatus": self.review_status,
            "firstSeenDate": self.first_seen_date,
            "lastSeenDate": self.last_seen_date,
            "publicationDates": self.publication_dates,
            "occurrenceCount": self.occurrence_count,
        }


@dataclass
class PipelineMetrics:
    """Processing metrics recorded per run."""

    pages_processed: int = 0
    ads_detected: int = 0
    ads_classified_job: int = 0
    ads_excluded_non_job: int = 0
    ads_marked_review: int = 0
    vacancies_extracted: int = 0
    duplicates_identified: int = 0
    low_confidence_count: int = 0
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pagesProcessed": self.pages_processed,
            "adsDetected": self.ads_detected,
            "adsClassifiedJob": self.ads_classified_job,
            "adsExcludedNonJob": self.ads_excluded_non_job,
            "adsMarkedReview": self.ads_marked_review,
            "vacanciesExtracted": self.vacancies_extracted,
            "duplicatesIdentified": self.duplicates_identified,
            "lowConfidenceCount": self.low_confidence_count,
            "errors": self.errors,
        }
