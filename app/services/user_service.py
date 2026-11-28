from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.domain import User
from app.models.schemas import UserScoreResponse, UserUpdate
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

    def list_visible_users(self) -> list[UserScoreResponse]:
        users = self.repository.get_all()
        return [
            UserScoreResponse(full_name=user.full_name, email=user.email, score=user.score)
            for user in users
        ]
