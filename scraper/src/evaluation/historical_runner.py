"""Offline historical evaluation runner for kāma newspaper OCR, segmentation, and classification."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from classification.classifier import classify_advertisement
from config import PipelineConfig
from extraction.parser import clean_ocr_text, extract_jobs_from_ad
from models import AdBlock
from ocr.engine import TesseractOcrEngine, detect_job_section_heading
from ocr.preprocessor import load_image
from ocr.segmenter import segment_newspaper_page

logger = logging.getLogger("kama.historical_eval")

CLASSIFIER_VERSION = "1.0.0"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_OCR_PREVIEW_CHARS = 500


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
            "reason": "Awaiting human ground-truth labels in ground-truth-worksheet.json",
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


def run_historical_evaluation(
    fixtures_dir: Path,
    output_dir: Path,
    config: Optional[PipelineConfig] = None,
    ocr_engine: Optional[TesseractOcrEngine] = None,
    worksheet_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run offline evaluation on historical fixture pages and write JSON, MD, and worksheet."""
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
    confidence_buckets: Counter[str] = Counter()
    rejection_reasons: Counter[str] = Counter()
    review_reasons: Counter[str] = Counter()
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
        for reg_idx, region in enumerate(regions, start=1):
            x, y, bw, bh = region.bbox
            crop = img[y : y + bh, x : x + bw]
            region_id = f"{img_path.stem}-r{reg_idx:03d}"

            try:
                box_ocr = engine.ocr_image(crop, psm=6, preprocess=True)
            except Exception as exc:
                err_msg = f"{region_id}: OCR failed ({exc})"
                ocr_errors.append(err_msg)
                candidates.append({
                    "regionId": region_id,
                    "sourceImage": img_path.name,
                    "editionDate": edition_date,
                    "pageNumber": page_idx,
                    "bbox": list(region.bbox),
                    "layoutType": region.layout_type,
                    "detectionConfidence": round(region.detection_confidence, 4),
                    "ocrConfidence": 0.0,
                    "classificationConfidence": 0.0,
                    "adCategory": "ocr_error",
                    "reviewStatus": "review_required",
                    "positiveEvidence": [],
                    "negativeEvidence": [err_msg],
                    "ocrPreview": "",
                    "extractedJobs": [],
                })
                review_reasons["OCR error"] += 1
                confidence_buckets[_confidence_bucket(0.0)] += 1
                continue

            if box_ocr.word_count < 4:
                continue

            cleaned = clean_ocr_text(box_ocr.text)
            ad_heading = detect_job_section_heading(cleaned) or page_heading
            clf = classify_advertisement(
                cleaned,
                section_heading=ad_heading,
                classification_threshold=cfg.min_classification_confidence,
            )

            review_status = clf.review_status
            if (
                review_status == "confirmed"
                and (
                    region.detection_confidence < cfg.min_detection_confidence
                    or clf.confidence < cfg.min_classification_confidence
                )
            ):
                review_status = "review_required"

            confidence_buckets[_confidence_bucket(clf.confidence)] += 1
            if review_status == "excluded":
                for r in clf.negative_evidence or clf.reasons:
                    rejection_reasons[r] += 1
            elif review_status == "review_required":
                for r in clf.negative_evidence or clf.reasons:
                    review_reasons[r] += 1

            job_summaries: List[Dict[str, Any]] = []
            if review_status == "confirmed" and clf.is_job:
                ad = AdBlock(
                    ad_id=f"ad-{region_id}",
                    page_number=page_idx,
                    source_url=f"fixture://{img_path.name}",
                    section_heading=ad_heading,
                    raw_text=box_ocr.text,
                    ocr_confidence=box_ocr.confidence,
                    bbox=region.bbox,
                    ad_category=clf.ad_category,
                    detection_confidence=region.detection_confidence,
                    classification_confidence=clf.confidence,
                    review_status=review_status,
                    classification_reasons=clf.reasons,
                )
                vacancies = extract_jobs_from_ad(ad, edition_date, cfg.low_confidence_threshold)
                for v in vacancies:
                    summary = {
                        "id": v.id,
                        "title": v.title,
                        "company": v.company,
                        "location": v.location,
                        "contactPhone": v.contact_phone,
                        "contactEmail": v.contact_email,
                        "salary": v.salary,
                        "extractionConfidence": round(v.extraction_confidence, 4),
                    }
                    job_summaries.append(summary)
                    extracted_jobs.append({
                        "sourceImage": img_path.name,
                        "regionId": region_id,
                        "bbox": list(region.bbox),
                        **summary,
                    })

            candidates.append({
                "regionId": region_id,
                "sourceImage": img_path.name,
                "editionDate": edition_date,
                "pageNumber": page_idx,
                "bbox": list(region.bbox),
                "layoutType": region.layout_type,
                "sectionHeading": ad_heading,
                "detectionConfidence": round(region.detection_confidence, 4),
                "ocrConfidence": round(box_ocr.confidence, 4),
                "classificationConfidence": round(clf.confidence, 4),
                "adCategory": clf.ad_category,
                "reviewStatus": review_status,
                "positiveEvidence": clf.positive_evidence,
                "negativeEvidence": clf.negative_evidence,
                "ocrPreview": cleaned[:MAX_OCR_PREVIEW_CHARS],
                "extractedJobs": job_summaries,
            })

    confirmed_list = [c for c in candidates if c["reviewStatus"] == "confirmed"]
    review_list = [c for c in candidates if c["reviewStatus"] == "review_required"]
    excluded_list = [c for c in candidates if c["reviewStatus"] == "excluded"]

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

    report = {
        "evaluatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "classifierVersion": CLASSIFIER_VERSION,
        "gitCommitSha": _get_git_commit_sha(fixtures_dir.parent),
        "fixturesDir": str(fixtures_dir),
        "fixtures": fixtures_meta,
        "summary": {
            "pagesProcessed": len(fixture_files),
            "regionsDetected": len(candidates),
            "confirmedJobs": len(confirmed_list),
            "reviewRequired": len(review_list),
            "rejectedNonJobs": len(excluded_list),
            "extractedJobRecords": len(extracted_jobs),
            "ocrErrors": len(ocr_errors),
        },
        "confidenceDistribution": dict(sorted(confidence_buckets.items())),
        "commonRejectionReasons": rejection_reasons.most_common(10),
        "commonReviewReasons": review_reasons.most_common(10),
        "groundTruthMetrics": metrics,
        "confirmedCandidates": confirmed_list,
        "reviewRequiredCandidates": review_list,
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
        "## Summary",
        f"- **Newspaper pages processed:** {s['pagesProcessed']}",
        f"- **Candidate regions evaluated:** {s['regionsDetected']}",
        f"- **Confirmed job candidates:** {s['confirmedJobs']}",
        f"- **Routed to `review_required`:** {s['reviewRequired']}",
        f"- **Rejected as non-jobs:** {s['rejectedNonJobs']}",
        f"- **Extracted job records:** {s['extractedJobRecords']}",
        f"- **OCR errors:** {s['ocrErrors']}",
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

    lines.extend(["", f"## Confirmed Job Candidates ({len(report['confirmedCandidates'])})"])
    for c in report["confirmedCandidates"]:
        titles = ", ".join(j["title"] for j in c["extractedJobs"]) or "(none)"
        lines.append(
            f"- **{c['regionId']}** (`{c['sourceImage']}`, bbox `{c['bbox']}`, clf=`{c['classificationConfidence']}`): "
            f"**{titles}** | OCR: `{c['ocrPreview'][:140].replace(chr(10), ' ')}`"
        )

    lines.extend(["", f"## Review Required Candidates ({len(report['reviewRequiredCandidates'])})"])
    for c in report["reviewRequiredCandidates"]:
        lines.append(
            f"- **{c['regionId']}** (`{c['sourceImage']}`, bbox `{c['bbox']}`, clf=`{c['classificationConfidence']}`): "
            f"reasons=`{', '.join(c['negativeEvidence'])}` | OCR: `{c['ocrPreview'][:140].replace(chr(10), ' ')}`"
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
        help="Directory to write evaluation JSON, Markdown, and ground-truth worksheet",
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
