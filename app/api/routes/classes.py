from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_database
from app.models.domain import User
from app.models.schemas import (
    ClassCreate,
    ClassJoin,
    ClassResponse,
    ClassUpdate,
    JoinedClassResponse,
    TopicCreate,
    TopicResponse,
    TopicUpdate,
)
from app.services.class_service import ClassService

router = APIRouter(prefix="/api/classes", tags=["classes"])


@router.post("", response_model=ClassResponse, status_code=201)
def create_class(payload: ClassCreate, current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    return ClassService(database).create(payload, current_user)


@router.get("", response_model=list[ClassResponse])
def list_classes(current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    return ClassService(database).list(current_user)


@router.post("/{class_id}/topics", response_model=TopicResponse, status_code=201)
def create_topic(
    class_id: str,
    payload: TopicCreate,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return ClassService(database).create_topic(class_id, payload, current_user)


@router.get("/{class_id}/topics", response_model=list[TopicResponse])
def list_topics(
    class_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return ClassService(database).list_topics(class_id, current_user)


@router.patch("/{class_id}/topics/{topic_id}", response_model=TopicResponse)
def update_topic(
    class_id: str,
    topic_id: str,
    payload: TopicUpdate,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_database),
):
    return ClassService(database).update_topic(class_id, topic_id, payload, current_user)


@router.get("/{class_id}", response_model=ClassResponse)
def get_class(class_id: str, current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    return ClassService(database).get(class_id, current_user)


@router.put("/{class_id}", response_model=ClassResponse)
def update_class(class_id: str, payload: ClassUpdate, current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    return ClassService(database).update(class_id, payload, current_user)


@router.delete("/{class_id}", status_code=204)
def delete_class(class_id: str, current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    ClassService(database).delete(class_id, current_user)
    return None


@router.post("/join", response_model=JoinedClassResponse)
def join_class(payload: ClassJoin, current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    return ClassService(database).join(payload, current_user)


@router.delete("/{class_id}/membership", status_code=204)
def leave_class(class_id: str, current_user: User = Depends(get_current_user), database: Session = Depends(get_database)):
    ClassService(database).leave(class_id, current_user)
    return None
