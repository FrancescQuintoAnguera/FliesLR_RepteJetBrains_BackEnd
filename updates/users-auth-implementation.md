# Users i Auth — Implementació inicial

## Resum

S'ha incorporat el primer nucli modular del backend amb gestió d'usuaris i autenticació basada en JWT.

## Fitxers afegits

- `app/core/config.py`: configuració central de l'aplicació i les variables d'entorn.
- `app/core/database.py`: motor SQLAlchemy, sessions SQLite i creació inicial de taules.
- `app/core/security.py`: hashing de contrasenyes i generació i validació de tokens JWT.
- `app/models/domain.py`: entitat `User` i rol d'usuari (`student` o `teacher`).
- `app/models/schemas.py`: esquemes Pydantic per a registre, login, perfil i respostes.
- `app/repositories/user_repository.py`: accés a dades dels usuaris.
- `app/services/auth_service.py`: lògica de registre i login.
- `app/services/user_service.py`: lògica de consulta i actualització de perfils.
- `app/api/dependencies.py`: autenticació i resolució de l'usuari actual des del token.
- `app/api/routes/auth.py`: endpoints de registre i login.
- `app/api/routes/users.py`: endpoints del perfil de l'usuari autenticat.
- `app/main.py`: inicialització de l'aplicació i registre dels routers.
- `requirements.txt`: dependències Python necessàries.
- `.env.example`: plantilla de configuració segura.

## Endpoints implementats

- `POST /api/auth/register`
  - Crea un usuari.
  - Valida correu electrònic i dades del formulari.
  - Emmagatzema la contrasenya només mitjançant un hash.
  - Retorna l'usuari i un token JWT.

- `POST /api/auth/login`
  - Valida les credencials.
  - Retorna un token JWT si les credencials són correctes.

- `GET /api/users/me`
  - Requereix el header `Authorization: Bearer <token>`.
  - Retorna el perfil de l'usuari autenticat.

- `PATCH /api/users/me`
  - Permet actualitzar el nom complet de l'usuari autenticat.
- `GET /api/users`
  - Requereix autenticació.
  - Tots els rols reben, per a cada usuari, únicament el nom complet, el correu electrònic i la puntuació.
  - No retorna identificadors, rols, estat del compte, dates ni dades d'autenticació.

## Proves amb Postman

Inicia el servidor local:

```bash
.venv/bin/uvicorn app.main:app --reload
```

La URL base és `http://127.0.0.1:8000`. Totes les peticions amb cos han d'utilitzar `Content-Type: application/json`. Envia un objecte JSON seleccionant **Body → raw → JSON** a Postman.

### Registrar un alumne

**POST** `http://127.0.0.1:8000/api/auth/register`

```json
{
  "email": "student@example.com",
  "full_name": "Test Student",
  "password": "student123",
  "role": "student"
}
```

### Registrar un docent

**POST** `http://127.0.0.1:8000/api/auth/register`

```json
{
  "email": "teacher@example.com",
  "full_name": "Test Teacher",
  "password": "teacher123",
  "role": "teacher"
}
```

El correu electrònic ha de ser únic: si ja està registrat, el servidor respon amb `409 Conflict`. Canvia'l per un altre en les proves següents o reutilitza l'usuari existent per fer login.

### Iniciar sessió

**POST** `http://127.0.0.1:8000/api/auth/login`

```json
{
  "email": "teacher@example.com",
  "password": "teacher123"
}
```

Desa el valor `access_token` de la resposta per a les crides autenticades.

El login accepta un objecte JSON. A Postman, fes servir **Body → raw → JSON**.

### Consultar el perfil autenticat

**GET** `http://127.0.0.1:8000/api/users/me`

A la pestanya **Authorization**, tria **Bearer Token** i enganxa-hi el `access_token` obtingut en iniciar sessió.

### Actualitzar el perfil autenticat

**PATCH** `http://127.0.0.1:8000/api/users/me`

Fes servir la mateixa autorització Bearer i envia aquest cos:

```json
{
  "full_name": "Test Teacher Updated"
}
```

### Llistar usuaris

**GET** `http://127.0.0.1:8000/api/users`

Fes servir el token de qualsevol usuari. La resposta inclou únicament el nom complet, el correu electrònic i la puntuació de cada usuari:

```json
[
  {
    "email": "student@example.com",
    "full_name": "Test Student",
    "score": 0
  }
]
```

## Seguretat

- Les contrasenyes s'emmagatzemen amb PBKDF2-SHA256.
- Els tokens JWT contenen l'identificador i el rol de l'usuari.
- Els endpoints protegits validen el token i l'existència de l'usuari.
- Les puntuacions comencen en `0`; la migració inicial afegeix aquesta columna a les bases SQLite existents.
- El correu electrònic es normalitza en minúscules.
- L'identificador de la clau JWT és configurable mitjançant `JWT_SECRET_KEY`.

## Format correcte del cos de registre

El format recomanat és enviar un objecte JSON amb `Content-Type: application/json`:

```json
{
  "email": "test@test.com",
  "full_name": "Francesc",
  "password": "123456789",
  "role": "teacher"
}
```

Si Swagger rep aquest cos ja no cal afegir manualment els parèmetres ni escriure el valor com una cadena. El client també ha de respectar la capçalera `Content-Type: application/json`.

El registre accepta un objecte JSON. A Swagger, enganxa l'objecte directament al cos de la petició.

## Persistència

Es fa servir SQLite per agilitzar el desenvolupament i les proves locals. La base de dades predeterminada és `sqlite:///./app.db` i es crea inicialment a `app/main.py`.

## Verificació

- El projecte compila correctament.
- El servidor respon correctament a `GET /` i serveix el document OpenAPI.
- El fitxer de proves d'autenticació es va retirar a petició de l'usuari; les instruccions de setup i ús actualitzades es troben al `README.md`.

## Execució local

```bash
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload
```

Per consultar la documentació interactiva, obrir `http://127.0.0.1:8000/docs`.
