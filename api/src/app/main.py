from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.controller.auth_controller import router as auth_router
from app.controller.perfil_controller import router as perfil_router
from app.controller.usuario_controller import router as usuario_router
from app.seed.initial_data import bootstrap_admin_on_startup


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Realizado apos o Alembic. Se SMTP falhar, startup falha e nenhum
    # administrador incompleto e persistido; reiniciar apos corrigir config.
    bootstrap_admin_on_startup()
    yield


app = FastAPI(title="sysRifas API", version="0.1.0", lifespan=lifespan)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(perfil_router, prefix="/api/v1")
app.include_router(usuario_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return {"message": "API SysRifas online"}
