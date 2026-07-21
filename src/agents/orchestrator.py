##===========================
## Import Required Libraries
##===========================
import asyncio
import time
import json
from loguru import logger
from langgraph.graph import StateGraph, END
from typing import Optional,Dict,Any
from langchain_core.messages import SystemMessage
from langchain_core.messages import message_to_dict

##===================================
## Import User Define Python Modules
##===================================
from src.agents.state import AgentState
from src.agents.router import TriageAgent,classify_incident, _get_cag_router,_refine_incident_
from src.services.cag_service import CAGService
from src.services.cag_cache import CAGCache
from src.services.rag_service import RAGService
from src.memory.st_memory import ShortTermMemoryStore
from src.memory.lt_memory import LongTermMemoryStore
from src.memory.schemas import ConversationTurn,MemoryFact,SessionData
from src.agents.investigator import InvestigatorExecution
from src.agents.resolution import ResolutionAgent
from src.memory.emp_sessions import EMPSession
from src.mcp_servers.mcp_tool_registry import MCPToolRegistry

_mcp_tool_registry: MCPToolRegistry | None = None

def _get_mcp() -> MCPToolRegistry:
    global _mcp_tool_registry
    if _mcp_tool_registry is None:
        _mcp_tool_registry=MCPToolRegistry()
    
    return _mcp_tool_registry

##=====================
## Global Variables
##=====================
_MAX_CLARIFICATION=3

##==========================
## Incident Orchestrator Class
##==========================
class IncidentOrchestrator:
    def __init__(
        self,
        provider:Optional[str]=None,
        tier:Optional[str]=None,
        model_name:str="llama-3.1-8b-instant"
        ):

        logger.info(
            "Initializing IncidentOrchestrator...."
        )

        self.provider=provider
        self.tier=tier
        self.model_name=model_name
        self.cag_cache=CAGService(cache=CAGCache())
        self.rag=RAGService()
        self.st_store=ShortTermMemoryStore()
        self.lt_store=LongTermMemoryStore()
        self.emp_session=EMPSession()

        try:
            self.graph=self._build_graph()

            logger.success(
                "IncidentOrchestrator initialized successfully"
            )

        except Exception:
            logger.exception(
                "Failed to initialize IncidentOrchestrator"
            )

            raise
    
    def _build_graph(self):
        workflow=StateGraph(AgentState)

        logger.info("Registering graph nodes")
        
        ##workflow.add_node("emp_details",self._emp_details)
        workflow.add_node("retrieve_past_context",self._retrieve_past_context)
        workflow.add_node("triage",self._triage_agent)
        workflow.add_node("clarification",self._clarification)
        workflow.add_node("refined",self._refined_incident)
        workflow.add_node("incident_classifier",self._incident_classifier)


        workflow.add_node("cag",self._cag_retrievel)

        workflow.add_node("investigator",self._investigator)
        workflow.add_node("resolution",self._resolution)

        workflow.add_node("human",self._human_escalation)
        workflow.add_node("session_store",self._session_store)
        workflow.add_node("st_update",self._st_update)
        workflow.add_node("lt_update",self._ltm_update)


       ## workflow.set_entry_point("emp_details")
        workflow.set_entry_point("session_store")
        workflow.add_edge("session_store","retrieve_past_context")
        workflow.add_edge("retrieve_past_context","triage") 
        workflow.add_conditional_edges(
            "triage",
            self._route_after_triage,
            {
                "clarification":"clarification",
                "incident_classifier":"incident_classifier"
            }
        )

        workflow.add_conditional_edges(
            "clarification",
            self._route_after_clarification,
            {
                "human":"human",
                "refined":"refined"
            }
        )
        workflow.add_edge("refined","triage")
        
        workflow.add_conditional_edges(
            "incident_classifier",
            self._route_incident,
            {
                "cag":"cag",
                "investigator":"investigator"
            }
        )
        workflow.add_conditional_edges(
            "cag",
            self._route_after_cag,
            {
                "hit":"st_update",
                "miss":"investigator"
            }
        )

        workflow.add_edge("investigator","resolution")
        workflow.add_conditional_edges(
            "resolution",
            self._route_after_resolution,
            {
                "human":"human",
                "memory_update":"lt_update"
            }
        )

        workflow.add_edge("human","st_update")
        workflow.add_edge("lt_update","st_update")
        workflow.add_edge("st_update",END)

        
        logger.info("Compiling workflow")
        return workflow.compile()

    def run(
        self,
        incident_description:Optional[str]=None,
        emp_id:Optional[str]=None,
        session_id:Optional[str]=None
        ):
        logger.info(
            "Starting incident orchestration | incident='{}'",
            incident_description
        )

        try:
            result=self.graph.invoke(
                {
                    "incident":incident_description,
                    "employee_id":emp_id,
                    "session_id":session_id,
                    "messages":[],
                    "clarification_rounds":0,
                    "incident_type":None,
                    "confidence":None,
                    "needs_clarification":False,
                    "incident_category":None,
                    "type1_incident_category":None,
                    "cag_hit":False,
                    "cag_answer":None,
                    "investigator_report":[],
                    "root_cause":None,
                    "final_answer":None,
                    "escalate_to_human":False,
                    "status":None
                }
            )
            
            logger.success(
                "Incident orchestration completed successfully"
            )

            return result
        
        except Exception:
            logger.exception(
                "Incident orchestration failed"
            )
            raise
    
    # def _emp_details(self,state:AgentState) -> Dict:
    #     emp_id=input(f"Enter your employee id: ")
    #     session_id=input(f"Enter your session id: ")
    #     incident=input("Enter the incident description: ")
    #     return{
    #         "employee_id":emp_id,
    #         "session_id":session_id,
    #         "incident":incident,
    #         "messages":[
    #             {
    #                 "role":"user",
    #                 "content":incident
    #             }
    #         ]
    #     }
    
    def _retrieve_past_context(self,state:AgentState) -> Dict:

        logger.info(
            "Loading short-term memory | session={}",
            state["session_id"]
        )
        try:
            # st_session_history=await _get_mcp().call(
            #     tool_name="_get_st",
            #     employee_id=state["employee_id"],
            #     session_id=state["session_id"]
            # )

            st_session_history= self.st_store._recent(
                employee_id=state["employee_id"],
                session_id=state["session_id"]
            )

            logger.success(
                "Loaded {} conversation turns",
                len(st_session_history)
            )
            conversation_history=[]
            if st_session_history:
                for history in st_session_history:
                    history=(
                        json.loads(history)
                        if isinstance(history,str) else
                        history
                    )
                    conversation_history.extend(history.get("conversation_history",[]))

                return{
                    "messages":[
                         SystemMessage(
                            content=f"past context:\n{conversation_history}"

                         )    
                    ]
                }

            return{
                "messages":[
                   SystemMessage(
                    content=f"Past context: No past context from this session {state['session_id']}"
                   )
                ]
            }
        
        except Exception:
            logger.exception(
                "Failed to retrieve session context"
            )

            return{
                "st_past_context":[]
            }
        

    def _triage_agent(self,state:AgentState) -> Dict:
        try:
            agent_result=classify_incident(
                incident_description=state["incident"]
            )

            if agent_result is None:
                raise ValueError("Empty triage response")
            
            agent_result=(
                json.loads(agent_result)
                if isinstance(agent_result,str) 
                else agent_result
            )

            logger.debug(
                "Triage result: {}",
                agent_result
            )
            logger.success("Triage completed")
            return{
                "incident_type":agent_result.incident_type,
                "confidence":agent_result.confidence,
                "needs_clarification":agent_result.needs_clarification,
                "messages":[
                    SystemMessage(
                        role="assistant",
                        content=f"""
                        Incident Category Triage agent clasified:{agent_result.incident_type}
                        Incident Clarification Needed:{agent_result.needs_clarification}
                        """
                    )
                ]
            }
        except Exception:
            logger.exception("Triage agent failed for incident: {}",
                state["incident"]
            )
            raise
    
    def _route_after_triage(self,state:AgentState) -> str:
        if state["needs_clarification"]:
            return "clarification"
        
        return "incident_classifier"
    
    def _clarification(self,state:AgentState):
        rounds=state.get("clarification_rounds",0)+1
        logger.warning(
            "Clarification required | round={}",
            rounds
        )
        return{
            "clarification_rounds":rounds
        }

    def _route_after_clarification(self,state:AgentState) ->str:
        if state["clarification_rounds"] > _MAX_CLARIFICATION:
            return "human"
        
        return "refined"

    def _refined_incident(self,state:AgentState) -> Dict:

        try:
            refine_msg=input(
                f"\n Iteration: {state['clarification_rounds']}: Please provide the incident in more details: \n"
                )
            refined_result=_refine_incident_()._refine_incident(
                incident_description={
                    "original_incident":state["incident"],
                    "additional_info":refine_msg
                }
            )
        
            best_incident_name=None
            max_score=0.0

            for incident in refined_result:
                incident = (
                    json.loads(incident) 
                    if isinstance(incident, str) 
                    else incident
                    )
                score = incident.get("score",0.0)

                if score >= max_score:
                    max_score = score
                    best_incident_name = incident.get("incident")
                
            if best_incident_name is None:
                raise RuntimeError(
                    "No best incident found after refinement. Refined results: {}",
                    refined_result
                    )
            
            logger.success(
                "Incident refined | incident={} | score={}",
                best_incident_name,
                max_score
            )
        
            return {
                "incident":best_incident_name,
                "messages":[
                    {
                        "role":"user",
                        "content":refine_msg
                    },
                    {
                        "role":"assistant",
                        "content":f"""
                        The incident has been refined to: "{best_incident_name}"
                        Confidence Score: {max_score}
                        """
                    }
                ]
            }
        
        except Exception:
            logger.exception(
                "Incident refinement failed for incident: {}",
                state["incident"]
            )
            raise
    
    def _incident_classifier(self,state:AgentState):

        logger.info("Classifying incident category")
        category=state["incident_type"]

        logger.success(
            "Incident category classified | category={}",
            category
        )
        return {
            "incident_category":category
        }
    
    
    def _route_incident(self,state:AgentState) -> str:
        if state["incident_category"] =="access_identity":
            return "cag"
        
        return "investigator"
    
    def _cag_retrievel(self,state:AgentState) -> Dict:
        logger.info("Searching CAG cache")
        try:
            # cag_router_result=await _get_mcp().call(
            #     tool_name="_cag_group",
            #     incident=state["incident"]
            # )

            cag_router_result=_get_cag_router()._group_incidents(
                incident=state["incident"]
            )
            
            cag_router_result=json.loads(cag_router_result) if isinstance(cag_router_result,str) else cag_router_result
            incident_type_1=cag_router_result.incident_type

            logger.info("Classified Type 1 incident {}=",incident_type_1)

            # cag_result= await _get_mcp().call(
            # tool_name="_cag_get",
            # incident_category=incident_type_1,
            # incident=state["incident"]
            # )

            cag_result=self.cag_cache._generate(
                incident_category=incident_type_1,
                incident=state["incident"]
            )
            cag_result=json.loads(cag_result) if isinstance(cag_result,str) else cag_result
            logger.info(
                "CAG lookup completed | cache_hit={}",
                cag_result.get("cache_hit")
            )
            
            return{
                "type1_incident_category":incident_type_1,
                "cag_answer":cag_result.get("answer","As an IT Assistant, I haven't encounter this incident before"),
                "cag_hit":cag_result.get("cache_hit"),
                "final_answer":cag_result.get("answer"),
                "status": "FAQ",
                "messages":[
                    SystemMessage(
                        role="assistant",
                        content=f"""
                            Type 1 Sub Incident Category: {incident_type_1}
                            CAG Cache Hit: {cag_result.get("cache_hit",False)}
                            CAG Answer: {cag_result.get("answer","As an IT Assistant, I haven't encounter this incident before")}
                        """
                    )
                ]
            }
        
        except Exception:
            logger.exception(
                "CAG retrieval failed for incident: {}",
                state["incident"]
            )
            raise
    
    def _route_after_cag(self,state:AgentState) -> str:
        if state["cag_hit"]:
            logger.success("CAG Cache HIT")
            return "hit"
        
        logger.warning("CAG Cache MISS")
        return "miss"

    
    def _investigator(self,state:AgentState)->Dict:
        logger.info("Investigating incident...")

        investigator=InvestigatorExecution(
            incident=state["incident"],
            emp_id=state["employee_id"],
            session_id=state["session_id"],
            incident_category=state["incident_category"]
        )

        report=asyncio.run(
            investigator._execute()
            )
        
        if report is None:
            logger.error(
                "[Investigator] Investigation failed."
            )

            raise RuntimeError(
                "Investigation report is empty."
            )

        return {
            "investigator_report":report,
            "messages":[
                SystemMessage(
                    role="assistant",
                    content=f"""
                        Incident Investigation Report:\n
                        {report}
                    """
                )
            ]
        }
    
    def _resolution(self,state:AgentState) -> Dict:
        self.resolution=ResolutionAgent()

        logger.info("Generating resolution context...")
        
        resolution_context=self.resolution._chain_invoke(
            context=state["investigator_report"]
        )

        logger.info("Resolution Context {}=",resolution_context)

        if not resolution_context:
            logger.error(
                "[Resolution] Empty response received."
            )
            raise RuntimeError("No response from ResolutionAgent")
        
        resolution_context=(
            json.loads(resolution_context) 
            if isinstance(resolution_context,str) 
            else resolution_context
        )
        logger.success(
            "Resolution step completed"
        )

        return {
            "final_answer":resolution_context.get("final_response"),
            "escalate_to_human":resolution_context.get("requires_human",True),
            "root_cause":resolution_context.get("root_causes",[]),
            "status":"resolution",
            "messages":[
                SystemMessage(
                    role="assistant",
                    content=f"""
                    Resolution Agent Final Response:
                    {resolution_context.get("final_response")},

                    Human Escalation Needed: {resolution_context.get("requires_human")}
                    """
                )
            ]
        }
    
    def _route_after_resolution(self,state:AgentState) -> str:
        if state["escalate_to_human"]:
            return "human"
        
        logger.info("Incident resolved")
        return "memory_update"
      
    def _human_escalation(self,state:AgentState) -> Dict:

        logger.warning(
            "Escalating incident to human support"
        )
        return {
            "escalate_to_human":True,
            "status":"human_escalate",
            "final_answer":"This incident requires a human support engineer.",
            "messages":[
                SystemMessage(
                    role="assistant",
                    content="This incident requires a human support engineer. I'm transferring you now."
                )
            ]
        }
    
    def _session_store(self,state:AgentState) -> None:
        logger.info(
            "Initializing session storage | session_id={} | employee_id={}",
            state["session_id"],
            state["employee_id"],
        )

        try:
            #  await _get_mcp().call(
            #     tool_name="_set_emp_session",
            #     session_id=state["session_id"],
            #     session_data=SessionData(
            #         session_id=state["session_id"],
            #         employee_id=state["employee_id"]
            #     )
            # )

            self.emp_session._add(
                session_id=state["session_id"],
                session_data=SessionData(
                    session_id=state["session_id"],
                    employee_id=state["employee_id"]
                )
            )
        
        except Exception:
            logger.exception(
            "Failed to store session | session_id={} | employee_id={}",
                state["session_id"],
                state["employee_id"],
        )

            raise

    def _st_update(self,state:AgentState) -> Dict:
        logger.info("Persisting short-term memory")

        try:
            # await _get_mcp().call(
            #     tool_name="_set_st",
            #     session_id=state["session_id"],
            #     emp_id=state["employee_id"],
            #     conv_turn=ConversationTurn(
            #         session_id=state["session_id"],
            #         employee_id=state["employee_id"],
            #         conversation_history=json.dumps([message_to_dict(m) for m in state["messages"]]),
            #         incident_type=state["incident_type"],
            #         type1_incident_category=state["type1_incident_category"],
            #         clarification_rounds=state["clarification_rounds"],
            #         cag_hit=state["cag_hit"],
            #         status=state["status"],

            #     )
            # )

            self.st_store._add(
                session_id=state["session_id"],
                emp_id=state["employee_id"],
                conv_turn=ConversationTurn(
                    session_id=state["session_id"],
                    employee_id=state["employee_id"],
                    conversation_history=json.dumps([message_to_dict(m) for m in state["messages"]]),
                    incident_type=state["incident_type"],
                    type1_incident_category=state["type1_incident_category"],
                    clarification_rounds=state["clarification_rounds"],
                    cag_hit=state["cag_hit"],
                    status=state["status"],
            )
        )

            logger.success(
                "Session memory stored | session_id={} | emp_id={}",
                state["session_id"],
                state["employee_id"],
            )

            return {}
        
        except Exception:

            logger.exception(
                "Failed to store conversation"
            )
            return {}
    
    def _ltm_update(self,state:AgentState) -> None:
        logger.info("Updating long-term memory")

        try:
            # await _get_mcp().call(
            #     tool_name="_set_lt",
            #     emp_id=state["employee_id"],
            #     session_id=state["session_id"],
            #     facts=[MemoryFact(
            #         incident=state["incident"],
            #         incident_type=state["incident_type"],
            #         cag_hit=state["cag_hit"],
            #         root_cause=state["root_cause"],
            #         resolution=state["final_answer"],
            #         status=state["status"]
            #     )
            #     ]
            # )

            self.lt_store._upsert(
                emp_id=state["employee_id"],
                session_id=state["session_id"],
                facts=[MemoryFact(
                    incident=state["incident"],
                    incident_type=state["incident_type"],
                    cag_hit=state["cag_hit"],
                    root_cause=state["root_cause"],
                    resolution=state["final_answer"],
                    status=state["status"]
                )
                ]
            )

            logger.success(
                "Long term memory updated | session_id={} | emp_id={}",
                state["session_id"],
                state["employee_id"],
            )

            return {}

        except Exception:
            logger.exception(
                "Failed to update long term memory"
            )
            return {}
    







    




        
        
    





        





    

    

        


            
            





        


    
    