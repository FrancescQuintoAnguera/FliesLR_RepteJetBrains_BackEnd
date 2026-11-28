# FliesLR_RepteJetBrains_BackEnd

Backend de FliesLR construït amb FastAPI, SQLAlchemy i SQLite.

## Requisits

- Python 3.11 o superior.
- `pip`.

## Preparar l'entorn

Executa aquestes comandes des de l'arrel del projecte:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edita `.env` i configura `JWT_SECRET_KEY` amb un valor aleatori i privat abans d'utilitzar el servei. No comparteixis ni pugis el fitxer `.env`.

## Arrencar el servei

```bash
source .venv/bin/activate
uvicorn app.main:app --reload
```

Per defecte, el servei escolta a `http://127.0.0.1:8000`.

- Documentació interactiva: <http://127.0.0.1:8000/docs>
- Esquema OpenAPI: <http://127.0.0.1:8000/openapi.json>
- Comprovació de salut: <http://127.0.0.1:8000/>

Per parar el servei, prem `Ctrl+C` al terminal on està funcionant.

## Provar l'API

Les peticions amb cos han d'enviar JSON amb la capçalera `Content-Type: application/json`. A Postman, selecciona **Body → raw → JSON**.

### Registrar un usuari

`POST /api/auth/register`

```json
{
  "email": "teacher@example.com",
  "full_name": "Test Teacher",
  "password": "teacher123",
  "role": "teacher"
}
```

Els rols admesos són `student` i `teacher`. El correu ha de ser únic i la contrasenya ha de tenir com a mínim 8 caràcters.

### Iniciar sessió

`POST /api/auth/login`

```json
{
  "email": "teacher@example.com",
  "password": "teacher123"
}
```

La resposta inclou `access_token`. Per a les peticions autenticades, envia'l a la capçalera:

```text
Authorization: Bearer <access_token>
```

### Usuaris

- `GET /api/users`: retorna per a cada usuari només `full_name`, `email` i `score`.
- `GET /api/users/me`: retorna el perfil de l'usuari autenticat.
- `PATCH /api/users/me`: actualitza el perfil. Exemple de cos:

```json
{
  "full_name": "Updated Name"
}
```

Les puntuacions noves comencen a `0`.

## Reiniciar la base de dades local

La configuració inicial desa SQLite a `app.db`, a l'arrel del projecte. Per esborrar-la i crear-la de nou:

```bash
rm -f app.db
uvicorn app.main:app --reload
```

La base de dades i les taules es creen quan arrenca l'aplicació. **Aquesta operació elimina permanentment els usuaris, les contrasenyes emmagatzemades i les puntuacions de la base local.** Atura primer el servidor si està en funcionament. Si `DATABASE_URL` apunta a una altra ubicació, elimina el fitxer indicat per aquesta configuració, no `app.db`.

## Configuració

Les variables es llegeixen des de `.env`:

| Variable | Exemple a `.env.example` | Descripció |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./app.db` | URL de connexió a la base de dades |
| `JWT_SECRET_KEY` | `replace-with-a-long-random-secret` | Clau per signar els tokens; substitueix-la abans d'ús real |
| `JWT_ALGORITHM` | `HS256` | Algorisme de signatura JWT |
| `ACCESS_TOKEN_MINUTES` | `60` | Durada dels tokens d'accés |
