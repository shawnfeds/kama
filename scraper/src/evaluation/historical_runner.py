"""Offline historical evaluation runner for kāma newspaper OCR, segmentation, and classification."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from classification.classifier import classify_advertisement
from config import PipelineConfig
from deduplication.history import compute_ad_fingerprint, normalize_for_fingerprint
from deduplication.region_dedup import deduplicate_same_page_regions, split_multi_ad_text
from extraction.parser import (
    clean_ocr_text,
    extract_emails,
    extract_jobs_from_ad,
    extract_phones,
    is_reliable_title,
    validate_contacts,
)
from models import AdBlock
from ocr.engine import TesseractOcrEngine, detect_job_section_heading
from ocr.preprocessor import load_image
from ocr.segmenter import segment_newspaper_page

logger = logging.getLogger("kama.historical_eval")

CLASSIFIER_VERSION = "1.1.0"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_OCR_PREVIEW_CHARS = 500
CSV_WORKSHEET_COLUMNS = [
    "regionId",
    "parentRegionId",
    "childRegionId",
    "sourceImage",
    "editionDate",
    "pageNumber",
    "bbox",
    "bboxSource",
    "splitStatus",
    "duplicateOf",
    "predictedStatus",
    "adCategory",
    "extractedTitle",
    "extractedCompany",
    "extractedLocation",
    "contactPhone",
    "contactEmail",
    "titleValidationResult",
    "contactValidationResult",
    "publicationEligible",
    "publicationExclusionReasons",
    "classificationEvidence",
    "fullOcrText",
    "human_is_job",
    "human_correct_title",
    "human_notes",
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _get_git_commit_sha(repo_root: Optional[Path] = None) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_root) if repo_root else None,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def _confidence_bucket(conf: float) -> str:
    if conf < 0.35:
        return "0.00-0.34"
    if conf < 0.60:
        return "0.35-0.59"
    if conf < 0.80:
        return "0.60-0.79"
    return "0.80-1.00"


def compute_metrics_from_worksheet(
    candidates: List[Dict[str, Any]],
    worksheet_entries: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Compute precision/recall/F1 only when human ground-truth labels exist."""
    labels_by_id: Dict[str, Optional[str]] = {}
    for item in worksheet_entries or []:
        cid = item.get("regionId")
        lbl = item.get("human_label")
        if cid:
            labels_by_id[cid] = lbl

    tp = fp = fn = tn = excluded_count = 0
    labelled_valid = 0

    for cand in candidates:
        cid = cand["regionId"]
        label = labels_by_id.get(cid)
        if label not in {"genuine_job", "non_job"}:
            excluded_count += 1
            continue

        labelled_valid += 1
        pred_job = cand["reviewStatus"] == "confirmed"
        actual_job = label == "genuine_job"

        if actual_job and pred_job:
            tp += 1
        elif not actual_job and pred_job:
            fp += 1
        elif actual_job and not pred_job:
            fn += 1
        else:
            tn += 1

    if labelled_valid == 0:
        return {
            "status": "NOT AVAILABLE",
            "reason": "Awaiting human ground-truth labels in human-review-worksheet.csv / ground-truth-worksheet.json",
            "labelledCount": 0,
            "excludedAmbiguousOrUnlabelled": excluded_count,
            "truePositives": None,
            "falsePositives": None,
            "falseNegatives": None,
            "trueNegatives": None,
            "precision": None,
            "recall": None,
            "f1Score": None,
        }

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "status": "AVAILABLE",
        "labelledCount": labelled_valid,
        "excludedAmbiguousOrUnlabelled": excluded_count,
        "truePositives": tp,
        "falsePositives": fp,
        "falseNegatives": fn,
        "trueNegatives": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1Score": round(f1, 4),
    }


def _load_existing_csv_annotations(csv_path: Path) -> Dict[str, Dict[str, str]]:
    annotations: Dict[str, Dict[str, str]] = {}
    if not csv_path.exists():
        return annotations
    try:
        with csv_path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                rid = (row.get("regionId") or "").strip()
                if rid:
                    annotations[rid] = {
                        "human_is_job": row.get("human_is_job", ""),
                        "human_correct_title": row.get("human_correct_title", ""),
                        "human_notes": row.get("human_notes", ""),
                    }
    except (OSError, csv.Error):
        pass
    return annotations


def _write_csv_worksheet(csv_path: Path, candidates: List[Dict[str, Any]]) -> None:
    existing = _load_existing_csv_annotations(csv_path)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_WORKSHEET_COLUMNS)
        writer.writeheader()
        for c in candidates:
            jobs = c.get("extractedJobs") or []
            first_job = jobs[0] if jobs else {}
            prev = existing.get(c["regionId"], {})
            ev_parts = (c.get("positiveEvidence") or []) + (c.get("negativeEvidence") or [])
            writer.writerow({
                "regionId": c["regionId"],
                "parentRegionId": c.get("parentRegionId", c["regionId"]),
                "childRegionId": c.get("childRegionId") or "",
                "sourceImage": c["sourceImage"],
                "editionDate": c["editionDate"],
                "pageNumber": c["pageNumber"],
                "bbox": json.dumps(c["bbox"]),
                "bboxSource": c.get("bboxSource", "physical"),
                "splitStatus": c.get("splitStatus", "single"),
                "duplicateOf": c.get("duplicateOf") or "",
                "predictedStatus": c["reviewStatus"],
                "adCategory": c["adCategory"],
                "extractedTitle": first_job.get("title", ""),
                "extractedCompany": first_job.get("company") or "",
                "extractedLocation": first_job.get("location") or "",
                "contactPhone": "; ".join(first_job.get("contactPhone") or []),
                "contactEmail": "; ".join(first_job.get("contactEmail") or []),
                "titleValidationResult": c.get("titleValidationResult", "not_applicable"),
                "contactValidationResult": c.get("contactValidationResult", "missing"),
                "publicationEligible": str(c.get("publicationEligible", False)).lower(),
                "publicationExclusionReasons": "; ".join(c.get("publicationExclusionReasons") or []),
                "classificationEvidence": " | ".join(ev_parts),
                "fullOcrText": c.get("fullOcrText", c.get("ocrPreview", "")),
                "human_is_job": prev.get("human_is_job", ""),
                "human_correct_title": prev.get("human_correct_title", ""),
                "human_notes": prev.get("human_notes", ""),
            })


def run_historical_evaluation(
    fixtures_dir: Path,
    output_dir: Path,
    config: Optional[PipelineConfig] = None,
    ocr_engine: Optional[TesseractOcrEngine] = None,
    worksheet_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run offline evaluation on historical fixture pages and write JSON, MD, and worksheets."""
    cfg = config or PipelineConfig()
    engine = ocr_engine or TesseractOcrEngine(config=cfg)
    output_dir.mkdir(parents=True, exist_ok=True)

    fixture_files: List[Path] = []
    if fixtures_dir.exists() and fixtures_dir.is_dir():
        fixture_files = sorted(
            p for p in fixtures_dir.iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )

    fixtures_meta: List[Dict[str, Any]] = []
    candidates: List[Dict[str, Any]] = []
    extracted_jobs: List[Dict[str, Any]] = []
    all_duplicate_pairs: List[Dict[str, Any]] = []
    confidence_buckets: Counter[str] = Counter()
    rejection_reasons: Counter[str] = Counter()
    review_reasons: Counter[str] = Counter()
    pub_exclusion_counts: Counter[str] = Counter()
    ocr_errors: List[str] = []

    for page_idx, img_path in enumerate(fixture_files, start=1):
        img = load_image(img_path)
        h, w = img.shape[:2]
        edition_date = img_path.stem if len(img_path.stem) == 10 else "unknown"
        fixtures_meta.append({
            "filename": img_path.name,
            "editionDate": edition_date,
            "width": w,
            "height": h,
            "sha256": _sha256_file(img_path),
        })

        try:
            page_ocr = engine.ocr_image(img, psm=3, preprocess=True)
            page_heading = detect_job_section_heading(page_ocr.text)
        except Exception as exc:
            page_heading = None
            ocr_errors.append(f"{img_path.name} full-page OCR failed: {exc}")

        regions = segment_newspaper_page(img)
        raw_page_items: List[Dict[str, Any]] = []
        for reg_idx, region in enumerate(regions, start=1):
            x, y, bw, bh = region.bbox
            crop = img[y : y + bh, x : x + bw]
            base_region_id = f"{img_path.stem}-r{reg_idx:03d}"

            try:
                box_ocr = engine.ocr_image(crop, psm=6, preprocess=True)
            except Exception as exc:
                err_msg = f"{base_region_id}: OCR failed ({exc})"
                ocr_errors.append(err_msg)
                candidates.append({
                    "regionId": base_region_id,
                    "sourceImage": img_path.name,
                    "editionDate": edition_date,
                    "pageNumber": page_idx,
                    "bbox": list(region.bbox),
                    "layoutType": region.layout_type,
                    "sectionHeading": page_heading,
                    "detectionConfidence": round(region.detection_confidence, 4),
                    "ocrConfidence": 0.0,
                    "classificationConfidence": 0.0,
                    "adCategory": "ocr_error",
                    "reviewStatus": "review_required",
                    "isDuplicate": False,
                    "duplicateOf": None,
                    "duplicateRegionIds": [],
                    "ambiguousOverlap": False,
                    "multiAdAmbiguous": False,
                    "publicationEligible": False,
                    "publicationExclusionReasons": ["ocr_error"],
                    "positiveEvidence": [],
                    "negativeEvidence": [err_msg],
                    "ocrPreview": "",
                    "extractedJobs": [],
                })
                review_reasons["OCR error"] += 1
                pub_exclusion_counts["ocr_error"] += 1
                confidence_buckets[_confidence_bucket(0.0)] += 1
                continue

            if box_ocr.word_count < 4:
                continue

            sub_texts, multi_ambiguous = split_multi_ad_text(box_ocr.text)
            is_split = len(sub_texts) > 1
            for sub_i, sub_text in enumerate(sub_texts, start=1):
                rid = base_region_id if not is_split else f"{base_region_id}-s{sub_i}"
                split_status = "split_child" if is_split else ("split_ambiguous" if multi_ambiguous else "single")
                raw_page_items.append({
                    "regionId": rid,
                    "parentRegionId": base_region_id,
                    "childRegionId": rid if is_split else None,
                    "isSplitChild": is_split,
                    "bboxSource": "inherited_from_parent" if is_split else "physical",
                    "splitStatus": split_status,
                    "sourceImage": img_path.name,
                    "editionDate": edition_date,
                    "pageNumber": page_idx,
                    "bbox": list(region.bbox),
                    "layoutType": region.layout_type,
                    "detectionConfidence": round(region.detection_confidence, 4),
                    "ocrConfidence": round(box_ocr.confidence, 4),
                    "ocrText": sub_text,
                    "multiAdAmbiguous": multi_ambiguous,
                })

        deduped_items, dup_pairs = deduplicate_same_page_regions(raw_page_items)
        all_duplicate_pairs.extend(dup_pairs)

        for item in deduped_items:
            cleaned = clean_ocr_text(item["ocrText"])
            ad_heading = detect_job_section_heading(cleaned) or page_heading
            clf = classify_advertisement(
                cleaned,
                section_heading=ad_heading,
                classification_threshold=cfg.min_classification_confidence,
            )

            review_status = clf.review_status
            neg_ev = list(clf.negative_evidence)
            if (
                review_status == "confirmed"
                and (
                    item["detectionConfidence"] < cfg.min_detection_confidence
                    or clf.confidence < cfg.min_classification_confidence
                )
            ):
                review_status = "review_required"
                neg_ev.append("Below confidence threshold")

            if item.get("ambiguousOverlap") and review_status == "confirmed":
                review_status = "review_required"
                neg_ev.append("Ambiguous same-page region overlap")

            if item.get("multiAdAmbiguous") and review_status == "confirmed":
                review_status = "review_required"
                neg_ev.append("Multiple advertisements detected without reliable split boundary")

            ad = AdBlock(
                ad_id=f"ad-{item['regionId']}",
                page_number=page_idx,
                source_url=f"fixture://{img_path.name}",
                section_heading=ad_heading,
                raw_text=item["ocrText"],
                ocr_confidence=item["ocrConfidence"],
                bbox=tuple(item["bbox"]),
                ad_category=clf.ad_category,
                detection_confidence=item["detectionConfidence"],
                classification_confidence=clf.confidence,
                review_status=review_status,
                classification_reasons=clf.reasons,
            )

            job_summaries: List[Dict[str, Any]] = []
            pub_exclusions: List[str] = []
            if item.get("isDuplicate"):
                pub_exclusions.append("duplicate_region")
            if item.get("ambiguousOverlap"):
                pub_exclusions.append("ambiguous_overlap")
            if item.get("multiAdAmbiguous"):
                pub_exclusions.append("multi_ad_ambiguous")

            contact_info = validate_contacts(
                cleaned, extract_phones(cleaned), extract_emails(cleaned)
            )

            if clf.is_job or review_status in {"confirmed", "review_required"}:
                vacancies = extract_jobs_from_ad(ad, edition_date, cfg.low_confidence_threshold)
                for v in vacancies:
                    title_ok = is_reliable_title(v.title)
                    if not title_ok and review_status == "confirmed":
                        review_status = "review_required"
                        neg_ev.append(f"Unreliable job title: {v.title!r}")
                    if not title_ok and "unreliable_job_title" not in pub_exclusions:
                        pub_exclusions.append("unreliable_job_title")
                    summary = {
                        "id": v.id,
                        "title": v.title,
                        "titleReliable": title_ok,
                        "company": v.company,
                        "location": v.location,
                        "contactPhone": v.contact_phone,
                        "contactEmail": v.contact_email,
                        "salary": v.salary,
                        "extractionConfidence": round(v.extraction_confidence, 4),
                    }
                    job_summaries.append(summary)

            if review_status != "confirmed":
                pub_exclusions.append(f"status_{review_status}")
            elif not contact_info["hasValidContact"] and contact_info["contactExclusionReason"]:
                pub_exclusions.append(contact_info["contactExclusionReason"])

            pub_exclusions = list(dict.fromkeys(pub_exclusions))
            publication_eligible = (
                review_status == "confirmed"
                and not item.get("isDuplicate")
                and not item.get("ambiguousOverlap")
                and not item.get("multiAdAmbiguous")
                and contact_info["hasValidContact"]
                and any(j["titleReliable"] for j in job_summaries)
            )

            for r in pub_exclusions:
                pub_exclusion_counts[r] += 1

            if publication_eligible:
                for summary in job_summaries:
                    if summary["titleReliable"]:
                        extracted_jobs.append({
                            "sourceImage": img_path.name,
                            "editionDate": edition_date,
                            "regionId": item["regionId"],
                            "bbox": item["bbox"],
                            **summary,
                        })

            confidence_buckets[_confidence_bucket(clf.confidence)] += 1
            if review_status == "excluded":
                for r in neg_ev or clf.reasons:
                    rejection_reasons[r] += 1
            elif review_status == "review_required":
                for r in neg_ev or clf.reasons:
                    review_reasons[r] += 1

            contact_val_result = (
                "valid"
                if contact_info["hasValidContact"]
                else ("invalid" if contact_info["contactExclusionReason"] == "invalid_contact_information" else "missing")
            )
            title_val_result = (
                "not_applicable"
                if not job_summaries
                else ("valid" if any(j["titleReliable"] for j in job_summaries) else "unreliable")
            )

            candidates.append({
                "regionId": item["regionId"],
                "parentRegionId": item.get("parentRegionId", item["regionId"]),
                "childRegionId": item.get("childRegionId"),
                "isSplitChild": bool(item.get("isSplitChild", False)),
                "bboxSource": item.get("bboxSource", "physical"),
                "splitStatus": item.get("splitStatus", "single"),
                "sourceImage": img_path.name,
                "editionDate": edition_date,
                "pageNumber": page_idx,
                "bbox": item["bbox"],
                "layoutType": item["layoutType"],
                "sectionHeading": ad_heading,
                "detectionConfidence": item["detectionConfidence"],
                "ocrConfidence": item["ocrConfidence"],
                "classificationConfidence": round(clf.confidence, 4),
                "adCategory": clf.ad_category,
                "reviewStatus": review_status,
                "isDuplicate": bool(item.get("isDuplicate")),
                "duplicateOf": item.get("duplicateOf"),
                "duplicateRegionIds": item.get("duplicateRegionIds", []),
                "ambiguousOverlap": bool(item.get("ambiguousOverlap")),
                "multiAdAmbiguous": bool(item.get("multiAdAmbiguous")),
                "hasValidContact": contact_info["hasValidContact"],
                "titleValidationResult": title_val_result,
                "contactValidationResult": contact_val_result,
                "publicationEligible": publication_eligible,
                "publicationExclusionReasons": pub_exclusions,
                "positiveEvidence": clf.positive_evidence,
                "negativeEvidence": neg_ev,
                "ocrPreview": cleaned[:MAX_OCR_PREVIEW_CHARS],
                "fullOcrText": cleaned,
                "extractedJobs": job_summaries,
            })

    # Detect cross-date repeated advertisements across distinct edition dates
    fp_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for c in candidates:
        if c["isDuplicate"] or c["reviewStatus"] == "excluded":
            continue
        phones = [p for j in c["extractedJobs"] for p in j.get("contactPhone", [])]
        emails = [e for j in c["extractedJobs"] for e in j.get("contactEmail", [])]
        fp = compute_ad_fingerprint(c["ocrPreview"], phones, emails)
        fp_groups[fp].append(c)

    cross_date_repetitions: List[Dict[str, Any]] = []
    for fp, group in fp_groups.items():
        dates = sorted({c["editionDate"] for c in group})
        if len(dates) >= 2:
            cross_date_repetitions.append({
                "fingerprint": fp,
                "editionDates": dates,
                "regionIds": [c["regionId"] for c in group],
                "sampleTitle": (group[0]["extractedJobs"][0]["title"] if group[0]["extractedJobs"] else ""),
            })

    confirmed_list = [c for c in candidates if c["reviewStatus"] == "confirmed" and not c["isDuplicate"]]
    review_list = [c for c in candidates if c["reviewStatus"] == "review_required" and not c["isDuplicate"]]
    excluded_list = [c for c in candidates if c["reviewStatus"] == "excluded" and not c["isDuplicate"]]
    duplicate_list = [c for c in candidates if c["isDuplicate"]]
    publishable_candidates = [c for c in candidates if c["publicationEligible"]]

    ws_out_path = output_dir / "ground-truth-worksheet.json"
    existing_ws_entries: List[Dict[str, Any]] = []
    if worksheet_path and worksheet_path.exists():
        existing_ws_entries = json.loads(worksheet_path.read_text(encoding="utf-8")).get("candidates", [])
    elif ws_out_path.exists():
        try:
            existing_ws_entries = json.loads(ws_out_path.read_text(encoding="utf-8")).get("candidates", [])
        except (OSError, json.JSONDecodeError):
            existing_ws_entries = []

    existing_labels = {e.get("regionId"): e.get("human_label") for e in existing_ws_entries if e.get("regionId")}
    worksheet_candidates = [
        {
            "regionId": c["regionId"],
            "sourceImage": c["sourceImage"],
            "editionDate": c["editionDate"],
            "pageNumber": c["pageNumber"],
            "bbox": c["bbox"],
            "ocrPreview": c["ocrPreview"],
            "classifierPrediction": c["reviewStatus"],
            "human_label": existing_labels.get(c["regionId"], None),
            "allowed_labels": ["genuine_job", "non_job", "ambiguous"],
        }
        for c in candidates
    ]

    metrics = compute_metrics_from_worksheet(candidates, worksheet_candidates)
    ambiguous_overlaps_count = sum(1 for c in candidates if c["ambiguousOverlap"])
    original_detected_regions = len({c.get("parentRegionId", c["regionId"]) for c in candidates})
    additional_split_regions = len(candidates) - original_detected_regions

    confirmed_exclusion_counts: Counter[str] = Counter()
    for c in confirmed_list:
        for r in c.get("publicationExclusionReasons", []):
            confirmed_exclusion_counts[r] += 1

    report = {
        "evaluatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "classifierVersion": CLASSIFIER_VERSION,
        "gitCommitSha": _get_git_commit_sha(fixtures_dir.parent),
        "fixturesDir": str(fixtures_dir),
        "fixtures": fixtures_meta,
        "summary": {
            "pagesProcessed": len(fixture_files),
            "originalDetectedRegions": original_detected_regions,
            "additionalSplitRegions": additional_split_regions,
            "regionsDetected": len(candidates),
            "confirmedJobs": len(confirmed_list),
            "publishableJobs": len(extracted_jobs),
            "publishableAds": len(publishable_candidates),
            "reviewRequired": len(review_list),
            "rejectedNonJobs": len(excluded_list),
            "samePageDuplicatesSuppressed": len(duplicate_list),
            "ambiguousOverlaps": ambiguous_overlaps_count,
            "confirmedMissingContactExclusions": confirmed_exclusion_counts["missing_contact_information"],
            "confirmedInvalidContactExclusions": confirmed_exclusion_counts["invalid_contact_information"],
            "confirmedUnreliableTitleExclusions": confirmed_exclusion_counts["unreliable_job_title"],
            "missingContactExclusions": pub_exclusion_counts["missing_contact_information"],
            "invalidContactExclusions": pub_exclusion_counts["invalid_contact_information"],
            "titleExtractionFailures": pub_exclusion_counts["unreliable_job_title"],
            "crossDateRepetitions": len(cross_date_repetitions),
            "extractedJobRecords": len(extracted_jobs),
            "ocrErrors": len(ocr_errors),
        },
        "confidenceDistribution": dict(sorted(confidence_buckets.items())),
        "commonRejectionReasons": rejection_reasons.most_common(10),
        "commonReviewReasons": review_reasons.most_common(10),
        "confirmedExclusionCounts": dict(confirmed_exclusion_counts),
        "publicationExclusionCounts": dict(pub_exclusion_counts),
        "groundTruthMetrics": metrics,
        "duplicatePairs": all_duplicate_pairs,
        "crossDateRepetitions": cross_date_repetitions,
        "confirmedCandidates": confirmed_list,
        "reviewRequiredCandidates": review_list,
        "excludedCandidates": excluded_list,
        "duplicateCandidates": duplicate_list,
        "allCandidates": candidates,
        "ocrErrors": ocr_errors,
    }

    (output_dir / "historical-evaluation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    ws_out_path.write_text(
        json.dumps(
            {
                "instructions": "Set human_label to 'genuine_job', 'non_job', or 'ambiguous'. Leave null if unlabelled.",
                "candidates": worksheet_candidates,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    _write_csv_worksheet(output_dir / "human-review-worksheet.csv", candidates)
    (output_dir / "historical-evaluation.md").write_text(
        _render_markdown_report(report), encoding="utf-8"
    )
    return report


def _render_markdown_report(report: Dict[str, Any]) -> str:
    s = report["summary"]
    m = report["groundTruthMetrics"]
    lines = [
        "# kāma Historical Classifier Evaluation Report",
        "",
        f"- **Evaluated At:** `{report['evaluatedAt']}`",
        f"- **Classifier Version:** `{report['classifierVersion']}`",
        f"- **Git Commit SHA:** `{report['gitCommitSha']}`",
        "",
        "## Summary (Classification, Extraction & Publication Eligibility)",
        f"- **Newspaper pages processed:** {s['pagesProcessed']}",
        f"- **Original detected physical regions:** {s['originalDetectedRegions']}",
        f"- **Additional regions created via splitting:** {s['additionalSplitRegions']}",
        f"- **Total evaluated regions:** {s['regionsDetected']}",
        f"- **Confirmed job candidates (non-duplicate):** {s['confirmedJobs']}",
        f"- **Routed to `review_required` (non-duplicate):** {s['reviewRequired']}",
        f"- **Rejected as non-jobs (non-duplicate):** {s['rejectedNonJobs']}",
        f"- **Suppressed same-page duplicates:** {s['samePageDuplicatesSuppressed']}",
        f"- **Confirmed excluded for missing contact:** {s['confirmedMissingContactExclusions']}",
        f"- **Confirmed excluded for invalid contact:** {s['confirmedInvalidContactExclusions']}",
        f"- **Confirmed excluded for unreliable title:** {s['confirmedUnreliableTitleExclusions']}",
        f"- **Final publishable job ads:** {s['publishableAds']}",
        f"- **Final publishable job records:** {s['publishableJobs']}",
        f"- **Ambiguous overlaps:** {s['ambiguousOverlaps']}",
        f"- **Cross-date repeated ads:** {s['crossDateRepetitions']}",
        f"- **OCR errors:** {s['ocrErrors']}",
        "",
        "_Note: Mutually exclusive status counts reconcile (`confirmed + review_required + rejected + duplicates == total evaluated regions`). Exclusion reason counts across all candidates may overlap when a candidate has multiple exclusion reasons._",
        "",
        "## Ground-Truth Metrics",
        f"- **Status:** {m['status']}",
    ]
    if m["status"] == "AVAILABLE":
        lines.extend([
            f"- **Precision:** {m['precision']}",
            f"- **Recall:** {m['recall']}",
            f"- **F1 Score:** {m['f1Score']}",
            f"- **TP / FP / FN / TN:** {m['truePositives']} / {m['falsePositives']} / {m['falseNegatives']} / {m['trueNegatives']}",
            f"- **Excluded ambiguous/unlabelled:** {m['excludedAmbiguousOrUnlabelled']}",
        ])
    else:
        lines.append(f"- **Note:** {m['reason']} (excluded/unlabelled: {m['excludedAmbiguousOrUnlabelled']})")

    lines.extend(["", "## Confidence Distribution"])
    for bucket, count in report["confidenceDistribution"].items():
        lines.append(f"- `{bucket}`: {count}")

    lines.extend(["", "## Common Rejection Reasons"])
    for reason, count in report["commonRejectionReasons"]:
        lines.append(f"- {reason}: {count}")

    lines.extend(["", "## Common Review Reasons"])
    for reason, count in report["commonReviewReasons"]:
        lines.append(f"- {reason}: {count}")

    lines.extend(["", f"## Cross-Date Repeated Advertisements ({len(report['crossDateRepetitions'])})"])
    for rep in report["crossDateRepetitions"]:
        lines.append(f"- `{rep['sampleTitle'] or '(untitled)'}` across `{rep['editionDates']}`: {', '.join(rep['regionIds'])}")

    lines.extend(["", f"## Confirmed Job Candidates ({len(report['confirmedCandidates'])})"])
    for c in report["confirmedCandidates"]:
        titles = ", ".join(j["title"] for j in c["extractedJobs"]) or "(none)"
        elig = "publishable" if c["publicationEligible"] else f"excluded({','.join(c['publicationExclusionReasons'])})"
        lines.append(
            f"- **{c['regionId']}** (`{c['sourceImage']}`, bbox `{c['bbox']}`, clf=`{c['classificationConfidence']}`, `{elig}`): "
            f"**{titles}** | OCR: `{c['ocrPreview'][:140].replace(chr(10), ' ')}`"
        )

    lines.extend(["", f"## Review Required Candidates ({len(report['reviewRequiredCandidates'])})"])
    for c in report["reviewRequiredCandidates"]:
        lines.append(
            f"- **{c['regionId']}** (`{c['sourceImage']}`, bbox `{c['bbox']}`, clf=`{c['classificationConfidence']}`): "
            f"reasons=`{', '.join(c['negativeEvidence'])}` | OCR: `{c['ocrPreview'][:140].replace(chr(10), ' ')}`"
        )

    lines.extend(["", f"## Suppressed Same-Page Duplicates ({len(report['duplicateCandidates'])})"])
    for c in report["duplicateCandidates"]:
        lines.append(
            f"- **{c['regionId']}** -> duplicate of **{c['duplicateOf']}** (`{c['sourceImage']}`, bbox `{c['bbox']}`): "
            f"OCR: `{c['ocrPreview'][:120].replace(chr(10), ' ')}`"
        )

    lines.extend(["", f"## Rejected Non-Job Candidates ({len(report['excludedCandidates'])})"])
    for c in report["excludedCandidates"]:
        lines.append(
            f"- **{c['regionId']}** (`{c['sourceImage']}`, `{c['adCategory']}`, bbox `{c['bbox']}`): "
            f"reasons=`{', '.join(c['negativeEvidence'])}` | OCR: `{c['ocrPreview'][:120].replace(chr(10), ' ')}`"
        )

    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run kāma historical newspaper evaluation")
    parser.add_argument(
        "--fixtures-dir",
        type=Path,
        default=Path("scraper/tests/fixtures/pages"),
        help="Directory containing historical newspaper page images",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("scraper/evaluation-results"),
        help="Directory to write evaluation JSON, Markdown, and ground-truth worksheets",
    )
    parser.add_argument(
        "--worksheet",
        type=Path,
        default=None,
        help="Optional existing ground-truth worksheet JSON to compute metrics from",
    )
    args = parser.parse_args(argv)
    report = run_historical_evaluation(
        fixtures_dir=args.fixtures_dir,
        output_dir=args.output_dir,
        worksheet_path=args.worksheet,
    )
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
