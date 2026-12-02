import pytest
from fastapi import HTTPException
from app.core.dependencies import require_admin
from app.schema.auth_schema import UsuarioLogado


def test_somente_admin_pode_gerenciar_usuarios():
    admin = UsuarioLogado(id="001", email="admin@example.org", id_perfil="001")
    comprador = UsuarioLogado(id="002", email="comprador@example.org", id_perfil="003")
    assert require_admin(admin) == admin
    with pytest.raises(HTTPException) as error:
        require_admin(comprador)
    assert error.value.status_code == 403
