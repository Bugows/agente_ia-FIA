# app/agent.py
# Ferramentas e modelo. A base simulada deu lugar ao RAG real.

import os
from dotenv import load_dotenv
from langchain.tools import tool
from langchain_core.tools.retriever import create_retriever_tool
from langchain_openai import ChatOpenAI

from app.rag import get_vector_store
from app.tools_externas import lookup_cep

from app.mcp_client import carregar_tools_mcp

from app.skills_loader import descobrir_skills, resumo_para_prompt

load_dotenv()

# Ferramentas que NÓS escrevemos (Aulas 1-4).
TOOLS = [calculator, knowledge_search, lookup_cep]

# Ferramentas que VÊM de servidores MCP (Aula 9), sem adaptador sob medida.
_mcp_tools = carregar_tools_mcp()
TOOLS = TOOLS + _mcp_tools

# NÍVEL 1: no boot, só os metadados das skills vão ao prompt (poucos tokens).
SKILLS = descobrir_skills("skills")
SYSTEM_PROMPT = SYSTEM_PROMPT + "\n\n" + resumo_para_prompt(SKILLS)
# NÍVEL 2: carregar_skill(SKILLS, nome) traz as instruções completas só
# quando a tarefa exige — mantendo o contexto enxuto.

# --- Ferramenta 1: calculadora (mantida) ---
@tool
def calculator(expression: str) -> str:
    """Avalia uma expressão aritmética simples (ex.: '3 * (4 + 2)').
    Use para cálculos exatos em vez de estimar."""
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))
    except Exception as exc:
        return f"Erro ao calcular: {exc}"


# --- Ferramenta 2: recuperação REAL (RAG) no lugar da base simulada ---
# O retriever busca os trechos mais similares à pergunta no pgvector.
_retriever = get_vector_store().as_retriever(search_kwargs={"k": 4})

knowledge_search = create_retriever_tool(
    _retriever,
    name="knowledge_search",
    description=(
        "Busca informações sobre políticas e conhecimento do domínio na base "
        "de conhecimento da empresa. Use para qualquer pergunta sobre regras, "
        "procedimentos ou informações institucionais."
    ),
)


# --- Conjunto de ferramentas e modelo ---
TOOLS = [calculator, knowledge_search, lookup_cep]

SYSTEM_PROMPT = (
    "Você é um assistente objetivo, confiável e responde em português brasileiro. "
    "Use 'calculator' para cálculos exatos, 'knowledge_search' para perguntas "
    "sobre políticas e informações da empresa, e 'lookup_cep' para consultar "
    "endereços a partir de um CEP. "

    # Restrição explícita que ataca a falha de 'fora de escopo':

    #"Responda com base nos resultados das ferramentas;  "
    #"se a busca de conhecimento não encontrar, diga que não sabe; se uma ferramenta "
    #"falhar, explique e responda de forma concisa. "
    # "Se a informação NÃO estiver na base, diga claramente que NÃO TEM "
    # "essa informação — nunca invente. Responda conciso, em português brasileiro."
)


def build_model():
    """Cria o modelo já com as ferramentas vinculadas (tool calling)."""
    model = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    return model.bind_tools(TOOLS)
