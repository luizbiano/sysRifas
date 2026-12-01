import pytest
from fastapi import HTTPException
from app.core import security


def test_hash_e_verify_password():
    senha = "SenhaDeTesteSegura!123"
    senha_hash = security.hash_password(senha)
    assert senha_hash != senha
    assert security.verify_password(senha, senha_hash)
    assert not security.verify_password("errada", senha_hash)
    assert not security.verify_password(senha, senha)  # senha legada em texto puro


def test_token_valido_e_expirado(monkeypatch):
    monkeypatch.setattr(security, "JWT_SECRET_KEY", "x" * 40)
    token = security.create_access_token("001")
    assert security.decode_access_token(token) == "001"
    with pytest.raises(HTTPException) as error:
        security.decode_access_token("token-invalido")
    assert error.value.status_code == 401
