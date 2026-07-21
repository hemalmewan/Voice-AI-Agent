##===========================
## Import Required Libraries
##===========================
import os
import sys
from loguru import logger
from mcp.server.fastmcp import FastMCP
from typing import Dict,Any,Optional

##=============================
## User Define Python Modules
##=============================
from src.services.cag_cache import CAGCache
from src.services.ingest_service.cag_store import CAGProblemClassifier
from src.infrastructure.llm.embeddings import _access_embedding_model

_SRC=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if _SRC not in sys.path:
    sys.path.insert(0,_SRC)

mcp=FastMCP("cag-mcp-server")

_cag_cache:CAGCache | None= None
_cag_classifier:CAGProblemClassifier | None= None


def _get_cache() -> CAGCache:
    global _cag_cache
    if _cag_cache is None:
        logger.info(
            "Initilizing the CAG cache inside the MCP server...."
        )
        _cag_cache=CAGCache(
            embedder=_access_embedding_model()._access_embedding_model()
        )
    return _cag_cache

def _get_classifier() -> CAGProblemClassifier:
    global _cag_classifier
    if _cag_classifier is None:
        logger.info(
            "Initilizing the CAG classifier inside the MCP server...."
        )
        _cag_classifier=CAGProblemClassifier()
    return _cag_classifier


@mcp.tool()
def _cag_get(incident_category:str,incident:str) -> Dict[str,Any]:
 
    try:
        logger.info(
            "Retrieving knowledge for incident | category:'{}' | desc:'{}'",
            incident_category,incident
        )

        cag_knowledge=_get_cache()._get_cache(
            incident_category=incident_category,
            incident=incident
        )

        if not cag_knowledge:
            logger.warning(
                "No CAG knowledge found for incident | category:'{}' | desc:'{}'",
                incident_category,incident
            )
            return {
                "answer":"No CAG knowledge found for incident | category:'{}' | desc:'{}'".format(incident_category,incident),
                "status":"failure",
                "hit":False,
                "score":0.0,
                "ts":0.0
            }
        
        return{
            "answer":cag_knowledge.get("answer"),
            "status":"success",
            "cache_hit":True,
            "category":cag_knowledge.get("problem_category"),
            "score":float(cag_knowledge.get("score",0.0)),
            "ts":float(cag_knowledge.get("ts",0.0))
        }
    except Exception:
        logger.exception(
            "Failed to retrieve knowledge for incident | category:'{}' | desc:'{}'",
            incident_category,incident
        )
        return {
            "answer":"Failed to retrieve knowledge for incident | category:'{}' | desc:'{}'".format(incident_category,incident),
            "status":"failure",
            "hit":False,
            "score":0.0,
            "ts":0.0
        }

@mcp.tool()
def _cag_group(incident:str) ->str:
    try:
        logger.info(
            "Grouping the incident | incident:'{}'",incident
        )

        group_result=_get_classifier()._group_incidents(
            incident=incident
        )

        if group_result is None:
            logger.warning(
                "Failed to group incident | incident:'{}'",incident
            )
            return "other"
        
        incident_category=group_result.get("incident_type","")

        logger.success(
            "Incident grouped successfully | incident:'{}' | category:'{}'",incident,incident_category
        )

        return incident_category

    except Exception:
        logger.exception(
            "Failed to group incident | incident:'{}'",incident
        )

        return "other"


@mcp.tool()
def _cag_set(incident:str,answer:str,incident_category:str)-> None:
    try:
        logger.info(
            "Setting the CAG | incident:'{}' | category:'{}' | answer:'{}'",
            incident,incident_category,answer
        )

        _get_cache()._add_cache(
            incident=incident,
            answer=answer,
            incident_category=incident_category
        )

        logger.success(
            "CAG set successfully | incident:'{}' | category:'{}' | answer:'{}'",
            incident,incident_category,answer
        )

    except Exception:
        logger.exception(
            "Failed to set CAG | incident:'{}' | category:'{}' | answer:'{}'",
            incident,incident_category,answer
        )

@mcp.tool()
def _cag_clear() -> str:
    try:
        logger.info(
            "Clearing all CAG entries from the CAG cache..."
        )

        _get_cache()._clear()

        return "CAG entries cleared successfully"

    except Exception as exc:
        logger.exception(
            "Failed to clear CAG entries from the CAG cache: {}", exc
        )
        return "Failed to clear CAG entries from the CAG cache: {}".format(exc)
    

##==============
## Entry Point
##==============
if __name__=="__main__":
    try:
        logger.info("Starting the CAG Cache MCP Server...")
        mcp.run()
    except Exception as exc:
        logger.exception(exc)


        









