##==========================
## Import Required Libraries
##==========================
import uuid
import json
from loguru import logger
import time
from pydantic._internal._utils import Obj
from typing import List, Optional,Callable
from datetime import datetime,timedelta
from src.memory.schemas import ConversationTurn
from sqlalchemy import (
    text,
    Table,
    Column,
    MetaData,
    UUID,
    Text,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata=MetaData()

##===========================
## User Define Python Modules
##===========================
from src.infrastructure.db.supabase_client import get_supabase_session
from src.infrastructure.db.sql_client import get_sql_engine

##=======================
## Enviromental Variables
##=======================
MAX_ST_TURNS=30
ST_TTL_SECONDS=86400


##========================
## Short Term Memory Class
##========================
class ShortTermMemoryStore:
    def __init__(self,supabase_session_factory:Optional[Callable]=None):
        if not supabase_session_factory:
            supabase_session_factory=get_supabase_session()
        
        self.supabase_session=supabase_session_factory
        logger.debug(
            "Short Term Memory Store Initialized using Supabase"
        )
    

    def _add(
        self,
        emp_id:str,
        session_id:str,
        conv_turn:ConversationTurn
        ) -> None:

        if not hasattr(conv_turn,"employee_id") or not conv_turn.employee_id:
            conv_turn.employee_id=emp_id
        
        if not hasattr(conv_turn,"session_id") or not conv_turn.session_id:
            conv_turn.session_id=session_id
        
        self._append(conv_turn,max_turns=MAX_ST_TURNS,ttl_seconds=ST_TTL_SECONDS)
    
    def _append(
        self,
        conv_turn:ConversationTurn,
        max_turns:int,
        ttl_seconds:int
        ) -> None:

        session=self.supabase_session

        try:
            ttl_at=datetime.now()+timedelta(seconds=ttl_seconds)
            created_at=datetime.now()
            session.execute(
                text(
                    '''
                    INSERT INTO st_turns(
                    id,
                    session_id,
                    employee_id,
                    conversation_history,
                    incident_type,
                    type1_incident_category,
                    clarification_rounds,
                    cag_hit,
                    status,
                    created_at,
                    ttl_at
                    )
                    VALUES(
                        :id,
                        :session_id,
                        :employee_id,
                        :conversation_history,
                        :incident_type,
                        :type1_incident_category,
                        :clarification_rounds,
                        :cag_hit,
                        :status,
                        :created_at,
                        :ttl_at
                    )
                    '''
                ),
                {
                    "id":uuid.uuid4(),
                    "session_id":conv_turn.session_id,
                    "employee_id":conv_turn.employee_id,
                    "conversation_history":conv_turn.conversation_history,
                    "incident_type":conv_turn.incident_type,
                    "type1_incident_category":conv_turn.type1_incident_category,
                    "clarification_rounds":conv_turn.clarification_rounds,
                    "cag_hit":conv_turn.cag_hit,
                    "status":conv_turn.status,
                    "created_at":created_at,
                    "ttl_at":ttl_at
                }

            )
        
            session.commit()

            session.execute(
                text(
                    '''
                    DELETE FROM st_turns
                    WHERE session_id IN(
                        SELECT session_id FROM st_turns
                        WHERE employee_id=:employee_id AND session_id=:session_id
                        ORDER BY created_at DESC
                        OFFSET :max_turns
                    )                
                    '''
                ),
                {
                    "employee_id":conv_turn.employee_id,
                    "session_id":conv_turn.session_id,
                    "max_turns":max_turns
                }
            )
            session.commit()
            logger.debug(
                f"""
                Conversation turn added and otstanding turns pruned for
                    session {conv_turn.session_id} for employee {conv_turn.employee_id}
                """
            )
        
        except Exception as e:
            session.rollback()
            logger.error("Failed to append turn to supabase: {}",e)
        
        finally:
            session.close()
    
    def _recent(
        self,
        employee_id:str,
        session_id:str,
        k:int=5
    ) -> List[ConversationTurn]:

        session=self.supabase_session
        try:
            results=session.execute(
                text("""
                   SELECT 
                   conversation_history,
                   incident_type,
                   type1_incident_category,
                   clarification_rounds,
                   cag_hit,
                   status
                   FROM st_turns
                   WHERE employee_id=:employee_id AND
                   session_id=:session_id AND
                   (ttl_at IS NULL OR ttl_at > now())
                   ORDER BY created_at DESC
                   LIMIT :k
                """
                ),
                {
                    "session_id":session_id,
                    "employee_id":employee_id,
                    "k":k
                }
            ).fetchall()

            turns=[]
            for row in reversed(results):
                turn= ConversationTurn(
                    employee_id=employee_id,
                    session_id=session_id,
                    conversation_history=row.conversation_history,
                    incident_type=row.incident_type,
                    type1_incident_category=row.type1_incident_category,
                    clarification_rounds=row.clarification_rounds,
                    cag_hit=row.cag_hit,
                    status=row.status
                )
                turns.append(turn)
            
            return turns
            
        except Exception as e:
            logger.error("Failed to retrieve recent turns from supabase: {}",e)
            return []
        finally:
            session.close()
    
    def _clear(
        self,
        employee_id:str,
        session_id:str
    ) -> None:

        session=self.supabase_session()

        try:
            session.execute(
                text(
                    """
                    DELETE FROM st_turns
                    WHERE employee_id=:employee_id AND
                    session_id=:session_id
                    """
                ),
                {
                    "session_id":session_id,
                    "employee_id":employee_id
                }
            )
            session.commit()
            logger.info(
                f"Cleared all ST turns for employee {employee_id} and session {session_id}"
            )
        
        except Exception as e:
            session.rollback()
            logger.error("Failed to clear ST turns: {}",e)
        
        finally:
            session.close()



##==============================
## Create ST Memory Table
##==============================
metadata.reflect(bind=get_sql_engine(),only=["employees","emp_session"])
conv_turn_tbale=Table(
    "st_turns",
     metadata,
     Column("id",UUID(as_uuid=True),primary_key=True,default=uuid.uuid4),
     Column("session_id",Text,ForeignKey("emp_session.session_id"),nullable=False,index=True),
     Column("employee_id",Text,ForeignKey("employees.id"), nullable=False, index=True),
     Column("conversation_history",JSONB),
     Column("incident_type",Text,nullable=False),
     Column("type1_incident_category",Text,nullable=True),
     Column("clarification_rounds",Integer,default=0),
     Column("cag_hit",Boolean,default=False),
     Column("status",Text,nullable=True),
     Column("created_at",DateTime(timezone=True),nullable=False),
     Column("ttl_at",DateTime(timezone=True),nullable=True)

)

##===========================
## Schema Execution Function
##===========================
def db_execuation(engine: Optional[Obj] = None):
    supabase_engine = engine if engine is not None else get_sql_engine()
    try:
        metadata.create_all(bind=supabase_engine)
        logger.info("✅ Database schema (Short Term Memory) created successfully!")
        return True

    except Exception as e:
        logger.exception("❌ Failed to create database schema (Short Term Memory)")
        return False

##=================
## Main Execuation
##=================
if __name__=="__main__":
    db_execuation()


    
