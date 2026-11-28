from fastapi import FastAPI

from app.api.routes.auth import router as auth_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.users import router as users_router
from app.core.database import create_database

app = FastAPI(title="FliesLR Education Backend", version="0.1.0")

create_database()

app.include_router(auth_router)
app.include_router(tasks_router)
app.include_router(users_router)


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    return {"status": "ok"}
