import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.domain import User, UserRole
from app.models.schemas import (
    AdminUserCreate,
    AdminUserUpdate,
    UserPublicResponse,
    UserUpdate,
)
from app.repositories.user_repository import UserRepository


class UserService:
    def __init__(self, database: Session) -> None:
        self.repository = UserRepository(database)

    def get_by_id(self, user_id: str) -> User:
        user = self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    def update(self, user: User, payload: UserUpdate) -> User:
        if payload.full_name is not None:
            user.full_name = payload.full_name
        return self.repository.update(user)

    def list_visible_users(self) -> list[UserPublicResponse]:
        users = self.repository.get_all(active_only=True)
        return [
            UserPublicResponse(full_name=user.full_name, email=user.email)
            for user in users
        ]

    def list_all_users(self, *, include_inactive: bool = False) -> list[User]:
        return self.repository.get_all(active_only=not include_inactive)

    def create_managed_user(self, payload: AdminUserCreate) -> User:
        email = str(payload.email).lower()
        if self.repository.get_by_email(email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        user = User(
            id=str(uuid.uuid4()),
            email=email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=payload.role,
            is_active=payload.is_active,
        )
        return self.repository.create(user)

    def update_managed_user(self, user_id: str, payload: AdminUserUpdate) -> User:
        user = self.get_by_id(user_id)
        resulting_role = payload.role if payload.role is not None else user.role
        resulting_active = payload.is_active if payload.is_active is not None else user.is_active
        if user.role == UserRole.ADMIN and user.is_active:
            removes_admin_access = resulting_role != UserRole.ADMIN or not resulting_active
            if removes_admin_access:
                active_other_admin_count = sum(
                    1
                    for candidate in self.repository.get_all()
                    if candidate.id != user.id
                    and candidate.role == UserRole.ADMIN
                    and candidate.is_active
                )
                if active_other_admin_count == 0:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="At least one active administrator must remain",
                    )
        if payload.full_name is not None:
            user.full_name = payload.full_name
        if payload.role is not None:
            user.role = payload.role
        if payload.is_active is not None:
            user.is_active = payload.is_active
        return self.repository.update(user)

    def delete_managed_user(self, user_id: str) -> None:
        user = self.get_by_id(user_id)
        if user.role == UserRole.ADMIN and user.is_active:
            active_other_admin_count = sum(
                1
                for candidate in self.repository.get_all()
                if candidate.id != user.id
                and candidate.role == UserRole.ADMIN
                and candidate.is_active
            )
            if active_other_admin_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="At least one active administrator must remain",
                )

        user.is_active = False
        self.repository.update(user)
