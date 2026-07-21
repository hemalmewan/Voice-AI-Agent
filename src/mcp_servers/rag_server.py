##===========================
## Import Required Libraries
##===========================
import os
import sys
from loguru import logger
from mcp.server.fastmcp import FastMCP
from typing import Dict,Any,Optional,List

##============================
## User Define Python Modules
##============================
from src.services.rag_service import RAGService
from src.memory.procedural_memory import ProceduralMemory

_SRC=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if _SRC not in sys.path:
    sys.path.insert(0,_SRC)

mcp=FastMCP("rag-mcp-server")

_rag_service:RAGService | None=None

def _get_rag() -> RAGService:
    global _rag_service
    if _rag_service is None:
        logger.info("Initilizing the RAG inside the MCP server.... ")
        _rag_service=RAGService()
    
    return _rag_service

@mcp.tool()
def _get_incident_kb(incident:str) -> Dict[str,Any]:
    try:
        logger.info(
            "Retrieving knowledge for incident | incident:'{}'",
            incident
        )
        
        relevant_knowledge = _get_rag()._generate(query=incident)
        
        knowledge_base = {
            "answer":relevant_knowledge.get("answer",""),
            "sources":relevant_knowledge.get("evidence",[]),
            "latency":relevant_knowledge.get("latency_seconds",0.0)
            }
        
        logger.success(
            "Retrieved knowledge entries for incident | incident:'{}'",
            incident
        )
        
        return knowledge_base
    
    except Exception as exc:
        logger.exception(
            "Failed to retrieve knowledge for incident | incident:'{}'",
            incident
        )
        return{
                "error": str(exc),
                "incident": incident
            }
    

##=====================
## Entry Point
##=====================
if __name__=="__main__":
    try:
        logger.info("Starting the Procedural Memory MCP Server....")
        mcp.run()
    except Exception as exc:
        logger.exception(exc)



