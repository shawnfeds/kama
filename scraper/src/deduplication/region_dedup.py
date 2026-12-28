"""Same-page duplicate region detection and multi-advertisement splitting helpers."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Set, Tuple

BOOKING_ID_LINE_RE = re.compile(r"^\s*20\d{8}\b[^\n]*$")
NEW_AD_START_RE = re.compile(
    r"^\s*(?:wanted|urgently\s+(?:required|wanted|hiring|needed)|urgent\s+requirement|hiring|looking\s+for|required|appointments|walk[-\s]?in)\b",
    re.IGNORECASE,
)
CONTACT_HINT_RE = re.compile(
    r"(?:\+91[\s-]?)?(?:0832[\s-]?\d{6,7}|\b[6-9]\d{4}[\s-]?\d{5}\b)|[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    re.IGNORECASE,
)


def _norm_tokens(text: str) -> List[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return [t for t in cleaned.split() if len(t) >= 2]


def compute_box_overlap(
    b1: Tuple[int, int, int, int],
    b2: Tuple[int, int, int, int],
) -> Dict[str, float]:
    """Compute IoU, containment (inter / min_area), and per-box overlap ratios."""
    x1, y1, w1, h1 = b1
    x2, y2, w2, h2 = b2
    area1 = float(max(1, w1 * h1))
    area2 = float(max(1, w2 * h2))
    ix1 = max(x1, x2)
    iy1 = max(y1, y2)
    ix2 = min(x1 + w1, x2 + w2)
    iy2 = min(y1 + h1, y2 + h2)
    if ix2 <= ix1 or iy2 <= iy1:
        return {
            "intersection": 0.0,
            "iou": 0.0,
            "containment": 0.0,
            "overlap1": 0.0,
            "overlap2": 0.0,
        }
    inter = float((ix2 - ix1) * (iy2 - iy1))
    union = area1 + area2 - inter
    return {
        "intersection": inter,
        "iou": inter / max(1.0, union),
        "containment": inter / min(area1, area2),
        "overlap1": inter / area1,
        "overlap2": inter / area2,
    }


def compute_text_similarity(t1: str, t2: str) -> Dict[str, float]:
    """Compute sequence similarity and smaller-set token containment between two OCR texts."""
    n1 = " ".join(_norm_tokens(t1))
    n2 = " ".join(_norm_tokens(t2))
    if not n1 or not n2:
        return {"sequence": 0.0, "tokenContainment": 0.0}
    seq = SequenceMatcher(None, n1, n2).ratio()
    s1: Set[str] = set(n1.split())
    s2: Set[str] = set(n2.split())
    tok_contain = len(s1 & s2) / float(max(1, min(len(s1), len(s2))))
    return {"sequence": round(seq, 4), "tokenContainment": round(tok_contain, 4)}


def _representative_score(region: Dict[str, Any]) -> Tuple[int, float, int]:
    """Score a region so the most complete, coherent single-ad crop wins."""
    text = (region.get("ocrText") or "").strip()
    has_contact = 1 if CONTACT_HINT_RE.search(text) else 0
    word_count = len(_norm_tokens(text))
    ocr_conf = float(region.get("ocrConfidence") or 0.0)
    # Prefer regions with contact details, then higher OCR confidence * length
    return (has_contact, round(ocr_conf * min(word_count, 80), 2), word_count)


def deduplicate_same_page_regions(
    regions: List[Dict[str, Any]],
    containment_threshold: float = 0.70,
    iou_threshold: float = 0.50,
    ambiguous_containment_min: float = 0.30,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Detect and suppress duplicate overlapping regions on the same page.

    Returns (updated_regions, duplicate_pairs) where suppressed regions have
    ``isDuplicate=True`` and ``duplicateOf=<rep_id>``, and ambiguous overlaps
    are flagged with ``ambiguousOverlap=True``.
    """
    updated = [dict(r) for r in regions]
    for r in updated:
        r.setdefault("isDuplicate", False)
        r.setdefault("duplicateOf", None)
        r.setdefault("duplicateReason", None)
        r.setdefault("duplicateRegionIds", [])
        r.setdefault("ambiguousOverlap", False)
        r.setdefault("overlapEvidence", [])

    duplicate_pairs: List[Dict[str, Any]] = []
    n = len(updated)

    # Sort indices by representative score descending so best region is kept first
    order = sorted(range(n), key=lambda idx: _representative_score(updated[idx]), reverse=True)

    for pos, i in enumerate(order):
        if updated[i]["isDuplicate"]:
            continue
        r1 = updated[i]
        b1 = r1.get("bbox")
        if not b1 or len(b1) != 4:
            continue
        page1 = r1.get("pageNumber", 1)
        t1 = r1.get("ocrText") or ""

        for j in order[pos + 1:]:
            if updated[j]["isDuplicate"]:
                continue
            r2 = updated[j]
            if r2.get("pageNumber", 1) != page1:
                continue
            b2 = r2.get("bbox")
            if not b2 or len(b2) != 4:
                continue
            t2 = r2.get("ocrText") or ""

            box_m = compute_box_overlap(tuple(b1), tuple(b2))
            cont = box_m["containment"]
            iou = box_m["iou"]
            if cont < ambiguous_containment_min and iou < iou_threshold:
                continue

            txt_m = compute_text_similarity(t1, t2)
            seq = txt_m["sequence"]
            tok_c = txt_m["tokenContainment"]

            same_parent_split = bool(
                r1.get("parentRegionId")
                and r1.get("parentRegionId") == r2.get("parentRegionId")
                and (r1.get("isSplitChild") or r2.get("isSplitChild"))
            )
            has_inherited_bbox = (
                r1.get("bboxSource") == "inherited_from_parent"
                or r2.get("bboxSource") == "inherited_from_parent"
            )

            is_clear_dup = (
                ((cont >= containment_threshold or iou >= iou_threshold) and (seq >= 0.65 or tok_c >= 0.72))
                or (cont >= 0.85 and tok_c >= 0.60)
            )
            if is_clear_dup:
                # Never suppress a sibling split child unless the OCR text itself is genuinely duplicated
                if same_parent_split and seq < 0.65 and tok_c < 0.72:
                    continue
                r2["isDuplicate"] = True
                r2["duplicateOf"] = r1["regionId"]
                r2["duplicateReason"] = "same_page_overlap_and_text_match"
                r1["duplicateRegionIds"].append(r2["regionId"])
                ev = {
                    "representativeId": r1["regionId"],
                    "duplicateId": r2["regionId"],
                    "containment": round(cont, 4),
                    "iou": round(iou, 4),
                    "textSimilarity": seq,
                    "tokenContainment": tok_c,
                    "outcome": "suppressed_duplicate",
                }
                r1["overlapEvidence"].append(ev)
                r2["overlapEvidence"].append(ev)
                duplicate_pairs.append(ev)
            elif not same_parent_split and not has_inherited_bbox and (
                cont >= containment_threshold or (cont >= ambiguous_containment_min and tok_c >= 0.45)
            ):
                # Overlapping bboxes without clear duplicate match -> mark both for review
                ev = {
                    "regionA": r1["regionId"],
                    "regionB": r2["regionId"],
                    "containment": round(cont, 4),
                    "iou": round(iou, 4),
                    "textSimilarity": seq,
                    "tokenContainment": tok_c,
                    "outcome": "ambiguous_overlap",
                }
                r1["ambiguousOverlap"] = True
                r2["ambiguousOverlap"] = True
                r1["overlapEvidence"].append(ev)
                r2["overlapEvidence"].append(ev)
                duplicate_pairs.append(ev)

    return updated, duplicate_pairs


def split_multi_ad_text(raw_text: str) -> Tuple[List[str], bool]:
    """Split an OCR block into independent ads if clear boundaries exist.

    Returns (segments, is_ambiguous_multi_ad).
    Preserves single-employer multi-role ads (numbered lists with one contact block).
    """
    lines = [ln.strip() for ln in raw_text.replace("\r\n", "\n").split("\n") if ln.strip()]
    if len(lines) < 3:
        return [raw_text], False

    segments: List[List[str]] = []
    current: List[str] = []
    seen_contact_in_current = False

    for line in lines:
        is_booking = bool(BOOKING_ID_LINE_RE.match(line))
        has_contact = bool(CONTACT_HINT_RE.search(line))
        is_new_start = bool(NEW_AD_START_RE.match(line))

        if is_booking and current:
            current.append(line)
            segments.append(current)
            current = []
            seen_contact_in_current = False
            continue

        if seen_contact_in_current and is_new_start and len(current) >= 1:
            segments.append(current)
            current = [line]
            seen_contact_in_current = has_contact
            continue

        current.append(line)
        if has_contact:
            seen_contact_in_current = True

    if current:
        segments.append(current)

    # Filter out tiny trailing fragments (e.g. a lone booking ID or 1-word artifact)
    meaningful = ["\n".join(seg) for seg in segments if len(_norm_tokens("\n".join(seg))) >= 4]
    if len(meaningful) >= 2:
        return meaningful, False

    # Check if multiple distinct booking IDs or multiple disconnected contact+role groups remain unsplit
    booking_ids = re.findall(r"\b20\d{8}\b", raw_text)
    if len(set(booking_ids)) >= 2:
        return [raw_text], True

    return [raw_text], False
