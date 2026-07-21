##===========================
## Import Required Libraries
##===========================
import os
import sys
from loguru import logger
from mcp.server.fastmcp import FastMCP
from typing import Dict,Any,Optional,List,Iterable

##============================
## User Define Python Modules
##============================
from src.memory.lt_memory import LongTermMemoryStore
from src.memory.st_memory import ShortTermMemoryStore
from src.memory.schemas import ConversationTurn,MemoryFact

_SRC=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

mcp=FastMCP("memory-systems-server")

if _SRC not in sys.path:
    sys.path.insert(0,_SRC)

_lt_memory: LongTermMemoryStore | None=None
_st_memory: ShortTermMemoryStore | None=None

def _get_lt_memory() -> LongTermMemoryStore:
    global _lt_memory
    if _lt_memory is None:
        logger.info("Initialising the long term memory inside the MCP server....")
        _lt_memory=LongTermMemoryStore()
    return _lt_memory

def _get_st_memory() -> ShortTermMemoryStore:
    global _st_memory
    if _st_memory is None:
        logger.info("Initialising the short term memory inside the MCP server....")
        _st_memory=ShortTermMemoryStore()
    return _st_memory


@mcp.tool()
def _get_st(emp_id:str,session_id:str)-> List[Dict[str,Any]]:

    try:
        logger.info(
            "Retrieving recent conversations for Employee: {} | Session: {}",
            emp_id,
            session_id
        )
        retrive_st=_get_st_memory()._recent(
            emp_id,
            session_id
        )
        
        logger.info(
            "Retrieved {} recent chat records for Employee: {} | Session: {}",
            len(retrive_st),
            emp_id,
            session_id
        )
        return retrive_st
    
    except Exception as e:
        logger.error(
            "Error retrieving recent conversations for Employee: {} | Session: {} | Error: {}",
            emp_id,
            session_id,
            str(e)
        )
        return []

@mcp.tool()
def _set_st(emp_id:str,session_id:str,conv_turn:ConversationTurn) -> None:
    
    try:
        logger.info(
            "Saving conversation turn for Employee: {} | Session: {}",
            emp_id,
            session_id
        )
        _get_st_memory()._add(
            emp_id,
            session_id,
            conv_turn
        )
        logger.info(
            "Successfully saved conversation turn for Employee: {} | Session: {}",
            emp_id,
            session_id
        )
    except Exception as e:
        logger.error(
            "Error saving conversation turn for Employee: {} | Session: {} | Error: {}",
            emp_id,
            session_id,
            str(e)
        )


@mcp.tool()
def _get_lt(emp_id:str,session_id:str,incident:str) -> List[Dict[str,Any]]:
    try:
        logger.info(
            "Retrieving long conversations for Employee: {} | Session: {} | Incident: {}",
            emp_id,
            session_id,
            incident
        )
        retrive_lt=_get_lt_memory()._query(
            emp_id=emp_id,
            session_id=session_id,
            query=incident
        )
        logger.info(
            "Retrieved {} long  conversation records for Employee: {} | Session: {} | Incident: {}",
            len(retrive_lt),
            emp_id,
            session_id,
            incident
        )
        return retrive_lt

    except Exception as e:
        logger.error(
            "Error retrieving long conversations for Employee: {} | Session: {} | Incident: {} | Error: {}",
            emp_id,
            session_id,
            incident,
            str(e)
        )
        return []


@mcp.tool()
def _set_lt(emp_id:str,session_id:str,lt_turn:Iterable[MemoryFact]):
    try:
        logger.info(
            "Saving long conversations for Employee: {} | Session: {}",
            emp_id,
            session_id
        )
        _get_lt_memory()._upsert(
            emp_id,
            session_id,
            lt_turn
        )
        logger.info(
            "Successfully saved long conversations for Employee: {} | Session: {}",
            emp_id,
            session_id
        )
    except Exception as e:
        logger.error(
            "Error saving long conversations for Employee: {} | Session: {} | Error: {}",
            emp_id,
            session_id,
            str(e)
        )
    


##===============
## Entry Point
##===============
if __name__=="__main__":
    try:
        logger.info("Starting the Memory MCP Server...")
        mcp.run()
    except Exception as exc:
        logger.exception(exc)  