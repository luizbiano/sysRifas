from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import DATABASE_URL

# Render usa postgres://; SQLAlchemy 2 exige postgresql://.
normalized_database_url = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
engine = create_engine(normalized_database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
