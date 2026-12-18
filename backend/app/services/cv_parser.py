import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Dict, Optional


SKIP_HEADINGS = {
    "resume",
    "curriculum vitae",
    "cv",
    "bio data",
    "biodata",
    "profile",
    "personal details",
    "contact",
    "contact details",
    "summary",
    "professional summary",
    "confidential",
}

QUALIFICATION_TOKENS = [
    "CFA", "CA", "MBA", "PGDM", "FRM", "CPA", "CS", "LLB",
    "B.Tech", "B.E", "M.Tech", "B.Com", "M.Com", "BBA", "NISM",
]


def extract_text_from_bytes(file_bytes: bytes, filename: str) -> str:
    """Extract raw text from an uploaded PDF, DOCX, or TXT CV file."""
    ext = os.path.splitext(filename.lower())[1]

    if ext == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(file_bytes))
            pages_text = []
            for page in reader.pages:
                txt = page.extract_text() or ""
                if txt.strip():
                    pages_text.append(txt)
            return "\n".join(pages_text)
        except Exception as e:
            print(f"PDF extraction warning for {filename}: {e}", flush=True)
            return ""

    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if "word/document.xml" in zf.namelist():
                    xml_content = zf.read("word/document.xml")
                    tree = ET.fromstring(xml_content)
                    paragraphs = []
                    for elem in tree.iter():
                        if elem.tag.endswith("}p"):
                            texts = [t.text for t in elem.iter() if t.tag.endswith("}t") and t.text]
                            if texts:
                                paragraphs.append("".join(texts))
                    return "\n".join(paragraphs)
        except Exception as e:
            print(f"DOCX extraction warning for {filename}: {e}", flush=True)
            return ""

    if ext in (".txt", ".md", ".csv"):
        return file_bytes.decode("utf-8", errors="ignore")

    return ""


def _extract_email(text: str) -> Optional[str]:
    match = re.search(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b", text)
    return match.group(0).strip() if match else None


def _extract_phone(text: str) -> Optional[str]:
    # Match international or Indian mobile/landline formats without capturing year ranges
    candidates = re.findall(r"(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{2,5}\)?[\s.\-]?)?\d{4,5}[\s.\-]?\d{4,5}", text)
    for raw in candidates:
        cleaned = raw.strip()
        # Reject date ranges like 2020 - 2024 or 01-04-2023
        if re.search(r"\b(19|20)\d{2}\s*[-–/]\s*(19|20)\d{2}\b", cleaned):
            continue
        digits = re.sub(r"\D", "", cleaned)
        if 10 <= len(digits) <= 13:
            return cleaned
    return None


def _looks_like_name(line: str) -> bool:
    clean = re.sub(r"\s+", " ", line).strip(" :|-•*")
    if not clean or len(clean) < 3 or len(clean) > 55:
        return False
    lower = clean.lower()
    if lower in SKIP_HEADINGS:
        return False
    if any(tok in lower for tok in ("@", "http", "www.", "linkedin", "github", "gmail", "email", "phone", "mobile", "address", "objective", "experience", "education", "skills")):
        return False
    if any(ch.isdigit() for ch in clean):
        return False
    words = clean.split()
    if not (1 <= len(words) <= 4):
        return False
    # Most words should be alphabetic (allowing initials like R. or titles like Mr.)
    alpha_words = [w for w in words if re.match(r"^[A-Za-z][A-Za-z.'\-]*$", w)]
    return len(alpha_words) == len(words)


def _extract_name(text: str, email: Optional[str], filename: str) -> str:
    # 1. Explicit label like "Name: Neha Joshi"
    label_match = re.search(r"(?im)^(?:candidate\s+)?name\s*[:\-]\s*([A-Za-z][A-Za-z .'\-]{2,50})$", text)
    if label_match:
        candidate_name = re.sub(r"\s+", " ", label_match.group(1)).strip()
        if _looks_like_name(candidate_name):
            return candidate_name

    # 2. First clean line in top section of CV
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines[:15]:
        # Handle pipes like "Neha Joshi | Mumbai | +91..."
        first_segment = re.split(r"[|•·]", line)[0].strip()
        if _looks_like_name(first_segment):
            return first_segment.title() if first_segment.isupper() else first_segment

    # 3. Fallback from email local part
    if email:
        local = email.split("@")[0]
        parts = [p for p in re.split(r"[._\-]+", local) if p and not p.isdigit()]
        if parts:
            return " ".join(p.capitalize() for p in parts[:3])

    # 4. Fallback from filename
    stem = os.path.splitext(os.path.basename(filename))[0]
    cleaned_stem = re.sub(r"(?i)\b(resume|cv|curriculum|vitae|updated|final|profile)\b", " ", stem)
    cleaned_stem = re.sub(r"[_\-\d]+", " ", cleaned_stem).strip()
    if cleaned_stem:
        return " ".join(w.capitalize() for w in cleaned_stem.split()[:4])

    return "Unnamed Candidate"


def _extract_compensation(text: str) -> Optional[str]:
    patterns = [
        r"(?i)(?:expected\s+(?:ctc|compensation|salary)|ectc|current\s+ctc|ctc)\s*[:\-]?\s*([₹RsINR\s]*\d+(?:\.\d+)?(?:\s*[-–to]+\s*\d+(?:\.\d+)?)?\s*(?:LPA|Lakhs?|Cr|Crores?|K|INR)?)",
        r"(?i)\b(\d{1,3}(?:\.\d+)?\s*(?:LPA|Lakhs?\s*p\.?a\.?))\b",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            val = re.sub(r"\s+", " ", m.group(1)).strip(" :,-.")
            if val and any(ch.isdigit() for ch in val):
                return val
    return None


def _build_remarks(text: str) -> Optional[str]:
    parts = []
    # Years of experience
    exp_match = re.search(r"(?i)\b(\d{1,2}\+?\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp\.?)?)\b", text)
    if exp_match:
        parts.append(f"Exp: {re.sub(r'\\s+', ' ', exp_match.group(1)).strip()}")

    # Qualifications
    found_quals = []
    for q in QUALIFICATION_TOKENS:
        if re.search(rf"(?<!\w){re.escape(q)}(?!\w)", text, flags=re.IGNORECASE):
            found_quals.append(q)
    if found_quals:
        parts.append("Qualifications: " + ", ".join(found_quals[:5]))

    # LinkedIn URL
    li_match = re.search(r"(?i)(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9\-_%]+", text)
    if li_match:
        parts.append(f"LinkedIn: {li_match.group(0)}")

    # Compact summary fallback if nothing specific found
    if not parts:
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if len(ln.strip()) > 20]
        if lines:
            parts.append(lines[0][:180])

    return " | ".join(parts) if parts else None


def parse_cv_details(file_bytes: bytes, filename: str) -> Dict[str, Optional[str]]:
    """Parse candidate fields from uploaded CV bytes."""
    text = extract_text_from_bytes(file_bytes, filename)
    email = _extract_email(text) if text else None
    phone = _extract_phone(text) if text else None
    full_name = _extract_name(text or "", email, filename)
    expected_compensation = _extract_compensation(text) if text else None
    remarks = _build_remarks(text) if text else None
    preview = re.sub(r"\s+", " ", text).strip()[:280] if text else None

    return {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "expected_compensation": expected_compensation,
        "remarks": remarks,
        "extracted_text_preview": preview,
    }
