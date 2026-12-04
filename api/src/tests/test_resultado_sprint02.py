"""Sprint 02 - calculo, corte, reprogramacao e apuracao SIMULADA."""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.data.base_data import utc_now
from app.model.apuracao_model import (
    RifaExtracaoHistoricoModel, ApuracaoSimuladaModel, ApuracaoSimuladaPosicaoModel,
)
from app.model.resultado_model import ExtracaoModel
from app.model.rifa_model import RifaModel
from app.schema.rifa_schema import VendaManualCreate
from app.service.apuracao_calculo import bilhete_por_milhar, apurar_posicoes
from app.service.resultado_service import ResultadoService
from app.service.rifa_service import RifaService
from test_resultado_sprint01 import db, novo, extracao, prize, SELLER  # noqa: F401
from test_rifas_bilhetes import ADMIN, BUYER


@pytest.mark.parametrize("tamanho, milhar, bilhete", [
    (10, "2959", 9), (10, "3456", 6), (10, "0000", 10),
    (20, "2959", 12), (20, "3456", 12), (20, "0000", 20),
    (25, "0001", 1), (25, "0004", 1), (25, "0005", 2),
    (25, "0097", 25), (25, "0000", 25),
    (100, "0000", 100), (100, "2959", 59),
    (1000, "0000", 1000), (1000, "2959", 959),
    (10000, "0000", 10000), (10000, "2959", 2959),
])
def test_mapping(tamanho, milhar, bilhete):
    assert bilhete_por_milhar(milhar, tamanho) == bilhete


def test_positions_can_repeat_same_ticket():
    result = apurar_posicoes(["2959", "3456", "7595", "8076", "3513"], 20, 5)
    assert result[0]["numero_bilhete"] == 12
    assert result[1]["numero_bilhete"] == 12
    assert len(result) == 5


@pytest.mark.parametrize("milhar", ["0", "123", "12345", "abcd", "０００１", "-001", ""])
def test_invalid_milhar(milhar):
    with pytest.raises(ValueError):
        bilhete_por_milhar(milhar, 10)


def test_reprogramar_e_idempotencia(db):
    p = prize(db)
    r = novo(db, [p.id])
    original = db.get(ExtracaoModel, r.id_extracao)
    next_one = ExtracaoModel(
        modalidade=original.modalidade,
        data_extracao=original.data_extracao + timedelta(days=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    db.add(next_one)
    db.commit()
    RifaService.publish(db, SELLER, r.id)
    corte = original.data_extracao + timedelta(minutes=1)
    result = ResultadoService.processar_cortes(db, now=corte)
    db.refresh(r)
    assert result["reprogramadas"] == 1
    assert r.id_extracao == next_one.id
    assert r.apuracao_status == "AGUARDANDO_CORTE"
    history = db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).all()
    assert len(history) == 1 and history[0].id_extracao_anterior == original.id
    assert history[0].id_extracao_nova == next_one.id
    assert ResultadoService.processar_cortes(db, now=corte)["reprogramadas"] == 0
    assert db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).count() == 1


def test_sem_proxima_extracao_retorna_ao_calendario(db):
    p = prize(db)
    r = novo(db, [p.id])
    original = db.get(ExtracaoModel, r.id_extracao)
    RifaService.publish(db, SELLER, r.id)
    corte = original.data_extracao + timedelta(minutes=1)
    out = ResultadoService.processar_cortes(db, now=corte)
    db.refresh(r)
    assert out["aguardando_calendario"] == 1
    assert r.apuracao_status == "AGUARDANDO_CALENDARIO"
    assert r.id_extracao == original.id
    assert ResultadoService.processar_cortes(db, now=corte)["aguardando_calendario"] == 1
    assert db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).count() == 1
    nxt = ExtracaoModel(
        modalidade=original.modalidade, data_extracao=original.data_extracao + timedelta(days=2),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    db.add(nxt)
    db.commit()
    assert ResultadoService.processar_cortes(db, now=corte)["reprogramadas"] == 1
    db.refresh(r)
    assert r.id_extracao == nxt.id
    assert db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).count() == 1


def test_rifa_vendida_aguarda_resultado_e_simula_premios_repetidos(db, monkeypatch):
    p = prize(db)
    p.quantidade = 2
    db.commit()
    r = novo(db, [p.id, p.id], quantidade=20)
    RifaService.publish(db, SELLER, r.id)
    RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=list(range(1, 21)), id_comprador=BUYER.id, recebimento_confirmado=True,
    ))
    original = db.get(ExtracaoModel, r.id_extracao)
    instante = original.data_extracao + timedelta(minutes=1)
    assert ResultadoService.processar_cortes(db, now=instante)["elegiveis"] == 1
    db.refresh(r)
    assert r.status == "ENCERRADA"
    assert r.apuracao_status == "AGUARDANDO_RESULTADO"
    assert ResultadoService.processar_cortes(db, now=instante)["elegiveis"] == 0
    monkeypatch.setattr("app.service.resultado_service.utc_now", lambda: instante)
    data = ResultadoService.simular(db, ADMIN, r.id, ["2959", "3456", "7595", "8076", "3513"])
    assert data["status"] == "SIMULADO"
    assert [p["numero_bilhete"] for p in data["posicoes"]] == [12, 12]
    assert all(p["id_comprador"] == BUYER.id for p in data["posicoes"])
    assert db.query(ApuracaoSimuladaModel).filter_by(id_rifa=r.id).count() == 1
    assert db.query(ApuracaoSimuladaPosicaoModel).count() == 2
    with pytest.raises(HTTPException) as err:
        ResultadoService.simular(db, ADMIN, r.id, ["2959", "3456", "7595", "8076", "3513"])
    assert err.value.status_code == 409


def test_simulacao_antes_do_corte_e_bloqueada(db):
    p = prize(db)
    r = novo(db, [p.id])
    RifaService.publish(db, SELLER, r.id)
    with pytest.raises(HTTPException) as err:
        ResultadoService.simular(db, ADMIN, r.id, ["0001"] * 5)
    assert err.value.status_code == 409


def test_seller_nao_executa_simulacao(db):
    p = prize(db)
    r = novo(db, [p.id])
    with pytest.raises(HTTPException) as err:
        ResultadoService.simular(db, SELLER, r.id, ["0001"] * 5)
    assert err.value.status_code == 403


def test_cancelamento_reprograma_mesmo_se_vendida(db):
    p = prize(db)
    r = novo(db, [p.id], quantidade=10)
    first = db.get(ExtracaoModel, r.id_extracao)
    second = ExtracaoModel(
        modalidade="PT", data_extracao=first.data_extracao + timedelta(days=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA", usr_inclusao="001", usr_modificacao="001",
    )
    db.add(second)
    db.commit()
    RifaService.publish(db, SELLER, r.id)
    RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=list(range(1,11)), id_comprador=BUYER.id, recebimento_confirmado=True,
    ))
    first.status = "CANCELADA"
    db.commit()
    assert ResultadoService.processar_cortes(db)["reprogramadas"] == 1
    db.refresh(r)
    assert r.id_extracao == second.id
    assert r.status == "ENCERRADA"


def test_cancelamento_posterior_ao_corte_reprograma(db):
    p = prize(db)
    r = novo(db, [p.id], quantidade=10)
    original = db.get(ExtracaoModel, r.id_extracao)
    proxima = ExtracaoModel(
        modalidade=original.modalidade,
        data_extracao=original.data_extracao + timedelta(days=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    db.add(proxima)
    db.commit()
    RifaService.publish(db, SELLER, r.id)
    RifaService.sell_manual(db, SELLER, r.id, VendaManualCreate(
        numeros=list(range(1, 11)), id_comprador=BUYER.id, recebimento_confirmado=True,
    ))
    instante = original.data_extracao + timedelta(minutes=1)
    assert ResultadoService.processar_cortes(db, now=instante)["elegiveis"] == 1
    db.refresh(r)
    assert r.apuracao_status == "AGUARDANDO_RESULTADO"
    original.status = "CANCELADA"
    db.commit()
    result = ResultadoService.processar_cortes(db, now=instante)
    db.refresh(r)
    assert result["reprogramadas"] == 1
    assert r.id_extracao == proxima.id
    assert r.apuracao_status == "AGUARDANDO_CORTE"
    assert ResultadoService.processar_cortes(db, now=instante)["reprogramadas"] == 0


def test_reprogramacao_consecutiva_sem_limite(db):
    p = prize(db)
    r = novo(db, [p.id])
    first = db.get(ExtracaoModel, r.id_extracao)
    second = ExtracaoModel(
        modalidade=first.modalidade, data_extracao=first.data_extracao + timedelta(days=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA", usr_inclusao="001", usr_modificacao="001",
    )
    third = ExtracaoModel(
        modalidade=first.modalidade, data_extracao=first.data_extracao + timedelta(days=2),
        timezone="America/Sao_Paulo", status="PROGRAMADA", usr_inclusao="001", usr_modificacao="001",
    )
    db.add_all([second, third]); db.commit()
    RifaService.publish(db, SELLER, r.id)
    assert ResultadoService.processar_cortes(db, now=first.data_extracao + timedelta(minutes=1))["reprogramadas"] == 1
    assert ResultadoService.processar_cortes(db, now=second.data_extracao + timedelta(minutes=1))["reprogramadas"] == 1
    db.refresh(r)
    assert r.id_extracao == third.id
    assert db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).count() == 2


def test_worker_reprograma_para_modalidade_seguinte(db):
    p = prize(db)
    r = novo(db, [p.id])
    original = db.get(ExtracaoModel, r.id_extracao)
    proxima = ExtracaoModel(
        modalidade="PTV" if original.modalidade == "PT" else "PTN",
        data_extracao=original.data_extracao + timedelta(hours=2),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    db.add(proxima)
    db.commit()
    RifaService.publish(db, SELLER, r.id)
    output = ResultadoService.processar_cortes(db, now=original.data_extracao + timedelta(minutes=1))
    db.refresh(r)
    assert output["reprogramadas"] == 1
    assert r.id_extracao == proxima.id
    assert r.apuracao_status == "AGUARDANDO_CORTE"
    assert db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).one().id_extracao_nova == proxima.id


def test_worker_reprograma_em_cadeia_pt_ptv_ptn(db):
    p = prize(db)
    r = novo(db, [p.id])
    original = db.get(ExtracaoModel, r.id_extracao)
    ptv = ExtracaoModel(
        modalidade="PTV", data_extracao=original.data_extracao + timedelta(hours=2),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    ptn = ExtracaoModel(
        modalidade="PTN", data_extracao=original.data_extracao + timedelta(hours=4),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    db.add_all([ptv, ptn]); db.commit()
    RifaService.publish(db, SELLER, r.id)
    assert ResultadoService.processar_cortes(db, now=original.data_extracao + timedelta(minutes=1))["reprogramadas"] == 1
    db.refresh(r)
    assert r.id_extracao == ptv.id
    assert ResultadoService.processar_cortes(db, now=ptv.data_extracao + timedelta(minutes=1))["reprogramadas"] == 1
    db.refresh(r)
    assert r.id_extracao == ptn.id
    historico = db.query(RifaExtracaoHistoricoModel).filter_by(id_rifa=r.id).all()
    assert len(historico) == 2
    assert {x.id_extracao_anterior for x in historico} == {original.id, ptv.id}


def test_worker_prioriza_proximo_horario_mesmo_com_modalidade_diferente(db):
    p = prize(db)
    r = novo(db, [p.id])
    original = db.get(ExtracaoModel, r.id_extracao)
    prox = ExtracaoModel(
        modalidade="PTV", data_extracao=original.data_extracao + timedelta(hours=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    longe = ExtracaoModel(
        modalidade=original.modalidade, data_extracao=original.data_extracao + timedelta(days=1),
        timezone="America/Sao_Paulo", status="PROGRAMADA",
        usr_inclusao="001", usr_modificacao="001",
    )
    db.add_all([prox, longe]); db.commit()
    RifaService.publish(db, SELLER, r.id)
    assert ResultadoService.processar_cortes(db, now=original.data_extracao + timedelta(minutes=1))["reprogramadas"] == 1
    db.refresh(r)
    assert r.id_extracao == prox.id
