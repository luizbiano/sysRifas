"""Vinculacao explicita de Rifa pendente a proxima extracao, sem alterar prazo."""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.data.base_data import utc_now
from app.model.apuracao_model import RifaExtracaoHistoricoModel
from app.model.resultado_model import ExtracaoModel
from app.service.resultado_service import ResultadoService
from app.service.rifa_service import RifaService
from test_resultado_sprint01 import db, novo, prize, SELLER  # noqa: F401
from test_rifas_bilhetes import ADMIN


def _setup_pendente(db):
    premio = prize(db)
    rifa = novo(db, [premio.id])
    primeira = db.get(ExtracaoModel, rifa.id_extracao)
    RifaService.publish(db, SELLER, rifa.id)
    esperado = primeira.data_extracao + timedelta(minutes=1)
    assert ResultadoService.processar_cortes(db, now=esperado)["aguardando_calendario"] == 1
    db.refresh(rifa)
    assert rifa.apuracao_status == "AGUARDANDO_CALENDARIO"
    return rifa, primeira


def _proxima(db, primeira, days=1, modalidade=None):
    row = ExtracaoModel(
        modalidade=modalidade or primeira.modalidade,
        data_extracao=primeira.data_extracao + timedelta(days=days),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao=ADMIN.id, usr_modificacao=ADMIN.id,
    )
    db.add(row)
    db.commit()
    return row


def test_admin_vincula_e_preserva_prazo_e_historico(db):
    rifa, antiga = _setup_pendente(db)
    nova = _proxima(db, antiga)
    prazo = rifa.data_encerramento
    qtd_historico = db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=rifa.id).count()
    assert qtd_historico == 1
    resultado = ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, nova.id)
    assert resultado.id_extracao == nova.id
    assert resultado.apuracao_status == "AGUARDANDO_CORTE"
    assert resultado.data_encerramento == prazo
    eventos = db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=rifa.id).all()
    assert len(eventos) == 1
    assert eventos[0].id_extracao_anterior == antiga.id
    assert eventos[0].id_extracao_nova == nova.id
    assert eventos[0].motivo == "BILHETES_PENDENTES"
    with pytest.raises(HTTPException) as err:
        ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, nova.id)
    assert err.value.status_code == 409
    assert db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=rifa.id).count() == 1


def test_vendedor_nao_vincula(db):
    rifa, antiga = _setup_pendente(db)
    nova = _proxima(db, antiga)
    with pytest.raises(HTTPException) as err:
        ResultadoService.vincular_proxima_extracao(db, SELLER, rifa.id, nova.id)
    assert err.value.status_code == 403
    db.refresh(rifa)
    assert rifa.id_extracao == antiga.id


def test_nao_permite_pular_a_proxima_ocorrencia(db):
    rifa, antiga = _setup_pendente(db)
    primeira_proxima = _proxima(db, antiga)
    distante = _proxima(db, antiga, days=2)
    with pytest.raises(HTTPException) as err:
        ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, distante.id)
    assert err.value.status_code == 409
    assert ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, primeira_proxima.id).id_extracao == primeira_proxima.id


def test_permite_proxima_extracao_de_outra_modalidade(db):
    rifa, antiga = _setup_pendente(db)
    proxima = _proxima(db, antiga, modalidade="PTV" if antiga.modalidade != "PTV" else "PTN")
    prazo = rifa.data_encerramento
    vinculada = ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, proxima.id)
    assert vinculada.id_extracao == proxima.id
    assert vinculada.apuracao_status == "AGUARDANDO_CORTE"
    assert vinculada.data_encerramento == prazo
    evento = db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=rifa.id).one()
    assert evento.id_extracao_anterior == antiga.id
    assert evento.id_extracao_nova == proxima.id


def test_escolhe_mais_proxima_mesmo_quando_modalidade_diferente(db):
    rifa, antiga = _setup_pendente(db)
    primeiro = ExtracaoModel(
        modalidade="PTV", data_extracao=antiga.data_extracao + timedelta(hours=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao=ADMIN.id, usr_modificacao=ADMIN.id,
    )
    segundo = ExtracaoModel(
        modalidade=antiga.modalidade, data_extracao=antiga.data_extracao + timedelta(days=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao=ADMIN.id, usr_modificacao=ADMIN.id,
    )
    db.add_all([primeiro, segundo]); db.commit()
    with pytest.raises(HTTPException) as err:
        ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, segundo.id)
    assert err.value.status_code == 409
    vinculada = ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, primeiro.id)
    assert vinculada.id_extracao == primeiro.id


def test_nao_permite_rifa_antes_de_aguardar_calendario(db):
    premio = prize(db)
    rifa = novo(db, [premio.id])
    nova = _proxima(db, db.get(ExtracaoModel, rifa.id_extracao))
    with pytest.raises(HTTPException) as err:
        ResultadoService.vincular_proxima_extracao(db, ADMIN, rifa.id, nova.id)
    assert err.value.status_code == 409
