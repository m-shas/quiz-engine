"""
Content Ingestion Pipeline
--------------------------
Accepts a PDF file, extracts text, cleans it, and splits it into
structured content chunks ready for quiz generation.
"""

import re
import uuid
import pdfplumber
from pypdf import PdfReader
from pathlib import Path
from typing import List, Dict, Any


# ── Metadata inference ────────────────────────────────────────────────────────

GRADE_HINTS = {
    "grade 1": 1, "grade1": 1,
    "grade 2": 2, "grade2": 2,
    "grade 3": 3, "grade3": 3,
    "grade 4": 4, "grade4": 4,
    "grade 5": 5, "grade5": 5,
}

SUBJECT_HINTS = {
    "math":     "Mathematics",
    "english":  "English",
    "science":  "Science",
    "grammar":  "English",
    "vocabulary": "English",
    "plants":   "Science",
    "animals":  "Science",
    "numbers":  "Mathematics",
    "shapes":   "Mathematics",
}

TOPIC_HINTS = {
    "grammar":       "Grammar and Vocabulary",
    "vocabulary":    "Grammar and Vocabulary",
    "plants":        "Plants and Animals",
    "animals":       "Plants and Animals",
    "numbers":       "Numbers, Counting and Shapes",
    "counting":      "Numbers, Counting and Shapes",
    "shapes":        "Numbers, Counting and Shapes",
}


def _infer_metadata(filename: str, raw_text: str) -> Dict[str, Any]:
    """Infer grade, subject, and topic from filename and first-page content."""
    combined = (filename + " " + raw_text[:500]).lower()

    grade = next(
        (v for k, v in GRADE_HINTS.items() if k in combined),
        None
    )
    subject = next(
        (v for k, v in SUBJECT_HINTS.items() if k in combined),
        "General"
    )
    topic = next(
        (v for k, v in TOPIC_HINTS.items() if k in combined),
        subject
    )
    return {"grade": grade, "subject": subject, "topic": topic}


# ── Text extraction ────────────────────────────────────────────────────────────

def _extract_text_pdfplumber(pdf_path: str) -> List[Dict[str, Any]]:
    """Extract text page-by-page using pdfplumber (better layout preservation)."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            pages.append({"page_num": i + 1, "text": text})
    return pages


# ── Text cleaning ──────────────────────────────────────────────────────────────

def _clean_text(text: str) -> str:
    """Remove noise, normalize whitespace, strip artefacts."""
    # Remove control characters except newline/tab
    text = re.sub(r"[^\x20-\x7E\n\t]", " ", text)
    # Collapse multiple spaces
    text = re.sub(r" {2,}", " ", text)
    # Collapse 3+ newlines → 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ── Chunking ───────────────────────────────────────────────────────────────────

def _chunk_by_questions(text: str, meta: Dict) -> List[Dict[str, Any]]:
    """
    Split educational PDF content into question-level chunks.
    Each numbered question (1., 2., …) becomes its own chunk.
    Falls back to paragraph-based chunking if no numbered items found.
    """
    # Try splitting on numbered question pattern: "1.", "2.", etc.
    parts = re.split(r"(?=\n?\d+\.\s)", text)
    parts = [p.strip() for p in parts if len(p.strip()) > 20]

    if len(parts) > 1:
        return [
            {
                "text":     part,
                "sequence": idx + 1,
                **meta,
            }
            for idx, part in enumerate(parts)
        ]

    # Fallback: paragraph chunking (~300-char windows)
    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 30]
    return [
        {
            "text":     para,
            "sequence": idx + 1,
            **meta,
        }
        for idx, para in enumerate(paragraphs)
    ]


# ── Source ID generation ───────────────────────────────────────────────────────

_source_counter = 0

def _next_source_id() -> str:
    global _source_counter
    _source_counter += 1
    return f"SRC_{_source_counter:03d}"


# ── Public API ─────────────────────────────────────────────────────────────────

def ingest_pdf(pdf_path: str) -> Dict[str, Any]:
    """
    Full ingestion pipeline for a single PDF file.

    Returns
    -------
    {
        "source": { id, filename, grade, subject, topic, page_count },
        "chunks": [ { chunk_id, source_id, grade, subject, topic, text, page_num, sequence }, … ]
    }
    """
    path     = Path(pdf_path)
    filename = path.name

    # 1. Extract text
    pages    = _extract_text_pdfplumber(pdf_path)
    full_raw = "\n\n".join(p["text"] for p in pages)

    # 2. Infer metadata
    meta = _infer_metadata(filename, full_raw)

    # 3. Build source record
    source_id = _next_source_id()
    source = {
        "id":         source_id,
        "filename":   filename,
        "grade":      meta["grade"],
        "subject":    meta["subject"],
        "topic":      meta["topic"],
        "page_count": len(pages),
    }

    # 4. Chunk each page and assign IDs
    all_chunks = []
    seq_global = 1

    for page_info in pages:
        cleaned = _clean_text(page_info["text"])
        if not cleaned:
            continue

        raw_chunks = _chunk_by_questions(cleaned, meta)
        for raw in raw_chunks:
            chunk_id = f"{source_id}_CH_{seq_global:02d}"
            all_chunks.append({
                "id":        chunk_id,
                "source_id": source_id,
                "grade":     raw.get("grade"),
                "subject":   raw.get("subject"),
                "topic":     raw.get("topic"),
                "text":      raw["text"],
                "page_num":  page_info["page_num"],
                "sequence":  seq_global,
            })
            seq_global += 1

    return {"source": source, "chunks": all_chunks}
