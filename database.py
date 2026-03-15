"""
Database models and setup using SQLAlchemy + SQLite.
Schema supports: source documents, content chunks, quiz questions, student answers.
"""

import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, String, Integer, Float,
    Text, DateTime, ForeignKey, Boolean, JSON
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./quiz_engine.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Models ────────────────────────────────────────────────────────────────────

class SourceDocument(Base):
    """Represents an ingested PDF file."""
    __tablename__ = "source_documents"

    id          = Column(String, primary_key=True)          # e.g. "SRC_001"
    filename    = Column(String, nullable=False)
    grade       = Column(Integer)
    subject     = Column(String)
    topic       = Column(String)
    page_count  = Column(Integer)
    ingested_at = Column(DateTime, default=datetime.utcnow)

    chunks    = relationship("ContentChunk",  back_populates="source", cascade="all, delete")
    questions = relationship("QuizQuestion",  back_populates="source", cascade="all, delete")


class ContentChunk(Base):
    """A cleaned, structured segment extracted from a source document."""
    __tablename__ = "content_chunks"

    id        = Column(String, primary_key=True)            # e.g. "SRC_001_CH_01"
    source_id = Column(String, ForeignKey("source_documents.id"), nullable=False)
    grade     = Column(Integer)
    subject   = Column(String)
    topic     = Column(String)
    text      = Column(Text, nullable=False)
    page_num  = Column(Integer)
    sequence  = Column(Integer)                             # order within document

    source    = relationship("SourceDocument", back_populates="chunks")
    questions = relationship("QuizQuestion",   back_populates="chunk")


class QuizQuestion(Base):
    """A generated quiz question with answer, difficulty, and traceability."""
    __tablename__ = "quiz_questions"

    id              = Column(String, primary_key=True)      # e.g. "Q_SRC001_001"
    source_id       = Column(String, ForeignKey("source_documents.id"), nullable=False)
    source_chunk_id = Column(String, ForeignKey("content_chunks.id"), nullable=False)
    question        = Column(Text, nullable=False)
    question_type   = Column(String, nullable=False)        # MCQ | TrueFalse | FillBlank
    options         = Column(JSON)                          # list of strings (MCQ only)
    answer          = Column(String, nullable=False)
    difficulty      = Column(String, nullable=False)        # easy | medium | hard
    grade           = Column(Integer)
    subject         = Column(String)
    topic           = Column(String)
    generated_at    = Column(DateTime, default=datetime.utcnow)

    source  = relationship("SourceDocument", back_populates="questions")
    chunk   = relationship("ContentChunk",   back_populates="questions")
    answers = relationship("StudentAnswer",  back_populates="question")


class StudentAnswer(Base):
    """A student's submitted answer for a quiz question."""
    __tablename__ = "student_answers"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    student_id      = Column(String, nullable=False)
    question_id     = Column(String, ForeignKey("quiz_questions.id"), nullable=False)
    selected_answer = Column(String, nullable=False)
    is_correct      = Column(Boolean)
    submitted_at    = Column(DateTime, default=datetime.utcnow)

    question = relationship("QuizQuestion", back_populates="answers")


class StudentProfile(Base):
    """Tracks each student's adaptive difficulty level per subject/topic."""
    __tablename__ = "student_profiles"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    student_id     = Column(String, nullable=False)
    subject        = Column(String, nullable=False)
    topic          = Column(String)
    difficulty     = Column(String, default="easy")         # easy | medium | hard
    correct_streak = Column(Integer, default=0)
    total_answered = Column(Integer, default=0)
    total_correct  = Column(Integer, default=0)
    updated_at     = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── Helpers ───────────────────────────────────────────────────────────────────

def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
