
# app/main.py
# API FastAPI:
# /chat   - Agente conversacional
# /action - Human-in-the-Loop
# /resume - Retomada após aprovação
# /team   - Time de agentes
# /evals  - Avaliação do agente

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel

from langfuse.langchain import CallbackHandler
from langgraph.types import Command

from app.mcp_client import carregar_tools_mcp
from app.agent import build_tools
from app.graph import build_graph, build_approval_graph

from app.metrics import record_event, get_metrics
from app.mas import team_graph
from app.evals import run_evals, agente_do_projeto


# ============================================================
# LANGFUSE
# ============================================================

langfuse_handler = CallbackHandler()


def _config(thread_id: str) -> dict:
    return {
        "configurable": {
            "thread_id": thread_id
        },
        "callbacks": [
            langfuse_handler
        ],
    }


# ============================================================
# LIFESPAN - INICIALIZAÇÃO DA APLICAÇÃO
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Inicializa os recursos antes de aceitar requisições.

    Ordem:
    1. Carregar ferramentas MCP.
    2. Combinar ferramentas locais e MCP.
    3. Construir os grafos LangGraph.
    """

    print("[API] Inicializando aplicação...")

    # 1. Descobrir ferramentas MCP.
    mcp_tools = await carregar_tools_mcp()

    # 2. Combinar ferramentas locais e MCP.
    tools = build_tools(mcp_tools)

    print(f"[MCP] Ferramentas MCP: {len(mcp_tools)}")
    print(f"[AGENT] Total de ferramentas: {len(tools)}")

    # 3. Construir os grafos.
    app.state.graph = build_graph(tools)

    app.state.approval_graph = build_approval_graph()

    print("[API] Grafos construídos.")
    print("[API] Aplicação pronta.")

    yield

    print("[API] Encerrando aplicação...")


# ============================================================
# FASTAPI
# ============================================================

app = FastAPI(
    title="Agente de IA — Aula 5",
    lifespan=lifespan,
)


# ============================================================
# MODELOS DE REQUISIÇÃO
# ============================================================

class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"


class ActionRequest(BaseModel):
    message: str
    thread_id: str = "default"


class ResumeRequest(BaseModel):
    decision: str
    thread_id: str = "default"


class TeamRequest(BaseModel):
    tarefa: str
    thread_id: str = "default"


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health():
    return {
        "status": "ok"
    }


# ============================================================
# CHAT
# ============================================================

@app.post("/chat")
def chat(req: ChatRequest, request: Request):
    """
    Agente conversacional com ferramentas e memória.
    """

    state = {
        "messages": [
            {
                "role": "user",
                "content": req.message,
            }
        ],
        "pending_action": None,
        "approved": None,
    }

    graph = request.app.state.graph

    result = graph.invoke(
        state,
        config=_config(req.thread_id),
    )

    record_event("tarefas_concluidas")

    return {
        "status": "concluido",
        "answer": result["messages"][-1].content,
    }


# ============================================================
# ACTION - HUMAN-IN-THE-LOOP
# ============================================================

@app.post("/action")
def action(req: ActionRequest, request: Request):
    """
    Dispara o fluxo de aprovação humana.
    """

    state = {
        "messages": [
            {
                "role": "user",
                "content": req.message,
            }
        ],
        "pending_action": None,
        "approved": None,
    }

    approval_graph = request.app.state.approval_graph

    approval_graph.invoke(
        state,
        config=_config(req.thread_id),
    )

    snapshot = approval_graph.get_state(
        _config(req.thread_id)
    )

    if snapshot.interrupts:
        payload = snapshot.interrupts[0].value

        return {
            "status": "aguardando_aprovacao",
            "acao_proposta": payload.get("acao_proposta"),
            "pergunta": payload.get("pergunta"),
        }

    return {
        "status": "concluido"
    }


# ============================================================
# RESUME - RETOMADA DA APROVAÇÃO
# ============================================================

@app.post("/resume")
def resume(req: ResumeRequest, request: Request):
    """
    Retoma somente uma execução que esteja aguardando aprovação.
    """

    decisao = req.decision.strip().lower()

    if decisao not in ("aprovar", "rejeitar"):
        raise HTTPException(
            status_code=400,
            detail="Decisão inválida. Use 'aprovar' ou 'rejeitar'.",
        )

    config = _config(req.thread_id)

    approval_graph = request.app.state.approval_graph

    # Verifica se existe uma interrupção pendente.
    snapshot = approval_graph.get_state(config)

    if not snapshot.interrupts:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Nenhuma aprovação pendente "
                f"para a thread '{req.thread_id}'."
            ),
        )

    result = approval_graph.invoke(
        Command(resume=decisao),
        config=config,
    )

    return {
        "status": "concluido",
        "answer": result["messages"][-1].content,
    }


# ============================================================
# MÉTRICAS DE NEGÓCIO
# ============================================================

@app.get("/metrics")
def metrics():
    """
    Métricas de negócio acumuladas.
    Complementa as métricas técnicas do Langfuse.
    """

    return {
        "business_metrics": get_metrics()
    }


# ============================================================
# TIME MULTIAGENTE
# ============================================================

@app.post("/team")
def team(req: TeamRequest):
    """
    Executa o time multiagente:
    supervisor + pesquisador + redator.
    """

    state = {
        "messages": [
            {
                "role": "user",
                "content": req.tarefa,
            }
        ],
        "tarefa": req.tarefa,
        "pesquisa": "",
        "resposta": "",
        "pesquisa_feita": False,
        "redacao_feita": False,
    }

    config = {
        "configurable": {
            "thread_id": req.thread_id
        },
        "callbacks": [
            langfuse_handler
        ],
    }

    result = team_graph.invoke(
        state,
        config=config,
    )

    return {
        "resposta": result["resposta"],
        "etapas": [
            message.content
            for message in result["messages"]
        ],
    }


# ============================================================
# EVALS - AVALIAÇÃO
# ============================================================

@app.get("/evals")
def evals():
    """
    Executa o harness de avaliação do agente.
    """

    return run_evals(agente_do_projeto)
