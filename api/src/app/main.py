from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import CORS_ORIGINS

from app.controller.auth_controller import router as auth_router
from app.controller.perfil_controller import router as perfil_router
from app.controller.usuario_controller import router as usuario_router
from app.controller.produto_controller import router as produto_router
from app.controller.premio_controller import router as premio_router
from app.controller.carga_controller import router as carga_router
from app.controller.rifa_controller import router as rifa_router
from app.controller.extracao_controller import router as extracao_router
from app.controller.resultado_controller import router as resultado_router
from app.controller.resultado_digitado_controller import router as resultado_digitado_router
from app.seed.initial_data import bootstrap_admin_on_startup


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Realizado apos Alembic. Se o envio MailerSend falhar, nenhum
    # administrador incompleto e persistido; reiniciar apos corrigir config.
    bootstrap_admin_on_startup()
    yield


app = FastAPI(title="sysRifas API", version="0.1.0", lifespan=lifespan)
if CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type", "Accept"])
app.include_router(auth_router, prefix="/api/v1")
app.include_router(perfil_router, prefix="/api/v1")
app.include_router(usuario_router, prefix="/api/v1")
app.include_router(produto_router, prefix="/api/v1")
app.include_router(premio_router, prefix="/api/v1")
app.include_router(carga_router, prefix="/api/v1")
app.include_router(rifa_router, prefix="/api/v1")
app.include_router(extracao_router, prefix="/api/v1")
app.include_router(resultado_router, prefix="/api/v1")
app.include_router(resultado_digitado_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return {"message": "API SysRifas online"}
