##==========================
## Import Required Libraries
##==========================
##from openai.types.beta.realtime import conversation_item_input_audio_transcription_completed_event
from pydantic.networks import AnyWebsocketUrl
from typing import Dict,Any,Optional
from loguru import logger
import time
from qdrant_client.http.models import VectorParams,Distance,PointStruct
import uuid

##===========================
## User Define Python Modules
##===========================
from src.config import (
    _CAG_COLLECTION_NAME,
    _CAG_SIMILARITY_SCORE,
    _CAG_TTL,
    _MAX_CACHE_SIZE
    
)
from src.infrastructure.llm.embeddings import _access_embedding_model
from src.infrastructure.db.qdrant_client import (
    _get_qdrant_client,
    _collection_exist,
    _count_points
)

##====================
## External Variables
##====================
_EMBEDDING_DIM=1536

##==============
## CAG Cache
##==============
class CAGCache:
    def __init__(
        self,
        embedder:Optional[Any]=None,
        cag_collection_name:Optional[str]=None,
        embed_dim:Optional[int]=None,
        similarity_score:Optional[float]=None,
        cag_ttl:Optional[int]=None
        ):

        self.embedder=embedder or _access_embedding_model()._access_embedding_model()
        self.cag_collection_name=cag_collection_name if cag_collection_name is not None else _CAG_COLLECTION_NAME
        self.embed_dim=embed_dim if embed_dim is not None else _EMBEDDING_DIM
        self.similarity_score=similarity_score if similarity_score is not None else _CAG_SIMILARITY_SCORE
        self.cag_ttl=cag_ttl if cag_ttl is not None else _CAG_TTL
        
        self._available=False
        try:
            if not _collection_exist(collection_name=self.cag_collection_name):
                self._create_collection()
                
            self._qdrant_client=_get_qdrant_client()
            self._available = True
            logger.info(
                "CAG cache ready (Qdrant collection='{}', dim={}, threshold={:.2f})",
                self.cag_collection_name,
                self.embed_dim,
                self.similarity_score,
            )
        except Exception as exc:
            logger.warning(
                "CAG cache DISABLED — Qdrant unavailable: {}"
                "All lookups will miss; every query runs full Pipeline.",
                exc,
            )
    
    def _create_collection(self) -> None:
        self._qdrant_client.create_collection(
            collection_name=self.cag_collection_name,
            vectors_config=VectorParams(
                size=self.embed_dim,
                distance=Distance.COSINE,
                on_disk=False
            ),
        )
        logger.info(
            "Created CAG cache collection '{}' (dim={}, COSINE)",
            self.cag_collection_name,
            self.embed_dim,
        )

    def _get_cache(
        self,
        incident_category:str,
        incident:str
        ) -> Optional[Dict[str,Any]]:

        if not self._available:
            return None
        
        try:
            text=f"""
            **Incident Category:** {incident_category}
            **Incident Description:** {incident}
            """
            embed_query_vec=self.embedder.embed_query(text)
        except Exception as exc:
            logger.warning("CAG embed failed: {}",exc)
            return None
        
        try:
            response=self._qdrant_client.query_points(
                collection_name=self.cag_collection_name,
                query=embed_query_vec,
                limit=1,
                with_payload=True,
                score_threshold=self.similarity_score
            )
        except Exception as exc:
            logger.warning("CAG cache GET error: {}",exc)
            return None
        
        if not response.points:
            return None
        
        hit=response.points[0]
        similarity=hit.score
        payload=hit.payload or {}

        logger.info("Cag Result {}=",response)

        ## TTL Filtering
        if self.cag_ttl > 0:
            created_ts=payload.get("time_store")
            cag_answer=payload.get("answer","")
            now_ts=time.time()

            if not created_ts:
                logger.warning("CAG hit missing time_store, treating as expired")
                return None

            if created_ts and  (now_ts - created_ts) > self.cag_ttl:
                logger.debug("CAG cache expired: '{}' -> deletion point {}",incident[:50],hit.id)
                try:
                    self._qdrant_client.delete(
                        collection_name=self.cag_collection_name,
                        points_selector=[hit.id]
                    )

                    logger.info(
                        "Creating new cache index for incident category : '{}' -> incident : '{}'",
                        incident_category,
                        incident
                    )

                    self._add_cache(
                        incident_category=incident_category,
                        incident=incident,
                        answer=cag_answer
                        )


                except Exception as exc:
                    logger.warning("Failed to delete expired CAG entry: {}",exc)
                return None
        
        cached_problem=payload.get("problem","")
        logger.info(
            "CAG cache HIT (sim={:.3f}): '{}' -> matched '{}'",
            similarity,
            incident[:60],
            cached_problem[:60]
        )

        return{
            "problem":cached_problem,
            "answer":payload.get("answer"),
            "problem_category":payload.get("category"),
            "ts":float(payload.get("time_store",0.0)),
            "score":similarity
        }
    
    def _add_cache(
        self,
        incident:str,
        answer:str,
        incident_category:str
        ) -> None:

        if not self._available:
            return 
        
        try:
            text=f"""
              Category: {incident_category}

              Problem: {incident}
            """
            embed_query_vec=self.embedder.embed_query(text)
        except Exception as exc:
            logger.warning("CAG embed failed: {}",exc)
            return 
        
        try:

            count=_count_points(
                collection_name=self.cag_collection_name
            )

            if count >= _MAX_CACHE_SIZE:
                logger.warning("CAG cache is full, cannot add new entry")
                return
            
            point=PointStruct(
                id=str(uuid.uuid4()),
                vector=embed_query_vec,
                payload={
                    "category":incident_category,
                    "problem":incident,
                    "answer":answer,
                    "time_store":time.time()
                }
            )

            self._qdrant_client.upsert(
                collection_name=self.cag_collection_name,
                points=[point]
            )

            logger.info("CAG cache ADDED: '{}' -> '{}'",incident,answer)

        except Exception as exc:
            logger.warning("CAG cache ADD error: {}",exc)
            return 
    
    def _clear(self) -> None:

        if not self._available:
            return 
        
        try:
            self._qdrant_client.delete_collection(collection_name=self.cag_collection_name)
            logger.info(
                "Cleared CAG cache collection '{}'",
                self.cag_collection_name
            )
        except Exception as exc:
            logger.error(
                "Failed to clear CAG cache collection '{}': {}",
                self.cag_collection_name,
                exc
            )

        self._create_collection()
        logger.info("CAG cache cleared and collection recreated")

        

            
        

        

        





