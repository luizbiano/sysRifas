from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.constants import SeedConstants
from app.core.dependencies import require_active_session, require_admin
from app.schema.auth_schema import UsuarioLogado
from app.schema.usuario_schema import CompradorRegister, UsuarioMeUpdate
from app.service.usuario_service import UsuarioService


def buyer_data():
    return CompradorRegister(
        nome="Comprador Teste", dt_nascimento=date(2000, 1, 1),
        email="buyer@example.org", telefone="11999999999",
        senha="SenhaForteDeTeste#2026",
    )


def test_register_schema_rejects_privilege_escalation():
    payload = buyer_data().model_dump()
    payload["id_perfil"] = SeedConstants.ADMIN.PERFIL_ID
    with pytest.raises(ValidationError):
        CompradorRegister(**payload)


def test_register_schema_rejects_audit_override():
    payload = buyer_data().model_dump()
    payload["usr_inclusao"] = "001"
    with pytest.raises(ValidationError):
        CompradorRegister(**payload)


def test_register_always_assigns_comprador(monkeypatch):
    calls = {}

    def create(db, dados, profile_id, created_by, must_change_password="F"):
        calls.update(role=profile_id, actor=created_by, flag=must_change_password)
        return object()

    monkeypatch.setattr(UsuarioService, "_create", staticmethod(create))
    UsuarioService.register_comprador(Mock(), buyer_data())
    assert calls == {"role": "003", "actor": "System", "flag": "F"}


def test_self_update_rejects_role_and_password():
    for field, value in [("id_perfil", "001"), ("senha", "Alteracao#2026"), ("email", "x@example.org")]:
        with pytest.raises(ValidationError):
            UsuarioMeUpdate(**{field: value})


def test_self_update_updates_only_owner(monkeypatch):
    actor = UsuarioLogado(id="010", email="buyer@example.org", id_perfil="003")
    user = SimpleNamespace(id="010", nome="Antigo", telefone="11999999999",
                           dt_nascimento=date(2000, 1, 1), usr_modificacao=None,
                           dt_modificacao=None)
    db = Mock()
    db.refresh = Mock()

    def get_by_id(db_arg, id):
        assert id == "010"
        return user

    monkeypatch.setattr(UsuarioService, "get_by_id", staticmethod(get_by_id))
    updated = UsuarioService.update_me(db, actor, UsuarioMeUpdate(nome="Novo"))
    assert updated.nome == "Novo"
    assert updated.usr_modificacao == "010"
    db.commit.assert_called_once()


def test_require_active_session_blocks_temporary_password():
    actor = UsuarioLogado(id="001", email="a@example.org", id_perfil="001", must_change_password=True)
    with pytest.raises(HTTPException) as error:
        require_active_session(actor)
    assert error.value.status_code == 403


def test_admin_can_manage_seller_but_buyer_cannot():
    admin = UsuarioLogado(id="001", email="admin@example.org", id_perfil="001")
    buyer = UsuarioLogado(id="003", email="buyer@example.org", id_perfil="003")
    assert require_admin(admin) == admin
    with pytest.raises(HTTPException) as error:
        require_admin(buyer)
    assert error.value.status_code == 403


def test_role_validation_rejects_custom_or_inactive():
    db = Mock()
    for role in ("999", ""):
        with pytest.raises(HTTPException) as error:
            UsuarioService._validate_role(db, role)
        assert error.value.status_code == 400

    db.get.return_value = SimpleNamespace(fl_delete="T")
    with pytest.raises(HTTPException):
        UsuarioService._validate_role(db, "003")


def test_admin_update_cannot_reset_password(monkeypatch):
    db = Mock()
    actor = UsuarioLogado(id="001", email="admin@example.org", id_perfil="001")
    from app.schema.usuario_schema import UsuarioUpdateSchema
    with pytest.raises(HTTPException) as error:
        UsuarioService.update(db, "005", UsuarioUpdateSchema(senha="NovaSenhaDeTeste#2026"), actor)
    assert error.value.status_code == 403
