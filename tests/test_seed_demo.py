import unittest

from sqlalchemy import func, select, create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.domain import (
    Class,
    ClassEnrollment,
    Exercise,
    ExerciseSubmission,
    Grade,
    Task,
    TaskProgress,
    TaskSubmission,
    User,
)
from scripts.seed_demo import seed_demo_data


class DemoSeederTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.database = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.database.close)
        self.passwords = {
            "admin": "admin-password",
            "teacher": "teacher-password",
            "student_one": "student-password",
            "student_two": "student-password",
            "class": "class-password",
        }

    def test_seed_creates_complete_demo_and_is_idempotent(self) -> None:
        created = seed_demo_data(self.database, self.passwords)
        rerun = seed_demo_data(self.database, self.passwords)

        self.assertEqual(
            created,
            {
                "users": 4,
                "classes": 1,
                "enrollments": 2,
                "tasks": 3,
                "exercises": 6,
                "grades": 3,
                "submissions": 6,
                "exercise_submissions": 12,
                "progress_records": 6,
            },
        )
        self.assertTrue(all(count == 0 for count in rerun.values()))
        self.assertEqual(self._count(User), 4)
        self.assertEqual(self._count(Class), 1)
        self.assertEqual(self._count(ClassEnrollment), 2)
        self.assertEqual(self._count(Task), 3)
        self.assertEqual(self._count(Exercise), 6)
        self.assertEqual(self._count(Grade), 3)
        self.assertEqual(self._count(TaskSubmission), 6)
        self.assertEqual(self._count(ExerciseSubmission), 12)
        self.assertEqual(self._count(TaskProgress), 6)

    def test_seed_requires_passwords_for_new_demo_accounts(self) -> None:
        with self.assertRaisesRegex(ValueError, "DEMO_ADMIN_PASSWORD"):
            seed_demo_data(self.database, {})

        self.assertEqual(self._count(User), 0)

    def _count(self, model: type) -> int:
        return int(self.database.scalar(select(func.count()).select_from(model)) or 0)


if __name__ == "__main__":
    unittest.main()
