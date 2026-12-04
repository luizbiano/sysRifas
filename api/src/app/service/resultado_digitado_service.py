"""Recepcao manual de resultados de teste e importacao de amostra fotografada.

Nao marca extracao como CONCLUIDA, nao altera Rifa, nao publica ganhadores
e nao substitui futura conciliacao entre duas fontes independentes.
"""
import json
from datetime import date
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.core.constants import SeedConstants
from app.data.base_data import utc_now
from app.model.resultado_digitado_model import ResultadoDigitadoModel
from app.model.resultado_model import ExtracaoModel
from app.schema.resultado_digitado_schema import LinhaResultado

# Transcricao da imagem fornecida para 04/12/2026. Somente tres modalidades
# com numeros preenchidos. As colunas de zero nao foram interpretadas
# como resultados; a imagem nao informa horario de cada modalidade.
AMOSTRA_20261204 = {
    "PPT": ["8834-9", "2979-20", "2386-22", "1212-3", "9321-6", "4732-8", "316-4"],
    "PTM": ["4470-18", "9917-5", "1185-22", "0823-6", "3990-23", "0385-22", "328-7"],
    "PT": ["1695-24", "4106-2", "0085-22", "2330-8", "6271-18", "4487-22", "959-15"],
}


def _serialize(row):
    return {
        "id": row.id,
        "id_extracao": row.id_extracao,
        "modalidade": row.modalidade,
        "data_referencia": row.data_referencia,
        "data_extracao": row.data_extracao,
        "origem": row.origem,
        "estado": row.estado,
        "linhas": json.loads(row.linhas_json),
    }


def _admin(actor):
    if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
        raise HTTPException(403, "Somente Administrador pode gerenciar resultados")


class ResultadoDigitadoService:
    @staticmethod
    def listar(db, actor):
        _admin(actor)
        rows = db.query(ResultadoDigitadoModel).filter(
            ResultadoDigitadoModel.fl_delete == "F",
        ).order_by(ResultadoDigitadoModel.data_referencia.desc(),
                   ResultadoDigitadoModel.modalidade,
                   ResultadoDigitadoModel.dt_inclusao.desc()).limit(500).all()
        return [_serialize(row) for row in rows]

    @staticmethod
    def registrar(db, actor, payload):
        _admin(actor)
        extracao = db.query(ExtracaoModel).filter(
            ExtracaoModel.id == payload.id_extracao,
            ExtracaoModel.fl_delete == "F",
        ).with_for_update().first()
        if not extracao:
            raise HTTPException(404, "Extração não encontrada")
        # Nao permitir lancar numeros antes da hora de corte.
        if extracao.data_extracao > utc_now():
            raise HTTPException(409, "A extração ainda não atingiu o horário programado")
        existing = db.query(ResultadoDigitadoModel).filter(
            ResultadoDigitadoModel.id_extracao == extracao.id,
        ).first()
        if existing:
            raise HTTPException(409, "Já existe resultado de teste para esta extração")
        row = ResultadoDigitadoModel(
            id_extracao=extracao.id, chave_amostra=None,
            modalidade=extracao.modalidade,
            data_referencia=extracao.data_extracao.date(),
            data_extracao=extracao.data_extracao,
            linhas_json=json.dumps([x.model_dump() for x in payload.linhas]),
            origem="MANUAL_TESTE", estado="TESTE", cadastrado_por=actor.id,
            usr_inclusao=actor.id, usr_modificacao=actor.id,
        )
        try:
            db.add(row)
            db.commit()
            db.refresh(row)
            return _serialize(row)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Resultado já cadastrado para esta extração")

    @staticmethod
    def importar_amostra(db, actor):
        """Amostra sem hora de extracao: nao associa automaticamente a Rifas."""
        _admin(actor)
        rows = []
        for modalidade, values in AMOSTRA_20261204.items():
            key = f"IMAGEM-2026-12-04-{modalidade}"
            row = db.query(ResultadoDigitadoModel).filter(
                ResultadoDigitadoModel.chave_amostra == key,
            ).first()
            if row is not None:
                rows.append(_serialize(row))
                continue
            lines = []
            for position, text in enumerate(values, 1):
                milhar, group = text.split("-")
                lines.append(LinhaResultado(
                    posicao=position, milhar=milhar.zfill(4),
                    grupo=int(group), texto_origem=text,
                ).model_dump())
            row = ResultadoDigitadoModel(
                chave_amostra=key, id_extracao=None, modalidade=modalidade,
                data_referencia=date(2026, 12, 4), data_extracao=None,
                linhas_json=json.dumps(lines), origem="AMOSTRA", estado="TESTE",
                cadastrado_por=actor.id, usr_inclusao=actor.id,
                usr_modificacao=actor.id,
            )
            db.add(row)
            rows.append(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Conflito de importação; atualize a listagem")
        return [_serialize(x) for x in rows]
