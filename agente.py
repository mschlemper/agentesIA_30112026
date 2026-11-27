import os
import json
import requests
from typing import TypedDict, Annotated, Sequence
import operator

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END

load_dotenv()

# -------------------------------------------------------------------------
# 1. ESTADO DO GRAFO (AgentState)
# -------------------------------------------------------------------------
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    empresa_id: str | None
    assinatura_id: str | None
    status_assinatura: str | None
    saldo_atual: float | None
    creditos_solicitados: int | None
    iteracoes: int

# -------------------------------------------------------------------------
# 2. FERRAMENTAS INTEGRADAS (@tool)
# -------------------------------------------------------------------------
BASE_URL = os.environ.get("SAAS_API_URL", "http://localhost:8000")

class BuscarEmpresaSchema(BaseModel):
    nome: str = Field(..., description="Nome fantasia ou parte do nome da empresa para busca")

class ConsultarAssinaturaSchema(BaseModel):
    empresa_id: str = Field(..., description="Identificador único da empresa (ID técnico)")

class IncluirCreditosSchema(BaseModel):
    assinatura_id: str = Field(..., description="Identificador único da assinatura do cliente")
    quantidade: int = Field(..., description="Quantidade de créditos adicionais a ser incluída (deve ser positiva e <= 3000)")

@tool(args_schema=BuscarEmpresaSchema)
def buscar_empresa(nome: str) -> str:
    """Busca informações de uma empresa a partir do seu nome fantasia."""
    try:
        response = requests.get(f"{BASE_URL}/empresas", params={"nome": nome}, timeout=10)
        if response.status_code == 200:
            return response.text
        elif response.status_code == 404:
            return f"Erro: Nenhuma empresa encontrada com o nome '{nome}'."
        else:
            return f"Erro na API ({response.status_code}): {response.text}"
    except requests.exceptions.RequestException as e:
        return f"Erro de conexão com o SaaS: {str(e)}"

@tool(args_schema=ConsultarAssinaturaSchema)
def consultar_assinatura(empresa_id: str) -> str:
    """Obtém os detalhes da assinatura e saldo atual do cliente usando o empresa_id."""
    try:
        response = requests.get(f"{BASE_URL}/assinaturas/{empresa_id}", timeout=10)
        if response.status_code == 200:
            return response.text
        elif response.status_code == 404:
            return f"Erro: Assinatura não encontrada para o empresa_id '{empresa_id}'."
        else:
            return f"Erro na API ({response.status_code}): {response.text}"
    except requests.exceptions.RequestException as e:
        return f"Erro de conexão com o SaaS: {str(e)}"

@tool(args_schema=IncluirCreditosSchema)
def incluir_creditos(assinatura_id: str, quantidade: int) -> str:
    """Adiciona créditos de API extras à assinatura ativa identificada por assinatura_id."""
    if quantidade <= 0 or quantidade > 3000:
        return f"Erro: Operação recusada. Quantidade de créditos ({quantidade}) viola as regras de negócio."
    try:
        url = f"{BASE_URL}/assinaturas/{assinatura_id}/creditos"
        response = requests.post(url, json={"creditos": quantidade}, timeout=10)
        if response.status_code in (200, 201):
            return response.text
        else:
            return f"Erro na API ({response.status_code}): {response.text}"
    except requests.exceptions.RequestException as e:
        return f"Erro de conexão com o SaaS: {str(e)}"

# -------------------------------------------------------------------------
# 3. NÓS E ARESTAS DO LANGGRAPH
# -------------------------------------------------------------------------
def node_llm(state: AgentState):
    print("[NÓ LLM] Processando intencionalidade do analista de CS...")
    novas_iteracoes = state.get("iteracoes", 0) + 1
    return {"iteracoes": novas_iteracoes}

def node_tools(state: AgentState):
    print("[NÓ FERRAMENTAS] Gerenciando execução de ferramentas de consulta e ações...")
    return {}

def node_validation(state: AgentState):
    print("[NÓ VALIDAÇÃO] Validando regras de negócio...")
    status = state.get("status_assinatura")
    creditos = state.get("creditos_solicitados")

    if status != "ativa":
        rejeicao = f"Operação recusada: Assinatura está com status '{status}'."
        return {"messages": [SystemMessage(content=rejeicao)], "creditos_solicitados": None}

    if creditos is None or creditos <= 0:
        rejeicao = "Operação recusada: A quantidade de créditos extras deve ser positiva."
        return {"messages": [SystemMessage(content=rejeicao)], "creditos_solicitados": None}

    if creditos > 3000:
        rejeicao = f"Operação recusada: Solicitação de {creditos} créditos excede o limite operacional de 3.000."
        return {"messages": [SystemMessage(content=rejeicao)], "creditos_solicitados": None}

    sucesso = f"Validação aprovada! Prosseguindo com {creditos} créditos."
    return {"messages": [SystemMessage(content=sucesso)]}

def condicional_proximo_passo(state: AgentState):
    if state.get("iteracoes", 0) >= 5:
        return END
    return "tools"

workflow = StateGraph(AgentState)
workflow.add_node("llm", node_llm)
workflow.add_node("tools", node_tools)
workflow.add_node("validation", node_validation)

workflow.set_entry_point("llm")
workflow.add_conditional_edges("llm", condicional_proximo_passo, {"tools": "tools", END: END})
workflow.add_edge("tools", "validation")
workflow.add_edge("validation", "llm")

app_graph = workflow.compile()

# -------------------------------------------------------------------------
# 4. INSTÂNCIA DO FASTAPI
# -------------------------------------------------------------------------
app_api = FastAPI(
    title="API do Agente de IA SaaS B2B",
    description="Exposição do fluxo operacional do agente de CS via LangGraph",
    version="1.0.0"
)

class InstrucaoRequest(BaseModel):
    instrucao: str

class RespostaAgenteResponse(BaseModel):
    parecer: str
    empresa_id: str | None
    assinatura_id: str | None
    status_assinatura: str | None
    saldo_atual: float | None
    creditos_adicionados: int | None
    sucesso: bool

@app_api.post("/agent/executar", response_model=RespostaAgenteResponse)
def executar_agente(payload: InstrucaoRequest):
    try:
        estado_inicial = {
            "messages": [HumanMessage(content=payload.instrucao)],
            "empresa_id": None,
            "assinatura_id": None,
            "status_assinatura": None,
            "saldo_atual": None,
            "creditos_solicitados": None,
            "iteracoes": 0
        }
        
        resultado_final = app_graph.invoke(estado_inicial)
        
        parecer_final = "Operação finalizada pelo assistente."
        if resultado_final["messages"]:
            parecer_final = resultado_final["messages"][-1].content
            
        sucesso_operacao = (
            resultado_final.get("status_assinatura") == "ativa" and 
            resultado_final.get("creditos_solicitados") is not None and 
            resultado_final.get("creditos_solicitados") > 0
        )
        
        return RespostaAgenteResponse(
            parecer=parecer_final,
            empresa_id=resultado_final.get("empresa_id"),
            assinatura_id=resultado_final.get("assinatura_id"),
            status_assinatura=resultado_final.get("status_assinatura"),
            saldo_atual=resultado_final.get("saldo_atual"),
            creditos_adicionados=resultado_final.get("creditos_solicitados") if sucesso_operacao else None,
            sucesso=sucesso_operacao
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na execução do agente: {str(e)}")
