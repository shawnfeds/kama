"""Precision, recall, false-positive, and extraction accuracy evaluation harness."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from classification.classifier import classify_advertisement
from extraction.parser import extract_jobs_from_ad
from models import AdBlock


@dataclass(frozen=True)
class LabeledAdSample:
    """A labelled newspaper advertisement sample for evaluation."""

    sample_id: str
    text: str
    section_heading: Optional[str]
    expected_is_job: bool
    expected_category: Optional[str] = None
    expected_phones: Sequence[str] = ()
    expected_emails: Sequence[str] = ()
    expected_location: Optional[str] = None


@dataclass
class EvaluationReport:
    """Precision, recall, and extraction accuracy summary."""

    total_samples: int
    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives: int
    precision: float
    recall: float
    f1_score: float
    contact_accuracy: float
    false_positive_ids: List[str] = field(default_factory=list)
    missed_job_ids: List[str] = field(default_factory=list)


def evaluate_classifier_and_extractor(
    samples: Sequence[LabeledAdSample],
    publication_date: str = "2026-12-26",
) -> EvaluationReport:
    """Run Stage A classification and Stage B extraction over labelled samples."""
    tp = fp = fn = tn = 0
    fp_ids: List[str] = []
    fn_ids: List[str] = []
    contact_checks = 0
    contact_matches = 0

    for sample in samples:
        clf = classify_advertisement(sample.text, section_heading=sample.section_heading)
        pred_job = clf.is_job and clf.review_status == "confirmed"

        if sample.expected_is_job and pred_job:
            tp += 1
        elif not sample.expected_is_job and pred_job:
            fp += 1
            fp_ids.append(sample.sample_id)
        elif sample.expected_is_job and not pred_job:
            fn += 1
            fn_ids.append(sample.sample_id)
        else:
            tn += 1

        if sample.expected_is_job and pred_job and (sample.expected_phones or sample.expected_emails):
            ad = AdBlock(
                ad_id=sample.sample_id,
                page_number=1,
                source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/1",
                section_heading=sample.section_heading,
                raw_text=sample.text,
                ocr_confidence=0.90,
                ad_category=clf.ad_category,
                detection_confidence=0.90,
                classification_confidence=clf.confidence,
                review_status=clf.review_status,
            )
            jobs = extract_jobs_from_ad(ad, publication_date)
            extracted_phones = {p for j in jobs for p in j.contact_phone}
            extracted_emails = {e for j in jobs for e in j.contact_email}

            for phone in sample.expected_phones:
                contact_checks += 1
                if phone in extracted_phones:
                    contact_matches += 1
            for email in sample.expected_emails:
                contact_checks += 1
                if email.lower() in extracted_emails:
                    contact_matches += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    contact_acc = contact_matches / contact_checks if contact_checks > 0 else 1.0

    return EvaluationReport(
        total_samples=len(samples),
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        true_negatives=tn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1_score=round(f1, 4),
        contact_accuracy=round(contact_acc, 4),
        false_positive_ids=fp_ids,
        missed_job_ids=fn_ids,
    )
