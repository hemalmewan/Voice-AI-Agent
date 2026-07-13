##===========================
## Import Required Libraries
##===========================
import boto3
import time
from typing import Optional,Dict,Any,List
from loguru import logger
import json

##===========================
## User Define Python Modules
##===========================
from src.config import _TRANSCRIPT_DIR
from src.agents.prompts.system_prompts import _MEMORY_DISTILLATION_PROMPT
from src.infrastructure.llm.llm_providers import _llm_access_provider


##======================
## AWS S3 configurations
##======================
class S3BucketHandler:
    def __init__(self,bucket_name:str):
        self.bucket_name=bucket_name
        self.s3_client=boto3.client("s3")
    
    def _list_json_files(self) ->List[str]:
        try:
            logger.info(
                "Listing JSON files from s3 bucket",
                bucket_name=self.bucket_name
            )
            json_files=[]

            response=self.s3_client.list_objects_v2(
                Bucket=self.bucket_name
            )

            if "Contents" not in response:
                logger.warning(
                    "No contents in bucket"
                )
            
            return [
                item["Key"] for item in response.get("Contents",[] )
                if item["Key"].endswith(".json")
            ]
        except Exception as e:
            logger.exception(
                "Failed to list JSON files from S3 bucket"
            )
            return []
    
    def _download_json_files(
        self,
        json_files:List[str]
    ) ->List[Dict[str,Any]]:

        try:
            downloaded_data=[]

            for file in json_files:
                logger.info(
                    "Downloading JSON files from S3 bucket",
                    file=file
                )

                response=self.s3_client.get_object(
                    Bucket=self.bucket_name,
                    Key=file
                )

                # Parse the JSON data
                downloaded_data.append(
                    json.loads(
                        response["Body"]
                        .read()
                        .decode("utf-8")
                    )
                )
            
            logger.info(
                "Successfully downloaded JSON files from S3 bucket",
                file_count=len(downloaded_data)
            )
            
            return downloaded_data

        except Exception as e:
            logger.exception(
                "Failed to download JSON files from S3 bucket"
            )
            return []

##===========================
## Memory Distill Agent
##===========================
class LocalMemoryDistillAgent:
    def __init__(
        self,
        model_name:str="openai/gpt-4o-mini",
        provider:Optional[str]=None,
        tier:Optional[str]=None
        ):
        self.model=model_name
        self.provider=provider
        self.tier=tier
        self.llm_provider=_llm_access_provider(
            provider=provider,
            tier=tier,
            model=model_name
        )
    
    def _memory_distillation(
        self,
        transcript:Dict[str,Any]
    ) -> Dict[str,Any]:
        try:
            logger.info(
                "Distilling memory from transcript",
                transcript=transcript
            )
            response=self.llm_provider._generate(
                user_prompt=json.dumps(transcript, indent=2),
                system_prompt=_MEMORY_DISTILLATION_PROMPT
            )
            return response
        except Exception as e:
            logger.exception(
                "Failed to distill memory from transcript"
            )
            return None
    
    def _save_distill_files(
        self,distill_data:List[Dict[str,Any]]
        ) ->None:

        try:
            logger.info(
                "Saving distilled data to local directory",
                directory=_TRANSCRIPT_DIR,
                data=distill_data
            )
            with open(_TRANSCRIPT_DIR,"w",encoding="utf-8") as f:
                json.dump(distill_data,f,indent=4)
            logger.info(
                "Successfully saved distilled data to local directory",
                directory=_TRANSCRIPT_DIR
            )
        except Exception as e:
            logger.exception(
                "Failed to save distilled data to local directory"
            )
            return None
        
##=============================
## Global Access Function
##=============================       
def run_memory_distillation_pipeline(
    bucket_name: str="transcripts-s3-hackathon-0754",
    model_name: str = "openai/gpt-4o-mini",
    provider:Optional[str]=None,
    tier:Optional[str]=None
) -> Dict[str, Any]:
    
    start_time = time.time()

    logger.info("=" * 80)
    logger.info("MEMORY DISTILLATION PIPELINE STARTED")
    logger.info("=" * 80)

    s3_handler = S3BucketHandler(
        bucket_name=bucket_name
    )

    distill_agent = LocalMemoryDistillAgent(
        model_name=model_name,
        provider=provider,
        tier=tier
    )

    success_count = 0
    failed_count = 0

    distilled_memories = []

    try:
        json_files = s3_handler._list_json_files()

        logger.info(
            "Found {} transcript files",
            len(json_files)
        )

        if not json_files:
            logger.warning(
                "No JSON files found in bucket {}",
                bucket_name
            )

            return {
                "status": "failed",
                "reason": "no_json_files"
            }

        logger.info(
            "Processing transcript {}",
            json_files
        )

        transcripts = s3_handler._download_json_files(
            json_files=json_files
        )

        if not transcripts:

            logger.warning(
                "Skipping empty transcript {}",
                transcripts
            )
            return {
                "status": "failed",
                "reason": "empty_transcript"
            }

        for transcript in transcripts:
            try:
                logger.info(
                    "Processing transcript {}",
                    transcript
                )

                if not transcript:
                    logger.warning(
                        "Skipping empty transcript {}",
                        transcript
                    )

                    failed_count += 1
                    continue

                transcript_id=transcript["transcript_id"]
                employee_id=transcript["employee_id"]
                ticket_type=transcript["ticket_type"]
                conversation=transcript["messages"]

                payload_data={
                    "transcript_id":transcript_id,
                    "employee_id":employee_id,
                    "ticket_type":ticket_type,
                    "conversation":conversation
                }

                distilled_memory = (
                    distill_agent._memory_distillation(
                        payload_data
                    )
                )

                if distilled_memory:

                    distilled_memories.append(
                        distilled_memory
                    )

                    success_count += 1

                    logger.success(
                        "Successfully distilled {}",
                        payload_data
                    )

                else:

                    failed_count += 1

            except Exception:

                failed_count += 1

                logger.exception(
                    "Failed processing file {}",
                    transcript
                )

        # Save all memories
        distill_agent._save_distill_files(
            distilled_memories
        )

        duration = round(
            time.time() - start_time,
            2
        )

        summary = {
            "status": "success",
            "total_files": len(json_files),
            "success_count": success_count,
            "failed_count": failed_count,
            "execution_time_seconds": duration
        }

        logger.info(
            "Pipeline Summary: {}",
            summary
        )

        return summary

    except Exception:

        logger.exception(
            "Fatal error in memory distillation pipeline"
        )

        return {
            "status": "failed"
        }



##==================
## Main Execution
##==================
if __name__=="__main__":
    summary_of_memory_distillation=run_memory_distillation_pipeline(
        provider="openrouter"
    )
    print(summary_of_memory_distillation)


