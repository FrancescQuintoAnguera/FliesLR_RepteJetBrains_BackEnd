import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.domain import Class, ClassEnrollment, User, UserRole
from app.services.class_service import ClassService


class ClassStudentCountTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.database = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.database.close)

        teacher = User(
            id="teacher",
            email="teacher@example.com",
            full_name="Teacher",
            password_hash="unused",
            role=UserRole.TEACHER,
        )
        students = [
            User(
                id=f"student-{index}",
                email=f"student{index}@example.com",
                full_name=f"Student {index}",
                password_hash="unused",
                role=UserRole.STUDENT,
            )
            for index in range(2)
        ]
        enrolled_class = Class(
            id="enrolled-class",
            name="Enrolled class",
            password_hash="unused",
            teacher=teacher,
        )
        empty_class = Class(
            id="empty-class",
            name="Empty class",
            password_hash="unused",
            teacher=teacher,
        )
        self.database.add_all(
            [
                teacher,
                *students,
                enrolled_class,
                empty_class,
                *[
                    ClassEnrollment(
                        id=f"enrollment-{index}",
                        school_class=enrolled_class,
                        student=student,
                    )
                    for index, student in enumerate(students)
                ],
            ]
        )
        self.database.commit()

    def test_class_responses_include_enrollment_count(self) -> None:
        classes = {
            school_class.id: school_class
            for school_class in ClassService(self.database).list(
                self.database.get(User, "teacher")
            )
        }

        self.assertEqual(classes["enrolled-class"].student_count, 2)
        self.assertEqual(classes["empty-class"].student_count, 0)


if __name__ == "__main__":
    unittest.main()
