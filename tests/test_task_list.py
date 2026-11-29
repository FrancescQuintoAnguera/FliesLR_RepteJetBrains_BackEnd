from datetime import datetime, timedelta, timezone
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.domain import Class, ClassEnrollment, Task, User, UserRole
from app.services.task_service import TaskService


class StudentTaskListTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.database = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.database.close)

        teacher = User(
            id="teacher",
            email="teacher@example.com",
            full_name="Teacher",
            password_hash="unused",
            role=UserRole.TEACHER,
        )
        self.student = User(
            id="student",
            email="student@example.com",
            full_name="Student",
            password_hash="unused",
            role=UserRole.STUDENT,
        )
        joined_class = Class(
            id="joined-class",
            name="Joined class",
            password_hash="unused",
            teacher=teacher,
        )
        other_class = Class(
            id="other-class",
            name="Other class",
            password_hash="unused",
            teacher=teacher,
        )
        self.database.add_all(
            [
                teacher,
                self.student,
                joined_class,
                other_class,
                ClassEnrollment(id="enrollment", school_class=joined_class, student=self.student),
                Task(
                    id="assigned-task",
                    title="Assigned task",
                    description="",
                    due_at=datetime.now(timezone.utc) + timedelta(days=1),
                    created_by_id=teacher.id,
                    school_class=joined_class,
                ),
                Task(
                    id="example-task",
                    title="Bucles",
                    description="",
                    due_at=datetime.now(timezone.utc) + timedelta(days=1),
                    created_by_id=teacher.id,
                    school_class=joined_class,
                ),
                Task(
                    id="other-task",
                    title="Other class task",
                    description="",
                    due_at=datetime.now(timezone.utc) + timedelta(days=1),
                    created_by_id=teacher.id,
                    school_class=other_class,
                ),
            ]
        )
        self.database.commit()

    def test_student_sees_unassigned_and_enrolled_class_tasks_only(self) -> None:
        tasks = TaskService(self.database).list_tasks(self.student)

        self.assertEqual(
            {task.title for task in tasks},
            {"Assigned task", "Bucles"},
        )

    def test_administrator_sees_all_tasks(self) -> None:
        administrator = User(
            id="administrator",
            email="administrator@example.com",
            full_name="Administrator",
            password_hash="unused",
            role=UserRole.ADMIN,
        )
        self.database.add(administrator)
        self.database.commit()

        tasks = TaskService(self.database).list_tasks(administrator)

        self.assertEqual(
            {task.title for task in tasks},
            {"Assigned task", "Bucles", "Other class task"},
        )


if __name__ == "__main__":
    unittest.main()