##===========================
## Import Required Libraries
##===========================
import sys
from loguru import logger
import os
import sys
import asyncio

# _ROOT_DIRECTORY=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# if _ROOT_DIRECTORY not in sys.path:
#     sys.path.insert(0,_ROOT_DIRECTORY)

##============================
## User Define Python Modules
##============================
from src.agents.orchestrator import IncidentOrchestrator

_orchestrator: IncidentOrchestrator | None=None

def _init_orchetrator()-> IncidentOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator=IncidentOrchestrator()
    
    return _orchestrator

##=====================================
## Test Function for LangGraph_Workflow
##=======================================
def _test_demo(incident:str,emp_id:str,session_id:str):
    try:

        orchestrator=_init_orchetrator()
        
        result=orchestrator.run(
            incident_description=incident,
            emp_id=emp_id,
            session_id=session_id
        )

        return result

    except Exception:
        logger.exception(
            "[LangGraph_Workflow] Failed to run workflow"
        )
        raise



##=====================
## Main Function
##=====================
if __name__=="__main__":
    _test_demo(
        incident="I was unable to authenticate due to MFA codes being invalid.",
        emp_id="EMP-0010",
        session_id="session_3v76h986-8036-1100-1j78-vv34h021f3n"
    )