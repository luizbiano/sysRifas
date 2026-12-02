"""Pesquisa de Produtos para escolha do Premio pela lupa."""
from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.model.premio_model import PremioModel  # noqa: F401
from app.schema.auth_schema import UsuarioLogado
from app.service.produto_service import ProdutoService


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def fk(conn, record):
        conn.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for id, desc in [("001", "Admin"), ("002", "Vendedor"), ("003", "Comprador")]:
            session.add(PerfilModel(id=id, descricao=desc, usr_inclusao="System", usr_modificacao="System"))
        for id, role in [("001", "001"), ("010", "002"), ("011", "002"), ("012", "003")]:
            session.add(UsuarioModel(id=id, nome="Usuario", dt_nascimento=date(2000,1,1),
                                     email=f"{id}@example.org", telefone="11999999999",
                                     senha="fake", alterar_senha="F", id_perfil=role,
                                     usr_inclusao="System", usr_modificacao="System"))
        session.commit()
        yield session
    engine.dispose()


def actor(user, role):
    return UsuarioLogado(id=user, id_perfil=role, email=f"{user}@example.org")


def insert(db, id, owner, name, stock, deleted="F"):
    db.add(ProdutoModel(id=id, id_vendedor=owner, nome=name,
                        estoque_total=stock, estoque_disponivel=stock, fl_delete=deleted,
                        usr_inclusao=owner, usr_modificacao=owner))


def test_search_scopes_seller_and_excludes_zero_and_deleted(db):
    insert(db, "1", "010", "ProdTesteInterfaceMod", 7)
    insert(db, "2", "010", "Prod Sem Estoque", 0)
    insert(db, "3", "011", "Prod Outra Pessoa", 7)
    insert(db, "4", "010", "Prod Apagado", 7, "T")
    db.commit()
    rows, count = ProdutoService.lookup_available(db, actor("010", "002"), "prod", 0, 20)
    assert count == 1
    assert [p.nome for p in rows] == ["ProdTesteInterfaceMod"]
    rows, count = ProdutoService.lookup_available(db, actor("011", "002"), "", 0, 20)
    assert count == 1
    assert rows[0].nome == "Prod Outra Pessoa"


def test_admin_owner_filter_and_paginated_global_search(db):
    for idx in range(65):
        insert(db, f"{idx:03d}", "010", f"Produto {idx:03d}", 2)
    insert(db, "other", "011", "Produto Outro Vendedor", 3)
    db.commit()
    adm = actor("001", "001")
    first, total = ProdutoService.lookup_available(db, adm, "Produto", 0, 20, "010")
    second, total2 = ProdutoService.lookup_available(db, adm, "Produto", 20, 20, "010")
    last, total3 = ProdutoService.lookup_available(db, adm, "Produto", 60, 20, "010")
    assert (total, total2, total3) == (65,65,65)
    assert (len(first), len(second), len(last)) == (20,20,5)
    assert not set(r.id for r in first).intersection(r.id for r in second)
    all_rows, all_count = ProdutoService.lookup_available(db, adm, "", 0, 20)
    assert all_count == 66


def test_buyer_cannot_lookup_products(db):
    with pytest.raises(HTTPException) as exc:
        ProdutoService.lookup_available(db, actor("012", "003"), "", 0, 20)
    assert exc.value.status_code == 403


def test_seller_cannot_request_other_owner_results(db):
    insert(db, "1", "010", "Produto Certo", 4)
    insert(db, "2", "011", "Produto Proibido", 4)
    db.commit()
    rows, total = ProdutoService.lookup_available(db, actor("010", "002"), "", 0, 20, "011")
    assert total == 1
    assert rows[0].id == "1"
