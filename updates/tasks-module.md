# Update: Programming tasks and block-based exercises

## Context and grading

Tasks are visual programming exercises represented as JSON graphs. Teachers provide a starter graph and a private reference graph; students submit their graph for each exercise.

Teachers qualify each exercise as correct or incorrect and can add exercise-level and overall feedback. Submissions begin as `pending` and become `evaluated` after a teacher grades every exercise. No numeric points, scores, or score history are used.

## Implemented

- Teachers can create and update tasks with objectives, prompts, starter graphs and private reference graphs.
- Students see the starter graph and submit exactly one validated representation per exercise. Student responses never include the reference graph.
- Each student gets one submission per task before the deadline. Any second submission is rejected, whether the first is pending or already graded.
- Teachers can list submissions and manually grade them using `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`.
- A grade includes a correctness decision and optional feedback for every exercise, plus optional overall feedback. Every submitted exercise must be graded exactly once.
- Grading a submission is final and can only happen once. Exercise qualification and feedback remain available without numerical scoring.
- Existing text-answer columns are preserved during migration. Legacy attempts are labeled `legacy`; old exercises require reconfiguration/replacement to work as programming exercises.
- `scripts/seed_example_tasks.py` adds three idempotent demo tasks with six block-graph exercises, owned by an existing teacher account.

## Endpoints

- `POST /api/tasks`: create a task (teacher).
- `GET /api/tasks` and `GET /api/tasks/{task_id}`: role-specific task views.
- `PUT /api/tasks/{task_id}`: update a task before any submissions (teacher).
- `DELETE /api/tasks/{task_id}`: delete an owned task before any submissions (teacher).
- `POST /api/tasks/{task_id}/submissions`: submit one graph per exercise (student).
- `GET /api/tasks/{task_id}/submissions/me`: read own submissions (student).
- `GET /api/tasks/{task_id}/submissions`: review all submissions (teacher).
- `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`: manually qualify a submission (teacher).

Run `python -m scripts.seed_example_tasks --teacher-email <existing-teacher-email>` to populate the configured database with examples.

## Verification

- Python module compilation and diagnostics.
- Isolated SQLite checks for graph submissions, teacher-only qualification, correctness and feedback persistence, duplicate-grade prevention, reference privacy and legacy data migration.
