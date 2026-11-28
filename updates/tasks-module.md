# Update: Programming tasks and block-based exercises

## Context and grading

Tasks are visual programming exercises represented as JSON graphs of blocks and connections. Teachers author each exercise with a starter graph and private reference graph; students submit their own graph. The backend validates graph structure but does not decide whether a solution is correct.

The **teacher is responsible for grading**. Submissions start as `pending` and receive no score until a teacher manually grades every exercise. No AI evaluator is part of this workflow.

## Implemented

- Teachers can create/update tasks, set objectives, prompts, weighted points, starter graphs and private reference graphs.
- Teachers can delete their own tasks before students have submitted; tasks with submissions cannot be deleted so grading history is preserved.
- Students see the starter graph and submit exactly one validated representation per exercise. Student responses never include the reference graph.
- Task points must equal the sum of exercise weights. Deadlines require a timezone and must be in the future when creating/updating.
- Each student gets one submission per task before the deadline. Any second submission is rejected, whether the first is pending or already graded.
- Teachers can list submissions and manually grade them using `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`.
- A grade includes correctness, awarded points and optional feedback for each exercise, plus optional overall feedback. Point ceilings and exercise IDs are validated.
- Grading a submission is final and can only happen once. A successful grade updates `User.score` by the improvement over the student's previous best score for that task and records a score ledger entry.
- Existing text-answer columns are preserved during migration. Legacy attempts are labeled `legacy`; old exercises require reconfiguration/replacement to work as programming exercises.
- `scripts/seed_example_tasks.py` adds three idempotent demo tasks (sequence/arithmetic, loops and conditionals) with six block-graph exercises, owned by an existing teacher account.

## Files changed/added

- `app/models/domain.py`: structured reference/starter graphs and grading state.
- `app/models/schemas.py`: graph validation, task DTOs, submissions and manual grading contracts.
- `app/repositories/task_repository.py`: task/attempt persistence and grading lookup.
- `app/repositories/score_repository.py`: score history reads.
- `app/services/task_service.py`: role access, deadlines, graph submissions, teacher grading and score recording.
- `app/api/routes/tasks.py`: task, submission, review and manual grading endpoints.
- `app/api/routes/users.py`: personal score history endpoint.
- `app/core/database.py`: additive migration, preserving existing stored data.
- `app/main.py`: task router registration.
- `README.md`: programming-oriented API examples and teacher grading request.
- `updates/documentation/tasks-module.md`: full specification and JSON contracts.

## Endpoints

- `POST /api/tasks`: create a task (teacher).
- `GET /api/tasks` and `GET /api/tasks/{task_id}`: role-specific task views.
- `PUT /api/tasks/{task_id}`: update a task before any submissions (teacher).
- `DELETE /api/tasks/{task_id}`: delete an owned task before any submissions (teacher).
- `POST /api/tasks/{task_id}/submissions`: submit one graph per exercise (student).
- `GET /api/tasks/{task_id}/submissions/me`: read own attempts (student).
- `GET /api/tasks/{task_id}/submissions`: review all attempts (teacher).
- `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`: manually grade a submission (teacher).
- `GET /api/users/me/score-history`: read own score ledger.

Run `python -m scripts.seed_example_tasks --teacher-email <existing-teacher-email>` to populate the configured database with these examples.

## Verification

- Python module compilation and diagnostics.
- Isolated SQLite checks for structured submissions, teacher-only grading, grade validation, score updates/ledger, duplicate-grade prevention, reference privacy and legacy data migration.
