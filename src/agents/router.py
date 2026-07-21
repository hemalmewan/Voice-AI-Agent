##============================
## Import Required Libraries
##============================
import time
from typing import Dict,Any,Optional,List
from loguru import logger
from pydantic import BaseModel,Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

##===========================
## User Define Python Modules
##===========================
from src.agents.prompts.system_prompts import _CLASSIFY_INCIDENT,_REFINE_INCIDENT
from src.infrastructure.llm.llm_providers import _llm_access_provider
from src.services.ingest_service.cag_store import CAGProblemClassifier



##================================================
## Pydantic Validation for Incident Classification
##================================================
class IncidentClassification(BaseModel):
    incident_type:str=Field(
        description="Type of incident"
        )
    incident_name:str=Field(
        description="Name of the incident"
        )
    confidence:str=Field(
        description="Confidence level for the classification"
        )
    needs_clarification:Optional[bool]=Field(
        description="Whether the incident needs clarification"
        )
    


##===================
## Triage Agent
##===================
class TriageAgent:
    def __init__(
        self,
        provider:Optional[str]=None,
        tier:Optional[str]=None,
        model_name:str="llama-3.1-8b-instant"
        ):

        logger.info(
            "Initializing TriageAgent | provider={} | tier={} | model={}",
            provider,
            tier,
            model_name
        )

        self.provider=provider
        self.tier=tier
        self.model_name=model_name

        try:
            self.llm=_llm_access_provider(
                provider=self.provider,
                tier=self.tier,
                model=self.model_name
            )._get_client()

            self.parser=PydanticOutputParser(
                pydantic_object=IncidentClassification
            )

            logger.success(
                "TriageAgent initialized successfully"
            )
        
        except Exception:
            logger.exception(
                "Failed to initialize TriageAgent"
            )

            raise
    
    def _build_triage_chain(
        self,
        template:str=_CLASSIFY_INCIDENT
        ):

        try:
            logger.debug("Building triage LCEL chain")

            classify_prompt_template=ChatPromptTemplate.from_messages(
                [
                    ("system",template),
                    ("human","{incident_description}"),
                ]
            )

            triage_chain=(
                classify_prompt_template 
                | self.llm 
                | self.parser
            )

            logger.debug(
                "Triage chain created successfully"
            )

            return triage_chain

        except Exception:
            logger.exception(
                "Failed to build triage chain"
            )

            raise
    
    def _classify_incident(
        self,
        incident_description: str
    ) -> IncidentClassification:

        start_time = time.time()

        try:

            logger.info(
                "Starting incident classification"
            )

            logger.debug(
                "Incident length={} chars",
                len(incident_description)
            )

            triage_chain = self._build_triage_chain()

            result = triage_chain.invoke(
                {
                    "incident_description":incident_description
                }
            )

            elapsed_time = round(time.time() - start_time,2)

            logger.success(
                "Incident classified successfully | type={} | confidence={} | duration={}s",
                result.incident_type,
                result.confidence,
                elapsed_time
            )

            return result

        except Exception:
            logger.exception(
                "Incident classification failed"
            )

            raise RuntimeError(
                "Unable to classify incident"
        )


##========================================
## Global Function for classify Incident
##========================================
def classify_incident(
    incident_description: str,
    provider:str="groq",
    tier: str="reasoning",
    model_name: str = "llama-3.3-70b-versatile"
) -> IncidentClassification:

    try:

        logger.info(
            "Running Triage Agent"
        )

        agent = TriageAgent(
            provider=provider,
            tier=tier,
            model_name=model_name
        )

        return agent._classify_incident(
            incident_description
        )

    except Exception:

        logger.exception(
            "Global incident classification failed"
        )

        raise


##=========================================
## Classify Type 1 incident for CAG cache
##=========================================
_cag_router:Optional[CAGProblemClassifier]=None

def _get_cag_router() -> CAGProblemClassifier:
    global _cag_router

    if _cag_router is not None:
        return _cag_router
    
    logger.info(
        "Initializing CAG Problem Classifier for caching Type 1 incidents"
    )

    _cag_router=CAGProblemClassifier(
        provider="groq",
        tier="general",
        model="llama-3.1-8b-instant"
    )

    logger.info(
        "CAG Problem Classifier initialized successfully"
    )
    
    return _cag_router

##================================================
## Pydantic Validation for Incident Refined
##================================================
class IncidentRefineResult(BaseModel):
    refined_incidents:Optional[List[Dict]]=Field(
        description="List of refined incidents"
    )

##============================
## Refine Ambiguos Incidents
##============================
class IncidentRefine:
    def __init__(self,
    provider:Optional[str]=None,
    tier:Optional[str]=None,
    model_name:str="llama-3.3-70b-versatile"
    ):

        self.provider=provider
        self.tier=tier
        self.model_name=model_name

        try:
            self.llm=_llm_access_provider(
                provider=self.provider,
                tier=self.tier,
                model=self.model_name
            )._get_client()

            self.parser=PydanticOutputParser(
                pydantic_object=IncidentRefineResult
            )

            logger.success(
                "IncidentRefine initialized successfully"
            )
        
        except Exception:
            logger.exception(
                "Failed to initialize IncidentClarify"
            )

            raise
    
    def _build_refine_chain(
        self,
        template:str=_REFINE_INCIDENT
        ):

        try:
            logger.debug("Building incident refine LCEL chain")

            refine_prompt_template=ChatPromptTemplate.from_messages(
                [
                    ("system",template),
                    ("human","""
                       Original Incident:
                       {original_incident}

                       Additional Information:
                       {additional_information}                    
                    """),
                ]
            )

            refine_chain=(
                refine_prompt_template 
                | self.llm 
                | self.parser
            )

            logger.debug("Incident Refine chain created successfully")

            return refine_chain

        except Exception:
            logger.exception("Failed to build incident refine chain")

            raise RuntimeError("Unable to build incident refine chain")
    
    def _refine_incident(
        self,
        incident_description:Dict[str,Any]
    )->IncidentRefineResult:

        start_time = time.time()

        try:

            logger.info(
                "Starting incident refine"
            )

            refine_chain = self._build_refine_chain()

            result = refine_chain.invoke(
                {
                    "original_incident":incident_description.get("original_incident"),
                    "additional_information":incident_description.get("additional_info")
                }
            )

            elapsed_time = round(time.time() - start_time,4)

            logger.success(
                "Incident refined successfully | duration={}s",
                elapsed_time
            )

            return result

        except Exception:
            logger.exception(
                "Incident refinement failed"
            )

            raise RuntimeError(
                "Unable to refine incident"
        )


##========================================
## Global Function for incident refinement
##========================================
_incident_refiner:Optional[IncidentRefine]=None

def _refine_incident_(
    provider:str="groq",
    tier: str="strong",
    model_name: str = "llama-3.3-70b-versatile"
) -> IncidentRefine:

    try:
        global _incident_refiner
        
        logger.info(
            "Running Incident Refine Agent"
        )

        if _incident_refiner is not None:
            return _incident_refiner

        _incident_refiner = IncidentRefine(
            provider=provider,
            tier=tier,
            model_name=model_name
        )

        return _incident_refiner

    except Exception:

        logger.exception(
            "Global incident refinement failed"
        )

        raise

