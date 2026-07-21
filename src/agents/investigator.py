##==========================
## Import Required Libraies
##==========================
import json
import time
import asyncio
from loguru import logger
from typing import Optional,Dict,Any,List
from pydantic import BaseModel,Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

##============================
## User Define Python Modules
##=============================
from src.services.rag_service import RAGService
from src.memory.lt_memory import LongTermMemoryStore
from src.agents.tools.db_evidence import DatabaseEvidence
from src.agents.prompts.system_prompts import _INVESTIGATOR_INFO
from src.infrastructure.llm.llm_providers import _llm_access_provider
from src.mcp_servers.mcp_tool_registry import MCPToolRegistry

_mcp_tool_registry: MCPToolRegistry | None = None

def _get_mcp() -> MCPToolRegistry:
    global _mcp_tool_registry
    if _mcp_tool_registry is None:
        _mcp_tool_registry=MCPToolRegistry()
    
    return _mcp_tool_registry


##======================================
## Pydantic Validation for Investigator
##======================================
class InvestigationResult(BaseModel):

    rag_answer:str=Field(
        description="""
          Procedural memory answer (RAG)
          Based on the user's incident 
        """
    )
    evidence:List[Dict[str,Any]]=Field(
        description="""
            Retreived evidences from procedural memory (RAG)
            Previous incidents that are similar to this one
        """
    )
    lt_memory_result:List[Dict[str,Any]]=Field(
        description="""
        Retrieved context/memories from long term memory for
        specific session id and employee id that are similar
        to current incident
        """
    )
    db_exe_result:List[Dict[str,Any]]=Field(
        description="""
        Retrived past incident details from 
        supabase database for particular user incident
        """
    )
    completed_tools:List[str]=Field(
        description="""
        List of tools that completed successfully"
        """
    )
    failed_tools:List[str]=Field(
       description="""
        List of tools that failed "
       """
    )
    latency_seconds:float=Field(
        description="""
            Total investigation time
        """
    )

##=====================
## Investigator Agent
##=====================
class Investigator:
    def __init__(
        self,
        incident:str,
        emp_id:str,
        session_id:str,
        incident_category:str
        ):

        self.incident=incident
        self.emp_id=emp_id
        self.session_id=session_id
        self.incident_category=incident_category
        self.rag_service=RAGService()
        self.lt_memory=LongTermMemoryStore()
        self.db_evidence=DatabaseEvidence()

        logger.info(
            "[Investigator] Initialized | employee={} | session={}",
            self.emp_id,
            self.session_id
        )
    
    async def _rag_toolkit(
        self,
        incident:Optional[str]=None
        ) -> Dict[str,Any]:
           
        incident = incident if incident is not None else self.incident
        logger.info(
            "[Investigator] Searching Procedural Memory..."
        )

        start=time.perf_counter()
        try:
            # rag_result= await _get_mcp().call(
            #     tool_name="_get_incident_kb",
            #     incident=incident      
            # )

            rag_result=self.rag_service._generate(
                    query=incident
                )

            latency=time.perf_counter() - start

            logger.success(
                "[Investigator] Procedural Memory Completed ({:.2f}s)",
                latency
            )

            return{
                "rag_answer":rag_result.get("answer",""),
                "evidence":rag_result.get("evidence",[]),
                "latency_seconds":latency
            }

        except Exception:
            logger.exception(
                "[Investigator] Failed to search Procedural Memory"
            )
            raise
    
    async def _lt_memory_toolkit(
        self,
        incident:Optional[str]=None,
        session_id:Optional[str]=None,
        emp_id:Optional[str]=None
        ) -> List[Dict[str,Any]]:

        incident = incident if incident is not None else self.incident
        session_id=session_id if session_id is not None else self.session_id
        emp_id=emp_id if emp_id is not None else self.emp_id

        logger.info(
            "[Investigator] Searching Long-Term Memory..."
        )

        start=time.perf_counter()

        try:
            # lt_memory_result=await _get_mcp().call(
            #     tool_name="_get_lt",
            #     incident=incident,
            #     session_id=session_id,
            #     emp_id=emp_id
            # )

            lt_memory_result=self.lt_memory._query(
                    query=incident,
                    session_id=session_id,
                    emp_id=emp_id
                )

            latency=time.perf_counter() - start

            logger.success(
                "[Investigator] LT Memory completed | memories={} | {:.2f}s",
                len(lt_memory_result),
                latency
            )

            return [
                json.loads(memory)
                if isinstance(memory,str)
                else memory
                for memory in lt_memory_result
            ]
        
        except Exception:
            logger.exception(
                "[Investigator] Failed to search Long-Term memory"
            )
            raise
    
    async def _db_toolkit(
        self,
        incident:Optional[str]=None,
        category:Optional[str]=None
        ) -> List[Dict[str,Any]]:

        incident=incident if incident is not None else self.incident
        category=category if category is not None else self.incident_category
        try:
            start=time.perf_counter()
            # db_result=await _get_mcp().call(
            #     tool_name="_get_evidence",
            #     incident=incident
            # )

            db_result=self.db_evidence._search_evidence(
                    incident=incident,
                    category=category
                )
        

            latency=time.perf_counter() - start
            logger.success(
                "[Investigator] Database Investigation completed | records={} | {:.2f}s",
                len(db_result),
                latency
            )
            return db_result
        except Exception:
            logger.exception(
                "[Investigator] Failed to search database evidence"
            )
            return []
    
    async def _investigate(self) -> InvestigationResult:

        logger.info("="*60)
        logger.info("[Investigator] Starting investigation for employee={}",self.emp_id)
        logger.info("="*60)

        overall_time=time.perf_counter()

        completed=[]
        failed=[]

        rag_task=asyncio.create_task(
            self._rag_toolkit()
        )

        lt_task=asyncio.create_task(
            self._lt_memory_toolkit()
        )

        db_task=asyncio.create_task(
            self._db_toolkit()
        )

        rag_result,lt_result,db_result=await asyncio.wait_for( 
            asyncio.gather(
                rag_task,
                lt_task,
                db_task,
                return_exceptions=True
            ),
            timeout=30
        )

        if isinstance(rag_result,Exception):
            failed.append("PROCEDURAL MEMORY")
            logger.error(
                "[Investigator] Procedural Memory failed: {}",
                rag_result
            )
            rag_answer=""
            evidence=[]
        
        else:
            completed.append("PROCEDURAL MEMORY")
            rag_answer=rag_result.get("rag_answer","")
            evidence=rag_result.get("evidence",[])
            
            logger.info(
                "[Investigator] Procedural Memory completed ({:.2f}s)",
                rag_result.get("latency_seconds",0)
            )
        
        if isinstance(lt_result,Exception):
            failed.append("LONG TERM MEMORY")
            logger.error(
                "[Investigator] Long-Term Memory failed: {}",
                lt_result
            )
            lt_memory_result=[]
        
        else:
            completed.append("LONG TERM MEMORY")
            lt_memory_result=lt_result
        
        if isinstance(db_result,Exception):
            failed.append("DB EXECUTION")       
            logger.error(
                "[Investigator] Database Execution failed:{}",
                db_result
            ) 
            db_exe_result=[]
        
        else:
            completed.append("DB EXECUTION")
            db_exe_result=db_result

        latency=time.perf_counter() - overall_time

        logger.success(
            "[Investigator] Investigation Completed ({:.2f}s)",
            latency
        )

        logger.info(
            "[Investigator] Completed Tools: {}",
            completed
        )

        if failed:
            logger.warning(
                "[Investigator] Failed Tools: {}",
                failed
            )
        
        logger.info("="*60)

        return InvestigationResult(
            rag_answer=rag_answer,
            evidence=evidence,
            lt_memory_result=lt_memory_result,
            db_exe_result=db_exe_result,
            completed_tools=completed,
            failed_tools=failed,
            latency_seconds=latency
        )
    

##===========================================================
## Investigation Execution (Synthesizes the output using LLM)
##============================================================
class InvestigatorExecution:

    def __init__(
        self,
        incident:str,
        emp_id:str,
        session_id:str,
        incident_category:str,
        investigator:Optional[Investigator]=None,
        llm:Optional[Any]=None,
        ):

        self.llm=llm or _llm_access_provider(
            provider="openrouter",
            tier="reasoning",
            model="openai/gpt-4.1"
        )._get_client()

        self.incident=incident
        self.emp_id=emp_id
        self.session_id=session_id
        self.category=incident_category

        self.investigator=Investigator(
            incident=self.incident,
            emp_id=self.emp_id,
            session_id=self.session_id,
            incident_category=self.category
        )

        self.chain = self._build_lcel_chain()

        logger.info(
            "[InvestigationExecution] Initialized | employee={} | session={}",
            emp_id,
            session_id
        )
    
    def _build_lcel_chain(
        self,
        template:str=_INVESTIGATOR_INFO
        ):

        prompt=ChatPromptTemplate.from_messages([
            ("system",template),
            ("human",
               """
                Current Incident: {incident}
                Procedural Memory: {rag_answer}
                Evidence:{evidence}
                Long Term Memory: {lt_memory_result}
                Database Execution: {db_exe_result}   
                
               """
            )
        ])

        return (
            prompt |
            self.llm |
            StrOutputParser()
        )
    
    async def _execute(self):

        logger.info("=" * 70)
        logger.info(
            "[InvestigationExecution] Starting Investigation Synthesis"
        )
        logger.info("=" * 70)

        try:
            result = await self.investigator._investigate()

            logger.success(
                "[InvestigationExecution] Evidence collected successfully."
            )

            logger.info(
                "[InvestigationExecution] Synthesizing evidence using GPT-4-1..."
            )

            report = await self.chain.ainvoke(
                {
                    "incident": self.incident,
                    "rag_answer": result.rag_answer,
                    "evidence":result.evidence,
                    "lt_memory_result": result.lt_memory_result,
                    "db_exe_result": result.db_exe_result,
                }
            )

            logger.success(
                "[InvestigationExecution] Investigation report generated successfully."
            )

            return report

        except asyncio.CancelledError:

            logger.warning(
                "[InvestigationExecution] Investigation cancelled."
            )
            raise

        except Exception:

            logger.exception(
                "[InvestigationExecution] Failed to generate investigation report."
            )
            raise

        finally:

            logger.info(
                "[InvestigationExecution] Finished."
            )
            logger.info("=" * 70)
    

    

    



        
        
        


        
            
    

    




            





