import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.domain import UserRole


def parse_json_object(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("Request body must be a JSON object") from exc
    return value


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.STUDENT

    @model_validator(mode="before")
    @classmethod
    def parse_json_string(cls, value: Any) -> Any:
        return parse_json_object(value)


class UserLogin(BaseModel):
    email: EmailStr
    password: str

    @model_validator(mode="before")
    @classmethod
    def parse_json_string(cls, value: Any) -> Any:
        return parse_json_object(value)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    score: int


class UserScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str
    email: EmailStr
    score: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterResponse(BaseModel):
    user: UserResponse
    token: TokenResponse


class BlockNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=120)
    type: str = Field(min_length=1, max_length=120)
    fields: dict[str, Any] = Field(default_factory=dict)


class BlockConnection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=120)
    target: str = Field(min_length=1, max_length=120)
    source_port: str | None = Field(default=None, max_length=120)
    target_port: str | None = Field(default=None, max_length=120)


class ProgramRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = Field(default="1", min_length=1, max_length=20)
    nodes: list[BlockNode] = Field(default_factory=list, max_length=500)
    connections: list[BlockConnection] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def validate_graph(self) -> "ProgramRepresentation":
        node_ids = [node.id for node in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("Block node IDs must be unique")
        connection_ids = [connection.id for connection in self.connections]
        if len(connection_ids) != len(set(connection_ids)):
            raise ValueError("Block connection IDs must be unique")
        known_nodes = set(node_ids)
        if any(
            connection.source not in known_nodes or connection.target not in known_nodes
            for connection in self.connections
        ):
            raise ValueError("Block connections must reference nodes in the same representation")
        return self


class ExerciseInput(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    learning_objective: str = Field(default="", max_length=4000)
    prompt: str = Field(min_length=1, max_length=10000)
    points: int = Field(gt=0)
    starter_representation: ProgramRepresentation = Field(default_factory=ProgramRepresentation)
    reference_representation: ProgramRepresentation


class TaskWrite(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=10000)
    total_points: int = Field(gt=0)
    due_at: datetime
    exercises: list[ExerciseInput] = Field(min_length=1)

    @field_validator("due_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("due_at must include a timezone")
        return value.astimezone(timezone.utc)


class ExerciseTeacherResponse(BaseModel):
    id: str
    title: str
    learning_objective: str
    prompt: str
    points: int
    position: int
    starter_representation: ProgramRepresentation
    reference_representation: ProgramRepresentation


class ExerciseStudentResponse(BaseModel):
    id: str
    title: str
    learning_objective: str
    prompt: str
    points: int
    position: int
    starter_representation: ProgramRepresentation


class TaskTeacherResponse(BaseModel):
    id: str
    title: str
    description: str
    total_points: int
    due_at: datetime
    created_by_id: str
    created_at: datetime
    exercises: list[ExerciseTeacherResponse]


class TaskStudentResponse(BaseModel):
    id: str
    title: str
    description: str
    total_points: int
    due_at: datetime
    exercises: list[ExerciseStudentResponse]


class ExerciseAnswerInput(BaseModel):
    exercise_id: str
    representation: ProgramRepresentation


class TaskSubmissionCreate(BaseModel):
    answers: list[ExerciseAnswerInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_unique_exercise_answers(self) -> "TaskSubmissionCreate":
        exercise_ids = [item.exercise_id for item in self.answers]
        if len(exercise_ids) != len(set(exercise_ids)):
            raise ValueError("Each exercise can only have one answer per submission")
        return self


class ExerciseSubmissionResponse(BaseModel):
    exercise_id: str
    representation: ProgramRepresentation
    grading_status: str
    points_awarded: int
    feedback: str | None = None


class TaskSubmissionResponse(BaseModel):
    id: str
    task_id: str
    attempt_number: int
    submitted_at: datetime
    grading_status: str
    score_points: int | None
    best_score: int
    points_added: int
    attempts_remaining: int
    feedback: str | None = None
    answers: list[ExerciseSubmissionResponse]


class TeacherExerciseSubmissionResponse(BaseModel):
    exercise_id: str
    representation: ProgramRepresentation
    grading_status: str
    is_correct: bool | None
    points_awarded: int
    feedback: str | None


class TeacherTaskSubmissionResponse(BaseModel):
    id: str
    student_id: str
    student_name: str
    student_email: EmailStr
    attempt_number: int
    submitted_at: datetime
    grading_status: str
    score_points: int | None
    points_added: int
    feedback: str | None
    answers: list[TeacherExerciseSubmissionResponse]


class ExerciseAttemptContext(BaseModel):
    exercise_id: str
    representation: ProgramRepresentation
    grading_status: str
    feedback: str | None


class TaskAttemptContext(BaseModel):
    attempt_number: int
    grading_status: str
    feedback: str | None
    answers: list[ExerciseAttemptContext]


class ExerciseEvaluationContext(BaseModel):
    exercise_id: str
    title: str
    learning_objective: str
    prompt: str
    maximum_points: int
    starter_representation: ProgramRepresentation
    reference_representation: ProgramRepresentation
    student_representation: ProgramRepresentation


class TaskEvaluationContext(BaseModel):
    submission_id: str
    task_id: str
    student_id: str
    attempt_number: int
    exercises: list[ExerciseEvaluationContext]
    previous_attempts: list[TaskAttemptContext]


class ExerciseEvaluationInput(BaseModel):
    exercise_id: str
    is_correct: bool
    points_awarded: int = Field(ge=0)
    feedback: str = Field(
        max_length=4000,
        description="A brief pedagogical hint that does not reveal corrected blocks or the final solution.",
    )


class TaskEvaluationInput(BaseModel):
    answers: list[ExerciseEvaluationInput] = Field(min_length=1)
    feedback: str | None = Field(
        default=None,
        max_length=4000,
        description="A brief pedagogical summary that does not reveal corrected blocks or the final solution.",
    )

    @model_validator(mode="after")
    def require_unique_exercise_evaluations(self) -> "TaskEvaluationInput":
        exercise_ids = [answer.exercise_id for answer in self.answers]
        if len(exercise_ids) != len(set(exercise_ids)):
            raise ValueError("Each exercise can only be evaluated once")
        return self


class ScoreTransactionResponse(BaseModel):
    id: str
    task_id: str
    submission_id: str
    points_delta: int
    reason: str
    created_at: datetime
