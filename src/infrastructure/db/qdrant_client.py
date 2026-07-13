##============================
## Import Required Libraries
##============================
from anthropic.types import citation_content_block_location_param
import json
import uuid
from loguru import logger
from typing import Dict,Optional,Any,List
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    PointStruct,
    VectorParams
)

##==============================
## User Define Python Modules
##==============================
from src.config import (
    _COLLECTION_NAME,
    _EMBEDDING_DIM,
    _EMB_BATCH_SIZE,
    _SIMILARITY_THRESHOLD,
    _TOP_K
    
)
from scripts.aws.aws_secret_handler import validate_secret

##=======================================
## Define Qdrant Client Singleton Client
##=======================================
_qdrant_client:Optional[QdrantClient]=None

##=========================
## Initialize Qdrant Client
##=========================
def _get_qdrant_client() -> QdrantClient:
    try:

        global _qdrant_client

        if _qdrant_client is not None:
            return _qdrant_client

        qdrant_url = validate_secret(
            secret_key_name="qdrant-client-access-url"
        )
        qdrant_api_key = validate_secret(
            secret_key_name="qdrant-client-api"
        )
        if not qdrant_url:
            raise ValueError(
            "QDRANT_URL is not set.  Add it to aws SSM.\n"
            "Example: QDRANT_URL=https://xxxxx.us-east.aws.cloud.qdrant.io"
            )
        if not qdrant_api_key:
            raise ValueError(
            "QDRANT_API_KEY is not set.  Add it to aws SSM.\n"
            "Example: QDRANT_API_KEY=https://xxxxx.us-east.aws.cloud.qdrant.io"
            )

        _qdrant_client = QdrantClient(
            url=qdrant_url,
            api_key=qdrant_api_key,
            timeout=30
        )

        logger.success(
            "Connected to Qdrant Cloud successfully at {}",
            qdrant_url
        )

        return _qdrant_client

    except Exception as e:

        logger.exception(
            "Failed to initialize Qdrant client"
        )

        raise RuntimeError(
            f"Qdrant initialization failed: {str(e)}"
        ) from e

##==========================
## Ensure Qdrant Collection
##==========================
def _ensure_collection(
        collection_name:Optional[str]=None,
        embedding_dim:Optional[int]=None,
        distance:Distance=Distance.COSINE
        ) -> None:

        collection_name=collection_name if collection_name is not None else _COLLECTION_NAME
        embedding_dim=embedding_dim if embedding_dim is not None else _EMBEDDING_DIM
        qdrant_client = _get_qdrant_client()

        try:
            exist_collections=[c.name for c in qdrant_client.get_collections().collections]

            if collection_name in exist_collections:
                logger.info("Collection '{}' already exists — skipping creation.", collection_name)
                return
            
            qdrant_client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=embedding_dim,
                    distance=distance
                )
            )

            logger.info(
            "Created Qdrant collection '{}' (dim={}, distance={})",
            collection_name,
            embedding_dim,
            distance.name,
            )
        
        except Exception:
            logger.exception(
                "Failed to create or verify collection '{}'",
                collection_name,
            )
            raise


##======================
## Delete Collection
##======================
def _delete_collection(collection_name:Optional[str]=None) -> None:
    collection_name= collection_name if collection_name is not None else _COLLECTION_NAME
    qdrant_client=_get_qdrant_client()

    qdrant_client.delete_collection(
        collection_name=collection_name
    )

    logger.success(
        "Deleted Qdrant collection '{}'",
        collection_name
    )


##===================================
## Count Points and Ensure Collection 
##===================================

def _count_points(
    collection_name:Optional[str]=None
    ) -> int:
    collection_name= collection_name if collection_name is not None else _COLLECTION_NAME
    qdrant_client=_get_qdrant_client()

    points_count = qdrant_client.count(
        collection_name=collection_name
    ).count

    logger.info(
        "Collection '{}' has {} points.",
        collection_name,
        points_count
    )
    return points_count

def _collection_exist(collection_name:Optional[str]=None) -> bool:
    collection_name=collection_name if collection_name is not None else _COLLECTION_NAME
    qdrant_client=_get_qdrant_client()

    exist_collections=[c.name for c in qdrant_client.get_collections().collections]

    return collection_name in exist_collections


##=====================
## Upsert Documents
##=====================
def _upsert_transcripts(
    transcripts:List[Dict[str,Any]],
    embeddings:List[List[float]],
    collection_name:Optional[str]=None,
    batch_size:Optional[int]=None
) -> int:

    collection_name=collection_name if collection_name is not None else _COLLECTION_NAME
    batch_size=batch_size if batch_size is not None else _EMB_BATCH_SIZE

    qdrant_client=_get_qdrant_client()
    total=0

    try:
        logger.info(
            "Starting upsert: {} transcripts into '{}'",
            len(embeddings),
            collection_name,
        )

        for i in range(0,len(embeddings),batch_size):

            points=[]

            batch_embeds=embeddings[i:i+batch_size]

            for embed in batch_embeds:
                point_id=str(uuid.uuid4())
                metadata=embed.get("metadata")
                if metadata is None:
                    logger.warning("Embedding missing metadata - skipping")
                    continue

                payload={
                    "Transcript_ID":metadata.get("transcript_id"),
                    "Employee_ID":metadata.get("employee_id"),
                    "Ticket_type":metadata.get("ticket_type"),
                    "Resolution":metadata.get("resolution"),
                    "Root_Cause":metadata.get("root_cause")
                    }

                points.append(
                    PointStruct(
                        id=point_id,
                        vector=embed.get("vector"),
                        payload=payload
                        )
                    )

            if not points:
                continue
            
            qdrant_client.upsert(
                collection_name=collection_name,
                points=points
            )

            total+=len(points)

            logger.info(
                "Upserted {}/{} points into collection '{}'",
                total,
                len(embeddings),
                collection_name
            )
        
        logger.success(
            "Completed upserting {} points into collection '{}'",
            total,
            collection_name
        )
        return total
    
    except Exception:
        logger.exception(
            "Upsert failed for collection '{}'",
            collection_name,
        )
        raise
    
##====================
## Search Results
##====================
def _search_query(
    query_vector:List[float],
    top_k:int = 4,
    similarity_threshold:Optional[float]=None,
    collection_name:Optional[str]=None,
    
) ->List[Dict[str,Any]]:

    collection_name=collection_name if collection_name is not None else _COLLECTION_NAME
    similarity_threshold=similarity_threshold if similarity_threshold is not None else _SIMILARITY_THRESHOLD
    top_k=top_k if top_k is not None else _TOP_K

    qdrant_client=_get_qdrant_client()

    try:
        logger.info(
            "Searching Qdrant collection '{}' (top_k={}, threshold={})",
            collection_name,
            top_k,
            similarity_threshold,
        )

        response=qdrant_client.query_points(
            collection_name=collection_name,
            query=query_vector,
            limit=top_k,
            score_threshold=similarity_threshold
        )

        retrieved_docs=[]

        for hit in response.points:
            payload=hit.payload or {}
            retrieved_docs.append({
                "score":hit.score,
                "transcript_id":payload.get("Transcript_ID"),
                "employee_id":payload.get("Employee_ID"),
                "ticket_type":payload.get("Ticket_type"),
                "resolution":payload.get("Resolution"),
                "root_cause":payload.get("Root_Cause"),
                "vector":hit.vector

            })
        
        logger.info(
            "Qdrant search completed. Retrieved {} results",
            len(retrieved_docs),
        )
        
        return retrieved_docs

    except Exception:
        logger.exception(
            "Qdrant search failed for collection '{}'",
            collection_name,
        )
        return []
        

    





    

