##===========================
## Import Required Libraries
##===========================
import sys
from loguru import logger
import os
import sys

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
        incident="Employee is unable to access the VPN",
        emp_id="EMP-0001",
        session_id="session_3e14d652-4293-4261-8e14-cc337b012f2a"
    )