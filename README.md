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
- `GET /api/users/me/score-history`: mostra els moviments del balanç de punts.
- `PATCH /api/users/me`: actualitza el perfil. Exemple de cos:

```json
{
  "full_name": "Updated Name"
}
```

Les puntuacions noves comencen a `0`.

## Tasques i exercicis

Només els usuaris amb rol `teacher` poden crear o editar tasques. El total de punts ha de ser la suma dels exercicis i cada tasca necessita una data límit amb zona horària. Els exercicis són programes visuals estructurats com a nodes i connexions. El docent defineix una representació inicial i una representació de referència privada per a l'avaluador d'IA. Els estudiants veuen l'enunciat i l'estat inicial, però mai la referència.

### Crear una tasca (docent)

`POST /api/tasks`

```json
{
  "title": "Variables i operacions",
  "description": "Practica els conceptes bàsics",
  "total_points": 10,
  "due_at": "2099-01-30T18:00:00Z",
  "exercises": [
    {
      "title": "Exercici 1",
      "learning_objective": "Practicar el flux d'un bucle",
      "prompt": "Modifica el bloc del bucle perquè repeteixi l'acció cinc vegades.",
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
      "title": "Exercici 2",
      "learning_objective": "Practicar l'ordre dels blocs",
      "prompt": "Connecta els blocs perquè la sortida s'executi després del càlcul.",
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

La data de l'exemple és només orientativa: `due_at` ha de ser posterior a l'hora actual. La resposta inclou els identificadors dels exercicis; desa'ls per preparar els lliuraments. El docent pot modificar una tasca amb `PUT /api/tasks/{task_id}` només abans que hi hagi cap lliurament.

### Consultar les tasques

- `GET /api/tasks`: llista les tasques disponibles.
- `GET /api/tasks/{task_id}`: consulta una tasca.

Les representacions de referència s'inclouen només en les respostes destinades als docents, mai en les vistes dels estudiants.

### Lliurar una tasca (estudiant)

`POST /api/tasks/{task_id}/submissions`

```json
{
  "answers": [
    {
      "exercise_id": "<id de l'exercici 1>",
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
      "exercise_id": "<id de l'exercici 2>",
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

Cada lliurament ha d'incloure una representació per exercici. Les connexions han de fer referència a nodes existents dins de la mateixa representació. Els intents es guarden com `pending` fins que l'agent d'IA s'integri; mentre són pendents no es declaren correctes/incorrectes ni s'afegeixen o resten punts. Es permeten quatre intents totals per estudiant i tasca. Els lliuraments després del termini es rebutgen (`409 Conflict`) i no resten punts. Quan s'integri l'avaluador, haurà de donar bastida i feedback sense revelar la representació de referència.

- `GET /api/tasks/{task_id}/submissions/me`: consulta els intents propis de l'estudiant.
- `GET /api/tasks/{task_id}/submissions`: consulta els lliuraments d'una tasca (docents).
- `GET /api/users/me/score-history`: consulta els canvis del balanç global.

Consulta [`documentation/tasks-module.md`](documentation/tasks-module.md) per als contractes complets dels endpoints, les regles de puntuació i els codis de resposta.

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
