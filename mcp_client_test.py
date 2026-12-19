import os 
import asyncio
import certifi 
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient

# Configure CA certificate paths before any network/MCP clients initialize
os.environ["SSL_CERT_FILE"] = certifi.where()
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()

# Load environment variables (such as TAVILY_API_KEY) from .env
load_dotenv()

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

# Configure the MCP client to connect to the remote Tavily streamable HTTP server
client = MultiServerMCPClient(
    {
       "tavily": {
            "transport": "streamable_http",
            "url": f"https://mcp.tavily.com/mcp/?tavilyApiKey={TAVILY_API_KEY}"
        },
  
    }
)


async def get_all_tools():
    """Fetch and print all tool names exposed by the configured MCP server(s)."""
    tools = await client.get_tools()
    print("\nAvailable MCP Tools:\n")

    for tool in tools:
        print(tool.name)


# Cached handle for the tavily_search MCP tool
tavily_search_tool = None

async def get_tavily_search_tool():
    """Lazily load and cache the tavily_search tool object."""
    global tavily_search_tool
    if tavily_search_tool is not None:
        return

    tools = await client.get_tools()
    print("\nAvailable MCP Tools:")

    for tool in tools:
        print(tool.name)

    # Select the tavily_search tool from the discovered MCP tool list
    tavily_search_tool = next(
        tool
        for tool in tools
        if tool.name == "tavily_search"
    )


# This function can be used to call the tavily_search tool with a query in backend.py
async def tavily_mcp_search(query: str):
    """Execute a search query via the Tavily MCP tool and return the result."""
    await get_tavily_search_tool()
    result = await tavily_search_tool.ainvoke(
        {
            "query": query
        }
    )
    return result
    # print(result)