##============================
## Import Required Libraries
##============================
import os
import json
import uuid
from typing import Dict,Any,List,Optional
from loguru import logger

##============================
## User Define Python Modules
##============================
from src.config import (
    _COLLECTION_NAME,
    _TRANSCRIPT_DIR
)
from src.infrastructure.llm.embeddings import _access_embedding_model, _generate_embeddings
from src.infrastructure.db.qdrant_client import (
    _get_qdrant_client,
    _ensure_collection,
    _collection_exist,
    _delete_collection,
    _upsert_transcripts
    )

##=======================
## Procedural Memory
##=======================
class ProceduralMemory:
    def __init__(
        self,
        model:str="openai/text-embedding-3-small",
        collection_name:Optional[str]=None
    ):
        self.embedding_model = _access_embedding_model(model)._access_embedding_model()
        self.qdrant_client = _get_qdrant_client()
        self.collection_name=collection_name if collection_name is not None else _COLLECTION_NAME   

        ## check collection exist or not
        if _collection_exist:
            logger.warning(
                "Collection '{}' already exists. Deleting...",
                self.collection_name
            )
            _delete_collection(self.collection_name)
        
        _ensure_collection(
            self.collection_name
        )

    
    def _load_json_data(
        self
    ) -> List[Dict[str,Any]]:

        try:
            logger.info(
                "Loading JSON data from directory '{}'",
                _TRANSCRIPT_DIR
            )
            json_data=[]
            
            with open(_TRANSCRIPT_DIR,"r") as f:
                json_data=json.load(f)

            logger.success(
                "Loaded {} JSON files from directory '{}'",
                len(json_data),
                _TRANSCRIPT_DIR
            )
            return json_data

        except FileNotFoundError:
            logger.error(
                "File '{}' not found",
                _TRANSCRIPT_DIR
            )
            return None
        except Exception:
            logger.exception(
                "Unexpected error while loading JSON data from directory '{}'",
                _TRANSCRIPT_DIR
            )
            return None
    
    def _build_memory_text(
    self,
    memory: Dict[str, Any]
    ) -> str:

        return f"""
        Problem:
        {memory.get('problem', '')}
        """.strip()
    
    
    def _build_memory_store(self) -> None:
        transcripts=self._load_json_data()

        if not transcripts:
            logger.warning("No memories found to process.")
            return

        logger.info("Processing {} memories.", len(transcripts))

        embeddings=[]

        for transcript in transcripts:
            try:
                transcript_data = json.loads(transcript["content"])
                text=self._build_memory_text(transcript_data)
                embedding=_generate_embeddings(text)
                embeddings.append(
                    {
                        "id": str(uuid.uuid4()),
                        "vector": embedding,
                        "metadata": {
                            "transcript_id": transcript_data.get("incident_transcript_id"),
                            "employee_id": transcript_data.get("employee_id"),
                            "ticket_type": transcript_data.get("ticket_type"),
                            "root_cause": transcript_data.get("root_cause"),
                            "resolution": transcript_data.get("resolution")
                        }
                    }
                )
            except Exception:
                logger.exception(
                    "Failed to process memory for incident '{}'",
                    transcript.get("incident_transcript_id")
                )
                continue
        
        total_points=_upsert_transcripts(
            transcripts=transcripts,
            embeddings=embeddings
        )
        logger.success("Memory store build completed.")



##===========================
## Create Global Singleton
##===========================
_procedural_memory:Optional[ProceduralMemory]=None

def _get_procedural_memory(
    collection_name:Optional[str]=None
) -> ProceduralMemory:

    global _procedural_memory

    collection_name=collection_name if collection_name is not None else _COLLECTION_NAME

    if _procedural_memory is None:
        _procedural_memory=ProceduralMemory(
            collection_name=collection_name
        )

    return _procedural_memory

##========================
## Global Access Function
##========================
def ingest_procedural_memory() -> None:
    try:
        memory_store = _get_procedural_memory()
        logger.info("Starting procedural memory ingestion.")
        memory_store._build_memory_store()
        logger.success("Procedural memory ingestion completed.")

    except Exception:
        logger.exception(
            "Procedural memory ingestion failed."
        )
        raise


##=========================
## Main Execution Function
##=========================
if __name__=="__main__":
    ingest_procedural_memory()


    

        




    


        
        