# Context del Projecte: Backend per al Repte JetBrains (No-Code / Low-Code) - HackEPS

## 1. Visió General i Objectiu del Projecte

Estem desenvolupant una aplicació web educativa per al repte **No-Code / Low-Code de JetBrains** a la HackEPS. L'objectiu és ensenyar conceptes de programació i ciències de la computació sense que l'alumnat hagi d'escriure codi des de zero (treballant amb blocs, esquemes visuals, diagrames de flux o fragments existents per corregir).

A diferència dels tutors d'IA convencionals (xatbots 1:1), aquest sistema pren **l'aula com a unitat** (*Teacher in the Loop*). El backend no només ha d'oferir suport pedagògic individualitzat als estudiants, sinó que ha d'agregar, diagnosticar i exposar en temps real els patrons d'error col·lectius al professorat perquè pugui adaptar la classe sobre la marxa.

## 2. Regles Estrictes i Restriccions (No Negociables)

Com a agent encarregat de programar el backend, has d'aplicar aquestes regles de disseny en cada fitxer, endpoint, prompt i estructura de dades:

1. **Idioma del Codi (100% en Anglès):**
   * **Tots els identificadors del codi han d'estar estrictament en anglès:** noms de variables, funcions, classes, mètodes, fitxers, rutes de l'API, esquemes de base de dades, comentaris tècnics i docstrings. No s'accepta cap identificador en català ni castellà dins del codi font.
   * *(Nota: L'única excepció és el text visible per a l'usuari final dins dels prompts o respostes del tutor si l'aplicació es configura en català/castellà).*

2. **Arquitectura Estríctament Modular (Separation of Concerns):**
   * El projecte s'ha d'estructurar en mòduls petits, desacoblats i amb responsabilitat única. Està prohibit concentrar la lògica en un sol fitxer (`main.py` o `app.py` només ha d'inicialitzar l'aplicació i registrar els routers).
   * S'ha de seguir l'estructura de directoris definida a la secció 3.

3. **Ensenyar, no resoldre (Prohibició de donar la solució):**
   * Els prompts del sistema i la lògica d'IA tenen prohibit entregar el codi resolt, l'esquema arreglat o la resposta directa.
   * La IA ha d'actuar mitjançant **bastida pedagògica (*scaffolding*)**: fer preguntes guia, assenyalar on falla la lògica d'un bloc o node, o explicar el concepte subjacent perquè l'alumne ho dedueixi.

4. **Teacher in the Loop (El docent manté el control):**
   * El backend no ha de prendre decisions automàtiques per al professor. Ha de proporcionar diagnòstics clars, alertes de bloqueig col·lectiu i suggeriments d'intervenció perquè sigui el docent qui decideixi què fer a l'aula.

5. **Raonament Multi-Torn i Estat (Més enllà d'un RAG simple):**
   * No implementis endpoints *stateless* d'una sola pregunta-resposta. Cal mantenir memòria de sessió per alumne (per detectar si s'encalla repetidament en el mateix concepte) i un estat global d'aula per detectar patrons d'error compartits entre diversos estudiants simultàniament.

6. **Ús de l'API d'OpenAI:**
   * La clau d'OpenAI configurada a les variables d'entorn (`OPENAI_API_KEY`) s'utilitza **exclusivament** per impulsar els agents pedagògics i de diagnòstic dins de l'aplicació en temps d'execució.

## 3. Arquitectura Tècnica i Estructura Modular

### Stack Recomanat
* **Llenguatge i Framework:** Python 3.11+ amb **FastAPI** (per la seva rapidesa, validació amb Pydantic i suport natiu per a WebSockets/SSE en temps real) o Node.js/TypeScript si l'ecosistema ho requereix. *(Prioritat: FastAPI + Uvicorn)*.
* **Orquestració d'IA:** SDK oficial d'OpenAI, LlamaIndex o framework d'agents amb memòria d'estat.
* **Persistència (Agilitat de Hackathon):** Base de dades lleugera com **SQLite** (amb SQLAlchemy/SQLModel) o repositori en memòria desacoblat mitjançant interfícies, garantint que l'estat de la sessió i de l'aula no es perdi entre peticions.
* **Comunicació en Temps Real:** **WebSockets** o **Server-Sent Events (SSE)** per actualitzar el panell del professor instantàniament.

### Estructura de Directoris Obligatòria (Modular)
```text
backend/
├── app/
│   ├── main.py                  # App entry point, middleware, and router registration only
│   ├── core/
│   │   ├── config.py            # Environment variables and settings (Pydantic BaseSettings)
│   │   └── database.py          # Database connection and session management
│   ├── models/
│   │   ├── domain.py            # SQLAlchemy / SQLModel database entities
│   │   └── schemas.py           # Pydantic request/response DTOs and LLM Structured Outputs
│   ├── repositories/
│   │   ├── classroom_repo.py    # Data access layer for Classroom state
│   │   └── student_repo.py      # Data access layer for StudentSession and ErrorEvents
│   ├── agents/
│   │   ├── tutor_agent.py       # Pedagogical scaffolding agent logic & system prompts
│   │   └── analyzer_agent.py    # Classroom pattern diagnosis agent logic & system prompts
│   ├── services/
│   │   ├── classroom_service.py # Business logic for classroom orchestration
│   │   ├── student_service.py   # Business logic for student evaluation & session memory
│   │   └── ws_manager.py        # WebSocket connection manager for real-time teacher alerts
│   └── api/
│       └── routes/
│           ├── classroom.py     # Endpoints for classroom management
│           ├── student.py       # Endpoints for student submissions and multi-turn chat
│           └── teacher.py       # Endpoints and WebSockets for the teacher dashboard
├── tests/                       # Unit and integration tests
├── .env.example                 # Template for environment variables
└── requirements.txt             # Project dependencies
```

### Models de Dades Principals (`models/domain.py` & `models/schemas.py`)
* **`Classroom`:** `id`, `topic` (concepte actual, ex. *Loops*, *Conditionals*, *Sorting*), `active_exercise`, `collective_insights` (resum generat per l'agent analitzador).
* **`StudentSession`:** `student_id`, `classroom_id`, `current_representation` (JSON amb l'estat actual dels seus blocs/nodes/diagrama), `attempt_history` (llista d'intents i errors previs), `chat_history` (historial multi-torn amb el tutor), `status` (`working`, `stuck`, `completed`).
* **`ErrorEvent`:** `id`, `student_id`, `timestamp`, `error_type` (ex. *infinite_loop*, *inverted_condition*, *uninitialized_variable*), `node_context`.

## 4. Agents Interns que ha d'Implementar el Backend

El backend ha de separar la responsabilitat de la IA en dos fluxos/agents diferenciats dins del mòdul `agents/`:

### A. Pedagogical Tutor Agent (`agents/tutor_agent.py`)
* **Input:** Estat actual dels blocs/esquema de l'alumne (en format JSON o pseudocodi estructurat), historial de la conversa de la sessió i enunciat de l'exercici.
* **Comportament:**
  * Analitza la diferència lògica entre l'esquema de l'alumne i l'objectiu de l'exercici.
  * Si l'alumne comet el mateix error 2 o més vegades (detectat via memòria de sessió), canvia l'estratègia d'explicació (ex. passa d'una pista conceptual a una analogia visual).
  * Respon sempre amb pistes curtes, clares i accionables. Mai escriu la solució.

### B. Classroom Analyzer Agent (`agents/analyzer_agent.py`)
* **Input:** Agregació en temps real dels `ErrorEvent` i dels estats de tots els `StudentSession` actius a l'aula.
* **Comportament:**
  * S'executa de manera asíncrona o cada $N$ esdeveniments d'error.
  * Identifica **patrons col·lectius** (ex: *"45% of the class is failing on the `while` loop exit condition"*).
  * Classifica els alumnes segons la seva necessitat (qui necessita suport urgent perquè fa estona que està encallat vs. qui avança ràpid i pot rebre un repte extra).
  * Genera recomanacions breus d'intervenció per al docent.

## 5. Endpoints Mínims Requerits (`api/routes/`)

* `POST /api/classroom` -> Crea una sessió d'aula amb un exercici base (esquema/blocs inicials amb errors o incomplets).
* `POST /api/student/join` -> Registra un alumne a l'aula i inicialitza la seva memòria de sessió.
* `POST /api/student/{student_id}/submit-state` -> Rep l'estructura actual de blocs/nodes de l'alumne, l'avalua lògicament, registra possibles errors i retorna feedback formatiu (sense resoldre).
* `POST /api/student/{student_id}/ask` -> Endpoint de conversa multi-torn amb l'Agent Tutor tenint en compte els seus blocs actuals i l'historial.
* `GET /api/teacher/{classroom_id}/dashboard` -> Retorna l'estat agregat de l'aula: llista d'alumnes, estat de bloqueig, mapa d'errors comuns i recomanacions de l'Agent Analitzador.
* `WS /ws/teacher/{classroom_id}` -> Canal en temps real per emetre alertes quan es detecta un patró d'error crític a l'aula.

## 6. Criteris de Qualitat i Prioritats per a l'Agent Desenvolupador

1. **End-to-End Funcional:** Prioritza tenir un flux complet i estable abans d'afegir funcionalitats secundàries. El jurat valorarà que la prova de concepte funcioni de principi a fi sense errors.
2. **Estructuració del JSON de Blocs:** Dissenya un format JSON net i fàcil de parsejar perquè el frontend pugui enviar la representació visual (nodes, connexions, blocs lògics) i el backend la pugui passar al context del LLM de manera determinista.
3. **Respostes Ràpides i Estructurades:** Fes servir *Structured Outputs* de l'API d'OpenAI (esquemes Pydantic) per assegurar que tant les pistes al tutor com les mètriques del panell del professor arribin sempre en un format JSON predictible i sense al·lucinacions de format.
4. **Codi Net i Tipat:** Fes servir *type hints* estrictes a totes les funcions en anglès, respectant la separació entre capes (`routes` -> `services` -> `repositories` / `agents`) per facilitar el manteniment i les proves.