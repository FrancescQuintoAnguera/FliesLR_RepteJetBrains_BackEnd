from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.domain import ExerciseSubmission, Task, TaskSubmission, User


class TaskRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def get_by_id(self, task_id: str) -> Task | None:
        statement = select(Task).where(Task.id == task_id).options(selectinload(Task.exercises))
        return self.database.scalar(statement)

    def get_all(self) -> list[Task]:
        statement = select(Task).options(selectinload(Task.exercises)).order_by(Task.due_at, Task.id)
        return list(self.database.scalars(statement))

    def create(self, task: Task) -> Task:
        self.database.add(task)
        self.database.commit()
        return self.get_by_id(task.id) or task

    def update(self, task: Task) -> Task:
        self.database.commit()
        return self.get_by_id(task.id) or task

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

    def get_submission_for_evaluation(self, submission_id: str) -> TaskSubmission | None:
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
