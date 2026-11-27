# Agente de Inteligência Artificial para Suporte e Operações B2B (CS) - SaaS Base

Este repositório contém o agente inteligente construído com **LangGraph** e exposto via **FastAPI** para automatizar o fluxo de atendimento e suporte a operações B2B. O foco do agente é interagir em linguagem natural, buscar empresas e planos de assinatura cadastrados no sistema SaaS Base e, seguindo regras estritas de negócios, efetuar a inclusão de créditos de API extras para os clientes.

## 🛠️ Tecnologias Utilizadas

- **Python 3.11+**
- **LangGraph**: Orquestração e controle de fluxo do agente por meio de grafos de estado cíclicos.
- **FastAPI**: Criação e exposição do endpoint HTTP assíncrono para integração operacional.
- **Pydantic**: Definição de contratos de dados (schemas) e validação estrita dos argumentos das ferramentas.
- **Uvicorn**: Servidor ASGI de alta performance para execução da API.
- **Groq/LangChain**: Integração com LLMs avançados para entendimento de intenções em linguagem natural.

---

## 📐 Arquitetura do Grafo de Estado (LangGraph)

O agente é modelado como um grafo direcionado que armazena informações críticas na estrutura `AgentState` e valida de forma determinística os limites de negócio antes de interagir com o sistema legado (SaaS Base).

```mermaid
graph TD
    Start([Início]) --> NodeLLM[Nó LLM: Raciocínio & Decisão]
    NodeLLM --> Condicional{Iterações >= 5?}
    Condicional -- Sim --> End([Fim / END])
    Condicional -- Não --> NodeTools[Nó Ferramentas: Executar Chamadas API]
    NodeTools --> NodeValidation[Nó Validação: Regras de Negócio]
    NodeValidation --> NodeLLM
```

### Estrutura de Estado (`AgentState`)
```python
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add] # Histórico de conversa
    empresa_id: str | None                                   # ID técnico obtido na consulta
    assinatura_id: str | None                                # Identificador da assinatura
    status_assinatura: str | None                            # Status retornado (Ex: 'ativa', 'inativa')
    saldo_atual: float | None                                # Saldo corrente de créditos
    creditos_solicitados: int | None                         # Quantidade requisitada pelo cliente
    iteracoes: int                                           # Controle de loop (Recursion limit local)
```

---

## 🔒 Regras de Negócio (Guardrails de Segurança)

Antes que qualquer crédito seja efetivamente injetado no SaaS Base através do endpoint `POST /assinaturas/{id}/creditos`, o **Nó de Validação** verifica de forma rigorosa as seguintes premissas:

1. **Status da Assinatura**: A assinatura do cliente deve estar estritamente no estado de `"ativa"`.
2. **Sinalização do Valor**: A quantidade de créditos solicitada deve ser um número inteiro estritamente positivo (`> 0`).
3. **Teto Operacional Máximo**: Cada solicitação de adição de créditos é limitada a um teto máximo de **3.000 créditos** por operação. Se o valor for superior, o fluxo é imediatamente bloqueado e um parecer de erro é gerado.

---

## 🚀 Endpoints da API

### Executar Instrução do Agente
- **Método:** `POST`
- **Rota:** `/agent/executar`
- **Payload de Entrada (JSON):**
  ```json
  {
    "instrucao": "Por favor, adicione 1500 créditos extras para a empresa TechStore."
  }
  ```
- **Resposta de Retorno (JSON - Sucesso):**
  ```json
  {
    "parecer": "Validação aprovada! Prosseguindo com 1500 créditos.",
    "empresa_id": "b83c5a61-84f9-4b6e-a3b0-681b9fe5567d",
    "assinatura_id": "sub_99a8b1",
    "status_assinatura": "ativa",
    "saldo_atual": 450.0,
    "creditos_adicionados": 1500,
    "sucesso": true
  }
  ```

---

## 💻 Como Rodar o Projeto

1. **Configurar o Ambiente (.env)**
   Crie um arquivo `.env` preenchendo as chaves necessárias:
   ```bash
   GROQ_API_KEY=sua_chave_groq_aqui
   SAAS_API_URL=http://localhost:8000
   PORT=8001
   ```

2. **Instalar Dependências**
   Com o `uv` ou `pip`:
   ```bash
   pip install -r pyproject.toml
   ```

3. **Iniciar o Agente**
   ```bash
   uvicorn agente:app_api --host 0.0.0.0 --port 8001 --reload
   ```
