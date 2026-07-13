##=============================
## Import Required Libraries
##=============================
import boto3
from botocore.exceptions import ClientError
from loguru import logger
import json

##=======================
## AWS Configurations
##=======================
REGION_NAME="ap-south-1"
SECRET_PREFIX="Configure-Keys/"

# =============================
# Logger Configuration
# =============================
logger.add(
    "logs/secrets_manager.log",
    rotation="10 MB",
    retention="30 days",
    compression="zip",
    level="INFO",
    enqueue=True,
)

##===========================
## AWS Secret Manager Client
##===========================
session=boto3.session.Session()

secrets_client=session.client(
    service_name="secretsmanager",
    region_name=REGION_NAME
)

##========================
## Valid Secret Keys
##========================
VALID_SECRETS={
        "supabase-service-key":"SUPABASE_SERVICE_KEY",
        "supabase-db-url":"SUPABASE_DB_URL",
        "supabase-db-pass":"SUPABASE_DB_PASSWORD",
        "langfuse-public-key":"LANGFUSE_PUBLIC_KEY",
        "langfuse-secret-key":"LANGFUSE_SECRET_KEY",
        "openai":"OPENAI_API_KEY",
        "openrouter":"OPENROUTER_API_KEY",
        "google-gemini":"GEMINI_API_KEY",
        "meta-groq":"GROQ_API_KEY",
        "qdrant-client-api":"QDRANT_API_KEY",
        "qdrant-client-access-url":"QDRANT_URL"
    }

##====================================
## Get Secret from AWS Secrets Manager
##====================================
def get_secret(secret_key_name: str) -> str | None:

    secret_name = f"{SECRET_PREFIX}{secret_key_name}"
    try:
        logger.info(
            "Retrieving secret '{}'",
            secret_name
        )

        response = secrets_client.get_secret_value(
            SecretId=secret_name
        )

        secret_value = response["SecretString"]

        logger.success(
            "Successfully retrieved secret '{}'",
            secret_key_name
        )

        return secret_value

    except ClientError as e:

        error_code = e.response["Error"]["Code"]

        logger.error(
            "AWS Secrets Manager error | secret={} | code={}",
            secret_name,
            error_code
        )

        return None

    except Exception:

        logger.exception(
            "Unexpected error while retrieving secret '{}'",
            secret_name
        )

        return None


##======================
## Validate Secret Keys
##======================
def validate_secret(secret_key_name: str) -> str | None:

    try:
        logger.info(
            "Validating secret key '{}'",
            secret_key_name
        )

        if secret_key_name not in VALID_SECRETS:

            logger.error(
                "Invalid secret key name '{}'",
                secret_key_name
            )

            raise ValueError(
                f"Invalid secret key: {secret_key_name}"
            )

        secret_value = get_secret(secret_key_name)

        if not secret_value:

            logger.error(
                "Secret '{}' was not found or is empty",
                secret_key_name
            )

            raise ValueError(
                f"Secret not found: {secret_key_name}"
            )

        logger.success(
            "Secret '{}' validated successfully",
            secret_key_name
        )

        secret_value=json.loads(secret_value)

        value_key=VALID_SECRETS[secret_key_name]

        return secret_value[value_key]

    except Exception:

        logger.exception(
            "Failed to validate secret '{}'",
            secret_key_name
        )

        return None
    

    
