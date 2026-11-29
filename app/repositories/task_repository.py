from sqlalchemy import and_, case, distinct, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.domain import (
    ClassEnrollment,
    ExerciseAttempt,
    ExerciseSubmission,
    Grade,
    Task,
    TaskProgress,
    TaskSubmission,
    Topic,
    User,
)


class TaskRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def get_by_id(self, task_id: str) -> Task | None:
        statement = (
            select(Task)
            .where(Task.id == task_id)
            .options(selectinload(Task.exercises), selectinload(Task.topic))
        )
        return self.database.scalar(statement)

    def get_all(self, *, created_by_id: str | None = None, enrolled_user_id: str | None = None) -> list[Task]:
        statement = select(Task).options(selectinload(Task.exercises), selectinload(Task.topic))
        if created_by_id is not None:
            statement = statement.where(Task.created_by_id == created_by_id)
        if enrolled_user_id is not None:
            statement = statement.where(
                or_(
                    Task.class_id.is_(None),
                    Task.class_id.in_(
                        select(ClassEnrollment.class_id).where(ClassEnrollment.user_id == enrolled_user_id)
                    ),
                )
            )
        statement = statement.order_by(Task.due_at, Task.id)
        return list(self.database.scalars(statement).unique())

    def get_topic(self, topic_id: str) -> Topic | None:
        return self.database.get(Topic, topic_id)

    def get_next_task_position(self, topic_id: str | None) -> int:
        if topic_id is None:
            return 0
        statement = select(func.coalesce(func.max(Task.position), -1) + 1).where(Task.topic_id == topic_id)
        return int(self.database.scalar(statement) or 0)

    def task_position_exists(
        self,
        topic_id: str | None,
        position: int,
        *,
        exclude_task_id: str | None = None,
    ) -> bool:
        if topic_id is None:
            return False
        statement = select(Task.id).where(Task.topic_id == topic_id, Task.position == position)
        if exclude_task_id is not None:
            statement = statement.where(Task.id != exclude_task_id)
        return self.database.scalar(statement.limit(1)) is not None

    def create(self, task: Task) -> Task:
        self.database.add(task)
        self.database.commit()
        return self.get_by_id(task.id) or task

    def update(self, task: Task) -> Task:
        self.database.commit()
        return self.get_by_id(task.id) or task

    def delete(self, task: Task) -> None:
        self.database.delete(task)
        self.database.commit()

    def has_submissions(self, task_id: str) -> bool:
        statement = select(TaskSubmission.id).where(TaskSubmission.task_id == task_id).limit(1)
        return self.database.scalar(statement) is not None

    def count_submissions(self, task_id: str, student_id: str) -> int:
        statement = select(func.count()).select_from(TaskSubmission).where(
            TaskSubmission.task_id == task_id,
            TaskSubmission.student_id == student_id,
            TaskSubmission.grading_status.in_(("pending", "evaluated")),
        )
        return int(self.database.scalar(statement) or 0)

    def create_submission(self, submission: TaskSubmission) -> TaskSubmission:
        self.database.add(submission)
        self.database.commit()
        self.database.refresh(submission)
        return submission

    def get_submission_for_grading(self, submission_id: str) -> TaskSubmission | None:
        statement = (
            select(TaskSubmission)
            .where(TaskSubmission.id == submission_id)
            .options(
                selectinload(TaskSubmission.answers).selectinload(ExerciseSubmission.exercise),
            )
        )
        return self.database.scalar(statement)

    def get_grade(self, task_id: str, student_id: str) -> Grade | None:
        statement = select(Grade).where(
            Grade.task_id == task_id,
            Grade.student_id == student_id,
        )
        return self.database.scalar(statement)

    def get_student_submissions(self, task_id: str, student_id: str) -> list[TaskSubmission]:
        statement = (
            select(TaskSubmission)
            .where(TaskSubmission.task_id == task_id, TaskSubmission.student_id == student_id)
            .options(selectinload(TaskSubmission.answers))
            .order_by(TaskSubmission.attempt_number)
        )
        return list(self.database.scalars(statement))

    def get_all_submissions(
        self,
        task_id: str,
    ) -> list[tuple[TaskSubmission, User, Grade | None, TaskProgress | None]]:
        statement = (
            select(TaskSubmission, User, Grade, TaskProgress)
            .join(User, User.id == TaskSubmission.student_id)
            .outerjoin(
                Grade,
                and_(
                    Grade.task_id == TaskSubmission.task_id,
                    Grade.student_id == TaskSubmission.student_id,
                ),
            )
            .outerjoin(
                TaskProgress,
                and_(
                    TaskProgress.task_id == TaskSubmission.task_id,
                    TaskProgress.user_id == TaskSubmission.student_id,
                ),
            )
            .where(TaskSubmission.task_id == task_id)
            .options(
                selectinload(TaskSubmission.answers),
            )
            .order_by(TaskSubmission.submitted_at, TaskSubmission.id)
        )
        return list(self.database.execute(statement).all())

    def get_submission_detail(
        self,
        task_id: str,
        submission_id: str,
    ) -> tuple[TaskSubmission, User, Grade | None, TaskProgress | None] | None:
        statement = (
            select(TaskSubmission, User, Grade, TaskProgress)
            .join(User, User.id == TaskSubmission.student_id)
            .outerjoin(
                Grade,
                and_(
                    Grade.task_id == TaskSubmission.task_id,
                    Grade.student_id == TaskSubmission.student_id,
                ),
            )
            .outerjoin(
                TaskProgress,
                and_(
                    TaskProgress.task_id == TaskSubmission.task_id,
                    TaskProgress.user_id == TaskSubmission.student_id,
                ),
            )
            .where(
                TaskSubmission.task_id == task_id,
                TaskSubmission.id == submission_id,
            )
            .options(
                selectinload(TaskSubmission.answers).selectinload(ExerciseSubmission.exercise),
            )
        )
        return self.database.execute(statement).one_or_none()

    def get_latest_exercise_attempt(
        self,
        task_id: str,
        exercise_id: str,
        student_id: str,
    ) -> ExerciseAttempt | None:
        statement = (
            select(ExerciseAttempt)
            .where(
                ExerciseAttempt.task_id == task_id,
                ExerciseAttempt.exercise_id == exercise_id,
                ExerciseAttempt.student_id == student_id,
            )
            .order_by(ExerciseAttempt.attempt_number.desc())
            .limit(1)
        )
        return self.database.scalar(statement)

    def count_exercise_attempts(self, exercise_id: str, student_id: str) -> int:
        statement = select(func.count(ExerciseAttempt.id)).where(
            ExerciseAttempt.exercise_id == exercise_id,
            ExerciseAttempt.student_id == student_id,
        )
        return int(self.database.scalar(statement) or 0)

    def save_exercise_attempt(self, attempt: ExerciseAttempt) -> ExerciseAttempt:
        self.database.add(attempt)
        self.database.commit()
        self.database.refresh(attempt)
        return attempt

    def get_active_exercise_attempts(self, task_id: str, student_id: str) -> list[ExerciseAttempt]:
        statement = select(ExerciseAttempt).where(
            ExerciseAttempt.task_id == task_id,
            ExerciseAttempt.student_id == student_id,
            ExerciseAttempt.status.in_(("in_progress", "paused")),
        )
        return list(self.database.scalars(statement))

    def get_exercise_attempts(
        self,
        task_id: str,
        *,
        student_id: str | None = None,
    ) -> list[ExerciseAttempt]:
        statement = select(ExerciseAttempt).where(ExerciseAttempt.task_id == task_id)
        if student_id is not None:
            statement = statement.where(ExerciseAttempt.student_id == student_id)
        statement = statement.order_by(
            ExerciseAttempt.exercise_id,
            ExerciseAttempt.student_id,
            ExerciseAttempt.attempt_number,
        )
        return list(self.database.scalars(statement))

    def get_class_exercise_attempts(self, class_id: str) -> list[ExerciseAttempt]:
        statement = (
            select(ExerciseAttempt)
            .join(Task, Task.id == ExerciseAttempt.task_id)
            .where(Task.class_id == class_id)
        )
        return list(self.database.scalars(statement))

    def get_exercise_time_metrics(self, task_id: str) -> list[tuple[str, int, float | None, int]]:
        statement = (
            select(
                ExerciseAttempt.exercise_id,
                func.count(ExerciseAttempt.id),
                func.avg(ExerciseAttempt.duration_seconds),
                func.coalesce(func.sum(ExerciseAttempt.duration_seconds), 0),
            )
            .where(ExerciseAttempt.task_id == task_id, ExerciseAttempt.status == "completed")
            .group_by(ExerciseAttempt.exercise_id)
        )
        return [
            (exercise_id, int(count), float(average) if average is not None else None, int(total))
            for exercise_id, count, average, total in self.database.execute(statement)
        ]

    def get_task_submission_metrics(self, task_id: str) -> tuple[int, int, int, int]:
        statement = select(
            func.count(TaskSubmission.id),
            func.count(distinct(TaskSubmission.student_id)),
            func.coalesce(
                func.sum(case((TaskSubmission.grading_status == "pending", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((TaskSubmission.grading_status == "evaluated", 1), else_=0)),
                0,
            ),
        ).where(TaskSubmission.task_id == task_id)
        total, students, pending, evaluated = self.database.execute(statement).one()
        return int(total), int(students), int(pending), int(evaluated)

    def count_class_students(self, class_id: str | None) -> int:
        if class_id is None:
            return 0
        statement = select(func.count(ClassEnrollment.user_id)).where(ClassEnrollment.class_id == class_id)
        return int(self.database.scalar(statement) or 0)

    def get_tracking_submissions(
        self,
        task_id: str,
        *,
        search: str | None = None,
        grading_status: str | None = None,
    ) -> list[tuple[TaskSubmission, User, Grade | None, TaskProgress | None]]:
        statement = (
            select(TaskSubmission, User, Grade, TaskProgress)
            .join(User, User.id == TaskSubmission.student_id)
            .outerjoin(
                Grade,
                and_(
                    Grade.task_id == TaskSubmission.task_id,
                    Grade.student_id == TaskSubmission.student_id,
                ),
            )
            .outerjoin(
                TaskProgress,
                and_(
                    TaskProgress.task_id == TaskSubmission.task_id,
                    TaskProgress.user_id == TaskSubmission.student_id,
                ),
            )
            .where(TaskSubmission.task_id == task_id)
        )
        if search and search.strip():
            search_term = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    User.full_name.ilike(search_term),
                    User.email.ilike(search_term),
                )
            )
        if grading_status is not None:
            statement = statement.where(TaskSubmission.grading_status == grading_status)
        statement = statement.order_by(TaskSubmission.submitted_at.desc(), TaskSubmission.id)
        return list(self.database.execute(statement).all())

    def get_task_progress_for_user(self, task_id: str, user_id: str) -> TaskProgress | None:
        statement = select(TaskProgress).where(
            TaskProgress.task_id == task_id,
            TaskProgress.user_id == user_id,
        )
        return self.database.scalar(statement)

    def get_student_progress(self, task_id: str) -> list[TaskProgress]:
        statement = (
            select(TaskProgress)
            .where(TaskProgress.task_id == task_id, TaskProgress.role == "student")
            .order_by(TaskProgress.full_name, TaskProgress.user_id)
        )
        return list(self.database.scalars(statement))

    def get_class_students(self, class_id: str) -> list[User]:
        statement = (
            select(User)
            .join(ClassEnrollment, ClassEnrollment.user_id == User.id)
            .where(ClassEnrollment.class_id == class_id)
            .order_by(User.full_name, User.id)
        )
        return list(self.database.scalars(statement))

    def get_class_progress(self, class_id: str) -> list[tuple[TaskProgress, Task, Topic | None]]:
        statement = (
            select(TaskProgress, Task, Topic)
            .join(Task, Task.id == TaskProgress.task_id)
            .outerjoin(Topic, Topic.id == Task.topic_id)
            .where(Task.class_id == class_id, TaskProgress.role == "student")
            .options(selectinload(Task.exercises))
            .order_by(TaskProgress.user_id, TaskProgress.updated_at, TaskProgress.id)
        )
        return list(self.database.execute(statement).all())

    def get_class_task_counts(self, class_id: str) -> dict[str | None, int]:
        statement = (
            select(Task.topic_id, func.count(Task.id))
            .where(Task.class_id == class_id)
            .group_by(Task.topic_id)
        )
        return {topic_id: int(count) for topic_id, count in self.database.execute(statement)}

    def save_progress(self, progress: TaskProgress) -> TaskProgress:
        self.database.add(progress)
        self.database.commit()
        self.database.refresh(progress)
        return progress
