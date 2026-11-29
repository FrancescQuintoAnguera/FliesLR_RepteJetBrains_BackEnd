import json
from datetime import datetime, timezone
from typing import Any, Literal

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


class AdminUserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.STUDENT
    is_active: bool = True


class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    role: UserRole | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class ClassUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class TopicCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    position: int | None = Field(default=None, ge=0)


class TopicUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    position: int | None = Field(default=None, ge=0)


class TopicResponse(BaseModel):
    id: str
    class_id: str
    name: str
    position: int


class ClassJoin(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class ClassEnrollmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class ClassResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    teacher_id: str
    created_at: datetime
    student_ids: list[str] = Field(default_factory=list)
    student_count: int


class JoinedClassResponse(BaseModel):
    id: str
    name: str
    joined_at: datetime


class UserPublicResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str
    email: EmailStr


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterResponse(BaseModel):
    user: UserResponse
    token: TokenResponse


class BlockNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        min_length=1,
        max_length=120,
        description="Opaque unique identifier for this block instance; distinct from its block type.",
    )
    type: str = Field(
        min_length=1,
        max_length=120,
        description="Block definition/type, such as control_repeat or operator_add.",
    )
    fields: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def require_instance_id(self) -> "BlockNode":
        if self.id == self.type:
            raise ValueError("Block id must identify an instance, not repeat the block type")
        return self


class BlockConnection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=120, description="Opaque unique identifier for this connection.")
    source: str = Field(min_length=1, max_length=120, description="ID of the source block instance.")
    target: str = Field(min_length=1, max_length=120, description="ID of the target block instance.")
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
    starter_representation: ProgramRepresentation = Field(default_factory=ProgramRepresentation)
    reference_representation: ProgramRepresentation


class TaskWrite(BaseModel):
    class_id: str
    topic_id: str | None = None
    position: int | None = Field(default=None, ge=0)
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=10000)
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
    position: int
    starter_representation: ProgramRepresentation
    reference_representation: ProgramRepresentation


class ExerciseStudentResponse(BaseModel):
    id: str
    title: str
    learning_objective: str
    prompt: str
    position: int
    starter_representation: ProgramRepresentation


class TaskTeacherResponse(BaseModel):
    id: str
    class_id: str | None
    topic_id: str | None
    topic_name: str | None
    topic_position: int | None
    position: int
    title: str
    description: str
    due_at: datetime
    created_by_id: str
    created_at: datetime
    exercises: list[ExerciseTeacherResponse]


class TaskStudentResponse(BaseModel):
    id: str
    class_id: str | None
    topic_id: str | None
    topic_name: str | None
    topic_position: int | None
    position: int
    title: str
    description: str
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


class TaskProgressUpdate(BaseModel):
    current_step: int | str
    points: int = Field(ge=0)
    elapsed_seconds: int = Field(ge=0)
    status: str = Field(min_length=1, max_length=32)


class TaskProgressResponse(BaseModel):
    task_id: str
    user_id: str
    full_name: str
    role: UserRole
    current_step: int | str
    points: int
    elapsed_seconds: int
    status: str
    updated_at: datetime


class ExerciseAttemptResponse(BaseModel):
    id: str
    task_id: str
    exercise_id: str
    attempt_number: int
    started_at: datetime
    completed_at: datetime | None
    duration_seconds: int
    duration: str
    status: Literal["in_progress", "paused", "completed"]


class ExerciseTimeMetricResponse(BaseModel):
    exercise_id: str
    title: str
    position: int
    completed_attempts: int
    average_duration_seconds: float | None
    average_duration: str
    total_duration_seconds: int


class StudentCurrentProgressResponse(BaseModel):
    student_id: str
    student_name: str
    student_email: EmailStr
    topic_id: str | None
    topic_name: str | None
    topic_order: int | None
    task_id: str | None
    task_title: str | None
    task_order: int | None
    current_exercise_id: str | None
    current_exercise_title: str | None
    completed_tasks: int
    total_tasks: int
    progress_percentage: float = Field(ge=0, le=100)
    activity_status: Literal["not_started", "in_progress", "completed", "stopped"]
    time_spent_seconds: int
    formatted_time: str


class TaskProgressDistributionResponse(BaseModel):
    topic_id: str | None
    topic_name: str | None
    topic_order: int | None
    task_id: str | None
    task_title: str | None
    task_order: int | None
    activity_status: Literal["not_started", "in_progress", "completed", "stopped"]
    student_count: int


class ExerciseSubmissionResponse(BaseModel):
    exercise_id: str
    representation: ProgramRepresentation
    grading_status: str
    is_correct: bool | None
    feedback: str | None = None


class TaskSubmissionResponse(BaseModel):
    id: str
    task_id: str
    attempt_number: int
    submitted_at: datetime
    grading_status: str
    grade: float | None = None
    attempts_remaining: int
    feedback: str | None = None
    answers: list[ExerciseSubmissionResponse]
    graded_at: datetime | None = None


class TeacherExerciseSubmissionResponse(BaseModel):
    exercise_id: str
    representation: ProgramRepresentation
    grading_status: str
    is_correct: bool | None
    feedback: str | None
    duration_seconds: int | None = None
    duration: str = "-"
    average_duration_seconds: float | None = None
    average_duration: str = "-"


class TeacherTaskSubmissionResponse(BaseModel):
    id: str
    student_id: str
    student_name: str
    student_email: EmailStr
    attempt_number: int
    submitted_at: datetime
    grading_status: str
    grade: float | None = None
    feedback: str | None
    answers: list[TeacherExerciseSubmissionResponse]
    graded_at: datetime | None = None
    elapsed_seconds: int | None = None


class TaskTrackingSubmissionResponse(BaseModel):
    submission_id: str
    student_id: str
    student_name: str
    student_email: EmailStr
    submitted_at: datetime
    status: str
    elapsed_seconds: int | None
    grade: float | None
    feedback: str | None
    current_progress: StudentCurrentProgressResponse | None = None


class TaskDeliveryStatusSummary(BaseModel):
    status: Literal["no_submissions", "in_progress", "completed"]
    total_submissions: int
    pending: int
    evaluated: int
    not_submitted: int


class TaskTrackingResponse(BaseModel):
    students_with_submissions: int
    average_time: str
    participation: float = Field(ge=0, le=100)
    total_submissions: int
    delivery_status: TaskDeliveryStatusSummary
    submissions: list[TaskTrackingSubmissionResponse]
    exercise_metrics: list[ExerciseTimeMetricResponse]
    student_progress: list[StudentCurrentProgressResponse]
    classroom_distribution: list[TaskProgressDistributionResponse]


class ExerciseGradeInput(BaseModel):
    exercise_id: str
    is_correct: bool
    feedback: str | None = Field(default=None, max_length=4000)


class TaskGradeInput(BaseModel):
    grade: float = Field(ge=0, le=10)
    answers: list[ExerciseGradeInput] = Field(min_length=1)
    feedback: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def require_unique_exercise_grades(self) -> "TaskGradeInput":
        exercise_ids = [answer.exercise_id for answer in self.answers]
        if len(exercise_ids) != len(set(exercise_ids)):
            raise ValueError("Each exercise can only be graded once")
        return self
