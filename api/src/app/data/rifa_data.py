from sqlalchemy import func

from app.model.rifa_model import BilheteModel, ReservaModel, RifaModel


class RifaData:
    @staticmethod
    def get(db, id, lock=False):
        q = db.query(RifaModel).filter(RifaModel.id == id, RifaModel.fl_delete == "F")
        return (q.with_for_update() if lock else q).first()

    @staticmethod
    def page(db, actor, offset, limit):
        q = db.query(RifaModel).filter(RifaModel.fl_delete == "F")
        if actor.id_perfil == "002":
            q = q.filter(RifaModel.id_vendedor == actor.id)
        elif actor.id_perfil == "003":
            q = q.filter(RifaModel.status.in_(("ATIVA", "ENCERRADA")))
        return q.order_by(RifaModel.dt_inclusao.desc(), RifaModel.id).offset(offset).limit(limit).all(), q.count()

    @staticmethod
    def prize_is_linked(db, prize_id, exclude=None):
        q = db.query(RifaModel.id).filter(RifaModel.id_premio == prize_id, RifaModel.fl_delete == "F")
        if exclude:
            q = q.filter(RifaModel.id != exclude)
        return q.first() is not None

    @staticmethod
    def legacy_prize_is_linked(db, prize_id):
        return db.query(RifaModel.id).filter(
            RifaModel.id_premio == prize_id,
            RifaModel.id_extracao.is_(None),
            RifaModel.fl_delete == "F",
        ).first() is not None

    @staticmethod
    def tickets(db, rifa_id, numbers=None, lock=False):
        q = db.query(BilheteModel).filter(BilheteModel.id_rifa == rifa_id, BilheteModel.fl_delete == "F")
        if numbers is not None:
            q = q.filter(BilheteModel.numero.in_(numbers))
        q = q.order_by(BilheteModel.numero)
        return (q.with_for_update() if lock else q).all()

    @staticmethod
    def ticket_page(db, rifa_id, offset, limit):
        q = db.query(BilheteModel).filter(BilheteModel.id_rifa == rifa_id, BilheteModel.fl_delete == "F")
        return q.order_by(BilheteModel.numero).offset(offset).limit(limit).all(), q.count()

    @staticmethod
    def counts(db, rifa_id):
        rows = db.query(BilheteModel.status, func.count(BilheteModel.id)).filter(
            BilheteModel.id_rifa == rifa_id, BilheteModel.fl_delete == "F"
        ).group_by(BilheteModel.status).all()
        return {status: count for status, count in rows}

    @staticmethod
    def expire_reservations(db, rifa_id, now, actor="SISTEMA"):
        expired = db.query(ReservaModel).filter(
            ReservaModel.id_rifa == rifa_id, ReservaModel.status == "ATIVA",
            ReservaModel.expira_em <= now,
        ).with_for_update().all()
        for reserva in expired:
            tickets = db.query(BilheteModel).filter(
                BilheteModel.id_reserva == reserva.id, BilheteModel.status == "RESERVADO",
            ).order_by(BilheteModel.numero).with_for_update().all()
            for ticket in tickets:
                ticket.status = "DISPONIVEL"
                ticket.id_comprador = None
                ticket.id_reserva = None
                ticket.reservado_em = None
                ticket.reserva_expira_em = None
                ticket.dt_modificacao = now
                ticket.usr_modificacao = actor
            reserva.status = "EXPIRADA"
            reserva.dt_modificacao = now
            reserva.usr_modificacao = actor
        return bool(expired)
