import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.domain import User, UserRole
from app.models.schemas import RegisterResponse, TokenResponse, UserCreate, UserLogin, UserResponse
from app.repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, database: Session) -> None:
        self.repository = UserRepository(database)

    def register(self, payload: UserCreate) -> RegisterResponse:
        if payload.role == UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The administrator role cannot be assigned through public registration",
            )
        email = str(payload.email).lower()
        if self.repository.get_by_email(email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        user = User(
            id=str(uuid.uuid4()),
            email=email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=payload.role,
        )
        user = self.repository.create(user)
        return RegisterResponse(user=UserResponse.model_validate(user), token=self._token_for(user))

    def login(self, payload: UserLogin) -> TokenResponse:
        user = self.repository.get_by_email(str(payload.email))
        if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        return self._token_for(user)

    def _token_for(self, user: User) -> TokenResponse:
        token = create_access_token(subject=user.id, role=user.role.value)
        return TokenResponse(access_token=token)
