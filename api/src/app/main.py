from fastapi import FastAPI

from app.controller.auth_controller import router as auth_router
from app.controller.perfil_controller import router as perfil_router
from app.controller.usuario_controller import router as usuario_router

app = FastAPI(title="sysRifas API", version="0.1.0")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(perfil_router, prefix="/api/v1")
app.include_router(usuario_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return {"message": "API SysRifas online"}
