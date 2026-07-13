##===========================
## Import Required Libraries
##===========================
from datetime import timedelta
import json
import uuid
from typing import List,Optional,Dict,Iterable,Any
from loguru import logger
from sqlalchemy import (
    Text,
    ForeignKey,
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Table,
    MetaData,
    UUID,
    text
)
from pgvector.sqlalchemy import Vector
from pydantic._internal._utils import Obj
from datetime import datetime

metadata=MetaData()

##=======================
## Enviromental Variables
##=======================
_EMBEDDING_DIM=1536
_DEDUP_SIMILARITY:float=0.92
_LT_TTL:int=86400*90 ## three months ttl rate for LT memory

##=======================================
## User Define Python Modules
##=======================================
from src.memory.schemas import MemoryFact
from src.infrastructure.db.supabase_client import get_supabase_session
from src.infrastructure.db.sql_client import get_sql_engine
from src.infrastructure.llm.embeddings import _access_embedding_model


def _to_datetime(timestamp:float|None) -> datetime | None:
    if timestamp is None:
        return None
    try:
        return datetime.fromtimestamp(timestamp)
    except Exception as e:
        logger.error(f"Failed to convert timestamp to datetime: {e}")
        return None

##===================
## Long Term Memory
##===================
class LongTermMemoryStore:
    def __init__(
        self,
        embedder:Optional[Any]=None
        ):

        self.embedder=(
            embedder or 
            _access_embedding_model()._access_embedding_model()
            )
    
    def _upsert(
        self,
        emp_id:str,
        session_id:str,
        facts:Iterable[MemoryFact]
        ) -> None:

        facts_list=list(facts)

        if not facts_list:
            logger.warning("No facts provided for upsert")
            return
        
        session=get_supabase_session()

        try:
            for fact in facts_list:
                embedding=self.embedder.embed_query(fact.incident)
                embedding_str=str(embedding)

                existing=session.execute(
                    text("""
                    SELECT 
                        id,
                        1- (embedding <=> CAST(:embedding AS vector)) AS similarity
                    FROM memory_facts
                    WHERE employee_id=:employee_id
                       AND session_id=:session_id
                       AND (ttl_at IS NULL OR ttl_at > NOW())
                    ORDER BY embedding <=> CAST(:embedding AS vector)
                    LIMIT 1
                    """
                ),
                {
                    "embedding":embedding_str,
                    "employee_id":emp_id,
                    "session_id":session_id
                }
                
                ).fetchone()

                if existing and existing.similarity >= _DEDUP_SIMILARITY:
                    logger.info(
                        "Updating existing LT fact | similarity={}",
                        existing.similarity
                    )
                    
                    session.execute(
                        text("""
                            UPDATE memory_facts
                            SET
                                embedding=CAST(:embedding AS vector),
                                incident=:incident,
                                incident_type=:incident_tpye,
                                cag_hit=:cag_hit,
                                root_cause=:root_cause,
                                resolution=:resolution,
                                status=:status,
                                last_used_at=:last_used_at,
                                ttl_at=:ttl_at
                            WHERE id=:id
                        """),
                        {
                            "id":existing.id,
                            "embedding":embedding_str,
                            "incident":fact.incident,
                            "incident_type":fact.incident_type,
                            "cag_hit":fact.cag_hit,
                            "root_cause":fact.root_cause,
                            "resolution":fact.resolution,
                            "status":fact.status,
                            "last_used_at":datetime.now(),
                            "ttl_at": datetime.now() + timedelta(seconds=_LT_TTL)
                        }
                    )

                else:
                    logger.info("Creating new LT memory fact")
                    
                    session.execute(
                        text("""
                            INSERT INTO memory_facts(
                                id,
                                session_id,
                                employee_id,
                                embedding,
                                incident,
                                incident_type,
                                cag_hit,
                                root_cause,
                                resolution,
                                status,
                                created_at,
                                last_used_at,
                                ttl_at
                            )
                            VALUES (
                                :id,
                                :session_id,
                                :employee_id,
                                CAST(:embedding AS vector),
                                :incident,
                                :incident_type,
                                :cag_hit,
                                :root_cause,
                                :resolution,
                                :status,
                                :created_at,
                                :last_used_at,
                                :ttl_at
                            )        
                            """),
                            {
                                "id":uuid.uuid4(),
                                "session_id":session_id,
                                "employee_id":emp_id,
                                "embedding":embedding_str,
                                "incident":fact.incident,
                                "incident_type":fact.incident_type,
                                "cag_hit":fact.cag_hit,
                                "root_cause":fact.root_cause,
                                "resolution":fact.resolution,
                                "status":fact.status,
                                "created_at":datetime.now(),
                                "last_used_at":datetime.now(),
                                "ttl_at":datetime.now() + timedelta(seconds=_LT_TTL)
                            }
                    )
            session.commit()
            logger.info(f"Upserted {len(facts_list)} facts")
        except Exception as e:
            logger.error(f"❌ Failed to upsert facts: {e}")
            session.rollback()
            raise
        finally:
            session.close()
    
    def _query(
        self,
        emp_id:str,
        session_id:str,
        query:str,
        K:int=5,
        threshold:float=_DEDUP_SIMILARITY
        ) -> List[MemoryFact]:

        query_embedding=self.embedder.embed_query(query)
        session=get_supabase_session()

        try:
            embedding_str=str(query_embedding)
            query_sql=text("""
                SELECT
                    incident,
                    incident_type,
                    cag_hit,
                    root_cause,
                    resolution,
                    status,
                    created_at,
                    last_used_at,
                    ttl_at,
                    1- (embedding <=> CAST(:embedding AS vector)) AS similarity
                FROM memory_facts
                WHERE employee_id=:employee_id 
                    AND session_id=:session_id
                    AND (ttl_at IS NULL OR ttl_at> NOW())
                    AND 1- (embedding <=> CAST(:embedding AS vector)) >= :threshold
                ORDER BY embedding <=> CAST(:embedding AS vector)
                LIMIT :k    
            """)
            
            results=session.execute(
                query_sql,
                {
                    "embedding":embedding_str,
                    "employee_id":emp_id,
                    "session_id":session_id,
                    "k":K,
                    "threshold":threshold
                }

            ).fetchall()

            facts=[]
            for row in results:
                facts.append(
                    MemoryFact(
                        incident=row.incident,
                        incident_type=row.incident_type,
                        cag_hit=row.cag_hit,
                        root_cause=row.root_cause,
                        resolution=row.resolution,
                        status=row.status,
                        created_at=row.created_at.timestamp() if row.created_at else 0.0,
                        last_used_at=row.last_used_at.timestamp() if row.last_used_at else 0.0,
                        ttl_at=row.ttl_at.timestamp() if row.ttl_at else None
                    )
                )
            
            logger.info(
                f"✅ Retrieved {len(facts)} "
                f"relevant LT memory facts for session "
                f"{session_id}"
            )
            
            return facts

        except Exception as e:
            logger.error(
                f"❌ Error retrieving memories: {e}"
            )
            raise
        
        finally:
            session.close()
    
    def _get_all_fact(
        self,
        emp_id:str
        ) -> List[MemoryFact]:

        session=get_supabase_session()
        try:
            query_sql=text("""
                SELECT 
                    incident,
                    incident_type,
                    cag_hit,
                    root_cause,
                    resolution,
                    created_at,
                    last_used_at,
                    ttl_at
                FROM memory_facts
                WHERE employee_id=:employee_id
            """),
            
            results=session.execute(
                query_sql,
                {
                    "employee_id":emp_id
                }
            ).fetchall()

            facts=[]
            for row in results:
                facts.append(
                    MemoryFact(
                        incident=row.incident,
                        incident_type=row.incident_type,
                        cag_hit=row.cag_hit,
                        root_cause=row.root_cause,
                        resolution=row.resolution,
                        created_at=row.created_at.timestamp() if row.created_at else 0.0,
                        last_used_at=row.last_used_at.timestamp() if row.last_used_at else 0.0,
                        ttl_at=row.ttl_at.timestamp() if row.ttl_at else None
                    )
                )
            
            logger.info(
                f"✅ Retrieved {len(facts)} "
                f"relevant LT memory facts for employee id "
                f"{emp_id}"
            )
            
            return facts

        except Exception as e:
            logger.error(
                f"❌ Error retrieving memories: {e}"
            )
            raise
        
        finally:
            session.close()

    
    
##=========================
## Create LT Memory Table
##=========================
metadata.reflect(bind= get_sql_engine(),only=['employees','emp_session'])
memory_facts=Table(
   "memory_facts",
    metadata,
    Column("id",UUID(as_uuid=True),primary_key=True,nullable=False,default=uuid.uuid4),
    Column("session_id",Text,ForeignKey("emp_session.session_id"),nullable=False,index=True),
    Column("employee_id",Text,ForeignKey("employees.id"),nullable=False,index=True),
    Column("embedding",Vector(_EMBEDDING_DIM),nullable=True), ##pgector column
    Column("incident",Text,nullable=False),
    Column("incident_type",Text,nullable=False),
    Column("cag_hit",Boolean,nullable=True),
    Column("root_cause",Text,nullable=False),
    Column("resolution",Text,nullable=False),
    Column("status",Text,nullable=False),
    Column("created_at",DateTime(timezone=True),nullable=False,server_default=text("NOW()")),
    Column("last_used_at",DateTime(timezone=True),nullable=False,server_default=text("NOW()")),
    Column("ttl_at",DateTime(timezone=True),nullable=False,server_default=text("NOW()")),
)

##===========================
## Schema Execution Function
##===========================
def db_execuation(engine: Optional[Obj] = None):
    supabase_engine = engine if engine is not None else get_sql_engine()
    try:
        metadata.create_all(bind=supabase_engine)
        logger.info("✅ Database schema (Long Term Memory) created successfully!")
        return True

    except Exception as e:
        logger.exception("❌ Failed to create database schema (Long Term Memory)")
        return False

##=================
## Main Execuation
##=================
if __name__=="__main__":
    db_execuation()
