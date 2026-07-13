##===========================
## Import Required Libraries
##===========================
from loguru import logger
from typing import Dict,Any,Optional
import time

##===========================
## User Define Python Modules
##===========================
from src.services.cag_cache import CAGCache

##================
## CAG Service
##================
class CAGService:
    def __init__(
        self, 
        cache:CAGCache
    ):
        self.cache=cache
    
    def _generate(
        self,
        incident_category:str,
        incident:str,
        use_cache:bool=True
    ) ->Dict[str,Any]:

        try:
            start_time=time.time()
            if use_cache:
                cache_result=self.cache._get_cache(
                    incident=incident,
                    incident_category=incident_category
                    )
                if cache_result:
                    latency_ms=((time.time()-start_time)*1000)
                    logger.info(
                        "CAG cache HIT (score={:.3f}) for: {}",
                        cache_result.get("score", 0),
                        incident[:60],
                    )

                    return {
                        "answer":cache_result.get("answer","no answer found"),
                        "latency_ms":latency_ms,
                        "cache_hit":True,
                        "source":"cached"
                    }
                
            logger.info(
                "CAG cache hit miss for incident: {} moving to Investigator agent",
                incident[:60]
            )

            return{
                "answer":None,
                "latency_ms":None,
                "cache_hit":False,
                "source":"investigator"
            }

            # rag_result=self.rag_service._generate(query=incident)

            # final_answer=rag_result.get("answer")
            # sources=rag_result.get("evidence",[])

            # logger.info(
            #     "CAG generated answer (Procedural): {}, latency_seconds={:.2f}",
            #     final_answer[:100],
            #     rag_result.get("latency_seconds", 0)
            # )

            # return{
            #     "answer":final_answer,
            #     "evidence":sources,
            #     "latency_seconds":rag_result.get("latency_seconds",0),
            #     "cache_hit":False,
            #     "source":"procedural"
            # }
        
        except Exception as exc:
            logger.exception(
                "Failed to generate CAG answer"
            )

            raise
    
    def _clear_cache(self) ->None:
        self.cache._clear()


__all__=["CAGService"]
            







            

            
            


    
