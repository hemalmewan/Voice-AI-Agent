##==========================
## Import Required Libraries
##==========================
import time
import uuid
from qdrant_client.models import PointStruct
from typing import Dict,Optional,Any,List
import json
import yaml
from loguru import logger
from collections import Counter,defaultdict
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from pathlib import Path


##============================
## User Define Python Modules
##============================
from src.config import _TRANSCRIPT_DIR
from src.agents.prompts.system_prompts import _CAG_PROBLEM_CLASSIFY
from src.infrastructure.llm.llm_providers import _llm_access_provider
from src.infrastructure.llm.embeddings import _access_embedding_model,_generate_embeddings
from src.agents.guardrails import SecurityGuardrails
from src.config import _CAG_COLLECTION_NAME,_MAX_CACHE_SIZE,_EMB_BATCH_SIZE,_load_yaml
from src.infrastructure.db.qdrant_client import (
    _ensure_collection,
    _collection_exist,
    _delete_collection,
    _count_points,
    _get_qdrant_client
    )

##======================
## Root Directory
##======================
_PROJECT_ROOT=Path(__file__).parent.parent.parent.parent
_CONFIG_DIR=_PROJECT_ROOT / "config"

##===========================
## Pydantic Models
##=========================
class CAGClassification(BaseModel):

    incident_type:str=Field(
        description="""
        Type of incident (one of the allowed values)
        PASSWORD LOCKOUT | VPN AUTHENTICATION | MFA FAILURE |
        ACCESS DENIED | ACCOUNT PROVISIONING | OTHER
        """
    )

    incident_name:str=Field(
        description="One sentence description of the incident"
    )

    confidence:str=Field(
        description="Confidence level: high | medium | low",
        pattern="high|medium|low"
    )


##===========================
## CAG Problem Classfication
##===========================
class CAGProblemClassifier:
    def __init__(
        self,
        provider:str="groq",
        tier:str="general",
        model:str="llama-3.1-8b-instruct"
        ):
        self.provider=provider
        self.tier=tier
        self.model=model
        self.guardrails=SecurityGuardrails()

        self.output_parser=PydanticOutputParser(
            pydantic_object=CAGClassification
        )

        self.llm=_llm_access_provider(
            provider=self.provider,
            tier=self.tier,
            model=self.model
        )._get_client()
    
    def _build_cag_lcel(
        self,
        template:str=_CAG_PROBLEM_CLASSIFY
    ):

        try:
            logger.debug(
                "Building LCEL Chain"
            )

            cag_prompt=ChatPromptTemplate.from_messages(
                [
                    ("system",template),
                    ("human","{incident}")
                ]
            )

            cag_chain=(
                cag_prompt |
                self.llm |
                self.output_parser
            )

            logger.success(
                "LCEL Chain built successfully"
            )

            return cag_chain
        
        except Exception:
            logger.exception(
                "Failed to build LCEL Chain"
            )

            raise
    
    def _group_incidents(self,incident:str) -> str:
        
        try:
            logger.info(
                "Grouping the incident"
            )

            cag_chain=self._build_cag_lcel()

            result=cag_chain.invoke(
                {
                    "incident":incident
                }
            )

            logger.success(
                "Incident grouped successfully"
            )

            return result
        
        except Exception:
            logger.exception(
                "Failed to group incident"
            )

            raise
   
##=========================
## Filter Type 1 Incidents
##=========================
def _filter_type_1(
    dir:str=_TRANSCRIPT_DIR
    ) -> List[Dict[str,Any]]:

    try:

        logger.info(
            "Loading distilled memories from {}",
            dir
        )

        type_1_incidents=[]

        with open(dir,"r",encoding="utf-8") as f:
            memories=json.load(f)

        for memory in memories:
            memory = json.loads(memory) if isinstance(memory,str) else memory
            content=memory.get("content",{})
            content = json.loads(content) if isinstance(content,str) else content
            
            if content.get("ticket_type")=="access_identity":
                type_1_incidents.append({
                    "ticket_type":content.get("ticket_type"),
                    "problem":content.get("problem"),
                    "answer":content.get("resolution") ,
                    "root_cause":content.get("root_cause")      
                })
        
        logger.success(
            "Found {} Type-1 incidents",
            len(type_1_incidents)
        )
        
        return type_1_incidents

    except FileNotFoundError:
        logger.exception(
            "Memory file not found"
        )

        return []

    except json.JSONDecodeError:
        logger.exception(
            "Invalid JSON format"
        )

        return []
    
    except Exception:
        logger.exception(
            "Failed to filter Type-1 incidents"
        )

        return []


##======================
## Global Singleton Instance
##======================
_cag_store:Optional[CAGProblemClassifier]=None

def _store_provider(
    provider:Optional[str]="groq",
    tier:Optional[str]="general",
    model:Optional[str]="llama-3.1-8b-instant"
    ) -> CAGProblemClassifier:
    try:
        global _cag_store

        if _cag_store is not None:
            return _cag_store
        
        _cag_store = CAGProblemClassifier(
            provider=provider,
            tier=tier,
            model=model
        )

        logger.success(
            "CAG Problem Classifier Provider initialized successfully"
        )

        return _cag_store

    except Exception:
        logger.exception(
            "Failed to initialize CAG Problem Classifier Provider"
        )

        raise

##=====================
## Batch Classification
##=====================
def _batch_classify_incidents(
    )->Dict[str,Any]:
    try:
        classified_incidents:List[Dict[str,Any]]=[]
        type_1_incidents=_filter_type_1()
        
        for incident in type_1_incidents:

            category = _store_provider()._group_incidents(
                incident=incident["problem"]
            )

            category= category if isinstance(category,str) else category

            classified_incidents.append({
                "problem":incident["problem"],
                "answer":incident["answer"],
                "problem_category":category.incident_type
            })

        logger.success(
            "Grouped {} incidents",
            len(classified_incidents)
        )
  
        return classified_incidents
    except Exception:
        logger.exception(
            "Failed to batch classify incidents"
        )

        raise

##==================================
## Sotre Classified Incident (YAML)
##==================================

def _group_incidents_for_yaml():
    classified_incidents = _batch_classify_incidents()
    grouped = defaultdict(list)

    for incident in classified_incidents:
        grouped[
            incident["problem_category"]
        ].append(
            {
                "question": incident["problem"],
                "answer": incident["answer"]
            }
        )
    return dict(grouped)

def _store_incidents(
    file_name: str = "faqs.yaml"
) -> None:

    try:
        grouped_incidents = (
            _group_incidents_for_yaml()
        )
        file_path =_CONFIG_DIR / file_name

        with open(file_path,"w",encoding="utf-8") as f:
            yaml.safe_dump(
                grouped_incidents,
                f,
                sort_keys=False,
                allow_unicode=True
            )

        total_questions = sum(
            len(v)
            for v in grouped_incidents.values()
        )

        logger.success(
            "Stored {} Q&A pairs across {} categories into '{}'",
            total_questions,
            len(grouped_incidents),
            file_path
        )

    except Exception:
        logger.exception(
            "Failed to store incidents to YAML"
        )
        raise


##========================
## CAG Store FAQ Incidents
##========================
class CAGStore:
    def __init__(
        self,
        model:str="openai/text-embedding-3-small",
        cag_collection:Optional[str]=None,
        max_cache_size:Optional[int]=None
        ):

        self.embedding_model=_access_embedding_model(model_name=model)._access_embedding_model()
        self.cag_collection=cag_collection if cag_collection is not None else _CAG_COLLECTION_NAME
        self.max_cache_size=max_cache_size if max_cache_size is not None else _MAX_CACHE_SIZE

        if _collection_exist(self.cag_collection):
            _delete_collection(self.cag_collection)
        
        _ensure_collection(
          collection_name=self.cag_collection
        )
    
    def _load_faqs(
        self,
        file_name:str="faqs.yaml"
        ) ->Dict[str,Any]:

        try:
            logger.info(
                "Loading FAQs from {}",
                file_name
            )
            return _load_yaml(filename=file_name)
        except Exception:
            logger.exception(
                "Failed to load FAQs from {}",
                file_name
            )
            raise
    
    def _is_cache_full(
        self,
        collection_name:Optional[str]=None
    ) -> bool:
        try:
            logger.info(
                "Getting points count from CAG collection"
            )
            cag_count=_count_points(
                collection_name=collection_name if collection_name is not None else self.cag_collection
            )

            logger.info(
                "Current cache size: {} / {}",
                cag_count,
                self.max_cache_size
            )
            
            return cag_count> self.max_cache_size
        except Exception:
            logger.exception(
                "Failed to get points count from CAG collection"
            )
            raise
    
    def _build_points(
        self,
        faqs: Dict[str, Any]
    ) -> List[PointStruct]:

        try:
            points = []

            for category, qa_pairs in faqs.items():
                for qa in qa_pairs:
                    problem = qa.get("question","")
                    answer = qa.get("answer","")

                    embedding_text = f"""
                    Category: {category}

                    Problem: {problem}
                    """
                    vector = (
                        _generate_embeddings(
                            text=embedding_text
                        )
                    )
                    points.append(
                        PointStruct(
                            id=str(
                                uuid.uuid4()
                            ),
                            vector=vector,
                            payload={
                                "category":category,
                                "problem": problem,
                                "answer":answer,
                                "time_store":time.time()
                            }
                        )
                    )

            logger.success(
                "Built {} CAG points",
                len(points)
            )

            return points

        except Exception:

            logger.exception(
                "Failed building points"
            )

            raise
    
    def _store_points(
        self,
        points: List[PointStruct],
        batch_size:int=_EMB_BATCH_SIZE
    ) -> None:

        try:
            if not points:
                logger.warning("No points available for storage")
                return
            
            client = _get_qdrant_client()
            for i in range(0,len(points),batch_size):
                batch=points[i:i+batch_size]
                client.upsert(
                    collection_name=self.cag_collection,
                    points=batch,
                    wait=True
                )

            logger.success(
                "Stored {} points into '{}'",
                len(points),
                self.cag_collection
            )

        except Exception:
            logger.exception(
                "Failed storing CAG points"
            )

            raise
    
    def _build_cag_collection(
        self,
        file_name: str = "faqs.yaml",
        collection_name:str=_CAG_COLLECTION_NAME
    ) -> Dict[str, Any]:

        start_time = time.time()
        try:
            logger.info("=" * 80)
            logger.info("CAG BUILD STARTED")

            if self._is_cache_full():
                logger.warning("Cache size limit reached")
                return {
                    "status": "skipped",
                    "reason": "cache_full",
                    "collection": self.cag_collection
                }

            faqs = self._load_faqs(
                file_name=file_name
            )

            points = self._build_points(
                faqs=faqs
            )

            exist_points=_count_points(collection_name=collection_name)

            if (len(points) + exist_points) > self.max_cache_size:
                logger.warning("Cache size limit reached")
                return {
                    "status":"skipped",
                    "reason":"cache_full",
                    "collection":self.cag_collection
                }

            self._store_points(
                points=points
            )

            elapsed = round(time.time()-start_time,2)
            return {
                "status":"success",
                "collection":self.cag_collection,
                "points_created":len(points),
                "execution_time":elapsed
            }

        except Exception:
            logger.exception("Failed building CAG collection")
            raise

##======================================
## Global Singleton CAG Store Function
##======================================
_cag_store:Optional[CAGStore]=None

def _get_cag_store(
    model:str="openai/text-embedding-3-small",
    cag_collection:Optional[str]=None,
    max_cache_size:Optional[int]=None
) -> CAGStore:

    global _cag_store
    if _cag_store is not None:
        return _cag_store

    _cag_store = CAGStore(
        model=model,
        cag_collection=cag_collection,
        max_cache_size=max_cache_size
    )
    return _cag_store


##=======================
## Main Execution
##=======================
if __name__=="__main__":
    _get_cag_store()._build_cag_collection()


    