from typing import TypedDict
from typing import Optional,List,Dict,Any
from typing_extensions import Annotated

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):

    # Conversation Memory
    messages:Annotated[List[AnyMessage],add_messages]
    incident:Optional[str]

    ##clarification_history:List[Dict[str,Any]]

    # Session
    session_id: str
    employee_id: str

    # Triage
    incident_type: Optional[str]
    confidence: Optional[str]

    # Ambiguous Handling
    needs_clarification: bool
    clarification_rounds: int

    # Incident Classification(category)
    incident_category: Optional[str]

    # CAG
    type1_incident_category:Optional[str]
    cag_hit: bool
    cag_answer: Optional[str]

    # Investigator
    investigator_report:Optional[List[Dict[str, Any]]]

    # incidents root causes
    root_cause:Optional[List[str]]

    # Resolution
    final_answer: Optional[str]

    # Escalation
    escalate_to_human: bool

    # Memory Update
    ##should_distill: bool

    ## status of the workflow
    status:Optional[str]