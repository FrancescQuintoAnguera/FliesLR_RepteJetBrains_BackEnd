import uuid
from datetime import timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.domain import Class, ClassEnrollment, Topic, User, UserRole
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
from app.repositories.class_repository import ClassRepository


class ClassService:
    def __init__(self, database: Session) -> None:
        self.database = database
        self.classes = ClassRepository(database)

    def create(self, payload: ClassCreate, current_user: User) -> ClassResponse:
        self._require_teacher(current_user)
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=422, detail="Class name cannot be empty")
        if self.classes.get_by_name(name):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Class name already exists")
        class_id = str(uuid.uuid4())
        if name == class_id:
            raise HTTPException(status_code=422, detail="Class name must be different from its ID")
        school_class = Class(
            id=class_id,
            name=name,
            password_hash=hash_password(payload.password),
            teacher_id=current_user.id,
        )
        try:
            school_class = self.classes.create(school_class)
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Class name already exists") from exc
        return self._response(school_class)

    def list(self, current_user: User) -> list[ClassResponse]:
        if current_user.role == UserRole.ADMIN:
            classes = self.classes.get_all()
        elif current_user.role == UserRole.TEACHER:
            classes = self.classes.get_all_for_teacher(current_user.id)
        else:
            classes = self.classes.get_all_for_student(current_user.id)
        return [self._response(school_class) for school_class in classes]

    def get(self, class_id: str, current_user: User) -> ClassResponse:
        school_class = self._get_visible_class(class_id, current_user)
        return self._response(school_class)

    def update(self, class_id: str, payload: ClassUpdate, current_user: User) -> ClassResponse:
        self._require_teacher(current_user)
        school_class = self._get_owned_class(class_id, current_user)
        if payload.name is not None:
            name = payload.name.strip()
            if not name:
                raise HTTPException(status_code=422, detail="Class name cannot be empty")
            existing = self.classes.get_by_name(name)
            if name == school_class.id:
                raise HTTPException(status_code=422, detail="Class name must be different from its ID")
            if existing is not None and existing.id != school_class.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Class name already exists")
            school_class.name = name
        if payload.password is not None:
            school_class.password_hash = hash_password(payload.password)
        try:
            school_class = self.classes.update(school_class)
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Class name already exists") from exc
        return self._response(school_class)

    def delete(self, class_id: str, current_user: User) -> None:
        self._require_teacher(current_user)
        school_class = self._get_owned_class(class_id, current_user)
        if school_class.tasks:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A class cannot be deleted while tasks are assigned to it",
            )
        self.classes.delete(school_class)

    def join(self, payload: ClassJoin, current_user: User) -> JoinedClassResponse:
        if current_user.role != UserRole.STUDENT:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student role required")
        school_class = self.classes.get_by_name(payload.name.strip())
        if school_class is None or not verify_password(payload.password, school_class.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid class name or password")
        if self.classes.get_enrollment(school_class.id, current_user.id) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student is already enrolled in this class")
        enrollment = ClassEnrollment(
            id=str(uuid.uuid4()),
            class_id=school_class.id,
            user_id=current_user.id,
        )
        try:
            enrollment = self.classes.enroll(enrollment)
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student is already enrolled in this class") from exc
        return JoinedClassResponse(
            id=school_class.id,
            name=school_class.name,
            joined_at=enrollment.joined_at.replace(tzinfo=timezone.utc) if enrollment.joined_at.tzinfo is None else enrollment.joined_at.astimezone(timezone.utc),
        )

    def leave(self, class_id: str, current_user: User) -> None:
        enrollment = self.classes.get_enrollment(class_id, current_user.id)
        if enrollment is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found")
        self.database.delete(enrollment)
        self.database.commit()

    def create_topic(
        self,
        class_id: str,
        payload: TopicCreate,
        current_user: User,
    ) -> TopicResponse:
        school_class = self._get_owned_class(class_id, current_user)
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=422, detail="Topic name cannot be empty")
        if self.classes.get_topic_by_name(school_class.id, name) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Topic name already exists in this class")
        topic = Topic(
            id=str(uuid.uuid4()),
            class_id=school_class.id,
            name=name,
            position=(
                payload.position
                if payload.position is not None
                else self.classes.get_next_topic_position(school_class.id)
            ),
        )
        try:
            return self._topic_response(self.classes.create_topic(topic))
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Topic position already exists") from exc

    def list_topics(self, class_id: str, current_user: User) -> list[TopicResponse]:
        school_class = self._get_visible_class(class_id, current_user)
        return [
            self._topic_response(topic)
            for topic in self.classes.get_topics_for_class(school_class.id)
        ]

    def update_topic(
        self,
        class_id: str,
        topic_id: str,
        payload: TopicUpdate,
        current_user: User,
    ) -> TopicResponse:
        school_class = self._get_owned_class(class_id, current_user)
        topic = self.classes.get_topic_by_id(topic_id)
        if topic is None or topic.class_id != school_class.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
        if payload.name is not None:
            name = payload.name.strip()
            if not name:
                raise HTTPException(status_code=422, detail="Topic name cannot be empty")
            existing = self.classes.get_topic_by_name(school_class.id, name)
            if existing is not None and existing.id != topic.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Topic name already exists in this class")
            topic.name = name
        if payload.position is not None:
            topic.position = payload.position
        try:
            return self._topic_response(self.classes.update_topic(topic))
        except IntegrityError as exc:
            self.database.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Topic position already exists") from exc

    def _get_owned_class(self, class_id: str, current_user: User) -> Class:
        school_class = self.classes.get_by_id(class_id)
        if school_class is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
        if current_user.role != UserRole.ADMIN and school_class.teacher_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this class")
        return school_class

    def _get_visible_class(self, class_id: str, current_user: User) -> Class:
        school_class = self.classes.get_by_id(class_id)
        if school_class is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
        if current_user.role == UserRole.ADMIN:
            return school_class
        if current_user.role == UserRole.TEACHER:
            if school_class.teacher_id != current_user.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Class not accessible")
        elif self.classes.get_enrollment(class_id, current_user.id) is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student is not enrolled in this class")
        return school_class

    @staticmethod
    def _require_teacher(user: User) -> None:
        if user.role not in {UserRole.TEACHER, UserRole.ADMIN}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher or administrator role required")

    @staticmethod
    def _response(school_class: Class) -> ClassResponse:
        return ClassResponse(
            id=school_class.id,
            name=school_class.name,
            teacher_id=school_class.teacher_id,
            created_at=school_class.created_at.replace(tzinfo=timezone.utc) if school_class.created_at.tzinfo is None else school_class.created_at.astimezone(timezone.utc),
            student_ids=[enrollment.user_id for enrollment in school_class.enrollments],
            student_count=len(school_class.enrollments),
        )

    @staticmethod
    def _topic_response(topic: Topic) -> TopicResponse:
        return TopicResponse(
            id=topic.id,
            class_id=topic.class_id,
            name=topic.name,
            position=topic.position,
        )
