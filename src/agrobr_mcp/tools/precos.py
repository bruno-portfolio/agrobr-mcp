from datetime import date

from mcp.server import MCPServer

from agrobr_mcp.config import logger
from agrobr_mcp.tools.utils import (
    VALID_UFS,
    df_to_text,
    products,
    somar_publicado,
    total_publicado,
    with_products,
)


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    @with_products("preco_diario")
    async def preco_diario(produto: str, dias: int = 5) -> str:
        """Daily spot prices for Brazilian agricultural commodities (CEPEA/ESALQ).

        Products: {products}.

        Args:
            produto: Commodity name (e.g. "soja", "milho", "boi")
            dias: Number of recent days to return (default: 5, max: 60)
        """
        try:
            from agrobr import datasets

            df = await datasets.preco_diario(produto)
            df = df.sort_values("data", ascending=True)
            return df_to_text(
                df.tail(dias),
                title=f"Preço diário — {produto.replace('_', ' ').title()}",
                source="CEPEA/ESALQ",
            )
        except ValueError:
            return f"Produto '{produto}' não encontrado. Use: {products('preco_diario')}."
        except Exception as e:
            logger.exception("preco_diario(%s) failed", produto)
            return f"Erro ao buscar preço de '{produto}': {type(e).__name__}: {e}"

    @mcp.tool()
    @with_products("futuros_b3")
    async def futuros_b3(contrato: str, data: str = "") -> str:
        """Daily settlement prices for agricultural futures on B3 exchange.

        Contracts: {products}.

        Args:
            contrato: Futures contract name (e.g. "milho", "boi")
            data: Date in "YYYY-MM-DD" format (default: latest published session)
        """
        try:
            from agrobr import datasets

            df = await datasets.futuros_agricolas(contrato, data=data or None)
            pregao = df["data"].max().date().isoformat() if not df.empty else data or "recente"
            return df_to_text(
                df,
                title=f"Futuros B3 — {contrato.replace('_', ' ').title()} ({pregao})",
                source="B3",
            )
        except ValueError:
            return (
                f"Contrato '{contrato}' ou data '{data}' inválido. "
                f"Contratos: {products('futuros_b3')}. Data: YYYY-MM-DD."
            )
        except Exception as e:
            logger.exception("futuros_b3(%s, %s) failed", contrato, data)
            return f"Erro ao buscar futuros de '{contrato}': {type(e).__name__}: {e}"

    @mcp.tool()
    @with_products("exportacao")
    async def exportacao(produto: str, ano: int = 0, uf: str = "") -> str:
        """Brazilian agricultural exports summed by month (Comex Stat; ABIOVE fallback).

        Products: {products}.
        The Comex Stat query can take about a minute.

        Args:
            produto: Product (e.g. "soja", "farelo_soja")
            ano: Year (default: current year)
            uf: State of origin (e.g. "MT"). Empty = Brazil.
        """
        try:
            from agrobr import datasets

            ano_ref = ano or date.today().year
            uf_ref = uf.strip().upper() or None
            df, meta = await datasets.exportacao(produto, ano=ano_ref, uf=uf_ref, return_meta=True)
            chaves = ["ano", "mes", "uf"] if uf_ref else ["ano", "mes"]
            por_mes = somar_publicado(df, chaves, ["volume_ton", "valor_fob_usd"])
            fonte = meta.selected_source
            licenca = datasets.info("exportacao")["licenses"].get(fonte, "?")
            aviso = (
                ""
                if licenca == "livre"
                else "; confira o uso em https://www.agrobr.dev/docs/licenses/"
            )
            total = "Total: " + "; ".join(
                [
                    total_publicado(df["volume_ton"], "{:,.2f} t", "volume"),
                    total_publicado(df["valor_fob_usd"], "US$ {:,.2f} FOB", "valor FOB"),
                ]
            )
            return df_to_text(
                por_mes,
                title=f"Exportação {ano_ref} — {produto.title()} ({uf_ref or 'Brasil'}, por mês)",
                source=f"{fonte} (licença {licenca}{aviso})",
                note="" if df.empty else total,
            )
        except ValueError:
            return (
                f"Produto '{produto}', ano {ano} ou UF '{uf}' inválido. "
                f"Use: {products('exportacao')}."
            )
        except Exception as e:
            logger.exception("exportacao(%s, %s, %s) failed", produto, ano, uf)
            return f"Erro ao buscar exportação de '{produto}': {type(e).__name__}: {e}"

    @mcp.tool()
    @with_products("credito_rural")
    async def credito_rural(
        produto: str,
        safra: str = "",
        finalidade: str = "custeio",
        uf: str = "",
        agregacao: str = "uf",
    ) -> str:
        """Rural credit by crop: contracts and amount financed by state or program (BCB/SICOR).

        Products: {products}.
        The BCB query can take about a minute.

        Args:
            produto: Crop name (e.g. "soja", "cafe")
            safra: Crop season, July to June, in "YYYY/YY" format (default: season in
                progress, falling back to the previous one when empty)
            finalidade: "custeio", "investimento" or "comercializacao". Investment is
                recorded by financed item, so soja and milho usually have none.
            uf: State abbreviation (e.g. "MT"). Empty = Brazil.
            agregacao: "uf" (by state) or "programa" (by credit program, such as PRONAF
                and PRONAMP; summed over the states when uf is empty)
        """
        try:
            from agrobr import datasets, normalize

            if agregacao not in ("uf", "programa"):
                return f"Agregação '{agregacao}' inválida. Use: uf, programa."
            uf_ref = uf.strip().upper() or None
            atual = normalize.safra_atual()
            for safra_ref in (safra,) if safra else (atual, normalize.safra_anterior(atual)):
                df, meta = await datasets.credito_rural(
                    produto,
                    safra=safra_ref,
                    finalidade=finalidade,
                    uf=uf_ref,
                    agregacao=agregacao,
                    return_meta=True,
                )
                if not df.empty:
                    break
            safra_ref = safra_ref if df.empty else df["safra"].iloc[0]
            titulo = (
                f"Crédito Rural {safra_ref} — {produto.title()} "
                f"({finalidade}, {uf_ref or 'Brasil'}, por {agregacao.replace('uf', 'UF')})"
            )
            if df.empty:
                return df_to_text(df, title=titulo, source="BCB/SICOR")
            tabela = somar_publicado(
                df.fillna({agregacao: "não informado"}), [agregacao], ["qtd_contratos", "valor"]
            ).sort_values("valor", ascending=False)
            tabela["valor"] = tabela["valor"].round().astype("Int64")
            total = "Total: " + "; ".join(
                [
                    total_publicado(df["qtd_contratos"], "{:,.0f} contratos", "contratos"),
                    total_publicado(df["valor"], "R$ {:,.2f}", "valor"),
                ]
            )
            meses = meta.source_details.get("meses_cobertos")
            em_curso = (
                f"\nSafra em curso: cobre de {meses[0]} a {meses[-1]}; os totais mudam até junho."
                if meses
                else ""
            )
            return df_to_text(
                tabela,
                title=titulo,
                source="BCB/SICOR",
                max_rows=len(VALID_UFS),
                note=total + em_curso,
            )
        except ValueError:
            return (
                f"Produto '{produto}', safra '{safra}', finalidade '{finalidade}' ou UF '{uf}' "
                f"inválido. Produtos: {products('credito_rural')}. "
                "Safra: YYYY/YY. Finalidades: custeio, investimento, comercializacao."
            )
        except Exception as e:
            logger.exception("credito_rural(%s, %s, %s) failed", produto, safra, uf)
            return f"Erro ao buscar crédito rural de '{produto}': {type(e).__name__}: {e}"
