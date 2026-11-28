from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.classes import router as classes_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.users import router as users_router
from app.core.config import settings
from app.core.database import create_database

app = FastAPI(title="FliesLR Education Backend", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

create_database()

app.include_router(auth_router)
app.include_router(classes_router)
app.include_router(tasks_router)
app.include_router(users_router)


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    return {"status": "ok"}
