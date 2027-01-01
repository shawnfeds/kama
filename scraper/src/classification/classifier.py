"""Stage A: Explainable advertisement classifier distinguishing jobs from non-job classifieds."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from config import AMBIGUOUS_SECTION_HEADINGS, CATEGORY_KEYWORDS, MIN_CLASSIFICATION_CONFIDENCE

PROPERTY_PATTERNS: Tuple[str, ...] = (
    r"\b[1-5]\s*bhk\b",
    r"\b(?:flat|flats|apartments?)\s+(?:for\s+(?:rent|sale)|wanted|available|in|around)\b",
    r"\bwanted\s+(?:a\s+)?(?:[1-5]\s*bhk\s+)?(?:flat|flats|fiat|apartments?|house|bungalow|villa|plot|plots|shop|shops|office\s+space|land|premises|showroom|godown|warehouse|commercial\s+space|room|rooms|accommodation)\b",
    r"\b(?:urgently\s+)?(?:wanted|required|looking\s+for)\s+(?:a\s+)?(?:rental|rented)\b",
    r"\b(?:urgently\s+)?(?:wanted|required|looking\s+for)\b[^.\n]{0,45}\b(?:flat|flats|fiat|apartments?|house|bungalow|villa|room|rooms|accommodation|pg)\b(?![^.\n]{0,20}\b(?:company|business|agency|firm|hotel|resort|management)\b)",
    r"\b(?:flat|flats|fiat|apartments?|house|bungalow|villa|room|rooms|accommodation)\s+(?:wanted|required)\b",
    r"\b(?:car|vehicle|bike|scooter)\s+(?:wanted|required)\s+(?:on|for)\s+rent\b",
    r"\b(?:rental|rented)\s+(?:flat|fiat|bungalow|room|house|villa|car|vehicle|accommodation)\b(?![^.\n]{0,20}\b(?:company|business|agency|firm)\b)",
    r"\bfor\s+(?:a\s+)?transferable\s+famil(?:y|ies|y's|y’s)\b",
    r"\b(?:wanted|required|looking\s+for)\s+(?:on|for)\s+(?:rent|lease|outright\s+purchase|sale)\b",
    r"\b(?:[fr]or\s+rent|[fr]or\s+sale|on\s+rent|to\s+let|on\s+lease|outright\s+purchase|pg\s+accommodation|paying\s+guest)\b",
    r"\b(?:sq\.?\s*m(?:t|trs?)?|sq\.?\s*ft|square\s+feet|square\s+metres|square\s+meter)\b",
    r"\b(?:real\s+estate|realtors|prime\s+properties|godowns?)\b",
    r"\b(?:farm\s+house\s+plots?|settlement\s+land|agricultural\s+land|orchards?|rera\s+registered|unfurnished|furnished)\b",
    r"\b(?:plot|plots|land|bungalow|villa|penthouse|row\s+house|shops?)\s+(?:for|at|in|with)\b",
    r"\bground\s+floor\s+shops?\b",
)

MATRIMONIAL_PATTERNS: Tuple[str, ...] = (
    r"\b(?:bride|groom|bridegroom)\s+(?:wanted|required)\b",
    r"\b(?:wanted\s+(?:bride|groom|alliance|match))\b",
    r"\b(?:matrimonial|seeking\s+alliance|marriage\s+alliance|manglik|horoscope)\b",
    r"\b(?:divorcee|widower|never\s+married|well\s+settled\s+(?:boy|girl|son|daughter))\b",
    r"\b(?:caste\s+no\s+bar|g?rc\s+boy|g?rc\s+girl|goan\s+catholic\s+(?:boy|girl)|hindu\s+(?:boy|girl))\b",
    r"\b(?:boy|girl)\s+\d{2}\s*[-\s]*yrs?\b",
    r"\bfor\s+a\s+pretty\s+girl\b",
)

SERVICE_PATTERNS: Tuple[str, ...] = (
    r"\b(?:pest\s+control|packers\s+(?:and|&)\s+movers|home\s+tuitions?|tuition\s+classes)\b",
    r"\b(?:astrologer|astrology|tarot|numerology|vastu|palmistry)\b",
    r"\b(?:ac\s+repair|fridge\s+repair|washing\s+machine\s+repair|plumbing\s+service|waterproofing)\b",
    r"\b(?:taxi\s+service|car\s+rental|self\s+drive|catering\s+services?|cleaning\s+services?)\b",
    r"\b(?:personal\s+loan|home\s+loan|mortgage\s+loan|spa\s+&\s+massage|liaisoning|swimming\s+pool)\b",
    r"\b(?:annual\s+maintenance|amc)\b",
)

BUSINESS_PATTERNS: Tuple[str, ...] = (
    r"\b(?:franchise|dealership|distributorship|super\s+stockist|working\s+capital|project\s+loan)\b",
    r"\b(?:e-?tender|tender\s+notice|public\s+notice|auction\s+notice|loss\s+of\s+document)\b",
    r"\b(?:change\s+of\s+name|partnership\s+deed|inviting\s+bids|sealed\s+tenders)\b",
    r"\b(?:car\s+for\s+sale|bike\s+for\s+sale|scooter\s+for\s+sale|vehicle\s+for\s+sale|second\s+hand|used\s+cars?|single\s+owner|first\s+owner|km\s+run|kms?\s+driven|showroom\s+condition|mint\s+condition)\b",
    r"\b(?:model\s+20\d{2}|20\d{2}\s+model)\b.*\b(?:km|owner|insurance|petrol|diesel|cng|automatic|manual)\b",
    r"\b(?:sale\s+of\s+sofa|recliners|wardrobes|dining\s+tables?|teakwood)\b",
    r"\b(?:readers\s+are\s+recommended|herald\s+group\s+does\s+not\s+vouch)\b",
)

GENERAL_NEWS_PATTERNS: Tuple[str, ...] = (
    r"\b(?:panaji|panjim|margao|mapusa|vasco|poriem|ponda|new\s+delhi|mumbai)\s*:\s*(?:the|a|an|in|on|police|chief|state|over|at\s+least|according|amid)\b",
    r"\b(?:pti,|chief\s+minister|high\s+court|legislative\s+assembly|police\s+inspector|press\s+release|fir\s+lodged)\b",
    r"\b(?:herald\s+news\s+network|team\s+herald|herald\s+pic|staff\s+reporter|our\s+correspondent)\b",
    r"\b(?:registered\s+a\s+theft\s+case|according\s+to\s+a\s+complaint|police\s+have\s+(?:identified|registered)|bns,\s*2023)\b",
    r"\b(?:celebrates\s+christmas|festive\s+spirit|devotees|temple|brahmotsav|chief\s+guest|ceremony\s+held)\b",
    r"\b(?:editorial|opinion|commentary)\s*:|\b(?:youth\s+unemployment|economic\s+survey|cabinet\s+meeting|announced\s+on\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
    r"\b(?:announced\s+(?:a|an|that)\s+(?:recruitment|expansion|scheme|drive)|allegedly|petition|protest)\b",
)

COURSE_PROMO_PATTERNS: Tuple[str, ...] = (
    r"\b(?:admissions?\s+open|enroll\s+now|enrol\s+now|join\s+our\s+course|coaching\s+classes|training\s+institute)\b",
    r"\b(?:100%\s+job\s+(?:assistance|placement|guarantee)|placement\s+assistance|job\s+oriented\s+course)\b",
    r"\b(?:certificate\s+course|crash\s+course|batch\s+starts|register\s+for\s+(?:course|workshop|webinar))\b",
    r"\b(?:learn\s+(?:tally|python|spoken\s+english|computer)|tuition\s+for\s+(?:10th|12th|ssc|hssc))\b",
)

AGENCY_PROMO_PATTERNS: Tuple[str, ...] = (
    r"\b(?:we\s+provide\s+(?:staff|manpower|placements?|maids?|drivers?)|manpower\s+(?:supply|consultancy|solutions))\b",
    r"\b(?:staffing\s+solutions|hr\s+consultancy\s+services|employers?\s+contact\s+us|looking\s+for\s+clients)\b",
    r"\b(?:placement\s+agency|recruitment\s+agency)\b",
)

STRONG_JOB_INTENT_PATTERNS: Tuple[str, ...] = (
    r"\b(?:staff\s+required|urgently\s+required|immediately\s+required|urgent\s+hiring)\b",
    r"\b[a-z]{3,20}\s+required\s+(?:for|at|in|with)\b",
    r"\b(?:walk[-\s]?in\s+interview|walk\s+in\s+interview)\b",
    r"\b(?:applications?\s+(?:are\s+)?invited|apply\s+within|apply\s+(?:with|before|by))\b",
    r"\b(?:send\s+(?:your\s+)?(?:resume|cv|biodata)|email\s+(?:your\s+)?(?:resume|cv|biodata))\b",
    r"\b(?:situations?\s+vacant|job\s+vacanc(?:y|ies)|career\s+opportunities|we\s+are\s+hiring|now\s+hiring|hiring\s+for)\b",
    r"\b(?:wanted\s+(?:experienced|qualified|female|male|freshers?|urgently)?|looking\s+for|requirement\s+for)\b",
    r"\b(?:internship|apprenticeship|trainee\s+required)\b",
)

JOB_SUPPORTING_PATTERNS: Tuple[str, ...] = (
    r"\b(?:salary|remuneration|per\s+month|p\.?m\.?|lpa|ctc)\b",
    r"\b(?:qualification|qualified|graduate|post\s*graduate|b\.?com|m\.?com|b\.?sc|b\.?e\.?|b\.?tech|mba|iti|diploma|ssc|hssc)\b",
    r"\b(?:experience|yrs?|years?|freshers?)\b",
    r"\b(?:full[-\s]?time|part[-\s]?time|shift)\b",
    r"\b(?:hr@|careers@|jobs@|recruitment@)\b",
)

# Exclude venue/place nouns from ROLE_NOUNS so property/service ads ("near school", "resort for rent") do not match as jobs
VENUE_NOUNS = {"hotel", "resort", "hospital", "clinic", "school", "college", "kitchen", "showroom", "hospitality"}

ROLE_NOUNS: Tuple[str, ...] = tuple(
    sorted(
        (
            {
                kw.strip()
                for kws in CATEGORY_KEYWORDS.values()
                for kw in kws
                if len(kw.strip()) >= 3
            }
            - VENUE_NOUNS
        )
        | {
            "accountant", "driver", "receptionist", "nurse", "teacher", "lecturer",
            "chef", "cook", "waiter", "waitress", "steward", "housekeeping", "engineer",
            "technician", "sales executive", "office assistant", "office executive",
            "office staff", "clerk", "cashier", "pharmacist", "manager", "supervisor",
            "security guard", "security", "peon", "helper", "kitchen helper",
            "data entry", "computer operator", "telecaller", "mechanic",
            "electrician", "plumber", "welder", "fitter", "intern", "apprentice",
            "trainee", "architect", "designer", "developer", "doctor", "dentist",
            "dental assistant", "nanny", "maid", "housemaid", "dishwasher",
            "barista", "beautician", "tailor", "room boy", "office boy",
            "field officer", "service advisor", "store assistant", "team member",
            "shift head", "salesman", "salesgirl", "counter sales",
            "caretaker", "helper girl", "chambermaid", "bar assistant",
            "mechanic", "mechanics", "b.pharm", "d.pharm", "couple",
        }
    )
)

UNAMBIGUOUS_JOB_HEADINGS: Tuple[str, ...] = (
    "SITUATIONS VACANT",
    "JOB VACANCIES",
    "CAREER OPPORTUNITIES",
    "STAFF REQUIRED",
    "URGENTLY REQUIRED",
    "WALK-IN INTERVIEW",
    "WALK IN INTERVIEW",
    "APPOINTMENTS",
    "RECRUITMENT",
    "EMPLOYMENT",
    "JOBS",
    "HIRING",
)


@dataclass
class ClassificationResult:
    """Output of Stage A advertisement classification."""

    ad_category: str
    is_job: bool
    confidence: float
    review_status: str  # "confirmed", "review_required", "excluded"
    reasons: List[str] = field(default_factory=list)
    positive_evidence: List[str] = field(default_factory=list)
    negative_evidence: List[str] = field(default_factory=list)


def _count_matches(text: str, patterns: Tuple[str, ...]) -> List[str]:
    hits: List[str] = []
    for pat in patterns:
        if re.search(pat, text, re.IGNORECASE):
            hits.append(pat)
    return hits


def classify_advertisement(
    text: str,
    section_heading: Optional[str] = None,
    classification_threshold: float = MIN_CLASSIFICATION_CONFIDENCE,
) -> ClassificationResult:
    """Stage A: Classify an individual advertisement as job, non-job, or uncertain/review."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if len(cleaned) < 12:
        return ClassificationResult(
            ad_category="uncertain_review",
            is_job=False,
            confidence=0.15,
            review_status="review_required",
            reasons=["Insufficient text for reliable classification"],
        )

    lowered = cleaned.lower()
    reasons: List[str] = []

    prop_hits = _count_matches(lowered, PROPERTY_PATTERNS)
    mat_hits = _count_matches(lowered, MATRIMONIAL_PATTERNS)
    svc_hits = _count_matches(lowered, SERVICE_PATTERNS)
    biz_hits = _count_matches(lowered, BUSINESS_PATTERNS)
    news_hits = _count_matches(lowered, GENERAL_NEWS_PATTERNS)
    course_hits = _count_matches(lowered, COURSE_PROMO_PATTERNS)
    agency_hits = _count_matches(lowered, AGENCY_PROMO_PATTERNS)

    intent_hits = _count_matches(lowered, STRONG_JOB_INTENT_PATTERNS)
    support_hits = _count_matches(lowered, JOB_SUPPORTING_PATTERNS)
    role_hits = [r for r in ROLE_NOUNS if re.search(r"\b" + re.escape(r) + r"s?\b", lowered)]

    positive_ev: List[str] = []
    negative_ev: List[str] = []

    # 1. Hard non-job exclusions (property/rental/accommodation-wanted, matrimonial, business/tenders, courses)
    has_explicit_hiring_cues = bool(
        re.search(
            r"\b(?:salary|remuneration|per\s+month|p\.?m\.?|resume|cv|biodata|walk[-\s]?in\s+interview|applications?\s+(?:are\s+)?invited)\b",
            lowered,
        )
    )
    is_clear_rental_tenant_notice = bool(
        re.search(r"\bfor\s+(?:a\s+)?transferable\s+famil(?:y|ies|y's|y’s)\b", lowered)
        or re.search(r"\b(?:wanted|required)\s+(?:a\s+)?(?:rental|rented)\b", lowered)
        or re.search(r"\b(?:car|vehicle|bike|scooter)\s+(?:wanted|required)\s+(?:on|for)\s+rent\b", lowered)
        or re.search(r"\b(?:flat|flats|fiat|room|rooms|bungalow|house|villa|accommodation)\b[^.\n]{0,30}\b(?:on|for)\s+rent\b", lowered)
    )
    if prop_hits and (
        (is_clear_rental_tenant_notice and not (len(intent_hits) >= 2 and role_hits))
        or not (intent_hits and role_hits)
    ):
        negative_ev.append(f"Property/rental indicators matched ({len(prop_hits)})")
        return ClassificationResult(
            ad_category="property_advertisement",
            is_job=False,
            confidence=min(0.95, 0.72 + 0.10 * len(prop_hits)),
            review_status="excluded",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )
    if prop_hits and not (len(intent_hits) >= 2 and has_explicit_hiring_cues):
        negative_ev.append("Conflicting property/rental and recruitment signals; requires review")
        return ClassificationResult(
            ad_category="uncertain_review",
            is_job=False,
            confidence=0.45,
            review_status="review_required",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    if mat_hits:
        negative_ev.append(f"Matrimonial indicators matched ({len(mat_hits)})")
        return ClassificationResult(
            ad_category="matrimonial_advertisement",
            is_job=False,
            confidence=min(0.97, 0.78 + 0.10 * len(mat_hits)),
            review_status="excluded",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    # Course / training promo ads promising job assistance, unless explicitly hiring faculty/trainers
    is_hiring_faculty = bool(intent_hits and any(r in {"teacher", "lecturer", "trainer", "faculty", "principal", "librarian", "counselor"} for r in role_hits))
    if course_hits and not is_hiring_faculty:
        negative_ev.append(f"Course/training promotion matched ({len(course_hits)}) without faculty hiring")
        return ClassificationResult(
            ad_category="business_advertisement",
            is_job=False,
            confidence=min(0.93, 0.74 + 0.08 * len(course_hits)),
            review_status="excluded",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    # Recruitment/manpower agency B2B promotion without specific open vacancies
    if agency_hits and not (intent_hits and role_hits):
        negative_ev.append(f"Recruitment/manpower agency promotion ({len(agency_hits)}) without specific vacancy")
        return ClassificationResult(
            ad_category="uncertain_review",
            is_job=False,
            confidence=0.45,
            review_status="review_required",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    if (biz_hits or (section_heading and "VEHICLES AVAILABLE" in section_heading.upper())) and not (intent_hits and role_hits):
        negative_ev.append(f"Business/tender/vehicle-sale indicators matched ({len(biz_hits)})")
        return ClassificationResult(
            ad_category="business_advertisement",
            is_job=False,
            confidence=min(0.92, 0.68 + 0.10 * max(1, len(biz_hits))),
            review_status="excluded",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    # Services are excluded unless they genuinely advertise employment
    if svc_hits and not (intent_hits and role_hits):
        negative_ev.append(f"Service advertisement indicators matched ({len(svc_hits)}) without hiring intent")
        return ClassificationResult(
            ad_category="service_advertisement",
            is_job=False,
            confidence=min(0.90, 0.68 + 0.10 * len(svc_hits)),
            review_status="excluded",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    word_count = len(cleaned.split())
    has_contact = bool(re.search(r"(@|\b\d{10}\b|\b0832[\s-]?\d{6,7}\b)", lowered))
    has_apply_instruction = bool(
        re.search(
            r"\b(?:apply\s+(?:in\s+person|within|before|by|now|to)|send\s+(?:your\s+)?(?:resume|cv|biodata)|email\s+(?:your\s+)?(?:resume|cv|biodata)|walk[-\s]?in\s+interview|contact\s*(?::|on|at)?)\b",
            lowered,
        )
    )
    is_editorial = bool(re.search(r"\b(?:editorial|opinion|commentary)\s*:", lowered))

    # Pure editorial/news commentary without direct application cues or contacts
    if ((news_hits or word_count > 180) and not intent_hits) or (
        (is_editorial or (news_hits and not has_apply_instruction and not has_contact))
    ):
        negative_ev.append("Editorial/news article structure without direct recruitment application cues")
        return ClassificationResult(
            ad_category="general_news",
            is_job=False,
            confidence=0.84 if news_hits or is_editorial else 0.70,
            review_status="excluded",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    # Short or long mixed-OCR guard: any news/editorial signal co-occurring with recruitment cues
    # indicates merged columns or uncertain boundaries -> route to review_required, never confirm.
    if news_hits or word_count > 260:
        negative_ev.append("Mixed editorial/news content detected alongside recruitment text; requires review")
        return ClassificationResult(
            ad_category="uncertain_review",
            is_job=False,
            confidence=0.45,
            review_status="review_required",
            reasons=negative_ev,
            negative_evidence=negative_ev,
        )

    # 2. Score positive job evidence
    score = 0.0
    if intent_hits:
        score += min(0.45, 0.28 + 0.10 * len(intent_hits))
        positive_ev.append(f"Hiring intent cues ({len(intent_hits)})")
    if role_hits:
        score += min(0.35, 0.24 + 0.06 * len(role_hits))
        positive_ev.append(f"Job roles matched: {', '.join(role_hits[:4])}")
    if support_hits:
        score += min(0.22, 0.08 * len(support_hits))
        positive_ev.append(f"Employment attributes ({len(support_hits)})")

    if has_contact and (role_hits or intent_hits):
        score += 0.12
        positive_ev.append("Contact details present")

    # Section heading context: ambiguous headings ("WANTED", "SERVICES") do NOT boost score
    norm_heading = (section_heading or "").strip().upper()
    if norm_heading and norm_heading.lower() not in AMBIGUOUS_SECTION_HEADINGS:
        if any(h in norm_heading for h in UNAMBIGUOUS_JOB_HEADINGS):
            score += 0.12
            positive_ev.append(f"Job section heading: {norm_heading}")

    # Penalize if "wanted" appears alone without a role or employment attributes
    if re.search(r"\bwanted\b", lowered) and not role_hits and not support_hits:
        score = min(score, 0.35)
        negative_ev.append("Ambiguous 'wanted' without clear job role or requirements")

    # Penalize severe OCR gibberish (high ratio of non-alphabetic/1-2 char noise tokens)
    tokens = cleaned.split()
    if tokens:
        noise_tokens = sum(1 for t in tokens if len(re.sub(r"[^A-Za-z0-9]", "", t)) <= 1)
        if (noise_tokens / len(tokens)) > 0.38:
            score = min(score, 0.45)
            negative_ev.append("Low OCR coherence; high symbol/noise ratio")

    confidence = round(min(0.99, max(0.0, score)), 4)
    reasons = positive_ev + negative_ev

    # Choose specific job sub-category
    if confidence >= classification_threshold and (role_hits or intent_hits):
        if re.search(r"\bwalk[-\s]?in\b", lowered):
            cat = "walk_in_interview"
        elif re.search(r"\b(?:intern|internship|apprentice|apprenticeship|trainee)\b", lowered):
            cat = "internship_apprenticeship"
        elif re.search(r"\bstaff\s+required\b", lowered):
            cat = "staff_requirement"
        elif re.search(r"\brecruitment\b", lowered):
            cat = "recruitment"
        else:
            cat = "job_vacancy"

        return ClassificationResult(
            ad_category=cat,
            is_job=True,
            confidence=confidence,
            review_status="confirmed",
            reasons=reasons,
            positive_evidence=positive_ev,
            negative_evidence=negative_ev,
        )

    if confidence >= 0.35:
        negative_ev.append("Below confirmation threshold; marked for review")
        return ClassificationResult(
            ad_category="uncertain_review",
            is_job=False,
            confidence=confidence,
            review_status="review_required",
            reasons=positive_ev + negative_ev,
            positive_evidence=positive_ev,
            negative_evidence=negative_ev,
        )

    return ClassificationResult(
        ad_category="non_job_classified",
        is_job=False,
        confidence=max(0.60, 1.0 - confidence),
        review_status="excluded",
        reasons=reasons or ["No employment indicators found"],
        positive_evidence=positive_ev,
        negative_evidence=negative_ev or ["No employment indicators found"],
    )
