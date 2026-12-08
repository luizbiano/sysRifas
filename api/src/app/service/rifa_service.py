import json
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException

from app.core.constants import SeedConstants
from app.data.base_data import utc_now
from app.data.rifa_data import RifaData
from app.data.usuario_data import UsuarioData
from app.model.premio_model import PremioModel
from app.model.rifa_model import BilheteModel, ReservaModel, RifaModel, RifaProrrogacaoModel
from app.model.resultado_model import ExtracaoModel, RifaPremioModel
from app.service.catalogo_access import require_owner, resolve_owner


class RifaService:
    @staticmethod
    def _is_admin(actor):
        return actor.id_perfil == SeedConstants.ADMIN.PERFIL_ID

    @staticmethod
    def _manage(actor, rifa):
        require_owner(actor, rifa)

    @staticmethod
    def _view(actor, rifa):
        if actor.id_perfil == SeedConstants.COMPRADOR.PERFIL_ID:
            if rifa.status not in ("ATIVA", "ENCERRADA"):
                raise HTTPException(404, "Rifa nao encontrada")
        else:
            RifaService._manage(actor, rifa)

    @staticmethod
    def _get(db, id, actor, write=False):
        rifa = RifaData.get(db, id, lock=write)
        if rifa is None:
            raise HTTPException(404, "Rifa nao encontrada")
        RifaService._view(actor, rifa)
        return rifa

    @staticmethod
    def _open(rifa, now):
        if rifa.status != "ATIVA" or (rifa.data_inicio and rifa.data_inicio > now) or not rifa.data_encerramento or rifa.data_encerramento <= now:
            raise HTTPException(409, "Rifa nao esta aberta para vendas e reservas")

    @staticmethod
    def page(db, actor, offset, limit):
        return RifaData.page(db, actor, offset, limit)

    @staticmethod
    def get(db, actor, id):
        return RifaService._get(db, id, actor)

    @staticmethod
    def create(db, actor, data, commit=True):
        owner = resolve_owner(db, actor, data.id_vendedor)
        try:
            if data.id_extracao is not None:
                extracao = db.query(ExtracaoModel).filter(
                    ExtracaoModel.id == data.id_extracao,
                    ExtracaoModel.fl_delete == "F",
                    ExtracaoModel.status == "PROGRAMADA",
                ).first()
                if not extracao or extracao.data_extracao <= utc_now():
                    raise HTTPException(409, "Selecione uma extracao futura e programada")
                if not data.data_encerramento or data.data_encerramento > extracao.data_extracao:
                    raise HTTPException(409, "Encerramento comercial deve ocorrer ate o horario da extracao")
                ids = sorted(set(item.id_premio for item in data.premiacoes))
                premios = db.query(PremioModel).filter(
                    PremioModel.id.in_(ids), PremioModel.fl_delete == "F",
                ).order_by(PremioModel.id).with_for_update().all()
                if len(premios) != len(ids) or any(p.id_vendedor != owner for p in premios):
                    raise HTTPException(404, "Premio nao encontrado para vendedor")
                for p in premios:
                    if p.status == "UTILIZADO" or RifaData.legacy_prize_is_linked(db, p.id):
                        raise HTTPException(409, "Premio indisponivel")
                    required = sum(item.id_premio == p.id for item in data.premiacoes)
                    # Estoque ja foi debitado do Produto ao cadastrar o Premio.
                    # Aqui verificamos saldo dentro das unidades do Premio.
                    if p.quantidade - p.quantidade_reservada_rifas < required:
                        raise HTTPException(409, "Quantidade insuficiente de unidades do premio")
                rifa = RifaModel(
                    **data.model_dump(exclude={"id_vendedor", "premiacoes"}),
                    id_vendedor=owner, codigo="R-" + uuid4().hex[:12].upper(),
                    status="RASCUNHO", usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
                db.add(rifa)
                db.flush()
                for item in data.premiacoes:
                    db.add(RifaPremioModel(
                        id_rifa=rifa.id, posicao=item.posicao,
                        id_premio=item.id_premio, quantidade_reservada=0,
                        usr_inclusao=actor.id, usr_modificacao=actor.id,
                    ))
                # A reserva sera feita no publish, nao no rascunho.
            else:
                # Compatibilidade com cadastros historicos de uma premiacao.
                prize = db.query(PremioModel).filter(
                    PremioModel.id == data.id_premio, PremioModel.fl_delete == "F",
                ).with_for_update().first()
                if not prize or prize.id_vendedor != owner:
                    raise HTTPException(404, "Premio nao encontrado para vendedor")
                if prize.status != "DISPONIVEL" or RifaData.prize_is_linked(db, prize.id) or prize.quantidade_reservada_rifas:
                    raise HTTPException(409, "Premio ja vinculado a uma rifa")
                rifa = RifaModel(
                    **data.model_dump(exclude={"id_vendedor", "premiacoes"}),
                    id_vendedor=owner, codigo="R-" + uuid4().hex[:12].upper(),
                    status="RASCUNHO", usr_inclusao=actor.id, usr_modificacao=actor.id,
                )
                prize.status = "VINCULADO"
                prize.dt_modificacao = utc_now()
                prize.usr_modificacao = actor.id
                db.add(rifa)
                db.flush()
                db.add(RifaPremioModel(
                    id_rifa=rifa.id, posicao=1, id_premio=data.id_premio,
                    quantidade_reservada=0, usr_inclusao=actor.id, usr_modificacao=actor.id,
                ))
            if commit:
                db.commit()
                db.refresh(rifa)
            else:
                db.flush()
            return rifa
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def update(db, actor, id, data):
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            RifaService._manage(actor, rifa)
            patch = data.model_dump(exclude_unset=True, exclude_none=True)
            if rifa.id_extracao and "quantidade_bilhetes" in patch and patch["quantidade_bilhetes"] not in (10, 20, 25, 100, 1000, 10000):
                raise HTTPException(409, "Quantidade de bilhetes nao permitida")
            if rifa.id_extracao and "data_encerramento" in patch:
                extracao = db.query(ExtracaoModel).filter(ExtracaoModel.id == rifa.id_extracao).first()
                if not extracao or patch["data_encerramento"] > extracao.data_extracao:
                    raise HTTPException(409, "Prazo comercial posterior ao horario da extracao")
            if "quantidade_bilhetes" in patch and rifa.status != "RASCUNHO":
                raise HTTPException(409, "Quantidade de bilhetes imutavel apos publicacao")
            if "valor_bilhete" in patch and rifa.primeira_venda_em is not None:
                raise HTTPException(409, "Preco bloqueado apos primeira venda")
            for k in ("data_inicio", "data_encerramento"):
                if k in patch and rifa.status != "RASCUNHO":
                    raise HTTPException(409, "Prazo de rifa publicada so pode ser alterado por prorrogacao")
            if "reserva_minutos" in patch and rifa.status != "RASCUNHO":
                raise HTTPException(409, "Prazo de reserva fixado na publicacao")
            if rifa.status in ("ENCERRADA", "FINALIZADA"):
                raise HTTPException(409, "Rifa encerrada nao pode ser alterada")
            for key, value in patch.items():
                setattr(rifa, key, value)
            rifa.dt_modificacao = utc_now()
            rifa.usr_modificacao = actor.id
            db.commit()
            db.refresh(rifa)
            return rifa
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def publish(db, actor, id):
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            RifaService._manage(actor, rifa)
            now = utc_now()
            if rifa.status != "RASCUNHO":
                raise HTTPException(409, "Rifa ja publicada")
            if not rifa.data_encerramento or rifa.data_encerramento <= now:
                raise HTTPException(409, "Informe data de encerramento futura")
            if rifa.data_inicio and rifa.data_inicio >= rifa.data_encerramento:
                raise HTTPException(409, "Inicio deve ser anterior ao encerramento")
            if rifa.id_extracao:
                extracao = db.query(ExtracaoModel).filter(
                    ExtracaoModel.id == rifa.id_extracao,
                    ExtracaoModel.fl_delete == "F",
                    ExtracaoModel.status == "PROGRAMADA",
                ).first()
                if not extracao or extracao.data_extracao <= now:
                    raise HTTPException(409, "Extracao deve ser futura e programada")
                if rifa.data_encerramento > extracao.data_extracao:
                    raise HTTPException(409, "Prazo comercial posterior ao horario da extracao")
                positions = db.query(RifaPremioModel).filter(
                    RifaPremioModel.id_rifa == rifa.id, RifaPremioModel.fl_delete == "F",
                ).order_by(RifaPremioModel.posicao).with_for_update().all()
                if [p.posicao for p in positions] != list(range(1, rifa.quantidade_premiacoes + 1)):
                    raise HTTPException(409, "Configuracao de premiacoes incompleta")
                ids = sorted(set(p.id_premio for p in positions))
                premios = db.query(PremioModel).filter(
                    PremioModel.id.in_(ids), PremioModel.fl_delete == "F",
                ).order_by(PremioModel.id).with_for_update().all()
                if len(premios) != len(ids):
                    raise HTTPException(409, "Premio indisponivel")
                by_id = {p.id: p for p in premios}
                for position in positions:
                    premio = by_id[position.id_premio]
                    if premio.id_vendedor != rifa.id_vendedor or premio.status == "UTILIZADO":
                        raise HTTPException(409, "Premio indisponivel para vendedor")
                    if RifaData.legacy_prize_is_linked(db, premio.id):
                        raise HTTPException(409, "Premio vinculado a rifa legada")
                for premio in premios:
                    requested = sum(p.id_premio == premio.id for p in positions)
                    if premio.quantidade - premio.quantidade_reservada_rifas < requested:
                        raise HTTPException(409, "Estoque insuficiente para reservar premios")
                    premio.quantidade_reservada_rifas += requested
                    if premio.quantidade_reservada_rifas == premio.quantidade:
                        premio.status = "VINCULADO"
                    premio.dt_modificacao = now
                    premio.usr_modificacao = actor.id
                for position in positions:
                    position.quantidade_reservada = 1
                    position.dt_modificacao = now
                    position.usr_modificacao = actor.id
            else:
                prize = db.query(PremioModel).filter(
                    PremioModel.id == rifa.id_premio, PremioModel.fl_delete == "F",
                ).with_for_update().first()
                if not prize or prize.id_vendedor != rifa.id_vendedor or prize.status != "VINCULADO":
                    raise HTTPException(409, "Premio indisponivel")
                pos = db.query(RifaPremioModel).filter(
                    RifaPremioModel.id_rifa == rifa.id,
                    RifaPremioModel.posicao == 1, RifaPremioModel.fl_delete == "F",
                ).first()
                if pos and pos.quantidade_reservada == 0:
                    pos.quantidade_reservada = 1
                    prize.quantidade_reservada_rifas += 1
            db.add_all(BilheteModel(
                id_rifa=rifa.id, numero=n, status="DISPONIVEL",
                usr_inclusao=actor.id, usr_modificacao=actor.id,
            ) for n in range(1, rifa.quantidade_bilhetes + 1))
            rifa.status = "ATIVA"
            if rifa.id_extracao:
                rifa.apuracao_status = "AGUARDANDO_CORTE"
            rifa.data_publicacao = now
            rifa.dt_modificacao = now
            rifa.usr_modificacao = actor.id
            db.commit()
            db.refresh(rifa)
            return rifa
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def extend(db, actor, id, data):
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            RifaService._manage(actor, rifa)
            now = utc_now()
            new = data.nova_data_encerramento
            if rifa.status != "ATIVA" or not rifa.data_encerramento:
                raise HTTPException(409, "Somente rifa ativa pode ser prorrogada")
            if rifa.id_extracao:
                extracao = db.query(ExtracaoModel).filter(ExtracaoModel.id == rifa.id_extracao).first()
                if not extracao or new > extracao.data_extracao:
                    raise HTTPException(409, "Prorrogacao ultrapassa a extracao; aguarde reprogramacao")
            if new <= now or new <= rifa.data_encerramento:
                raise HTTPException(409, "Nova data deve ser futura e posterior a data atual")
            db.add(RifaProrrogacaoModel(
                id_rifa=rifa.id,
                data_encerramento_anterior=rifa.data_encerramento,
                data_encerramento_nova=new,
                usuario_responsavel=actor.id,
                data_operacao=now,
                motivo=data.motivo,
                usr_inclusao=actor.id,
                usr_modificacao=actor.id,
            ))
            rifa.data_encerramento = new
            rifa.dt_modificacao = now
            rifa.usr_modificacao = actor.id
            db.commit()
            db.refresh(rifa)
            return rifa
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def delete(db, actor, id):
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            RifaService._manage(actor, rifa)
            if rifa.apuracao_status == "AGUARDANDO_RESULTADO":
                raise HTTPException(409, "Rifa aguardando apuracao nao pode ser excluida")
            if rifa.primeira_venda_em is not None and not RifaService._is_admin(actor):
                raise HTTPException(403, "Somente administrador pode excluir rifa com vendas")
            # Trava permanente mesmo se uma venda fosse posteriormente revertida.
            now = utc_now()
            positions = db.query(RifaPremioModel).filter(
                RifaPremioModel.id_rifa == rifa.id, RifaPremioModel.fl_delete == "F",
            ).order_by(RifaPremioModel.id_premio, RifaPremioModel.posicao).with_for_update().all()
            ids = sorted(set(p.id_premio for p in positions))
            prizes = db.query(PremioModel).filter(
                PremioModel.id.in_(ids),
            ).order_by(PremioModel.id).with_for_update().all() if ids else []
            by_id = {p.id: p for p in prizes}
            if rifa.primeira_venda_em is None:
                for position in positions:
                    prize = by_id.get(position.id_premio)
                    if position.quantidade_reservada and prize:
                        prize.quantidade_reservada_rifas -= 1
                        position.quantidade_reservada = 0
                        if prize.status == "VINCULADO" and prize.quantidade_reservada_rifas < prize.quantidade:
                            prize.status = "DISPONIVEL"
                        prize.dt_modificacao = now
                        prize.usr_modificacao = actor.id
                if not rifa.id_extracao:
                    # O legado vinculava a unidade ja na criacao do rascunho.
                    prize = by_id.get(rifa.id_premio)
                    if prize and prize.status == "VINCULADO":
                        prize.status = "DISPONIVEL"
            for position in positions:
                position.fl_delete = "T"
                position.dt_delete = now
                position.usr_delete = actor.id
                position.dt_modificacao = now
                position.usr_modificacao = actor.id
            # Cancela reservas pendentes sem perder seu historico de numeros.
            active_reservations = db.query(ReservaModel).filter(
                ReservaModel.id_rifa == rifa.id,
                ReservaModel.status == "ATIVA",
            ).with_for_update().all()
            for reservation in active_reservations:
                for ticket in db.query(BilheteModel).filter(
                    BilheteModel.id_reserva == reservation.id,
                    BilheteModel.status == "RESERVADO",
                ).order_by(BilheteModel.numero).with_for_update().all():
                    ticket.status = "DISPONIVEL"
                    ticket.id_reserva = None
                    ticket.id_comprador = None
                    ticket.reservado_em = None
                    ticket.reserva_expira_em = None
                    ticket.dt_modificacao = now
                    ticket.usr_modificacao = actor.id
                reservation.status = "CANCELADA"
                reservation.dt_modificacao = now
                reservation.usr_modificacao = actor.id
            rifa.fl_delete = "T"
            rifa.dt_delete = now
            rifa.usr_delete = actor.id
            rifa.dt_modificacao = now
            rifa.usr_modificacao = actor.id
            db.commit()
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def ticket_page(db, actor, id, offset, limit):
        rifa = RifaService._get(db, id, actor)
        # Expiracoes podem ser tratadas pela consulta, de modo idempotente.
        with db.begin_nested():
            changed = RifaData.expire_reservations(db, rifa.id, utc_now())
        if changed:
            db.commit()
        rows, total = RifaData.ticket_page(db, id, offset, limit)
        if actor.id_perfil == SeedConstants.COMPRADOR.PERFIL_ID:
            return [{"numero": row.numero, "status": row.status} for row in rows], total
        return rows, total

    @staticmethod
    def indicadores(db, actor, id):
        rifa = RifaService._get(db, id, actor, write=True)
        if RifaData.expire_reservations(db, rifa.id, utc_now()):
            db.commit()
        totals = RifaData.counts(db, rifa.id)
        return {
            "quantidade_total": rifa.quantidade_bilhetes,
            "disponiveis": totals.get("DISPONIVEL", 0),
            "reservados": totals.get("RESERVADO", 0),
            "vendidos": totals.get("VENDIDO", 0),
            "arrecadacao_confirmada": Decimal(totals.get("VENDIDO", 0)) * rifa.valor_bilhete,
            "prazo_vencido": bool(rifa.data_encerramento and rifa.data_encerramento <= utc_now()),
        }

    @staticmethod
    def reserve(db, actor, id, numbers):
        if actor.id_perfil != SeedConstants.COMPRADOR.PERFIL_ID:
            raise HTTPException(403, "Somente comprador pode reservar bilhetes")
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            now = utc_now()
            RifaService._open(rifa, now)
            RifaData.expire_reservations(db, id, now)
            tickets = RifaData.tickets(db, id, numbers, lock=True)
            if len(tickets) != len(numbers) or any(t.status != "DISPONIVEL" for t in tickets):
                raise HTTPException(409, "Um ou mais bilhetes estao indisponiveis")
            reserva = ReservaModel(
                id_rifa=id, id_comprador=actor.id, status="ATIVA",
                criado_em=now, expira_em=now + timedelta(minutes=rifa.reserva_minutos),
                numeros_json=json.dumps(sorted(numbers)),
                usr_inclusao=actor.id, usr_modificacao=actor.id,
            )
            db.add(reserva)
            db.flush()
            for ticket in tickets:
                ticket.status = "RESERVADO"
                ticket.id_reserva = reserva.id
                ticket.id_comprador = actor.id
                ticket.reservado_em = now
                ticket.reserva_expira_em = reserva.expira_em
                ticket.dt_modificacao = now
                ticket.usr_modificacao = actor.id
            db.commit()
            db.refresh(reserva)
            return reserva
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def sell_manual(db, actor, id, data):
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            RifaService._manage(actor, rifa)
            now = utc_now()
            RifaService._open(rifa, now)
            buyer = UsuarioData.get_by_id(db, data.id_comprador)
            if not buyer or buyer.id_perfil != SeedConstants.COMPRADOR.PERFIL_ID:
                raise HTTPException(400, "Comprador inexistente ou inativo")
            if data.recebimento_confirmado is not True:
                raise HTTPException(422, "Confirmacao de recebimento obrigatoria")
            RifaData.expire_reservations(db, id, now)
            tickets = RifaData.tickets(db, id, data.numeros, lock=True)
            if len(tickets) != len(data.numeros) or any(
                t.status == "VENDIDO" or (t.status == "RESERVADO" and t.id_comprador != buyer.id)
                for t in tickets
            ):
                raise HTTPException(409, "Bilhete vendido ou reservado a outro comprador")
            reserve_ids = {t.id_reserva for t in tickets if t.id_reserva}
            for ticket in tickets:
                ticket.status = "VENDIDO"
                ticket.id_comprador = buyer.id
                ticket.vendido_em = now
                ticket.venda_origem = "MANUAL"
                ticket.id_vendedor_confirmacao = actor.id
                ticket.reserva_expira_em = None
                ticket.dt_modificacao = now
                ticket.usr_modificacao = actor.id
            db.flush()
            for res_id in reserve_ids:
                active = db.query(BilheteModel.id).filter(
                    BilheteModel.id_reserva == res_id, BilheteModel.status == "RESERVADO",
                ).first()
                if not active:
                    res = db.query(ReservaModel).filter(ReservaModel.id == res_id).first()
                    if res:
                        res.status = "CONFIRMADA"
                        res.dt_modificacao = now
                        res.usr_modificacao = actor.id
            if rifa.primeira_venda_em is None:
                rifa.primeira_venda_em = now
            sold = RifaData.counts(db, id).get("VENDIDO", 0)
            if sold == rifa.quantidade_bilhetes:
                rifa.status = "ENCERRADA"
            rifa.dt_modificacao = now
            rifa.usr_modificacao = actor.id
            db.commit()
            return RifaData.tickets(db, id, data.numeros)
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def cancel_reservation(db, actor, id, reserva_id):
        try:
            rifa = RifaService._get(db, id, actor, write=True)
            reserva = db.query(ReservaModel).filter(
                ReservaModel.id == reserva_id, ReservaModel.id_rifa == id,
            ).with_for_update().first()
            if not reserva:
                raise HTTPException(404, "Reserva nao encontrada")
            if actor.id_perfil == SeedConstants.COMPRADOR.PERFIL_ID:
                if reserva.id_comprador != actor.id:
                    raise HTTPException(404, "Reserva nao encontrada")
            else:
                RifaService._manage(actor, rifa)
            if reserva.status != "ATIVA":
                raise HTTPException(409, "Reserva nao esta ativa")
            now = utc_now()
            for ticket in db.query(BilheteModel).filter(
                BilheteModel.id_reserva == reserva_id,
                BilheteModel.status == "RESERVADO",
            ).order_by(BilheteModel.numero).with_for_update():
                ticket.status = "DISPONIVEL"
                ticket.id_reserva = None
                ticket.id_comprador = None
                ticket.reservado_em = None
                ticket.reserva_expira_em = None
                ticket.dt_modificacao = now
                ticket.usr_modificacao = actor.id
            reserva.status = "CANCELADA"
            reserva.dt_modificacao = now
            reserva.usr_modificacao = actor.id
            db.commit()
            return reserva
        except Exception:
            db.rollback()
            raise
