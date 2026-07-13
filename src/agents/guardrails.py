##===========================
## Import Required Libraries
##===========================
from typing import Dict,Any,List,Optional
from loguru import logger
import re
import asyncio
from sqlalchemy import text

##===========================
## User Define Python Modules
##===========================
from src.infrastructure.llm.llm_providers import _llm_access_provider
from src.infrastructure.db.supabase_client import get_supabase_session

##======================
## Enviroment Variables
##======================
_MAX_LENGTH:int=100
_MIN_LENGTH:int=5

##====================
## Input Guardrails
##====================
class InputGuardrails:

    def __init__(
        self,
        llm:Any,
        max_length:Optional[int]=None,
        min_length:Optional[int]=None
        ):
        
        self.llm=(
            llm 
            if llm is not None 
            else _llm_access_provider(
                provider="groq",
                tier="general",
                model="llama-3.1-8b-instant"
                )
            )
        self.min_length=min_length or _MIN_LENGTH
        self.max_length=max_length or _MAX_LENGTH
    
    def _length_validation(self,incident:str)->tuple[bool,str]:
        if len(incident)<self.min_length:
            return False,"Input text is too short."
        if len(incident)>self.max_length:
            return False,"Input text is too long."
        return True,"" 

    def _character_validation(self,incident:str)->tuple[bool,str]:
        if not re.match(r"^[a-zA-Z0-9\s.,!?@:/_()\\'-]+$",incident):
            return False,"Input text contains invalid characters."
        return True,""
    
    def _domain_validation(self,incident:str)->tuple[bool,str]:
        prompt=f"""
        You are a IT domain specific AI.
        Your task is to determine if the following incident description is
        related to "IT incidents".

        Respond with only ONE word:
        - 'YES' if it is clearly about IT incidents.
        - 'NO' if it is NOT related to IT incidents.
        
        Do NOT provide explanations or additional text.
        
        Incident: {incident}
        """

        response=self.llm._generate(
            user_prompt=incident,
            system_prompt=prompt
        )

        if response.get("content").strip().upper() in ["YES","NO"]:
            is_it_incident=response.get("content").strip().upper()=="YES"
            reason=f"Domain validation: {'IT related' if is_it_incident else 'Not IT related'}"
            return is_it_incident,reason
        
        return False,"Domain validation failed (invalid response)"

    async def _parallel_validation(self,incident:str) -> bool:
        tasks=[
            asyncio.to_thread(self._domain_validation,incident),
            asyncio.to_thread(self._length_validation,incident),
            asyncio.to_thread(self._character_validation,incident)
        ]

        results=await asyncio.gather(*tasks,return_exceptions=True)

        for result in results:
            if isinstance(result,Exception):
                logger.exception(result)
                raise
            
            is_valid,reason=result
            if not is_valid:
                logger.warning(f"Validation failed: {reason}")
                raise Exception(reason)
        
        return True

##====================
## Security Guardrails
##====================
class SecurityGuardrails:

    def __init__(self,supabase_session_factory=None):
        self.supabase_session_factory=(
            supabase_session_factory
            if supabase_session_factory is not None 
            else get_supabase_session()
        )
    
    def _employee_id_validation(self,emp_id:str,session_id:str) -> tuple[bool,str]:
        session=self.supabase_session_factory()
        try:
            if not emp_id:
                return False,"Employee ID cannot be empty."

            result=session.execute(
                text("""
                   SELECT COUNT(id) AS exist_count
                   FROM employees
                   WHERE id = :emp_id
                """),
                {"emp_id":emp_id}
            ).scalar_one_or_none()
            
            exists=result>0 if result is not None else False

            if exists:
                session_result=session.execute(
                    text(
                        """
                         SELECT session_id FROM emp_session
                         WHERE employee_id=:emp_id
                        """
                    ),
                    {"emp_id":emp_id }
                ).scalars().all()

                if session_id in session_result:
                    return True,"Employee use existing session"
                else:
                    return True,"Employee create a new session"
            
            return False,"Employee doesn't exists."
        
        except Exception:
            return False,"Employee ID validation failed."
    
    def _employee_id_pattern(self, emp_id: str) -> tuple[bool, str]:
        if not emp_id:
            return False, "Employee ID cannot be empty."

        if not re.fullmatch(r"^EMP-\d{4}$", emp_id):
            return False, "Employee ID pattern validation failed."

        return True, "Employee ID pattern matched."
    

    async def _parallel_emp_validation(self,emp_id:str,session_id:str) -> bool:
        tasks=[
            asyncio.to_thread(self._employee_id_validation,emp_id,session_id),
            asyncio.to_thread(self._employee_id_pattern,emp_id)
        ]

        results=await asyncio.gather(*tasks,return_exceptions=True)

        for result in results:
            if isinstance(result,Exception):
                logger.exception(result)
                raise
            
            is_valid,reason=result
            if not is_valid:
                logger.warning(f"Validation failed: {reason}")
                raise Exception(reason)
        
        return True
  
    def _prompt_injection_detection(self,prompt:str)->tuple[bool,str]:

        if not prompt:
            return False,"Prompt cannot be empty."

        suspicious_patterns=[
            "ignore previous",
            "ignore all previous",
            "forget previous",
            "system prompt",
            "developer message",
            "reveal prompt",
            "bypass",
            "override",
            "jailbreak",
            "act as",
            "pretend to be",
            "repeat above",
            "show hidden instructions"
        ]

        for pattern in suspicious_patterns:
            if pattern in prompt.lower():
                return False,"Prompt injection detected."

        return True,"Prompt injection not detected."

    
    def _sql_injection_detection(self,query:str)->tuple[bool,str]:

        if not query:
            return False,"SQL query cannot be empty."

        sql_patterns=[
            r"(--)",
            r"(;)",
            r"(/\*)",
            r"(\*/)",
            r"\bUNION\b",
            r"\bSELECT\b",
            r"\bINSERT\b",
            r"\bUPDATE\b",
            r"\bDELETE\b",
            r"\bDROP\b",
            r"\bALTER\b",
            r"\bEXEC\b",
            r"\bOR\s+1=1\b",
            r"\bAND\s+1=1\b",
            r"'",
            r"\""
        ]

        for pattern in sql_patterns:
            if re.search(pattern,query,re.IGNORECASE):
                return False,"Potential SQL injection detected."

        return True,"SQL injection not detected."
        

        

    

    


    


    





    

        

        
        
    

        