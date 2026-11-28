Necesito planificar e implementar una nueva actualización (Update) en el proyecto. Sigue estas instrucciones paso a paso:

> Nota: esta solicitud inicial de puntuación numérica quedó supersedida. La decisión actual es eliminar los puntos y conservar la cualificación cualitativa de cada ejercicio (`correcto/incorrecto`, estado y feedback).

### 1. Documentación de la Update
- Crea un nuevo archivo `.md` dentro de la carpeta `/updates` siguiendo la nomenclatura y estructura de los archivos anteriores de ese directorio.
- Documenta en él toda la especificación técnica de las nuevas funcionalidades descritas a continuación.

### 2. Nuevo Módulo: Gestión de Tareas (`Tasks`)
Crea el módulo completo (modelos/entidades, controladores, servicios, rutas y vistas/componentes según la arquitectura actual del proyecto) con las siguientes reglas de negocio:
- **Permisos de creación:** Solo los usuarios con rol `teacher` pueden crear, editar y configurar tareas.
- **Límite de tiempo:** Cada tarea debe tener un campo de tiempo límite (ej. `due_date` / `time_limit`). Es un requisito crítico: el sistema debe validar si la entrega está dentro de plazo.
- **Estructura y Puntuación:**
  - Una **Tarea** tiene una puntuación total asignada.
  - Una **Tarea** contiene múltiples **Ejercicios**.
  - La suma de los puntos de los ejercicios debe corresponder al valor total de la tarea, pero el `teacher` puede repartir ese peso/puntuación de forma personalizada entre los distintos ejercicios (no tiene por qué ser equitativo).

### 3. Sistema de Puntos (Ganar / Perder)
Conecta el módulo de tareas con el sistema de puntuación de los usuarios:
- Los usuarios (`students`) obtienen puntuación al resolver los ejercicios de una tarea dentro del tiempo límite.
- **Cálculo proporcional:** Un usuario puede obtener la puntuación total de la tarea, una parte proporcional (según los ejercicios resueltos correctamente y el peso asignado por el teacher a cada uno) o 0 puntos.
- **Penalización / Pérdida de puntos:** Define la lógica para restar/perder puntos si no se entrega a tiempo o si se fallan ciertos criterios (revisa cómo gestionamos actualmente el historial o balance de puntos en el proyecto para mantener la coherencia).

**Antes de escribir código:** Analiza la estructura actual de nuestro proyecto (modelos de Usuario/Roles, sistema de puntos actual y carpeta `/updates`) y confírmame el plan de archivos que vas a crear o modificar.