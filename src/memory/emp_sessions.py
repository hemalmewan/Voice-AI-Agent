##===========================
## Import Requried Libraries
##===========================
from datetime import datetime
from pydantic._internal._utils import Obj
from typing import List,Optional,Literal,Dict,Any,Callable
from loguru import logger
from sqlalchemy import (
    Column,
    Text,
    Integer,
    Boolean,
    ForeignKey,
    DateTime,
    MetaData,
    Table,
    text
)

##============================
## User Define Python Modules
##============================
from src.infrastructure.db.sql_client import get_sql_engine
from src.infrastructure.db.supabase_client import get_supabase_session
from src.memory.schemas import SessionData

metadata=MetaData()


##========================
## Employee Sessions
##========================
class EMPSession:
    def __init__(
        self,
        supabase_session:Optional[Any]=None
        ):
        if not supabase_session:
            supabase_session=get_supabase_session()
        
        self.session_factory=supabase_session
        logger.debug(
            "Employee Session Intialized Successfully using Supabase"
            )
    
    def _add(
        self,
        session_id:str,
        session_data:SessionData
    ) -> None:

        if not hasattr(session_data,"session_id") or not session_data.session_id:
            session_data.session_id=session_id
        
        self._append(session_id,session_data)
    
    def _append(
        self,
        session_id:str,
        session_data:SessionData
    ) -> None:

        session=self.session_factory
        try:
            existing=session.execute(
                text("""
                    SELECT * FROM emp_session 
                    WHERE session_id=:session_id
                """),
                {"session_id":session_id}
            ).fetchone()

            if existing:
                logger.debug(
                    f"""Session already exist with ID: {session_id}
                    Updating Session
                    """
                )
                self._update(session_id)
            
            else:
                logger.debug(
                    f"""New Session Created with ID: {session_id}
                    Employee ID: {session_data.employee_id}
                    """
                )
                self._create(session_id,session_data.employee_id)
        
        except Exception as exc:
            logger.exception(
                "Failed to append session for session ID: {}",
                session_id
            )
            session.rollback()
            raise
        
        finally:
            session.close()
    
    def _update(
        self,
        session_id:str
        ) -> None:

        session=self.session_factory

        try:
            last_used_at=datetime.now()
            session.execute(
                text("""
                   UPDATE emp_session
                   SET 
                      last_used_at=:last_used_at
                   WHERE session_id=:session_id
                """),
                {
                    "session_id":session_id,
                    "last_used_at":last_used_at
                }
            )
            session.commit()

            logger.debug(
                f"Session updated successfully for session ID: {session_id}"
            )

        except Exception as exc:
            logger.exception(
                "Failed to update session for session ID: {}",
                session_id
            )
            session.rollback()
            raise
        
        finally:
            session.close()
    
    def _create(
        self,
        session_id:str,
        employee_id:str
        ) -> None:

        session=self.session_factory

        try:
            created_at=datetime.now()
            last_used_at=created_at
            session.execute(
                text("""
                   INSERT INTO emp_session
                        (
                         session_id,
                         employee_id,
                         created_at,
                         last_used_at
                         )
                   VALUES (:session_id,:employee_id,:created_at,:last_used_at)
                """),
                {
                    "session_id":session_id,
                    "employee_id":employee_id,
                    "created_at":created_at,
                    "last_used_at":last_used_at
                }
            )
            session.commit()

            logger.debug(
                f"Session created successfully for session ID: {session_id}"
            )

        except Exception as exc:
            logger.exception(
                "Failed to create session for session ID: {}",
                session_id
            )
            session.rollback()
            raise
        
        finally:
            session.close()


##=====================
## Session Table Create
##=====================
metadata.reflect(bind=get_sql_engine(),only=['employees'])
sessions=Table(
    "emp_session",
    metadata,
    Column("session_id",Text,primary_key=True,nullable=False),
    Column("employee_id",Text,ForeignKey("employees.id"),nullable=False),
    Column("created_at",DateTime(timezone=True),nullable=False),
    Column("last_used_at",DateTime(timezone=True),nullable=False)
)


##===========================
## Schema Execution Function
##===========================
def db_execuation(engine: Optional[Obj] = None):
    supabase_engine = engine if engine is not None else get_sql_engine()
    try:
        metadata.create_all(bind=supabase_engine)
        logger.info("✅ Database schema (Employee Session) created successfully!")
        return True

    except Exception as e:
        logger.exception("❌ Failed to create database schema (Employee Session)")
        return False

##=================
## Main Execuation
##=================
if __name__=="__main__":
    db_execuation()