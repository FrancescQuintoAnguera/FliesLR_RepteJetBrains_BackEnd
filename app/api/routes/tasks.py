from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_database
from app.models.domain import User
from app.models.schemas import (
    TaskStudentResponse,
    TaskSubmissionCreate,
    TaskSubmissionResponse,
    TaskGradeInput,
    TaskProgressResponse,
    TaskProgressUpdate,
    TaskTeacherResponse,
    TaskWrite,
    TeacherTaskSubmissionResponse,
)
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("", response_model=TaskTeacherResponse, status_code=201)
def create_task(
    payload: TaskWrite,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).create_task(payload, current_user)


@router.get("", response_model=list[TaskTeacherResponse | TaskStudentResponse])
def list_tasks(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).list_tasks(current_user)


@router.get("/{task_id}", response_model=TaskTeacherResponse | TaskStudentResponse)
def get_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).get_task(task_id, current_user)


@router.put("/{task_id}", response_model=TaskTeacherResponse)
def update_task(
    task_id: str,
    payload: TaskWrite,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).update_task(task_id, payload, current_user)


@router.delete("/{task_id}")
def delete_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
) -> dict[str, str]:
    TaskService(database).delete_task(task_id, current_user)
    return {"message": "Task deleted successfully"}


@router.post("/{task_id}/submissions", response_model=TaskSubmissionResponse, status_code=201)
def submit_task(
    task_id: str,
    payload: TaskSubmissionCreate,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).submit(task_id, payload, current_user)


@router.get("/{task_id}/submissions/me", response_model=list[TaskSubmissionResponse])
def get_my_submissions(
    task_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).get_my_submissions(task_id, current_user)


@router.post("/{task_id}/progress", response_model=TaskProgressResponse)
def update_task_progress(
    task_id: str,
    payload: TaskProgressUpdate,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).update_progress(task_id, payload, current_user)


@router.get("/{task_id}/progress", response_model=list[TaskProgressResponse])
def get_task_progress(
    task_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).get_progress(task_id, current_user)


@router.get("/{task_id}/submissions", response_model=list[TeacherTaskSubmissionResponse])
def get_task_submissions(
    task_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).get_task_submissions(task_id, current_user)


@router.patch(
    "/{task_id}/submissions/{submission_id}/grade",
    response_model=TeacherTaskSubmissionResponse,
)
def grade_submission(
    task_id: str,
    submission_id: str,
    payload: TaskGradeInput,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).grade_submission(
        task_id,
        submission_id,
        payload,
        current_user,
    )
