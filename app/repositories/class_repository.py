from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.domain import Class, ClassEnrollment, Task, Topic, User


class ClassRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def get_by_id(self, class_id: str) -> Class | None:
        statement = select(Class).where(Class.id == class_id).options(selectinload(Class.enrollments))
        return self.database.scalar(statement)

    def get_by_name(self, name: str) -> Class | None:
        return self.database.scalar(select(Class).where(Class.name == name))

    def get_all_for_teacher(self, teacher_id: str) -> list[Class]:
        statement = (
            select(Class)
            .where(Class.teacher_id == teacher_id)
            .options(selectinload(Class.enrollments))
            .order_by(Class.created_at, Class.id)
        )
        return list(self.database.scalars(statement))

    def get_all(self) -> list[Class]:
        statement = (
            select(Class)
            .options(selectinload(Class.enrollments))
            .order_by(Class.created_at, Class.id)
        )
        return list(self.database.scalars(statement))

    def get_all_for_student(self, student_id: str) -> list[Class]:
        statement = (
            select(Class)
            .join(ClassEnrollment, ClassEnrollment.class_id == Class.id)
            .where(ClassEnrollment.user_id == student_id)
            .options(selectinload(Class.enrollments))
            .order_by(Class.created_at, Class.id)
        )
        return list(self.database.scalars(statement).unique())

    def get_topics_for_class(self, class_id: str) -> list[Topic]:
        statement = (
            select(Topic)
            .where(Topic.class_id == class_id)
            .order_by(Topic.position, Topic.id)
        )
        return list(self.database.scalars(statement))

    def get_topic_by_id(self, topic_id: str) -> Topic | None:
        return self.database.get(Topic, topic_id)

    def get_topic_by_name(self, class_id: str, name: str) -> Topic | None:
        statement = select(Topic).where(Topic.class_id == class_id, Topic.name == name)
        return self.database.scalar(statement)

    def get_next_topic_position(self, class_id: str) -> int:
        statement = select(func.coalesce(func.max(Topic.position), -1) + 1).where(Topic.class_id == class_id)
        return int(self.database.scalar(statement) or 0)

    def get_enrollment(self, class_id: str, user_id: str) -> ClassEnrollment | None:
        statement = select(ClassEnrollment).where(
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.user_id == user_id,
        )
        return self.database.scalar(statement)

    def create(self, school_class: Class) -> Class:
        self.database.add(school_class)
        self.database.commit()
        return self.get_by_id(school_class.id) or school_class

    def update(self, school_class: Class) -> Class:
        self.database.commit()
        return self.get_by_id(school_class.id) or school_class

    def create_topic(self, topic: Topic) -> Topic:
        self.database.add(topic)
        self.database.commit()
        self.database.refresh(topic)
        return topic

    def update_topic(self, topic: Topic) -> Topic:
        self.database.commit()
        self.database.refresh(topic)
        return topic

    def delete(self, school_class: Class) -> None:
        self.database.delete(school_class)
        self.database.commit()

    def enroll(self, enrollment: ClassEnrollment) -> ClassEnrollment:
        self.database.add(enrollment)
        self.database.commit()
        self.database.refresh(enrollment)
        return enrollment
