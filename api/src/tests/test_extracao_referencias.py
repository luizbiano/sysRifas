"""Extracoes historicas em Rifas: consultar data e modalidade mesmo apos o corte."""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.controller.extracao_controller import consultar_referencias
from app.data.base_data import utc_now
from app.model.resultado_model import ExtracaoModel
from app.service.rifa_service import RifaService
from test_resultado_sprint01 import db, novo, prize  # noqa: F401
from test_rifas_bilhetes import ADMIN, SELLER, OTHER_SELLER, BUYER


def test_referencias_incluem_extracoes_passadas(db):
    p = prize(db)
    rifa = novo(db, [p.id])
    ext = db.get(ExtracaoModel, rifa.id_extracao)
    ext.data_extracao = utc_now() - timedelta(minutes=30)
    db.commit()
    got = consultar_referencias(ids=ext.id, db=db, actor=SELLER)
    assert len(got) == 1
    assert got[0].modalidade == "PT"
    assert got[0].data_extracao == ext.data_extracao


def test_referencia_da_rifa_de_outro_vendedor_nao_e_exposta(db):
    p = prize(db)
    rifa = novo(db, [p.id])
    assert consultar_referencias(ids=rifa.id_extracao, db=db, actor=OTHER_SELLER) == []
    assert len(consultar_referencias(ids=rifa.id_extracao, db=db, actor=ADMIN)) == 1


def test_referencia_ilegivel_retorna_422(db):
    with pytest.raises(HTTPException) as err:
        consultar_referencias(ids="not-an-uuid", db=db, actor=ADMIN)
    assert err.value.status_code == 422
