import unittest
from adaptive import next_difficulty, update_profile

class MockProfile:
    def __init__(self, difficulty="easy", correct_streak=0, total_answered=0, total_correct=0):
        self.difficulty = difficulty
        self.correct_streak = correct_streak
        self.total_answered = total_answered
        self.total_correct = total_correct
        self.subject = "Mathematics"
        self.topic = "Counting"

class TestAdaptiveEngine(unittest.TestCase):
    def test_next_difficulty_ladder(self):
        # Streak-up tests
        self.assertEqual(next_difficulty("easy", 3, 0), "medium")
        self.assertEqual(next_difficulty("medium", 3, 0), "hard")
        # Caps at hard
        self.assertEqual(next_difficulty("hard", 3, 0), "hard")
        
        # Streak-down tests
        self.assertEqual(next_difficulty("hard", 0, 2), "medium")
        self.assertEqual(next_difficulty("medium", 0, 2), "easy")
        # Caps at easy
        self.assertEqual(next_difficulty("easy", 0, 2), "easy")
        
        # Incomplete streaks should stay the same
        self.assertEqual(next_difficulty("medium", 2, 0), "medium")
        self.assertEqual(next_difficulty("medium", 0, 1), "medium")

    def test_update_profile_correct_streak(self):
        # 1st correct answer from clean profile
        profile = MockProfile()
        updates = update_profile(profile, is_correct=True)
        
        self.assertEqual(updates["difficulty"], "easy")
        self.assertEqual(updates["correct_streak"], 1)
        self.assertEqual(updates["total_answered"], 1)
        self.assertEqual(updates["total_correct"], 1)

        # 3rd consecutive correct answer triggers upgrade
        profile.correct_streak = 2
        profile.total_answered = 2
        profile.total_correct = 2
        updates = update_profile(profile, is_correct=True)
        
        self.assertEqual(updates["difficulty"], "medium")
        self.assertEqual(updates["correct_streak"], 3)
        self.assertEqual(updates["total_answered"], 3)
        self.assertEqual(updates["total_correct"], 3)

    def test_update_profile_wrong_streak(self):
        # Wrong answer from medium difficulty
        profile = MockProfile(difficulty="medium", correct_streak=0, total_answered=5, total_correct=3)
        updates = update_profile(profile, is_correct=False)
        
        self.assertEqual(updates["difficulty"], "medium")
        self.assertEqual(updates["correct_streak"], -1)
        
        # Second consecutive wrong answer triggers downgrade
        profile.correct_streak = -1
        updates = update_profile(profile, is_correct=False)
        
        self.assertEqual(updates["difficulty"], "easy")
        self.assertEqual(updates["correct_streak"], -2)

if __name__ == '__main__':
    unittest.main()
