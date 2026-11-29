import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
    UserRole,
)
from app.models.schemas import (
    ExerciseGradeInput,
    ExerciseInput,
    ExerciseStudentResponse,
    ExerciseSubmissionResponse,
    ExerciseTeacherResponse,
    ProgramRepresentation,
    TaskGradeInput,
    TaskProgressResponse,
    TaskProgressUpdate,
    TaskStudentResponse,
    TaskSubmissionCreate,
    TaskSubmissionResponse,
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
        task = Task(
            title=payload.title,
            description=payload.description,
            due_at=payload.due_at,
            created_by_id=current_user.id,
            class_id=school_class.id,
            exercises=self._build_exercises(payload.exercises),
        )
        return self._teacher_task(self.tasks.create(task))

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
        task.title = payload.title
        task.description = payload.description
        task.due_at = payload.due_at
        task.class_id = school_class.id
        task.exercises.clear()
        self.database.flush()
        task.exercises.extend(self._build_exercises(payload.exercises))
        return self._teacher_task(self.tasks.update(task))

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
        submitted_at = datetime.now(timezone.utc)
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
            submission = self.tasks.create_submission(submission)
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The representation could not be recorded",
            ) from exc

        return self._student_submission(submission)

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
            )
        else:
            progress.full_name = current_user.full_name
            progress.role = current_user.role.value
            progress.current_step = payload.current_step
            progress.points = payload.points
            progress.elapsed_seconds = payload.elapsed_seconds
            progress.status = payload.status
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
        return [
            self._teacher_submission(
                submission,
                student,
                self.tasks.get_grade(task_id, student.id),
            )
            for submission, student in rows
        ]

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
    ) -> TeacherTaskSubmissionResponse:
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
                )
                for answer in submission.answers
            ],
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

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
