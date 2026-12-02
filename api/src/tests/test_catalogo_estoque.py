"""Testes de estoque e permissoes usando DB relacional SQLite em memoria.

A concorrencia real com SELECT FOR UPDATE exige PostgreSQL; validar
separadamente no Docker antes de homologar.
"""
from datetime import date

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.model.premio_model import PremioModel
from app.schema.auth_schema import UsuarioLogado
from app.schema.produto_schema import ProdutoCreate, ProdutoEstoqueEntrada
from app.schema.premio_schema import PremioCreate, PremioUpdate
from app.service.produto_service import ProdutoService
from app.service.premio_service import PremioService


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def enable_fks(conn, record):
        conn.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(PerfilModel(id="002", descricao="Vendedor", usr_inclusao="System", usr_modificacao="System"))
        for id in ("010", "011"):
            session.add(UsuarioModel(
                id=id, nome="Vendedor Teste", dt_nascimento=date(2000, 1, 1),
                email=f"vendor{id}@example.org", telefone="11999999999",
                senha="fake-hash", alterar_senha="F", id_perfil="002",
                usr_inclusao="System", usr_modificacao="System"
            ))
        session.commit()
        yield session
    engine.dispose()


def actor(id, perfil="002"):
    return UsuarioLogado(id=id, email=f"{id}@example.org", id_perfil=perfil)


def create_product(db, seller="010", balance=5):
    return ProdutoService.create(db, actor(seller), ProdutoCreate(
        nome="Fone Bluetooth", estoque_inicial=balance,
    ))


def prize_payload(product_id, quantity=1):
    return PremioCreate(
        id_produto=product_id,
        titulo="Fone Bluetooth novo",
        quantidade=quantity,
    )


def test_prize_consumes_configured_product_balance(db):
    produto = create_product(db, balance=5)
    premio = PremioService.create(db, actor("010"), prize_payload(produto.id, 3))
    db.refresh(produto)
    assert premio.id_produto == produto.id
    assert premio.quantidade == 3
    assert premio.status == "DISPONIVEL"
    assert produto.estoque_total == 5
    assert produto.estoque_disponivel == 2


def test_multiple_prizes_share_product_balance(db):
    produto = create_product(db, balance=3)
    first = PremioService.create(db, actor("010"), prize_payload(produto.id, 2))
    second = PremioService.create(db, actor("010"), prize_payload(produto.id, 1))
    db.refresh(produto)
    assert first.id != second.id
    assert produto.estoque_disponivel == 0


def test_insufficient_balance_rollback(db):
    produto = create_product(db, balance=1)
    with pytest.raises(HTTPException) as error:
        PremioService.create(db, actor("010"), prize_payload(produto.id, 2))
    assert error.value.status_code == 409
    db.refresh(produto)
    assert produto.estoque_disponivel == 1
    assert db.query(PremioModel).count() == 0


def test_delete_available_prize_restores_exact_quantity(db):
    produto = create_product(db, balance=4)
    premio = PremioService.create(db, actor("010"), prize_payload(produto.id, 3))
    PremioService.delete(db, actor("010"), premio.id)
    db.refresh(produto)
    db.refresh(premio)
    assert produto.estoque_disponivel == 4
    assert premio.fl_delete == "T"
    with pytest.raises(HTTPException) as error:
        PremioService.delete(db, actor("010"), premio.id)
    assert error.value.status_code == 404
    db.refresh(produto)
    assert produto.estoque_disponivel == 4


def test_linked_prize_cannot_be_deleted_or_changed(db):
    produto = create_product(db, balance=1)
    premio = PremioService.create(db, actor("010"), prize_payload(produto.id))
    premio.status = "VINCULADO"
    db.commit()
    with pytest.raises(HTTPException) as error:
        PremioService.delete(db, actor("010"), premio.id)
    assert error.value.status_code == 409
    with pytest.raises(HTTPException) as error:
        PremioService.update(db, actor("010"), premio.id, PremioUpdate(titulo="Outro"))
    assert error.value.status_code == 409
    db.refresh(produto)
    assert produto.estoque_disponivel == 0


def test_other_seller_cannot_consume_or_change_stock(db):
    produto = create_product(db, balance=2)
    with pytest.raises(HTTPException) as error:
        PremioService.create(db, actor("011"), prize_payload(produto.id))
    assert error.value.status_code == 404
    with pytest.raises(HTTPException) as error:
        ProdutoService.add_stock(db, actor("011"), produto.id, 3)
    assert error.value.status_code == 404
    db.refresh(produto)
    assert produto.estoque_disponivel == 2


def test_buyer_cannot_manage_inventory(db):
    with pytest.raises(HTTPException) as error:
        ProdutoService.create(db, actor("999", "003"), ProdutoCreate(nome="Produto"))
    assert error.value.status_code == 403


def test_product_cannot_be_deleted_with_active_prize(db):
    produto = create_product(db, balance=2)
    PremioService.create(db, actor("010"), prize_payload(produto.id))
    with pytest.raises(HTTPException) as error:
        ProdutoService.delete(db, actor("010"), produto.id)
    assert error.value.status_code == 409


def test_inventory_only_changed_by_dedicated_endpoint(db):
    payload = {"nome": "Produto", "estoque_inicial": 4}
    assert ProdutoCreate(**payload).estoque_inicial == 4
    with pytest.raises(ValidationError):
        ProdutoEstoqueEntrada(quantidade=0)
    with pytest.raises(ValidationError):
        PremioUpdate(quantidade=10)
