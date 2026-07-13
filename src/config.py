##===========================
## Import Required Libraries
##===========================
import yaml
from pathlib import Path
import os
from typing import Optional,Dict,Any
from loguru import logger

##========================
## Project Root and Config
##========================
_PROJECT_ROOT=Path(__file__).parent.parent
_CONFIG_DIR="config"


##====================
## Load YAML Files
##====================
def _load_yaml(filename:str) -> Dict[str,Any]:
    file_path=_PROJECT_ROOT/_CONFIG_DIR/filename

    if not file_path.exists():
        logger.info(f"File '{file_path} not found.")
        return {}
    
    try:
        with open(file_path,"r") as file:
            data=yaml.safe_load(file)
        logger.info(f"File'{file_path}'loaded successfully.")
        return data
    except yaml.YAMLError as e:
        logger.error(f"Error parsing '{file_path}': {e}")
        return {}
    except Exception as e:
        logger.error(f"Unexpected error loading '{file_path}': {e}")
        return {}


##=================================================
## Get nested keys and values inside the YAML files
##=================================================
def _get_nested(data:Dict[str,Any],*keys,default=None)->Any:

    for key in keys:
        if isinstance(data,dict):
            data=data.get(key,default)
        
        else:
            return default
        
    return data if data is not None else default

##======================
## Get Chat Model
##======================
def _get_chat_model(
    provider:Optional[str]=None,
    tier:Optional[str]=None
    )-> str:

    try:
        provider=provider if provider is not None else _PROVIDER
        tier=tier if tier is not None else _TIER

        if provider is None or tier is None:
            raise ValueError("Provider or Tier is not specified.")
        
        model=_get_nested(_models,provider,"chat",tier,default="openai/gpt-4o-mini")

        if model is None:
            raise ValueError(f"Model not found for provider {provider} and tier {tier}")
        
        logger.info(f"Model {model} loaded successfully for provider {provider} and tier {tier}")
        return model
        
    except ValueError as e:
        logger.error(f"Error getting chat model: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error getting chat model: {e}")
        raise


##=====================
## Get Emebedding model
##=====================
def _get_embedding_model(
    provider:Optional[str]=None,
    tier:Optional[str]=None
    )-> str:

    try:
        provider=provider if provider is not None else _PROVIDER
        tier=tier if tier is not None else _TIER

        if provider is None or tier is None:
            raise ValueError("Provider or Tier is not specified.")
        
        model=_get_nested(_models,provider,"embedding",tier,default="embedding/text-embedding-3-small")

        if model is None:
            raise ValueError(f"Model not found for provider {provider} and tier {tier}")
        
        logger.info(f"Model {model} loaded successfully for provider {provider} and tier {tier}")
        return model
        
    except ValueError as e:
        logger.error(f"Error getting embedding model: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error getting embedding model: {e}")
        raise


##====================
## Access YAML Files
##====================
_param=_load_yaml("param.yaml")
_models=_load_yaml("models.yaml")

##========================
## Proivderconfigurations
##========================
_PROVIDER=_get_nested(_param,"provider","default",default="openrouter")
_TIER=_get_nested(_param,"provider","tier",default="general")
_BASE_URL=_get_nested(_param,"provider","base_url",default="https://openrouter.ai/api/v1/")

##=======================
## LLM Configurations
##=======================
_TEMPERATURE=_get_nested(_param,"llm","temperature",default=0.2)
_MAX_TOKENS=_get_nested(_param,"llm","max_tokens",default=2000)
_STREAMING=_get_nested(_param,"llm","streaming",default=False)

##==========================
## Embedding Configurations
##==========================
_EMB_TIER=_get_nested(_param,"embedding","tier",default="small")
_EMB_BATCH_SIZE=_get_nested(_param,"embedding","batch_size",default=20)
_EMB_SHOW_PROGRESS=_get_nested(_param,"embedding","show_progress",default=True)

##=====================
## Qdrant Collection
##=====================
_COLLECTION_NAME=_get_nested(_param,"qdrant","collection_name",default="incident_metadata")

##====================
## Access Data Directory
##====================
_DATA_DIR=_get_nested(_param,"data_dir",default="data/historical_transcripts")
_TRANSCRIPT_DIR=_get_nested(_param,"transcript_dir",default="data/extract_transcript/distill_transcript.json")

##=========================================================
## Embedding Dimention for OpenAI text-embedding-3-small
##=========================================================
_EMBEDDING_DIM=1536

##====================
## RAG Configurations
##====================
_SIMILARITY_THRESHOLD=_get_nested(_param,"rag","similarity_threshold",default=0.6)
_TOP_K=_get_nested(_param,"rag","top_k",default=4)

##======================
## CAG Configurations
##======================
_CAG_COLLECTION_NAME=_get_nested(_param,"cag","collection_name",default="cag_cache")
_CAG_SIMILARITY_SCORE=_get_nested(_param,"cag","similarity_threshold",default=0.75)
_CAG_TTL=_get_nested(_param,"cag","cache_ttl",default=86400)
_MAX_CACHE_SIZE=_get_nested(_param,"cag","max_cache_size",default=1000)

##======================================
## Access chat model and Embedding model
##======================================
_CHAT_MODEL=_get_chat_model()
_EMBEDDING_MODEL=_get_embedding_model()

##====================
## Access YAML Files
##====================

def _config() -> Dict[Any,str]:
    return _param

def _models() -> Dict[Any,str]:
    return _models
