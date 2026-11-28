from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.domain import ClassEnrollment, ExerciseSubmission, Task, TaskSubmission, User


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
            statement = (
                statement.join(ClassEnrollment, ClassEnrollment.class_id == Task.class_id)
                .where(ClassEnrollment.user_id == enrolled_user_id)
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

    def best_score(self, task_id: str, student_id: str) -> int:
        statement = select(func.max(TaskSubmission.score_points)).where(
            TaskSubmission.task_id == task_id,
            TaskSubmission.student_id == student_id,
            TaskSubmission.grading_status == "evaluated",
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
                selectinload(TaskSubmission.score_transaction),
            )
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
