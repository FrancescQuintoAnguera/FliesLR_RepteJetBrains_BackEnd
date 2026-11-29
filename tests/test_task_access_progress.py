from datetime import datetime, timedelta, timezone
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.domain import Class, ClassEnrollment, Exercise, Task, TaskProgress, User, UserRole
from app.models.schemas import (
    ExerciseAnswerInput,
    ExerciseGradeInput,
    ProgramRepresentation,
    TaskGradeInput,
    TaskProgressUpdate,
    TaskSubmissionCreate,
)
from app.services.task_service import TaskService


class TaskAccessTests(unittest.TestCase):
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
        self.second_student = User(
            id="second-student",
            email="second-student@example.com",
            full_name="Second Student",
            password_hash="unused",
            role=UserRole.STUDENT,
        )
        self.school_class = Class(
            id="class",
            name="Class",
            password_hash="unused",
            teacher=self.teacher,
        )
        self.database.add_all(
            [
                ClassEnrollment(id="student-enrollment", school_class=self.school_class, student=self.student),
                ClassEnrollment(id="second-student-enrollment", school_class=self.school_class, student=self.second_student),
            ]
        )
        self.task = Task(
            id="public-task",
            title="Public task",
            description="",
            due_at=datetime.now(timezone.utc) + timedelta(days=1),
            created_by_id=self.teacher.id,
            school_class=self.school_class,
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
        self.database.add_all([self.teacher, self.student, self.second_student, self.task])
        self.database.commit()

    def test_student_can_submit_and_view_own_submission_on_enrolled_class_task(self) -> None:
        service = TaskService(self.database)
        payload = TaskSubmissionCreate(
            answers=[
                ExerciseAnswerInput(
                    exercise_id="exercise",
                    representation=ProgramRepresentation(),
                )
            ]
        )

        submission = service.submit(self.task.id, payload, self.student)

        self.assertEqual(submission.task_id, self.task.id)
        self.assertEqual(len(service.get_my_submissions(self.task.id, self.student)), 1)

    def test_teacher_can_regrade_submission_and_overwrite_feedback(self) -> None:
        service = TaskService(self.database)
        submission = service.submit(
            self.task.id,
            TaskSubmissionCreate(
                answers=[
                    ExerciseAnswerInput(
                        exercise_id="exercise",
                        representation=ProgramRepresentation(),
                    )
                ]
            ),
            self.student,
        )
        service.grade_submission(
            self.task.id,
            submission.id,
            TaskGradeInput(
                grade=8,
                answers=[ExerciseGradeInput(exercise_id="exercise", is_correct=True, feedback="First comment")],
                feedback="First submission comment",
            ),
            self.teacher,
        )
        persisted_submission = service.tasks.get_submission_for_grading(submission.id)
        previous_graded_at = datetime(2000, 1, 1, tzinfo=timezone.utc)
        persisted_submission.graded_at = previous_graded_at
        self.database.commit()

        updated = service.grade_submission(
            self.task.id,
            submission.id,
            TaskGradeInput(
                grade=7.5,
                answers=[ExerciseGradeInput(exercise_id="exercise", is_correct=False, feedback="Updated comment")],
                feedback="Updated submission comment",
            ),
            self.teacher,
        )

        self.assertEqual(updated.grading_status, "evaluated")
        self.assertEqual(updated.answers[0].is_correct, False)
        self.assertEqual(updated.answers[0].feedback, "Updated comment")
        self.assertEqual(updated.feedback, "Updated submission comment")
        self.assertEqual(updated.grade, 7.5)
        self.assertGreater(updated.graded_at, previous_graded_at)
        persisted_grade = service.tasks.get_grade(self.task.id, self.student.id)
        self.assertEqual(float(persisted_grade.grade), 7.5)
        self.assertEqual(
            service.get_my_submissions(self.task.id, self.student)[0].grade,
            7.5,
        )

    def test_students_cannot_list_all_submissions(self) -> None:
        with self.assertRaises(HTTPException) as error:
            TaskService(self.database).get_task_submissions(self.task.id, self.student)

        self.assertEqual(error.exception.status_code, 403)

    def test_progress_updates_are_upserted_and_leaderboard_only_returns_students(self) -> None:
        service = TaskService(self.database)
        first_update = TaskProgressUpdate(
            current_step=1,
            points=5,
            elapsed_seconds=12,
            status="active",
        )
        latest_update = TaskProgressUpdate(
            current_step=2,
            points=10,
            elapsed_seconds=24,
            status="completed",
        )
        service.update_progress(self.task.id, first_update, self.student)
        updated = service.update_progress(self.task.id, latest_update, self.student)
        service.update_progress(
            self.task.id,
            TaskProgressUpdate(
                current_step="exercise-1",
                points=3,
                elapsed_seconds=9,
                status="active",
            ),
            self.second_student,
        )
        self.database.add(
            TaskProgress(
                task_id=self.task.id,
                user_id=self.teacher.id,
                full_name=self.teacher.full_name,
                role=UserRole.TEACHER.value,
                current_step=1,
                points=50,
                elapsed_seconds=5,
                status="active",
            )
        )
        self.database.commit()

        leaderboard = service.get_progress(self.task.id, self.student)

        self.assertEqual(updated.current_step, 2)
        self.assertEqual(updated.points, 10)
        self.assertEqual(len(leaderboard), 2)
        self.assertEqual({progress.user_id for progress in leaderboard}, {self.student.id, self.second_student.id})
        self.assertTrue(all(progress.role == UserRole.STUDENT for progress in leaderboard))

    def test_teacher_cannot_write_student_progress(self) -> None:
        payload = TaskProgressUpdate(
            current_step=1,
            points=5,
            elapsed_seconds=12,
            status="active",
        )

        with self.assertRaises(HTTPException) as error:
            TaskService(self.database).update_progress(self.task.id, payload, self.teacher)

        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()