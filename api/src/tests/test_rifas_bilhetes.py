"""Testes de regras de Rifas e Bilhetes em SQLite em memoria.

Concorrencia com SELECT FOR UPDATE e migracao Alembic exigem teste adicional no PostgreSQL.
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.base_data import utc_now
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.model.premio_model import PremioModel
from app.model.rifa_model import BilheteModel, ReservaModel, RifaModel, RifaProrrogacaoModel
from app.schema.auth_schema import UsuarioLogado
from app.schema.rifa_schema import RifaCreate, RifaUpdate, ProrrogacaoCreate, VendaManualCreate
from app.service.rifa_service import RifaService


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for id, name in (("001", "Admin"), ("002", "Vendedor"), ("003", "Comprador")):
            session.add(PerfilModel(id=id, descricao=name, usr_inclusao="System", usr_modificacao="System"))
        for id, role in (("001", "001"), ("010", "002"), ("011", "002"), ("020", "003"), ("021", "003")):
            session.add(UsuarioModel(
                id=id, nome=f"Usuario {id}", dt_nascimento=date(2000,1,1), email=f"{id}@example.org",
                telefone="11999999999", senha="fake-hash", alterar_senha="F", id_perfil=role,
                usr_inclusao="System", usr_modificacao="System",
            ))
        session.commit()
        yield session
    engine.dispose()


def actor(id, role):
    return UsuarioLogado(id=id, email=f"{id}@example.org", id_perfil=role)


SELLER = actor("010", "002")
OTHER_SELLER = actor("011", "002")
ADMIN = actor("001", "001")
BUYER = actor("020", "003")
OTHER_BUYER = actor("021", "003")


def prize(db, owner="010"):
    product = ProdutoModel(id_vendedor=owner, nome="Produto Teste", estoque_total=3,
                           estoque_disponivel=2, usr_inclusao=owner, usr_modificacao=owner)
    db.add(product)
    db.flush()
    p = PremioModel(id_vendedor=owner, id_produto=product.id, titulo="Premio",
                    quantidade=1, status="DISPONIVEL", usr_inclusao=owner, usr_modificacao=owner)
    db.add(p)
    db.commit()
    return p


def draft(db, owner="010", quantity=3, price=Decimal("10.00"), minutes=15):
    p = prize(db, owner=owner)
    owner_actor = SELLER if owner == "010" else OTHER_SELLER
    return RifaService.create(db, owner_actor, RifaCreate(
        id_premio=p.id, titulo="Rifa de Teste", quantidade_bilhetes=quantity,
        valor_bilhete=price, reserva_minutos=minutes,
        data_encerramento=utc_now() + timedelta(days=2),
    ))


def published(db, quantity=3, minutes=15):
    r = draft(db, quantity=quantity, minutes=minutes)
    return RifaService.publish(db, SELLER, r.id)


def code(error):
    return error.value.status_code


def test_create_draft_claims_prize_and_rejects_reuse(db):
    r = draft(db)
    assert r.status == "RASCUNHO"
    assert r.codigo.startswith("R-")
    assert db.query(BilheteModel).count() == 0
    p = db.query(PremioModel).filter_by(id=r.id_premio).one()
    assert p.status == "VINCULADO"
    with pytest.raises(HTTPException) as error:
        RifaService.create(db, SELLER, RifaCreate(
            id_premio=p.id, titulo="Outra", quantidade_bilhetes=10,
            valor_bilhete=Decimal("2.00")))
    assert code(error) == 409


def test_publication_generates_1_to_n_and_is_idempotently_blocked(db):
    r = published(db, quantity=7)
    assert r.status == "ATIVA"
    assert [t.numero for t in RifaService.ticket_page(db, SELLER, r.id, 0, 10)[0]] == list(range(1, 8))
    with pytest.raises(HTTPException) as error:
        RifaService.publish(db, SELLER, r.id)
    assert code(error) == 409
    assert db.query(BilheteModel).count() == 7


def test_quantity_frozen_after_publish_price_until_first_sale(db):
    r = published(db)
    with pytest.raises(HTTPException) as error:
        RifaService.update(db, SELLER, r.id, RifaUpdate(quantidade_bilhetes=5))
    assert code(error) == 409
    updated = RifaService.update(db, SELLER, r.id, RifaUpdate(valor_bilhete=Decimal("12.00")))
    assert updated.valor_bilhete == 12
    RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=[1], id_comprador="020", recebimento_confirmado=True))
    with pytest.raises(HTTPException) as error:
        RifaService.update(db, SELLER, r.id, RifaUpdate(valor_bilhete=Decimal("13.00")))
    assert code(error) == 409


def test_atomic_reservation_and_no_duplicate(db):
    r = published(db)
    reservation = RifaService.reserve(db, BUYER, r.id, [2, 1])
    assert reservation.status == "ATIVA"
    rows = RifaService.ticket_page(db, SELLER, r.id, 0, 10)[0]
    assert [t.status for t in rows] == ["RESERVADO", "RESERVADO", "DISPONIVEL"]
    with pytest.raises(HTTPException) as error:
        RifaService.reserve(db, OTHER_BUYER, r.id, [2, 3])
    assert code(error) == 409
    assert RifaService.indicadores(db, SELLER, r.id)["reservados"] == 2
    assert RifaService.indicadores(db, SELLER, r.id)["disponiveis"] == 1


def test_reservation_expiry_and_cancel(db):
    r = published(db, minutes=1)
    res = RifaService.reserve(db, BUYER, r.id, [1, 2])
    res.expira_em = utc_now() - timedelta(seconds=1)
    db.commit()
    rows = RifaService.ticket_page(db, BUYER, r.id, 0, 10)[0]
    assert rows[0]["status"] == "DISPONIVEL"
    db.refresh(res)
    assert res.status == "EXPIRADA"
    res2 = RifaService.reserve(db, OTHER_BUYER, r.id, [1])
    with pytest.raises(HTTPException) as error:
        RifaService.cancel_reservation(db, BUYER, r.id, res2.id)
    assert code(error) == 404
    RifaService.cancel_reservation(db, OTHER_BUYER, r.id, res2.id)
    assert RifaService.ticket_page(db, SELLER, r.id, 0, 10)[0][0].status == "DISPONIVEL"


def test_manual_sale_requires_valid_buyer_and_payment_confirmation(db):
    r = published(db)
    with pytest.raises(HTTPException) as error:
        RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
            numeros=[1], id_comprador="020", recebimento_confirmado=False))
    assert code(error) == 422
    with pytest.raises(HTTPException) as error:
        RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
            numeros=[1], id_comprador="011", recebimento_confirmado=True))
    assert code(error) == 400
    tickets = RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=[1,2], id_comprador="020", recebimento_confirmado=True))
    assert all(t.status == "VENDIDO" and t.id_vendedor_confirmacao == "010" for t in tickets)
    assert RifaService.indicadores(db, SELLER, r.id)["arrecadacao_confirmada"] == 20


def test_reserved_by_other_cannot_sell_and_completion(db):
    r = published(db, quantity=2)
    RifaService.reserve(db, OTHER_BUYER, r.id, [1])
    with pytest.raises(HTTPException) as error:
        RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
            numeros=[1], id_comprador="020", recebimento_confirmado=True))
    assert code(error) == 409
    RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=[1, 2], id_comprador="021", recebimento_confirmado=True))
    db.refresh(r)
    assert r.status == "ENCERRADA"


def test_prorrogation_reopens_expired_sale_window(db):
    r = published(db)
    r.data_encerramento = utc_now() - timedelta(days=1)
    db.commit()
    with pytest.raises(HTTPException) as error:
        RifaService.reserve(db, BUYER, r.id, [1])
    assert code(error) == 409
    extended = RifaService.extend(db, SELLER, r.id, ProrrogacaoCreate(
        nova_data_encerramento=utc_now() + timedelta(days=5), motivo="Ampliar prazo"))
    assert extended.data_encerramento > utc_now()
    assert db.query(RifaProrrogacaoModel).count() == 1
    assert RifaService.reserve(db, BUYER, r.id, [1]).status == "ATIVA"


def test_seller_isolation_and_buyer_privacy(db):
    r = published(db)
    with pytest.raises(HTTPException) as error:
        RifaService.sell_manual(db, OTHER_SELLER, r.id, VendaManualCreate(
            numeros=[1], id_comprador="020", recebimento_confirmado=True))
    assert code(error) == 404
    assert RifaService.page(db, OTHER_SELLER, 0, 50)[1] == 0
    rows, total = RifaService.ticket_page(db, BUYER, r.id, 0, 50)
    assert total == 3
    assert set(rows[0]) == {"numero", "status"}


def test_soft_delete_seller_restricted_admin_permitted(db):
    r = published(db)
    RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=[1], id_comprador="020", recebimento_confirmado=True))
    with pytest.raises(HTTPException) as error:
        RifaService.delete(db, SELLER, r.id)
    assert code(error) == 403
    RifaService.delete(db, ADMIN, r.id)
    assert db.query(RifaModel).filter_by(id=r.id).one().fl_delete == "T"
    assert db.query(BilheteModel).count() == 3


def test_seller_can_delete_draft_and_release_prize(db):
    r = draft(db)
    prize_id = r.id_premio
    RifaService.delete(db, SELLER, r.id)
    assert db.query(PremioModel).filter_by(id=prize_id).one().status == "DISPONIVEL"


def test_reservation_keeps_original_numbers_after_expiry(db):
    import json
    r = published(db)
    res = RifaService.reserve(db, BUYER, r.id, [3, 1])
    assert json.loads(res.numeros_json) == [1, 3]
    res.expira_em = utc_now() - timedelta(seconds=1)
    db.commit()
    RifaService.ticket_page(db, SELLER, r.id, 0, 10)
    db.refresh(res)
    assert res.status == "EXPIRADA"
    assert json.loads(res.numeros_json) == [1, 3]


def test_delete_with_pending_reservations_preserves_history(db):
    r = published(db)
    res = RifaService.reserve(db, BUYER, r.id, [1, 2])
    RifaService.delete(db, SELLER, r.id)
    db.refresh(res)
    assert res.status == "CANCELADA"
    assert db.query(BilheteModel).filter_by(id_rifa=r.id, status="RESERVADO").count() == 0
    assert db.query(BilheteModel).filter_by(id_rifa=r.id).count() == 3
    assert RifaService.page(db, SELLER, 0, 50)[1] == 0


def test_extension_logs_user_and_previous_deadline(db):
    r = published(db)
    previous = r.data_encerramento
    new = previous + timedelta(days=1)
    RifaService.extend(db, ADMIN, r.id, ProrrogacaoCreate(
        nova_data_encerramento=new, motivo="Solicitado pelo vendedor"))
    event = db.query(RifaProrrogacaoModel).one()
    assert event.usuario_responsavel == ADMIN.id
    assert event.usr_inclusao == ADMIN.id
    assert event.data_encerramento_anterior == previous
    assert event.data_encerramento_nova == new
