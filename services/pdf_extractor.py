"""
Resume Text Extraction & Section Parser for ResumeRank.

Supports:
- PDF (.pdf): PyMuPDF (pymupdf) -> pdfplumber -> pypdf
- Word (.docx): python-docx
- Plain text (.txt): UTF-8 / Latin-1

If a PDF appears scanned / image-based:
- When GEMINI_API_KEY is configured, automatically runs Gemini Vision OCR
  on up to 3 rendered pages.
- Otherwise, flags `is_scanned = True` with a clear OCR warning instead of
  pretending extraction succeeded.
"""

import base64
import os
import re
from typing import Dict, List, Optional, Tuple

import requests

# Keywords that indicate the start of common resume sections.
SECTION_PATTERNS: Dict[str, List[str]] = {
    "Contact Information": [
        "contact", "contact info", "contact information", "personal details",
    ],
    "Professional Summary": [
        "summary", "professional summary", "profile", "objective",
        "career objective", "about me", "executive summary",
    ],
    "Education": [
        "education", "academic background", "academics", "qualifications",
    ],
    "Technical Skills": [
        "skills", "technical skills", "core competencies", "technologies",
        "tech stack", "tools & technologies", "programming languages",
    ],
    "Work Experience": [
        "experience", "work experience", "employment", "employment history",
        "professional experience", "career history", "internships", "internship",
    ],
    "Projects": [
        "projects", "academic projects", "personal projects", "key projects",
        "selected projects", "project experience",
    ],
    "Certifications": [
        "certifications", "certificates", "licenses", "licenses & certifications",
        "courses", "training", "credentials",
    ],
}


def _extract_with_pymupdf(file_path: str) -> Tuple[str, int]:
    import pymupdf

    parts = []
    with pymupdf.open(file_path) as doc:
        page_count = len(doc)
        for page in doc:
            parts.append(page.get_text("text") or "")
    return "\n".join(parts), page_count


def _extract_with_pdfplumber(file_path: str) -> Tuple[str, int]:
    import pdfplumber

    parts = []
    with pdfplumber.open(file_path) as pdf:
        page_count = len(pdf.pages)
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts), page_count


def _extract_with_pypdf(file_path: str) -> Tuple[str, int]:
    from pypdf import PdfReader

    reader = PdfReader(file_path)
    page_count = len(reader.pages)
    parts = [(page.extract_text() or "") for page in reader.pages]
    return "\n".join(parts), page_count


def _ocr_pdf_with_gemini(
    file_path: str, api_key: str, model: str = "gemini-2.0-flash", max_pages: int = 3
) -> str:
    """Render up to `max_pages` PDF pages as PNGs and transcribe via Gemini Vision."""
    import pymupdf

    parts_payload = [
        {
            "text": (
                "Extract all visible resume text verbatim from these scanned page(s). "
                "Preserve headings and bullet line breaks. Output ONLY the extracted text."
            )
        }
    ]
    with pymupdf.open(file_path) as doc:
        for page_idx in range(min(len(doc), max_pages)):
            pix = doc[page_idx].get_pixmap(dpi=150)
            b64_img = base64.b64encode(pix.tobytes("png")).decode("ascii")
            parts_payload.append({
                "inline_data": {
                    "mime_type": "image/png",
                    "data": b64_img,
                }
            })

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    resp = requests.post(
        endpoint,
        json={"contents": [{"parts": parts_payload}]},
        timeout=35,
    )
    resp.raise_for_status()
    body = resp.json()
    return body["candidates"][0]["content"]["parts"][0]["text"].strip()


def _extract_docx(file_path: str) -> Tuple[str, int]:
    from docx import Document

    doc = Document(file_path)
    lines = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    text = "\n".join(lines)
    # Approximate page count for Word documents
    est_pages = max(1, (len(text.split()) + 449) // 450)
    return text, est_pages


def _extract_txt(file_path: str) -> Tuple[str, int]:
    with open(file_path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1", errors="ignore")
    est_pages = max(1, (len(text.split()) + 449) // 450)
    return text, est_pages


def extract_text_from_resume(
    file_path: str,
    api_key: Optional[str] = None,
    model: str = "gemini-2.0-flash",
) -> Dict:
    """Extract text and detected sections from a .pdf, .docx, or .txt resume."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".docx":
        raw_text, page_count = _extract_docx(file_path)
        cleaned = _clean_text(raw_text)
        is_scanned = sum(1 for ch in cleaned if ch.isalnum()) < 20
        return {
            "text": cleaned,
            "page_count": page_count,
            "engine": "python-docx",
            "is_scanned": is_scanned,
            "warning": "Very little text was found in this Word document." if is_scanned else "",
            "sections": parse_resume_sections(cleaned) if not is_scanned else {},
        }

    if ext == ".txt":
        raw_text, page_count = _extract_txt(file_path)
        cleaned = _clean_text(raw_text)
        is_scanned = sum(1 for ch in cleaned if ch.isalnum()) < 20
        return {
            "text": cleaned,
            "page_count": page_count,
            "engine": "plain-text",
            "is_scanned": is_scanned,
            "warning": "Very little text was found in this text file." if is_scanned else "",
            "sections": parse_resume_sections(cleaned) if not is_scanned else {},
        }

    return extract_text_from_pdf(file_path, api_key=api_key, model=model)


def extract_text_from_pdf(
    file_path: str,
    api_key: Optional[str] = None,
    model: str = "gemini-2.0-flash",
) -> Dict:
    """
    Extract text and metadata from a PDF file.

    Automatically tries Gemini Vision OCR for scanned PDFs when `api_key` is provided.
    """
    raw_text = ""
    page_count = 0
    engine = "none"
    last_error = None

    for name, extractor in (
        ("PyMuPDF", _extract_with_pymupdf),
        ("pdfplumber", _extract_with_pdfplumber),
        ("pypdf", _extract_with_pypdf),
    ):
        try:
            raw_text, page_count = extractor(file_path)
            engine = name
            break
        except ImportError:
            continue
        except Exception as exc:
            last_error = str(exc)
            continue

    if engine == "none":
        raise RuntimeError(
            "Unable to read this PDF file. Please ensure it is a valid, "
            f"unencrypted PDF. ({last_error or 'No PDF library available'})"
        )

    cleaned = _clean_text(raw_text)
    alnum_count = sum(1 for ch in cleaned if ch.isalnum())
    is_scanned = alnum_count < 50

    # Optional automatic OCR fallback via Gemini Vision
    if is_scanned and api_key:
        try:
            ocr_text = _clean_text(_ocr_pdf_with_gemini(file_path, api_key, model))
            if sum(1 for ch in ocr_text if ch.isalnum()) >= 50:
                return {
                    "text": ocr_text,
                    "page_count": page_count,
                    "engine": f"Gemini Vision OCR ({model})",
                    "is_scanned": False,
                    "warning": "",
                    "sections": parse_resume_sections(ocr_text),
                }
        except Exception:
            pass  # Fall through to honest OCR warning

    warning = ""
    if is_scanned:
        warning = (
            "This PDF appears to be scanned or image-based (very little selectable "
            "text was found). OCR (Optical Character Recognition) is required to "
            "analyze it accurately. Upload a text-based PDF/DOCX/TXT, or add "
            "GEMINI_API_KEY in .env to enable automatic Vision OCR."
        )

    sections = parse_resume_sections(cleaned) if not is_scanned else {}

    return {
        "text": cleaned,
        "page_count": page_count,
        "engine": engine,
        "is_scanned": is_scanned,
        "warning": warning,
        "sections": sections,
    }


def _clean_text(text: str) -> str:
    """Normalize whitespace and line breaks while preserving paragraph structure."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _detect_heading(line: str) -> str:
    """Return canonical section name if a line looks like a section header."""
    stripped = line.strip().strip(":-—|•*#").strip()
    if not stripped or len(stripped) > 45:
        return ""
    lower = stripped.lower()
    for canonical, aliases in SECTION_PATTERNS.items():
        if lower in aliases:
            return canonical
    return ""


def parse_resume_sections(text: str) -> Dict[str, str]:
    """
    Identify common resume sections from extracted text.

    Always attempts to capture Contact Information from the header lines
    (email, phone, LinkedIn/GitHub URLs) even if no explicit heading exists.
    """
    sections: Dict[str, List[str]] = {name: [] for name in SECTION_PATTERNS}
    current_section = None
    header_lines: List[str] = []

    for line in text.splitlines():
        heading = _detect_heading(line)
        if heading:
            current_section = heading
            continue
        if current_section is None:
            header_lines.append(line.strip())
        else:
            if line.strip():
                sections[current_section].append(line.strip())

    # Capture contact info from top of resume if no explicit Contact section found
    if not sections["Contact Information"] and header_lines:
        contact_hits = []
        for line in header_lines[:10]:
            if any(
                token in line.lower()
                for token in ("@", "linkedin", "github", "portfolio", "http", "phone", "tel")
            ) or re.search(r"\+?\d[\d\s\-()]{7,}\d", line):
                contact_hits.append(line)
        if not contact_hits:
            contact_hits = [l for l in header_lines[:3] if l]
        sections["Contact Information"] = contact_hits

    return {
        name: "\n".join(lines).strip()
        for name, lines in sections.items()
        if lines
    }
