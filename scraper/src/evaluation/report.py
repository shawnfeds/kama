"""Local HTML visual validation report generator (separate from public website)."""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from typing import Any, Dict, List


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def generate_validation_report(data_dir: Path, output_html: Path) -> Path:
    """Build a standalone HTML report inspecting crops vs extracted fields across editions."""
    editions_dir = data_dir / "editions"
    edition_files = sorted(editions_dir.glob("*.json")) if editions_dir.exists() else []

    confirmed_cards: List[str] = []
    review_cards: List[str] = []
    excluded_cards: List[str] = []
    summary_rows: List[str] = []

    output_html.parent.mkdir(parents=True, exist_ok=True)

    for fp in edition_files:
        feed: Dict[str, Any] = json.loads(fp.read_text(encoding="utf-8"))
        pub_date = feed.get("edition", {}).get("publicationDate", fp.stem)
        metrics = feed.get("metrics", {})
        ads_by_id = {a["adId"]: a for a in feed.get("advertisements", [])}
        jobs_by_ad: Dict[str, List[Dict[str, Any]]] = {}
        for j in feed.get("jobs", []):
            jobs_by_ad.setdefault(j["adId"], []).append(j)

        summary_rows.append(
            f"<tr><td>{_esc(pub_date)}</td>"
            f"<td>{metrics.get('adsClassifiedJob', 0)}</td>"
            f"<td>{metrics.get('vacanciesExtracted', 0)}</td>"
            f"<td>{metrics.get('adsMarkedReview', 0)}</td>"
            f"<td>{metrics.get('adsExcludedNonJob', 0)}</td>"
            f"<td>{metrics.get('duplicatesIdentified', 0)}</td></tr>"
        )

        for j in feed.get("jobs", []):
            ad = ads_by_id.get(j["adId"], {})
            crop_rel = j.get("adCropRef") or ad.get("cropPath")
            crop_src = os.path.relpath(data_dir / crop_rel, output_html.parent) if crop_rel else ""
            confirmed_cards.append(_render_card(
                title=j.get("title"),
                employer=j.get("company"),
                location=j.get("location"),
                phones=", ".join(j.get("contactPhone", [])),
                emails=", ".join(j.get("contactEmail", [])),
                salary=j.get("salary"),
                pub_date=pub_date,
                page_num=j.get("pageNumber"),
                category=j.get("adCategory") or ad.get("adCategory"),
                det_conf=j.get("detectionConfidence", ad.get("detectionConfidence", 0.0)),
                clf_conf=j.get("classificationConfidence", ad.get("classificationConfidence", 0.0)),
                ext_conf=j.get("extractionConfidence", 0.0),
                review_status=j.get("reviewStatus", "confirmed"),
                raw_text=ad.get("rawText") or j.get("description", ""),
                crop_src=crop_src,
            ))

        for ad in feed.get("advertisements", []):
            status = ad.get("reviewStatus", "confirmed")
            if status == "confirmed" and ad["adId"] in jobs_by_ad:
                continue
            crop_rel = ad.get("cropPath")
            crop_src = os.path.relpath(data_dir / crop_rel, output_html.parent) if crop_rel else ""
            card_html = _render_card(
                title="(Not published as vacancy)",
                employer=None,
                location=None,
                phones="",
                emails="",
                salary=None,
                pub_date=pub_date,
                page_num=ad.get("pageNumber"),
                category=ad.get("adCategory"),
                det_conf=ad.get("detectionConfidence", 0.0),
                clf_conf=ad.get("classificationConfidence", 0.0),
                ext_conf=ad.get("extractionConfidence", 0.0),
                review_status=status,
                raw_text=ad.get("rawText") or "",
                crop_src=crop_src,
            )
            if status == "review_required":
                review_cards.append(card_html)
            else:
                excluded_cards.append(card_html)

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>kāma Local Validation Report</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 24px; background: #f5f7f6; color: #1a1f1e; }}
  h1, h2 {{ margin-top: 28px; }}
  table {{ border-collapse: collapse; background: #fff; margin-bottom: 20px; }}
  th, td {{ border: 1px solid #d5ddda; padding: 8px 12px; text-align: left; font-size: 14px; }}
  th {{ background: #eef2f0; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(460px, 1fr)); gap: 16px; }}
  .card {{ background: #fff; border: 1px solid #d5ddda; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 8px; }}
  .crop {{ max-width: 100%; max-height: 280px; object-fit: contain; border: 1px solid #ccc; border-radius: 6px; background: #fafafa; }}
  .meta {{ font-size: 13px; color: #445; line-height: 1.45; }}
  .raw {{ font-family: monospace; font-size: 12px; background: #f4f6f5; padding: 8px; border-radius: 6px; white-space: pre-wrap; max-height: 150px; overflow: auto; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #d5ede6; color: #0a463a; }}
</style>
</head>
<body>
  <h1>kāma — Local Pipeline Validation Report</h1>
  <table>
    <thead><tr><th>Edition Date</th><th>Confirmed Job Ads</th><th>Vacancies</th><th>Review Required</th><th>Excluded</th><th>Duplicates</th></tr></thead>
    <tbody>{''.join(summary_rows)}</tbody>
  </table>

  <h2>Confirmed Jobs ({len(confirmed_cards)})</h2>
  <div class="grid">{''.join(confirmed_cards)}</div>

  <h2>Review Required ({len(review_cards)})</h2>
  <div class="grid">{''.join(review_cards)}</div>

  <h2>Excluded Advertisements ({len(excluded_cards)})</h2>
  <div class="grid">{''.join(excluded_cards) or '<p>Excluded ads were filtered prior to feed serialization.</p>'}</div>
</body>
</html>
"""
    output_html.write_text(doc, encoding="utf-8")
    return output_html


def _render_card(
    title: Any,
    employer: Any,
    location: Any,
    phones: str,
    emails: str,
    salary: Any,
    pub_date: str,
    page_num: Any,
    category: Any,
    det_conf: float,
    clf_conf: float,
    ext_conf: float,
    review_status: str,
    raw_text: str,
    crop_src: str,
) -> str:
    img_html = (
        f'<img class="crop" src="{_esc(crop_src)}" alt="Ad crop" loading="lazy" />'
        if crop_src
        else '<div class="meta"><em>No crop image saved</em></div>'
    )
    return f"""
    <div class="card">
      {img_html}
      <div><span class="pill">{_esc(review_status)}</span> <strong>{_esc(title)}</strong></div>
      <div class="meta">
        <strong>Edition:</strong> {_esc(pub_date)} (Page {_esc(page_num)}) | <strong>Category:</strong> {_esc(category)}<br/>
        <strong>Employer:</strong> {_esc(employer or '—')} | <strong>Location:</strong> {_esc(location or '—')}<br/>
        <strong>Phone:</strong> {_esc(phones or '—')} | <strong>Email:</strong> {_esc(emails or '—')} | <strong>Salary:</strong> {_esc(salary or '—')}<br/>
        <strong>Confidences:</strong> det={det_conf:.2f}, clf={clf_conf:.2f}, ext={ext_conf:.2f}
      </div>
      <div class="raw">{_esc(raw_text)}</div>
    </div>
    """
