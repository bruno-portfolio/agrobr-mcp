from unittest import mock

import pandas as pd
import pytest
from agrobr.exceptions import InvalidParameterError, UnknownNameError
from mcp.server import MCPServer


def _zarc_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cultura": ["soja"],
            "safra": ["2025/2026"],
            "geocodigo": ["5107925"],
            "uf": ["MT"],
            "municipio": ["Sorriso"],
            "solo_codigo": [2],
            "ciclo_codigo": [20],
            "dec28": [20],
            "dec29": [20],
            "portaria": ["Portaria 123"],
        }
    )


def _sicar_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cod_imovel": ["MT-5107925-ABC123"],
            "status": ["AT"],
            "area_ha": [1500.5],
            "uf": ["MT"],
            "municipio": ["Sorriso"],
            "modulos_fiscais": [15.0],
            "tipo": ["IRU"],
        }
    )


@pytest.mark.asyncio
async def test_zoneamento_agricola_happy_path(mcp_server: MCPServer) -> None:
    df = _zarc_df()
    with mock.patch(
        "agrobr.datasets.zoneamento_agricola", autospec=True, return_value=df
    ) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="soja", uf=" mt "
        )

    fetcher.assert_awaited_once_with(
        produto="soja",
        uf="MT",
        municipio=None,
        safra=None,
        solo=None,
        ciclo=None,
    )
    assert "## Zoneamento Agrícola (ZARC) — Soja, MT" in response
    assert "Fonte: MAPA/Embrapa (ZARC)" in response
    assert "Sorriso" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize("municipio", ["Sorriso", "5107925"])
async def test_zoneamento_agricola_filtros_completos(
    mcp_server: MCPServer, municipio: str
) -> None:
    df = _zarc_df()
    with mock.patch(
        "agrobr.datasets.zoneamento_agricola", autospec=True, return_value=df
    ) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="milho_2",
            uf="MT",
            municipio=municipio,
            safra="2025/2026",
            solo=2,
            ciclo=20,
        )

    fetcher.assert_awaited_once_with(
        produto="milho_2",
        uf="MT",
        municipio=municipio,
        safra="2025/2026",
        solo=2,
        ciclo=20,
    )
    assert f"Milho 2, {municipio}, MT, 2025/2026" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_zoneamento_agricola_apenas_municipio(mcp_server: MCPServer) -> None:
    df = _zarc_df()
    with mock.patch(
        "agrobr.datasets.zoneamento_agricola", autospec=True, return_value=df
    ) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            municipio="5107925"
        )

    fetcher.assert_awaited_once_with(
        produto=None,
        uf=None,
        municipio="5107925",
        safra=None,
        solo=None,
        ciclo=None,
    )
    assert "## Zoneamento Agrícola (ZARC) — 5107925" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"produto": "  ", "uf": " ", "municipio": ""},
    ],
)
async def test_zoneamento_agricola_sem_filtros_nao_consulta(
    mcp_server: MCPServer, kwargs: dict[str, str]
) -> None:
    with mock.patch("agrobr.datasets.zoneamento_agricola", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(**kwargs)

    fetcher.assert_not_awaited()
    assert "Informe ao menos um filtro" in response
    assert 'listar_produtos(tool="zoneamento_agricola")' in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_zoneamento_agricola_uf_invalida_nao_consulta(mcp_server: MCPServer) -> None:
    with mock.patch("agrobr.datasets.zoneamento_agricola", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="soja", uf="XX"
        )

    fetcher.assert_not_awaited()
    assert "UF 'XX' inválida" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize("kwargs", [{"solo": -1}, {"ciclo": -2}])
async def test_zoneamento_agricola_solo_ciclo_negativo_nao_consulta(
    mcp_server: MCPServer, kwargs: dict[str, int]
) -> None:
    with mock.patch("agrobr.datasets.zoneamento_agricola", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="soja", **kwargs
        )

    fetcher.assert_not_awaited()
    assert "Parâmetro inválido" in response
    assert not response.startswith("Erro")


def test_zoneamento_agricola_docstring_nao_inline_produtos(mcp_server: MCPServer) -> None:
    description = mcp_server._tool_manager._tools["zoneamento_agricola"].description
    assert 'listar_produtos(tool="zoneamento_agricola")' in description
    assert "abacaxi" not in description
    assert "macauba_totai" not in description


@pytest.mark.asyncio
async def test_zoneamento_agricola_dataframe_vazio(mcp_server: MCPServer) -> None:
    with mock.patch(
        "agrobr.datasets.zoneamento_agricola", autospec=True, return_value=pd.DataFrame()
    ) as fetcher:
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="soja", uf="MT"
        )

    fetcher.assert_awaited_once()
    assert "Nenhum dado disponível" in response
    assert "Fonte: MAPA/Embrapa (ZARC)" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc",
    [
        InvalidParameterError("cultura inválida"),
        UnknownNameError("município desconhecido"),
        ValueError("safra inválida"),
    ],
)
async def test_zoneamento_agricola_erros_parametros(mcp_server: MCPServer, exc: Exception) -> None:
    with mock.patch("agrobr.datasets.zoneamento_agricola", autospec=True, side_effect=exc):
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="soja", uf="MT"
        )

    assert str(exc) in response
    assert 'listar_produtos(tool="zoneamento_agricola")' in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_zoneamento_agricola_erro_generico(mcp_server: MCPServer) -> None:
    with mock.patch(
        "agrobr.datasets.zoneamento_agricola",
        autospec=True,
        side_effect=RuntimeError("erro zarc"),
    ):
        response = await mcp_server._tool_manager._tools["zoneamento_agricola"].fn(
            produto="soja", uf="MT"
        )

    assert response.startswith("Erro ao buscar zoneamento agrícola: RuntimeError: erro zarc")


@pytest.mark.asyncio
async def test_cadastro_rural_happy_path(mcp_server: MCPServer) -> None:
    df = _sicar_df()
    with mock.patch("agrobr.datasets.cadastro_rural", autospec=True, return_value=df) as fetcher:
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(uf=" mt ")

    fetcher.assert_awaited_once_with(
        "MT",
        municipio=None,
        status=None,
        tipo=None,
        area_min=None,
        area_max=None,
    )
    assert "## Cadastro Ambiental Rural (SICAR) — MT" in response
    assert "Fonte: SICAR/SFB (MMA)" in response
    assert "MT-5107925-ABC123" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_cadastro_rural_filtros_opcionais(mcp_server: MCPServer) -> None:
    df = _sicar_df()
    with mock.patch("agrobr.datasets.cadastro_rural", autospec=True, return_value=df) as fetcher:
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(
            uf="pa",
            municipio="Santarém",
            status="at",
            tipo="iru",
            area_min=50.5,
            area_max=1000.0,
        )

    fetcher.assert_awaited_once_with(
        "PA",
        municipio="Santarém",
        status="AT",
        tipo="IRU",
        area_min=50.5,
        area_max=1000.0,
    )
    assert "## Cadastro Ambiental Rural (SICAR) — Santarém, PA" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize("uf", ["XX", "", "  "])
async def test_cadastro_rural_uf_invalida_nao_consulta(mcp_server: MCPServer, uf: str) -> None:
    with mock.patch("agrobr.datasets.cadastro_rural", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(uf=uf)

    fetcher.assert_not_awaited()
    assert f"UF '{uf}' inválida" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "area_min,area_max",
    [
        (-1.0, 0.0),
        (0.0, -5.0),
        (500.0, 100.0),
        (float("nan"), 0.0),
        (0.0, float("inf")),
    ],
)
async def test_cadastro_rural_area_invalida_nao_consulta(
    mcp_server: MCPServer, area_min: float, area_max: float
) -> None:
    with mock.patch("agrobr.datasets.cadastro_rural", autospec=True) as fetcher:
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(
            uf="MT", area_min=area_min, area_max=area_max
        )

    fetcher.assert_not_awaited()
    assert "Parâmetro inválido" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_cadastro_rural_dataframe_vazio(mcp_server: MCPServer) -> None:
    with mock.patch(
        "agrobr.datasets.cadastro_rural", autospec=True, return_value=pd.DataFrame()
    ) as fetcher:
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(
            uf="MT", municipio="Sorriso"
        )

    fetcher.assert_awaited_once()
    assert "Nenhum dado disponível" in response
    assert "Fonte: SICAR/SFB (MMA)" in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc",
    [
        InvalidParameterError("status inválido"),
        UnknownNameError("município desconhecido"),
        ValueError("tipo inválido"),
    ],
)
async def test_cadastro_rural_erros_parametros(mcp_server: MCPServer, exc: Exception) -> None:
    with mock.patch("agrobr.datasets.cadastro_rural", autospec=True, side_effect=exc):
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(uf="MT")

    assert str(exc) in response
    assert not response.startswith("Erro")


@pytest.mark.asyncio
async def test_cadastro_rural_erro_generico(mcp_server: MCPServer) -> None:
    with mock.patch(
        "agrobr.datasets.cadastro_rural",
        autospec=True,
        side_effect=RuntimeError("geoserver indisponível"),
    ):
        response = await mcp_server._tool_manager._tools["cadastro_rural"].fn(uf="MT")

    assert response.startswith(
        "Erro ao buscar cadastro rural de 'MT': RuntimeError: geoserver indisponível"
    )
