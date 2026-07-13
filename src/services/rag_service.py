##===========================
## Import Required Libraries
##===========================
import time
from loguru import logger
from typing import Dict,Optional,Any,List
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough,RunnableParallel,Runnable
from langchain_core.output_parsers import StrOutputParser
from langchain_core.retrievers import BaseRetriever
from langchain_core.documents import Document

##===========================
## User Define Python Modules
##===========================
from src.infrastructure.db.qdrant_client import _search_query
from src.config import _TOP_K,_SIMILARITY_THRESHOLD
from src.agents.prompts.system_prompts import _RAG_TEMPLATE
from src.infrastructure.llm.embeddings import _access_embedding_model
from src.infrastructure.llm.llm_providers import _llm_access_provider


##=====================
## Retrieve Results
##=====================
class QdrantRetriever(BaseRetriever):
    embedder:Any=None,
    top_k:Optional[int]=None,
    similarity_threshold:Optional[float]=None

    def _get_relevant_documents(
        self,
        query:str
        )->List[Document]:

        try:
            
            logger.debug("Generating embedding for query")

            query_vec=self.embedder.embed_query(query)

            results=_search_query(
                query_vector=query_vec,
                top_k=self.top_k,
                similarity_threshold=self.similarity_threshold
            )

            docs=[]
            for hit in results:
                docs.append(
                    Document(
                    page_content=hit.get("resolution"),
                    metadata={
                        "transcript_id":hit.get("transcript_id"),
                        "employee_id":hit.get("employee_id"),
                        "ticket_type":hit.get("ticket_type"),
                        "root_cause":hit.get("root_cause"),
                        "score":hit.get("score")
                    }
                )
            )

            logger.info(
                "Retrieved {} documents from Qdrant",
                len(docs)
            )
        
            return docs
        
        except Exception:
            logger.exception(
                "Failed to retrieve documents for query '{}'",
                query
            )

            raise
    

##======================
## Build LCEL RAG Chain
##======================
def _lcel_rag_chain(
    retriever:BaseRetriever,
    llm:Any,
    k:int=_TOP_K,
    template:str=_RAG_TEMPLATE
) -> Runnable:

    if hasattr(retriever,"search_kwargs"):
        retriever.search_kwwrgs["k"]=k
    
    ## Create a prompt template (Runnable)
    rag_prompt=ChatPromptTemplate.from_template(template)

    ## Build the LCEL Chain
    rag_chain=(
        RunnableParallel(
            {"context":retriever ,"question":RunnablePassthrough()}
        )
        | rag_prompt
        | llm
        | StrOutputParser()
    )

    return rag_chain

##================
## RAG Service
##================
class RAGService:

    def __init__(
        self,
        embedder:Optional[Any]=None,
        llm:Optional[Any]=None,
        top_k:int= _TOP_K,
        similarity_threshold:float=_SIMILARITY_THRESHOLD
        ):

        self.embedder=embedder or _access_embedding_model()._access_embedding_model()
        self.llm=llm or _llm_access_provider()._get_client()
        self.top_k=top_k

        self.retriever=QdrantRetriever(
            embedder=self.embedder,
            top_k=top_k,
            similarity_threshold=similarity_threshold
        )

        self.build_rag_chain=_lcel_rag_chain(
            retriever=self.retriever,
            llm=self.llm,
            k=self.top_k
        )
    
    def _generate(self,query:str) -> Dict[str,Any]:

        start_time=time.time()

        logger.info(
            "Processing RAG query | query='{}'",
            query
        )

        try:
            evidence=self.retriever.invoke(query)

            logger.info(
            "Retrieved {} relevant documents",
            len(evidence)
            )

            answer=self.build_rag_chain.invoke(query)

            elapsed=time.time() - start_time

            logger.success(
            "RAG query completed successfully in {} sec",
            elapsed
            )

            return {
                "query": query,
                "answer": answer,
                "evidence": [
                    {
                        "metadata": doc.metadata
                    }
                    for doc in evidence
                ],
                "num_documents": len(evidence),
                "latency_seconds": elapsed
            }
        
        except Exception as e:

            elapsed = round(time.time() - start_time, 2)

            logger.exception(
                "RAG generation failed for query '{}'",
                query
            )

            return {
                "query": query,
                "answer": None,
                "evidence": [],
                "num_documents": 0,
                "latency_seconds": elapsed,
                "error": str(e)
            }
        

__all_=["RAGService"]


