from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import User


class UserRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def get_by_id(self, user_id: str) -> User | None:
        return self.database.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        return self.database.scalar(select(User).where(User.email == email.lower()))

    def get_all(
        self,
        *,
        exclude_user_id: str | None = None,
        active_only: bool = False,
    ) -> list[User]:
        statement = select(User).order_by(User.created_at, User.id)
        if exclude_user_id is not None:
            statement = statement.where(User.id != exclude_user_id)
        if active_only:
            statement = statement.where(User.is_active.is_(True))
        return list(self.database.scalars(statement))

    def create(self, user: User) -> User:
        self.database.add(user)
        self.database.commit()
        self.database.refresh(user)
        return user

    def update(self, user: User) -> User:
        self.database.commit()
        self.database.refresh(user)
        return user
