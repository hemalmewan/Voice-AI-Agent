##===========================
## Import Required Libraries
##===========================
import os
import sys
from typing import List,Dict,Any

_SRC_DIR=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PYTHON=sys.executable

def _build_mcp_config(server_name:str) -> List[Dict[str,Any]]:

    if server_name == "database-mcp-server":
        return [
            {
                "command": _PYTHON,
                "args": ["-m","src.mcp_servers.db_server"],
                "env": {},
                "name": "database-mcp-server",
                "transport": {
                    "type": "http",
                    "endpoint": "http://[IP_ADDRESS]/mcp"
                }
            }
        ]
    elif server_name == "memory-systems-server":
        return [
            {
                "command": _PYTHON,
                "args": ["-m","src.mcp_servers.memory_server"],
                "env": {},
                "name": "memory-systems-server",
                "transport": {
                    "type": "http",
                    "endpoint": "http://[IP_ADDRESS]/mcp"
                }
            }
        ]
    elif server_name == "rag-mcp-server":
        return [
            {
                "command": _PYTHON,
                "args": ["-m","src.mcp_servers.rag_server"],
                "env": {},
                "name": "rag-mcp-server",
                "transport": {
                    "type": "http",
                    "endpoint": "http://[IP_ADDRESS]/mcp"
                }
            }
        ]
    elif server_name=="cag-mcp-server":
        return [
            {
                "command": _PYTHON,
                "args": ["-m","src.mcp_servers.cag_server"],
                "env": {},
                "name": "cag-mcp-server",
                "transport": {
                    "type": "http",
                    "endpoint": "http://[IP_ADDRESS]/mcp"
                }
            }
        ]
    else:
        raise ValueError(f"Unknown MCP server name: {server_name}")
    