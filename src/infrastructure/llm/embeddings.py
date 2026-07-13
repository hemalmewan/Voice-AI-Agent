##===========================
## Import Required Libraries
##===========================
from typing import List
from langchain_openai import OpenAIEmbeddings
from loguru import logger
from typing import Optional,Dict,Any

##============================
## User Define Python Modules
##============================
from scripts.aws.aws_secret_handler import validate_secret
from src.config import (
    _EMB_BATCH_SIZE,
    _EMB_SHOW_PROGRESS,
    _BASE_URL,
    _PROVIDER,
    _EMB_TIER,
    _get_embedding_model
)


##========================
## Access Embedding Model
##========================
class Embeddings:

    def __init__(
        self,
        model_name:str="openai/text-embedding-3-small",
        provider:Optional[str]=None,
        tier:Optional[str]=None):

        self.model_name=model_name if model_name is not None else _get_embedding_model()
        self.provider=provider if provider is not None else _PROVIDER
        self.tier=tier if tier is not None else _EMB_TIER

        logger.info(
            f"Initialized Embeddings(model='{self.model_name}', provider='{self.provider}', tier='{self.tier}')"
        )

    def _access_embedding_model(
        self,
        provider:Optional[str]=None,
        batch_size:Optional[int]=None,
        show_progress:Optional[bool]=None
        ) ->OpenAIEmbeddings:

        provider=provider if provider is not None else self.provider
        batch_size=batch_size if batch_size is not None else _EMB_BATCH_SIZE
        show_progress=show_progress if show_progress is not None else _EMB_SHOW_PROGRESS


        logger.info(
            "Creating embedding client using provider '{}'",
            provider,
        )

        try:
            if provider =="openrouter":
                return OpenAIEmbeddings(
                    model=self.model_name,
                    base_url=_BASE_URL,
                    api_key=validate_secret(provider),
                    show_progress_bar=show_progress,
                    chunk_size=batch_size
                )
            elif provider=="openai":
                return OpenAIEmbeddings(
                    model=self.model_name,
                    show_progress_bar=show_progress,
                    chunk_size=batch_size,
                    api_key=validate_secret(provider),
                    base_url=_BASE_URL
                )


            raise ValueError(
                f"Provider '{provider}' is not supported"
            )

        except Exception:
            logger.exception(
                "Failed to create embedding client for provider '{}'",
                provider,
            )
            raise   


##===================
## Global Singleton
##===================
_embedding_access:Optional[Embeddings]=None

def _access_embedding_model(
    model_name:str="openai/text-embedding-3-small",
    provider:str="openrouter",
    tier:str="small"
)-> Embeddings:

    global _embedding_access

    if _embedding_access is not None:
        logger.debug("Reusing existing Embeddings singleton.")
        return _embedding_access

    logger.info("Creating Embeddings singleton.")
    
    _embedding_access=Embeddings(
        model_name=model_name,
        provider=provider,
        tier=tier
    )

    return _embedding_access


##=====================
## Generate Embeddings
##=====================
def _generate_embeddings(text:str) -> List[float]:
    try:
        embedding=_access_embedding_model()._access_embedding_model().embed_query(text)
        logger.info(f"Embeddings generated successfully for text: {text[:50]}...")
        return embedding
    except Exception as e:
        logger.error(f"Failed to generate embeddings for text: {text[:50]}...: {e}")
        raise

