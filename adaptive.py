"""
Adaptive Difficulty Engine
--------------------------
Adjusts quiz difficulty based on student performance using a streak-based
sliding window algorithm.

Rules
-----
- 3+ correct in a row  → move up one difficulty level
- 2+ wrong in a row    → move down one difficulty level  
- Difficulty ladder: easy → medium → hard (capped at both ends)
"""

from typing import Literal

Difficulty = Literal["easy", "medium", "hard"]

LADDER = ["easy", "medium", "hard"]


def next_difficulty(
    current: Difficulty,
    correct_streak: int,
    wrong_streak: int,
) -> Difficulty:
    """
    Pure function: given current difficulty and recent streaks, return new difficulty.
    """
    idx = LADDER.index(current)

    if correct_streak >= 3 and idx < len(LADDER) - 1:
        return LADDER[idx + 1]
    if wrong_streak >= 2 and idx > 0:
        return LADDER[idx - 1]
    return current


def update_profile(profile, is_correct: bool) -> dict:
    """
    Given a StudentProfile ORM object and whether the last answer was correct,
    return a dict of updated fields (caller applies them to the DB).
    """
    total_answered = (profile.total_answered or 0) + 1
    total_correct  = (profile.total_correct  or 0) + (1 if is_correct else 0)

    # Track consecutive streaks
    # We encode streaks as: positive = correct streak, negative = wrong streak
    raw_streak = profile.correct_streak or 0
    if is_correct:
        new_streak = max(raw_streak, 0) + 1
    else:
        new_streak = min(raw_streak, 0) - 1

    correct_streak = max(new_streak, 0)
    wrong_streak   = abs(min(new_streak, 0))

    new_difficulty = next_difficulty(
        profile.difficulty or "easy",
        correct_streak,
        wrong_streak,
    )

    return {
        "difficulty":     new_difficulty,
        "correct_streak": new_streak,
        "total_answered": total_answered,
        "total_correct":  total_correct,
    }
