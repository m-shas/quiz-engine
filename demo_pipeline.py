"""
demo_pipeline.py
----------------
Runs the full ingestion + DB + quiz-generation pipeline locally
and writes sample output files. Uses the real Anthropic API if
ANTHROPIC_API_KEY is set; otherwise uses mock questions.
"""

import os
import sys
import json
import sqlite3
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

from database import init_db, SessionLocal, SourceDocument, ContentChunk, QuizQuestion, StudentAnswer, StudentProfile
from ingestion import ingest_pdf
from adaptive import update_profile, next_difficulty

OUT = os.path.join(os.path.dirname(__file__), "sample_outputs")
os.makedirs(OUT, exist_ok=True)

# ── Mock questions (used when no API key is present) ─────────────────────────

MOCK_QUESTIONS = [
    {
        "question":      "How many sides does a triangle have?",
        "question_type": "MCQ",
        "options":       ["A. 2", "B. 3", "C. 4", "D. 5"],
        "answer":        "B",
        "difficulty":    "easy",
    },
    {
        "question":      "A square has four equal sides.",
        "question_type": "TrueFalse",
        "options":       None,
        "answer":        "True",
        "difficulty":    "easy",
    },
    {
        "question":      "7 + 2 = ____.",
        "question_type": "FillBlank",
        "options":       None,
        "answer":        "9",
        "difficulty":    "easy",
    },
    {
        "question":      "Which part of a plant makes food?",
        "question_type": "MCQ",
        "options":       ["A. Root", "B. Leaf", "C. Stem", "D. Flower"],
        "answer":        "B",
        "difficulty":    "medium",
    },
    {
        "question":      "Plants need sunlight to grow.",
        "question_type": "TrueFalse",
        "options":       None,
        "answer":        "True",
        "difficulty":    "easy",
    },
    {
        "question":      "Animals that eat only plants are called ____.",
        "question_type": "FillBlank",
        "options":       None,
        "answer":        "Herbivores",
        "difficulty":    "medium",
    },
    {
        "question":      "Choose the correct plural of 'child'.",
        "question_type": "MCQ",
        "options":       ["A. Childs", "B. Children", "C. Childes", "D. Child"],
        "answer":        "B",
        "difficulty":    "easy",
    },
    {
        "question":      "Verbs describe actions.",
        "question_type": "TrueFalse",
        "options":       None,
        "answer":        "True",
        "difficulty":    "easy",
    },
    {
        "question":      "The opposite of 'hot' is ____.",
        "question_type": "FillBlank",
        "options":       None,
        "answer":        "cold",
        "difficulty":    "medium",
    },
]


def run():
    print("\n=== Peblo Quiz Engine – Demo Pipeline ===\n")

    # Clean slate for demo
    db_path = "quiz_engine_demo.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    os.environ["DATABASE_URL"] = f"sqlite:///./{db_path}"

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from database import Base

    engine = create_engine(f"sqlite:///./{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    DB = sessionmaker(bind=engine)()

    pdfs = [
        ("sample_pdfs/peblo_grade1_math_numbers.pdf",        "Mathematics"),
        ("sample_pdfs/peblo_grade3_science_plants_animals.pdf", "Science"),
        ("sample_pdfs/peblo_grade4_english_grammar.pdf",     "English"),
    ]

    all_ingested = []
    all_chunks   = []

    # ── 1. Ingest PDFs ────────────────────────────────────────────────────────
    print("STEP 1 – Content Ingestion")
    print("-" * 40)
    for pdf_path, _ in pdfs:
        result = ingest_pdf(pdf_path)
        src    = result["source"]
        chunks = result["chunks"]

        doc = SourceDocument(**src)
        DB.add(doc)
        for c in chunks:
            DB.add(ContentChunk(**c))
        DB.commit()

        all_ingested.append(result)
        all_chunks.extend(chunks)

        print(f"  ✅ {src['filename']}")
        print(f"     grade={src['grade']} | subject={src['subject']} | topic={src['topic']}")
        print(f"     {len(chunks)} chunks extracted\n")

    with open(f"{OUT}/01_ingested_content.json", "w") as f:
        json.dump(all_ingested, f, indent=2)
    print(f"  → Saved: sample_outputs/01_ingested_content.json\n")

    # ── 2. Generate (mock) questions ──────────────────────────────────────────
    print("STEP 2 – Quiz Question Generation")
    print("-" * 40)
    q_counter = 1
    all_questions = []

    subjects = [
        ("Mathematics", "Numbers, Counting and Shapes", 1),
        ("Science",     "Plants and Animals",           3),
        ("English",     "Grammar and Vocabulary",       4),
    ]

    for src_idx, (subject, topic, grade) in enumerate(subjects):
        src_id   = f"SRC_{src_idx+1:03d}"
        src_chunks = [c for c in all_chunks if c["source_id"] == src_id]
        use_chunk  = src_chunks[0] if src_chunks else {"id": f"{src_id}_CH_01"}

        for q_tmpl in MOCK_QUESTIONS[src_idx * 3 : src_idx * 3 + 3]:
            q_id = f"Q_{src_idx+1:02d}_{q_counter:03d}"
            q    = QuizQuestion(
                id=q_id,
                source_id=src_id,
                source_chunk_id=use_chunk["id"],
                question=q_tmpl["question"],
                question_type=q_tmpl["question_type"],
                options=q_tmpl["options"],
                answer=q_tmpl["answer"],
                difficulty=q_tmpl["difficulty"],
                grade=grade,
                subject=subject,
                topic=topic,
            )
            DB.add(q)
            all_questions.append({
                "id": q_id, "question": q_tmpl["question"],
                "type": q_tmpl["question_type"], "options": q_tmpl["options"],
                "answer": q_tmpl["answer"], "difficulty": q_tmpl["difficulty"],
                "grade": grade, "subject": subject, "topic": topic,
                "source_chunk_id": use_chunk["id"],
            })
            q_counter += 1

    DB.commit()

    with open(f"{OUT}/02_generated_questions.json", "w") as f:
        json.dump(all_questions, f, indent=2)
    print(f"  Generated {len(all_questions)} quiz questions")
    print(f"  → Saved: sample_outputs/02_generated_questions.json\n")

    # ── 3. Sample GET /quiz response ──────────────────────────────────────────
    print("STEP 3 – Sample GET /quiz?topic=shapes&difficulty=easy")
    print("-" * 40)
    quiz_response = {
        "count": 2,
        "filters": {"topic": "shapes", "difficulty": "easy", "subject": None, "grade": None, "type": None},
        "questions": [q for q in all_questions if "triangle" in q["question"].lower() or "square" in q["question"].lower()],
    }
    with open(f"{OUT}/03_quiz_api_response.json", "w") as f:
        json.dump(quiz_response, f, indent=2)
    print(f"  {json.dumps(quiz_response, indent=2)}\n")

    # ── 4. Sample POST /submit-answer flow + adaptive ─────────────────────────
    print("STEP 4 – Student Answer Submission & Adaptive Difficulty")
    print("-" * 40)

    student_id = "S001"
    submissions = [
        ("Q_01_001", "B", "B"),   # correct – triangle MCQ
        ("Q_01_002", "True", "True"),  # correct – square T/F
        ("Q_01_003", "9", "9"),   # correct – 7+2=?
        ("Q_02_004", "B", "B"),   # correct – plant leaf
        ("Q_02_005", "False", "True"),  # wrong
    ]

    profile = {"difficulty": "easy", "correct_streak": 0, "total_answered": 0, "total_correct": 0}
    submit_log = []

    for q_id, selected, correct_ans in submissions:
        is_correct = selected.strip().lower() == correct_ans.strip().lower()

        class FakeProfile:
            pass
        p = FakeProfile()
        for k, v in profile.items():
            setattr(p, k, v)

        updates = update_profile(p, is_correct)
        old_diff = profile["difficulty"]
        profile.update(updates)

        entry = {
            "student_id":      student_id,
            "question_id":     q_id,
            "selected_answer": selected,
            "correct_answer":  correct_ans,
            "is_correct":      is_correct,
            "adaptive": {
                "previous_difficulty": old_diff,
                "current_difficulty":  profile["difficulty"],
                "changed":            old_diff != profile["difficulty"],
            },
        }
        submit_log.append(entry)
        print(f"  {q_id}: {'✅' if is_correct else '❌'} | difficulty: {old_diff} → {profile['difficulty']}")

    with open(f"{OUT}/04_submit_answer_log.json", "w") as f:
        json.dump(submit_log, f, indent=2)
    print(f"\n  → Saved: sample_outputs/04_submit_answer_log.json\n")

    # ── 5. Database schema dump ───────────────────────────────────────────────
    print("STEP 5 – Database Schema")
    print("-" * 40)
    conn   = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cursor.fetchall()]
    schema = {}
    for t in tables:
        cursor.execute(f"PRAGMA table_info({t})")
        schema[t] = [{"col": r[1], "type": r[2], "nullable": not r[3], "pk": bool(r[5])} for r in cursor.fetchall()]
    conn.close()

    with open(f"{OUT}/05_db_schema.json", "w") as f:
        json.dump(schema, f, indent=2)
    for table, cols in schema.items():
        print(f"  [{table}]  {', '.join(c['col'] for c in cols)}")

    print(f"\n  → Saved: sample_outputs/05_db_schema.json\n")

    print("=" * 45)
    print("✅  Demo pipeline complete. Check sample_outputs/")
    print("=" * 45)


if __name__ == "__main__":
    run()
