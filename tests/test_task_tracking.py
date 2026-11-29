from datetime import datetime, timedelta, timezone
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.domain import (
    Class,
    ClassEnrollment,
    ExerciseAttempt,
    Exercise,
    ExerciseSubmission,
    Grade,
    Task,
    TaskProgress,
    TaskSubmission,
    Topic,
    User,
    UserRole,
)
from app.services.task_service import TaskService


class TaskTrackingTests(unittest.TestCase):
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
        self.other_teacher = User(
            id="other-teacher",
            email="other-teacher@example.com",
            full_name="Other Teacher",
            password_hash="unused",
            role=UserRole.TEACHER,
        )
        self.admin = User(
            id="admin",
            email="admin@example.com",
            full_name="Admin",
            password_hash="unused",
            role=UserRole.ADMIN,
        )
        students = [
            User(
                id=f"student-{index}",
                email=f"student{index}@example.com",
                full_name=f"Student {index}",
                password_hash="unused",
                role=UserRole.STUDENT,
            )
            for index in range(1, 4)
        ]
        school_class = Class(
            id="class",
            name="Class",
            password_hash="unused",
            teacher=self.teacher,
        )
        topic = Topic(id="topic", class_id="class", name="Topic", position=0)
        now = datetime.now(timezone.utc)
        self.task = Task(
            id="task",
            title="Task",
            description="",
            due_at=datetime.now(timezone.utc) + timedelta(days=1),
            created_by_id=self.teacher.id,
            school_class=school_class,
            topic=topic,
            position=1,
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
        pending_submission = TaskSubmission(
            id="pending-submission",
            task=self.task,
            student_id=students[0].id,
            attempt_number=1,
            submitted_at=datetime.now(timezone.utc),
            grading_status="pending",
            answers=[
                ExerciseSubmission(
                    id="pending-answer",
                    exercise_id="exercise",
                    representation={},
                    grading_status="pending",
                )
            ],
        )
        evaluated_submission = TaskSubmission(
            id="evaluated-submission",
            task=self.task,
            student_id=students[1].id,
            attempt_number=1,
            submitted_at=datetime.now(timezone.utc),
            grading_status="evaluated",
            feedback="Reviewed feedback",
            answers=[
                ExerciseSubmission(
                    id="evaluated-answer",
                    exercise_id="exercise",
                    representation={},
                    grading_status="evaluated",
                    is_correct=True,
                    feedback="Correct",
                )
            ],
        )
        self.database.add_all(
            [
                self.teacher,
                self.other_teacher,
                self.admin,
                *students,
                school_class,
                self.task,
                *[
                    ClassEnrollment(
                        id=f"enrollment-{student.id}",
                        school_class=school_class,
                        student=student,
                    )
                    for student in students
                ],
                pending_submission,
                evaluated_submission,
                Grade(
                    id="grade",
                    task=self.task,
                    student=students[1],
                    grade=8.5,
                    graded_at=datetime.now(timezone.utc),
                ),
                *[
                    TaskProgress(
                        task_id=self.task.id,
                        user_id=student.id,
                        full_name=student.full_name,
                        role=UserRole.STUDENT.value,
                        current_step="exercise",
                        points=0,
                        elapsed_seconds=elapsed_seconds,
                        status="completed" if student.id == "student-2" else "in_progress",
                        updated_at=now,
                    )
                    for student, elapsed_seconds in zip(students, (870, 900, 600), strict=True)
                ],
                Task(
                    id="previous-task",
                    title="Previous task",
                    description="",
                    due_at=now + timedelta(days=1),
                    created_by_id=self.teacher.id,
                    school_class=school_class,
                    topic=topic,
                    position=0,
                ),
                TaskProgress(
                    task_id="previous-task",
                    user_id=students[0].id,
                    full_name=students[0].full_name,
                    role=UserRole.STUDENT.value,
                    current_step=0,
                    points=0,
                    elapsed_seconds=300,
                    status="completed",
                    updated_at=now - timedelta(days=1),
                ),
                ExerciseAttempt(
                    id="completed-attempt-1",
                    task_id=self.task.id,
                    exercise_id="exercise",
                    student_id=students[0].id,
                    attempt_number=1,
                    started_at=now - timedelta(seconds=870),
                    completed_at=now,
                    duration_seconds=870,
                    status="completed",
                ),
                ExerciseAttempt(
                    id="completed-attempt-2",
                    task_id=self.task.id,
                    exercise_id="exercise",
                    student_id=students[1].id,
                    attempt_number=1,
                    started_at=now - timedelta(seconds=900),
                    completed_at=now,
                    duration_seconds=900,
                    status="completed",
                ),
                ExerciseAttempt(
                    id="active-attempt-3",
                    task_id=self.task.id,
                    exercise_id="exercise",
                    student_id=students[2].id,
                    attempt_number=1,
                    started_at=now - timedelta(seconds=600),
                    last_started_at=now - timedelta(seconds=60),
                    duration_seconds=600,
                    status="in_progress",
                ),
                Task(
                    id="empty-task",
                    title="Empty task",
                    description="",
                    due_at=datetime.now(timezone.utc) + timedelta(days=1),
                    created_by_id=self.teacher.id,
                    school_class=school_class,
                ),
            ]
        )
        self.database.commit()

    def test_tracking_returns_aggregates_and_filters_submission_list(self) -> None:
        service = TaskService(self.database)

        tracking = service.get_task_tracking(self.task.id, self.teacher)
        payload = tracking.model_dump()

        self.assertEqual(payload["students_with_submissions"], 2)
        self.assertEqual(payload["average_time"], "13m 30s")
        self.assertEqual(payload["participation"], 66.67)
        self.assertEqual(payload["total_submissions"], 2)
        self.assertEqual(
            payload["delivery_status"],
            {
                "status": "in_progress",
                "total_submissions": 2,
                "pending": 1,
                "evaluated": 1,
                "not_submitted": 1,
            },
        )
        filtered = service.get_task_tracking(
            self.task.id,
            self.teacher,
            search="student2@",
            grading_status="evaluated",
        )
        self.assertEqual([item.submission_id for item in filtered.submissions], ["evaluated-submission"])
        self.assertEqual(filtered.submissions[0].current_progress.activity_status, "completed")
        self.assertEqual(filtered.submissions[0].current_progress.progress_percentage, 50)
        self.assertEqual(tracking.student_progress[0].student_id, "student-1")
        student_progress = {item.student_id: item for item in tracking.student_progress}
        self.assertEqual(student_progress["student-1"].current_exercise_id, "exercise")
        self.assertEqual(student_progress["student-1"].completed_tasks, 1)
        self.assertEqual(student_progress["student-1"].total_tasks, 2)
        self.assertEqual(student_progress["student-1"].time_spent_seconds, 870)
        self.assertEqual(tracking.exercise_metrics[0].completed_attempts, 2)
        self.assertEqual(tracking.exercise_metrics[0].average_duration_seconds, 885)

    def test_tracking_handles_empty_task(self) -> None:
        tracking = TaskService(self.database).get_task_tracking("empty-task", self.teacher)

        self.assertEqual(tracking.students_with_submissions, 0)
        self.assertEqual(tracking.average_time, "-")
        self.assertEqual(tracking.participation, 0)
        self.assertEqual(tracking.delivery_status.status, "no_submissions")
        self.assertEqual(tracking.delivery_status.not_submitted, 3)

    def test_detail_contains_grade_feedback_and_answers(self) -> None:
        detail = TaskService(self.database).get_task_submission_detail(
            self.task.id,
            "evaluated-submission",
            self.teacher,
        )

        self.assertEqual(detail.grade, 8.5)
        self.assertEqual(detail.feedback, "Reviewed feedback")
        self.assertEqual(detail.elapsed_seconds, 900)
        self.assertEqual(detail.answers[0].feedback, "Correct")
        self.assertEqual(detail.answers[0].is_correct, True)
        self.assertEqual(detail.answers[0].duration_seconds, 900)
        self.assertEqual(detail.answers[0].average_duration_seconds, 885)

    def test_only_task_owner_or_admin_can_access_tracking_and_detail(self) -> None:
        service = TaskService(self.database)
        for request in (
            lambda: service.get_task_tracking(self.task.id, self.other_teacher),
            lambda: service.get_task_submission_detail(
                self.task.id,
                "evaluated-submission",
                self.other_teacher,
            ),
        ):
            with self.subTest(request=request), self.assertRaises(HTTPException) as error:
                request()
            self.assertEqual(error.exception.status_code, 403)

    def test_admin_can_access_tracking_and_submission_detail(self) -> None:
        service = TaskService(self.database)

        tracking = service.get_task_tracking(self.task.id, self.admin)
        detail = service.get_task_submission_detail(
            self.task.id,
            "evaluated-submission",
            self.admin,
        )

        self.assertEqual(tracking.total_submissions, 2)
        self.assertEqual(detail.id, "evaluated-submission")


if __name__ == "__main__":
    unittest.main()
