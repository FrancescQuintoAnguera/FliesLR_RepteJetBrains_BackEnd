from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_database
from app.models.schemas import RegisterResponse, TokenResponse, UserCreate, UserLogin
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["authentication"])


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(payload: UserCreate, database: Session = Depends(get_database)):
    return AuthService(database).register(payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, database: Session = Depends(get_database)):
    return AuthService(database).login(payload)
