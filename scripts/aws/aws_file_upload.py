##==========================
## Import Required Libraries
##==========================
import boto3
import json
import time

from loguru import logger
from pathlib import Path

##===========================
## User Define Python Modules
##===========================
from src.config import DATA_DIR


# ==================================
# Paths
# ==================================
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / DATA_DIR

# ==================================
# Logger Configuration
# ==================================
logger.add(
    "logs/s3_upload.log",
    rotation="10 MB",
    retention="30 days",
    compression="zip",
    level="INFO",
    enqueue=True,
)

# ==================================
# AWS Configuration
# ==================================
BUCKET_NAME = "transcripts-s3-hackathon-0754"

s3_client = boto3.client("s3")


##==================================
## Ensure S3 Bucket Exists
##==================================
def ensure_bucket_exists(bucket_name:str) -> bool:
    try:
        s3_client.head_bucket(Bucket=bucket_name)

        logger.info(
            "Bucket already exists: {}",
            bucket_name
        )
        return True
    
    except s3_client.exceptions.ClientError as e:
        error_code=e.response.get("Error", {}).get("Code")

        if error_code in ["404","NoSuchBucket"]:
            try:
                logger.warning(
                    "Bucket '{}' does not exist. Creating bucket...",
                    bucket_name
                )

                region=s3_client.meta.region_name

                if region=="us-east-1":
                    s3_client.create_bucket(
                        Bucket=bucket_name
                        )
                
                else:
                    s3_client.create_bucket(
                        Bucket=bucket_name,
                        CreateBucketConfiguration={
                            'LocationConstraint':region
                        }
                    )

                logger.success(
                    "Successfullt created bucket: {}",
                    bucket_name
                )
                return True
            
            except Exception:
                logger.exception(
                    "Failed to create bucket: {}",
                    bucket_name
                )
                return False
        
        logger.exception(
            "Error while checking bucket {}",
            bucket_name
        )

        return False
    
    except Exception:
        logger.exception(
            "Unexpected error while checking bucket {}",
            bucket_name
        )
        return False
        
# ==================================
# Load JSON File Names
# ==================================
def load_json_file_names() -> list:
    try:
        files = [file.name for file in Path(DATA_DIR).glob("*.json")]

        logger.info(
            "Discovered {} JSON files in {}",
            len(files),
            DATA_DIR
        )

        return files

    except Exception:
        logger.exception("Failed to load JSON filenames")
        return []


# ==================================
# Load JSON File
# ==================================
def load_json_file(file_name: str):

    file_path = DATA_DIR / file_name

    try:
        logger.info(
            "Loading JSON file: {}",
            file_path
        )

        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        logger.success(
            "Successfully loaded file: {}",
            file_name
        )

        return data

    except FileNotFoundError:
        logger.error(
            "JSON file not found: {}",
            file_path
        )

    except json.JSONDecodeError:
        logger.exception(
            "Invalid JSON format in file: {}",
            file_name
        )

    except Exception:
        logger.exception(
            "Unexpected error while loading {}",
            file_name
        )

    return None


# ==================================
# Upload JSON To S3
# ==================================
def upload_json_to_s3(
    file_name: str,
    bucket_name: str,
    json_data: dict
) -> bool:

    try:
        logger.info(
            "Uploading file '{}' to bucket '{}'",
            file_name,
            bucket_name
        )

        s3_client.put_object(
            Bucket=bucket_name,
            Key=file_name,
            Body=json.dumps(json_data),
            ContentType="application/json"
        )

        logger.success(
            "Upload completed | bucket={} | object={}",
            bucket_name,
            file_name
        )

        return True

    except Exception:
        logger.exception(
            "Failed to upload '{}' to S3 bucket '{}'",
            file_name,
            bucket_name
        )

        return False


# ==================================
# Main
# ==================================
def main():

    start_time = time.time()

    logger.info("=" * 80)
    logger.info("S3 Upload Pipeline Started")
    logger.info("=" * 80)

    success_count = 0
    failed_count = 0

    try:

        ## ensure bucket exists before uploads
        if not ensure_bucket_exists(BUCKET_NAME):
            logger.error(
                "Cannot continue because bucket validation failed"
            )
            return

        file_names = load_json_file_names()

        if not file_names:
            logger.warning(
                "No JSON files found in directory {}",
                DATA_DIR
            )
            return

        logger.info(
            "Processing {} files",
            len(file_names)
        )

        for file_name in file_names:

            json_file = load_json_file(file_name)

            if json_file is None:
                failed_count += 1
                continue

            uploaded = upload_json_to_s3(
                file_name=file_name,
                bucket_name=BUCKET_NAME,
                json_data=json_file
            )

            if uploaded:
                success_count += 1
            else:
                failed_count += 1

        duration = round(time.time() - start_time, 2)

        logger.info("=" * 80)
        logger.info("Pipeline Completed")
        logger.info("Successful Uploads : {}", success_count)
        logger.info("Failed Uploads     : {}", failed_count)
        logger.info("Total Files        : {}", len(file_names))
        logger.info("Execution Time     : {} sec", duration)
        logger.info("=" * 80)

    except Exception:
        logger.exception("Fatal error occurred in upload pipeline")


if __name__ == "__main__":
    main()