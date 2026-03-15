"""
API Routes
----------
POST /ingest            → Ingest a PDF and extract content chunks
POST /generate-quiz     → Generate quiz questions from stored chunks
GET  /quiz              → Retrieve quiz questions (filterable)
POST /submit-answer     → Submit a student answer (triggers adaptive logic)
GET  /student/{id}      → View a student's profile and progress
GET  /sources           → List all ingested source documents
GET  /health            → Health check
"""

import os
import tempfile
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import (
    get_db, SourceDocument, ContentChunk,
    QuizQuestion, StudentAnswer, StudentProfile
)
from ingestion import ingest_pdf
from quiz_generator import generate_questions_for_source
from adaptive import update_profile

router = APIRouter()


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class SubmitAnswerRequest(BaseModel):
    student_id: str
    question_id: str
    selected_answer: str


# ── POST /ingest ──────────────────────────────────────────────────────────────

@router.post("/ingest", summary="Ingest a PDF file and extract content chunks")
async def ingest(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a PDF file. The system will:
    1. Extract and clean text from each page
    2. Split content into structured chunks
    3. Persist source document and chunks to the database
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    # Save upload to a temp file
    contents = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        result = ingest_pdf(tmp_path)
    finally:
        os.unlink(tmp_path)

    src_data = result["source"]
    chunks   = result["chunks"]

    # Check for duplicate source (same filename)
    existing = db.query(SourceDocument).filter_by(filename=src_data["filename"]).first()
    if existing:
        return JSONResponse(
            status_code=200,
            content={
                "message":   "Document already ingested.",
                "source_id": existing.id,
                "chunks":    db.query(ContentChunk).filter_by(source_id=existing.id).count(),
            }
        )

    # Persist source
    doc = SourceDocument(**src_data)
    db.add(doc)

    # Persist chunks
    for c in chunks:
        db.add(ContentChunk(**c))

    db.commit()

    return {
        "message":   "Ingestion successful.",
        "source_id": src_data["id"],
        "filename":  src_data["filename"],
        "grade":     src_data["grade"],
        "subject":   src_data["subject"],
        "topic":     src_data["topic"],
        "chunks":    len(chunks),
        "sample_chunk": chunks[0] if chunks else None,
    }


# ── POST /generate-quiz ───────────────────────────────────────────────────────

@router.post("/generate-quiz", summary="Generate quiz questions for a source document")
def generate_quiz(
    source_id: str = Query(..., description="Source document ID, e.g. SRC_001"),
    max_chunks: Optional[int] = Query(None, description="Limit chunks processed (for testing)"),
    db: Session = Depends(get_db)
):
    """
    Uses Claude to generate MCQ, True/False, and Fill-in-the-blank questions
    from content chunks of the specified source document.
    """
    source = db.query(SourceDocument).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail=f"Source '{source_id}' not found.")

    chunks = db.query(ContentChunk).filter_by(source_id=source_id).all()
    if not chunks:
        raise HTTPException(status_code=404, detail="No chunks found for this source.")

    chunk_dicts = [
        {
            "id":        c.id,
            "source_id": c.source_id,
            "grade":     c.grade,
            "subject":   c.subject,
            "topic":     c.topic,
            "text":      c.text,
        }
        for c in chunks
    ]

    questions = generate_questions_for_source(chunk_dicts, max_chunks=max_chunks)

    saved = 0
    for q in questions:
        # Avoid duplicate questions (same ID)
        if not db.query(QuizQuestion).filter_by(id=q["id"]).first():
            db.add(QuizQuestion(**q))
            saved += 1

    db.commit()

    return {
        "message":            f"Generated {saved} questions for source '{source_id}'.",
        "source_id":          source_id,
        "questions_generated": saved,
        "sample_questions":   questions[:3],
    }


# ── GET /quiz ─────────────────────────────────────────────────────────────────

@router.get("/quiz", summary="Retrieve quiz questions with optional filters")
def get_quiz(
    topic:       Optional[str] = Query(None),
    difficulty:  Optional[str] = Query(None, pattern="^(easy|medium|hard)$"),
    subject:     Optional[str] = Query(None),
    grade:       Optional[int] = Query(None),
    question_type: Optional[str] = Query(None, alias="type"),
    student_id:  Optional[str] = Query(None, description="If provided, auto-selects difficulty from student profile"),
    limit:       int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """
    Returns quiz questions matching the given filters.
    If student_id is provided, difficulty is automatically selected from
    that student's adaptive profile for the matching subject.
    """
    q = db.query(QuizQuestion)

    # Auto-difficulty from student profile
    if student_id and not difficulty:
        profile = db.query(StudentProfile).filter_by(
            student_id=student_id,
            subject=subject or ""
        ).first()
        if profile:
            difficulty = profile.difficulty

    if topic:
        q = q.filter(QuizQuestion.topic.ilike(f"%{topic}%"))
    if difficulty:
        q = q.filter_by(difficulty=difficulty)
    if subject:
        q = q.filter(QuizQuestion.subject.ilike(f"%{subject}%"))
    if grade:
        q = q.filter_by(grade=grade)
    if question_type:
        q = q.filter_by(question_type=question_type)

    questions = q.limit(limit).all()

    return {
        "count": len(questions),
        "filters": {
            "topic":      topic,
            "difficulty": difficulty,
            "subject":    subject,
            "grade":      grade,
            "type":       question_type,
        },
        "questions": [
            {
                "id":             qq.id,
                "question":       qq.question,
                "type":           qq.question_type,
                "options":        qq.options,
                "difficulty":     qq.difficulty,
                "grade":          qq.grade,
                "subject":        qq.subject,
                "topic":          qq.topic,
                "source_chunk_id": qq.source_chunk_id,
            }
            for qq in questions
        ],
    }


# ── POST /submit-answer ───────────────────────────────────────────────────────

@router.post("/submit-answer", summary="Submit a student answer and update adaptive difficulty")
def submit_answer(
    body: SubmitAnswerRequest,
    db: Session = Depends(get_db)
):
    """
    Records the student's answer, evaluates correctness, and updates their
    adaptive difficulty profile for the relevant subject.
    """
    question = db.query(QuizQuestion).filter_by(id=body.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail=f"Question '{body.question_id}' not found.")

    # Normalise for comparison (strip whitespace, case-insensitive)
    is_correct = (
        body.selected_answer.strip().lower() ==
        question.answer.strip().lower()
    )

    # Save the answer
    answer_record = StudentAnswer(
        student_id=body.student_id,
        question_id=body.question_id,
        selected_answer=body.selected_answer,
        is_correct=is_correct,
    )
    db.add(answer_record)

    # Update or create adaptive profile
    profile = db.query(StudentProfile).filter_by(
        student_id=body.student_id,
        subject=question.subject or "",
    ).first()

    if not profile:
        profile = StudentProfile(
            student_id=body.student_id,
            subject=question.subject or "",
            topic=question.topic,
            difficulty="easy",
            correct_streak=0,
            total_answered=0,
            total_correct=0,
        )
        db.add(profile)
        db.flush()

    old_difficulty = profile.difficulty
    updates = update_profile(profile, is_correct)
    for key, val in updates.items():
        setattr(profile, key, val)
    profile.updated_at = datetime.utcnow()

    db.commit()

    return {
        "student_id":      body.student_id,
        "question_id":     body.question_id,
        "selected_answer": body.selected_answer,
        "correct_answer":  question.answer,
        "is_correct":      is_correct,
        "feedback":        "Correct! 🎉" if is_correct else f"Incorrect. The correct answer is '{question.answer}'.",
        "adaptive": {
            "subject":          question.subject,
            "previous_difficulty": old_difficulty,
            "current_difficulty":  profile.difficulty,
            "changed":          old_difficulty != profile.difficulty,
        },
    }


# ── GET /student/{student_id} ─────────────────────────────────────────────────

@router.get("/student/{student_id}", summary="Get a student's performance profile")
def get_student_profile(student_id: str, db: Session = Depends(get_db)):
    profiles = db.query(StudentProfile).filter_by(student_id=student_id).all()
    total_answers = db.query(StudentAnswer).filter_by(student_id=student_id).count()

    if not profiles and total_answers == 0:
        raise HTTPException(status_code=404, detail=f"No data found for student '{student_id}'.")

    return {
        "student_id":    student_id,
        "total_answered": total_answers,
        "subjects": [
            {
                "subject":       p.subject,
                "topic":         p.topic,
                "difficulty":    p.difficulty,
                "total_answered": p.total_answered,
                "total_correct": p.total_correct,
                "accuracy":      round(p.total_correct / p.total_answered * 100, 1) if p.total_answered else 0,
            }
            for p in profiles
        ],
    }


# ── GET /sources ──────────────────────────────────────────────────────────────

@router.get("/sources", summary="List all ingested source documents")
def list_sources(db: Session = Depends(get_db)):
    sources = db.query(SourceDocument).all()
    return {
        "count": len(sources),
        "sources": [
            {
                "id":          s.id,
                "filename":    s.filename,
                "grade":       s.grade,
                "subject":     s.subject,
                "topic":       s.topic,
                "page_count":  s.page_count,
                "chunks":      db.query(ContentChunk).filter_by(source_id=s.id).count(),
                "questions":   db.query(QuizQuestion).filter_by(source_id=s.id).count(),
                "ingested_at": s.ingested_at.isoformat() if s.ingested_at else None,
            }
            for s in sources
        ],
    }


# ── GET /health ───────────────────────────────────────────────────────────────

@router.get("/health", summary="Health check")
def health():
    return {"status": "ok", "service": "Quiz Engine API"}
