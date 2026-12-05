from unittest import mock

import pandas as pd
import pytest
from agrobr import datasets
from agrobr.exceptions import InvalidParameterError, UnknownNameError
from mcp.server import MCPServer


def _credito_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "safra": ["2024/25"],
            "produto": ["soja"],
            "uf": ["MT"],
            "finalidade": ["custeio"],
            "agregacao": ["uf"],
            "programa": [None],
            "cd_programa": [None],
            "qtd_contratos": [1250],
            "valor": [450000000.0],
            "area_financiada": [120000.5],
            "fonte": ["bcb_odata"],
        }
    )


@pytest.mark.asyncio
async def test_credito_rural_happy_path(mcp_server: MCPServer) -> None:
    df = _credito_df()
    with mock.patch("agrobr.datasets.credito_rural", autospec=True, return_value=df) as fetcher:
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(produto="soja")

    fetcher.assert_awaited_once_with(
        produto="soja",
        safra=None,
        finalidade="custeio",
        uf=None,
        agregacao="uf",
        programa=None,
        tipo_seguro=None,
    )
    assert "## Crédito Rural — Soja (custeio, Brasil, por uf)" in response
    assert "Fonte: BCB/SICOR" in response
    assert "MT" in response
    assert "1250" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_credito_rural_filtros_opcionais(mcp_server: MCPServer) -> None:
    df = _credito_df()
    with mock.patch("agrobr.datasets.credito_rural", autospec=True, return_value=df) as fetcher:
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(
            produto=" milho ",
            safra="2024/25",
            finalidade="investimento",
            uf=" mt ",
            agregacao="PROGRAMA",
            programa="PRONAF",
            tipo_seguro="Proagro tradicional",
        )

    fetcher.assert_awaited_once_with(
        produto="milho",
        safra="2024/25",
        finalidade="investimento",
        uf="MT",
        agregacao="programa",
        programa="PRONAF",
        tipo_seguro="Proagro tradicional",
    )
    assert "## Crédito Rural 2024/25 — Milho (investimento, MT, por programa)" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_credito_rural_agregacao_registro(mcp_server: MCPServer) -> None:
    df = _credito_df().assign(agregacao="registro")
    with mock.patch("agrobr.datasets.credito_rural", autospec=True, return_value=df) as fetcher:
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(
            produto="cafe", agregacao="registro", uf="mg"
        )

    fetcher.assert_awaited_once_with(
        produto="cafe",
        safra=None,
        finalidade="custeio",
        uf="MG",
        agregacao="registro",
        programa=None,
        tipo_seguro=None,
    )
    assert "(custeio, MG, por registro)" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_credito_rural_uf_invalida_nao_consulta(mcp_server: MCPServer) -> None:
    with mock.patch("agrobr.datasets.credito_rural", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(
            produto="soja", uf="XX"
        )

    fetcher.assert_not_awaited()
    assert "UF 'XX' inválida" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize("agregacao", ["municipio", "", "  ", "pais"])
async def test_credito_rural_agregacao_invalida_nao_consulta(
    mcp_server: MCPServer, agregacao: str
) -> None:
    with mock.patch("agrobr.datasets.credito_rural", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(
            produto="soja", agregacao=agregacao
        )

    fetcher.assert_not_awaited()
    assert f"Agregação '{agregacao}' inválida" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_credito_rural_dataframe_vazio(mcp_server: MCPServer) -> None:
    with mock.patch(
        "agrobr.datasets.credito_rural", autospec=True, return_value=pd.DataFrame()
    ) as fetcher:
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(
            produto="soja", safra="2024/25", uf="AC"
        )

    fetcher.assert_awaited_once()
    assert "Nenhum dado disponível" in response
    assert "Fonte: BCB/SICOR" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc",
    [
        InvalidParameterError("safra inválida"),
        UnknownNameError("produto desconhecido"),
        ValueError("parâmetro inválido"),
    ],
)
async def test_credito_rural_erros_parametros(mcp_server: MCPServer, exc: Exception) -> None:
    with mock.patch("agrobr.datasets.credito_rural", autospec=True, side_effect=exc):
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(produto="soja")

    assert str(exc) in response
    assert ", ".join(datasets.list_products("credito_rural")) in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_credito_rural_erro_generico(mcp_server: MCPServer) -> None:
    with mock.patch(
        "agrobr.datasets.credito_rural", autospec=True, side_effect=RuntimeError("timeout BCB")
    ):
        response = await mcp_server._tool_manager._tools["credito_rural"].fn(produto="soja")

    assert response.startswith("Erro ao buscar crédito rural de 'soja': RuntimeError: timeout BCB")
