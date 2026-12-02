from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.core.constants import DeleteConstants, SeedConstants
from app.core.security import hash_password
from app.data.usuario_data import UsuarioData
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel

ALLOWED_ROLES = {
    SeedConstants.ADMIN.PERFIL_ID,
    SeedConstants.VENDEDOR.PERFIL_ID,
    SeedConstants.COMPRADOR.PERFIL_ID,
}


class UsuarioService:
    @staticmethod
    def get_all(db):
        return UsuarioData.get_all(db)

    @staticmethod
    def get_page(db, offset, limit):
        return UsuarioData.get_page(db, offset, limit)

    @staticmethod
    def get_by_id(db, id):
        usuario = UsuarioData.get_by_id(db, id)
        if not usuario:
            raise HTTPException(404, "Usuario nao encontrado")
        return usuario

    @staticmethod
    def _validate_role(db, id_perfil):
        if id_perfil not in ALLOWED_ROLES:
            raise HTTPException(400, "Perfil de acesso invalido")
        perfil = db.get(PerfilModel, id_perfil)
        if perfil is None or perfil.fl_delete != DeleteConstants.ATIVO:
            raise HTTPException(400, "Perfil de acesso nao cadastrado ou inativo")

    @staticmethod
    def _create(db, dados, profile_id, created_by, must_change_password="F"):
        UsuarioService._validate_role(db, profile_id)
        # A unicidade final e garantida tambem pela constraint do PostgreSQL.
        email = str(dados.email).strip().lower()
        if UsuarioData.get_by_email(db, email):
            raise HTTPException(409, "E-mail ja cadastrado")
        try:
            novo = UsuarioModel(
                id=UsuarioData.get_next_id(db),
                nome=dados.nome, dt_nascimento=dados.dt_nascimento,
                email=email, telefone=dados.telefone,
                senha=hash_password(dados.senha), alterar_senha=must_change_password,
                id_perfil=profile_id,
                usr_inclusao=created_by, usr_modificacao=created_by,
            )
            return UsuarioData.create(db, novo)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "E-mail ou identificador ja cadastrado")

    @staticmethod
    def register_comprador(db, dados):
        # Nunca aceitar id_perfil, alterar_senha nem campos de auditoria do visitante.
        return UsuarioService._create(
            db, dados, SeedConstants.COMPRADOR.PERFIL_ID, SeedConstants.SYSTEM.USER
        )

    @staticmethod
    def create(db, actor, dados):
        # Endpoint administrativo: permitir apenas perfis de acesso predefinidos.
        if dados.alterar_senha not in ("F", "T"):
            raise HTTPException(400, "Indicador de troca de senha invalido")
        return UsuarioService._create(
            db, dados, dados.id_perfil, actor.id, dados.alterar_senha
        )

    @staticmethod
    def update_me(db, actor, dados):
        usuario = UsuarioService.get_by_id(db, actor.id)
        patch = dados.model_dump(exclude_unset=True, exclude_none=True)
        if not patch or not UsuarioData.update_fields(usuario, patch):
            raise HTTPException(400, "Nenhuma alteracao realizada")
        usuario.dt_modificacao = datetime.now(timezone.utc).replace(tzinfo=None)
        usuario.usr_modificacao = actor.id
        try:
            db.commit()
            db.refresh(usuario)
        except Exception:
            db.rollback()
            raise
        return usuario

    @staticmethod
    def update(db, id, dados, actor):
        if id == SeedConstants.ADMIN.USUARIO_ID:
            raise HTTPException(403, "Usuario padrao protegido")
        patch = dados.model_dump(exclude_unset=True)
        if "senha" in patch or "alterar_senha" in patch:
            raise HTTPException(403, "Senha e troca obrigatoria devem ser tratadas pelo fluxo de autenticacao")
        if "id_perfil" in patch:
            UsuarioService._validate_role(db, patch["id_perfil"])
        usuario = UsuarioService.get_by_id(db, id)
        if not UsuarioData.update_fields(usuario, patch):
            raise HTTPException(400, "Nenhuma alteracao realizada")
        usuario.dt_modificacao = datetime.now(timezone.utc).replace(tzinfo=None)
        usuario.usr_modificacao = actor.id
        try:
            db.commit()
            db.refresh(usuario)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "E-mail ja cadastrado")
        return usuario

    @staticmethod
    def delete(db, id, actor):
        if id == SeedConstants.ADMIN.USUARIO_ID or id == actor.id:
            raise HTTPException(403, "Usuario protegido")
        usuario = UsuarioService.get_by_id(db, id)
        UsuarioData.soft_delete(db, usuario, actor.id)
