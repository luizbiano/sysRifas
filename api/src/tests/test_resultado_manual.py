"""Cadastro de resultados de teste e transcricao da imagem fornecida."""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.data.base_data import utc_now
from app.model.resultado_digitado_model import ResultadoDigitadoModel
from app.model.resultado_model import ExtracaoModel
from app.schema.resultado_digitado_schema import ResultadoDigitadoCreate, LinhaResultado
from app.service.resultado_digitado_service import ResultadoDigitadoService, AMOSTRA_20261204
from test_rifas_bilhetes import db, ADMIN, SELLER  # noqa: F401


def make_extracao(db, dt):
    item = ExtracaoModel(
        modalidade="PT", data_extracao=dt,
        status="PROGRAMADA", timezone="America/Sao_Paulo",
        usr_inclusao=ADMIN.id, usr_modificacao=ADMIN.id,
    )
    db.add(item)
    db.commit()
    return item


def payload(ex):
    return ResultadoDigitadoCreate(
        id_extracao=ex.id,
        linhas=[
            LinhaResultado(posicao=n, milhar=f"{n:04}", grupo=None)
            for n in range(1, 6)
        ],
    )


def test_admin_can_import_image_without_affecting_extracoes(db):
    data = ResultadoDigitadoService.importar_amostra(db, ADMIN)
    assert len(data) == 3
    assert {row["modalidade"] for row in data} == {"PPT", "PTM", "PT"}
    assert all(row["estado"] == "TESTE" and row["id_extracao"] is None for row in data)
    assert all(len(row["linhas"]) == 7 for row in data)
    assert next(row for row in data if row["modalidade"] == "PT")["linhas"][2]["milhar"] == "0085"
    assert next(row for row in data if row["modalidade"] == "PPT")["linhas"][6]["texto_origem"] == "316-4"
    assert len(ResultadoDigitadoService.importar_amostra(db, ADMIN)) == 3
    assert db.query(ResultadoDigitadoModel).count() == 3
    assert db.query(ExtracaoModel).count() == 0


def test_manual_result_only_after_cutoff_and_prevents_duplicates(db):
    ex = make_extracao(db, utc_now() + timedelta(hours=1))
    with pytest.raises(HTTPException) as err:
        ResultadoDigitadoService.registrar(db, ADMIN, payload(ex))
    assert err.value.status_code == 409
    ex.data_extracao = utc_now() - timedelta(minutes=1)
    db.commit()
    result = ResultadoDigitadoService.registrar(db, ADMIN, payload(ex))
    assert result["id_extracao"] == ex.id
    assert result["origem"] == "MANUAL_TESTE"
    assert result["estado"] == "TESTE"
    assert len(result["linhas"]) == 5
    assert ex.status == "PROGRAMADA"
    with pytest.raises(HTTPException) as err:
        ResultadoDigitadoService.registrar(db, ADMIN, payload(ex))
    assert err.value.status_code == 409


def test_seller_has_no_access(db):
    ex = make_extracao(db, utc_now() - timedelta(hours=1))
    for action in (
        lambda: ResultadoDigitadoService.listar(db, SELLER),
        lambda: ResultadoDigitadoService.importar_amostra(db, SELLER),
        lambda: ResultadoDigitadoService.registrar(db, SELLER, payload(ex)),
    ):
        with pytest.raises(HTTPException) as err:
            action()
        assert err.value.status_code == 403


def test_invalid_milhares_and_positions():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        LinhaResultado(posicao=1, milhar="123")
    with pytest.raises(ValidationError):
        LinhaResultado(posicao=1, milhar="abcd")
    with pytest.raises(ValidationError):
        ResultadoDigitadoCreate(id_extracao="a" * 36, linhas=[
            LinhaResultado(posicao=i + 2, milhar="0001") for i in range(5)
        ])
