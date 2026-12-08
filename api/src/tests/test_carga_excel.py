"""Testes da carga Excel: 120 produtos, validacao e atomicidade."""
from datetime import date
from io import BytesIO

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.schema.auth_schema import UsuarioLogado
from app.service.carga_excel_service import build_template, import_rows, parse_upload


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def enable_fk(conn, record):
        conn.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(PerfilModel(id="002", descricao="Vendedor", usr_inclusao="system", usr_modificacao="system"))
        session.add(UsuarioModel(
            id="003", nome="Vendedor", dt_nascimento=date(2000, 1, 1),
            email="vendedor@example.org", telefone="11999999999",
            senha="fake", alterar_senha="F", id_perfil="002",
            usr_inclusao="system", usr_modificacao="system",
        ))
        session.commit()
        yield session
    engine.dispose()


def actor():
    return UsuarioLogado(id="001", email="admin@example.org", id_perfil="001")


def workbook_bytes(entity, data):
    original = build_template(entity)
    from openpyxl import load_workbook
    book = load_workbook(original)
    sheet = book.worksheets[0]
    for row in data:
        sheet.append(row)
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def test_template_has_expected_columns():
    from openpyxl import load_workbook
    book = load_workbook(build_template("produto"))
    assert [x.value for x in book.worksheets[0][1]] == [
        "id_vendedor", "nome", "descricao", "categoria",
        "valor_referencia", "imagem_url", "estoque_inicial",
    ]


def test_import_120_products_and_paginate(db):
    rows = [["003", f"Produto Carga {i:03d}", "Teste", "Casa", 12.50, None, 10] for i in range(1, 121)]
    parsed = parse_upload("produto", workbook_bytes("produto", rows))
    result = import_rows(db, actor(), "produto", parsed)
    assert result["inseridos"] == 120
    assert db.query(ProdutoModel).count() == 120
    query = db.query(ProdutoModel).order_by(ProdutoModel.nome)
    assert query.count() == 120
    assert len(query.offset(0).limit(50).all()) == 50
    assert len(query.offset(50).limit(50).all()) == 50
    assert len(query.offset(100).limit(50).all()) == 20


def test_invalid_row_rejects_entire_excel_before_commit(db):
    rows = [
        ["003", "Produto valido", "Teste", "Casa", 15, None, 10],
        ["003", "X", "Nome muito curto", "Casa", 15, None, 10],
    ]
    with pytest.raises(HTTPException) as ex:
        parse_upload("produto", workbook_bytes("produto", rows))
    assert ex.value.status_code == 422
    assert db.query(ProdutoModel).count() == 0


def test_invalid_seller_rolls_back(db):
    parsed = parse_upload("produto", workbook_bytes("produto", [
        ["999", "Produto de outro", "Teste", "Casa", 15, None, 10],
    ]))
    with pytest.raises(HTTPException) as ex:
        import_rows(db, actor(), "produto", parsed)
    assert ex.value.status_code == 400
    assert db.query(ProdutoModel).count() == 0


def test_excel_formula_not_accepted():
    with pytest.raises(HTTPException) as ex:
        parse_upload("produto", workbook_bytes("produto", [
            ["003", "=HYPERLINK(\"https://example.org\")", "Teste", "Casa", 15, None, 10],
        ]))
    assert ex.value.status_code == 422


def test_federal_validates_weekday_and_brasilia_time():
    from pydantic import ValidationError
    from app.schema.extracao_schema import ExtracaoCreate
    valid = ExtracaoCreate.model_validate({
        "modalidade": "FED",
        "data_extracao": "2027-01-06T20:00:00-03:00",
    })
    assert valid.data_extracao.hour == 23
    for value in ("2027-01-09T20:00:00-03:00", "2027-01-06T19:59:00-03:00"):
        with pytest.raises(ValidationError):
            ExtracaoCreate.model_validate({"modalidade": "FED", "data_extracao": value})


def test_bulk_extracao_rolls_back_duplicate(db):
    from app.model.resultado_model import ExtracaoModel
    data = [
        ["FED", "2027-01-06T20:00:00-03:00", "America/Sao_Paulo"],
        ["FED", "2027-01-06T20:00:00-03:00", "America/Sao_Paulo"],
    ]
    parsed = parse_upload("extracao", workbook_bytes("extracao", data))
    with pytest.raises(HTTPException) as exc:
        import_rows(db, actor(), "extracao", parsed)
    assert exc.value.status_code == 409
    assert db.query(ExtracaoModel).count() == 0
