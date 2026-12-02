from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String
from app.core.constants import DeleteConstants


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditModel:
    dt_inclusao = Column(DateTime, nullable=False, default=utc_now)
    dt_modificacao = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    usr_inclusao = Column(String, nullable=False)
    usr_modificacao = Column(String, nullable=False)
    fl_delete = Column(String(1), nullable=False, default=DeleteConstants.ATIVO)
    dt_delete = Column(DateTime, nullable=True)
    usr_delete = Column(String, nullable=True)
