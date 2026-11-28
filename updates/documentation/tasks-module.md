# Programming tasks and block-graph submissions

## Purpose and current AI boundary

Tasks are programming exercises represented as structured visual programs, not answer strings or source-code execution jobs. Teachers configure an exercise statement, a starter graph, a private reference graph and its point weight. Students submit their current graph as JSON nodes and connections.

The AI evaluator is **not implemented yet**. New submissions are persisted with `grading_status: "pending"`. Pending work receives no points and is not marked correct or incorrect. No answer key is exposed in student task or submission responses. The service provides an internal evaluation context and a trusted result-persistence method for the future pedagogical agent.

When implemented, the evaluator must compare program logic/structure, use the student's earlier attempts as context, provide concise actionable hints, and never output the corrected graph or reference solution.

## Module files

- `app/models/domain.py`: `Task`, `Exercise`, `TaskSubmission`, `ExerciseSubmission`, and `ScoreTransaction`.
- `app/models/schemas.py`: task DTOs, validated block graph, submissions, and internal AI evaluation input/output context.
- `app/repositories/task_repository.py`: task and attempt persistence, attempt lookup and evaluation loading.
- `app/repositories/score_repository.py`: points ledger queries.
- `app/services/task_service.py`: role checks, deadlines, point allocation, attempt limits, pending grading, and trusted AI result recording.
- `app/api/routes/tasks.py`: task authoring, task reads, student submissions and teacher review.
- `app/api/routes/users.py`: personal score history endpoint.
- `app/core/database.py`: additive SQLite schema migration for the new model fields and tables.
- `app/main.py`: router registration.
- `README.md`: short setup and API walkthrough.
- `updates/tasks-module.md`: change summary for this update.

## Programming representation format

Each graph has a version, nodes and connections:

```json
{
  "version": "1",
  "nodes": [
    {"id": "start", "type": "start", "fields": {}},
    {"id": "repeat", "type": "repeat", "fields": {"count": 3}}
  ],
  "connections": [
    {"id": "flow-1", "source": "start", "target": "repeat"}
  ]
}
```

Node and connection identifiers must be unique. Each connection endpoint must reference a node in that representation. Payloads are limited to 500 nodes and 1,000 connections. The backend stores and validates this graph shape; it does not execute submitted code.

## Data model

### Task

`Task` contains an ID, title, description, positive `total_points`, timezone-aware `due_at`, creator and ordered exercises. A task's total must equal the sum of its exercise weights.

### Exercise

An exercise contains:

- `title`, `learning_objective` and `prompt`: learning goal and student-facing task.
- `points`: teacher-assigned positive weight; weights need not be equal.
- `starter_representation`: initial or intentionally incomplete graph shown to the student.
- `reference_representation`: teacher's intended solution graph, private to teacher and the future AI evaluator.
- `position`: ordering in the task.

The starter and reference graphs are never used for exact JSON equality. They provide pedagogical and evaluation context.

### TaskSubmission and ExerciseSubmission

One task submission contains exactly one representation per exercise. Every submission records its student, task, attempt number, timestamp and grading state. A submission and its exercise entries start as `pending`, with no correctness decision and no awarded points.

Four total submissions (the initial attempt plus three retries) are allowed per student and task before the due date. Pending submissions count toward that limit. The teacher cannot edit a task after the first submission, preserving the exercise definitions used by students.

### ScoreTransaction

The existing `User.score` balance remains the aggregate. A ledger row is written only once an evaluator result is recorded. Point deltas are non-negative. Evaluated retries update the balance only by the improvement over the best previously evaluated result for that task. Incorrect work and late attempts do not subtract points.

## Roles and privacy

- All `/api/tasks` endpoints require a valid access token.
- `teacher` users can create and edit tasks and review all task submissions.
- `student` users can read the student view and submit their own graph.
- Teacher task views include `reference_representation`; student task views include only `starter_representation`.
- Student submission responses show the student's own submitted graph and grading status. Teacher review shows student submissions and AI feedback.
- The reference graph and grading context are not returned by any student-facing endpoint.

## API

All JSON request bodies use `Content-Type: application/json`. Authenticated requests use `Authorization: Bearer <access_token>`.

### `POST /api/tasks` — create (teacher only)

```json
{
  "title": "Loop conditions",
  "description": "Work with repetition blocks.",
  "total_points": 10,
  "due_at": "2099-01-30T18:00:00Z",
  "exercises": [
    {
      "title": "Repeat a sequence",
      "learning_objective": "Understand loop count and exit conditions.",
      "prompt": "Repair the loop so the action runs five times.",
      "points": 7,
      "starter_representation": {
        "version": "1",
        "nodes": [
          {"id": "start", "type": "start", "fields": {}},
          {"id": "repeat", "type": "repeat", "fields": {"count": 3}}
        ],
        "connections": [
          {"id": "flow-1", "source": "start", "target": "repeat"}
        ]
      },
      "reference_representation": {
        "version": "1",
        "nodes": [
          {"id": "start", "type": "start", "fields": {}},
          {"id": "repeat", "type": "repeat", "fields": {"count": 5}}
        ],
        "connections": [
          {"id": "flow-1", "source": "start", "target": "repeat"}
        ]
      }
    },
    {
      "title": "Connect the output",
      "learning_objective": "Understand sequential execution.",
      "prompt": "Connect the output after the calculation.",
      "points": 3,
      "starter_representation": {
        "version": "1",
        "nodes": [
          {"id": "start", "type": "start", "fields": {}},
          {"id": "calculate", "type": "math_operation", "fields": {"operator": "add"}},
          {"id": "output", "type": "output", "fields": {}}
        ],
        "connections": []
      },
      "reference_representation": {
        "version": "1",
        "nodes": [
          {"id": "start", "type": "start", "fields": {}},
          {"id": "calculate", "type": "math_operation", "fields": {"operator": "add"}},
          {"id": "output", "type": "output", "fields": {}}
        ],
        "connections": [
          {"id": "flow-1", "source": "start", "target": "calculate"},
          {"id": "flow-2", "source": "calculate", "target": "output"}
        ]
      }
    }
  ]
}
```

`due_at` must include a timezone and be in the future. The example date is illustrative and must be adjusted when testing. The weights `7 + 3` must equal `total_points: 10`.

### `GET /api/tasks` and `GET /api/tasks/{task_id}`

Return tasks in the caller's role-specific view. Student exercise responses omit `reference_representation`.

### `PUT /api/tasks/{task_id}` — edit (teacher only)

Accepts the same body as task creation. Editing is rejected after any student submission.

### `POST /api/tasks/{task_id}/submissions` — submit block graphs (student only)

```json
{
  "answers": [
    {
      "exercise_id": "<exercise ID from the task response>",
      "representation": {
        "version": "1",
        "nodes": [
          {"id": "start", "type": "start", "fields": {}},
          {"id": "repeat", "type": "repeat", "fields": {"count": 5}}
        ],
        "connections": [
          {"id": "flow-1", "source": "start", "target": "repeat"}
        ]
      }
    },
    {
      "exercise_id": "<second exercise ID>",
      "representation": {
        "version": "1",
        "nodes": [
          {"id": "start", "type": "start", "fields": {}},
          {"id": "calculate", "type": "math_operation", "fields": {"operator": "add"}},
          {"id": "output", "type": "output", "fields": {}}
        ],
        "connections": [
          {"id": "flow-1", "source": "start", "target": "calculate"},
          {"id": "flow-2", "source": "calculate", "target": "output"}
        ]
      }
    }
  ]
}
```

Every exercise must be included exactly once. Unknown or duplicate exercises and invalid graph edges are rejected. Submissions after `due_at` return `409 Conflict`.

Until the AI evaluator is implemented, a successful submission response has:

- `grading_status: "pending"`.
- `score_points: null`.
- `points_added: 0`.
- `feedback: null`.
- Per-exercise `grading_status: "pending"` and `points_awarded: 0`.
- `attempts_remaining`.

This is explicitly an unevaluated state, not a result of zero points. No balance change occurs.

### `GET /api/tasks/{task_id}/submissions/me` — own attempts (student only)

Returns the student's own attempt history, including submitted representations and pending/evaluated states.

### `GET /api/tasks/{task_id}/submissions` — review (teacher only)

Returns student identity, submitted graphs, grading state, and any evaluator feedback. Students receive `403 Forbidden`.

### `GET /api/users/me/score-history`

Returns the authenticated user's score ledger. Pending submissions do not create ledger entries.

## Future AI evaluator integration contract

There is deliberately no public endpoint that accepts an evaluation from a client. A trusted agent/background worker will:

1. Call `TaskService.get_ai_evaluation_context(submission_id)` for a pending submission. The context includes the prompt, learning objective, starter graph, private reference graph, student graph and prior attempts.
2. Compare program logic pedagogically; it must not return the corrected graph or repeat the reference solution.
3. Produce a `TaskEvaluationInput` with one result per exercise: `is_correct`, `points_awarded` (from zero up to the exercise's weight), and short hint-only feedback.
4. Call `TaskService.record_ai_evaluation(submission_id, result)`. The service validates exercise IDs and point ceilings, records the evaluation once, writes the ledger, and increases the user balance only by any improvement over the previous best score.

Repeating an evaluation after a submission has been evaluated is rejected with `409 Conflict`.

## Existing database migration

Startup adds missing structured graph and grading columns and creates new tables without deleting existing data. Existing text-answer exercises are not valid programming graph exercises. Their legacy answer column is preserved but never exposed; update them before use if they have no submissions, or create replacement tasks if they already have submissions. Legacy submissions are marked `legacy` and are not treated as pending AI work or counted against new attempts.

## Manual API verification

1. Register/login as a teacher and create a task with graph JSON and unequal weights.
2. Register/login as a student and confirm the task response contains `starter_representation` but not `reference_representation`.
3. Submit a graph for each exercise and confirm the result is `pending`, with no score or feedback and no change to `User.score`.
4. Use invalid node references, duplicate IDs, wrong point totals, or a past deadline and confirm validation fails.
5. Confirm that a student cannot create/edit a task or review all submissions.
6. Confirm the fifth submission is rejected and late submissions never change the score balance.
