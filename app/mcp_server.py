
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ferramentas-empresa")


@mcp.tool()
def consultar_estoque(produto: str) -> str:
    """Consulta a quantidade em estoque de um produto."""

    estoque = {
        "caneta": 120,
        "caderno": 45,
        "mochila": 8,
    }

    aliases = {
        "canetas": "caneta",
        "cadernos": "caderno",
        "mochilas": "mochila",
    }

    produto = produto.lower().strip()
    produto_normalizado = aliases.get(produto, produto)

    qtd = estoque.get(produto_normalizado)

    if qtd is None:
        return f"Produto '{produto}' não encontrado no estoque."

    return (
        f"Há {qtd} unidades de {produto_normalizado} em estoque."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
