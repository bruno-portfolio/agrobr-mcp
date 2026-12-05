import math

from mcp.server import MCPServer

from agrobr_mcp.config import logger
from agrobr_mcp.tools.utils import VALID_UFS, df_to_text


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    async def zoneamento_agricola(
        produto: str = "",
        uf: str = "",
        municipio: str = "",
        safra: str = "",
        solo: int = 0,
        ciclo: int = 0,
    ) -> str:
        """Agricultural climate risk zoning table (ZARC) by crop, state, and municipality.

        At least one of produto, uf, or municipio must be provided.
        To list all valid ZARC crops, call listar_produtos(tool="zoneamento_agricola").

        Args:
            produto: Crop name (e.g. "soja", "milho_1", "milho_2", "cafe_arabica"). Empty = all.
            uf: State abbreviation (e.g. "MT", "PR"). Empty = all states.
            municipio: Municipality name or 7-digit IBGE code (e.g. "Sorriso" or "5107925").
            safra: Crop season in "YYYY/YYYY" format or "perene" (default: all available).
            solo: Soil type code (1, 2, 3 or 11..16; 0 = all).
            ciclo: Cycle code (13, 19, 20, 21, 22, 24, 25, 26; 0 = all).
        """
        try:
            from agrobr import datasets

            produto_ref = produto.strip() or None
            uf_ref = uf.strip().upper() or None
            municipio_ref = municipio.strip() or None
            safra_ref = safra.strip() or None

            if not produto_ref and not uf_ref and not municipio_ref:
                return (
                    "Informe ao menos um filtro (produto, uf ou municipio) para consultar o ZARC. "
                    'Use listar_produtos(tool="zoneamento_agricola") para listar culturas válidas.'
                )

            if uf_ref is not None and uf_ref not in VALID_UFS:
                return f"UF '{uf}' inválida. Use: {', '.join(sorted(VALID_UFS))}"

            if solo < 0 or ciclo < 0:
                return (
                    "Parâmetro inválido: solo e ciclo devem ser códigos positivos "
                    "(ou 0 para não filtrar)."
                )

            df = await datasets.zoneamento_agricola(
                produto=produto_ref,
                uf=uf_ref,
                municipio=municipio_ref,
                safra=safra_ref,
                solo=solo or None,
                ciclo=ciclo or None,
            )

            partes = [
                *([produto_ref.replace("_", " ").title()] if produto_ref else []),
                *([municipio_ref] if municipio_ref else []),
                *([uf_ref] if uf_ref else []),
                *([safra_ref] if safra_ref else []),
            ]
            titulo = f"Zoneamento Agrícola (ZARC) — {', '.join(partes)}"
            return df_to_text(df, title=titulo, source="MAPA/Embrapa (ZARC)")
        except ValueError as e:
            return (
                f"Parâmetro inválido para zoneamento agrícola ({e}). "
                'Use listar_produtos(tool="zoneamento_agricola") para consultar culturas válidas.'
            )
        except Exception as e:
            logger.exception("zoneamento_agricola(%s, %s, %s) failed", produto, uf, municipio)
            return f"Erro ao buscar zoneamento agrícola: {type(e).__name__}: {e}"

    @mcp.tool()
    async def cadastro_rural(
        uf: str,
        municipio: str = "",
        status: str = "",
        tipo: str = "",
        area_min: float = 0.0,
        area_max: float = 0.0,
    ) -> str:
        """Rural environmental registry (CAR/SICAR) properties by state and filters.

        Args:
            uf: State abbreviation (e.g. "MT", "PA", "PR"). Required.
            municipio: Municipality name or 7-digit IBGE code. Empty = whole state.
            status: Property status: "AT" (active), "PE" (pending), "SU" (suspended),
                "CA" (canceled), "RE" (rectified). Empty = all.
            tipo: Property type: "IRU" (rural property), "AST" (settlement),
                "PCT" (traditional peoples/communities). Empty = all.
            area_min: Minimum area in hectares (0.0 = no minimum).
            area_max: Maximum area in hectares (0.0 = no maximum).
        """
        try:
            from agrobr import datasets

            uf_upper = uf.strip().upper()
            if uf_upper not in VALID_UFS:
                return f"UF '{uf}' inválida. Use: {', '.join(sorted(VALID_UFS))}"

            if (
                not math.isfinite(area_min)
                or not math.isfinite(area_max)
                or area_min < 0
                or area_max < 0
            ):
                return (
                    "Parâmetro inválido: area_min e area_max devem ser valores finitos "
                    "não negativos (ou 0 para não filtrar)."
                )
            if area_min > 0 and area_max > 0 and area_min > area_max:
                return "Parâmetro inválido: area_min deve ser menor ou igual a area_max."

            municipio_ref = municipio.strip() or None
            status_ref = status.strip().upper() or None
            tipo_ref = tipo.strip().upper() or None
            area_min_ref = area_min if area_min > 0 else None
            area_max_ref = area_max if area_max > 0 else None

            df = await datasets.cadastro_rural(
                uf_upper,
                municipio=municipio_ref,
                status=status_ref,
                tipo=tipo_ref,
                area_min=area_min_ref,
                area_max=area_max_ref,
            )

            escopo = f"{municipio_ref}, {uf_upper}" if municipio_ref else uf_upper
            return df_to_text(
                df,
                title=f"Cadastro Ambiental Rural (SICAR) — {escopo}",
                source="SICAR/SFB (MMA)",
            )
        except ValueError as e:
            return f"Parâmetro inválido para cadastro rural ({e})."
        except Exception as e:
            logger.exception("cadastro_rural(%s, %s) failed", uf, municipio)
            return f"Erro ao buscar cadastro rural de '{uf}': {type(e).__name__}: {e}"
