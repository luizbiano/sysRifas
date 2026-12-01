from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.data.usuario_data import UsuarioData
from app.model.usuario_model import UsuarioModel


class UsuarioService:
    @staticmethod
    def get_all(db):
        return UsuarioData.get_all(db)

    @staticmethod
    def get_by_id(db, id):
        usuario = UsuarioData.get_by_id(db, id)
        if not usuario:
            raise HTTPException(404, "Usuario nao encontrado")
        return usuario

    @staticmethod
    def create(db, actor, dados):
        if UsuarioData.get_by_email(db, dados.email):
            raise HTTPException(409, "E-mail ja cadastrado")
        novo = UsuarioModel(
            id=UsuarioData.get_next_id(db),
            nome=dados.nome, dt_nascimento=dados.dt_nascimento,
            email=dados.email, telefone=dados.telefone,
            senha=hash_password(dados.senha), alterar_senha=dados.alterar_senha,
            id_perfil=dados.id_perfil, usr_inclusao=actor.id, usr_modificacao=actor.id,
        )
        try:
            return UsuarioData.create(db, novo)
        except IntegrityError:
            raise HTTPException(409, "E-mail ou identificador ja cadastrado")

    @staticmethod
    def update(db, id, dados, actor):
        if id == "001":
            raise HTTPException(403, "Usuario padrao protegido")
        patch = dados.model_dump(exclude_unset=True)
        if "senha" in patch and patch["senha"]:
            patch["senha"] = hash_password(patch["senha"])
        usuario = UsuarioData.get_by_id(db, id)
        if not usuario:
            raise HTTPException(404, "Usuario nao encontrado")
        changed = UsuarioData.update_fields(usuario, patch)
        if not changed:
            raise HTTPException(400, "Nenhuma alteracao realizada")
        usuario.dt_modificacao = datetime.now(timezone.utc).replace(tzinfo=None)
        usuario.usr_modificacao = actor.id
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "E-mail ja cadastrado")
        db.refresh(usuario)
        return usuario

    @staticmethod
    def delete(db, id, actor):
        if id == "001" or id == actor.id:
            raise HTTPException(403, "Usuario protegido")
        usuario = UsuarioData.get_by_id(db, id)
        if not usuario:
            raise HTTPException(404, "Usuario nao encontrado")
        UsuarioData.soft_delete(db, usuario, actor.id)
