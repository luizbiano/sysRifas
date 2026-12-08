"""Importacao e template Excel administrados pelo backend (sem SQL arbitrario).

Toda planilha e validada antes de gravar; qualquer falha provoca rollback
integral. Operacao intencionalmente INSERT-only, limitada a 500 linhas.
"""
import json
from collections import defaultdict
from datetime import datetime, timezone
from io import BytesIO

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.data.perfil_data import PerfilData
from app.data.usuario_data import UsuarioData
from app.model.perfil_model import PerfilModel
from app.model.usuario_model import UsuarioModel
from app.model.produto_model import ProdutoModel
from app.model.premio_model import PremioModel
from app.model.resultado_model import ExtracaoModel
from app.model.resultado_digitado_model import ResultadoDigitadoModel
from app.schema.extracao_schema import ExtracaoCreate
from app.schema.resultado_digitado_schema import ResultadoDigitadoCreate
from app.schema.rifa_schema import RifaCreate
from app.service.rifa_service import RifaService
from app.data.base_data import utc_now
from app.schema.perfil_schema import PerfilCreate
from app.schema.usuario_schema import UsuarioCreate
from app.schema.produto_schema import ProdutoCreate
from app.schema.premio_schema import PremioCreate
from app.service.usuario_service import UsuarioService
from app.service.catalogo_access import resolve_owner

MAX_ROWS = 500
MAX_BYTES = 2 * 1024 * 1024

SCHEMAS = {
    "perfil": (PerfilCreate, ["descricao"]),
    "usuario": (UsuarioCreate, ["nome", "dt_nascimento", "email", "telefone", "senha", "id_perfil"]),
    "produto": (ProdutoCreate, ["id_vendedor", "nome", "descricao", "categoria", "valor_referencia", "imagem_url", "estoque_inicial"]),
    "premio": (PremioCreate, ["id_vendedor", "id_produto", "titulo", "descricao", "valor_estimado", "quantidade"]),
    "extracao": (ExtracaoCreate, ["modalidade", "data_extracao", "timezone"]),
    "resultado": (ResultadoDigitadoCreate, ["id_extracao", "milhar_1", "milhar_2", "milhar_3", "milhar_4", "milhar_5", "milhar_6", "milhar_7"]),
    "rifa": (RifaCreate, ["id_vendedor", "id_premio", "id_extracao", "titulo", "descricao", "quantidade_bilhetes", "valor_bilhete", "data_encerramento", "reserva_minutos"]),
}

def check_entity(entity):
    if entity not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Tabela nao suportada pela carga massiva")
    return SCHEMAS[entity]


def build_template(entity):
    _, columns = check_entity(entity)
    book = Workbook()
    sheet = book.active
    sheet.title = entity.capitalize()
    for index, column in enumerate(columns, start=1):
        cell = sheet.cell(1, index, column)
        cell.font = Font(bold=True, color="F5E900")
        cell.fill = PatternFill("solid", fgColor="252C25")
        cell.alignment = Alignment(horizontal="left")
        sheet.column_dimensions[cell.column_letter].width = min(40, max(19, len(column) + 5))
    sheet.freeze_panes = "A2"
    instructions = book.create_sheet("Instrucoes")
    notes = [
        ("ENTIDADE", entity),
        ("MODELO", "Preencha a aba inicial a partir da linha 2."),
        ("CABECALHOS", "Nao alterar o nome nem a ordem das colunas."),
        ("OPERACAO", "Somente inclusao. Registros existentes nao sao editados."),
        ("LIMITE", f"{MAX_ROWS} linhas e 2 MB por arquivo."),
        ("SEGURANCA", "Uma linha invalida cancela toda a importacao."),
        ("ID VENDEDOR", "Obrigatorio nas entidades Produto e Premio."),
        ("DATAS", "Usar AAAA-MM-DD no cadastro de Usuario."),
        ("SENHAS", "Evite armazenar senhas permanentes em planilhas; use senhas temporarias."),
        ("EXTRACAO", "Datas no formato ISO 8601 com fuso, exemplo 2026-12-09T20:00:00-03:00."),
        ("RESULTADO", "Informe 5 a 7 milhares de 4 digitos, com zeros a esquerda. Sem apuracao automatica."),
        ("RIFA", "Importa rascunhos, uma premiacao principal por linha. IDs devem existir; nao publica ou vende bilhetes."),
    ]
    for i, (key, value) in enumerate(notes, start=1):
        instructions.cell(i, 1, key).font = Font(bold=True, color="286b24")
        instructions.cell(i, 2, value)
    instructions.column_dimensions["A"].width = 22
    instructions.column_dimensions["B"].width = 77
    # Cada template traz uma linha demonstrativa apenas na aba de instrucoes.
    # A primeira aba permanece vazia para evitar importar dados ficticios.
    examples = {
        "perfil": ["Vendedor Exemplo"],
        "usuario": ["Maria Silva", "1990-05-15", "maria.exemplo@dominio.test",
                    "11999999999", "SenhaTemporaria123!", "002"],
        "produto": ["003", "Fone Bluetooth", "Fone sem fio", "Eletronicos",
                    149.90, "https://example.org/fone.jpg", 10],
        "premio": ["003", 1, "Fone Bluetooth", "Premio principal",
                   149.90, 1],
        "extracao": ["FED", "2027-01-06T20:00:00-03:00", "America/Sao_Paulo"],
        "resultado": [1, "0001", "0123", "4567", "0009", "1111", None, None],
        "rifa": ["003", 1, 1, "Rifa Fone Bluetooth", "Exemplo de rifa",
                 100, 5.00, "2027-01-05T18:00:00-03:00", 15],
    }
    example_row = len(notes) + 3
    instructions.cell(example_row, 1, "EXEMPLO DE PREENCHIMENTO").font = Font(
        bold=True, color="286b24"
    )
    instructions.cell(
        example_row + 1, 1,
        "Dados ficticios: substitua IDs, datas e demais valores pelos dados reais. "
        "Somente a primeira aba e importada.",
    )
    for index, column in enumerate(columns, start=1):
        cell = instructions.cell(example_row + 3, index, column)
        cell.font = Font(bold=True, color="F5E900")
        cell.fill = PatternFill("solid", fgColor="252C25")
        instructions.column_dimensions[cell.column_letter].width = min(
            38, max(19, len(column) + 5)
        )
        example = instructions.cell(example_row + 4, index, examples[entity][index - 1])
        example.number_format = "@" if column in (
            "telefone", "milhar_1", "milhar_2", "milhar_3", "milhar_4",
            "milhar_5", "milhar_6", "milhar_7",
        ) else "General"
    instructions.freeze_panes = f"A{example_row + 4}"
    stream = BytesIO()
    book.save(stream)
    stream.seek(0)
    return stream


def normalize(cell):
    if cell is None:
        return None
    if isinstance(cell, str):
        val = cell.strip()
        if not val:
            return None
        if val.startswith("="):
            raise ValueError("Formulas nao sao permitidas na carga")
        return val
    if isinstance(cell, datetime):
        return cell.date()
    return cell


def parse_upload(entity, file_bytes):
    schema, columns = check_entity(entity)
    if not file_bytes or len(file_bytes) > MAX_BYTES:
        raise HTTPException(413, f"Arquivo vazio ou maior que {MAX_BYTES // (1024*1024)} MB")
    try:
        book = load_workbook(BytesIO(file_bytes), read_only=True, data_only=False, keep_links=False)
    except Exception as exc:
        raise HTTPException(422, "Arquivo Excel invalido ou corrompido") from exc
    try:
        sheet = book.worksheets[0]
        # Evita percorrer planilhas artificiais com milhoes de linhas vazias.
        if sheet.max_row and sheet.max_row > MAX_ROWS + 1:
            raise HTTPException(422, f"Planilha excede {MAX_ROWS} linhas (incluindo linhas vazias formatadas)")
        iterator = sheet.iter_rows(values_only=True)
        header = next(iterator, None)
        actual = [str(x).strip() if x is not None else "" for x in (header or ())]
        if actual != columns:
            raise HTTPException(422, {
                "message": "Colunas nao conferem com o template oficial",
                "expected": columns,
                "received": actual,
            })
        rows = []
        errors = []
        for line, values in enumerate(iterator, start=2):
            if all(v is None or str(v).strip() == "" for v in values):
                continue
            if len(rows) >= MAX_ROWS:
                raise HTTPException(422, f"Limite de {MAX_ROWS} linhas por arquivo excedido")
            try:
                normalized = {column: normalize(value) for column, value in zip(columns, values)}
                # None: campos opcionais assumem default do schema; obrigatorios
                # sao rejeitados pelo Pydantic.
                payload = {k: v for k, v in normalized.items() if v is not None}
                if entity == "resultado":
                    milhares = [payload.get(f"milhar_{i}") for i in range(1, 8)]
                    preenchidas = [v is not None for v in milhares]
                    if not all(preenchidas[:5]) or preenchidas != sorted(preenchidas, reverse=True):
                        raise ValueError("Informe 5 a 7 milhares consecutivas")
                    payload = {
                        "id_extracao": payload.get("id_extracao"),
                        "linhas": [{"posicao": i, "milhar": str(v).zfill(4)}
                                   for i, v in enumerate(milhares, 1) if v is not None],
                    }
                elif entity == "rifa":
                    payload["quantidade_premiacoes"] = 1
                    payload["premiacoes"] = [{"posicao": 1, "id_premio": payload.get("id_premio")}]
                row = schema.model_validate(payload)
                rows.append((line, row))
            except ValidationError as exc:
                # Nunca ecoar input_value: senhas de Usuario podem estar na planilha.
                details = "; ".join(
                    f"{'.'.join(map(str, item.get('loc', [])))}: {item['msg']}"
                    for item in exc.errors()
                )
                errors.append({"linha": line, "erro": details[:250]})
            except ValueError as exc:
                errors.append({"linha": line, "erro": str(exc)[:250]})
        if errors:
            raise HTTPException(422, {"message": "Falha na validacao da planilha; nada foi gravado", "errors": errors[:30]})
        if not rows:
            raise HTTPException(422, "Nenhuma linha preenchida encontrada")
        return rows
    finally:
        book.close()


def import_rows(db, actor, entity, parsed_rows):
    """Transacao atomica e validacao de regras de negocio."""
    created = 0
    try:
        # Verificacoes antes de qualquer INSERT.
        if entity == "usuario":
            emails = [str(r.email).strip().lower() for _, r in parsed_rows]
            if len(set(emails)) != len(emails):
                raise HTTPException(422, "Ha e-mails duplicados na planilha")
            existing = db.query(UsuarioModel.email).filter(UsuarioModel.email.in_(emails)).first()
            if existing:
                raise HTTPException(409, f"E-mail ja cadastrado: {existing[0]}")
            for line, row in parsed_rows:
                UsuarioService._validate_role(db, row.id_perfil)
        elif entity in ("produto", "premio", "rifa"):
            owners = {row.id_vendedor for _, row in parsed_rows}
            for owner in owners:
                resolve_owner(db, actor, owner)

        if entity == "premio":
            demands = defaultdict(int)
            for line, row in parsed_rows:
                demands[(row.id_produto, row.id_vendedor)] += row.quantidade
            for (pid, owner), qty in sorted(demands.items()):
                product = db.query(ProdutoModel).filter(
                    ProdutoModel.id == pid, ProdutoModel.fl_delete == "F",
                ).with_for_update().first()
                if product is None or product.id_vendedor != owner:
                    raise HTTPException(422, f"Produto inexistente ou de outro vendedor: {pid}")
                if product.estoque_disponivel < qty:
                    raise HTTPException(409, f"Estoque insuficiente no produto {pid}")
                product.estoque_disponivel -= qty
                product.usr_modificacao = actor.id
                product.dt_modificacao = datetime.utcnow()

        for line, row in parsed_rows:
            data = row.model_dump()
            if entity == "perfil":
                obj = PerfilModel(
                    id=PerfilData.get_next_id(db),
                    descricao=row.descricao,
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
            elif entity == "usuario":
                obj = UsuarioModel(
                    id=UsuarioData.get_next_id(db),
                    nome=row.nome, dt_nascimento=row.dt_nascimento,
                    email=str(row.email).strip().lower(), telefone=row.telefone,
                    senha=hash_password(row.senha), alterar_senha="T",
                    id_perfil=row.id_perfil,
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
            elif entity == "produto":
                obj = ProdutoModel(
                    **{k: v for k, v in data.items() if k not in ("estoque_inicial",)},
                    estoque_total=row.estoque_inicial,
                    estoque_disponivel=row.estoque_inicial,
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
            elif entity == "premio":
                obj = PremioModel(
                    **data, status="DISPONIVEL",
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
            elif entity == "extracao":
                if row.data_extracao <= utc_now():
                    raise HTTPException(422, f"Linha {line}: extração deve ser futura")
                obj = ExtracaoModel(
                    **data, status="PROGRAMADA",
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
            elif entity == "resultado":
                extraction = db.query(ExtracaoModel).filter(
                    ExtracaoModel.id == row.id_extracao,
                    ExtracaoModel.fl_delete == "F",
                ).with_for_update().first()
                if not extraction:
                    raise HTTPException(422, f"Linha {line}: extração inexistente")
                if extraction.data_extracao > utc_now():
                    raise HTTPException(409, f"Linha {line}: extração ainda não ocorreu")
                obj = ResultadoDigitadoModel(
                    id_extracao=extraction.id, chave_amostra=None,
                    modalidade=extraction.modalidade,
                    data_referencia=extraction.data_extracao.date(),
                    data_extracao=extraction.data_extracao,
                    linhas_json=json.dumps([x.model_dump() for x in row.linhas]),
                    origem="MANUAL_TESTE", estado="TESTE", cadastrado_por=actor.id,
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
            elif entity == "rifa":
                # A mesma validacao de negocio do cadastro unitario, sem commit parcial.
                RifaService.create(db, actor, row, commit=False)
                created += 1
                continue
            db.add(obj)
            db.flush()
            created += 1
        db.commit()
        return {"entidade": entity, "inseridos": created, "total_linhas": len(parsed_rows), "message": f"{created} registros incluidos com sucesso"}
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Conflito de integridade; nenhuma linha foi gravada") from exc
    except Exception:
        db.rollback()
        raise
