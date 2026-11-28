# Update: Classes and enrollment module

## Implemented

- Teachers can create, update and delete their own classes.
- Students join by exact class name and password.
- Class passwords use the same PBKDF2-SHA256 password hashing system as user passwords.
- Duplicate enrollments are prevented with a unique database constraint.
- Tasks can be assigned to a class through `class_id`.
- Students can only list, read and submit tasks assigned to classes where they are enrolled.
- Teachers can only manage tasks and classes they own.

## Database schema

- `classes`: independent UUID `id`, unique human-readable `name`, `password_hash`, `teacher_id`, `created_at`. The class ID is never used as the class name.
- `class_enrollments`: `id`, `class_id`, `user_id`, `joined_at`; unique (`class_id`, `user_id`).
- `tasks.class_id`: nullable additive migration for backward compatibility.

Relations:

- `User` -> many `Class` through `Class.teacher_id` (`created_classes`).
- `User` <-> `Class` through `ClassEnrollment`.
- `Class` -> many `Task` through `Task.class_id`.

## Files changed/added

- `app/models/domain.py`: class and enrollment models, task class relation.
- `app/models/schemas.py`: class and join DTOs; `class_id` in task contracts.
- `app/repositories/class_repository.py`: class and enrollment persistence.
- `app/services/class_service.py`: role checks, password verification and enrollment rules.
- `app/api/routes/classes.py`: class endpoints.
- `app/repositories/task_repository.py`: enrolled/owned task filtering.
- `app/services/task_service.py`: class ownership and enrollment access control.
- `app/core/database.py`: additive `tasks.class_id` migration.
- `app/main.py`: class router registration.
- `README.md`: API examples.
- `updates/endpoints/classes-module.md`: endpoint examples.

## Endpoint summary

- `POST /api/classes`
- `GET /api/classes`
- `GET /api/classes/{class_id}`
- `PUT /api/classes/{class_id}`
- `DELETE /api/classes/{class_id}`
- `POST /api/classes/join`
- `DELETE /api/classes/{class_id}/membership`

## Security

Class passwords are never returned. Join attempts require both exact name and valid password verification. The enrollment and class-name uniqueness constraints protect against duplicate records.
