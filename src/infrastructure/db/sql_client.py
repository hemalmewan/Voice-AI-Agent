##==========================
## Import Required Libraries
##==========================
from loguru import logger
from sqlalchemy import (
    create_engine,
    text
)
from sqlalchemy.orm import sessionmaker
from typing import Optional
import os
from dotenv import load_dotenv

##===========================
## User Define Python Modules
##===========================
from scripts.aws.aws_secret_handler import get_secret,validate_secret

##==============================
## Load Enviromental Variables
##==============================
load_dotenv()

##====================
## Singleton engine
##====================
_engine:Optional[object]=None
_sessionLocal:Optional[object]=None


def get_sql_engine():
    global _engine
    if _engine is None:
        db_url=validate_secret("supabase-db-url")

        if not db_url:
            raise ValueError(
                "SUPABASE_DB_URL must be set in .env file. "
                "Format: postgresql://postgres:[password]@db.xxxxx.supabase.co:6543/postgres "
                "(use port 6543 for the transaction-mode pooler — 5432 caps at 15 clients)."
            )
        
        if ":5432" in db_url:
            logger.warning(
                "Using port 5432 instead of 6543. "
                "This may lead to connection limits of 15 clients. "
                "Consider using port 6543 for better performance."
            )
        
        _engine=create_engine(
            db_url,
            pool_size=8,
            max_overflow=12,
            pool_pre_ping=True,
            pool_recycle=300,
            echo=False
        )
        logger.info("✓ SQL engine created successfully")

    return _engine

def get_session():
    global _sessionLocal
    if _sessionLocal is None:
        engine=get_sql_engine()
        _sessionLocal=sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False
        )
    
    return _sessionLocal()


def test_connection():
    try:
        engine=get_sql_engine()
        with engine.connect() as conn:
            result=conn.execute(text("SELECT 1"))
            assert result.scalar() == 1
        
        logger.info("✅ Supabase connection is LIVE!")
        return True
    
    except Exception as e:
        logger.error(f"❌ Supabase connection is DOWN: {e}")
        return False