from collections import defaultdict
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
from app.models.schemas import (
    ExerciseGradeInput,
    ExerciseInput,
    ExerciseStudentResponse,
    ExerciseSubmissionResponse,
    ExerciseTeacherResponse,
    ExerciseAttemptResponse,
    ExerciseTimeMetricResponse,
    ProgramRepresentation,
    TaskGradeInput,
    TaskProgressResponse,
    TaskProgressUpdate,
    TaskStudentResponse,
    TaskDeliveryStatusSummary,
    TaskProgressDistributionResponse,
    TaskSubmissionCreate,
    TaskSubmissionResponse,
    TaskTrackingResponse,
    TaskTrackingSubmissionResponse,
    StudentCurrentProgressResponse,
    TaskTeacherResponse,
    TaskWrite,
    TeacherExerciseSubmissionResponse,
    TeacherTaskSubmissionResponse,
)
from app.repositories.task_repository import TaskRepository

MAX_SUBMISSION_ATTEMPTS = 1


class TaskService:
    def __init__(self, database: Session) -> None:
        self.database = database
        self.tasks = TaskRepository(database)

    def list_tasks(self, current_user: User) -> list[TaskTeacherResponse] | list[TaskStudentResponse]:
        if current_user.role == UserRole.ADMIN:
            tasks = self.tasks.get_all()
            return [self._teacher_task(task) for task in tasks]
        if current_user.role == UserRole.TEACHER:
            tasks = self.tasks.get_all(created_by_id=current_user.id)
            return [self._teacher_task(task) for task in tasks]
        tasks = self.tasks.get_all(enrolled_user_id=current_user.id)
        return [self._student_task(task) for task in tasks]

    def get_task(self, task_id: str, current_user: User) -> TaskTeacherResponse | TaskStudentResponse:
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        if current_user.role in {UserRole.TEACHER, UserRole.ADMIN}:
            return self._teacher_task(task)
        return self._student_task(task)

    def create_task(self, payload: TaskWrite, current_user: User) -> TaskTeacherResponse:
        self._require_teacher(current_user)
        self._validate_task_payload(payload)
        school_class = self._require_owned_class(payload.class_id, current_user)
        topic = self._validate_task_topic(payload.topic_id, school_class.id)
        position = (
            payload.position
            if payload.position is not None
            else self.tasks.get_next_task_position(topic.id if topic is not None else None)
        )
        if self.tasks.task_position_exists(topic.id if topic is not None else None, position):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Task position already exists in this topic")
        task = Task(
            title=payload.title,
            description=payload.description,
            due_at=payload.due_at,
            created_by_id=current_user.id,
            class_id=school_class.id,
            topic_id=topic.id if topic is not None else None,
            position=position,
            exercises=self._build_exercises(payload.exercises),
        )
        try:
            return self._teacher_task(self.tasks.create(task))
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Task position already exists in this topic",
            ) from exc

    def update_task(self, task_id: str, payload: TaskWrite, current_user: User) -> TaskTeacherResponse:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        if current_user.role != UserRole.ADMIN and task.created_by_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this task")
        if self.tasks.has_submissions(task.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A task cannot be changed after students have submitted representations",
            )
        self._validate_task_payload(payload)
        school_class = self._require_owned_class(payload.class_id, current_user)
        topic_id = payload.topic_id if "topic_id" in payload.model_fields_set else task.topic_id
        topic = self._validate_task_topic(topic_id, school_class.id)
        if "position" in payload.model_fields_set and payload.position is not None:
            position = payload.position
        elif topic_id == task.topic_id:
            position = task.position
        else:
            position = self.tasks.get_next_task_position(topic.id if topic is not None else None)
        if self.tasks.task_position_exists(
            topic.id if topic is not None else None,
            position,
            exclude_task_id=task.id,
        ):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Task position already exists in this topic")
        task.title = payload.title
        task.description = payload.description
        task.due_at = payload.due_at
        task.class_id = school_class.id
        task.topic_id = topic.id if topic is not None else None
        task.position = position
        task.exercises.clear()
        self.database.flush()
        task.exercises.extend(self._build_exercises(payload.exercises))
        try:
            return self._teacher_task(self.tasks.update(task))
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Task position already exists in this topic",
            ) from exc

    def delete_task(self, task_id: str, current_user: User) -> None:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        if current_user.role != UserRole.ADMIN and task.created_by_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this task")
        if self.tasks.has_submissions(task.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A task cannot be deleted after students have submitted representations",
            )
        self.tasks.delete(task)

    def submit(
        self,
        task_id: str,
        payload: TaskSubmissionCreate,
        current_user: User,
    ) -> TaskSubmissionResponse:
        self._require_student(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        submitted_at = self._now_utc()
        if self._as_utc(task.due_at) < submitted_at:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The task deadline has passed; late representations are not accepted",
            )

        previous_attempts = self.tasks.count_submissions(task.id, current_user.id)
        if previous_attempts >= MAX_SUBMISSION_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Maximum of {MAX_SUBMISSION_ATTEMPTS} submissions reached",
            )

        exercise_ids = {exercise.id for exercise in task.exercises}
        representations = {answer.exercise_id: answer.representation for answer in payload.answers}
        if set(representations) != exercise_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Submit exactly one block representation for every exercise in this task",
            )

        exercise_submissions = [
            ExerciseSubmission(
                id=str(uuid.uuid4()),
                exercise_id=exercise.id,
                legacy_answer="",
                representation=representations[exercise.id].model_dump(mode="json"),
                is_correct=None,
                grading_status="pending",
            )
            for exercise in task.exercises
        ]
        attempt_number = previous_attempts + 1
        submission = TaskSubmission(
            id=str(uuid.uuid4()),
            task_id=task.id,
            student_id=current_user.id,
            attempt_number=attempt_number,
            submitted_at=submitted_at,
            grading_status="pending",
            feedback=None,
            answers=exercise_submissions,
        )
        try:
            self._finish_active_exercise_attempts(task.id, current_user.id, submitted_at)
            self._upsert_task_progress(
                task,
                current_user,
                task.exercises[-1].id if task.exercises else "",
                "completed",
                submitted_at,
            )
            submission = self.tasks.create_submission(submission)
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The representation could not be recorded",
            ) from exc

        return self._student_submission(submission)

    def start_exercise(
        self,
        task_id: str,
        exercise_id: str,
        current_user: User,
    ) -> ExerciseAttemptResponse:
        self._require_student(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        self._get_task_exercise(task, exercise_id)
        now = self._now_utc()
        attempt = self.tasks.get_latest_exercise_attempt(task_id, exercise_id, current_user.id)
        if attempt is None or attempt.status == "completed":
            attempt = ExerciseAttempt(
                id=str(uuid.uuid4()),
                task_id=task.id,
                exercise_id=exercise_id,
                student_id=current_user.id,
                attempt_number=self.tasks.count_exercise_attempts(exercise_id, current_user.id) + 1,
                started_at=now,
                last_started_at=now,
                duration_seconds=0,
                status="in_progress",
            )
            self.database.add(attempt)
        elif attempt.status == "paused" or attempt.last_started_at is None:
            attempt.status = "in_progress"
            attempt.last_started_at = now

        self._upsert_task_progress(task, current_user, exercise_id, "in_progress", now)
        try:
            self.database.commit()
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The exercise attempt could not be recorded",
            ) from exc
        self.database.refresh(attempt)
        return self._exercise_attempt_response(attempt, now)

    def pause_exercise(
        self,
        task_id: str,
        exercise_id: str,
        current_user: User,
    ) -> ExerciseAttemptResponse:
        self._require_student(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        self._get_task_exercise(task, exercise_id)
        attempt = self.tasks.get_latest_exercise_attempt(task_id, exercise_id, current_user.id)
        if attempt is None or attempt.status == "completed":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No active exercise attempt")
        now = self._now_utc()
        if attempt.status == "in_progress":
            self._accumulate_attempt_time(attempt, now)
            attempt.status = "paused"
        self._upsert_task_progress(task, current_user, exercise_id, "paused", now)
        self.database.commit()
        self.database.refresh(attempt)
        return self._exercise_attempt_response(attempt, now)

    def complete_exercise(
        self,
        task_id: str,
        exercise_id: str,
        current_user: User,
    ) -> ExerciseAttemptResponse:
        self._require_student(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        self._get_task_exercise(task, exercise_id)
        attempt = self.tasks.get_latest_exercise_attempt(task_id, exercise_id, current_user.id)
        if attempt is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Start the exercise before completing it")
        now = self._now_utc()
        if attempt.status != "completed":
            if attempt.status == "in_progress":
                self._accumulate_attempt_time(attempt, now)
            attempt.status = "completed"
            attempt.last_started_at = None
            attempt.completed_at = now
        self._upsert_task_progress(task, current_user, exercise_id, "in_progress", now)
        self.database.commit()
        self.database.refresh(attempt)
        return self._exercise_attempt_response(attempt, now)

    def get_my_submissions(self, task_id: str, current_user: User) -> list[TaskSubmissionResponse]:
        self._require_student(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        submissions = self.tasks.get_student_submissions(task_id, current_user.id)
        grade = self.tasks.get_grade(task_id, current_user.id)
        return [self._student_submission(submission, grade) for submission in submissions]

    def update_progress(
        self,
        task_id: str,
        payload: TaskProgressUpdate,
        current_user: User,
    ) -> TaskProgressResponse:
        self._require_student(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        updated_at = self._now_utc()
        if payload.status.lower() in {"completed", "complete", "done"}:
            self._finish_active_exercise_attempts(task.id, current_user.id, updated_at)
        progress = self.tasks.get_task_progress_for_user(task_id, current_user.id)
        if progress is None:
            progress = TaskProgress(
                task_id=task.id,
                user_id=current_user.id,
                full_name=current_user.full_name,
                role=current_user.role.value,
                current_step=payload.current_step,
                points=payload.points,
                elapsed_seconds=payload.elapsed_seconds,
                status=payload.status,
                updated_at=updated_at,
            )
        else:
            progress.full_name = current_user.full_name
            progress.role = current_user.role.value
            progress.current_step = payload.current_step
            progress.points = payload.points
            progress.elapsed_seconds = payload.elapsed_seconds
            progress.status = payload.status
            progress.updated_at = updated_at
        progress = self.tasks.save_progress(progress)
        return self._task_progress_response(progress)

    def get_progress(self, task_id: str, current_user: User) -> list[TaskProgressResponse]:
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        return [
            self._task_progress_response(progress)
            for progress in self.tasks.get_student_progress(task_id)
        ]

    def get_task_submissions(
        self,
        task_id: str,
        current_user: User,
    ) -> list[TeacherTaskSubmissionResponse]:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        rows = self.tasks.get_all_submissions(task_id)
        now = self._now_utc()
        timing_by_student = self._exercise_time_by_student(
            self.tasks.get_exercise_attempts(task_id),
            now,
        )
        average_by_exercise = self._average_time_by_exercise(task_id)
        return [
            self._teacher_submission(
                submission,
                student,
                grade,
                progress.elapsed_seconds if progress is not None else None,
                timing_by_student.get(student.id, {}),
                average_by_exercise,
            )
            for submission, student, grade, progress in rows
        ]

    def get_task_tracking(
        self,
        task_id: str,
        current_user: User,
        *,
        search: str | None = None,
        grading_status: str | None = None,
    ) -> TaskTrackingResponse:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)

        total, students_with_submissions, pending, evaluated = self.tasks.get_task_submission_metrics(task_id)
        assigned_students = self.tasks.count_class_students(task.class_id)
        participation = (
            min(100.0, students_with_submissions * 100.0 / assigned_students)
            if assigned_students
            else 0.0
        )
        if total == 0:
            overall_status = "no_submissions"
        elif (
            assigned_students > 0
            and students_with_submissions >= assigned_students
            and evaluated == total
        ):
            overall_status = "completed"
        else:
            overall_status = "in_progress"

        now = self._now_utc()
        attempts = (
            self.tasks.get_class_exercise_attempts(task.class_id)
            if task.class_id is not None
            else self.tasks.get_exercise_attempts(task_id)
        )
        time_by_student_task = self._time_by_student_task(attempts, now)
        task_totals = {
            student_id: seconds
            for (student_id, current_task_id), seconds in time_by_student_task.items()
            if current_task_id == task_id
        }
        average_time = (
            sum(task_totals.values()) / len(task_totals)
            if task_totals
            else None
        )
        student_progress, classroom_distribution, progress_by_student = (
            self._class_progress_snapshot(task.class_id, attempts, now)
            if task.class_id is not None
            else ([], [], {})
        )
        exercise_metrics = self._exercise_time_metrics(task)

        rows = self.tasks.get_tracking_submissions(
            task_id,
            search=search,
            grading_status=grading_status,
        )
        return TaskTrackingResponse(
            students_with_submissions=students_with_submissions,
            average_time=self._format_duration(average_time),
            participation=round(participation, 2),
            total_submissions=total,
            delivery_status=TaskDeliveryStatusSummary(
                status=overall_status,
                total_submissions=total,
                pending=pending,
                evaluated=evaluated,
                not_submitted=max(0, assigned_students - students_with_submissions),
            ),
            submissions=[
                TaskTrackingSubmissionResponse(
                    submission_id=submission.id,
                    student_id=student.id,
                    student_name=student.full_name,
                    student_email=student.email,
                    submitted_at=self._as_utc(submission.submitted_at),
                    status=submission.grading_status,
                    elapsed_seconds=time_by_student_task.get((student.id, task_id), 0),
                    grade=float(grade.grade) if grade is not None else None,
                    feedback=submission.feedback,
                    current_progress=progress_by_student.get(student.id),
                )
                for submission, student, grade, progress in rows
            ],
            exercise_metrics=exercise_metrics,
            student_progress=student_progress,
            classroom_distribution=classroom_distribution,
        )

    def get_task_submission_detail(
        self,
        task_id: str,
        submission_id: str,
        current_user: User,
    ) -> TeacherTaskSubmissionResponse:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        row = self.tasks.get_submission_detail(task_id, submission_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
        submission, student, grade, progress = row
        now = self._now_utc()
        timing_by_exercise = self._exercise_time_by_student(
            self.tasks.get_exercise_attempts(task_id, student_id=student.id),
            now,
        ).get(student.id, {})
        average_by_exercise = self._average_time_by_exercise(task_id)
        return self._teacher_submission(
            submission,
            student,
            grade,
            progress.elapsed_seconds if progress is not None else None,
            timing_by_exercise,
            average_by_exercise,
        )

    def grade_submission(
        self,
        task_id: str,
        submission_id: str,
        grade: TaskGradeInput,
        current_user: User,
    ) -> TeacherTaskSubmissionResponse:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        self._require_task_access(task, current_user)
        submission = self.tasks.get_submission_for_grading(submission_id)
        if submission is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
        if submission.task_id != task_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")

        exercises_by_id = {answer.exercise_id: answer.exercise for answer in submission.answers}
        grades_by_id = {answer.exercise_id: answer for answer in grade.answers}
        if set(grades_by_id) != set(exercises_by_id):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Grade must include exactly one result for every submitted exercise",
            )

        for answer in submission.answers:
            exercise_grade: ExerciseGradeInput = grades_by_id[answer.exercise_id]
            answer.grading_status = "evaluated"
            answer.is_correct = exercise_grade.is_correct
            answer.feedback = exercise_grade.feedback

        student = self.database.get(User, submission.student_id)
        if student is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
        submission.grading_status = "evaluated"
        submission.feedback = grade.feedback
        submission.graded_at = datetime.now(timezone.utc)
        grade_record = self.tasks.get_grade(task_id, student.id)
        if grade_record is None:
            grade_record = Grade(
                task_id=task_id,
                student_id=student.id,
                grade=Decimal(str(grade.grade)),
                graded_at=submission.graded_at,
            )
        else:
            grade_record.grade = Decimal(str(grade.grade))
            grade_record.graded_at = submission.graded_at
        self.database.add(grade_record)
        self.database.commit()
        self.database.refresh(submission)
        self.database.refresh(grade_record)
        return self._teacher_submission(submission, student, grade_record)

    def _get_task(self, task_id: str) -> Task:
        task = self.tasks.get_by_id(task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        return task

    def _validate_task_payload(self, payload: TaskWrite) -> None:
        if payload.due_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="due_at must be in the future",
            )

    @staticmethod
    def _build_exercises(exercises: list[ExerciseInput]) -> list[Exercise]:
        return [
            Exercise(
                id=str(uuid.uuid4()),
                title=exercise.title,
                learning_objective=exercise.learning_objective,
                prompt=exercise.prompt,
                starter_representation=exercise.starter_representation.model_dump(mode="json"),
                reference_representation=exercise.reference_representation.model_dump(mode="json"),
                legacy_expected_answer="",
                position=position,
            )
            for position, exercise in enumerate(exercises)
        ]

    @staticmethod
    def _student_submission(
        submission: TaskSubmission,
        grade: Grade | None = None,
    ) -> TaskSubmissionResponse:
        is_evaluated = submission.grading_status == "evaluated"
        return TaskSubmissionResponse(
            id=submission.id,
            task_id=submission.task_id,
            attempt_number=submission.attempt_number,
            submitted_at=TaskService._as_utc(submission.submitted_at),
            grading_status=submission.grading_status,
            grade=float(grade.grade) if grade is not None else None,
            attempts_remaining=max(0, MAX_SUBMISSION_ATTEMPTS - submission.attempt_number),
            feedback=submission.feedback,
            graded_at=TaskService._as_utc(submission.graded_at) if submission.graded_at is not None else None,
            answers=[
                ExerciseSubmissionResponse(
                    exercise_id=answer.exercise_id,
                    representation=ProgramRepresentation.model_validate(answer.representation),
                    grading_status=answer.grading_status,
                    is_correct=answer.is_correct if is_evaluated else None,
                    feedback=answer.feedback,
                )
                for answer in submission.answers
            ],
        )

    @staticmethod
    def _teacher_submission(
        submission: TaskSubmission,
        student: User,
        grade: Grade | None = None,
        elapsed_seconds: int | None = None,
        exercise_times: dict[str, int] | None = None,
        average_times: dict[str, float] | None = None,
    ) -> TeacherTaskSubmissionResponse:
        exercise_times = exercise_times or {}
        average_times = average_times or {}
        return TeacherTaskSubmissionResponse(
            id=submission.id,
            student_id=student.id,
            student_name=student.full_name,
            student_email=student.email,
            attempt_number=submission.attempt_number,
            submitted_at=TaskService._as_utc(submission.submitted_at),
            grading_status=submission.grading_status,
            grade=float(grade.grade) if grade is not None else None,
            feedback=submission.feedback,
            graded_at=TaskService._as_utc(submission.graded_at) if submission.graded_at is not None else None,
            answers=[
                TeacherExerciseSubmissionResponse(
                    exercise_id=answer.exercise_id,
                    representation=ProgramRepresentation.model_validate(answer.representation),
                    grading_status=answer.grading_status,
                    is_correct=answer.is_correct if answer.grading_status == "evaluated" else None,
                    feedback=answer.feedback,
                    duration_seconds=exercise_times.get(answer.exercise_id),
                    duration=TaskService._format_duration(exercise_times.get(answer.exercise_id)),
                    average_duration_seconds=average_times.get(answer.exercise_id),
                    average_duration=TaskService._format_duration(average_times.get(answer.exercise_id)),
                )
                for answer in submission.answers
            ],
            elapsed_seconds=elapsed_seconds,
        )

    @staticmethod
    def _format_duration(seconds: float | None) -> str:
        if seconds is None or seconds <= 0:
            return "-"
        rounded_seconds = int(round(seconds))
        if rounded_seconds == 0:
            return "-"
        hours, remainder = divmod(rounded_seconds, 3600)
        minutes, remaining_seconds = divmod(remainder, 60)
        parts = []
        if hours:
            parts.append(f"{hours}h")
        if minutes:
            parts.append(f"{minutes}m")
        if remaining_seconds or not parts:
            parts.append(f"{remaining_seconds}s")
        return " ".join(parts)

    def _exercise_time_by_student(
        self,
        attempts: list[ExerciseAttempt],
        now: datetime,
    ) -> dict[str, dict[str, int]]:
        timing: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for attempt in attempts:
            timing[attempt.student_id][attempt.exercise_id] += self._effective_attempt_duration(attempt, now)
        return {student_id: dict(exercise_times) for student_id, exercise_times in timing.items()}

    def _time_by_student_task(
        self,
        attempts: list[ExerciseAttempt],
        now: datetime,
    ) -> dict[tuple[str, str], int]:
        timing: dict[tuple[str, str], int] = defaultdict(int)
        for attempt in attempts:
            timing[(attempt.student_id, attempt.task_id)] += self._effective_attempt_duration(attempt, now)
        return dict(timing)

    def _average_time_by_exercise(self, task_id: str) -> dict[str, float]:
        return {
            exercise_id: average
            for exercise_id, _, average, _ in self.tasks.get_exercise_time_metrics(task_id)
            if average is not None
        }

    def _exercise_time_metrics(self, task: Task) -> list[ExerciseTimeMetricResponse]:
        stored_metrics = {
            exercise_id: (completed_attempts, average_seconds, total_seconds)
            for exercise_id, completed_attempts, average_seconds, total_seconds
            in self.tasks.get_exercise_time_metrics(task.id)
        }
        return [
            ExerciseTimeMetricResponse(
                exercise_id=exercise.id,
                title=exercise.title,
                position=exercise.position,
                completed_attempts=stored_metrics.get(exercise.id, (0, None, 0))[0],
                average_duration_seconds=stored_metrics.get(exercise.id, (0, None, 0))[1],
                average_duration=self._format_duration(
                    stored_metrics.get(exercise.id, (0, None, 0))[1]
                ),
                total_duration_seconds=stored_metrics.get(exercise.id, (0, None, 0))[2],
            )
            for exercise in task.exercises
        ]

    def _class_progress_snapshot(
        self,
        class_id: str,
        attempts: list[ExerciseAttempt],
        now: datetime,
    ) -> tuple[
        list[StudentCurrentProgressResponse],
        list[TaskProgressDistributionResponse],
        dict[str, StudentCurrentProgressResponse],
    ]:
        students = self.tasks.get_class_students(class_id)
        progress_rows = self.tasks.get_class_progress(class_id)
        task_counts = self.tasks.get_class_task_counts(class_id)
        time_by_student_task = self._time_by_student_task(attempts, now)

        latest_progress: dict[str, tuple[TaskProgress, Task, Topic | None]] = {}
        completed_by_student_topic: dict[tuple[str, str | None], set[str]] = defaultdict(set)
        for progress, task, topic in progress_rows:
            previous = latest_progress.get(progress.user_id)
            if previous is None or (
                self._as_utc(progress.updated_at),
                progress.id,
            ) > (
                self._as_utc(previous[0].updated_at),
                previous[0].id,
            ):
                latest_progress[progress.user_id] = (progress, task, topic)
            if progress.status.lower() in {"completed", "complete", "done"}:
                completed_by_student_topic[(progress.user_id, task.topic_id)].add(task.id)

        current_attempts: dict[tuple[str, str], ExerciseAttempt] = {}
        for attempt in attempts:
            if attempt.status not in {"in_progress", "paused"}:
                continue
            key = (attempt.student_id, attempt.task_id)
            previous = current_attempts.get(key)
            current_started_at = self._as_utc(attempt.last_started_at or attempt.started_at)
            previous_started_at = (
                self._as_utc(previous.last_started_at or previous.started_at)
                if previous is not None
                else None
            )
            if previous is None or (current_started_at, attempt.id) > (previous_started_at, previous.id):
                current_attempts[key] = attempt

        progress_responses: list[StudentCurrentProgressResponse] = []
        progress_by_student: dict[str, StudentCurrentProgressResponse] = {}
        distribution_counts: dict[tuple[object, ...], int] = defaultdict(int)
        distribution_values: dict[tuple[object, ...], TaskProgressDistributionResponse] = {}

        for student in students:
            current = latest_progress.get(student.id)
            if current is None:
                response = StudentCurrentProgressResponse(
                    student_id=student.id,
                    student_name=student.full_name,
                    student_email=student.email,
                    topic_id=None,
                    topic_name=None,
                    topic_order=None,
                    task_id=None,
                    task_title=None,
                    task_order=None,
                    current_exercise_id=None,
                    current_exercise_title=None,
                    completed_tasks=0,
                    total_tasks=0,
                    progress_percentage=0,
                    activity_status="not_started",
                    time_spent_seconds=0,
                    formatted_time="-",
                )
                distribution_key = (None, None, None, None, "not_started")
                distribution_item = TaskProgressDistributionResponse(
                    topic_id=None,
                    topic_name=None,
                    topic_order=None,
                    task_id=None,
                    task_title=None,
                    task_order=None,
                    activity_status="not_started",
                    student_count=0,
                )
            else:
                progress, task, topic = current
                total_tasks = task_counts.get(task.topic_id, 0)
                completed_tasks = len(completed_by_student_topic[(student.id, task.topic_id)])
                progress_percentage = (
                    round(completed_tasks * 100.0 / total_tasks, 2)
                    if total_tasks
                    else 0.0
                )
                activity_status = self._progress_activity_status(progress, now)
                current_attempt = current_attempts.get((student.id, task.id))
                exercise = self._current_exercise(task, progress, current_attempt)
                time_spent = time_by_student_task.get((student.id, task.id), 0)
                response = StudentCurrentProgressResponse(
                    student_id=student.id,
                    student_name=student.full_name,
                    student_email=student.email,
                    topic_id=topic.id if topic is not None else None,
                    topic_name=topic.name if topic is not None else None,
                    topic_order=topic.position if topic is not None else None,
                    task_id=task.id,
                    task_title=task.title,
                    task_order=task.position,
                    current_exercise_id=exercise.id if exercise is not None else None,
                    current_exercise_title=exercise.title if exercise is not None else None,
                    completed_tasks=completed_tasks,
                    total_tasks=total_tasks,
                    progress_percentage=progress_percentage,
                    activity_status=activity_status,
                    time_spent_seconds=time_spent,
                    formatted_time=self._format_duration(time_spent),
                )
                distribution_key = (
                    topic.id if topic is not None else None,
                    topic.name if topic is not None else None,
                    topic.position if topic is not None else None,
                    task.id,
                    task.title,
                    task.position,
                    activity_status,
                )
                distribution_item = TaskProgressDistributionResponse(
                    topic_id=topic.id if topic is not None else None,
                    topic_name=topic.name if topic is not None else None,
                    topic_order=topic.position if topic is not None else None,
                    task_id=task.id,
                    task_title=task.title,
                    task_order=task.position,
                    activity_status=activity_status,
                    student_count=0,
                )
            progress_responses.append(response)
            progress_by_student[student.id] = response
            distribution_counts[distribution_key] += 1
            distribution_values[distribution_key] = distribution_item

        distribution = [
            distribution_values[key].model_copy(update={"student_count": count})
            for key, count in distribution_counts.items()
        ]
        distribution.sort(
            key=lambda item: (
                item.topic_order is None,
                item.topic_order if item.topic_order is not None else 0,
                item.task_order is None,
                item.task_order if item.task_order is not None else 0,
                item.activity_status,
            )
        )
        return progress_responses, distribution, progress_by_student

    def _progress_activity_status(self, progress: TaskProgress, now: datetime) -> str:
        normalized_status = progress.status.lower()
        if normalized_status in {"completed", "complete", "done"}:
            return "completed"
        if normalized_status in {"paused", "stopped", "inactive"}:
            return "stopped"
        if now - self._as_utc(progress.updated_at) > timedelta(minutes=5):
            return "stopped"
        return "in_progress"

    @staticmethod
    def _current_exercise(
        task: Task,
        progress: TaskProgress,
        attempt: ExerciseAttempt | None,
    ) -> Exercise | None:
        if isinstance(progress.current_step, str):
            exercise = next((item for item in task.exercises if item.id == progress.current_step), None)
            if exercise is not None:
                return exercise
        elif isinstance(progress.current_step, int):
            exercise = next((item for item in task.exercises if item.position == progress.current_step), None)
            if exercise is not None:
                return exercise
        if attempt is not None:
            return next((item for item in task.exercises if item.id == attempt.exercise_id), None)
        return None

    def _active_interval_seconds(self, attempt: ExerciseAttempt, now: datetime) -> int:
        if attempt.last_started_at is None:
            return 0
        started_at = self._as_utc(attempt.last_started_at)
        if now < started_at:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Server time precedes the recorded exercise start",
            )
        return int((now - started_at).total_seconds())

    def _effective_attempt_duration(self, attempt: ExerciseAttempt, now: datetime) -> int:
        return attempt.duration_seconds + (
            self._active_interval_seconds(attempt, now)
            if attempt.status == "in_progress"
            else 0
        )

    def _accumulate_attempt_time(self, attempt: ExerciseAttempt, now: datetime) -> None:
        attempt.duration_seconds += self._active_interval_seconds(attempt, now)
        attempt.last_started_at = None

    def _finish_active_exercise_attempts(self, task_id: str, student_id: str, completed_at: datetime) -> None:
        for attempt in self.tasks.get_active_exercise_attempts(task_id, student_id):
            if attempt.status == "in_progress":
                self._accumulate_attempt_time(attempt, completed_at)
            attempt.status = "completed"
            attempt.last_started_at = None
            attempt.completed_at = completed_at

    def _upsert_task_progress(
        self,
        task: Task,
        student: User,
        current_step: str,
        activity_status: str,
        updated_at: datetime,
    ) -> TaskProgress:
        progress = self.tasks.get_task_progress_for_user(task.id, student.id)
        if progress is None:
            progress = TaskProgress(
                task_id=task.id,
                user_id=student.id,
                full_name=student.full_name,
                role=student.role.value,
                current_step=current_step,
                points=0,
                elapsed_seconds=0,
                status=activity_status,
            )
        else:
            progress.full_name = student.full_name
            progress.role = student.role.value
            progress.current_step = current_step
            progress.status = activity_status
        progress.updated_at = updated_at
        self.database.add(progress)
        return progress

    def _exercise_attempt_response(
        self,
        attempt: ExerciseAttempt,
        now: datetime,
    ) -> ExerciseAttemptResponse:
        duration_seconds = self._effective_attempt_duration(attempt, now)
        return ExerciseAttemptResponse(
            id=attempt.id,
            task_id=attempt.task_id,
            exercise_id=attempt.exercise_id,
            attempt_number=attempt.attempt_number,
            started_at=self._as_utc(attempt.started_at),
            completed_at=self._as_utc(attempt.completed_at) if attempt.completed_at is not None else None,
            duration_seconds=duration_seconds,
            duration=self._format_duration(duration_seconds),
            status=attempt.status,
        )

    @staticmethod
    def _get_task_exercise(task: Task, exercise_id: str) -> Exercise:
        for exercise in task.exercises:
            if exercise.id == exercise_id:
                return exercise
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found")

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _validate_task_topic(self, topic_id: str | None, class_id: str) -> Topic | None:
        if topic_id is None:
            return None
        topic = self.tasks.get_topic(topic_id)
        if topic is None or topic.class_id != class_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Topic must belong to the task's class",
            )
        return topic

    @staticmethod
    def _now_utc() -> datetime:
        return datetime.now(timezone.utc)

    def _require_owned_class(self, class_id: str, current_user: User) -> Class:
        school_class = self.database.get(Class, class_id)
        if school_class is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
        if current_user.role != UserRole.ADMIN and school_class.teacher_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this class")
        return school_class

    def _require_task_access(self, task: Task, current_user: User) -> None:
        if current_user.role == UserRole.ADMIN:
            return
        if current_user.role == UserRole.TEACHER:
            if task.created_by_id != current_user.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this task")
            return
        if task.class_id is None:
            return
        enrollment = self.database.scalar(
            select(ClassEnrollment).where(
                ClassEnrollment.class_id == task.class_id,
                ClassEnrollment.user_id == current_user.id,
            )
        )
        if enrollment is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student is not enrolled in this task's class")

    @staticmethod
    def _task_progress_response(progress: TaskProgress) -> TaskProgressResponse:
        return TaskProgressResponse(
            task_id=progress.task_id,
            user_id=progress.user_id,
            full_name=progress.full_name,
            role=UserRole(progress.role),
            current_step=progress.current_step,
            points=progress.points,
            elapsed_seconds=progress.elapsed_seconds,
            status=progress.status,
            updated_at=TaskService._as_utc(progress.updated_at),
        )

    @staticmethod
    def _require_teacher(user: User) -> None:
        if user.role not in {UserRole.TEACHER, UserRole.ADMIN}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher or administrator role required")

    @staticmethod
    def _require_student(user: User) -> None:
        if user.role != UserRole.STUDENT:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student role required")

    @staticmethod
    def _teacher_task(task: Task) -> TaskTeacherResponse:
        return TaskTeacherResponse(
            id=task.id,
            class_id=task.class_id,
            topic_id=task.topic_id,
            topic_name=task.topic.name if task.topic is not None else None,
            topic_position=task.topic.position if task.topic is not None else None,
            position=task.position,
            title=task.title,
            description=task.description,
            due_at=TaskService._as_utc(task.due_at),
            created_by_id=task.created_by_id,
            created_at=TaskService._as_utc(task.created_at),
            exercises=[
                ExerciseTeacherResponse(
                    id=exercise.id,
                    title=exercise.title,
                    learning_objective=exercise.learning_objective,
                    prompt=exercise.prompt,
                    position=exercise.position,
                    starter_representation=ProgramRepresentation.model_validate(exercise.starter_representation),
                    reference_representation=ProgramRepresentation.model_validate(
                        exercise.reference_representation
                    ),
                )
                for exercise in task.exercises
            ],
        )

    @staticmethod
    def _student_task(task: Task) -> TaskStudentResponse:
        return TaskStudentResponse(
            id=task.id,
            class_id=task.class_id,
            topic_id=task.topic_id,
            topic_name=task.topic.name if task.topic is not None else None,
            topic_position=task.topic.position if task.topic is not None else None,
            position=task.position,
            title=task.title,
            description=task.description,
            due_at=TaskService._as_utc(task.due_at),
            exercises=[
                ExerciseStudentResponse(
                    id=exercise.id,
                    title=exercise.title,
                    learning_objective=exercise.learning_objective,
                    prompt=exercise.prompt,
                    position=exercise.position,
                    starter_representation=ProgramRepresentation.model_validate(
                        exercise.starter_representation
                    ),
                )
                for exercise in task.exercises
            ],
        )
