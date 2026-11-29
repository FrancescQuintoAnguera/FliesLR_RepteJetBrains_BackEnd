import argparse
import sys
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import SessionLocal, create_database
from app.models.domain import Class, Exercise, Task, User, UserRole
from app.models.schemas import ProgramRepresentation, TaskWrite

SEED_NAMESPACE = uuid.UUID("5f8c5571-5a67-4fb5-9324-62ab15bb128a")


def stable_id(value: str) -> str:
    return str(uuid.uuid5(SEED_NAMESPACE, value))


def graph(
    exercise_key: str,
    blocks: list[dict],
    connections: list[tuple[str, str, str, str, str]],
) -> dict:
    block_ids = {block["key"]: stable_id(f"{exercise_key}:block:{block['key']}") for block in blocks}
    return ProgramRepresentation.model_validate(
        {
            "version": "1",
            "nodes": [
                {
                    "id": block_ids[block["key"]],
                    "type": block["type"],
                    "fields": block.get("fields", {}),
                }
                for block in blocks
            ],
            "connections": [
                {
                    "id": stable_id(f"{exercise_key}:connection:{connection_key}"),
                    "source": block_ids[source],
                    "target": block_ids[target],
                    "source_port": source_port,
                    "target_port": target_port,
                }
                for connection_key, source, target, source_port, target_port in connections
            ],
        }
    ).model_dump(mode="json")


def exercise(
    key: str,
    title: str,
    objective: str,
    prompt: str,
    starter_blocks: list[dict],
    starter_connections: list[tuple[str, str, str, str, str]],
    reference_blocks: list[dict],
    reference_connections: list[tuple[str, str, str, str, str]],
) -> dict:
    return {
        "title": title,
        "learning_objective": objective,
        "prompt": prompt,
        "starter_representation": graph(f"{key}:starter", starter_blocks, starter_connections),
        "reference_representation": graph(f"{key}:reference", reference_blocks, reference_connections),
    }


def block(key: str, kind: str, **fields: object) -> dict:
    return {"key": key, "type": kind, "fields": fields}


def connection(
    key: str,
    source: str,
    target: str,
    source_port: str = "next",
    target_port: str = "previous",
) -> tuple[str, str, str, str, str]:
    return key, source, target, source_port, target_port


def example_tasks() -> list[tuple[str, str, str, list[dict]]]:
    return [
        (
            "programming-basics-sequence-arithmetic",
            "Programming basics: sequence and arithmetic",
            "Practise ordered execution, arithmetic operators and output blocks.",
            [
                exercise(
                    "basics:arithmetic",
                    "Add two numbers",
                    "Use an arithmetic block and show its result.",
                    "Connect the start block to an addition of 7 and 5, then send the result to the output block.",
                    [
                        block("start", "event_whenflagclicked"),
                        block("sum", "operator_add", NUM1=7, NUM2=2),
                        block("output", "looks_say", MESSAGE=""),
                    ],
                    [
                        connection("start-sum", "start", "sum"),
                        connection("sum-output", "sum", "output", "result", "message"),
                    ],
                    [
                        block("start", "event_whenflagclicked"),
                        block("sum", "operator_add", NUM1=7, NUM2=5),
                        block("output", "looks_say", MESSAGE=""),
                    ],
                    [
                        connection("start-sum", "start", "sum"),
                        connection("sum-output", "sum", "output", "result", "message"),
                    ],
                ),
                exercise(
                    "basics:ordered-steps",
                    "Order the instructions",
                    "Represent a sequence of connected instructions.",
                    "Connect the start, move 10 steps, and turn 90 degrees blocks in that order.",
                    [
                        block("start", "event_whenflagclicked"),
                        block("move", "motion_movesteps", STEPS=10),
                        block("turn", "motion_turnright", DEGREES=90),
                    ],
                    [connection("start-move", "start", "move")],
                    [
                        block("start", "event_whenflagclicked"),
                        block("move", "motion_movesteps", STEPS=10),
                        block("turn", "motion_turnright", DEGREES=90),
                    ],
                    [
                        connection("start-move", "start", "move"),
                        connection("move-turn", "move", "turn"),
                    ],
                ),
            ],
        ),
        (
            "programming-loops",
            "Loops: repeat and repeat-until",
            "Build programs that repeat a block a fixed number of times or until a condition is met.",
            [
                exercise(
                    "loops:repeat",
                    "Repeat a movement",
                    "Set a repeat count and place an action inside the loop.",
                    "Make the sprite move 10 steps exactly 4 times.",
                    [
                        block("start", "event_whenflagclicked"),
                        block("loop", "control_repeat", TIMES=2),
                        block("move", "motion_movesteps", STEPS=10),
                    ],
                    [connection("start-loop", "start", "loop")],
                    [
                        block("start", "event_whenflagclicked"),
                        block("loop", "control_repeat", TIMES=4),
                        block("move", "motion_movesteps", STEPS=10),
                    ],
                    [
                        connection("start-loop", "start", "loop"),
                        connection("loop-body", "loop", "move", "SUBSTACK", "previous"),
                    ],
                ),
                exercise(
                    "loops:repeat-until",
                    "Repeat until touching the edge",
                    "Use a Boolean condition to stop a loop.",
                    "Keep moving 5 steps until the sprite is touching the edge.",
                    [
                        block("start", "event_whenflagclicked"),
                        block("loop", "control_repeat_until"),
                        block("touching", "sensing_touchingobject", OBJECT="_mouse_"),
                        block("move", "motion_movesteps", STEPS=5),
                    ],
                    [connection("start-loop", "start", "loop")],
                    [
                        block("start", "event_whenflagclicked"),
                        block("loop", "control_repeat_until"),
                        block("touching", "sensing_touchingobject", OBJECT="_edge_"),
                        block("move", "motion_movesteps", STEPS=5),
                    ],
                    [
                        connection("start-loop", "start", "loop"),
                        connection("loop-condition", "loop", "touching", "CONDITION", "previous"),
                        connection("loop-body", "loop", "move", "SUBSTACK", "previous"),
                    ],
                ),
            ],
        ),
        (
            "programming-conditionals",
            "Conditionals and comparisons",
            "Use comparison operators and if/else blocks to choose what a program does.",
            [
                exercise(
                    "conditionals:if-else",
                    "Choose a branch",
                    "Connect a Boolean comparison to a conditional block.",
                    "If score is greater than 10, say 'Winner'; otherwise say 'Try again'.",
                    [
                        block("start", "event_whenflagclicked"),
                        block("conditional", "control_if_else"),
                        block("comparison", "operator_gt", OPERAND1=0, OPERAND2=10),
                        block("winner", "looks_say", MESSAGE="Winner"),
                        block("retry", "looks_say", MESSAGE="Try again"),
                    ],
                    [connection("start-if", "start", "conditional")],
                    [
                        block("start", "event_whenflagclicked"),
                        block("conditional", "control_if_else"),
                        block("comparison", "operator_gt", OPERAND1=12, OPERAND2=10),
                        block("winner", "looks_say", MESSAGE="Winner"),
                        block("retry", "looks_say", MESSAGE="Try again"),
                    ],
                    [
                        connection("start-if", "start", "conditional"),
                        connection("if-condition", "conditional", "comparison", "CONDITION", "previous"),
                        connection("if-branch", "conditional", "winner", "SUBSTACK", "previous"),
                        connection("else-branch", "conditional", "retry", "SUBSTACK2", "previous"),
                    ],
                ),
                exercise(
                    "conditionals:comparison",
                    "Compare two values",
                    "Choose and configure a comparison block.",
                    "Configure the comparison so 8 is less than 10.",
                    [
                        block("comparison", "operator_lt", OPERAND1=10, OPERAND2=8),
                    ],
                    [],
                    [
                        block("comparison", "operator_lt", OPERAND1=8, OPERAND2=10),
                    ],
                    [],
                ),
            ],
        ),
    ]


def seed_example_tasks(teacher_email: str, class_id: str) -> tuple[int, int]:
    create_database()
    created_tasks = 0
    skipped_tasks = 0
    with SessionLocal() as database:
        teacher = database.scalar(select(User).where(User.email == teacher_email))
        if teacher is None:
            raise ValueError(f"No user found with email {teacher_email!r}; register a teacher account first.")
        if teacher.role != UserRole.TEACHER:
            raise ValueError(f"User {teacher_email!r} is not registered with the teacher role.")
        school_class = database.get(Class, class_id)
        if school_class is None:
            raise ValueError(f"No class found with ID {class_id!r}.")
        if school_class.teacher_id != teacher.id:
            raise ValueError(f"Class {class_id!r} is not owned by {teacher_email!r}.")

        for key, title, description, exercise_specs in example_tasks():
            task_id = stable_id(f"example-task:{key}")
            existing_task = database.get(Task, task_id)
            if existing_task is not None:
                if existing_task.created_by_id != teacher.id:
                    raise ValueError(f"Seed task ID collision for {title!r}; no data was changed.")
                skipped_tasks += 1
                continue

            payload = TaskWrite.model_validate(
                {
                    "class_id": school_class.id,
                    "title": title,
                    "description": description,
                    "due_at": datetime.now(timezone.utc) + timedelta(days=30),
                    "exercises": exercise_specs,
                }
            )
            task = Task(
                id=task_id,
                title=payload.title,
                description=payload.description,
                due_at=payload.due_at,
                created_by_id=teacher.id,
                class_id=school_class.id,
                exercises=[
                    Exercise(
                        id=stable_id(f"example-task:{key}:exercise:{position}"),
                        title=exercise_payload.title,
                        learning_objective=exercise_payload.learning_objective,
                        prompt=exercise_payload.prompt,
                        position=position,
                        starter_representation=exercise_payload.starter_representation.model_dump(mode="json"),
                        reference_representation=exercise_payload.reference_representation.model_dump(mode="json"),
                    )
                    for position, exercise_payload in enumerate(payload.exercises)
                ],
            )
            database.add(task)
            created_tasks += 1

        database.commit()
    return created_tasks, skipped_tasks


def main() -> int:
    parser = argparse.ArgumentParser(description="Add example block-programming tasks to the configured database.")
    parser.add_argument(
        "--teacher-email",
        required=True,
        help="Email of an existing teacher account that will own the example tasks.",
    )
    parser.add_argument(
        "--class-id",
        required=True,
        help="ID of an existing class owned by the teacher.",
    )
    arguments = parser.parse_args()
    try:
        created_tasks, skipped_tasks = seed_example_tasks(arguments.teacher_email, arguments.class_id)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Created {created_tasks} example tasks; skipped {skipped_tasks} already-seeded tasks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
