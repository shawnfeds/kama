"""Structured job vacancy extraction from OCR'd newspaper advertisements."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from config import (
    CATEGORY_KEYWORDS,
    GOA_LOCATIONS,
    LOW_CONFIDENCE_THRESHOLD,
    NEWSPAPER_SOURCE,
)
from models import AdBlock, JobVacancy
from validation.validator import is_valid_email, is_valid_phone

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+91[\s-]?)?(?:0832[\s-]?\d{6,7}|\b[6-9]\d{4}[\s-]?\d{5}\b)")
SALARY_RE = re.compile(
    r"(?:\b(?:rs\.?|inr)|₹)[ \t]*\d[\d,]*(?:\.\d+)?(?![.\d])(?![ \t]*(?:lakh|lac|crore|cr)\b)(?:[ \t]*(?:-|to)[ \t]*(?:\b(?:rs\.?|inr)|₹)?[ \t]*\d[\d,]*(?:\.\d+)?)?(?:[ \t]*(?:p\.?m\.?|per[ \t]+month|per[ \t]+annum|lpa|k))?"
    r"|\b\d{2,3}k[ \t]*(?:-|to)[ \t]*\d{2,3}k\b",
    re.IGNORECASE,
)
EXPERIENCE_RE = re.compile(
    r"(?:\b\d+\s*(?:-|to)\s*\d+\s*(?:years?|yrs?)\b|\b(?:min(?:imum)?\.?\s*)?\d+\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:exp(?:erience)?)?)",
    re.IGNORECASE,
)
QUALIFICATION_RE = re.compile(
    r"\b(?:B\.?Com|M\.?Com|B\.?A\.?|M\.?A\.?|B\.?Sc|M\.?Sc|B\.?E\.?|B\.?Tech|M\.?Tech|MBA|BBA|BCA|MCA|ITI|Diploma|10th|12th|SSC|HSSC|Graduate|Post\s*Graduate|GNM|B\.?Pharm|D\.?Pharm|LLB|CA)\b[^.\n,;]{0,40}",
    re.IGNORECASE,
)
DEADLINE_RE = re.compile(
    r"(?:last\s+date|apply\s+(?:before|by|within)|deadline)\s*[:\-]?\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}|[0-9]{1,2}\s+[A-Za-z]{3,9}\s+[0-9]{4}|\d+\s+days)",
    re.IGNORECASE,
)
WALKIN_RE = re.compile(
    r"(walk[-\s]?in\s+interview[^\n]{0,140})",
    re.IGNORECASE,
)
MULTI_ROLE_LINE_RE = re.compile(
    r"^\s*(?:(?:\d+[.)]|[-•*])\s+)([A-Z][A-Za-z0-9 &/()\-]{2,60})$"
)
WANTED_PREFIX_RE = re.compile(
    r"^(?:we(?:'re|\s+re|\s+are)?\s+hiring|(?:wanted|required)\s+(?:urgently|immediately)|wanted|required|hiring|looking\s+for|"
    r"urgent(?:ly)?\s+(?:required|wanted|hiring|needed|requirement(?:\s+(?:for|of))?)|"
    r"opening(?:s)?\s+(?:for|of)|vacanc(?:y|ies)\s+(?:for|of)|applications?\s+(?:are\s+)?invited\s+for)\s*[:\-–—]?\s*",
    re.IGNORECASE,
)
DEMOGRAPHIC_PREFIX_RE = re.compile(
    r"^(?:young\s+(?:male|female|lady|ladies|boys?|girls?)|(?:male|female|m/f|lady)\s+(?:candidate\b|(?=(?:office|front|sales|accounts|tele)))|"
    r"smart\s*(?:&|and)?\s*(?:dynamic|energetic)?|freshers?)\b[\s,:\-–]*",
    re.IGNORECASE,
)
CORP_SUFFIX_RE = re.compile(
    r"\b(?:pvt\.?\s*ltd\.?|private\s+limited|ltd\.?|llp|resorts?|hotels?|hospital|school|college|enterprises|industries|associates|clinic|systems|solutions)\b",
    re.IGNORECASE,
)
GENERIC_PHRASE_TITLES = {
    "wanted", "vacancies", "appointments", "job vacancies", "recruitment", "hiring",
    "situations vacant", "vehicles available", "general vacancy", "urgent requirement",
    "urgent requirement for", "urgently required", "urgently requirement for",
    "young female", "young male", "male", "female", "freshers", "walk-in interview",
    "walk in interview", "contact", "apply now", "immediate joining",
}
GOA_LOCATION_SET = {loc.lower() for loc in GOA_LOCATIONS}


# Conservative whole-word OCR corrections for domain terms only.
# Never applied to tokens containing digits, '@', phones, salaries, or dates.
SAFE_OCR_WORD_CORRECTIONS: dict[str, str] = {
    "flela": "Field",
    "fiela": "Field",
    "oificer": "officer",
    "oiicer": "officer",
    "oifice": "Office",
    "oitice": "Office",
    "oiiice": "Office",
    "qiiice": "Office",
    "statf": "staff",
    "stait": "staff",
    "siaii": "staff",
    "otait": "staff",
    "otaii": "staff",
    "stati": "staff",
    "klichen": "Kitchen",
    "klchen": "Kitchen",
    "alichen": "Kitchen",
    "walier": "Waiter",
    "walter": "Waiter",
    "disnwasner": "Dishwasher",
    "visnwasiel": "Dishwasher",
    "wanied": "Wanted",
    "wanled": "Wanted",
    "wwanied": "Wanted",
    "hequired": "Required",
    "hequirea": "Required",
    "mequired": "Required",
    "nequired": "Required",
    "niring": "Hiring",
    "urgenily": "Urgently",
    "recepition": "Reception",
    "recepitionist": "Receptionist",
    "receptionisi": "Receptionist",
    "ranjim": "Panjim",
    "fanjim": "Panjim",
    "nlargao": "Margao",
    "tanaoorl": "Tandoor",
    "tandoorl": "Tandoor",
    "rotels": "hotels",
    "snop": "shop",
    "englisn": "English",
    "remale": "Female",
    "wale": "Male",
    "omall": "small",
    "jive-in": "live-in",
    "oales": "Sales",
    "giris": "girls",
}


def apply_safe_ocr_corrections(text: str) -> str:
    """Correct high-confidence domain OCR typos on alphabetic words without touching numbers/emails."""
    def _replace_word(match: re.Match[str]) -> str:
        word = match.group(0)
        replacement = SAFE_OCR_WORD_CORRECTIONS.get(word.lower())
        if replacement is None:
            return word
        return replacement.lower() if word.islower() else replacement

    # Only match standalone alphabetic words (never tokens adjacent to digits or '@')
    corrected = re.sub(r"(?<![0-9@._%+-])\b[A-Za-z]{4,14}\b(?![0-9@._%+-])", _replace_word, text)
    # Context-sensitive fix: "Denial Assistant/Clinic" -> "Dental Assistant/Clinic"
    corrected = re.sub(r"\bDenial\s+(Assistant|Clinic)\b", r"Dental \1", corrected, flags=re.IGNORECASE)
    return corrected


def clean_ocr_text(raw_text: str) -> str:
    """Clean safe OCR whitespace and punctuation artifacts without altering meaning."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Rejoin hyphenated word breaks across lines (e.g., "can-\ndidate" -> "candidate")
    text = re.sub(r"([A-Za-z]{2,})-\s*\n\s*([a-z]{2,})", r"\1\2", text)
    # Join email addresses wrapped across a line break after '@'
    text = re.sub(r"([a-zA-Z0-9._%+-]+)\s*@\s*\n\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", r"\1@\2", text)
    # Fix common OCR spacing around '@' in email addresses
    text = re.sub(r"([a-zA-Z0-9._%+-]+)\s*@\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", r"\1@\2", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    joined = "\n".join(line for line in lines if line)
    return apply_safe_ocr_corrections(joined)


def extract_emails(text: str) -> List[str]:
    found = [m.group(0).lower() for m in EMAIL_RE.finditer(text) if is_valid_email(m.group(0))]
    return list(dict.fromkeys(found))


def extract_phones(text: str) -> List[str]:
    phones: List[str] = []
    # Mask out 10-digit O Heraldo booking IDs (2026xxxxxx) and long digit runs (>10 digits without +91)
    for m in PHONE_RE.finditer(text):
        start, end = m.span()
        # Reject if immediately adjacent to extra digits (e.g., 11-digit OCR typo 98222907338)
        if (start > 0 and text[start - 1].isdigit()) or (end < len(text) and text[end].isdigit()):
            continue
        cleaned = re.sub(r"[\s-]+", "", m.group(0))
        if cleaned.startswith("0832"):
            normalized = cleaned
        elif cleaned.startswith("+91"):
            normalized = cleaned
        elif len(cleaned) == 10:
            normalized = f"+91{cleaned}"
        else:
            normalized = cleaned
        if is_valid_phone(normalized) and normalized not in phones:
            phones.append(normalized)
    return phones


def validate_contacts(text: str, phones: List[str], emails: List[str]) -> dict:
    """Validate extracted contacts and distinguish missing vs invalid contact info."""
    valid_phones = [p for p in phones if is_valid_phone(p)]
    valid_emails = [e for e in emails if is_valid_email(e)]
    # Detect raw digit sequences that look like attempted phone numbers but failed validation
    invalid_phone_candidates: List[str] = []
    for m in re.finditer(r"(?<!\d)(?:\+?\d[\d\s\-]{6,15}\d)(?!\d)", text):
        digits = re.sub(r"\D", "", m.group(0))
        if re.match(r"^20\d{8}$", digits) or re.match(r"^403\d{3}$", digits):
            continue
        if 8 <= len(digits) <= 13 and not is_valid_phone(digits):
            invalid_phone_candidates.append(m.group(0).strip())
    has_valid = bool(valid_phones or valid_emails)
    exclusion_reason = None
    if not has_valid:
        exclusion_reason = "invalid_contact_information" if invalid_phone_candidates else "missing_contact_information"
    return {
        "validPhones": valid_phones,
        "validEmails": valid_emails,
        "invalidPhoneCandidates": invalid_phone_candidates,
        "hasValidContact": has_valid,
        "contactExclusionReason": exclusion_reason,
    }


def extract_location(text: str) -> Optional[str]:
    """Match known Goa locations in advertisement text; never invent a location."""
    lowered = text.lower()
    for loc in GOA_LOCATIONS:
        if re.search(r"\b" + re.escape(loc.lower()) + r"\b", lowered):
            return f"{loc}, Goa" if loc.lower() != "goa" else "Goa"
    return None


def classify_category(text: str) -> str:
    lowered = text.lower()
    best_cat = "General"
    best_hits = 0
    for cat, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def extract_company(lines: List[str]) -> Optional[str]:
    """Extract employer name if explicitly present via corporate suffixes, skipping landmarks/news."""
    corp_re = re.compile(
        r"([A-Z][A-Za-z0-9 &.,'-]{2,55}\b(?:Pvt\.?\s*Ltd\.?|Private\s+Limited|Ltd\.?|LLP|Resorts|Resort|Hotels|Hotel|Hospital|School|College|Enterprises|Industries|Associates|Group|Clinic|Systems|Solutions))",
    )
    non_employer_context_re = re.compile(
        r"\b(?:near|opp\.?|opposite|behind|beside|next\s+to|complaint|lodged\s+by|stolen|police|accused|festival)\b",
        re.IGNORECASE,
    )
    for line in lines:
        if non_employer_context_re.search(line):
            continue
        match = corp_re.search(line)
        if match:
            val = match.group(1).strip(" ,-:")
            # If the match accidentally swept up leading role/ad-prefix text before "in/at/for", trim to the employer
            split_prep = re.split(r"\b(?:to\s+work\s+in|work\s+in|for|at|in|by|with)\s+(?:a\s+|an\s+|the\s+)?", val, flags=re.IGNORECASE)
            if len(split_prep) > 1 and len(split_prep[-1].strip()) >= 3:
                val = split_prep[-1].strip(" ,-:")
            if len(val) >= 3 and not WANTED_PREFIX_RE.match(val):
                return val
    return None


def extract_employment_type(text: str) -> Optional[str]:
    lowered = text.lower()
    if "part-time" in lowered or "part time" in lowered:
        return "Part-time"
    if "contract" in lowered:
        return "Contract"
    if "intern" in lowered:
        return "Internship"
    if "full-time" in lowered or "full time" in lowered:
        return "Full-time"
    return None


def _split_multi_roles(cleaned_text: str) -> List[Tuple[str, str]]:
    """Detect if an ad lists multiple distinct roles; return list of (role_title, role_context)."""
    lines = [ln.strip() for ln in cleaned_text.split("\n") if ln.strip()]
    numbered_roles: List[Tuple[int, str]] = []
    for idx, line in enumerate(lines):
        m = MULTI_ROLE_LINE_RE.match(line)
        if m:
            candidate = m.group(1).strip(" :-.")
            # Skip lines that look like qualifications or contact info
            if not EMAIL_RE.search(candidate) and not PHONE_RE.search(candidate) and len(candidate.split()) <= 6:
                numbered_roles.append((idx, candidate))

    if len(numbered_roles) >= 2:
        roles: List[Tuple[str, str]] = []
        for i, (line_idx, title) in enumerate(numbered_roles):
            next_idx = numbered_roles[i + 1][0] if i + 1 < len(numbered_roles) else len(lines)
            snippet = "\n".join(lines[line_idx:next_idx])
            roles.append((title, snippet))
        return roles

    # Single role extraction from first meaningful line
    title = _infer_single_title(lines)
    return [(title, cleaned_text)]


def is_reliable_title(title: str) -> bool:
    """Return True if title is a specific, plausible job role rather than a fallback, location, or generic phrase."""
    cleaned = title.strip(" .,-:|;")
    if len(cleaned) < 3 or len(cleaned) > 75:
        return False
    lowered = cleaned.lower()
    if lowered in GENERIC_PHRASE_TITLES or lowered in GOA_LOCATION_SET:
        return False
    if any(lowered == f"{loc}, goa" for loc in GOA_LOCATION_SET):
        return False
    if EMAIL_RE.search(cleaned) or PHONE_RE.search(cleaned):
        return False
    if "!" in cleaned:
        return False
    # Reject incomplete sentence fragments starting with prepositions or conjunctions
    if re.match(r"^(?:to|from|for|at|in|on|of|by|with|near|opp\.?|opposite|behind|next\s+to|and|or)\b", lowered):
        return False
    # Reject titles ending in dangling prepositions/conjunctions/articles or truncated clauses
    if re.search(r"\b(?:with|and|or|for|to|in|at|of|from|by|who|having|knowing|a|an|the)$", lowered):
        return False
    # Reject titles containing address/landmark, salary/benefits, or generic intro noise
    if re.search(
        r"\b(?:salary|pf|esi|rs\.?|inr|atm|railway\s+station|bus\s+stand|ktc|food\s+and\s+accommodation|"
        r"below\s+position|following\s+positions?|contact|whatsapp|email|walk[-\s]?in\s+interview|job\s+locations?|locations?|address|road|street|lane)\b",
        lowered,
    ):
        return False
    # Reject unexplained reference codes, fraction prefixes (1/2), or mixed alphanumeric IDs (Z2UZ603/4/8)
    if re.search(r"(?:^|\s)\d+/\d+(?:\s|$)", cleaned):
        return False
    for tok in re.findall(r"\b[A-Za-z0-9/]{3,}\b", cleaned):
        has_alpha = any(c.isalpha() for c in tok)
        has_digit = any(c.isdigit() for c in tok)
        if has_alpha and has_digit and not re.match(r"^(?:1st|2nd|3rd|\d+th)$", tok, re.IGNORECASE):
            return False
    # Reject large numbers (salaries, years, booking IDs) inside job titles
    if any(int(num) >= 100 for num in re.findall(r"\b\d+\b", cleaned)):
        return False
    alpha = sum(1 for ch in cleaned if ch.isalpha())
    digit = sum(1 for ch in cleaned if ch.isdigit())
    if alpha < 3 or digit > alpha:
        return False
    # Reject pure corporate names unless they also contain a clear role word
    if CORP_SUFFIX_RE.search(cleaned) and not re.search(
        r"\b(?:staff|manager|assistant|operator|driver|waiter|waitress|chef|cook|nurse|engineer|executive|clerk|accountant|receptionist|supervisor|technician|sales|helper|guard|teacher|pharmacist|candidate|intern|trainee|associate|steward)\b",
        lowered,
    ):
        return False
    return True


def _is_non_title_line(text: str) -> bool:
    upper = text.strip().upper()
    if upper in {"WANTED", "VACANCIES", "APPOINTMENTS", "JOB VACANCIES", "RECRUITMENT", "HIRING", "SITUATIONS VACANT", "VEHICLES AVAILABLE"}:
        return True
    if any(tok in upper for tok in ("SITUAT", "VACAN", "ACARI", "WACAN", "VEHICLES AVAIL")) and len(upper.split()) <= 3:
        return True
    if text.strip().lower() in GOA_LOCATION_SET:
        return True
    return False


def _is_ref_code_line(text: str) -> bool:
    stripped = text.strip()
    if re.match(r"^20\d{4}[\s/\d.,-]*$", stripped):
        return True
    # Pure alphanumeric reference/booking code without any normal 3+ letter alphabetic word
    if len(stripped) <= 24 and any(ch.isdigit() for ch in stripped):
        alpha_words = [w for w in re.findall(r"\b[A-Za-z]+\b", stripped) if len(w) >= 3]
        if not alpha_words:
            return True
    return False


def _clean_title_candidate(raw: str) -> str:
    candidate = re.sub(r"^(?:\d+(?:/\d+)?\s+|[:;\-•*|,.]+\s*)", "", raw).strip(" :-•*|,.;")
    # Strip leading mixed alphanumeric booking/reference codes (e.g. Z2UZ603/4/8, i276)
    candidate = re.sub(
        r"^(?!(?:1st|2nd|3rd|\d+th)\b)[A-Za-z0-9]*\d[A-Za-z0-9/\-]*\s+",
        "",
        candidate,
    ).strip(" :-•*|,.;")
    for _ in range(3):
        candidate = WANTED_PREFIX_RE.sub("", candidate).strip(" :-•*|,.;")
        candidate = DEMOGRAPHIC_PREFIX_RE.sub("", candidate).strip(" :-•*|,.;")
    # Cut trailing clauses that describe walk-in location, employer, address, salary, qualification, or contact
    candidate = re.split(
        r"\b(?:walk[-\s]?in\s+interview|job\s+locations?|locations?|address|venue|interview\s+at|next\s+to|opp\.?|opposite|email|e-mail|ph|phone|call|contact|mob|whatsapp|salary|minimum|min\.?|qualification|freshers|day\s+job|food\s+and)\b",
        candidate,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip(" .,-|:")
    candidate = re.split(
        r"[—–-]\s*(?:ITI|Diploma|Graduate|B\.?Com|B\.?Sc|B\.?A|SSC|HSSC)\b",
        candidate,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip(" .,-|:")
    candidate = re.split(
        r"\s+(?:(?i:to\s+work\s+(?:in|at))|to\s+[A-Z]|(?:for|near|around)\s+(?:a\s+|an\s+|the\s+)?[A-Z0-9]|for\s+(?:a|an|the)\s+|(?:in|at)\s+[A-Z]|with\s+(?i:\d|fluent|good|valid|iti|badge|hmv|lmv)|(?i:having\s+(?:knowledge|exp)))",
        candidate,
        maxsplit=1,
    )[0].strip(" .,-|:")
    candidate = re.split(
        r"\s+(?:near|around|for\s+a|for\s+an|for\s+the)\s+",
        candidate,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip(" .,-|:")
    # Normalize "a Receptionist tor" -> "Receptionist" and strip trailing "required" / dangling prepositions
    candidate = re.sub(r"^(?:a|an)\s+", "", candidate, flags=re.IGNORECASE)
    candidate = re.sub(r"\s+(?:required|wanted|tor|to|for|with|who|having)$", "", candidate, flags=re.IGNORECASE).strip(" .,-|:/")
    # If separated by " - " (e.g. "dishwasher/ kitchen helper - waiter"), replace " - " with " / " for short role lists
    if " - " in candidate and len(candidate) <= 60:
        parts = [p.strip() for p in candidate.split(" - ") if p.strip()]
        if all(len(p.split()) <= 4 for p in parts):
            candidate = " / ".join(parts)
    return candidate


def _infer_single_title(lines: List[str]) -> str:
    # Filter out pure section headers and booking/reference IDs at the top
    meaningful = [
        ln.strip() for ln in lines[:6]
        if ln.strip()
        and not _is_non_title_line(ln)
        and not _is_ref_code_line(ln)
    ]
    if not meaningful:
        return "General Vacancy"

    joined_top = " ".join(meaningful[:4])

    # 0. Handle "staff below position / following positions ...: <Role1, Role2>"
    below_pos = re.search(
        r"\b(?:below\s+positions?|following\s+positions?|following\s+vacancies)\b[^:.\n]{0,60}[.,:]+\s*([^\n]{3,90})",
        joined_top,
        re.IGNORECASE,
    )
    if below_pos:
        cand = _clean_title_candidate(below_pos.group(1))
        if is_reliable_title(cand):
            return cand

    # 1. Handle "<Employer> is hiring / needs / requires <Role>"
    hiring_clause = re.search(
        r"\b(?:is\s+hiring|are\s+hiring|hiring|needs|requires|looking\s+for)\s+([^\n.;]{3,75})",
        joined_top,
        re.IGNORECASE,
    )
    if hiring_clause:
        cand = _clean_title_candidate(hiring_clause.group(1))
        if is_reliable_title(cand):
            return cand

    # 2. Try 2-line joined header first so wrapped titles ("Pharmacy\nSales Staff", "Young Female\nFront Office Assistant") stay intact
    if len(meaningful) >= 2:
        two_line = _clean_title_candidate(f"{meaningful[0]} {meaningful[1]}")
        if is_reliable_title(two_line):
            return two_line

    # 3. Fallback line-by-line
    for line in meaningful[:4]:
        cand = _clean_title_candidate(line)
        if is_reliable_title(cand):
            return cand

    return "General Vacancy"


def extract_jobs_from_ad(
    ad: AdBlock,
    publication_date: str,
    low_conf_threshold: float = LOW_CONFIDENCE_THRESHOLD,
) -> List[JobVacancy]:
    """Extract one or more JobVacancy objects from a single AdBlock."""
    cleaned = clean_ocr_text(ad.raw_text)
    if not cleaned:
        return []

    lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
    company = extract_company(lines)
    location = extract_location(cleaned)
    shared_phones = extract_phones(cleaned)
    shared_emails = extract_emails(cleaned)
    walkin_match = WALKIN_RE.search(cleaned)
    is_walk_in = walkin_match is not None
    walk_in_details = walkin_match.group(1).strip() if walkin_match else None
    deadline_match = DEADLINE_RE.search(cleaned)
    deadline = deadline_match.group(1).strip() if deadline_match else None

    roles = _split_multi_roles(cleaned)
    vacancies: List[JobVacancy] = []

    for idx, (role_title, role_context) in enumerate(roles, start=1):
        combined_context = f"{role_context}\n{cleaned}" if len(roles) > 1 else cleaned
        salary_match = SALARY_RE.search(role_context) or (
            SALARY_RE.search(cleaned) if len(roles) == 1 else None
        )
        salary_candidate = salary_match.group(0).strip(" ,.") if salary_match else None
        salary = salary_candidate if (salary_candidate and re.search(r"\d", salary_candidate)) else None

        exp_match = EXPERIENCE_RE.search(role_context) or (
            EXPERIENCE_RE.search(cleaned) if len(roles) == 1 else None
        )
        experience = exp_match.group(0).strip() if exp_match else None

        qual_matches = QUALIFICATION_RE.findall(role_context)
        if not qual_matches and len(roles) == 1:
            qual_matches = QUALIFICATION_RE.findall(cleaned)
        qualification = ", ".join(dict.fromkeys(q.strip(" ,.;:") for q in qual_matches)) or None

        is_fresher = bool(re.search(r"\bfreshers?\b|\bno\s+experience\b", combined_context, re.IGNORECASE))
        emp_type = extract_employment_type(combined_context)
        category = classify_category(f"{role_title} {role_context}")

        # Stage B extraction confidence: combines OCR quality + extracted structured signals
        field_score = 0.0
        if role_title and role_title != "General Vacancy":
            field_score += 0.30
        if shared_phones or shared_emails:
            field_score += 0.30
        if location:
            field_score += 0.15
        if company:
            field_score += 0.10
        if qualification or experience or salary:
            field_score += 0.15
        extraction_conf = round(min(1.0, (0.5 * ad.ocr_confidence) + (0.5 * field_score)), 4)

        # Preserve full region+split suffix (e.g. "r106-s2") so split children on the same page never collide
        ad_suffix_match = re.search(r"-(r\d+(?:-s\d+)?)$", ad.ad_id)
        ad_suffix = ad_suffix_match.group(1) if ad_suffix_match else ad.ad_id.split("-")[-1]
        job_id = f"job-{publication_date}-p{ad.page_number:02d}-{ad_suffix}-{idx:02d}"
        vacancies.append(
            JobVacancy(
                id=job_id,
                ad_id=ad.ad_id,
                title=role_title,
                company=company,
                location=location,
                category=category,
                experience=experience,
                qualification=qualification,
                salary=salary,
                salary_available=salary is not None,
                employment_type=emp_type,
                is_fresher_friendly=is_fresher,
                is_walk_in=is_walk_in,
                walk_in_details=walk_in_details,
                description=role_context if len(roles) > 1 else cleaned,
                responsibilities=[],
                requirements=[r for r in (qualification, experience) if r],
                contact_phone=shared_phones,
                contact_email=shared_emails,
                application_deadline=deadline,
                publication_date=publication_date,
                newspaper_source=NEWSPAPER_SOURCE,
                page_number=ad.page_number,
                source_url=ad.source_url,
                ad_crop_ref=ad.crop_path,
                thumbnail_ref=ad.thumbnail_path,
                ocr_confidence=ad.ocr_confidence,
                is_low_confidence=ad.ocr_confidence < low_conf_threshold,
                ad_category=ad.ad_category,
                detection_confidence=ad.detection_confidence,
                classification_confidence=ad.classification_confidence,
                extraction_confidence=extraction_conf,
                review_status=ad.review_status,
                first_seen_date=ad.first_seen_date or publication_date,
                last_seen_date=ad.last_seen_date or publication_date,
                publication_dates=ad.publication_dates or [publication_date],
                occurrence_count=ad.occurrence_count,
            )
        )

    return vacancies
