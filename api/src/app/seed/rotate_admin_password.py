"""Redefinicao explicita do admin legado: python -m app.seed.rotate_admin_password.

Exige BOOTSTRAP_ADMIN_PASSWORD no ambiente; nunca executada no startup.
"""
from app.core.config import BOOTSTRAP_ADMIN_PASSWORD
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.model.usuario_model import UsuarioModel


def rotate_admin_password():
    if len(BOOTSTRAP_ADMIN_PASSWORD) < 12:
        raise RuntimeError("Configure BOOTSTRAP_ADMIN_PASSWORD forte (minimo 12 caracteres)")
    db = SessionLocal()
    try:
        admin = db.get(UsuarioModel, "001")
        if admin is None or admin.id_perfil != "001":
            raise RuntimeError("Usuario administrador 001 inexistente/invalido")
        admin.senha = hash_password(BOOTSTRAP_ADMIN_PASSWORD)
        admin.alterar_senha = "T"
        admin.usr_modificacao = "System"
        db.commit()
        print("Senha do administrador redefinida com hash Argon2.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    rotate_admin_password()
