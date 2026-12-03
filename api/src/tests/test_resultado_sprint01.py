"""Sprint 01: cadastro de extracoes, premio por posicao e reserva na publicacao."""
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.data.base_data import utc_now
from app.model.premio_model import PremioModel
from app.model.resultado_model import ExtracaoModel, RifaPremioModel
from app.schema.rifa_schema import RifaCreate, RifaPremioInput, RifaUpdate
from app.service.rifa_service import RifaService
from test_rifas_bilhetes import db, prize, SELLER, OTHER_SELLER  # noqa: F401


def extracao(db, modalidade="PT"):
    row = ExtracaoModel(
        modalidade=modalidade, data_extracao=utc_now() + timedelta(days=4),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao=SELLER.id, usr_modificacao=SELLER.id,
    )
    db.add(row)
    db.commit()
    return row


def novo(db, items, quantidade=25, modalidade="PT"):
    e = extracao(db, modalidade)
    return RifaService.create(db, SELLER, RifaCreate(
        titulo="Rifa multi premio", id_premio=items[0], id_extracao=e.id,
        quantidade_premiacoes=len(items),
        premiacoes=[RifaPremioInput(posicao=i + 1, id_premio=p) for i, p in enumerate(items)],
        quantidade_bilhetes=quantidade, valor_bilhete=Decimal("2.00"),
        data_encerramento=utc_now() + timedelta(days=2),
    ))


def test_draft_does_not_reserve_and_publish_reserves_all_positions(db):
    p1, p2 = prize(db), prize(db)
    r = novo(db, [p1.id, p2.id])
    assert r.quantidade_premiacoes == 2
    assert r.id_extracao is not None
    assert db.query(RifaPremioModel).filter_by(id_rifa=r.id).count() == 2
    assert all(db.get(PremioModel, p.id).quantidade_reservada_rifas == 0 for p in (p1, p2))
    assert all(db.get(PremioModel, p.id).status == "DISPONIVEL" for p in (p1, p2))
    RifaService.publish(db, SELLER, r.id)
    assert all(db.get(PremioModel, p.id).quantidade_reservada_rifas == 1 for p in (p1, p2))
    assert all(db.get(PremioModel, p.id).status == "VINCULADO" for p in (p1, p2))
    assert [p.quantidade_reservada for p in db.query(RifaPremioModel).filter_by(id_rifa=r.id).order_by(RifaPremioModel.posicao)] == [1, 1]


def test_delete_unpublished_releases_without_touching_stock(db):
    p = prize(db)
    r = novo(db, [p.id])
    RifaService.delete(db, SELLER, r.id)
    assert db.get(PremioModel, p.id).quantidade_reservada_rifas == 0
    assert db.get(PremioModel, p.id).status == "DISPONIVEL"


def test_delete_published_without_sale_releases_units(db):
    p = prize(db)
    r = novo(db, [p.id])
    RifaService.publish(db, SELLER, r.id)
    RifaService.delete(db, SELLER, r.id)
    assert db.get(PremioModel, p.id).quantidade_reservada_rifas == 0
    assert db.get(PremioModel, p.id).status == "DISPONIVEL"


def test_same_prize_multiple_positions_respects_quantity(db):
    p = prize(db)
    p.quantidade = 2
    db.commit()
    r = novo(db, [p.id, p.id], quantidade=20)
    RifaService.publish(db, SELLER, r.id)
    assert db.get(PremioModel, p.id).quantidade_reservada_rifas == 2
    assert db.get(PremioModel, p.id).status == "VINCULADO"
    with pytest.raises(HTTPException) as err:
        RifaService.create(db, SELLER, RifaCreate(
            titulo="Segunda", id_premio=p.id, id_extracao=extracao(db,"PTM").id,
            quantidade_premiacoes=1, premiacoes=[RifaPremioInput(posicao=1, id_premio=p.id)],
            quantidade_bilhetes=10, valor_bilhete=Decimal("2"),
            data_encerramento=utc_now() + timedelta(days=1),
        ))
    assert err.value.status_code == 409


def test_one_prize_insufficient_for_two_positions(db):
    p = prize(db)
    with pytest.raises(HTTPException) as err:
        novo(db, [p.id, p.id])
    assert err.value.status_code == 409


@pytest.mark.parametrize("quantity", [10, 20, 25, 100, 1000, 10000])
def test_allowed_ticket_quantities(db, quantity):
    p = prize(db)
    r = novo(db, [p.id], quantidade=quantity)
    assert r.quantidade_bilhetes == quantity


@pytest.mark.parametrize("quantity", [1, 3, 26, 99, 10001])
def test_disallowed_ticket_quantities(db, quantity):
    p = prize(db)
    with pytest.raises(ValueError):
        novo(db, [p.id], quantidade=quantity)


def test_premiacao_positions_must_be_complete(db):
    p = prize(db)
    e = extracao(db)
    with pytest.raises(ValueError):
        RifaCreate(
            titulo="Teste", id_premio=p.id, id_extracao=e.id,
            quantidade_premiacoes=2, premiacoes=[RifaPremioInput(posicao=2, id_premio=p.id)],
            quantidade_bilhetes=25, valor_bilhete=Decimal("1"),
        )


def test_draft_cannot_move_deadline_after_extracao(db):
    p = prize(db)
    r = novo(db, [p.id])
    with pytest.raises(HTTPException) as err:
        RifaService.update(db, SELLER, r.id, RifaUpdate(
            data_encerramento=utc_now() + timedelta(days=9)))
    assert err.value.status_code == 409


def test_seller_cannot_claim_other_seller_prize(db):
    p = prize(db, owner="011")
    with pytest.raises(HTTPException) as err:
        novo(db, [p.id])
    assert err.value.status_code == 404


def test_publish_conflict_keeps_second_draft_untouched(db):
    p = prize(db)
    first = novo(db, [p.id], modalidade="PT")
    second = novo(db, [p.id], modalidade="PTM")
    RifaService.publish(db, SELLER, first.id)
    with pytest.raises(HTTPException) as err:
        RifaService.publish(db, SELLER, second.id)
    assert err.value.status_code == 409
    db.refresh(second)
    assert second.status == "RASCUNHO"
    assert db.query(RifaPremioModel).filter_by(id_rifa=second.id).one().quantidade_reservada == 0
    assert db.get(PremioModel, p.id).quantidade_reservada_rifas == 1


def test_prize_two_units_can_be_reserved_by_two_rifas(db):
    p = prize(db)
    p.quantidade = 2
    db.commit()
    first = novo(db, [p.id], modalidade="PT")
    second = novo(db, [p.id], modalidade="PTM")
    RifaService.publish(db, SELLER, first.id)
    RifaService.publish(db, SELLER, second.id)
    assert db.get(PremioModel, p.id).quantidade_reservada_rifas == 2
    RifaService.delete(db, SELLER, first.id)
    assert db.get(PremioModel, p.id).quantidade_reservada_rifas == 1
    assert db.get(PremioModel, p.id).status == "DISPONIVEL"
