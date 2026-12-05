from mcp.server import MCPServer

from agrobr_mcp.tools import clima, credito, meta, precos, safra, territorio

mcp = MCPServer(
    "agrobr",
    instructions="Real-time Brazilian agricultural data: prices, crop estimates, "
    "climate, deforestation and more. 19 public sources unified via agrobr.",
)

precos.register(mcp)
safra.register(mcp)
clima.register(mcp)
credito.register(mcp)
territorio.register(mcp)
meta.register(mcp)


def run() -> None:
    mcp.run()
