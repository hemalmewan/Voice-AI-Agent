##==========================
## Import Required Libraries
##==========================
from dotenv import load_dotenv
from loguru import logger

## Load Enviroment variables
load_dotenv()

##============================
## User Define Python Modules
##============================
from src.infrastructure.db.supabase_client import test_connection

def main():
    try:
        logger.info("Starting Supabase connection test...")
        conn=test_connection()

        if conn:
            logger.success("✓ Supabase connection test PASSED!")

    except Exception as e:
        logger.error(f"✗ Supabase connection test FAILED: {e}")


if __name__ == "__main__":
    main()