import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UserRole(str, Enum):
    STUDENT = "student"
    TEACHER = "teacher"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[UserRole] = mapped_column(SqlEnum(UserRole, native_enum=False), nullable=False, default=UserRole.STUDENT)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_classes: Mapped[list["Class"]] = relationship(back_populates="teacher", cascade="all, delete-orphan")
    class_enrollments: Mapped[list["ClassEnrollment"]] = relationship(back_populates="student", cascade="all, delete-orphan")


class Class(Base):
    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    teacher: Mapped[User] = relationship(back_populates="created_classes")
    enrollments: Mapped[list["ClassEnrollment"]] = relationship(
        back_populates="school_class",
        cascade="all, delete-orphan",
    )
    tasks: Mapped[list["Task"]] = relationship(back_populates="school_class")


class ClassEnrollment(Base):
    __tablename__ = "class_enrollments"
    __table_args__ = (UniqueConstraint("class_id", "user_id", name="uq_class_enrollment"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    class_id: Mapped[str] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    school_class: Mapped[Class] = relationship(back_populates="enrollments")
    student: Mapped[User] = relationship(back_populates="class_enrollments")


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (CheckConstraint("total_points > 0", name="ck_tasks_total_points_positive"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    total_points: Mapped[int] = mapped_column(Integer, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    class_id: Mapped[str | None] = mapped_column(ForeignKey("classes.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    school_class: Mapped[Class | None] = relationship(back_populates="tasks")
    exercises: Mapped[list["Exercise"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="Exercise.position",
    )
    submissions: Mapped[list["TaskSubmission"]] = relationship(back_populates="task")


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint("points > 0", name="ck_exercises_points_positive"),
        UniqueConstraint("task_id", "position", name="uq_exercises_task_position"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    learning_objective: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    starter_representation: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    reference_representation: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    legacy_expected_answer: Mapped[str] = mapped_column(
        "expected_answer",
        Text,
        nullable=False,
        default="",
        server_default=text("''"),
    )
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    task: Mapped[Task] = relationship(back_populates="exercises")


class TaskSubmission(Base):
    __tablename__ = "task_submissions"
    __table_args__ = (UniqueConstraint("task_id", "student_id", "attempt_number", name="uq_submission_attempt"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    score_points: Mapped[int] = mapped_column(Integer, nullable=False)
    points_added: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grading_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    task: Mapped[Task] = relationship(back_populates="submissions")
    answers: Mapped[list["ExerciseSubmission"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    score_transaction: Mapped["ScoreTransaction | None"] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        uselist=False,
    )


class ExerciseSubmission(Base):
    __tablename__ = "exercise_submissions"
    __table_args__ = (UniqueConstraint("submission_id", "exercise_id", name="uq_submission_exercise"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    submission_id: Mapped[str] = mapped_column(ForeignKey("task_submissions.id", ondelete="CASCADE"), nullable=False)
    exercise_id: Mapped[str] = mapped_column(ForeignKey("exercises.id"), nullable=False)
    legacy_answer: Mapped[str] = mapped_column("answer", Text, nullable=False, default="", server_default=text("''"))
    representation: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    grading_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    submission: Mapped[TaskSubmission] = relationship(back_populates="answers")
    exercise: Mapped[Exercise] = relationship()


class ScoreTransaction(Base):
    __tablename__ = "score_transactions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("task_submissions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    submission: Mapped[TaskSubmission] = relationship(back_populates="score_transaction")
