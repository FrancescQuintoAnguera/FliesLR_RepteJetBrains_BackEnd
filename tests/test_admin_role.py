import unittest
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.api.routes.users import list_users
from app.models.domain import Class, Exercise, Task, User, UserRole
from app.models.schemas import (
    AdminUserCreate,
    AdminUserUpdate,
    ExerciseInput,
    ProgramRepresentation,
    TaskWrite,
    UserPublicResponse,
    UserResponse,
    UserCreate,
)
from app.services.auth_service import AuthService
from app.services.class_service import ClassService
from app.services.task_service import TaskService
from app.services.user_service import UserService


class AdminRoleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.database = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.database.close)

        self.admin = User(
            id="admin",
            email="admin@example.com",
            full_name="Administrator",
            password_hash="unused",
            role=UserRole.ADMIN,
        )
        self.teacher = User(
            id="teacher",
            email="teacher@example.com",
            full_name="Teacher",
            password_hash="unused",
            role=UserRole.TEACHER,
        )
        self.student = User(
            id="student",
            email="student@example.com",
            full_name="Student",
            password_hash="unused",
            role=UserRole.STUDENT,
        )
        self.school_class = Class(
            id="class",
            name="Global class",
            password_hash="unused",
            teacher=self.teacher,
        )
        self.database.add_all([self.admin, self.teacher, self.student, self.school_class])
        self.database.commit()

    def test_public_registration_cannot_assign_admin_role(self) -> None:
        payload = UserCreate(
            email="new-admin@example.com",
            full_name="New Administrator",
            password="password123",
            role=UserRole.ADMIN,
        )

        with self.assertRaises(HTTPException) as error:
            AuthService(self.database).register(payload)

        self.assertEqual(error.exception.status_code, 403)

    def test_admin_can_list_all_users_and_classes(self) -> None:
        users = UserService(self.database).list_all_users()
        classes = ClassService(self.database).list(self.admin)

        self.assertEqual({user.role for user in users}, {UserRole.ADMIN, UserRole.TEACHER, UserRole.STUDENT})
        self.assertEqual([school_class.name for school_class in classes], ["Global class"])

    def test_user_listing_returns_complete_user_details_only_to_admin(self) -> None:
        admin_users = list_users(self.admin, self.database)
        student_users = list_users(self.student, self.database)

        self.assertTrue(all(isinstance(user, UserResponse) for user in admin_users))
        self.assertEqual({user.role for user in admin_users}, {UserRole.ADMIN, UserRole.TEACHER, UserRole.STUDENT})
        self.assertTrue(all(isinstance(user, UserPublicResponse) for user in student_users))
        self.assertTrue(all(not hasattr(user, "role") for user in student_users))

    def test_admin_can_create_read_and_update_users_without_deleting_them(self) -> None:
        service = UserService(self.database)
        created = service.create_managed_user(
            AdminUserCreate(
                email="Managed@Example.com",
                full_name="Managed User",
                password="password123",
                role=UserRole.STUDENT,
                is_active=True,
            )
        )

        read = service.get_by_id(created.id)
        updated = service.update_managed_user(
            created.id,
            AdminUserUpdate(full_name="Updated User", role=UserRole.TEACHER, is_active=False),
        )

        self.assertEqual(read.email, "managed@example.com")
        self.assertEqual(updated.full_name, "Updated User")
        self.assertEqual(updated.role, UserRole.TEACHER)
        self.assertFalse(updated.is_active)

    def test_admin_can_soft_delete_managed_user(self) -> None:
        service = UserService(self.database)
        created = service.create_managed_user(
            AdminUserCreate(
                email="delete-me@example.com",
                full_name="Delete Me",
                password="password123",
                role=UserRole.STUDENT,
            )
        )

        service.delete_managed_user(created.id)

        deleted = service.get_by_id(created.id)
        self.assertFalse(deleted.is_active)
        self.assertNotIn(created.id, {user.id for user in list_users(self.admin, self.database)})
        self.assertIn(
            created.id,
            {user.id for user in service.list_all_users(include_inactive=True)},
        )

    def test_admin_cannot_delete_the_last_active_administrator(self) -> None:
        with self.assertRaises(HTTPException) as error:
            UserService(self.database).delete_managed_user(self.admin.id)

        self.assertEqual(error.exception.status_code, 409)

    def test_admin_can_access_and_update_tasks_owned_by_teacher(self) -> None:
        due_at = datetime.now(timezone.utc) + timedelta(days=1)
        task = Task(
            id="teacher-task",
            title="Teacher task",
            description="",
            due_at=due_at,
            created_by_id=self.teacher.id,
            class_id=self.school_class.id,
        )
        self.database.add(task)
        exercise = Exercise(
            id="exercise",
            task=task,
            title="Exercise",
            prompt="Complete",
            position=0,
            starter_representation={},
            reference_representation={},
        )
        self.database.add(exercise)
        self.database.commit()

        payload = TaskWrite(
            class_id=self.school_class.id,
            title="Updated by admin",
            description="",
            due_at=due_at,
            exercises=[
                ExerciseInput(
                    title="Exercise",
                    prompt="Complete",
                    reference_representation=ProgramRepresentation(),
                )
            ],
        )

        updated = TaskService(self.database).update_task(task.id, payload, self.admin)

        self.assertEqual(updated.title, "Updated by admin")
        with self.assertRaises(HTTPException) as error:
            ClassService(self.database).delete(self.school_class.id, self.admin)
        self.assertEqual(error.exception.status_code, 409)

    def test_task_write_requires_class_id(self) -> None:
        required_fields = {
            "title": "Task without a class",
            "description": "",
            "due_at": datetime.now(timezone.utc) + timedelta(days=1),
            "exercises": [
                ExerciseInput(
                    title="Exercise",
                    prompt="Complete",
                    reference_representation=ProgramRepresentation(),
                )
            ],
        }

        with self.assertRaises(ValidationError):
            TaskWrite(**required_fields)

        with self.assertRaises(ValidationError):
            TaskWrite(
                **required_fields,
                class_id=None,
            )


if __name__ == "__main__":
    unittest.main()
