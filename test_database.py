import unittest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base, SourceDocument, ContentChunk, QuizQuestion, StudentAnswer, StudentProfile

class TestDatabaseSchema(unittest.TestCase):
    def setUp(self):
        # Use an in-memory SQLite database for fast unit testing
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self.session = self.SessionLocal()

    def tearDown(self):
        self.session.close()

    def test_create_and_query_models(self):
        # 1. Create SourceDocument
        doc = SourceDocument(
            id="SRC_001",
            filename="math_grade_5.pdf",
            grade=5,
            subject="Mathematics",
            topic="Fractions",
            page_count=10
        )
        self.session.add(doc)
        
        # 2. Create ContentChunk
        chunk = ContentChunk(
            id="SRC_001_CH_01",
            source_id="SRC_001",
            grade=5,
            subject="Mathematics",
            topic="Fractions",
            text="This is a section explaining how to add fractions.",
            page_num=1,
            sequence=1
        )
        self.session.add(chunk)
        
        # 3. Create QuizQuestion
        question = QuizQuestion(
            id="Q_SRC001_001",
            source_id="SRC_001",
            source_chunk_id="SRC_001_CH_01",
            question="What is 1/2 + 1/4?",
            question_type="MCQ",
            options=["1/2", "3/4", "1", "2/3"],
            answer="3/4",
            difficulty="easy",
            grade=5,
            subject="Mathematics",
            topic="Fractions"
        )
        self.session.add(question)
        
        # 4. Create StudentAnswer
        ans = StudentAnswer(
            student_id="student_jack",
            question_id="Q_SRC001_001",
            selected_answer="3/4",
            is_correct=True
        )
        self.session.add(ans)
        
        # 5. Create StudentProfile
        profile = StudentProfile(
            student_id="student_jack",
            subject="Mathematics",
            topic="Fractions",
            difficulty="easy",
            correct_streak=1,
            total_answered=1,
            total_correct=1
        )
        self.session.add(profile)
        
        self.session.commit()

        # Query and verify
        db_doc = self.session.query(SourceDocument).filter_by(id="SRC_001").first()
        self.assertIsNotNone(db_doc)
        self.assertEqual(db_doc.filename, "math_grade_5.pdf")
        self.assertEqual(len(db_doc.chunks), 1)
        self.assertEqual(db_doc.chunks[0].text, "This is a section explaining how to add fractions.")

        db_question = self.session.query(QuizQuestion).filter_by(id="Q_SRC001_001").first()
        self.assertIsNotNone(db_question)
        self.assertEqual(db_question.difficulty, "easy")
        self.assertEqual(db_question.options, ["1/2", "3/4", "1", "2/3"])

        db_ans = self.session.query(StudentAnswer).filter_by(student_id="student_jack").first()
        self.assertIsNotNone(db_ans)
        self.assertTrue(db_ans.is_correct)
        
        db_profile = self.session.query(StudentProfile).filter_by(student_id="student_jack").first()
        self.assertIsNotNone(db_profile)
        self.assertEqual(db_profile.correct_streak, 1)

    def test_cascading_deletion(self):
        doc = SourceDocument(id="SRC_001", filename="temp.pdf", grade=5, subject="Math", topic="Fractions", page_count=1)
        chunk = ContentChunk(id="SRC_001_CH_01", source_id="SRC_001", text="Text", grade=5, subject="Math", topic="Fractions")
        self.session.add_all([doc, chunk])
        self.session.commit()

        # Delete doc and ensure chunk is deleted
        self.session.delete(doc)
        self.session.commit()

        db_chunk = self.session.query(ContentChunk).filter_by(id="SRC_001_CH_01").first()
        self.assertIsNull = self.assertIsNone(db_chunk)

if __name__ == '__main__':
    unittest.main()
