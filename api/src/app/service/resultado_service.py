"""Corte das extracoes, reprogramacao auditada e simulacoes sem publicacao."""
import json

from fastapi import HTTPException
from sqlalchemy import and_, func, or_

from app.data.base_data import utc_now
from app.model.apuracao_model import (
    ApuracaoSimuladaModel, ApuracaoSimuladaPosicaoModel, RifaExtracaoHistoricoModel,
)
from app.model.resultado_model import ExtracaoModel, RifaPremioModel
from app.model.rifa_model import BilheteModel, RifaModel
from app.service.apuracao_calculo import apurar_posicoes


class ResultadoService:
    @staticmethod
    def _eventos(db, id_rifa):
        return db.query(RifaExtracaoHistoricoModel).filter(
            RifaExtracaoHistoricoModel.id_rifa == id_rifa,
            RifaExtracaoHistoricoModel.fl_delete == "F",
        ).order_by(RifaExtracaoHistoricoModel.data_operacao).all()

    @staticmethod
    def historico(db, actor, id_rifa):
        from app.service.rifa_service import RifaService
        RifaService._get(db, id_rifa, actor)
        return ResultadoService._eventos(db, id_rifa)

    @staticmethod
    def _prox_extracao(db, anterior, now):
        return db.query(ExtracaoModel).filter(
            ExtracaoModel.modalidade == anterior.modalidade,
            ExtracaoModel.fl_delete == "F",
            ExtracaoModel.status == "PROGRAMADA",
            ExtracaoModel.data_extracao > now,
            ExtracaoModel.data_extracao > anterior.data_extracao,
        ).order_by(ExtracaoModel.data_extracao, ExtracaoModel.id).first()

    @staticmethod
    def vincular_proxima_extracao(db, actor, id_rifa, id_extracao):
        """Vincula explicitamente a proxima ocorrencia, apos o corte sem premio.

        Nao muda prazo de venda e nao permite escolher uma modalidade ou
        ocorrencia posterior arbitraria. Historico ja aberto recebe a
        extracao nova sem duplicar o evento.
        """
        from app.core.constants import SeedConstants
        if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
            raise HTTPException(403, "Somente Admin pode vincular extracoes")
        try:
            rifa = db.query(RifaModel).filter(
                RifaModel.id == id_rifa,
                RifaModel.fl_delete == "F",
            ).with_for_update().first()
            if rifa is None:
                raise HTTPException(404, "Rifa nao encontrada")
            if rifa.status != "ATIVA" or rifa.apuracao_status != "AGUARDANDO_CALENDARIO":
                raise HTTPException(409, "Rifa nao esta aguardando calendario")
            anterior = db.query(ExtracaoModel).filter(
                ExtracaoModel.id == rifa.id_extracao,
                ExtracaoModel.fl_delete == "F",
            ).first()
            if anterior is None:
                raise HTTPException(409, "Extracao anterior nao encontrada")
            now = utc_now()
            proxima = ResultadoService._prox_extracao(db, anterior, now)
            if proxima is None:
                raise HTTPException(409, "Nao existe proxima extracao futura da mesma modalidade")
            if proxima.id != id_extracao:
                raise HTTPException(409, "Escolha a proxima extracao cronologica da mesma modalidade")
            evento = db.query(RifaExtracaoHistoricoModel).filter(
                RifaExtracaoHistoricoModel.id_rifa == rifa.id,
                RifaExtracaoHistoricoModel.id_extracao_anterior == anterior.id,
                RifaExtracaoHistoricoModel.fl_delete == "F",
            ).with_for_update().first()
            if evento and evento.id_extracao_nova is not None:
                raise HTTPException(409, "Rifa ja reprogramada para esta extracao")
            if evento is None:
                evento = RifaExtracaoHistoricoModel(
                    id_rifa=rifa.id, id_extracao_anterior=anterior.id,
                    id_extracao_nova=proxima.id,
                    instante_corte=anterior.data_extracao,
                    data_operacao=now, motivo="BILHETES_PENDENTES",
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
                db.add(evento)
            else:
                evento.id_extracao_nova = proxima.id
                evento.dt_modificacao = now
                evento.usr_modificacao = actor.id
            rifa.id_extracao = proxima.id
            rifa.apuracao_status = "AGUARDANDO_CORTE"
            rifa.dt_modificacao = now
            rifa.usr_modificacao = actor.id
            # Prazo comercial fica inalterado: apenas o endpoint explicito
            # de prorrogacao pode voltar a abrir o periodo de vendas.
            db.commit()
            db.refresh(rifa)
            return rifa
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def processar_cortes(db, now=None, max_rifas=100):
        """Job idempotente. Bloqueio da Rifa serializa vendas e reprogramacoes.

        Nao altera o encerramento comercial, nao escolhe resultados conhecidos
        e nao depende de disponibilidade de fonte externa.
        """
        now = now or utc_now()
        rows = db.query(RifaModel.id).join(
            ExtracaoModel, ExtracaoModel.id == RifaModel.id_extracao
        ).filter(
            RifaModel.fl_delete == "F",
            RifaModel.status.in_(("ATIVA", "ENCERRADA")),
            or_(
                and_(
                    RifaModel.apuracao_status.in_(("AGUARDANDO_CORTE", "AGUARDANDO_CALENDARIO")),
                    or_(ExtracaoModel.data_extracao <= now,
                        ExtracaoModel.status == "CANCELADA",
                        RifaModel.apuracao_status == "AGUARDANDO_CALENDARIO"),
                ),
                and_(RifaModel.apuracao_status == "AGUARDANDO_RESULTADO",
                     ExtracaoModel.status == "CANCELADA"),
            ),
        ).order_by(ExtracaoModel.data_extracao, RifaModel.id).limit(max_rifas).all()
        summary = {"avaliadas": 0, "elegiveis": 0, "reprogramadas": 0, "aguardando_calendario": 0}
        for (id_rifa,) in rows:
            try:
                rifa = db.query(RifaModel).filter(
                    RifaModel.id == id_rifa, RifaModel.fl_delete == "F"
                ).with_for_update().first()
                if rifa is None or rifa.apuracao_status not in ("AGUARDANDO_CORTE", "AGUARDANDO_CALENDARIO", "AGUARDANDO_RESULTADO"):
                    db.rollback()
                    continue
                ext = db.query(ExtracaoModel).filter(ExtracaoModel.id == rifa.id_extracao).first()
                if not ext:
                    db.rollback()
                    continue
                if ext.status != "CANCELADA" and rifa.apuracao_status == "AGUARDANDO_RESULTADO":
                    db.rollback()
                    continue
                if ext.status != "CANCELADA" and ext.data_extracao > now and rifa.apuracao_status != "AGUARDANDO_CALENDARIO":
                    db.rollback()
                    continue
                summary["avaliadas"] += 1
                vendidos = db.query(func.count(BilheteModel.id)).filter(
                    BilheteModel.id_rifa == rifa.id,
                    BilheteModel.fl_delete == "F",
                    BilheteModel.status == "VENDIDO",
                    BilheteModel.vendido_em < ext.data_extracao,
                ).scalar() or 0
                if ext.status != "CANCELADA" and vendidos == rifa.quantidade_bilhetes:
                    rifa.apuracao_status = "AGUARDANDO_RESULTADO"
                    summary["elegiveis"] += 1
                else:
                    history = db.query(RifaExtracaoHistoricoModel).filter(
                        RifaExtracaoHistoricoModel.id_rifa == rifa.id,
                        RifaExtracaoHistoricoModel.id_extracao_anterior == ext.id,
                    ).with_for_update().first()
                    if history and history.id_extracao_nova is not None:
                        db.rollback()
                        continue
                    proxima = ResultadoService._prox_extracao(db, ext, now)
                    if history is None:
                        history = RifaExtracaoHistoricoModel(
                            id_rifa=rifa.id, id_extracao_anterior=ext.id,
                            id_extracao_nova=proxima.id if proxima else None,
                            instante_corte=ext.data_extracao,
                            data_operacao=now,
                            motivo="EXTRACAO_CANCELADA" if ext.status == "CANCELADA" else "BILHETES_PENDENTES",
                            usr_inclusao="SISTEMA", usr_modificacao="SISTEMA",
                        )
                        db.add(history)
                    elif proxima:
                        history.id_extracao_nova = proxima.id
                        history.data_operacao = now
                        history.dt_modificacao = now
                    if proxima:
                        rifa.id_extracao = proxima.id
                        rifa.apuracao_status = "AGUARDANDO_CORTE"
                        summary["reprogramadas"] += 1
                    else:
                        rifa.apuracao_status = "AGUARDANDO_CALENDARIO"
                        summary["aguardando_calendario"] += 1
                rifa.dt_modificacao = now
                rifa.usr_modificacao = "SISTEMA"
                db.commit()
            except Exception:
                db.rollback()
                raise
        return summary

    @staticmethod
    def simular(db, actor, id_rifa, milhares):
        """Uso exclusivo de homologacao pelo Admin; nao altera status ou entregas."""
        from app.core.constants import SeedConstants
        if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID:
            raise HTTPException(403, "Somente Admin pode executar simulacoes")
        try:
            rifa = db.query(RifaModel).filter(
                RifaModel.id == id_rifa, RifaModel.fl_delete == "F",
            ).with_for_update().first()
            if not rifa or not rifa.id_extracao:
                raise HTTPException(404, "Rifa com extracao nao encontrada")
            if rifa.apuracao_status != "AGUARDANDO_RESULTADO":
                raise HTTPException(409, "Rifa sem elegibilidade confirmada no corte")
            extracao = db.query(ExtracaoModel).filter(ExtracaoModel.id == rifa.id_extracao).first()
            if not extracao or extracao.data_extracao > utc_now() or extracao.status == "CANCELADA":
                raise HTTPException(409, "Extracao ainda nao realizada ou cancelada")
            if db.query(ApuracaoSimuladaModel.id).filter(
                ApuracaoSimuladaModel.id_rifa == rifa.id,
                ApuracaoSimuladaModel.id_extracao == extracao.id,
            ).first():
                raise HTTPException(409, "Simulacao desta Rifa e extracao ja registrada")
            calculadas = apurar_posicoes(milhares, rifa.quantidade_bilhetes, rifa.quantidade_premiacoes)
            premios = db.query(RifaPremioModel).filter(
                RifaPremioModel.id_rifa == rifa.id,
                RifaPremioModel.fl_delete == "F",
            ).order_by(RifaPremioModel.posicao).all()
            if [p.posicao for p in premios] != list(range(1, rifa.quantidade_premiacoes + 1)):
                raise HTTPException(409, "Premiacoes incompletas")
            numbers = [c["numero_bilhete"] for c in calculadas]
            tickets = db.query(BilheteModel).filter(
                BilheteModel.id_rifa == rifa.id, BilheteModel.numero.in_(numbers),
                BilheteModel.status == "VENDIDO", BilheteModel.fl_delete == "F",
                BilheteModel.vendido_em < extracao.data_extracao,
            ).all()
            by_number = {t.numero: t for t in tickets}
            if len(by_number) != len(set(numbers)) or any(not by_number[n].id_comprador for n in numbers):
                raise HTTPException(409, "Bilhete contemplado nao encontrado entre vendas confirmadas")
            header = ApuracaoSimuladaModel(
                id_rifa=rifa.id, id_extracao=extracao.id, status="SIMULADO",
                milhares_json=json.dumps(milhares), simulada_em=utc_now(),
                usuario_responsavel=actor.id,
                usr_inclusao=actor.id, usr_modificacao=actor.id,
            )
            db.add(header)
            db.flush()
            for item, premio in zip(calculadas, premios):
                ticket = by_number[item["numero_bilhete"]]
                db.add(ApuracaoSimuladaPosicaoModel(
                    id_apuracao=header.id, posicao=item["posicao"],
                    milhar=item["milhar"], numero_bilhete=ticket.numero,
                    id_bilhete=ticket.id, id_comprador=ticket.id_comprador,
                    id_rifa_premio=premio.id,
                    usr_inclusao=actor.id, usr_modificacao=actor.id,
                ))
            db.commit()
            return ResultadoService.detalhe_simulacao(db, actor, id_rifa)
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def detalhe_simulacao(db, actor, id_rifa):
        from app.service.rifa_service import RifaService
        RifaService._get(db, id_rifa, actor)
        header = db.query(ApuracaoSimuladaModel).filter(
            ApuracaoSimuladaModel.id_rifa == id_rifa,
            ApuracaoSimuladaModel.fl_delete == "F",
        ).order_by(ApuracaoSimuladaModel.simulada_em.desc()).first()
        if not header:
            return None
        rows = db.query(ApuracaoSimuladaPosicaoModel).filter(
            ApuracaoSimuladaPosicaoModel.id_apuracao == header.id,
            ApuracaoSimuladaPosicaoModel.fl_delete == "F",
        ).order_by(ApuracaoSimuladaPosicaoModel.posicao).all()
        return {
            "id": header.id, "id_rifa": header.id_rifa,
            "id_extracao": header.id_extracao, "status": "SIMULADO",
            "simulada_em": header.simulada_em,
            "posicoes": [
                {"posicao": x.posicao, "milhar": x.milhar,
                 "numero_bilhete": x.numero_bilhete, "id_comprador": x.id_comprador,
                 "id_rifa_premio": x.id_rifa_premio}
                for x in rows
            ],
        }
