Necesito planificar e implementar un nuevo módulo de gestión de Clases (`Classes`) en el proyecto. Sigue estas instrucciones paso a paso:

### 1. Documentación de la Update
- Crea o actualiza el archivo `.md` correspondiente dentro de la carpeta `/updates` siguiendo la nomenclatura del proyecto para documentar este nuevo módulo y sus cambios en la base de datos.

### 2. Estructura y Relaciones de Base de Datos (`Classes`)
Crea el modelo, migraciones y relaciones necesarias siguiendo la arquitectura actual del proyecto:
- **Entidad `Class` (Clase):** Debe contener al menos `id`, `name` (nombre de la clase, único o identificable), `password` (contraseña de acceso) y `teacher_id` (creador de la clase).
- **Relación Muchos a Muchos (N:M):** 
  - Un profesor (`teacher`) puede crear y gestionar múltiples clases (y también pertenecer a otras si aplica).
  - Un alumno (`student`) puede estar inscrito en una o varias clases simultáneamente.
  - Crea la tabla intermedia/pivote correspondiente (ej. `class_user` o `enrollments`) con su fecha de unión.

### 3. Reglas de Negocio y Seguridad
- **Creación de clases:** Únicamente los usuarios con rol `teacher` pueden crear, editar o eliminar sus propias clases.
- **Acceso / Inscripción (`Join Class`):** 
  - Para unirse a una clase existente, el usuario debe introducir el **nombre de la clase** y la **contraseña** correcta.
  - **Seguridad:** La contraseña de la clase debe almacenarse encriptada/hasheada en la base de datos (usando el mismo sistema de hashing que las contraseñas de usuario del proyecto) y validarse de forma segura al intentar entrar.
  - Evita que un usuario pueda inscribirse dos veces en la misma clase.

### 4. Integración con el Módulo de Tareas (`Tasks`)
- Vincula las tareas a una clase específica (`class_id`), de modo que los alumnos solo vean y puedan resolver las tareas pertenecientes a las clases en las que están inscritos.

**Antes de escribir código:**
1. Revisa los modelos actuales de `User`, roles y `Tasks` (si ya está implementado) para mantener la coherencia en nombres y relaciones.
2. Muéstrame el esquema de tablas/relaciones y el listado de archivos que vas a crear o modificar antes de empezar a implementar.