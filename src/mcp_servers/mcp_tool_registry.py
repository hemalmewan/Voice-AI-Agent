##===========================
## Import Required Libraries
##===========================
from loguru import logger
from typing import List,Dict,Any

##=============================
## User Define Python Modules
##=============================
from langchain_mcp_adapters.client import MultiServerMCPClient
from src.mcp_servers.mcp_config import _build_mcp_config

##============================
## MCP Tool Registry class
##============================
class MCPToolRegistry:

    def __init__(self):
   
        logger.info("[MCP Tool Registry] Initializing Multi-Server MCP Client")
        server_config=_build_mcp_config()
        self.client=MultiServerMCPClient(server_config)

        self.tools=None
    
    async def initialize(self):
        if self.tools is None:
            logger.info("[MCP Tool Registry] Loading MCP tools...")

            loaded=await self.client.get_tools()
            self.tools={tool.name:tool for tool in loaded}

            logger.info(
                "[MCP Tool Registry] Loaded tools: {}".format(list(self.tools.keys()))
            )

    async def call(self, tool_name: str, **kwargs):
        await self.initialize()
        tool = self.tools.get(tool_name)

        if tool is None:
            raise ValueError(
                f"MCP tool '{tool_name}' not found. "
                f"Available tools: {list(self.tools.keys())}"
            )

        return await tool.ainvoke(kwargs)
