"""
Quiz Generation Engine
----------------------
Uses the Groq API (LLaMA 3.3 70B) to generate MCQ, True/False, and Fill-in-the-blank
questions from content chunks, with traceability back to the source chunk.
"""

import os
import re
import json
import time
from groq import Groq
from typing import List, Dict, Any, Optional

_client: Optional[Groq] = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. "
                "Add it to your .env file or environment."
            )
        _client = Groq(api_key=api_key)
    return _client


# ── Prompt construction ────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert educational content designer. 
Given a passage of educational text, generate quiz questions that accurately 
test student understanding. Always respond with valid JSON only — no markdown, 
no extra commentary."""

def _build_prompt(chunk_text: str, grade: int, subject: str, topic: str) -> str:
    return f"""
Generate exactly 3 quiz questions from the following educational content.
Grade level: {grade}  |  Subject: {subject}  |  Topic: {topic}

Content:
\"\"\"
{chunk_text}
\"\"\"

Rules:
- Generate exactly one question of each type: MCQ, TrueFalse, FillBlank
- Difficulty must be "easy", "medium", or "hard" (calibrate for grade {grade})
- MCQ must have exactly 4 options labeled A, B, C, D; the answer is one of: A, B, C, D
- TrueFalse answer must be exactly "True" or "False"
- FillBlank question must use ____ as the blank; answer is the missing word/phrase
- Questions must be directly answerable from the given content

Respond with a JSON array of exactly 3 objects. Each object:
{{
  "question":   "<question text>",
  "type":       "MCQ" | "TrueFalse" | "FillBlank",
  "options":    ["A. ...", "B. ...", "C. ...", "D. ..."] (MCQ only, else null),
  "answer":     "<correct answer>",
  "difficulty": "easy" | "medium" | "hard"
}}
""".strip()


# ── Response parsing ───────────────────────────────────────────────────────────

def _parse_llm_response(raw: str) -> List[Dict]:
    """Robustly extract a JSON array from LLM output."""
    # Strip markdown code fences
    raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()

    # Try direct parse
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "questions" in data:
            return data["questions"]
    except json.JSONDecodeError:
        pass

    # Find first [...] block
    match = re.search(r"\[.*\]", raw, re.DOTALL)
    if match:
        return json.loads(match.group())

    raise ValueError(f"Could not parse LLM output as JSON:\n{raw[:300]}")


# ── Validation ─────────────────────────────────────────────────────────────────

def _validate_question(q: Dict) -> bool:
    required = {"question", "type", "answer", "difficulty"}
    if not required.issubset(q.keys()):
        return False
    if q["type"] not in ("MCQ", "TrueFalse", "FillBlank"):
        return False
    if q["difficulty"] not in ("easy", "medium", "hard"):
        return False
    if q["type"] == "MCQ" and (not q.get("options") or len(q["options"]) != 4):
        return False
    if q["type"] == "TrueFalse" and q["answer"] not in ("True", "False"):
        return False
    return True


# ── ID generation ──────────────────────────────────────────────────────────────

_q_counter: Dict[str, int] = {}

def _next_question_id(source_id: str) -> str:
    _q_counter.setdefault(source_id, 0)
    _q_counter[source_id] += 1
    tag = source_id.replace("SRC_", "")
    return f"Q_{tag}_{_q_counter[source_id]:03d}"


# ── Public API ─────────────────────────────────────────────────────────────────

def generate_questions_for_chunk(
    chunk: Dict[str, Any],
    retries: int = 2
) -> List[Dict[str, Any]]:
    """
    Call the LLM to generate quiz questions for a single content chunk.
    Returns a list of enriched question dicts ready to store in the DB.
    """
    client = _get_client()
    prompt = _build_prompt(
        chunk_text=chunk["text"],
        grade=chunk.get("grade") or 1,
        subject=chunk.get("subject") or "General",
        topic=chunk.get("topic") or "General",
    )

    raw_response = ""
    for attempt in range(retries + 1):
        try:
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=1500,
                temperature=0.7,
            )
            raw_response = completion.choices[0].message.content
            break
        except Exception as e:
            if "rate_limit" in str(e).lower() and attempt < retries:
                time.sleep(2 ** attempt)
            else:
                raise

    raw_questions = _parse_llm_response(raw_response)

    enriched = []
    for q in raw_questions:
        if not _validate_question(q):
            continue
        enriched.append({
            "id":               _next_question_id(chunk["source_id"]),
            "source_id":        chunk["source_id"],
            "source_chunk_id":  chunk["id"],
            "question":         q["question"],
            "question_type":    q["type"],
            "options":          q.get("options"),
            "answer":           q["answer"],
            "difficulty":       q["difficulty"],
            "grade":            chunk.get("grade"),
            "subject":          chunk.get("subject"),
            "topic":            chunk.get("topic"),
        })

    return enriched


def generate_questions_for_source(
    chunks: List[Dict[str, Any]],
    max_chunks: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Generate questions for all (or up to max_chunks) chunks of a source document.
    Adds a short delay between API calls to respect rate limits.
    """
    selected = chunks[:max_chunks] if max_chunks else chunks
    all_questions = []

    for i, chunk in enumerate(selected):
        questions = generate_questions_for_chunk(chunk)
        all_questions.extend(questions)
        if i < len(selected) - 1:
            time.sleep(0.3)  # brief pause between calls

    return all_questions
