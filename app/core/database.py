from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def create_database() -> None:
    Base.metadata.create_all(bind=engine)
    migrations = {
        "users": {"score": "INTEGER NOT NULL DEFAULT 0"},
        "tasks": {"class_id": "VARCHAR"},
        "exercises": {
            "learning_objective": "TEXT NOT NULL DEFAULT ''",
            "starter_representation": "JSON NOT NULL DEFAULT '{}'",
            "reference_representation": "JSON NOT NULL DEFAULT '{}'",
        },
        "task_submissions": {
            "grading_status": "VARCHAR(20) NOT NULL DEFAULT 'pending'",
            "feedback": "TEXT",
        },
        "exercise_submissions": {
            "representation": "JSON NOT NULL DEFAULT '{}'",
            "grading_status": "VARCHAR(20) NOT NULL DEFAULT 'pending'",
            "feedback": "TEXT",
        },
    }
    with engine.begin() as connection:
        inspector = inspect(connection)
        for table_name, columns in migrations.items():
            if not inspector.has_table(table_name):
                continue
            existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name, column_definition in columns.items():
                if column_name not in existing_columns:
                    connection.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")
                    )
                    if table_name in {"task_submissions", "exercise_submissions"} and column_name == "grading_status":
                        connection.execute(
                            text(f"UPDATE {table_name} SET grading_status = 'legacy'")
                        )


def get_database() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
