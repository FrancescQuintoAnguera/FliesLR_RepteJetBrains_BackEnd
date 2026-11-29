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

En Windows (PowerShell), pots fer servir:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

No cal activar l'entorn virtual si executes Python amb la ruta `.venv\Scripts\python.exe`.

Edita `.env` i configura `JWT_SECRET_KEY` amb un valor aleatori i privat abans d'utilitzar el servei. No comparteixis ni pugis el fitxer `.env`.

## Arrencar el servei

```bash
source .venv/bin/activate
uvicorn app.main:app --reload
```

En Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Per defecte, el servei escolta a `http://127.0.0.1:8000`.

- Documentació interactiva: <http://127.0.0.1:8000/docs>
- Esquema OpenAPI: <http://127.0.0.1:8000/openapi.json>
- Comprovació de salut: <http://127.0.0.1:8000/>

Per parar el servei, prem `Ctrl+C` al terminal on està funcionant.

## Carregar totes les dades de demostració

Per omplir la base SQLite local amb dades de prova, configura aquestes contrasenyes a `.env` (fes servir valors locals i no pugis mai `.env` al repositori):

```dotenv
DEMO_ADMIN_PASSWORD=<choose-a-private-password>
DEMO_TEACHER_PASSWORD=<choose-a-private-password>
DEMO_STUDENT_PASSWORD=<choose-a-private-password>
DEMO_CLASS_PASSWORD=<choose-a-private-password>
```

Executa des de l'arrel del projecte:

```bash
./.venv/bin/python -m scripts.seed_demo
```

En Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_demo
```

El seeder és idempotent i només afegeix dades que falten. Crea comptes per a `demo.admin@example.com`, `demo.teacher@example.com`, `demo.student1@example.com` i `demo.student2@example.com`, una classe, tres tasques amb sis exercicis, dues matrícules, sis lliuraments amb les seves respostes, tres notes i sis registres de progrés. També permet iniciar sessió amb els comptes de demostració utilitzant les contrasenyes que has configurat. Només s'executa amb bases de dades SQLite i no elimina ni sobreescriu registres existents.

## Carregar tasques d'exemple

Per carregar únicament les tasques d'exemple, primer registra un usuari amb rol `teacher` i crea una classe. Després, des de l'arrel del projecte i amb l'entorn virtual activat, executa:

```bash
python -m scripts.seed_example_tasks \
  --teacher-email teacher@example.com \
  --class-id <class-id>
```

En Windows (PowerShell), executa-ho en una sola línia:

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_example_tasks --teacher-email teacher@example.com --class-id <class-id>
```

La classe ha d'existir i pertànyer al professor indicat.

El script afegeix tres tasques de programació per blocs amb sis exercicis en total: seqüències i operacions aritmètiques, bucles i condicions/comparacions. Cada exercici inclou grafs JSON inicials i de referència. Les dates de lliurament queden 30 dies en el futur. No crea usuaris ni lliuraments falsos; cal registrar estudiants per provar els enviaments i el professor els pot corregir manualment.

La càrrega és idempotent: si s'executa de nou, no duplica les tasques d'exemple. Cal que el correu indicat siga d'un usuari existent amb rol `teacher`.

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

### Crear l'usuari administrador inicial

El rol `admin` no es pot assignar mitjançant el registre públic. Crea el compte inicial des de la terminal:

```bash
python -m scripts.seed_admin \
  --email admin@example.com \
  --full-name "Initial Administrator" \
  --password "change-this-password"
```

En Windows (PowerShell), executa-ho en una sola línia:

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_admin --email admin@example.com --full-name "Initial Administrator" --password "change-this-password"
```

L'script és idempotent i només actualitza el compte quan ja existeix amb rol `admin`. Els administradors autenticats poden consultar tots els usuaris amb `GET /api/users/admin`, totes les classes amb `GET /api/classes` i totes les tasques amb `GET /api/tasks`.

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

- `GET /api/users`: retorna per a cada usuari només `full_name` i `email`.
- `GET /api/users/me`: retorna el perfil de l'usuari autenticat.
- `PATCH /api/users/me`: actualitza el perfil. Exemple de cos:

```json
{
  "full_name": "Updated Name"
}
```

## Classes

Els professors poden crear i gestionar classes. Cada classe té dos valors independents: una `id` UUID generada pel backend i un `name` de lectura humana. La `id` mai és el nom de la classe. Els estudiants s'hi inscriuen amb el nom i la contrasenya de la classe, mentre que la `id` s'utilitza en URL i en el camp `class_id` de les tasques. Les contrasenyes es guarden amb PBKDF2-SHA256 i no es retornen per l'API.

Exemple de creació (professor):

```json
POST /api/classes
{
  "name": "1r ESO A",
  "password": "classe123"
}
```

Exemple d'inscripció (estudiant):

```json
POST /api/classes/join
{
  "name": "1r ESO A",
  "password": "classe123"
}
```

Endpoints disponibles:

- `POST /api/classes`: crea una classe (professor).
- `GET /api/classes`: llista les classes gestionades o inscrites segons el rol.
- `GET /api/classes/{class_id}`: consulta una classe accessible.
- `PUT /api/classes/{class_id}`: modifica nom i/o contrasenya (professor propietari).
- `DELETE /api/classes/{class_id}`: elimina una classe (professor propietari).
- `POST /api/classes/join`: inscriu un estudiant amb nom i contrasenya.
- `DELETE /api/classes/{class_id}/membership`: permet abandonar una classe.

Les respostes de classe inclouen `student_count`, el nombre d'estudiants inscrits. El recompte és `0` si encara no hi ha cap estudiant.

Els docents poden organitzar les tasques per temes amb `POST/GET /api/classes/{class_id}/topics` i actualitzar-los amb `PATCH /api/classes/{class_id}/topics/{topic_id}`. Les tasques poden incloure `topic_id` i `position` per indicar el tema i l'ordre. Les tasques han d'indicar `class_id`. Els estudiants només poden consultar i lliurar tasques de les classes on estan inscrits.

## Tasques i exercicis

Només els usuaris amb rol `teacher` poden crear, editar i corregir tasques. El total de punts ha de ser la suma dels exercicis i cada tasca necessita una data límit amb zona horària. Els exercicis són programes visuals estructurats com a nodes i connexions. El docent defineix una representació inicial i una representació de referència privada. Els estudiants veuen l'enunciat i l'estat inicial, però mai la referència. La correcció i la puntuació les fa el professor; no hi ha cap avaluador d'IA.

Cada bloc té un `id` opac i únic generat per l'editor per identificar aquella instància, i un `type` que indica la definició del bloc (per exemple, `control_repeat` o `operator_add`). Les connexions apunten als `id` dels blocs, no al seu `type`. No cal un mòdul de blocs propi al backend mentre aquest només emmagatzemi els grafs i el professor els corregeixi manualment; es podrà afegir un catàleg quan calgui validar tipus i paràmetres específics de l'editor escollit.

### Crear una tasca (docent)

`POST /api/tasks`

```json
{
  "class_id": "<id de la classe>",
  "title": "Variables i operacions",
  "description": "Practica els conceptes bàsics",
  "due_at": "2099-01-30T18:00:00Z",
  "exercises": [
    {
      "title": "Exercici 1",
      "learning_objective": "Practicar el flux d'un bucle",
      "prompt": "Modifica el bloc del bucle perquè repeteixi l'acció cinc vegades.",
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
      "title": "Exercici 2",
      "learning_objective": "Practicar l'ordre dels blocs",
      "prompt": "Connecta els blocs perquè la sortida s'executi després del càlcul.",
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

La data de l'exemple és només orientativa: `due_at` ha de ser posterior a l'hora actual. La resposta inclou els identificadors dels exercicis; desa'ls per preparar els lliuraments. El docent pot modificar una tasca amb `PUT /api/tasks/{task_id}` només abans que hi hagi cap lliurament.

L'identificador de la tasca es genera automàticament; no l'incloguis al cos de `POST /api/tasks`. `class_id` és obligatori i ha de ser el d'una classe existent de la qual siguis docent. Un administrador pot utilitzar qualsevol classe existent.

### Consultar les tasques

- `GET /api/tasks`: llista les tasques disponibles.
- `GET /api/tasks/{task_id}`: consulta una tasca.
- `DELETE /api/tasks/{task_id}`: elimina una tasca (docent propietari); només es permet si no té lliuraments. Si ja n'hi ha, retorna `409 Conflict` per conservar l'historial.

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
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "type": "event_start", "fields": {}},
          {"id": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002", "type": "control_repeat", "fields": {"count": 5}}
        ],
        "connections": [
          {"id": "c41b03d9-84aa-4732-87f1-81c7a6e50001", "source": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1001", "target": "b7a16e72-3f21-4c48-9b01-9a7f2c4d1002"}
        ]
      }
    },
    {
      "exercise_id": "<id de l'exercici 2>",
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

Cada lliurament ha d'incloure una representació per exercici. Les connexions han de fer referència a nodes existents dins de la mateixa representació. Els lliuraments queden `pending` fins que un professor qualifica cada exercici com a correcte o incorrecte i pot afegir comentaris. Cada estudiant només pot fer un enviament per tasca; els enviaments posteriors es rebutgen (`409 Conflict`). Els lliuraments després del termini també es rebutgen (`409 Conflict`).

- `GET /api/tasks/{task_id}/submissions/me`: consulta els intents propis de l'estudiant.
- `GET /api/tasks/{task_id}/submissions`: consulta els lliuraments d'una tasca (docents).
- `GET /api/tasks/{task_id}/tracking`: consulta KPIs i lliuraments, amb filtres `search` i `status` (docent propietari o administrador).
- `GET /api/tasks/{task_id}/submissions/{submission_id}`: consulta el detall complet d'un lliurament (docent propietari o administrador).

Un estudiant pot registrar el temps actiu d'un exercici amb `POST /api/tasks/{task_id}/exercises/{exercise_id}/start`, `/pause` i `/complete`. Els temps es mesuren al servidor; `tracking` retorna mitjanes per exercici, progrés actual per alumne i distribució de l'aula.

### Corregir una tasca (docent)

`PATCH /api/tasks/{task_id}/submissions/{submission_id}/grade`

```json
{
  "answers": [
    {
      "exercise_id": "<id de l'exercici 1>",
      "is_correct": true,
      "feedback": "Ben resolt."
    },
    {
      "exercise_id": "<id de l'exercici 2>",
      "is_correct": false,
      "feedback": "Revisa l'ordre de les connexions."
    }
  ],
  "feedback": "Has progressat; revisa els comentaris dels exercicis."
}
```

Cal incloure exactament una qualificació (`is_correct`) per exercici. Es poden afegir comentaris per exercici i per a tot el lliurament. Una qualificació es pot actualitzar; cada nova correcció substitueix els resultats i comentaris anteriors.

Consulta [`documentation/tasks-module.md`](documentation/tasks-module.md) per als contractes complets dels endpoints, les regles de puntuació i els codis de resposta.

## Reiniciar la base de dades local

La configuració inicial desa SQLite a `app.db`, a l'arrel del projecte. Per esborrar-la i crear-la de nou:

```bash
rm -f app.db
uvicorn app.main:app --reload
```

En Windows (PowerShell), atura primer el servidor i executa:

```powershell
Remove-Item .\app.db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

La base de dades i les taules es creen quan arrenca l'aplicació. **Aquesta operació elimina permanentment els usuaris i les contrasenyes emmagatzemades de la base local.** Atura primer el servidor si està en funcionament. Si `DATABASE_URL` apunta a una altra ubicació, elimina el fitxer indicat per aquesta configuració, no `app.db`.

## Configuració

Les variables es llegeixen des de `.env`:

| Variable | Exemple a `.env.example` | Descripció |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./app.db` | URL de connexió a la base de dades |
| `JWT_SECRET_KEY` | `replace-with-a-long-random-secret` | Clau per signar els tokens; substitueix-la abans d'ús real |
| `JWT_ALGORITHM` | `HS256` | Algorisme de signatura JWT |
| `ACCESS_TOKEN_MINUTES` | `60` | Durada dels tokens d'accés |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173` | Llista d'orígens frontend permesos, separats per comes. Afegeix-hi l'origen exacte del frontend (esquema, host i port), sense barra final. |

El CORS permet mètodes i capçaleres necessaris per a l'API i admet credencials, però només des dels orígens enumerats. En desplegament, configura `CORS_ALLOWED_ORIGINS` amb els dominis reals del frontend; no utilitzes `*` amb credencials.
