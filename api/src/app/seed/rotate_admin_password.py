"""Recuperacao administrativa local para ambiente de desenvolvimento.

Executar interativamente dentro do container:
    docker compose exec -it api python -m app.seed.rotate_admin_password

Nao expoe endpoint HTTP e nunca imprime/aceita senha em argumentos ou env.
Exige acesso ao container e conhecimento do e-mail cadastrado.
"""
import getpass
import sys

from app.core.config import SYS_USER_ADMIN
from app.core.constants import SeedConstants
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.data.base_data import utc_now
from app.model.perfil_model import PerfilModel  # noqa: F401 - registra tabela referenciada no metadata
from app.model.usuario_model import UsuarioModel


def rotate_admin_password(db, expected_email: str, new_password: str) -> None:
    """Atualiza somente a senha do administrador padrao e exige nova troca no login."""
    if len(new_password) < 12 or len(new_password) > 128:
        raise ValueError("Senha deve conter de 12 a 128 caracteres")

    try:
        admin = db.get(UsuarioModel, SeedConstants.ADMIN.USUARIO_ID)
        if admin is None or admin.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
            raise RuntimeError("Administrador padrao nao encontrado")
        if admin.fl_delete != "F" or admin.email.lower() != expected_email.lower():
            raise RuntimeError("Administrador inativo ou e-mail divergente")

        admin.senha = hash_password(new_password)
        admin.alterar_senha = "T"
        admin.dt_modificacao = utc_now()
        admin.usr_modificacao = "System"
        db.commit()
    except Exception:
        db.rollback()
        raise


def main() -> int:
    if not sys.stdin.isatty():
        print("Execute em terminal interativo com docker compose exec -it.", file=sys.stderr)
        return 2
    if not SYS_USER_ADMIN:
        print("Configure SYS_USER_ADMIN no .env antes da recuperacao.", file=sys.stderr)
        return 2

    print("Recuperacao LOCAL do administrador 001. Nenhuma senha sera exibida.")
    typed_email = input("Confirme o e-mail cadastrado do administrador: ").strip().lower()
    if typed_email != SYS_USER_ADMIN:
        print("E-mail nao corresponde ao SYS_USER_ADMIN configurado.", file=sys.stderr)
        return 2

    new_password = getpass.getpass("Nova senha provisoria (12-128 caracteres): ")
    confirmation = getpass.getpass("Confirme a nova senha provisoria: ")
    if new_password != confirmation:
        print("As senhas nao conferem.", file=sys.stderr)
        return 2
    if not 12 <= len(new_password) <= 128:
        print("Senha deve conter de 12 a 128 caracteres.", file=sys.stderr)
        return 2

    db = SessionLocal()
    try:
        rotate_admin_password(db, typed_email, new_password)
    except Exception as exc:
        # Exibe apenas a classe do erro; nunca a mensagem da excecao, SQL,
        # parametros, senha ou string de conexao. Diagnostico para ambiente dev.
        print(
            f"Falha ao redefinir a senha. Categoria: {type(exc).__name__}. "
            "Nenhuma credencial foi exibida; transacao revertida.",
            file=sys.stderr,
        )
        return 1
    finally:
        db.close()

    print("Senha provisoria redefinida. Entre no Swagger e altere a senha no primeiro acesso.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
