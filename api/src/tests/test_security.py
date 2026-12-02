from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException

from app.core import security


def test_hash_e_verify_password():
    senha = "SenhaDeTesteSegura!123"
    senha_hash = security.hash_password(senha)
    assert senha_hash != senha
    assert security.verify_password(senha, senha_hash)
    assert not security.verify_password("errada", senha_hash)
    assert not security.verify_password(senha, senha)


def test_access_token_valido(monkeypatch):
    monkeypatch.setattr(security, "JWT_SECRET_KEY", "x" * 40)
    token = security.create_access_token("001")
    assert security.decode_access_token(token) == "001"


@pytest.mark.parametrize("payload", [
    {"sub": "001", "type": "access"},  # sem expiracao
    {"sub": "001", "type": "refresh"},  # tipo incorreto
    {"sub": 1, "type": "access"},      # sub nao e string
])
def test_access_token_rejeita_payload_invalido(monkeypatch, payload):
    monkeypatch.setattr(security, "JWT_SECRET_KEY", "x" * 40)
    payload = {
        **payload,
        "exp": payload.get("exp", datetime.now(timezone.utc) + timedelta(minutes=5)),
    }
    if payload.get("type") == "access" and isinstance(payload.get("sub"), str):
        # Forca ausencia real de exp para este caso.
        payload.pop("exp")
    token = jwt.encode(payload, security.JWT_SECRET_KEY, algorithm=security.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as error:
        security.decode_access_token(token)
    assert error.value.status_code == 401


def test_access_token_expirado(monkeypatch):
    monkeypatch.setattr(security, "JWT_SECRET_KEY", "x" * 40)
    token = jwt.encode({
        "sub": "001",
        "type": "access",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
    }, security.JWT_SECRET_KEY, algorithm=security.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as error:
        security.decode_access_token(token)
    assert error.value.status_code == 401


def test_access_token_assinatura_invalida(monkeypatch):
    monkeypatch.setattr(security, "JWT_SECRET_KEY", "x" * 40)
    token = jwt.encode({
        "sub": "001",
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }, "outra-chave-com-mais-de-trinta-e-dois-caracteres", algorithm=security.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as error:
        security.decode_access_token(token)
    assert error.value.status_code == 401


def test_secret_curto_bloqueia_criacao(monkeypatch):
    monkeypatch.setattr(security, "JWT_SECRET_KEY", "curta")
    with pytest.raises(RuntimeError):
        security.create_access_token("001")
