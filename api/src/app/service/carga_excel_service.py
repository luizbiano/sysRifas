"""Importacao e template Excel administrados pelo backend (sem SQL arbitrario).

Toda planilha e validada antes de gravar; qualquer falha provoca rollback
integral. Operacao intencionalmente INSERT-only, limitada a 500 linhas.
"""
from collections import defaultdict
from datetime import datetime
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
    ]
    for i, (key, value) in enumerate(notes, start=1):
        instructions.cell(i, 1, key).font = Font(bold=True, color="286b24")
        instructions.cell(i, 2, value)
    instructions.column_dimensions["A"].width = 22
    instructions.column_dimensions["B"].width = 77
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
                row = schema.model_validate({k: v for k, v in normalized.items() if v is not None})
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
        elif entity in ("produto", "premio"):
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
            else:
                obj = PremioModel(
                    **data, status="DISPONIVEL",
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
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
