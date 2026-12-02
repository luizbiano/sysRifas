from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.core.constants import SeedConstants
from app.schema.auth_schema import UsuarioLogado
from app.schema.produto_schema import ProdutoCreate, ProdutoEstoqueEntrada, ProdutoUpdate
from app.schema.premio_schema import PremioCreate
from app.service.catalogo_access import require_owner, resolve_owner
from app.service.premio_service import PremioService
from app.service.produto_service import ProdutoService
from app.data.produto_data import ProdutoData


def actor(id="010", role="002"):
    return UsuarioLogado(id=id, email="seller@example.org", id_perfil=role)


def test_buyer_cannot_manage_catalog():
    with pytest.raises(HTTPException) as error:
        resolve_owner(Mock(), actor("020", "003"), None)
    assert error.value.status_code == 403


def test_seller_cannot_assign_other_owner():
    with pytest.raises(HTTPException) as error:
        resolve_owner(Mock(), actor(), "011")
    assert error.value.status_code == 403


def test_other_seller_record_hidden():
    with pytest.raises(HTTPException) as error:
        require_owner(actor(), SimpleNamespace(id_vendedor="011"))
    assert error.value.status_code == 404


def test_product_stock_validation():
    with pytest.raises(Exception):
        ProdutoCreate(nome="Teste", estoque_inicial=-1)
    with pytest.raises(Exception):
        ProdutoEstoqueEntrada(quantidade=0)
    with pytest.raises(Exception):
        ProdutoUpdate(estoque_disponivel=500)


def test_prize_creation_debits_one_unit(monkeypatch):
    seller = actor()
    product = SimpleNamespace(id="pid", id_vendedor="010", estoque_disponivel=2,
                              dt_modificacao=None, usr_modificacao=None)
    db = Mock()
    monkeypatch.setattr(ProdutoData, "get_locked", lambda database, id: product)
    data = PremioCreate(id_produto="12345678-1234-1234-1234-123456789012", titulo="Premio")
    result = PremioService.create(db, seller, data)
    assert product.estoque_disponivel == 1
    assert result.status == "DISPONIVEL"
    assert result.id_produto == data.id_produto
    db.commit.assert_called_once()


def test_prize_creation_no_stock_rolls_back(monkeypatch):
    product = SimpleNamespace(id_vendedor="010", estoque_disponivel=0)
    db = Mock()
    monkeypatch.setattr(ProdutoData, "get_locked", lambda database, id: product)
    data = PremioCreate(id_produto="12345678-1234-1234-1234-123456789012", titulo="Premio")
    with pytest.raises(HTTPException) as err:
        PremioService.create(db, actor(), data)
    assert err.value.status_code == 409
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_prize_creation_other_seller_is_hidden(monkeypatch):
    product = SimpleNamespace(id_vendedor="011", estoque_disponivel=1)
    db = Mock()
    monkeypatch.setattr(ProdutoData, "get_locked", lambda database, id: product)
    data = PremioCreate(id_produto="12345678-1234-1234-1234-123456789012", titulo="Premio")
    with pytest.raises(HTTPException) as err:
        PremioService.create(db, actor(), data)
    assert err.value.status_code == 404
    db.rollback.assert_called_once()


def test_product_created_with_initial_available_stock(monkeypatch):
    db = Mock()
    monkeypatch.setattr("app.service.produto_service.resolve_owner", lambda db, actor, owner: "010")
    monkeypatch.setattr(ProdutoData, "create", lambda database, product: product)
    result = ProdutoService.create(db, actor(), ProdutoCreate(nome="Celular", estoque_inicial=4))
    assert result.estoque_total == 4
    assert result.estoque_disponivel == 4


def test_prize_delete_releases_one_available_unit(monkeypatch):
    prize = SimpleNamespace(id="pr", id_vendedor="010", id_produto="pid", status="DISPONIVEL",
                            quantidade=1, fl_delete="F", dt_delete=None, usr_delete=None,
                            dt_modificacao=None, usr_modificacao=None)
    product = SimpleNamespace(id="pid", estoque_disponivel=0, estoque_total=1,
                              dt_modificacao=None, usr_modificacao=None)
    db = Mock()
    query = db.query.return_value
    query.filter.return_value.with_for_update.return_value.first.return_value = prize
    monkeypatch.setattr(PremioService, "get_by_id", lambda database, actor, id: prize)
    monkeypatch.setattr(ProdutoData, "get_locked", lambda database, id: product)
    PremioService.delete(db, actor(), "pr")
    assert product.estoque_disponivel == 1
    assert prize.fl_delete == "T"
    db.commit.assert_called_once()


def test_prize_delete_cannot_release_used_unit(monkeypatch):
    prize = SimpleNamespace(id="pr", id_vendedor="010", id_produto="pid", status="VINCULADO",
                            fl_delete="F")
    product = SimpleNamespace(estoque_disponivel=0)
    db = Mock()
    db.query.return_value.filter.return_value.with_for_update.return_value.first.return_value = prize
    monkeypatch.setattr(PremioService, "get_by_id", lambda database, actor, id: prize)
    monkeypatch.setattr(ProdutoData, "get_locked", lambda database, id: product)
    with pytest.raises(HTTPException) as err:
        PremioService.delete(db, actor(), "pr")
    assert err.value.status_code == 409
    assert product.estoque_disponivel == 0
    db.rollback.assert_called_once()
