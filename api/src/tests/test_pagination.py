"""Server-side pagination for admin tables and seller catalog."""
from datetime import date

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.perfil_data import PerfilData
from app.data.usuario_data import UsuarioData
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.model.premio_model import PremioModel
from app.schema.auth_schema import UsuarioLogado
from app.service.produto_service import ProdutoService
from app.service.premio_service import PremioService


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def foreign_keys(conn, record):
        conn.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for pid, desc in (("001", "Admin"), ("002", "Vendedor")):
            session.add(PerfilModel(
                id=pid, descricao=desc,
                usr_inclusao="System", usr_modificacao="System",
            ))
        for uid, pid in (("001", "001"), ("010", "002"), ("011", "002")):
            session.add(UsuarioModel(
                id=uid, nome="Teste", dt_nascimento=date(2000, 1, 1),
                email=f"seller{uid}@example.org", telefone="11999999999",
                senha="hash", alterar_senha="F", id_perfil=pid,
                usr_inclusao="System", usr_modificacao="System",
            ))
        session.commit()
        yield session
    engine.dispose()


def actor(uid, pid):
    return UsuarioLogado(id=uid, email=f"{uid}@example.org", id_perfil=pid)


def test_admin_page_counts_profiles_users(db):
    rows, total = PerfilData.get_page(db, 0, 50)
    assert len(rows) == total == 2
    users, total = UsuarioData.get_page(db, 0, 50)
    assert len(users) == total == 3
    assert [x.id for x in users] == ["001", "010", "011"]


def test_product_pagination_limits_at_db_and_scopes_to_seller(db):
    for i in range(73):
        db.add(ProdutoModel(id=f"product-{i:04d}", id_vendedor="010", nome="Produto", estoque_total=1, estoque_disponivel=1,
                            usr_inclusao="010", usr_modificacao="010"))
    for i in range(3):
        db.add(ProdutoModel(id=f"other-{i:04d}", id_vendedor="011", nome="Produto", estoque_total=1, estoque_disponivel=1,
                            usr_inclusao="011", usr_modificacao="011"))
    db.commit()
    first, total = ProdutoService.get_page(db, actor("010", "002"), 0, 50)
    assert len(first) == 50 and total == 73
    second, second_total = ProdutoService.get_page(db, actor("010", "002"), 50, 50)
    assert len(second) == 23 and second_total == 73
    assert not set(x.id for x in first).intersection(x.id for x in second)
    admin, admin_total = ProdutoService.get_page(db, actor("001", "001"), 0, 50)
    assert len(admin) == 50 and admin_total == 76


def test_prize_pagination_scopes_to_owner(db):
    db.add(ProdutoModel(id="product", id_vendedor="010", nome="Produto", estoque_total=3, estoque_disponivel=0,
                        usr_inclusao="010", usr_modificacao="010"))
    db.add(ProdutoModel(id="other-product", id_vendedor="011", nome="Produto", estoque_total=1, estoque_disponivel=0,
                        usr_inclusao="011", usr_modificacao="011"))
    db.flush()
    for i in range(3):
        db.add(PremioModel(id=f"prize-{i}", id_produto="product", id_vendedor="010", titulo="Premio", quantidade=1,
                           usr_inclusao="010", usr_modificacao="010"))
    db.add(PremioModel(id="other-prize", id_produto="other-product", id_vendedor="011", titulo="Premio", quantidade=1,
                       usr_inclusao="011", usr_modificacao="011"))
    db.commit()
    page, total = PremioService.get_page(db, actor("010", "002"), 0, 2)
    assert len(page) == 2 and total == 3
    admin, total_admin = PremioService.get_page(db, actor("001", "001"), 0, 50)
    assert len(admin) == total_admin == 4
