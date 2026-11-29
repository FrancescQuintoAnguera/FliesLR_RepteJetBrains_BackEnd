import sys
import uuid
from datetime import datetime, timedelta, timezone

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, create_database, engine
from app.core.security import hash_password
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
from app.models.schemas import TaskWrite
from scripts.seed_example_tasks import example_tasks

SEED_NAMESPACE = uuid.UUID("c6a9cdb6-08de-4c8a-9b82-bb4d80684977")
DEMO_CLASS_NAME = "Demo Programming Class"
DEMO_USERS = (
    ("admin", "demo.admin@example.com", "Demo Administrator", UserRole.ADMIN),
    ("teacher", "demo.teacher@example.com", "Demo Teacher", UserRole.TEACHER),
    ("student_one", "demo.student1@example.com", "Demo Student One", UserRole.STUDENT),
    ("student_two", "demo.student2@example.com", "Demo Student Two", UserRole.STUDENT),
)


class DemoSeederSettings(BaseSettings):
    admin_password: str | None = None
    teacher_password: str | None = None
    student_password: str | None = None
    class_password: str | None = None

    model_config = SettingsConfigDict(env_prefix="DEMO_", env_file=".env", extra="ignore")


def stable_id(value: str) -> str:
    return str(uuid.uuid5(SEED_NAMESPACE, value))


def seed_demo_data(database: Session, passwords: dict[str, str | None]) -> dict[str, int]:
    created = {
        "users": 0,
        "classes": 0,
        "enrollments": 0,
        "tasks": 0,
        "exercises": 0,
        "grades": 0,
        "submissions": 0,
        "exercise_submissions": 0,
        "progress_records": 0,
    }

    with database.begin():
        users: dict[str, User] = {}
        for key, email, full_name, role in DEMO_USERS:
            user, was_created = _get_or_create_user(
                database,
                key,
                email,
                full_name,
                role,
                passwords.get(key),
            )
            users[key] = user
            created["users"] += int(was_created)
        database.flush()

        school_class, was_created = _get_or_create_class(
            database,
            users["teacher"],
            passwords.get("class"),
        )
        created["classes"] += int(was_created)
        database.flush()

        students = [users["student_one"], users["student_two"]]
        for student in students:
            enrollment = database.scalar(
                select(ClassEnrollment).where(
                    ClassEnrollment.class_id == school_class.id,
                    ClassEnrollment.user_id == student.id,
                )
            )
            if enrollment is None:
                database.add(
                    ClassEnrollment(
                        id=stable_id(f"enrollment:{student.id}"),
                        class_id=school_class.id,
                        user_id=student.id,
                    )
                )
                created["enrollments"] += 1
        database.flush()

        seeded_tasks: list[tuple[Task, list[Exercise]]] = []
        for task_key, title, description, exercise_specs in example_tasks():
            task_id = stable_id(f"task:{task_key}")
            payload = TaskWrite.model_validate(
                {
                    "class_id": school_class.id,
                    "title": title,
                    "description": description,
                    "due_at": datetime.now(timezone.utc) + timedelta(days=30),
                    "exercises": exercise_specs,
                }
            )
            task = database.get(Task, task_id)
            if task is None:
                task = Task(
                    id=task_id,
                    title=payload.title,
                    description=payload.description,
                    due_at=payload.due_at,
                    created_by_id=users["teacher"].id,
                    class_id=school_class.id,
                )
                database.add(task)
                created["tasks"] += 1
            elif task.created_by_id != users["teacher"].id or task.class_id != school_class.id:
                raise ValueError(f"Seed task {title!r} already exists with different ownership or class.")

            database.flush()
            task_exercises: list[Exercise] = []
            for position, exercise_payload in enumerate(payload.exercises):
                exercise_id = stable_id(f"exercise:{task_key}:{position}")
                exercise = database.get(Exercise, exercise_id)
                if exercise is None:
                    exercise = Exercise(
                        id=exercise_id,
                        task_id=task.id,
                        title=exercise_payload.title,
                        learning_objective=exercise_payload.learning_objective,
                        prompt=exercise_payload.prompt,
                        position=position,
                        starter_representation=exercise_payload.starter_representation.model_dump(mode="json"),
                        reference_representation=exercise_payload.reference_representation.model_dump(mode="json"),
                    )
                    database.add(exercise)
                    created["exercises"] += 1
                elif exercise.task_id != task.id:
                    raise ValueError(f"Seed exercise {exercise_id!r} already belongs to another task.")
                task_exercises.append(exercise)

            if not task_exercises:
                task_exercises = list(
                    database.scalars(
                        select(Exercise)
                        .where(Exercise.task_id == task.id)
                        .order_by(Exercise.position)
                    )
                )
            if len(task_exercises) != len(exercise_specs):
                raise ValueError(f"Seed task {title!r} has an unexpected number of exercises.")
            seeded_tasks.append((task, task_exercises))

        database.flush()
        for task_index, (task, task_exercises) in enumerate(seeded_tasks):
            for student_index, student in enumerate(students):
                is_evaluated = student_index == 0
                submission = database.scalar(
                    select(TaskSubmission).where(
                        TaskSubmission.task_id == task.id,
                        TaskSubmission.student_id == student.id,
                        TaskSubmission.attempt_number == 1,
                    )
                )
                if submission is None:
                    submission = TaskSubmission(
                        id=stable_id(f"submission:{task.id}:{student.id}"),
                        task_id=task.id,
                        student_id=student.id,
                        attempt_number=1,
                        submitted_at=datetime.now(timezone.utc) - timedelta(days=task_index + 1),
                        grading_status="evaluated" if is_evaluated else "pending",
                        feedback="Well done!" if is_evaluated else None,
                        graded_at=datetime.now(timezone.utc) - timedelta(days=task_index)
                        if is_evaluated
                        else None,
                    )
                    database.add(submission)
                    created["submissions"] += 1
                    database.flush()

                if submission.grading_status == "evaluated":
                    grade_record = database.scalar(
                        select(Grade).where(
                            Grade.task_id == task.id,
                            Grade.student_id == student.id,
                        )
                    )
                    if grade_record is None:
                        database.add(
                            Grade(
                                id=stable_id(f"grade:{task.id}:{student.id}"),
                                task_id=task.id,
                                student_id=student.id,
                                grade=8.5,
                                graded_at=submission.graded_at or datetime.now(timezone.utc),
                            )
                        )
                        created["grades"] += 1

                for exercise in task_exercises:
                    existing_answer = database.scalar(
                        select(ExerciseSubmission).where(
                            ExerciseSubmission.submission_id == submission.id,
                            ExerciseSubmission.exercise_id == exercise.id,
                        )
                    )
                    if existing_answer is not None:
                        continue
                    database.add(
                        ExerciseSubmission(
                            id=stable_id(f"exercise-submission:{submission.id}:{exercise.id}"),
                            submission_id=submission.id,
                            exercise_id=exercise.id,
                            representation=(
                                exercise.reference_representation
                                if submission.grading_status == "evaluated"
                                else exercise.starter_representation
                            ),
                            is_correct=True if submission.grading_status == "evaluated" else None,
                            grading_status=submission.grading_status,
                            feedback="Correct." if submission.grading_status == "evaluated" else None,
                        )
                    )
                    created["exercise_submissions"] += 1

                progress = database.scalar(
                    select(TaskProgress).where(
                        TaskProgress.task_id == task.id,
                        TaskProgress.user_id == student.id,
                    )
                )
                if progress is None:
                    database.add(
                        TaskProgress(
                            id=stable_id(f"progress:{task.id}:{student.id}"),
                            task_id=task.id,
                            user_id=student.id,
                            full_name=student.full_name,
                            role=student.role.value,
                            current_step="completed" if is_evaluated else 1,
                            points=10 if is_evaluated else 5,
                            elapsed_seconds=120 + (task_index * 30),
                            status="completed" if is_evaluated else "active",
                        )
                    )
                    created["progress_records"] += 1

    return created


def _get_or_create_user(
    database: Session,
    key: str,
    email: str,
    full_name: str,
    role: UserRole,
    password: str | None,
) -> tuple[User, bool]:
    user = database.scalar(select(User).where(User.email == email))
    if user is not None:
        if user.role != role:
            raise ValueError(f"Seed email {email!r} already exists with a different role.")
        if not user.is_active:
            raise ValueError(f"Seed user {email!r} is inactive; activate it before running the demo seeder.")
        return user, False

    _require_password(key, password)
    user = User(
        id=stable_id(f"user:{key}"),
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
    )
    database.add(user)
    return user, True


def _get_or_create_class(
    database: Session,
    teacher: User,
    password: str | None,
) -> tuple[Class, bool]:
    school_class = database.scalar(select(Class).where(Class.name == DEMO_CLASS_NAME))
    if school_class is not None:
        if school_class.teacher_id != teacher.id:
            raise ValueError(f"Class {DEMO_CLASS_NAME!r} already exists with a different teacher.")
        return school_class, False

    _require_password("class", password)
    school_class = Class(
        id=stable_id("class:programming"),
        name=DEMO_CLASS_NAME,
        password_hash=hash_password(password),
        teacher_id=teacher.id,
    )
    database.add(school_class)
    return school_class, True


def _require_password(key: str, password: str | None) -> None:
    if password is None or not 8 <= len(password) <= 128:
        variable_name = (
            "DEMO_STUDENT_PASSWORD"
            if key in {"student_one", "student_two"}
            else f"DEMO_{key.upper()}_PASSWORD"
        )
        raise ValueError(f"Set {variable_name} to a password between 8 and 128 characters.")


def main() -> int:
    if engine.dialect.name != "sqlite":
        print("Error: the demo seeder only runs against SQLite development databases.", file=sys.stderr)
        return 1

    create_database()
    settings = DemoSeederSettings()
    passwords = {
        "admin": settings.admin_password,
        "teacher": settings.teacher_password,
        "student_one": settings.student_password,
        "student_two": settings.student_password,
        "class": settings.class_password,
    }

    try:
        with SessionLocal() as database:
            created = seed_demo_data(database, passwords)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("Demo seed complete.")
    for entity, count in created.items():
        print(f"{entity}: {count} created")
    print("Demo accounts: demo.admin@example.com, demo.teacher@example.com, demo.student1@example.com, demo.student2@example.com")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
