# Programming tasks and block-graph submissions

## Purpose and grading responsibility

Tasks are programming exercises represented as structured visual programs, not answer strings or source-code execution jobs. Teachers configure an exercise statement, a starter graph, a private reference graph and its point weight. Students submit their current graph as JSON nodes and connections.

The **teacher manually reviews and grades every submission**. New submissions begin with `grading_status: "pending"` and earn no points until a teacher submits a grade. There is no AI evaluator or automatic correctness check. The backend validates graph structure only; it does not determine whether the student's program is correct. The reference graph is never exposed in student-facing responses.

## Module files

- `app/models/domain.py`: `Task`, `Exercise`, `TaskSubmission`, `ExerciseSubmission`, and `ScoreTransaction`.
- `app/models/schemas.py`: task DTOs, validated block graph, submissions and teacher grade input.
- `app/repositories/task_repository.py`: task and attempt persistence and grading lookup.
- `app/repositories/score_repository.py`: points ledger queries.
- `app/services/task_service.py`: role checks, deadlines, point allocation, attempt limits and teacher grading.
- `app/api/routes/tasks.py`: task authoring, task reads, student submissions, teacher review and grading.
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
    {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
    {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002", "type": "control_repeat", "fields": {"count": 3}}
  ],
  "connections": [
    {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002"}
  ]
}
```

`id` is an opaque unique identifier for a block instance, not its name or block type. `type` describes the block kind (for example `control_repeat` or `operator_add`); multiple blocks may share a type but each gets a distinct ID. Connections refer to these instance IDs. Payloads are limited to 500 nodes and 1,000 connections. The backend validates graph structure, but not the semantics of each block's fields.

No separate backend block module is needed yet: a generic graph supports the current manual-grading workflow and keeps the API independent from the specific Scratch-like editor. Introduce a block catalog/module when the chosen editor and block definitions are fixed and server-side validation of block types, parameters or connection compatibility is required.

## Data model

### Task

`Task` contains an ID, title, description, positive `total_points`, timezone-aware `due_at`, creator and ordered exercises. A task's total must equal the sum of its exercise weights.

### Exercise

An exercise contains:

- `title`, `learning_objective` and `prompt`: learning goal and student-facing task.
- `points`: teacher-assigned positive weight; weights need not be equal.
- `starter_representation`: initial or intentionally incomplete graph shown to the student.
- `reference_representation`: teacher's intended solution graph, private to teachers.
- `position`: ordering in the task.

The backend does not compare the starter, reference and submitted graphs for correctness. Teachers inspect the submitted graph alongside the private reference and decide the result.

### TaskSubmission and ExerciseSubmission

One task submission contains exactly one representation per exercise. Every submission records its student, task, attempt number, timestamp and grading state. A submission and its exercise entries start as `pending`, with no correctness decision and no awarded points. A teacher grades each exercise and may add per-exercise and overall feedback.

Exactly one submission is allowed per student and task before the due date. A second submission is rejected even if the first is still pending. The teacher cannot edit a task after the first submission, preserving the exercise definitions used by students.

### ScoreTransaction

The existing `User.score` balance remains the aggregate. A ledger row is written when a teacher grades a submission. Point deltas are non-negative. Incorrect work and late attempts do not subtract points.

## Roles and privacy

- All `/api/tasks` endpoints require a valid access token.
- `teacher` users can create and edit tasks and review all task submissions.
- `student` users can read the student view and submit their own graph.
- Teacher task views include `reference_representation`; student task views include only `starter_representation`.
- Student submission responses show the student's own submitted graph and grading status. Teacher review shows student submissions, the private reference through teacher task views, and teacher feedback.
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
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002", "type": "control_repeat", "fields": {"count": 3}}
        ],
        "connections": [
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002"}
        ]
      },
      "reference_representation": {
        "version": "1",
        "nodes": [
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002", "type": "control_repeat", "fields": {"count": 5}}
        ],
        "connections": [
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002"}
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
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003", "type": "operator_add", "fields": {"operator": "add"}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1004", "type": "looks_say", "fields": {}}
        ],
        "connections": []
      },
      "reference_representation": {
        "version": "1",
        "nodes": [
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003", "type": "operator_add", "fields": {"operator": "add"}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1004", "type": "looks_say", "fields": {}}
        ],
        "connections": [
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003"},
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50002", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1004"}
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

### `DELETE /api/tasks/{task_id}` — delete (task owner only)

Deletes a task and its exercises, returning `204 No Content`. Deletion is rejected with `409 Conflict` after any student submission so submission and grading history is preserved.

### `POST /api/tasks/{task_id}/submissions` — submit block graphs (student only)

```json
{
  "answers": [
    {
      "exercise_id": "<exercise ID from the task response>",
      "representation": {
        "version": "1",
        "nodes": [
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002", "type": "control_repeat", "fields": {"count": 5}}
        ],
        "connections": [
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002"}
        ]
      }
    },
    {
      "exercise_id": "<second exercise ID>",
      "representation": {
        "version": "1",
        "nodes": [
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003", "type": "operator_add", "fields": {"operator": "add"}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1004", "type": "looks_say", "fields": {}}
        ],
        "connections": [
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003"},
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50002", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1003", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1004"}
        ]
      }
    }
  ]
}
```

Every exercise must be included exactly once. Unknown or duplicate exercises and invalid graph edges are rejected. Submissions after `due_at` return `409 Conflict`.

Before a teacher grades it, a successful submission response has:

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

Returns student identity, submitted graphs, grading state, and any teacher feedback. Students receive `403 Forbidden`.

### `GET /api/users/me/score-history`

Returns the authenticated user's score ledger. Pending submissions do not create ledger entries.

### `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade` — grade (teacher only)

The teacher must submit exactly one result per exercise:

```json
{
  "answers": [
    {
      "exercise_id": "<exercise ID>",
      "is_correct": true,
      "points_awarded": 7,
      "feedback": "Correctly connected the loop."
    },
    {
      "exercise_id": "<second exercise ID>",
      "is_correct": false,
      "points_awarded": 1,
      "feedback": "Review the order of the blocks."
    }
  ],
  "feedback": "Review the comments on each exercise."
}
```

The backend validates that the IDs match the submitted exercises and that awarded points do not exceed each exercise's weight. A grade is final and can only be recorded once; attempts to grade an already graded submission return `409 Conflict`. Successful grading marks the submission `evaluated`, stores the teacher's correctness decisions and feedback, records the score ledger entry, and updates the student's balance by the improvement over their previous best result for the task.

## Existing database migration

Startup adds missing structured graph and grading columns and creates new tables without deleting existing data. Existing text-answer exercises are not valid programming graph exercises. Their legacy answer column is preserved but never exposed; update them before use if they have no submissions, or create replacement tasks if they already have submissions. Legacy submissions are marked `legacy` and are not treated as new pending submissions or counted against new attempts.

## Manual API verification

1. Register/login as a teacher and create a task with graph JSON and unequal weights.
2. Register/login as a student and confirm the task response contains `starter_representation` but not `reference_representation`.
3. Submit a graph for each exercise and confirm the result is `pending`, with no score or feedback and no change to `User.score`.
4. As a teacher, read the submissions and grade one with `PATCH .../grade`; confirm the grade, feedback and score are stored.
5. Confirm students cannot grade submissions and that grading the same submission twice is rejected.
6. Use invalid node references, duplicate IDs, wrong point totals, or a past deadline and confirm validation fails.
7. Confirm a second submission is rejected and late submissions never change the score balance.
