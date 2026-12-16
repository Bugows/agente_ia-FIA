# app/mcp_client.py
# Conecta ao(s) servidor(es) MCP e devolve as ferramentas como tools LangChain.

import asyncio

# Carrega as skills
SKILLS = descobrir_skills("skills")
SYSTEM_PROMPT += "\n\n" + resumo_para_prompt(SKILLS)


def build_tools(mcp_tools=None):
    """Combina ferramentas locais e ferramentas MCP."""
    tools = [calculator, knowledge_search, lookup_cep]

    if mcp_tools:
        tools.extend(mcp_tools)

    return tools


def build_model(tools):
    """Cria o modelo com as ferramentas disponíveis."""
    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0
    )
    return model.bind_tools(tools)


def carregar_tools_mcp():
    """Carrega as tools MCP de forma síncrona (chamado uma vez, no boot)."""
    try:
        return asyncio.run(_carregar_tools_async())
    except Exception as e:
        # Se o servidor MCP não subir, seguimos sem as tools externas.
        print(f"[MCP] não foi possível carregar tools: {e}")
        return []
