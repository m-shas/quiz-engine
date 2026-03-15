# Peblo Quiz Engine

An AI-powered backend system that ingests educational PDF content, extracts structured chunks, generates quiz questions via Groq, stores everything in a database, and serves adaptive quizzes through a REST API.

---

## Architecture Overview

```
PDF Upload
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Content Ingestion Pipeline  (ingestion.py)                     │
│  • pdfplumber extracts text page-by-page                        │
│  • Metadata inferred from filename + content (grade/subject)    │
│  • Text split into question-level chunks (~semantic segments)   │
└───────────────────────────┬─────────────────────────────────────┘
                            │  structured chunks
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  SQLite / PostgreSQL Database  (database.py)                    │
│  Tables: source_documents │ content_chunks                      │
│          quiz_questions   │ student_answers │ student_profiles  │
└───────────────────────────┬─────────────────────────────────────┘
                            │
          ┌─────────────────┴───────────────────┐
          │                                     │
          ▼                                     ▼
┌──────────────────────┐             ┌──────────────────────────┐
│  Quiz Generator      │             │  Adaptive Engine         │
│  (quiz_generator.py) │             │  (adaptive.py)           │
│  Groq LLaMA 3.3 LLM  │             │  Streak-based difficulty │
│  → MCQ / T/F / Fill  │             │  easy ↔ medium ↔ hard    │
└──────────────────────┘             └──────────────────────────┘
          │                                     │
          └─────────────────┬───────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  FastAPI REST API  (routes/api.py + main.py)                    │
│  POST /ingest          POST /generate-quiz                      │
│  GET  /quiz            POST /submit-answer                      │
│  GET  /student/{id}    GET  /sources   GET /health              │
└─────────────────────────────────────────────────────────────────┘
```

---

## Data Models

### `source_documents`
| Field | Type | Description |
|---|---|---|
| `id` | String PK | e.g. `SRC_001` |
| `filename` | String | Original PDF filename |
| `grade` | Integer | Inferred grade level |
| `subject` | String | e.g. Mathematics, Science, English |
| `topic` | String | e.g. Numbers, Counting and Shapes |
| `page_count` | Integer | Number of pages extracted |
| `ingested_at` | DateTime | Timestamp |

### `content_chunks`
| Field | Type | Description |
|---|---|---|
| `id` | String PK | e.g. `SRC_001_CH_03` |
| `source_id` | FK → source_documents | Parent document |
| `grade` | Integer | Inherited from source |
| `subject` | String | Inherited from source |
| `topic` | String | Inherited from source |
| `text` | Text | Cleaned chunk content |
| `page_num` | Integer | Page this chunk came from |
| `sequence` | Integer | Order within document |

### `quiz_questions`
| Field | Type | Description |
|---|---|---|
| `id` | String PK | e.g. `Q_01_007` |
| `source_id` | FK → source_documents | Traceable to document |
| `source_chunk_id` | FK → content_chunks | Traceable to exact chunk |
| `question` | Text | Question text |
| `question_type` | String | `MCQ` / `TrueFalse` / `FillBlank` |
| `options` | JSON | `["A. ...", "B. ..."]` (MCQ only) |
| `answer` | String | Correct answer |
| `difficulty` | String | `easy` / `medium` / `hard` |
| `grade`, `subject`, `topic` | | Denormalised for fast filtering |

### `student_answers`
| Field | Type | Description |
|---|---|---|
| `id` | Integer PK | Auto-increment |
| `student_id` | String | e.g. `S001` |
| `question_id` | FK → quiz_questions | |
| `selected_answer` | String | |
| `is_correct` | Boolean | Evaluated server-side |
| `submitted_at` | DateTime | |

### `student_profiles`
| Field | Type | Description |
|---|---|---|
| `student_id` | String | |
| `subject` | String | One profile row per subject |
| `difficulty` | String | Current adaptive level |
| `correct_streak` | Integer | Signed: +n correct, −n wrong |
| `total_answered` | Integer | |
| `total_correct` | Integer | |

---

## Adaptive Difficulty Algorithm

The engine uses a **signed streak counter** per student per subject:

```
correct_streak > 0 → consecutive correct answers
correct_streak < 0 → consecutive wrong answers

Rules:
  +3 or more correct in a row  →  difficulty goes UP   (easy → medium → hard)
  -2 or more wrong  in a row   →  difficulty goes DOWN  (hard → medium → easy)
  Otherwise                    →  difficulty unchanged
```

When `GET /quiz?student_id=S001&subject=Mathematics` is called, the server automatically injects the student's current difficulty as a filter — no client-side logic needed.

---

## Project Structure

```
quiz_engine/
├── main.py                  # FastAPI app entry point
├── database.py              # SQLAlchemy models + DB setup
├── ingestion.py             # PDF extraction + chunking pipeline
├── quiz_generator.py        # LLM quiz question generation (Groq API)
├── adaptive.py              # Adaptive difficulty logic
├── create_sample_pdfs.py    # Utility: generate sample PDFs for testing
├── demo_pipeline.py         # End-to-end demo (no server needed)
├── requirements.txt
├── .env.example
├── routes/
│   └── api.py               # All API route handlers
├── sample_pdfs/             # Sample PDFs generated for testing
│   ├── peblo_grade1_math_numbers.pdf
│   ├── peblo_grade3_science_plants_animals.pdf
│   └── peblo_grade4_english_grammar.pdf
└── sample_outputs/          # Pre-generated output files
    ├── 01_ingested_content.json
    ├── 02_generated_questions.json
    ├── 03_quiz_api_response.json
    ├── 04_submit_answer_log.json
    └── 05_db_schema.json
```

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/your-username/peblo-quiz-engine.git
cd peblo-quiz-engine
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate       # macOS / Linux
.venv\Scripts\activate          # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
GROQ_API_KEY=gsk_...
DATABASE_URL=sqlite:///./quiz_engine.db
```

> **Note:** SQLite is the default and requires no additional setup. To use PostgreSQL, install `psycopg2-binary` and update the `DATABASE_URL`.

### 5. Generate sample PDFs (first-time setup)

```bash
python create_sample_pdfs.py
```

This creates `sample_pdfs/` with three educational PDFs ready for ingestion.

---

## Running the Server

```bash
uvicorn main:app --reload --port 8000
```

Interactive API docs are available at:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

---

## Testing the Endpoints

### Health check
```bash
curl http://localhost:8000/health
```

### 1. Ingest a PDF
```bash
curl -X POST http://localhost:8000/ingest \
  -F "file=@sample_pdfs/peblo_grade1_math_numbers.pdf"
```

Expected response:
```json
{
  "message": "Ingestion successful.",
  "source_id": "SRC_001",
  "filename": "peblo_grade1_math_numbers.pdf",
  "grade": 1,
  "subject": "Mathematics",
  "topic": "Numbers, Counting and Shapes",
  "chunks": 17
}
```

### 2. Generate quiz questions
```bash
curl -X POST "http://localhost:8000/generate-quiz?source_id=SRC_001&max_chunks=3"
```

This calls the Groq API and generates 3 questions (MCQ, True/False, FillBlank) per chunk.

### 3. Retrieve quiz questions
```bash
# Filter by topic and difficulty
curl "http://localhost:8000/quiz?topic=shapes&difficulty=easy"

# Adaptive retrieval for a student
curl "http://localhost:8000/quiz?subject=Mathematics&student_id=S001"

# Filter by question type
curl "http://localhost:8000/quiz?type=MCQ&grade=1&limit=5"
```

### 4. Submit a student answer
```bash
curl -X POST http://localhost:8000/submit-answer \
  -H "Content-Type: application/json" \
  -d '{"student_id": "S001", "question_id": "Q_01_001", "selected_answer": "B"}'
```

Expected response:
```json
{
  "student_id": "S001",
  "question_id": "Q_01_001",
  "is_correct": true,
  "feedback": "Correct! 🎉",
  "adaptive": {
    "subject": "Mathematics",
    "previous_difficulty": "easy",
    "current_difficulty": "easy",
    "changed": false
  }
}
```

### 5. View student profile
```bash
curl http://localhost:8000/student/S001
```

### 6. List all ingested sources
```bash
curl http://localhost:8000/sources
```

---

## Running the Demo (no server required)

To see the full pipeline in action without starting the server:

```bash
python demo_pipeline.py
```

This runs ingestion → DB storage → mock question generation → adaptive difficulty simulation and writes all outputs to `sample_outputs/`.

---

## Sample Outputs

Pre-generated outputs are included in `sample_outputs/`:

| File | Contents |
|---|---|
| `01_ingested_content.json` | Extracted + chunked content from all 3 PDFs |
| `02_generated_questions.json` | Sample quiz questions with full traceability |
| `03_quiz_api_response.json` | Example `GET /quiz` API response |
| `04_submit_answer_log.json` | Student submission flow with adaptive changes |
| `05_db_schema.json` | Full database schema as JSON |

---

## Technology Choices

| Layer | Choice | Reason |
|---|---|---|
| **Backend framework** | FastAPI | Async, auto-docs, Pydantic validation |
| **Database** | SQLite (default) / PostgreSQL | SQLite for zero-config dev; Postgres-ready via SQLAlchemy |
| **ORM** | SQLAlchemy 2.0 | Portable, expressive, supports migrations |
| **PDF extraction** | pdfplumber + pypdf | pdfplumber for layout-aware text; pypdf for metadata |
| **LLM** | Groq (LLaMA 3.3 70B) | Free tier, fast inference, structured JSON output |
| **Config** | python-dotenv | Standard .env pattern, no secrets in code |

---

## Design Decisions

**Chunk granularity:** Content is split at the question level (numbered items) rather than by page or fixed token count. This produces small, focused chunks that map cleanly to individual quiz questions and maximise LLM answer accuracy.

**Traceability:** Every generated question carries both `source_id` and `source_chunk_id`, forming a full lineage from student answer → question → chunk → source document.

**Adaptive difficulty:** A signed streak counter (positive = correct run, negative = wrong run) avoids storing two separate counters and naturally resets when the student switches direction. Thresholds (3 correct → up, 2 wrong → down) are conservative to avoid penalising random mistakes.

**Idempotent ingestion:** Re-uploading the same filename returns the existing source ID instead of creating duplicates.

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | — | Groq API key (free at [console.groq.com/keys](https://console.groq.com/keys)) |
| `DATABASE_URL` | No | `sqlite:///./quiz_engine.db` | SQLAlchemy connection string |
