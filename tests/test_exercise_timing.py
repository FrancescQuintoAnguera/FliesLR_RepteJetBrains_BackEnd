from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.domain import Class, ClassEnrollment, Exercise, ExerciseAttempt, Task, Topic, User, UserRole
from app.models.schemas import (
    ExerciseInput,
    ProgramRepresentation,
    TaskSubmissionCreate,
    TaskWrite,
    TopicCreate,
    TopicUpdate,
)
from app.services.class_service import ClassService
from app.services.task_service import TaskService


class ExerciseTimingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.database = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.database.close)

        self.teacher = User(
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
        self.other_student = User(
            id="other-student",
            email="other@example.com",
            full_name="Other Student",
            password_hash="unused",
            role=UserRole.STUDENT,
        )
        self.school_class = Class(
            id="class",
            name="Class",
            password_hash="unused",
            teacher=self.teacher,
        )
        self.topic = Topic(
            id="topic",
            class_id=self.school_class.id,
            name="Topic",
            position=0,
        )
        self.task = Task(
            id="task",
            title="Task",
            description="",
            due_at=datetime.now(timezone.utc) + timedelta(days=1),
            created_by_id=self.teacher.id,
            school_class=self.school_class,
            topic=self.topic,
            position=0,
            exercises=[
                Exercise(
                    id="exercise",
                    title="Exercise",
                    prompt="Complete the exercise",
                    position=0,
                    starter_representation={},
                    reference_representation={},
                )
            ],
        )
        self.database.add_all(
            [
                self.teacher,
                self.student,
                self.other_student,
                self.school_class,
                self.topic,
                self.task,
                ClassEnrollment(
                    id="student-enrollment",
                    school_class=self.school_class,
                    student=self.student,
                ),
            ]
        )
        self.database.commit()

    def test_server_records_active_time_across_pause_and_resume(self) -> None:
        service = TaskService(self.database)
        start = datetime(2026, 11, 29, 1, 0, tzinfo=timezone.utc)
        timestamps = [
            start,
            start + timedelta(seconds=30),
            start + timedelta(seconds=90),
            start + timedelta(seconds=135),
        ]
        with patch.object(TaskService, "_now_utc", side_effect=timestamps):
            started = service.start_exercise(self.task.id, "exercise", self.student)
            paused = service.pause_exercise(self.task.id, "exercise", self.student)
            resumed = service.start_exercise(self.task.id, "exercise", self.student)
            completed = service.complete_exercise(self.task.id, "exercise", self.student)

        self.assertEqual(started.status, "in_progress")
        self.assertEqual(paused.duration_seconds, 30)
        self.assertEqual(resumed.attempt_number, 1)
        self.assertEqual(completed.duration_seconds, 75)
        self.assertEqual(completed.duration, "1m 15s")
        self.assertEqual(completed.status, "completed")
        self.assertEqual(self.database.query(ExerciseAttempt).count(), 1)

    def test_new_start_after_completion_creates_an_attempt_without_overwriting_history(self) -> None:
        service = TaskService(self.database)
        first_start = datetime(2026, 11, 29, 1, 0, tzinfo=timezone.utc)
        with patch.object(
            TaskService,
            "_now_utc",
            side_effect=(first_start, first_start + timedelta(seconds=5), first_start + timedelta(seconds=10)),
        ):
            service.start_exercise(self.task.id, "exercise", self.student)
            service.complete_exercise(self.task.id, "exercise", self.student)
            second = service.start_exercise(self.task.id, "exercise", self.student)

        attempts = (
            self.database.query(ExerciseAttempt)
            .filter_by(student_id=self.student.id, exercise_id="exercise")
            .order_by(ExerciseAttempt.attempt_number)
            .all()
        )
        self.assertEqual(second.attempt_number, 2)
        self.assertEqual([attempt.duration_seconds for attempt in attempts], [5, 0])

    def test_student_cannot_track_another_students_or_class_exercise(self) -> None:
        service = TaskService(self.database)
        with self.assertRaises(HTTPException) as error:
            service.start_exercise(self.task.id, "exercise", self.other_student)
        self.assertEqual(error.exception.status_code, 403)

        with self.assertRaises(HTTPException) as error:
            service.start_exercise(self.task.id, "missing-exercise", self.student)
        self.assertEqual(error.exception.status_code, 404)

        with self.assertRaises(HTTPException) as error:
            service.pause_exercise(self.task.id, "exercise", self.student)
        self.assertEqual(error.exception.status_code, 409)

    def test_submitting_task_closes_active_exercise_on_server_time(self) -> None:
        service = TaskService(self.database)
        started_at = datetime(2026, 11, 29, 1, 0, tzinfo=timezone.utc)
        with patch.object(TaskService, "_now_utc", side_effect=(started_at, started_at + timedelta(seconds=42))):
            service.start_exercise(self.task.id, "exercise", self.student)
            service.submit(
                self.task.id,
                TaskSubmissionCreate(
                    answers=[
                        {
                            "exercise_id": "exercise",
                            "representation": ProgramRepresentation(),
                        }
                    ]
                ),
                self.student,
            )

        attempt = self.database.query(ExerciseAttempt).one()
        self.assertEqual(attempt.status, "completed")
        self.assertEqual(attempt.duration_seconds, 42)
        self.assertEqual(TaskService._as_utc(attempt.completed_at), started_at + timedelta(seconds=42))


class TopicManagementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.database = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.database.close)
        self.teacher = User(
            id="teacher",
            email="teacher@example.com",
            full_name="Teacher",
            password_hash="unused",
            role=UserRole.TEACHER,
        )
        self.school_class = Class(
            id="class",
            name="Class",
            password_hash="unused",
            teacher=self.teacher,
        )
        self.database.add_all([self.teacher, self.school_class])
        self.database.commit()

    def _task_payload(self, *, topic_id: str | None = None, position: int | None = None) -> TaskWrite:
        values = {
            "class_id": self.school_class.id,
            "title": "Task",
            "due_at": datetime.now(timezone.utc) + timedelta(days=1),
            "exercises": [
                ExerciseInput(
                    title="Exercise",
                    prompt="Complete it",
                    reference_representation=ProgramRepresentation(),
                )
            ],
        }
        if topic_id is not None:
            values["topic_id"] = topic_id
        if position is not None:
            values["position"] = position
        return TaskWrite(
            **values,
        )

    def test_topics_and_tasks_keep_their_order_and_association(self) -> None:
        class_service = ClassService(self.database)
        topic = class_service.create_topic(
            self.school_class.id,
            TopicCreate(name="Loops"),
            self.teacher,
        )
        next_topic = class_service.create_topic(
            self.school_class.id,
            TopicCreate(name="Conditions"),
            self.teacher,
        )
        updated_topic = class_service.update_topic(
            self.school_class.id,
            topic.id,
            TopicUpdate(position=2),
            self.teacher,
        )

        task_service = TaskService(self.database)
        first_task = task_service.create_task(
            self._task_payload(topic_id=topic.id),
            self.teacher,
        )
        second_task = task_service.create_task(
            self._task_payload(topic_id=topic.id),
            self.teacher,
        )
        updated_task = task_service.update_task(
            first_task.id,
            self._task_payload(),
            self.teacher,
        )
        topics = class_service.list_topics(self.school_class.id, self.teacher)

        self.assertEqual([item.position for item in topics], [1, 2])
        self.assertEqual(next_topic.position, 1)
        self.assertEqual(updated_topic.position, 2)
        self.assertEqual(first_task.topic_id, topic.id)
        self.assertEqual(first_task.position, 0)
        self.assertEqual(second_task.position, 1)
        self.assertEqual(updated_task.topic_id, topic.id)
        self.assertEqual(updated_task.position, 0)
        self.assertEqual(updated_task.topic_name, "Loops")

    def test_task_rejects_topic_from_another_class(self) -> None:
        other_class = Class(
            id="other-class",
            name="Other Class",
            password_hash="unused",
            teacher=self.teacher,
        )
        other_topic = Topic(
            id="other-topic",
            class_id=other_class.id,
            name="Other Topic",
            position=0,
        )
        self.database.add_all([other_class, other_topic])
        self.database.commit()

        with self.assertRaises(HTTPException) as error:
            TaskService(self.database).create_task(
                self._task_payload(topic_id=other_topic.id),
                self.teacher,
            )
        self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
