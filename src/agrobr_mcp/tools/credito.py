from mcp.server import MCPServer

from agrobr_mcp.config import logger
from agrobr_mcp.tools.utils import VALID_UFS, df_to_text, products, with_products

VALID_AGREGACOES = {"uf", "programa", "registro"}


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    @with_products("credito_rural")
    async def credito_rural(
        produto: str,
        safra: str = "",
        finalidade: str = "custeio",
        uf: str = "",
        agregacao: str = "uf",
        programa: str = "",
        tipo_seguro: str = "",
    ) -> str:
        """Rural credit contracts, financed amount and area by product (BCB/SICOR).

        Products: {products}.

        Args:
            produto: Crop/product name (e.g. "soja", "milho", "cafe")
            safra: Crop season in "YYYY/YY" or "YYYY/YYYY" format (default: all available)
            finalidade: Credit purpose: "custeio", "investimento", or "comercializacao"
                (default: "custeio")
            uf: State abbreviation filter (e.g. "MT", "PR"). Empty = all states.
            agregacao: Aggregation level: "uf", "programa", or "registro" (default: "uf")
            programa: Rural credit program name filter (e.g. "PRONAF", "PRONAMP"). Empty = all.
            tipo_seguro: Insurance type filter (e.g. "Proagro tradicional"). Empty = all.
        """
        try:
            from agrobr import datasets

            uf_ref = uf.strip().upper() or None
            if uf_ref is not None and uf_ref not in VALID_UFS:
                return f"UF '{uf}' inválida. Use: {', '.join(sorted(VALID_UFS))}"

            agregacao_ref = agregacao.strip().lower()
            if agregacao_ref not in VALID_AGREGACOES:
                return (
                    f"Agregação '{agregacao}' inválida. "
                    f"Use: {', '.join(sorted(VALID_AGREGACOES))}."
                )

            produto_ref = produto.strip()
            safra_ref = safra.strip() or None
            finalidade_ref = finalidade.strip() or "custeio"
            programa_ref = programa.strip() or None
            tipo_seguro_ref = tipo_seguro.strip() or None

            df = await datasets.credito_rural(
                produto=produto_ref,
                safra=safra_ref,
                finalidade=finalidade_ref,
                uf=uf_ref,
                agregacao=agregacao_ref,
                programa=programa_ref,
                tipo_seguro=tipo_seguro_ref,
            )

            escopo = uf_ref or "Brasil"
            safra_titulo = f" {safra_ref}" if safra_ref else ""
            titulo = (
                f"Crédito Rural{safra_titulo} — {produto_ref.replace('_', ' ').title()} "
                f"({finalidade_ref}, {escopo}, por {agregacao_ref})"
            )
            return df_to_text(df, title=titulo, source="BCB/SICOR")
        except ValueError as e:
            return (
                f"Parâmetro inválido para crédito rural ({e}). "
                f"Produtos: {products('credito_rural')}."
            )
        except Exception as e:
            logger.exception("credito_rural(%s) failed", produto)
            return f"Erro ao buscar crédito rural de '{produto}': {type(e).__name__}: {e}"
