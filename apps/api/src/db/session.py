from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config import settings

_connect_args = {"options": "-c statement_timeout=30000"} if settings.database_url.startswith("postgresql") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
