from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _sqlite_rebuild_without_column(
    connection: Connection,
    table_name: str,
    temporary_table_name: str,
    column_name: str,
    create_statement: str,
    retained_columns: tuple[str, ...],
) -> None:
    inspector = inspect(connection)
    if not inspector.has_table(table_name):
        return
    columns = {column["name"] for column in inspector.get_columns(table_name)}
    if column_name not in columns:
        return

    indexes = connection.execute(
        text("SELECT sql FROM sqlite_master WHERE type = 'index' AND tbl_name = :table_name AND sql IS NOT NULL"),
        {"table_name": table_name},
    ).scalars().all()
    connection.exec_driver_sql(create_statement)
    names = ", ".join(f'"{column}"' for column in retained_columns)
    connection.exec_driver_sql(
        f'INSERT INTO "{temporary_table_name}" ({names}) SELECT {names} FROM "{table_name}"'
    )
    connection.exec_driver_sql(f'DROP TABLE "{table_name}"')
    connection.exec_driver_sql(f'ALTER TABLE "{temporary_table_name}" RENAME TO "{table_name}"')
    for index in indexes:
        connection.exec_driver_sql(index)


def _remove_numeric_scoring() -> None:
    if engine.dialect.name == "sqlite":
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
            try:
                with connection.begin():
                    if inspect(connection).has_table("score_transactions"):
                        connection.exec_driver_sql('DROP TABLE "score_transactions"')

                    for table_name, columns in (
                        ("users", ("score",)),
                        ("task_submissions", ("score_points", "points_added")),
                        ("exercise_submissions", ("points_awarded",)),
                    ):
                        inspector = inspect(connection)
                        if not inspector.has_table(table_name):
                            continue
                        existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
                        for column_name in columns:
                            if column_name in existing_columns:
                                connection.exec_driver_sql(
                                    f'ALTER TABLE "{table_name}" DROP COLUMN "{column_name}"'
                                )

                    _sqlite_rebuild_without_column(
                        connection,
                        "tasks",
                        "tasks_without_scoring",
                        "total_points",
                        """
                        CREATE TABLE tasks_without_scoring (
                            id VARCHAR NOT NULL,
                            title VARCHAR(160) NOT NULL,
                            description TEXT NOT NULL,
                            due_at DATETIME NOT NULL,
                            created_by_id VARCHAR NOT NULL,
                            created_at DATETIME NOT NULL,
                            class_id VARCHAR,
                            topic_id VARCHAR,
                            position INTEGER NOT NULL DEFAULT 0,
                            PRIMARY KEY (id),
                            FOREIGN KEY(created_by_id) REFERENCES users (id),
                            FOREIGN KEY(class_id) REFERENCES classes (id) ON DELETE SET NULL,
                            FOREIGN KEY(topic_id) REFERENCES topics (id) ON DELETE RESTRICT
                        )
                        """,
                        (
                            "id",
                            "title",
                            "description",
                            "due_at",
                            "created_by_id",
                            "created_at",
                            "class_id",
                            "topic_id",
                            "position",
                        ),
                    )
                    _sqlite_rebuild_without_column(
                        connection,
                        "exercises",
                        "exercises_without_scoring",
                        "points",
                        """
                        CREATE TABLE exercises_without_scoring (
                            id VARCHAR NOT NULL,
                            task_id VARCHAR NOT NULL,
                            title VARCHAR(160) NOT NULL,
                            learning_objective TEXT DEFAULT '' NOT NULL,
                            prompt TEXT NOT NULL,
                            starter_representation JSON DEFAULT '{}' NOT NULL,
                            reference_representation JSON DEFAULT '{}' NOT NULL,
                            expected_answer TEXT DEFAULT '' NOT NULL,
                            position INTEGER NOT NULL,
                            PRIMARY KEY (id),
                            CONSTRAINT uq_exercises_task_position UNIQUE (task_id, position),
                            FOREIGN KEY(task_id) REFERENCES tasks (id) ON DELETE CASCADE
                        )
                        """,
                        (
                            "id",
                            "task_id",
                            "title",
                            "learning_objective",
                            "prompt",
                            "starter_representation",
                            "reference_representation",
                            "expected_answer",
                            "position",
                        ),
                    )
            finally:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()
        return

    with engine.begin() as connection:
        inspector = inspect(connection)
        if inspector.has_table("score_transactions"):
            connection.exec_driver_sql("DROP TABLE score_transactions")
        for table_name, columns in (
            ("users", ("score",)),
            ("tasks", ("total_points",)),
            ("exercises", ("points",)),
            ("task_submissions", ("score_points", "points_added")),
            ("exercise_submissions", ("points_awarded",)),
        ):
            inspector = inspect(connection)
            if not inspector.has_table(table_name):
                continue
            existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name in columns:
                if column_name in existing_columns:
                    connection.exec_driver_sql(f"ALTER TABLE {table_name} DROP COLUMN {column_name}")


def create_database() -> None:
    Base.metadata.create_all(bind=engine)
    migrations = {
        "tasks": {
            "class_id": "VARCHAR",
            "topic_id": "VARCHAR",
            "position": "INTEGER NOT NULL DEFAULT 0",
        },
        "exercises": {
            "learning_objective": "TEXT NOT NULL DEFAULT ''",
            "starter_representation": "JSON NOT NULL DEFAULT '{}'",
            "reference_representation": "JSON NOT NULL DEFAULT '{}'",
        },
        "task_progress": {"updated_at": "DATETIME"},
        "task_submissions": {
            "grading_status": "VARCHAR(20) NOT NULL DEFAULT 'pending'",
            "feedback": "TEXT",
            "graded_at": "DATETIME" if engine.dialect.name == "sqlite" else "TIMESTAMP WITH TIME ZONE",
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
                    if table_name == "task_progress" and column_name == "updated_at":
                        connection.execute(
                            text("UPDATE task_progress SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL")
                        )
                    if table_name in {"task_submissions", "exercise_submissions"} and column_name == "grading_status":
                        connection.execute(
                            text(f"UPDATE {table_name} SET grading_status = 'legacy'")
                        )
    _remove_numeric_scoring()


def get_database() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
