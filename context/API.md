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
