# API de FliesLR

Base URL local: `http://127.0.0.1:8000`

Todos los endpoints JSON utilizan `Content-Type: application/json`, salvo los que no tienen body.

Los endpoints protegidos requieren:

```http
Authorization: Bearer <access_token>
```

Obtén el token con `POST /api/auth/login`.

## Roles

- `student`: puede consultar sus clases y tareas, entregar tareas y actualizar su progreso.
- `teacher`: puede crear y gestionar sus clases y tareas.
- `admin`: puede consultar el 100% de usuarios, clases y tareas. También puede gestionar clases y tareas ajenas y consultar sus envíos.

## Matriz CRUD

| Entidad | Crear | Leer | Actualizar | Eliminar |
|---|---|---|---|---|
| Usuarios | `POST /api/users` para administradores; registro público por `POST /api/auth/register` | `GET /api/users`, `GET /api/users/me`, `GET /api/users/admin`, `GET /api/users/{user_id}` | `PATCH /api/users/me`, `PATCH /api/users/{user_id}` | `DELETE /api/users/{user_id}` como desactivación segura |
| Clases | `POST /api/classes` | `GET /api/classes`, `GET /api/classes/{class_id}` | `PUT /api/classes/{class_id}` | `DELETE /api/classes/{class_id}` |
| Tareas | `POST /api/tasks` | `GET /api/tasks`, `GET /api/tasks/{task_id}` | `PUT /api/tasks/{task_id}` | `DELETE /api/tasks/{task_id}` |

La eliminación de usuarios es una desactivación segura. Conserva integridad referencial e historial de clases, tareas, entregas y progreso, y impide que el usuario vuelva a iniciar sesión.

## Salud

### `GET /`

Comprueba que el servicio está disponible.

No requiere autenticación ni body.

Respuesta:

```json
{
  "status": "ok"
}
```

## Autenticación

### `POST /api/auth/register`

Registra un usuario. Los roles públicos permitidos son `student` y `teacher`. No se puede crear un `admin` mediante este endpoint.

Body:

```json
{
  "email": "student@example.com",
  "full_name": "Student Name",
  "password": "password123",
  "role": "student"
}
```

Ejemplo de profesor:

```json
{
  "email": "teacher@example.com",
  "full_name": "Teacher Name",
  "password": "teacher123",
  "role": "teacher"
}
```

`password` debe tener entre 8 y 128 caracteres.

### `POST /api/auth/login`

Inicia sesión y devuelve el token JWT.

Body:

```json
{
  "email": "teacher@example.com",
  "password": "teacher123"
}
```

Respuesta:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer"
}
```

## Usuarios

### `GET /api/users`

Lista usuarios activos. `student` y `teacher` reciben únicamente `full_name` y `email`. `admin` recibe la información completa de cada perfil activo: `id`, `email`, `full_name`, `role`, `is_active` y `created_at`.

No tiene body y requiere autenticación.

Los usuarios desactivados por borrado lógico no aparecen en esta lista. La respuesta administrativa nunca incluye el hash de contraseña.

Ejemplo de respuesta para `admin`:

```json
[
  {
    "id": "user-id",
    "email": "student@example.com",
    "full_name": "Student Name",
    "role": "student",
    "is_active": true,
    "created_at": "2026-11-28T22:00:00Z"
  }
]
```

### `GET /api/users/me`

Devuelve el perfil completo del usuario autenticado.

No tiene body.

Respuesta de ejemplo:

```json
{
  "id": "user-id",
  "email": "teacher@example.com",
  "full_name": "Teacher Name",
  "role": "teacher",
  "is_active": true,
  "created_at": "2026-11-28T22:00:00Z"
}
```

### `PATCH /api/users/me`

Actualiza el nombre del usuario autenticado.

Body:

```json
{
  "full_name": "Updated Name"
}
```

### `POST /api/users`

Crea un usuario gestionado por un administrador.

Solo puede ejecutarse con rol `admin`. Permite crear usuarios `student`, `teacher` o `admin`.

Body:

```json
{
  "email": "managed-user@example.com",
  "full_name": "Managed User",
  "password": "password123",
  "role": "student",
  "is_active": true
}
```

`role` admite `student`, `teacher` y `admin`. `is_active` es opcional y vale `true` por defecto.

### `GET /api/users/{user_id}`

Consulta un usuario concreto.

Solo puede ejecutarse con rol `admin`.

No tiene body.

Ejemplo:

```text
GET /api/users/82ccaa5d-c2c7-4b6d-bfe5-75af8e9d1234
```

### `PATCH /api/users/{user_id}`

Actualiza nombre, rol y estado de un usuario concreto.

Solo puede ejecutarse con rol `admin`. Todos los campos son opcionales.

Body de ejemplo:

```json
{
  "full_name": "Updated Managed User",
  "role": "teacher",
  "is_active": true
}
```

Ejemplo para desactivar una cuenta sin eliminarla:

```json
{
  "is_active": false
}
```

El backend impide desactivar o degradar al último administrador activo para evitar dejar el sistema sin administración.

### `DELETE /api/users/{user_id}`

Desactiva un usuario mediante borrado lógico. Solo puede ejecutarse con rol `admin`.

No tiene body.

Ejemplo:

```text
DELETE /api/users/82ccaa5d-c2c7-4b6d-bfe5-75af8e9d1234
```

Devuelve `200 OK`:

```json
{
  "message": "User deleted successfully"
}
```

El usuario conserva su registro e historial, pero pasa a `is_active: false` y no puede iniciar sesión.

El backend rechaza con `409 Conflict` desactivar al último administrador activo.

### `GET /api/users/admin`

Lista usuarios activos con rol, estado y fecha de creación. Los usuarios inactivos pueden incluirse para auditoría mediante `?include_inactive=true`.

No tiene body.

Solo puede ejecutarse con rol `admin`.

Ejemplo para incluir también usuarios inactivos:

```text
GET /api/users/admin?include_inactive=true
```

Respuesta de ejemplo:

```json
[
  {
    "id": "admin-id",
    "email": "admin@example.com",
    "full_name": "Initial Administrator",
    "role": "admin",
    "is_active": true,
    "created_at": "2026-11-28T22:00:00Z"
  }
]
```

## Clases

### `POST /api/classes`

Crea una clase. Disponible para `teacher` y `admin`.

Body:

```json
{
  "name": "1r ESO A",
  "password": "classe123"
}
```

`name` debe tener entre 1 y 120 caracteres. `password` debe tener entre 8 y 128 caracteres.

### `GET /api/classes`

Lista las clases visibles para el usuario autenticado:

- `student`: clases a las que está inscrito.
- `teacher`: clases creadas por ese profesor.
- `admin`: todas las clases del sistema.

No tiene body.

### `GET /api/classes/{class_id}`

Consulta una clase concreta.

No tiene body.

Ejemplo de ruta:

```text
GET /api/classes/3a1cb2c2-8b4d-4c1e-a6f1-9f4dc9fe1234
```

Un `admin` puede consultar cualquier clase.

### `POST /api/classes/{class_id}/topics`

Crea un tema en una clase. Disponible para el propietario de la clase y para `admin`.

Body:

```json
{
  "name": "Variables",
  "position": 0
}
```

`position` es opcional; si se omite, el tema se añade al final. Los nombres y las posiciones deben ser únicos dentro de la clase.

### `GET /api/classes/{class_id}/topics`

Lista los temas de una clase en orden de `position`. Disponible para los usuarios que pueden consultar la clase.

Respuesta:

```json
[
  {
    "id": "topic-id",
    "class_id": "class-id",
    "name": "Variables",
    "position": 0
  }
]
```

### `PATCH /api/classes/{class_id}/topics/{topic_id}`

Actualiza el nombre o la posición de un tema. Disponible para el propietario de la clase y para `admin`. Ambos campos son opcionales.

Body:

```json
{
  "name": "Variables y operaciones",
  "position": 1
}
```

### `PUT /api/classes/{class_id}`

Modifica una clase. Disponible para el propietario y para `admin`.

Body con ambos campos opcionales:

```json
{
  "name": "1r ESO B",
  "password": "new-classe123"
}
```

Ejemplo modificando solo el nombre:

```json
{
  "name": "1r ESO B"
}
```

Ejemplo modificando solo la contraseña:

```json
{
  "password": "new-classe123"
}
```

### `DELETE /api/classes/{class_id}`

Elimina una clase. Disponible para el propietario y para `admin`.

No tiene body.

Devuelve `204 No Content`.

Si hay tareas asignadas a esa clase, el borrado se rechaza con `409 Conflict` para evitar que las tareas se queden sin `class_id`.

### `POST /api/classes/join`

Inscribe al usuario autenticado en una clase mediante el nombre y la contraseña. Solo disponible para `student`.

Body:

```json
{
  "name": "1r ESO A",
  "password": "classe123"
}
```

### `DELETE /api/classes/{class_id}/membership`

Permite a un estudiante abandonar una clase.

No tiene body.

Devuelve `204 No Content`.

## Tareas

Las representaciones visuales siguen el formato siguiente:

```json
{
  "version": "1",
  "nodes": [
    {
      "id": "start-instance-id",
      "type": "event_whenflagclicked",
      "fields": {}
    }
  ],
  "connections": []
}
```

Los IDs de los nodos deben ser únicos dentro de la representación. Las conexiones deben referenciar IDs existentes.

### `POST /api/tasks`

Crea una tarea. Disponible para `teacher` y `admin`.

Body completo:

```json
{
  "class_id": "3a1cb2c2-8b4d-4c1e-a6f1-9f4dc9fe1234",
  "topic_id": "topic-id",
  "position": 0,
  "title": "Variables y operaciones",
  "description": "Practica conceptos básicos",
  "due_at": "2099-01-30T18:00:00Z",
  "exercises": [
    {
      "title": "Exercise 1",
      "learning_objective": "Practicar el flujo de una secuencia",
      "prompt": "Conecta el inicio con el bloque de suma.",
      "starter_representation": {
        "version": "1",
        "nodes": [
          {
            "id": "start-instance",
            "type": "event_whenflagclicked",
            "fields": {}
          },
          {
            "id": "sum-instance",
            "type": "operator_add",
            "fields": {
              "NUM1": 7,
              "NUM2": 2
            }
          }
        ],
        "connections": [
          {
            "id": "start-to-sum",
            "source": "start-instance",
            "target": "sum-instance",
            "source_port": "next",
            "target_port": "previous"
          }
        ]
      },
      "reference_representation": {
        "version": "1",
        "nodes": [
          {
            "id": "reference-start",
            "type": "event_whenflagclicked",
            "fields": {}
          },
          {
            "id": "reference-sum",
            "type": "operator_add",
            "fields": {
              "NUM1": 7,
              "NUM2": 5
            }
          }
        ],
        "connections": []
      }
    }
  ]
}
```

`class_id` es obligatorio y debe identificar una clase existente. Los profesores solo pueden usar clases propias; los administradores pueden usar cualquier clase. `due_at` debe incluir zona horaria y estar en el futuro.
`topic_id` y `position` son opcionales: `topic_id` asocia la tarea a un tema de la misma clase y, si se omite `position`, la tarea se añade al final del tema. Una tarea puede no tener tema. En una actualización, si se omite `topic_id` o `position`, se conserva la asociación o el orden existente.
Las tareas creadas con versiones anteriores que ya tengan `class_id` nulo no se reasignan automáticamente; inclúyeles una clase al actualizarlas.

### `GET /api/tasks`

Lista las tareas visibles:

- `student`: tareas heredadas sin clase y tareas de sus clases inscritas.
- `teacher`: tareas creadas por ese profesor.
- `admin`: todas las tareas del sistema.

No tiene body.

Los profesores y administradores reciben las representaciones de referencia. Los estudiantes reciben únicamente la representación inicial.

### `GET /api/tasks/{task_id}`

Consulta una tarea concreta.

No tiene body.

Ejemplo:

```text
GET /api/tasks/92bb5ec1-17e4-4ed7-96aa-a2b5a12ce678
```

Un `admin` puede consultar cualquier tarea.

### `PUT /api/tasks/{task_id}`

Actualiza una tarea. Disponible para el creador y para `admin`, únicamente si la tarea todavía no tiene entregas.

Body:

```json
{
  "class_id": "3a1cb2c2-8b4d-4c1e-a6f1-9f4dc9fe1234",
  "title": "Updated task title",
  "description": "Updated description",
  "due_at": "2099-02-15T18:00:00Z",
  "exercises": [
    {
      "title": "Exercise 1",
      "learning_objective": "Practicar operaciones",
      "prompt": "Configura una suma.",
      "starter_representation": {
        "version": "1",
        "nodes": [],
        "connections": []
      },
      "reference_representation": {
        "version": "1",
        "nodes": [],
        "connections": []
      }
    }
  ]
}
```

La operación sustituye la lista completa de ejercicios.
`class_id` también es obligatorio en las actualizaciones y no puede ser `null`.

### Seguimiento del tiempo de ejercicios (estudiante)

Los siguientes endpoints solo están disponibles para `student` y registran el tiempo con el reloj del servidor. El alumno solo puede operar sobre sus propias sesiones y sobre tareas visibles para él. No se aceptan timestamps ni duraciones enviados por el cliente.

- `POST /api/tasks/{task_id}/exercises/{exercise_id}/start`: inicia el intento o reanuda uno pausado. Repetirlo mientras el intento ya está activo es idempotente.
- `POST /api/tasks/{task_id}/exercises/{exercise_id}/pause`: pausa el intento y acumula el tiempo activo.
- `POST /api/tasks/{task_id}/exercises/{exercise_id}/complete`: completa el intento. Debe existir un intento iniciado; al volver a iniciar un ejercicio ya completado se crea un nuevo intento.

Cada endpoint devuelve el intento actualizado:

```json
{
  "id": "attempt-id",
  "task_id": "task-id",
  "exercise_id": "exercise-id",
  "attempt_number": 1,
  "started_at": "2026-11-28T22:00:00Z",
  "completed_at": null,
  "duration_seconds": 75,
  "duration": "1m 15s",
  "status": "in_progress"
}
```

`status` puede ser `in_progress`, `paused` o `completed`. Si se entrega la tarea mientras hay intentos activos o pausados, el servidor los cierra. Los promedios por ejercicio incluyen solo intentos completados; los intentos en curso pueden contribuir al tiempo parcial del alumno y al KPI global de la tarea.

### `DELETE /api/tasks/{task_id}`

Elimina una tarea. Disponible para el creador y para `admin`, únicamente si no tiene entregas.

No tiene body.

Devuelve `200 OK`:

```json
{
  "message": "Task deleted successfully"
}
```

### `POST /api/tasks/{task_id}/submissions`

Permite a un estudiante entregar una tarea.

Solo disponible para `student`. La tarea debe ser visible para el estudiante y debe estar antes del plazo.

Body:

```json
{
  "answers": [
    {
      "exercise_id": "exercise-id-1",
      "representation": {
        "version": "1",
        "nodes": [
          {
            "id": "answer-start",
            "type": "event_whenflagclicked",
            "fields": {}
          },
          {
            "id": "answer-sum",
            "type": "operator_add",
            "fields": {
              "NUM1": 7,
              "NUM2": 5
            }
          }
        ],
        "connections": [
          {
            "id": "answer-start-to-sum",
            "source": "answer-start",
            "target": "answer-sum",
            "source_port": "next",
            "target_port": "previous"
          }
        ]
      }
    }
  ]
}
```

Debe enviarse exactamente una respuesta por ejercicio.

### `GET /api/tasks/{task_id}/submissions/me`

Devuelve los envíos propios del estudiante para una tarea.

Solo disponible para `student`.

No tiene body.

### `POST /api/tasks/{task_id}/progress`

Crea o actualiza el progreso del estudiante en una tarea.

Solo disponible para `student`.

Body:

```json
{
  "current_step": 2,
  "points": 10,
  "elapsed_seconds": 24,
  "status": "active"
}
```

`current_step` puede ser un entero o un string. `points` y `elapsed_seconds` deben ser iguales o superiores a cero.

Ejemplo con string:

```json
{
  "current_step": "exercise-1",
  "points": 5,
  "elapsed_seconds": 12,
  "status": "active"
}
```

### `GET /api/tasks/{task_id}/progress`

Devuelve el progreso visible de una tarea.

No tiene body.

Para tareas accesibles, devuelve únicamente los registros de estudiantes.

### `GET /api/tasks/{task_id}/submissions`

Devuelve todos los envíos de una tarea.

Disponible para `teacher` y `admin`.

No tiene body.

Un `admin` puede consultar los envíos de cualquier tarea.

### `GET /api/tasks/{task_id}/tracking`

Devuelve las métricas y el listado de entregas de una tarea. Disponible para el profesor propietario y para `admin`.

Filtros opcionales:

- `search`: busca parcialmente por nombre completo o correo del alumno.
- `status`: `pending` o `evaluated`. Si se omite, incluye todos los estados.

Los filtros solo afectan al listado `submissions`; los indicadores y `delivery_status` siempre representan la tarea completa.
Además del listado de entregas, la respuesta incluye `exercise_metrics`, `student_progress` y `classroom_distribution`.

Respuesta:

```json
{
  "students_with_submissions": 2,
  "average_time": "14m 30s",
  "participation": 66.67,
  "total_submissions": 2,
  "delivery_status": {
    "status": "in_progress",
    "total_submissions": 2,
    "pending": 1,
    "evaluated": 1,
    "not_submitted": 1
  },
  "submissions": [
    {
      "submission_id": "submission-id",
      "student_id": "student-id",
      "student_name": "Student Name",
      "student_email": "student@example.com",
      "submitted_at": "2026-11-28T22:00:00Z",
      "status": "pending",
      "elapsed_seconds": 870,
      "grade": null,
      "feedback": null,
      "current_progress": null
    }
  ],
  "exercise_metrics": [
    {
      "exercise_id": "exercise-id",
      "title": "Exercise 1",
      "position": 0,
      "completed_attempts": 2,
      "average_duration_seconds": 255,
      "average_duration": "4m 15s",
      "total_duration_seconds": 510
    }
  ],
  "student_progress": [
    {
      "student_id": "student-id",
      "student_name": "Student Name",
      "student_email": "student@example.com",
      "topic_id": "topic-id",
      "topic_name": "Variables",
      "topic_order": 0,
      "task_id": "task-id",
      "task_title": "Variables y operaciones",
      "task_order": 0,
      "current_exercise_id": "exercise-id",
      "current_exercise_title": "Exercise 1",
      "completed_tasks": 1,
      "total_tasks": 3,
      "progress_percentage": 33.33,
      "activity_status": "in_progress",
      "time_spent_seconds": 870,
      "formatted_time": "14m 30s"
    }
  ],
  "classroom_distribution": [
    {
      "topic_id": "topic-id",
      "topic_name": "Variables",
      "topic_order": 0,
      "task_id": "task-id",
      "task_title": "Variables y operaciones",
      "task_order": 0,
      "activity_status": "in_progress",
      "student_count": 1
    }
  ]
}
```

`students_with_submissions` cuenta alumnos únicos; `total_submissions` cuenta todos los intentos. `participation` es el porcentaje de alumnos con entrega respecto a las matrículas de la clase y vale `0` si no hay alumnos matriculados. `average_time` es la media del tiempo total registrado por alumno en los ejercicios de esta tarea; incluye el intervalo activo parcial y no usa `elapsed_seconds` legado. Los alumnos sin intentos no entran en la media. Si no hay tiempos o la media es cero, devuelve `"-"`.

`delivery_status.status` puede ser `no_submissions`, `in_progress` o `completed`. El estado es `completed` cuando todos los alumnos matriculados han entregado y todas las entregas están evaluadas. `not_submitted` cuenta alumnos matriculados sin entrega. Las entregas tardías no aparecen: la API rechaza entregas posteriores a la fecha límite.

`exercise_metrics` devuelve un elemento por ejercicio. `average_duration_seconds` y `average_duration` se calculan solo con intentos completados; si aún no hay ninguno, el tiempo medio es `null` y el texto es `"-"`.

`student_progress` incluye el progreso actual de los alumnos matriculados. `progress_percentage` es el porcentaje de tareas completadas dentro del tema actual (o del grupo de tareas sin tema). `activity_status` puede ser `not_started`, `in_progress`, `completed` o `stopped`; una sesión pausada o sin actualización durante más de cinco minutos se considera `stopped`. `time_spent_seconds` y `formatted_time` incluyen el tiempo registrado en los ejercicios de la tarea actual.

`classroom_distribution` agrupa los alumnos por tema, tarea y estado de actividad. Los campos de tema o tarea pueden ser `null` si el alumno todavía no ha empezado o la tarea no pertenece a un tema. La información agregada solo es visible para el profesor propietario o para `admin`.

### `GET /api/tasks/{task_id}/submissions/{submission_id}`

Devuelve el detalle completo de una entrega, incluidas las representaciones enviadas, feedback y nota guardada. Disponible para el profesor propietario y para `admin`. También incluye `elapsed_seconds` cuando existe progreso registrado, y en cada respuesta de ejercicio añade `duration_seconds`, `duration`, `average_duration_seconds` y `average_duration` cuando hay datos de cronometraje. La media por ejercicio utiliza solo intentos completados.

### `PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`

Califica o actualiza la corrección de un envío.

Disponible para `teacher` y `admin`.

El body incluye la nota final manual de 0 a 10. Cada corrección crea o actualiza una fila en `grades`, vinculada al estudiante y a la tarea. Hay como máximo una fila por pareja estudiante-tarea; al corregir de nuevo, se actualizan `grade` y `graded_at`. El feedback se conserva en el envío y no se duplica en `grades`.

Body:

```json
{
  "grade": 8.5,
  "answers": [
    {
      "exercise_id": "exercise-id-1",
      "is_correct": true,
      "feedback": "Correcta."
    }
  ],
  "feedback": "Buen trabajo. Revisa los comentarios de los ejercicios."
}
```

Debe incluir exactamente una calificación por ejercicio enviado. `grade` debe estar entre `0` y `10`. `feedback` puede ser `null` o omitirse.

Ejemplo sin comentarios:

```json
{
  "grade": 6,
  "answers": [
    {
      "exercise_id": "exercise-id-1",
      "is_correct": false
    }
  ]
}
```

La respuesta de corrección incluye la nota guardada en `grade`. El estudiante también la recibe al consultar `GET /api/tasks/{task_id}/submissions/me`.

## Creación del usuario administrador

El rol `admin` no puede asignarse mediante `POST /api/auth/register`.

Desde la raíz del proyecto:

```bash
./.venv/bin/python -m scripts.seed_admin \
  --email admin@example.com \
  --full-name "Initial Administrator" \
  --password "change-this-password"
```

El script crea el usuario si no existe. Si existe con otro rol, devuelve un error y no modifica el registro. Si ya existe como `admin`, no duplica la cuenta.
