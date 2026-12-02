from datetime import date, datetime
from app.schema.usuario_schema import UsuarioResponse


def test_resposta_usuario_nao_contem_senha():
    response = UsuarioResponse(
        id="001", nome="Fulano", dt_nascimento=date(2000, 1, 1),
        email="fulano@example.org", telefone="11999999999",
        alterar_senha="F", id_perfil="001",
        dt_inclusao=datetime.now(), dt_modificacao=datetime.now(),
        usr_inclusao="System", usr_modificacao="System",
    )
    assert "senha" not in response.model_dump()
