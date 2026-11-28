# Programming tasks and block-graph submissions

## Grading

Teachers manually qualify every exercise as correct or incorrect and may provide feedback per exercise and for the whole submission. Submissions move from `pending` to `evaluated` when all exercises have been qualified. There are no numeric points, scores, balances or score-history entries.

The backend validates graph structure only; it does not determine whether a program is correct. The reference graph is never exposed in student-facing task responses.

## Programming representation

```json
{
  "version": "1",
  "nodes": [
    {"id": "block-1", "type": "event_start", "fields": {}}
  ],
  "connections": []
}
```

Block IDs identify instances, and connections refer to those IDs. A representation may contain up to 500 nodes and 1,000 connections.

## Endpoints

All task endpoints require a valid access token.

- `POST /api/tasks`: create a task (teacher).
- `GET /api/tasks` and `GET /api/tasks/{task_id}`: read role-specific task views.
- `PUT /api/tasks/{task_id}`: update a task before any submissions (teacher).
- `DELETE /api/tasks/{task_id}`: delete a task before any submissions (owner only).
- `POST /api/tasks/{task_id}/submissions`: submit one graph per exercise (student).
- `GET /api/tasks/{task_id}/submissions/me`: read own submissions (student).
- `GET /api/tasks/{task_id}/submissions`: review all submissions (teacher).
- `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`: qualify a submission (teacher).

Students can only access tasks assigned to a class they joined. Teacher task responses include `reference_representation`; student task responses include only `starter_representation`.

### Create a task

`POST /api/tasks`

```json
{
  "title": "Loop conditions",
  "description": "Work with repetition blocks.",
  "due_at": "2099-01-30T18:00:00Z",
  "exercises": [
    {
      "title": "Repeat a sequence",
      "learning_objective": "Understand loop conditions.",
      "prompt": "Repair the loop so the action runs five times.",
      "starter_representation": {"version": "1", "nodes": [], "connections": []},
      "reference_representation": {"version": "1", "nodes": [], "connections": []}
    }
  ]
}
```

`class_id` is optional. When provided, it must identify a class owned by the teacher. `due_at` must include a timezone and be in the future. Every task must contain at least one exercise.

### Submit exercise graphs

`POST /api/tasks/{task_id}/submissions`

```json
{
  "answers": [
    {
      "exercise_id": "<exercise ID from the task response>",
      "representation": {"version": "1", "nodes": [], "connections": []}
    }
  ]
}
```

Every exercise must be included exactly once. Submissions begin with `grading_status: "pending"` and each answer has `is_correct: null` until qualified. A student may submit once per task, before its deadline.

### Qualify a submission

`PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`

```json
{
  "answers": [
    {
      "exercise_id": "<exercise ID>",
      "is_correct": true,
      "feedback": "Correctly connected the loop."
    }
  ],
  "feedback": "Review the exercise comments."
}
```

Include exactly one correctness decision per submitted exercise. Feedback is optional. Teachers may re-qualify a submission; each update replaces the previous correctness decisions and feedback, and refreshes `graded_at`. Student and teacher submission responses retain `is_correct`, `grading_status`, feedback, and `graded_at`.

## User endpoints

- `GET /api/users`: list user names and email addresses.
- `GET /api/users/me`: read the authenticated user's profile.
- `PATCH /api/users/me`: update the authenticated user's profile.

There is no score-history endpoint.

## Existing database migration

On startup, existing databases are migrated to remove numeric scoring fields and the score ledger. Tasks, exercises, submissions, correctness decisions and feedback are preserved. Legacy text-answer columns remain available as before; old text-answer exercises may need replacement to work as programming exercises.
