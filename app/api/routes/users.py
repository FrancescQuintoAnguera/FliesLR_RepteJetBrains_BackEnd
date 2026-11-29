from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_admin
from app.core.database import get_database
from app.models.domain import User, UserRole
from app.models.schemas import (
    AdminUserCreate,
    AdminUserUpdate,
    UserPublicResponse,
    UserResponse,
    UserUpdate,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserPublicResponse] | list[UserResponse])
def list_users(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    service = UserService(database)
    if current_user.role == UserRole.ADMIN:
        return [UserResponse.model_validate(user) for user in service.list_all_users()]
    return service.list_visible_users()


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    payload: AdminUserCreate,
    current_user: User = Depends(require_admin),
    database: Session = Depends(get_database),
):
    return UserService(database).create_managed_user(payload)


@router.get("/admin", response_model=list[UserResponse])
def list_all_users(
    current_user: User = Depends(require_admin),
    database: Session = Depends(get_database),
    include_inactive: bool = False,
):
    return UserService(database).list_all_users(include_inactive=include_inactive)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return UserService(database).update(current_user, payload)


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: str,
    current_user: User = Depends(require_admin),
    database: Session = Depends(get_database),
):
    return UserService(database).get_by_id(user_id)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: str,
    payload: AdminUserUpdate,
    current_user: User = Depends(require_admin),
    database: Session = Depends(get_database),
):
    return UserService(database).update_managed_user(user_id, payload)


@router.delete("/{user_id}")
def delete_user(
    user_id: str,
    current_user: User = Depends(require_admin),
    database: Session = Depends(get_database),
) -> dict[str, str]:
    UserService(database).delete_managed_user(user_id)
    return {"message": "User deleted successfully"}
