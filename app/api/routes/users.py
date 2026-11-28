from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_database
from app.models.domain import User
from app.models.schemas import ScoreTransactionResponse, UserResponse, UserScoreResponse, UserUpdate
from app.services.task_service import TaskService
from app.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserScoreResponse])
def list_users(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return UserService(database).list_visible_users()


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/me/score-history", response_model=list[ScoreTransactionResponse])
def get_score_history(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return TaskService(database).get_score_history(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return UserService(database).update(current_user, payload)
