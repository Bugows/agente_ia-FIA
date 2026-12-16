
# app/mcp_client.py
# Conecta aos servidores MCP e devolve as ferramentas LangChain.

import sys

from langchain_mcp_adapters.client import MultiServerMCPClient


# Mapa de servidores MCP.
SERVIDORES = {
    "empresa": {
        "command": sys.executable,
        "args": ["-m", "app.mcp_server"],
        "transport": "stdio",
    }
}


async def carregar_tools_mcp():
    """
    Carrega as ferramentas disponibilizadas pelos servidores MCP.

    Deve ser chamada com await, durante o lifespan do FastAPI.
    Não utilizar asyncio.run() aqui.
    """
    try:
        client = MultiServerMCPClient(SERVIDORES)

        # Descobre as ferramentas disponibilizadas pelo servidor.
        tools = await client.get_tools()

        print(f"[MCP] {len(tools)} ferramentas carregadas.")

        return tools

    except Exception as exc:
        print(f"[MCP] Erro ao carregar ferramentas: {exc}")

        # Permite que a aplicação suba sem MCP,
        # mantendo as ferramentas locais disponíveis.
        return []
