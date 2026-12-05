import pytest
from mcp.server import MCPServer

from agrobr_mcp.tools import clima, credito, meta, precos, safra, territorio


@pytest.fixture
def mcp_server() -> MCPServer:
    server = MCPServer("test")
    precos.register(server)
    safra.register(server)
    clima.register(server)
    credito.register(server)
    territorio.register(server)
    meta.register(server)
    return server
