# Update: Programming tasks and block-based exercises

## Context correction

The task module has been aligned with the project's educational context: learners repair or build visual programming representations using nodes and connections. Exercises are no longer authored or submitted as plain-text answers.

## Implemented

- Teachers configure a learning objective, prompt, weighted points, starter block graph, and private reference block graph per exercise.
- Students see the starter graph and submit a validated JSON graph (`version`, `nodes`, `connections`); they never receive the reference graph.
- Task points must equal the sum of exercise weights. Each deadline is timezone-aware and future-dated at task creation/update.
- Each student gets one initial attempt and three retries before the deadline.
- Submissions are stored as `pending` because the AI evaluator has not yet been implemented. Pending work is not considered incorrect, yields no score, and does not change `User.score`.
- The service exposes internal methods for a future trusted evaluator to retrieve the reference, student representation and previous attempts, then persist an evaluation without offering a public grading endpoint.
- Feedback is designed as short pedagogical hints and must not expose the corrected graph or answer.
- Existing text-answer columns are preserved during migration. Legacy attempts are labeled `legacy` and excluded from new pending attempts; old exercises require reconfiguration/replacement to work as programming exercises.

## Files changed/added

- `app/models/domain.py`: structured reference/starter graphs and grading state.
- `app/models/schemas.py`: graph validation, task DTOs, pending submission contracts and internal evaluator context/results.
- `app/repositories/task_repository.py`: task/attempt reads and persistence.
- `app/repositories/score_repository.py`: score history reads.
- `app/services/task_service.py`: role access, due date, graph attempts, pending AI flow and trusted evaluation/score recording.
- `app/api/routes/tasks.py`: task and submission endpoints.
- `app/api/routes/users.py`: personal score history endpoint.
- `app/core/database.py`: additive migration, preserving existing stored data.
- `app/main.py`: task router registration.
- `README.md`: programming-oriented API examples and pending-evaluation behavior.
- `documentation/tasks-module.md`: full specification, JSON contracts, AI boundary and migration guidance.

## Endpoints

- `POST /api/tasks`: create a task (teacher).
- `GET /api/tasks` and `GET /api/tasks/{task_id}`: role-specific task views.
- `PUT /api/tasks/{task_id}`: update a task before any submissions (teacher).
- `POST /api/tasks/{task_id}/submissions`: submit one graph per exercise (student).
- `GET /api/tasks/{task_id}/submissions/me`: read own attempts (student).
- `GET /api/tasks/{task_id}/submissions`: review all attempts (teacher).
- `GET /api/users/me/score-history`: read own score ledger.

## Verification

- Python module compilation.
- Isolated SQLite integration checks for task creation/editing, JSON block graphs, hidden reference graphs, pending grading with no balance mutation, weighted point validation, deadlines, role restrictions, attempt limits and the trusted evaluator result/score-ledger flow.
