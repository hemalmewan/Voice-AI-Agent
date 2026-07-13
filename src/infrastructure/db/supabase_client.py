##==========================
## Import Required Libraries
##==========================
import os
from loguru import logger
from typing import Optional
from sqlalchemy import text
from sqlalchemy.orm import Session
from supabase import create_client,Client

##============================
## User Define Python Modules
##============================
from .sql_client import get_sql_engine,get_session
from scripts.aws.aws_secret_handler import validate_secret

##=========================
## Supabase Client (Global)
##=========================
_supabase_client:Optional[Client]=None

##=========================
## Define Supabase Client
##=========================
def get_supabase_client() -> Client:
    global _supabase_client

    if _supabase_client is not None:
        return _supabase_client
    
    url=validate_secret("supabase-db-url")
    key=validate_secret("supabase-service-key")

    if not url or not key:
        raise ValueError(
            "SUPABASE_DB_URL and SUPABASE_SERVICE_KEY must be in the .env file"
        )

    try:
        logger.info(
            "connecting to Supabase at URL: {}",
            url
        )

        _supabase_client = create_client(url,key)

        logger.success("Successfully connected to Supabase")

        return _supabase_client
    
    except Exception as e:
        logger.error(
            "Failed to connect to Supabase: {}",
            str(e)
        )
        raise

##=====================
## Get Supabase Engine
##=====================
def get_supabase_engine():

    try:
        client=get_sql_engine()
        logger.info("Successfully got database engine")
        return client
    
    except Exception as e:
        logger.error(
            "Failed to get database engine: {}",
            str(e)
        )
        raise

##=====================
## Get Supabase Session
##=====================
def get_supabase_session() -> Session:

    try:
        session=get_session()
        logger.info("Successfully got database session")
        return session
    
    except Exception as e:
        logger.error(
            "Failed to get database session: {}",
            str(e)
        )
        raise

##===================
## Test Connection
##===================
def test_connection():
    try:
        engine=get_supabase_engine()
        with engine.connect() as conn:
            result=conn.execute(text("SELECT 1"))
            assert result.scalar() == 1
        
        logger.info("✅ Supabase connection is LIVE!")
        return True
    
    except Exception as e:
        logger.error(f"❌ Supabase connection is DOWN: {e}")
        return False