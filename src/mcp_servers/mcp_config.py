##===========================
## Import Required Libraries
##===========================
import os
import sys
from typing import List,Dict,Any
from dotenv import load_dotenv

##=================================
## Load the environment variables
##=================================
load_dotenv()


_SRC_DIR=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PYTHON=sys.executable

def _build_mcp_config() -> Dict[str, Any]:

    config={
        
           "database-mcp-server": {
                "command": _PYTHON,
                "args": [
                    "-m",
                    "src.mcp_servers.db_server"
                ],
                "transport": "stdio",
                "cwd":_SRC_DIR
            },

           "memory-systems-server": {
                "command": _PYTHON,
                "args": [
                    "-m",
                    "src.mcp_servers.memory_server"
                ],
                "transport": "stdio",
                "cwd":_SRC_DIR
            },

            "rag-mcp-server": {
                "command": _PYTHON,
                "args": [
                    "-m",
                    "src.mcp_servers.rag_server"
                ],
                "transport": "stdio",
                "cwd":_SRC_DIR
            },

            "cag-mcp-server": {
                "command": _PYTHON,
                "args": [
                    "-m",
                    "src.mcp_servers.cag_server"
                ],
                "transport": "stdio",
                "cwd":_SRC_DIR
            }
    }

    pg_url=os.getenv("SUPABASE_URL") or os.getenv("SUPABASE_DB_URL")
    if pg_url:
        config["postgres"] = {
            "command": "npx",
            "args": [
                "-y",
                "@modelcontextprotocol/server-postgres",
                pg_url,
            ],
            "transport": "stdio",
        }
    
    return config


    