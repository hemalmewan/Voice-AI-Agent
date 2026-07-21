##===========================
## Import Required Libraries
##===========================
import os
import sys
from loguru import logger
from mcp.server.fastmcp import FastMCP
from typing import Dict,List,Any

##============================
## User Define Python Modules
##============================
from src.agents.tools.db_evidence import DatabaseEvidence
from src.memory.emp_sessions import EMPSession
from src.memory.schemas import SessionData

_SRC=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if _SRC not in sys.path:
    sys.path.insert(0,_SRC)

mcp=FastMCP(name="database-mcp-server")

_evidence: DatabaseEvidence | None=None
_sessions: EMPSession | None=None

def _db_evidence() -> DatabaseEvidence:
    global _evidence
    if _evidence is None:
        _evidence=DatabaseEvidence()
    
    return _evidence

def _emp_sessions() -> EMPSession:
    global _sessions
    if _sessions is None:
        _sessions=EMPSession()
    
    return _sessions


@mcp.tool()
def _get_evidence(incident:str) -> List[Dict[str,Any]]:

    try:
        logger.info(
            "Retrieving evidence from the database for incident: {}",
            incident
        )
        evidence = _db_evidence()._search_evidence(incident)

        if not evidence:
            logger.warning(
                "No evidence found from the database for incident {}",
                incident
            )
            return []
        
        logger.info(
            "Retrieved {} evidence items from the database for incident {}",
            len(evidence),
            incident
        )

        return evidence
    
    except Exception as exc:
        logger.exception(
            "Failed to retrieve evidence from the database for incident {}",
            incident
        )
        raise exc


@mcp.tool()
def _set_emp_session(session_id:str,session_data:SessionData) -> None:
    
    try:
        logger.info(
            "Setting the employee session in the database for session_id: {}",
            session_id
        )

        _emp_sessions()._add(
            session_id=session_id,
            session_data=session_data
        )

        logger.success(
            "Employee session set in the database for session_id: {}",
            session_id
        )

    except Exception as exc:
        logger.exception(
            "Failed to set the employee session in the database for session_id: {}",
            session_id
        )
        raise exc