
# app/agent.py
# Ferramentas locais, RAG, Skills e modelo de linguagem.

import os

from dotenv import load_dotenv
from langchain.tools import tool
from langchain_core.tools.retriever import create_retriever_tool
from langchain_openai import ChatOpenAI

from app.rag import get_vector_store
from app.tools_externas import lookup_cep
from app.skills_loader import descobrir_skills, resumo_para_prompt


load_dotenv()


# ============================================================
# FERRAMENTA 1 - CALCULADORA
# ============================================================

@tool
def calculator(expression: str) -> str:
    """
    Avalia uma expressão aritmética simples.
    Exemplo: '3 * (4 + 2)'.
    Use para cálculos exatos em vez de estimar.
    """
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))
    except Exception as exc:
        return f"Erro ao calcular: {exc}"


# ============================================================
# FERRAMENTA 2 - RAG / KNOWLEDGE SEARCH
# ============================================================

_retriever = get_vector_store().as_retriever(
    search_kwargs={"k": 4}
)

knowledge_search = create_retriever_tool(
    _retriever,
    name="knowledge_search",
    description=(
        "Busca informações sobre políticas e conhecimento do domínio "
        "na base de conhecimento da empresa. Use para perguntas sobre "
        "regras, procedimentos ou informações institucionais."
    ),
)


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = (
    "Você é um assistente objetivo, confiável e responde em português brasileiro. "
    "Use 'calculator' para cálculos exatos, "
    "'knowledge_search' para perguntas sobre políticas e informações "
    "da empresa, e 'lookup_cep' para consultar endereços a partir de um CEP. "
    "Responda com base nos resultados das ferramentas. "
    "Se a busca de conhecimento não encontrar a informação, diga que não sabe. "
    "Se uma ferramenta falhar, explique e responda de forma concisa. "
    "Se a informação NÃO estiver na base, diga claramente que NÃO TEM "
    "essa informação. Nunca invente."
)


# ============================================================
# SKILLS
# ============================================================

SKILLS = descobrir_skills("skills")

SYSTEM_PROMPT += "\n\n" + resumo_para_prompt(SKILLS)


# ============================================================
# FERRAMENTAS LOCAIS + MCP
# ============================================================

def build_tools(mcp_tools=None):
    """
    Combina ferramentas desenvolvidas localmente
    com ferramentas disponibilizadas por servidores MCP.
    """

    tools = [
        calculator,
        knowledge_search,
        lookup_cep,
    ]

    if mcp_tools:
        tools.extend(mcp_tools)

    return tools


# ============================================================
# MODELO
# ============================================================

def build_model(tools):
    """
    Cria o modelo e vincula as ferramentas disponíveis.
    """

    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
    )

    return model.bind_tools(tools)
