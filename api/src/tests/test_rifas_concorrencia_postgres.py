"""Prova real da disputa pelo mesmo bilhete usando PostgreSQL e transacoes concorrentes."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier

import pytest
from fastapi import HTTPException

from app.core.database import SessionLocal
from app.data.base_data import utc_now
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.model.premio_model import PremioModel
from app.schema.auth_schema import UsuarioLogado
from app.schema.rifa_schema import RifaCreate
from app.service.rifa_service import RifaService


@pytest.mark.skipif(os.getenv("SYSRIFAS_TEST_PG") != "1", reason="Exige PostgreSQL em CI")
def test_two_buyers_competing_for_same_ticket_postgres():
    seller = UsuarioLogado(id="910", email="seller910@example.org", id_perfil="002")
    buyers = [
        UsuarioLogado(id="920", email="buyer920@example.org", id_perfil="003"),
        UsuarioLogado(id="921", email="buyer921@example.org", id_perfil="003"),
    ]
    with SessionLocal() as db:
        for user in [seller, *buyers]:
            db.add(UsuarioModel(
                id=user.id, nome=f"Usuario {user.id}", email=user.email,
                telefone="11999999999", senha="fakehash", alterar_senha="F",
                id_perfil=user.id_perfil, usr_inclusao="System", usr_modificacao="System",
            ))
        db.flush()
        product = ProdutoModel(
            id_vendedor=seller.id, nome="Produto concorrencia", estoque_total=1,
            estoque_disponivel=0, usr_inclusao=seller.id, usr_modificacao=seller.id,
        )
        db.add(product)
        db.flush()
        prize = PremioModel(
            id_vendedor=seller.id, id_produto=product.id, titulo="Premio teste",
            status="DISPONIVEL", quantidade=1,
            usr_inclusao=seller.id, usr_modificacao=seller.id,
        )
        db.add(prize)
        db.commit()
        rifa = RifaService.create(db, seller, RifaCreate(
            id_premio=prize.id, titulo="Teste corrida", quantidade_bilhetes=1,
            valor_bilhete=Decimal("10.00"),
            data_encerramento=utc_now() + timedelta(days=2),
        ))
        RifaService.publish(db, seller, rifa.id)
        rifa_id = rifa.id

    barrier = Barrier(2)

    def reserve(buyer):
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                RifaService.reserve(session, buyer, rifa_id, [1])
                return 201
            except HTTPException as error:
                return error.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(reserve, buyers))
    assert sorted(results) == [201, 409]
