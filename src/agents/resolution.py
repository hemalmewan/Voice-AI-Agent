##============================
## Import Required Libraries
##============================
import time
from typing import Dict,Any,Optional
from loguru import logger
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser


##===========================
## User Define Python Modules
##===========================
from src.agents.prompts.system_prompts import _RESOLUTION_PROMPT
from src.infrastructure.llm.llm_providers import _llm_access_provider

##=========================
## Ticket Resolution Agent
##=========================
class ResolutionAgent:
    def __init__(
        self,
        llm:Any=None
        ):

        self.llm=(
            llm 
            if llm is not None 
            else _llm_access_provider(
                 provider='groq',
                 model="llama-3.3-70b-versatile",
                 tier="strong"
            )
        )._get_client()

        self.chain=self._build_chain()

    def _build_chain(
        self,
        template:str=_RESOLUTION_PROMPT
        ):

        prompt=ChatPromptTemplate.from_messages(
            [
               ("system",template),
               ("human","{investigation_context}")
            ]

        )

        return (
            prompt | self.llm | JsonOutputParser()
        )
    
    def _chain_invoke(
        self,
        context: Dict[str, Any]
        ) -> Dict[str, Any]:

        if not context:
            logger.error(
                "[ResolutionAgent] Investigation context is empty."
            )
            raise ValueError("Investigation context cannot be empty.")

        logger.info("=" * 60)
        logger.info("[ResolutionAgent] Starting Resolution Generation")
        logger.info("=" * 60)

        start = time.perf_counter()

        try:
            logger.debug(
                "[ResolutionAgent] Invoking LLM..."
            )
            result = self.chain.invoke(
                {
                    "investigation_context": context
                }
            )
            latency = time.perf_counter() - start
            logger.success(
                "[ResolutionAgent] Resolution generated successfully ({:.2f}s)",
                latency
            )
            logger.debug(
                "[ResolutionAgent] Human Escalation: {}",
                result.get("requires_human", False)
            )
            return result

        except ValueError:
            logger.exception(
                "[ResolutionAgent] Invalid investigation context."
            )
            raise

        except Exception:
            logger.exception(
                "[ResolutionAgent] Unexpected error while generating resolution."
            )
            raise

        finally:
            logger.info(
                "[ResolutionAgent] Finished."
            )
            logger.info("=" * 60)
        
        

            