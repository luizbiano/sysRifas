"""Autocadastro publico do comprador com envio de senha temporaria."""
from datetime import date

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.security import verify_password
from app.data.usuario_data import UsuarioData
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.schema.usuario_schema import CompradorEmailRegister
from app.service import usuario_service
from app.service.usuario_service import UsuarioService


def dados():
    return CompradorEmailRegister(
        nome="Compradora Teste",
        dt_nascimento=date(2000, 2, 4),
        email="teste@example.org",
        telefone="11999999999",
    )


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    # PostgreSQL utiliza advisory lock para alocacao de IDs.
    monkeypatch.setattr(UsuarioData, "get_next_id", classmethod(lambda cls, session: "008"))
    with Session(engine) as session:
        session.add(PerfilModel(
            id="003", descricao="Comprador",
            usr_inclusao="System", usr_modificacao="System",
        ))
        session.commit()
        yield session
    engine.dispose()


def test_schema_rejects_user_password_or_role():
    for attribute, value in (
        ("senha", "SenhaQualquer#2026"),
        ("id_perfil", "001"),
        ("alterar_senha", "F"),
    ):
        payload = dados().model_dump()
        payload[attribute] = value
        with pytest.raises(ValidationError):
            CompradorEmailRegister.model_validate(payload)


def test_registration_sends_temporary_password_and_requires_change(db, monkeypatch):
    outgoing = []
    monkeypatch.setattr(usuario_service, "send_email", lambda email, subject, message: outgoing.append((email, subject, message)))
    response = UsuarioService.register_comprador_email(db, dados())

    assert "message" in response
    assert "senha" not in response
    user = db.query(UsuarioModel).one()
    assert user.id_perfil == "003"
    assert user.alterar_senha == "T"
    assert user.senha.startswith("$argon2")
    assert len(outgoing) == 1
    assert outgoing[0][0] == "teste@example.org"
    temporary = outgoing[0][2].split("Senha temporaria: ")[1].splitlines()[0]
    assert len(temporary) >= 12
    assert verify_password(temporary, user.senha)


def test_email_failure_rolls_back_registration(db, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("email-service-unavailable")
    monkeypatch.setattr(usuario_service, "send_email", fail)

    with pytest.raises(HTTPException) as exc:
        UsuarioService.register_comprador_email(db, dados())
    assert exc.value.status_code == 503
    assert db.query(UsuarioModel).count() == 0
    assert "email-service-unavailable" not in str(exc.value.detail)


def test_duplicate_email_does_not_send_another_password(db, monkeypatch):
    outgoing = []
    monkeypatch.setattr(usuario_service, "send_email", lambda *args: outgoing.append(args))
    UsuarioService.register_comprador_email(db, dados())
    with pytest.raises(HTTPException) as exc:
        UsuarioService.register_comprador_email(db, dados())
    assert exc.value.status_code == 409
    assert len(outgoing) == 1
    assert db.query(UsuarioModel).count() == 1
