##===========================
## Import Required Libraries
##===========================
from loguru import logger
from typing import Dict,List,Any,Optional
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import text
import json
import numpy as np

##===========================
## User Define Python Modules
##===========================
from src.infrastructure.db.supabase_client import get_supabase_session
from src.infrastructure.llm.embeddings import  _access_embedding_model

##=========================
## Enviromental Variables
##=========================
_DB_SIMILARITY_THRESHOLD=0.50
_SEVERTIY="high"
##==============================
## DB Evidence Retrieval Class
##==============================
class DatabaseEvidence:
    def __init__(
        self,
        embedder:Optional[Any]=None,
        supabase_session_factory:Optional[Any]=None
        ):

        self.session_factory=(
            supabase_session_factory if supabase_session_factory is not None
            else lambda :get_supabase_session()
        )

        self.embedder=embedder or _access_embedding_model()._access_embedding_model()
    
    def _search_evidence(
        self,
        incident:str,
        category:str,
        threshold:Optional[float]=None
    ) -> List[Dict[str,Any]]:

        evidence=[]

        if not incident or not isinstance(incident,str):
            raise ValueError("Incident must be a non-empty string")

        threshold=(
            threshold if threshold is not None 
            else _DB_SIMILARITY_THRESHOLD
        )

        if not (0 <= threshold <= 1):
            raise ValueError("Threshold must be between 0 and 1")

        query_emb=self.embedder.embed_query(incident)

        titles=self._query_all_records(category)
        
        if not titles:
            logger.warning("No incidents found in database")
            return []
        
        for title in titles:
            title=json.loads(title) if isinstance(title,str) else title
            incident_title=title.get("title")
            inc_id=title.get("id")
            incident_emb=self.embedder.embed_query(incident_title)

            similarity=cosine_similarity(
                np.array(query_emb).reshape(1,-1),
                np.array(incident_emb).reshape(1,-1)
            )[0][0]

            if similarity >= threshold:
                logger.info(
                    "Incident Title matched (ID: {}, Similarity: {:.2f}): {}",
                    inc_id,
                    similarity,
                    incident_title
                )
                evidence.append(self._retreive_full_evidence(inc_id,incident_title))
            
            logger.debug(
                "Title {}: Similarity: {:.2f}",
                incident_title,
                similarity
            )

        if evidence:
            logger.info(
                "Retrieved {} chunks of evidence",
                len(evidence)
        )
            return evidence
        else:
            logger.warning(
            "No evidence found for incident_id={}",
            inc_id
        )
        return []


    def _query_all_records(self,category:str) -> List[Dict[str,Any]]:
        session=self.session_factory()
        try:
            result=session.execute(
                 text("""
                   SELECT id,title FROM incident_history
                    WHERE ticket_type=:category AND severity=:severity
                 """),
                 {
                    "category":category,
                    "severity":_SEVERTIY
                 }
            )
            incident_titles=(
                [
                   {
                     "id":incident[0],
                     "title":incident[1]
                   }
                    for incident in result.fetchall()
                ]
            )

            logger.debug(
                "Retrieved {} incident titles from database",
                len(incident_titles)
            )

            return incident_titles
        except Exception as e:
            logger.exception("Failed to query all records from database")
            raise e
        finally:
            session.close()
    
    def _retreive_full_evidence(
        self,
        inc_id:str,
        incident:str
        ) -> Dict[str,Any]:

        session=self.session_factory()
        try:
            result=session.execute(
                text("""
                  SELECT 
                    ticket_type,
                    severity,
                    resolution_notes,
                    resolution_time_minutes,
                    affected_service,
                    root_cause
                FROM incident_history
                WHERE id = :incident_id
                LIMIT 1
                """),
                {"incident_id":inc_id}
            ).fetchone()

            if result:
                return {
                    "evidence_inc_id":inc_id,
                    "title":incident,
                    "ticket_type":result[0],
                    "severity":result[1],
                    "resolution_notes":result[2],
                    "resolution_time_minutes":result[3],
                    "affected_service":result[4],
                    "root_cause":result[5]
                }
            else:
                logger.warning(
                    "No evidence found for incident_id={}",
                    inc_id
                )
                return {}
        except Exception as e:
            logger.exception("Failed to retreive full evidence from database")
            raise e
        finally:
            session.close()
    
    
    
    

        