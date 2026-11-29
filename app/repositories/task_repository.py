from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.domain import ClassEnrollment, ExerciseSubmission, Grade, Task, TaskProgress, TaskSubmission, User


class TaskRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def get_by_id(self, task_id: str) -> Task | None:
        statement = select(Task).where(Task.id == task_id).options(selectinload(Task.exercises))
        return self.database.scalar(statement)

    def get_all(self, *, created_by_id: str | None = None, enrolled_user_id: str | None = None) -> list[Task]:
        statement = select(Task).options(selectinload(Task.exercises))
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

    def get_all_submissions(self, task_id: str) -> list[tuple[TaskSubmission, User]]:
        statement = (
            select(TaskSubmission, User)
            .join(User, User.id == TaskSubmission.student_id)
            .where(TaskSubmission.task_id == task_id)
            .options(
                selectinload(TaskSubmission.answers),
                selectinload(TaskSubmission.task),
            )
            .order_by(TaskSubmission.submitted_at, TaskSubmission.id)
        )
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

    def save_progress(self, progress: TaskProgress) -> TaskProgress:
        self.database.add(progress)
        self.database.commit()
        self.database.refresh(progress)
        return progress
