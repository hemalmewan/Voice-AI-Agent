##==========================
## Import Required Libraries
##==========================
import uuid
from dataclasses import dataclass,field
from pydantic._internal._utils import Obj
from typing import List,Optional,Literal,Dict,Any
from loguru import logger


##=================================================
## Single Conversation Turn for Short Term Memory
##=================================================
@dataclass
class ConversationTurn:
    employee_id:str
    session_id:str
    conversation_history:List[Dict[str,Any]]
    incident_type:str
    type1_incident_category:str
    clarification_rounds:int
    cag_hit:bool
    status:str
    id:Optional[str]=None
    created_at:Optional[int]=None
    ttl_at:Optional[int]=None


    def to_dict(self) -> Dict:
        return{
            "id":self.id,
            "employee_id":self.employee_id,
            "session_id":self.session_id,
            "conversation_history":self.conversation_history,
            "incident_type":self.incident_type,
            "type1_incident_category":self.type1_incident_category,
            "clarification_rounds":self.clarification_rounds,
            "cag_hit":self.cag_hit,
            "status":self.status,
            "created_at":self.created_at,
            "ttl_at":self.ttl_at
        }
    
    @classmethod
    def from_dict(cls,data:Dict) -> 'ConversationTurn':
        return cls(
            id=data["id"],
            employee_id=data["employee_id"],
            session_id=data["session_id"],
            conversation_history=data["conversation_history"],
            incident_type=data["incident_type"],
            type1_incident_category=data["type1_incident_category"],
            clarification_rounds=data["clarification_rounds"],
            cag_hit=data["cag_hit"],
            status=data["status"],
            created_at=data["created_at"],
            ttl_at=data["ttl_at"]
            
        )


##=================================================
## Multiple Conversation Turn for Long Term Memory
##=================================================
@dataclass
class MemoryFact:
    incident:str
    incident_type:str
    cag_hit:bool
    root_cause:str
    resolution:str
    status:str
    id:Optional[str]=None
    employee_id:Optional[str]=None
    session_id:Optional[str]=None
    created_at:Optional[int]=None
    last_used_at:Optional[int]=None
    ttl_at:Optional[int]=None

    def to_dict(self) -> Dict:
        return{
            "id":self.id,
            "employee_id":self.employee_id,
            "session_id":self.session_id,
            "incident":self.incident,
            "incident_type":self.incident_type,
            "cag_hit":self.cag_hit,
            "root_cause":self.root_cause,
            "resolution":self.resolution,
            "status":self.status,
            "created_at":self.created_at,
            "last_used_at":self.last_used_at,
            "ttl_at":self.ttl_at
        }
    
    @classmethod
    def from_dict(cls,data:Dict) -> 'MemoryFact':
        return cls(
            id=data["id"],
            employee_id=data["employee_id"],
            session_id=data["session_id"],
            incident=data["incident"],
            incident_type=data["incident_type"],
            cag_hit=data["cag_hit"],
            root_cause=data["root_cause"],
            resolution=data["resolution"],
            status=data["status"],
            created_at=data["created_at"],
            last_used_at=data["last_used_at"],
            ttl_at=data["ttl_at"]
        )


##===========================
## Session Data Schema
##===========================
@dataclass
class SessionData:
    session_id:str
    employee_id:str
    created_at:Optional[int]=None
    last_used_at:Optional[int]=None


    def to_dict(self) -> Dict:
        return{
            "session_id":self.session_id,
            "employee_id":self.employee_id,
            "created_at":self.created_at,
            "last_used_at":self.last_used_at
        }
    
    @classmethod
    def from_dict(cls,data:Dict) -> 'SessionData':
        return cls(
            session_id=data["session_id"],
            employee_id=data["employee_id"],
            created_at=data["created_at"],
            last_used_at=data["last_used_at"]
        )

