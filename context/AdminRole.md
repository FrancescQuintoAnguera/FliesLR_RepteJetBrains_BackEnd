# ROL Y OBJETIVO
Actúa como un Arquitecto de Software Senior especialista en desarrollo Full-Stack y seguridad web (RBAC - Role-Based Access Control). Tu objetivo es implementar un nuevo rol de **Administrador (`ADMIN`)** en mi aplicación web existente, otorgándole acceso total de lectura (y gestión si corresponde) sobre todas las entidades principales del sistema: **Usuarios (`Users`)**, **Clases (`Classes`)** y **Tareas (`Tasks`)**.

# REQUISITOS FUNCIONALES DEL ROL `ADMIN`
1. **Visibilidad Global:** A diferencia de los roles estándar que solo ven sus propios registros o los de sus grupos asignados, el usuario con rol `ADMIN` debe poder consultar, listar y filtrar **el 100% de los registros** de:
   - Todos los usuarios registrados en el sistema (con su rol y estado).
   - Todas las clases creadas (independientemente del profesor o creador).
   - Todas las tareas del sistema (independientemente de a qué clase o usuario pertenezcan).
2. **Protección de Rutas y Endpoints:** 
   - Crea o actualiza los *Middlewares* / *Guards* / *Policies* necesarios para validar que el usuario autenticado posee el rol `ADMIN`.
   - Evita vulnerabilidades IDOR (Insecure Direct Object References): asegura que las consultas a la base de datos apliquen un *bypass* de filtros de propiedad únicamente cuando se verifique en el servidor que `user.role === 'ADMIN'`.
3. **Interfaz de Usuario (Frontend):**
   - Habilita una sección o panel de administración en la navegación visible solo para este rol.
   - Protege las rutas en el cliente para redirigir a usuarios no autorizados (ej. error 403 o redirección al dashboard principal).

# INSTRUCCIONES DE EJECUCIÓN
Analiza la arquitectura y el código actual de mi repositorio para adaptar la solución a mi stack tecnológico. Estructura tu respuesta en los siguientes pasos claros y proporciona el código listo para integrar:

1. **Modelo de Datos / Migración:** Cómo añadir o actualizar el campo `role` en la base de datos y cómo crear un usuario `ADMIN` inicial (mediante *Seeder* o script).
2. **Middleware / Autorización (Backend):** Código del middleware o política de acceso para proteger las rutas exclusivas de administrador.
3. **Lógica de Controladores / Servicios:** Ejemplo de cómo adaptar las consultas (`getAllUsers`, `getAllClasses`, `getAllTasks`) para que devuelvan todos los datos sin restricciones cuando el solicitante sea `ADMIN`.
4. **Protección y Vistas (Frontend):** Cómo gestionar el estado del rol en el cliente, proteger las rutas y mostrar las vistas globales de Clases, Tareas y Usuarios.
5. **Checklist de Seguridad:** 3 puntos críticos que debo verificar para asegurar que un usuario normal no pueda escalar privilegios ni acceder a estos endpoints.

# RESTRICCIONES
- No asumas que el frontend es seguro: toda validación de rol debe aplicarse estrictamente en el backend.
- Mantén la retrocompatibilidad con los roles que ya existen en la aplicación.
- Escribe código limpio, modular y siguiendo las buenas prácticas del proyecto.