##===========================
## Import Required Libraries
##===========================
from langchain_core.outputs import llm_result
from openai.types.responses import response
from typing import Optional,Dict,Any
from loguru import logger
from openai import OpenAI
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import GoogleGenerativeAI
from langchain_groq import ChatGroq

##===========================
## User Define Python Modules
##===========================
from src.config import (
    _PROVIDER,
    _TIER,
    _TEMPERATURE,
    _MAX_TOKENS,
    _BASE_URL,
    _STREAMING,
    _get_chat_model,
    _get_embedding_model,
    _config,
    _get_nested
    )
from scripts.aws.aws_secret_handler import validate_secret


##=================
## LLM Providers
##=================
class LLMProvider:

    def _generate(
        self,
        user_prompt:str,
        system_prompt:str,
        *kwargs
        ) -> Dict[str,Any]:

        raise NotImplementedError("Method _generate() must be implemented")


##====================
## Openrouter Proivder
##====================
class OpenrouterProvider(LLMProvider):
    def __init__(
        self,
        model:str="openai/gpt-4o-mini",
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None
        ):

        self.model=model if  model is not None else _get_chat_model()
        self.temperature=temperature if temperature is not None else _TEMPERATURE
        self.max_tokens=max_tokens if max_tokens is not None else _MAX_TOKENS
        self.client=ChatOpenAI(
            model=self.model,
            api_key=validate_secret(secret_key_name="openrouter"),
            base_url=_BASE_URL,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
    
    def _get_client(self):
        return self.client
    
    def _generate(
        self,
        user_prompt:str,
        system_prompt:Optional[str]=None,
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None
    ) -> Dict[str,Any]:

        messages=[]
        if system_prompt:
            messages.append({"role":"system","content":system_prompt})
        
        messages.append({"role":"user","content":user_prompt})

        try:
            response=self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature if temperature is not None else self.temperature,
                max_tokens=max_tokens if max_tokens is not None else self.max_tokens,
            )

            if not response.choices:
                raise ValueError("No response choices returned.")
            
            llm_response=response.choices[0].message
            usage=response.usage

            result={
                "content":llm_response.content,
                "model":self.model,
                "usage":{
                    "prompt_tokens":usage.prompt_tokens if usage.prompt_tokens is not None else 0,
                    "completion_tokens":usage.completion_tokens if usage.completion_tokens is not None else 0,
                    "total_tokens":usage.total_tokens if usage.total_tokens is not None else 0,
                },
            }

            logger.info(f"Successfully generated response using model{self.model}")
        
            return result
        
        except Exception as e:
            logger.error(f"Error generating response using {self.model}: {e}")
            raise


##===================
## OpenAI Provider
##===================
class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        model:str="gpt-4o-mini",
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None,
        streaming:Optional[bool]=None
        ):
        self.model=model if model is not None else _get_chat_model("openai")
        self.temperature=temperature if temperature is not None else _TEMPERATURE
        self.max_tokens=max_tokens if max_tokens is not None else _MAX_TOKENS
        self.streaming=streaming if streaming is not None else _STREAMING
        self.client=ChatOpenAI(
            api_key=validate_secret(secret_key_name="openai"),
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            streaming=self.streaming,
            verbose=False
        )

    def _generate(
        self,
        user_prompt:str,
        system_prompt:Optional[str]=None,
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None
    ) -> Dict[str,Any]:

        messages=[]
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))

        messages.append(HumanMessage(content=user_prompt))

        try:
            response=self.client.invoke(
                messages
            )

            if not response.content:
                raise ValueError("No response choices returned.")
                
            llm_response=response.content
            # usage=response.usage

            result={
                "content":llm_response,
                "model":self.model,
                # "usage":{
                #     "prompt_tokens":usage.prompt_tokens if usage.prompt_tokens is not None else 0,
                #     "completion_tokens":usage.completion_tokens if usage.completion_tokens is not None else 0,
                #     "total_tokens":usage.total_tokens if usage.total_tokens is not None else 0,
                # },
            }

            logger.info(f"Successfully generated response using model{self.model}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating response using {self.model}: {e}")
            raise


##=======================
## Google Gemini Provider
##=======================
class GoogleGeminiProvider(LLMProvider):
    def __init__(
        self,
        model:str="gemini-2.5-flash",
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None,
        streaming:Optional[bool]=None
        ):

        self.model=model if model is not None else _get_chat_model("google")
        self.temperature=temperature if temperature is not None else _TEMPERATURE
        self.max_tokens=max_tokens if max_tokens is not None else _MAX_TOKENS
        self.streaming=streaming if streaming is not None else _STREAMING
        self.client=GoogleGenerativeAI(
            api_key=validate_secret(secret_key_name="google-gemini"),
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            streaming=self.streaming,
            verbose=False
        )
    
    def _get_client(self):
        return self.client
    
    def _generate(
        self,
        user_prompt:str,
        system_prompt:Optional[str]=None,
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None
    ) -> Dict[str,Any]:

        messages=[]

        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        
        messages.append(HumanMessage(content=user_prompt))

        try:
            response=self.client.invoke(
                messages
            )

            if not response.content:
                raise ValueError("No response choices returned.")
            
            llm_response=response.content

            result={
                "content":llm_response,
                "model":self.model
            }

            logger.info(f"Successfully generated response using {self.model}")
            return result

        except Exception as e:
            logger.error(f"Error generating response using {self.model}: {e}")
            raise


##===================
## Groq Provider
##===================
class GroqProvider(LLMProvider):
    def __init__(
        self,
        model:str="llama-3.1-8b-instant",
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None,
        streaming:Optional[bool]=None
        ):

        self.model=model if model is not None else _get_chat_model("groq")
        self.temperature=temperature if temperature is not None else _TEMPERATURE
        self.max_tokens=max_tokens if max_tokens is not None else _MAX_TOKENS
        self.streaming=streaming if streaming is not None else _STREAMING
        self.client=ChatGroq(
            api_key=validate_secret(secret_key_name="meta-groq"),
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            streaming=self.streaming,
            verbose=False
        )
    
    def _get_client(self):
        return self.client
    
    def _generate(
        self,
        user_prompt:str,
        system_prompt:Optional[str]=None,
        temperature:Optional[float]=None,
        max_tokens:Optional[int]=None
    ) -> Dict[str,Any]:

        messages=[]

        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        
        messages.append(HumanMessage(content=user_prompt))

        try:
            response=self.client.invoke(
                messages
            )

            if not response.content:
                raise ValueError("No response choices returned.")
            
            llm_response=response.content

            result={
                "content":llm_response,
                "model":self.model
            }

            logger.info(f"Successfully generated response using {self.model}")
            return result

        except Exception as e:
            logger.error(f"Error generating response using {self.model}: {e}")
            raise

        
##=========================================
## Global LLM Access class Initialization
##=========================================
def _llm_access_provider(
    provider: Optional[str] = None,
    tier: Optional[str] = None,
    model: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> LLMProvider:

    try:

        provider = provider if provider is not None else _PROVIDER
        tier = tier if tier is not None else _TIER


        if not provider:
            raise ValueError("LLM provider cannot be empty")

        provider = provider.lower()

        model = (
            model
            if model is not None
            else _get_chat_model(
                provider=provider,
                tier=tier
            )
        )

        if config is None:
            config = _config()

        logger.info(
            "Initializing LLM Provider | provider={} | tier={} | model={}",
            provider,
            tier,
            model
        )

        temperature = _get_nested(
            config,
            "llm",
            "temperature",
            default=_TEMPERATURE
        )

        max_tokens = _get_nested(
            config,
            "llm",
            "max_tokens",
            default=_MAX_TOKENS
        )

        streaming = _get_nested(
            config,
            "llm",
            "streaming",
            default=_STREAMING
        )

        if provider == "openrouter":

            client = OpenrouterProvider(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens
            )

        elif provider == "openai":

            client = OpenAIProvider(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                streaming=streaming
            )

        elif provider == "google":

            client = GoogleGeminiProvider(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                streaming=streaming
            )

        elif provider == "groq":

            client = GroqProvider(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                streaming=streaming
            )

        else:

            supported_providers = [
                "openai",
                "openrouter",
                "google-gemini",
                "groq"
            ]

            raise ValueError(
                f"Unsupported provider '{provider}'. "
                f"Supported providers: {supported_providers}"
            )

        logger.success(
            "Successfully initialized provider | provider={} | model={}",
            provider,
            model
        )

        return client

    except ValueError as e:

        logger.error(
            "Provider validation failed: {}",
            str(e)
        )

        raise

    except Exception:

        logger.exception(
            "Failed to initialize LLM provider | provider={} | tier={} | model={}",
            provider,
            tier,
            model
        )

        raise

    



