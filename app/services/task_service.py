import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.domain import (
    Exercise,
    ExerciseSubmission,
    ScoreTransaction,
    Task,
    TaskSubmission,
    User,
    UserRole,
)
from app.models.schemas import (
    ExerciseEvaluationInput,
    ExerciseAttemptContext,
    ExerciseEvaluationContext,
    ExerciseInput,
    ExerciseStudentResponse,
    ExerciseSubmissionResponse,
    ExerciseTeacherResponse,
    ProgramRepresentation,
    ScoreTransactionResponse,
    TaskEvaluationInput,
    TaskAttemptContext,
    TaskEvaluationContext,
    TaskStudentResponse,
    TaskSubmissionCreate,
    TaskSubmissionResponse,
    TaskTeacherResponse,
    TaskWrite,
    TeacherExerciseSubmissionResponse,
    TeacherTaskSubmissionResponse,
)
from app.repositories.score_repository import ScoreRepository
from app.repositories.task_repository import TaskRepository

MAX_SUBMISSION_ATTEMPTS = 4


class TaskService:
    def __init__(self, database: Session) -> None:
        self.database = database
        self.tasks = TaskRepository(database)
        self.scores = ScoreRepository(database)

    def list_tasks(self, current_user: User) -> list[TaskTeacherResponse] | list[TaskStudentResponse]:
        tasks = self.tasks.get_all()
        if current_user.role == UserRole.TEACHER:
            return [self._teacher_task(task) for task in tasks]
        return [self._student_task(task) for task in tasks]

    def get_task(self, task_id: str, current_user: User) -> TaskTeacherResponse | TaskStudentResponse:
        task = self._get_task(task_id)
        if current_user.role == UserRole.TEACHER:
            return self._teacher_task(task)
        return self._student_task(task)

    def create_task(self, payload: TaskWrite, current_user: User) -> TaskTeacherResponse:
        self._require_teacher(current_user)
        self._validate_task_payload(payload)
        task = Task(
            id=str(uuid.uuid4()),
            title=payload.title,
            description=payload.description,
            total_points=payload.total_points,
            due_at=payload.due_at,
            created_by_id=current_user.id,
            exercises=self._build_exercises(payload.exercises),
        )
        return self._teacher_task(self.tasks.create(task))

    def update_task(self, task_id: str, payload: TaskWrite, current_user: User) -> TaskTeacherResponse:
        self._require_teacher(current_user)
        task = self._get_task(task_id)
        if self.tasks.has_submissions(task.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A task cannot be changed after students have submitted representations",
            )
        self._validate_task_payload(payload)
        task.title = payload.title
        task.description = payload.description
        task.total_points = payload.total_points
        task.due_at = payload.due_at
        task.exercises.clear()
        self.database.flush()
        task.exercises.extend(self._build_exercises(payload.exercises))
        return self._teacher_task(self.tasks.update(task))

    def submit(
        self,
        task_id: str,
        payload: TaskSubmissionCreate,
        current_user: User,
    ) -> TaskSubmissionResponse:
        self._require_student(current_user)
        task = self._get_task(task_id)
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
                is_correct=False,
                points_awarded=0,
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
            score_points=0,
            points_added=0,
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
                detail="The representation could not be recorded; retry if attempts remain",
            ) from exc

        return self._student_submission(
            submission,
            best_score=self.tasks.best_score(task.id, current_user.id),
        )

    def get_my_submissions(self, task_id: str, current_user: User) -> list[TaskSubmissionResponse]:
        self._require_student(current_user)
        self._get_task(task_id)
        submissions = self.tasks.get_student_submissions(task_id, current_user.id)
        best_score = self.tasks.best_score(task_id, current_user.id)
        return [self._student_submission(submission, best_score=best_score) for submission in submissions]

    def get_task_submissions(
        self,
        task_id: str,
        current_user: User,
    ) -> list[TeacherTaskSubmissionResponse]:
        self._require_teacher(current_user)
        self._get_task(task_id)
        rows = self.tasks.get_all_submissions(task_id)
        return [
            TeacherTaskSubmissionResponse(
                id=submission.id,
                student_id=student.id,
                student_name=student.full_name,
                student_email=student.email,
                attempt_number=submission.attempt_number,
                submitted_at=self._as_utc(submission.submitted_at),
                grading_status=submission.grading_status,
                score_points=submission.score_points if submission.grading_status == "evaluated" else None,
                points_added=submission.points_added,
                feedback=submission.feedback,
                answers=[
                    TeacherExerciseSubmissionResponse(
                        exercise_id=answer.exercise_id,
                        representation=ProgramRepresentation.model_validate(answer.representation),
                        grading_status=answer.grading_status,
                        is_correct=answer.is_correct if answer.grading_status == "evaluated" else None,
                        points_awarded=answer.points_awarded,
                        feedback=answer.feedback,
                    )
                    for answer in submission.answers
                ],
            )
            for submission, student in rows
        ]

    def record_ai_evaluation(
        self,
        submission_id: str,
        evaluation: TaskEvaluationInput,
    ) -> TaskSubmissionResponse:
        submission = self.tasks.get_submission_for_evaluation(submission_id)
        if submission is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
        if submission.grading_status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This submission has already been evaluated",
            )

        exercises_by_id = {answer.exercise_id: answer.exercise for answer in submission.answers}
        grades_by_id = {answer.exercise_id: answer for answer in evaluation.answers}
        if set(grades_by_id) != set(exercises_by_id):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Evaluation must include exactly one result for every submitted exercise",
            )

        total_points = 0
        for exercise_id, grade in grades_by_id.items():
            exercise = exercises_by_id[exercise_id]
            if grade.points_awarded > exercise.points:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Awarded points cannot exceed the exercise weight",
                )
            total_points += grade.points_awarded
        if total_points > submission.task.total_points:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Awarded points cannot exceed the task total",
            )

        previous_best = self.tasks.best_score(submission.task_id, submission.student_id)
        points_added = max(0, total_points - previous_best)
        for answer in submission.answers:
            grade: ExerciseEvaluationInput = grades_by_id[answer.exercise_id]
            answer.grading_status = "evaluated"
            answer.is_correct = grade.is_correct
            answer.points_awarded = grade.points_awarded
            answer.feedback = grade.feedback

        student = self.database.get(User, submission.student_id)
        if student is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
        submission.grading_status = "evaluated"
        submission.score_points = total_points
        submission.points_added = points_added
        submission.feedback = evaluation.feedback
        student.score += points_added
        submission.score_transaction = ScoreTransaction(
            id=str(uuid.uuid4()),
            user_id=student.id,
            task_id=submission.task_id,
            points_delta=points_added,
            reason="programming_task_evaluated",
        )
        self.database.commit()
        self.database.refresh(submission)
        return self._student_submission(
            submission,
            best_score=max(previous_best, total_points),
        )

    def get_ai_evaluation_context(self, submission_id: str) -> TaskEvaluationContext:
        submission = self.tasks.get_submission_for_evaluation(submission_id)
        if submission is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
        if submission.grading_status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only pending submissions can be sent for evaluation",
            )

        previous_submissions = self.tasks.get_student_submissions(
            submission.task_id,
            submission.student_id,
        )
        previous_attempts = [
            TaskAttemptContext(
                attempt_number=previous.attempt_number,
                grading_status=previous.grading_status,
                feedback=previous.feedback,
                answers=[
                    ExerciseAttemptContext(
                        exercise_id=answer.exercise_id,
                        representation=ProgramRepresentation.model_validate(answer.representation),
                        grading_status=answer.grading_status,
                        feedback=answer.feedback,
                    )
                    for answer in previous.answers
                ],
            )
            for previous in previous_submissions
            if previous.attempt_number < submission.attempt_number
        ]
        return TaskEvaluationContext(
            submission_id=submission.id,
            task_id=submission.task_id,
            student_id=submission.student_id,
            attempt_number=submission.attempt_number,
            exercises=[
                ExerciseEvaluationContext(
                    exercise_id=answer.exercise_id,
                    title=answer.exercise.title,
                    learning_objective=answer.exercise.learning_objective,
                    prompt=answer.exercise.prompt,
                    maximum_points=answer.exercise.points,
                    starter_representation=ProgramRepresentation.model_validate(
                        answer.exercise.starter_representation
                    ),
                    reference_representation=ProgramRepresentation.model_validate(
                        answer.exercise.reference_representation
                    ),
                    student_representation=ProgramRepresentation.model_validate(answer.representation),
                )
                for answer in submission.answers
            ],
            previous_attempts=previous_attempts,
        )

    def get_score_history(self, current_user: User) -> list[ScoreTransactionResponse]:
        transactions = self.scores.get_user_history(current_user.id)
        return [
            ScoreTransactionResponse(
                id=transaction.id,
                task_id=transaction.task_id,
                submission_id=transaction.submission_id,
                points_delta=transaction.points_delta,
                reason=transaction.reason,
                created_at=self._as_utc(transaction.created_at),
            )
            for transaction in transactions
        ]

    def _get_task(self, task_id: str) -> Task:
        task = self.tasks.get_by_id(task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        return task

    def _validate_task_payload(self, payload: TaskWrite) -> None:
        points_sum = sum(exercise.points for exercise in payload.exercises)
        if points_sum != payload.total_points:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="The sum of exercise points must equal the task total_points",
            )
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
                points=exercise.points,
                position=position,
            )
            for position, exercise in enumerate(exercises)
        ]

    @staticmethod
    def _student_submission(
        submission: TaskSubmission,
        *,
        best_score: int,
    ) -> TaskSubmissionResponse:
        is_evaluated = submission.grading_status == "evaluated"
        return TaskSubmissionResponse(
            id=submission.id,
            task_id=submission.task_id,
            attempt_number=submission.attempt_number,
            submitted_at=TaskService._as_utc(submission.submitted_at),
            grading_status=submission.grading_status,
            score_points=submission.score_points if is_evaluated else None,
            best_score=best_score,
            points_added=submission.points_added if is_evaluated else 0,
            attempts_remaining=max(0, MAX_SUBMISSION_ATTEMPTS - submission.attempt_number),
            feedback=submission.feedback,
            answers=[
                ExerciseSubmissionResponse(
                    exercise_id=answer.exercise_id,
                    representation=ProgramRepresentation.model_validate(answer.representation),
                    grading_status=answer.grading_status,
                    points_awarded=answer.points_awarded if answer.grading_status == "evaluated" else 0,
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

    @staticmethod
    def _require_teacher(user: User) -> None:
        if user.role != UserRole.TEACHER:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher role required")

    @staticmethod
    def _require_student(user: User) -> None:
        if user.role != UserRole.STUDENT:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student role required")

    @staticmethod
    def _teacher_task(task: Task) -> TaskTeacherResponse:
        return TaskTeacherResponse(
            id=task.id,
            title=task.title,
            description=task.description,
            total_points=task.total_points,
            due_at=TaskService._as_utc(task.due_at),
            created_by_id=task.created_by_id,
            created_at=TaskService._as_utc(task.created_at),
            exercises=[
                ExerciseTeacherResponse(
                    id=exercise.id,
                    title=exercise.title,
                    learning_objective=exercise.learning_objective,
                    prompt=exercise.prompt,
                    points=exercise.points,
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
            title=task.title,
            description=task.description,
            total_points=task.total_points,
            due_at=TaskService._as_utc(task.due_at),
            exercises=[
                ExerciseStudentResponse(
                    id=exercise.id,
                    title=exercise.title,
                    learning_objective=exercise.learning_objective,
                    prompt=exercise.prompt,
                    points=exercise.points,
                    position=exercise.position,
                    starter_representation=ProgramRepresentation.model_validate(
                        exercise.starter_representation
                    ),
                )
                for exercise in task.exercises
            ],
        )
