import asyncio
from dataclasses import dataclass

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None


@dataclass
class ResultadoFerramenta:
    sucesso: bool
    dados: list
    erro: str = ""
    ferramenta: str = ""
    consulta: str = ""


class FerramentasAshley:
    """
    Camada de ferramentas externas da Ashley 1.0.

    Pesquisa web gratuita usando DDGS.
    Não necessita chave de API.
    """

    def __init__(self):
        self.max_resultados = 5

    async def pesquisar_web(
        self,
        consulta: str,
        limite: int = 5
    ):
        consulta = (consulta or "").strip()

        if not consulta:
            return ResultadoFerramenta(
                sucesso=False,
                dados=[],
                erro="Consulta vazia.",
                ferramenta="ddgs_web",
                consulta=consulta
            )

        limite = max(
            1,
            min(limite, 10)
        )

        if DDGS is None:
            return ResultadoFerramenta(sucesso=False, dados=[], erro="Dependência ddgs não instalada.", ferramenta="ddgs_web", consulta=consulta)

        try:
            resultados_brutos = await asyncio.to_thread(
                lambda: DDGS().text(consulta, max_results=limite)
            )

            resultados = []

            for item in resultados_brutos:
                resultados.append(
                    {
                        "titulo": item.get(
                            "title",
                            ""
                        ),
                        "url": item.get(
                            "href",
                            ""
                        ),
                        "conteudo": item.get(
                            "body",
                            ""
                        )
                    }
                )

            if not resultados:
                return ResultadoFerramenta(
                    sucesso=False,
                    dados=[],
                    erro=(
                        "Nenhum resultado relevante "
                        "foi encontrado."
                    ),
                    ferramenta="ddgs_web",
                    consulta=consulta
                )

            return ResultadoFerramenta(
                sucesso=True,
                dados=resultados,
                erro="",
                ferramenta="ddgs_web",
                consulta=consulta
            )

        except Exception as exc:
            return ResultadoFerramenta(
                sucesso=False,
                dados=[],
                erro=(
                    "Falha na pesquisa web: "
                    f"{type(exc).__name__}: {exc}"
                ),
                ferramenta="ddgs_web",
                consulta=consulta
            )
    async def pesquisar_web_atual(self, consulta: str, limite: int = 6):
        """Busca regional recente, sem chaves; fallback sem filtro se índice vazio.

        Resultados são trechos do índice, não leitura da página nem dados em tempo real.
        Não altera a busca compartilhada usada por música e outros módulos.
        """
        consulta = (consulta or "").strip()
        if not consulta or DDGS is None:
            return ResultadoFerramenta(False, [], "Busca indisponível.", "ddgs_atual", consulta)
        limite = max(1, min(limite, 10))

        def buscar():
            client = DDGS(timeout=5)
            for filtro in ({"timelimit": "w"}, {}):
                try:
                    rows = client.text(consulta, max_results=limite, region="br-pt", **filtro)
                    if rows:
                        return rows
                except Exception:
                    continue
            return []

        try:
            rows = await asyncio.to_thread(buscar)
            dados = [{"titulo": row.get("title", ""), "url": row.get("href", row.get("url", "")),
                      "conteudo": row.get("body", ""), "data": row.get("date", "")}
                     for row in rows if isinstance(row, dict)]
            return ResultadoFerramenta(bool(dados), dados, "" if dados else "Sem resultados.",
                                       "ddgs_atual", consulta)
        except Exception:
            return ResultadoFerramenta(False, [], "Falha temporária de pesquisa.", "ddgs_atual", consulta)
