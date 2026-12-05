import pytest
from mcp.server import MCPServer


@pytest.mark.asyncio
async def test_listar_produtos_all(mcp_server: MCPServer):
    tools = mcp_server._tool_manager._tools
    result = await tools["listar_produtos"].fn(tool="")
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_listar_produtos_specific(mcp_server: MCPServer):
    tools = mcp_server._tool_manager._tools
    result = await tools["listar_produtos"].fn(tool="preco_diario")
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_listar_produtos_invalid_tool(mcp_server: MCPServer):
    tools = mcp_server._tool_manager._tools
    result = await tools["listar_produtos"].fn(tool="inexistente")
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_health_check(mcp_server: MCPServer):
    tools = mcp_server._tool_manager._tools
    result = await tools["health_check"].fn()
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
@pytest.mark.parametrize("tool", ["credito_rural", "zoneamento_agricola", "cadastro_rural"])
async def test_listar_produtos_novas_tools(mcp_server: MCPServer, tool: str):
    from agrobr import datasets

    tools = mcp_server._tool_manager._tools
    all_tools = await tools["listar_produtos"].fn(tool="")
    specific = await tools["listar_produtos"].fn(tool=tool)

    expected = ", ".join(datasets.list_products(tool))
    assert f"**{tool}:** {expected}" in all_tools
    assert specific.splitlines()[-1] == expected


def test_server_registers_all_tools():
    from agrobr_mcp.server import mcp

    expected = {
        "preco_diario",
        "futuros_b3",
        "estimativa_safra",
        "producao_anual",
        "balanco",
        "progresso_safra",
        "serie_historica_safra",
        "rebanho",
        "exportacao",
        "clima",
        "desmatamento",
        "queimadas",
        "credito_rural",
        "zoneamento_agricola",
        "cadastro_rural",
        "listar_produtos",
        "health_check",
    }
    assert set(mcp._tool_manager._tools) == expected
