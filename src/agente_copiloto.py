import json
import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from openai import AzureOpenAI
from pydantic import BaseModel, Field
from src.ferramentas_financeiras import (
    buscar_dados_cvm_rag,
    calcular_indicadores_fundamentalistas,
)
from src.indexador_cvm import indexar_balanco_cvm
from src.finops_tracker import FinOpsTracker
from pathlib import Path
from fastapi.responses import FileResponse


load_dotenv()

app = FastAPI(
    title="Copiloto de Investimentos & FinOps API",
    description="Agente de análise fundamentalista com Azure AI Foundry, RAG (CVM) e Function Calling.",
    version="2.0.0",
)


class PerguntaInvestimento(BaseModel):
    pergunta: str = Field(
        ...,
        min_length=10,
        examples=[
            "Qual foi o lucro líquido e a receita da Petrobras em 2024 segundo a CVM? "
            "Se a ação estiver a R$ 38,00 com 13 bilhões de ações, qual o P/L?"
        ],
    )


# Modelo de entrada para indexação via Swagger
class RequisicaoIndexacao(BaseModel):
    ano: int = Field(default=2024, ge=2010, le=2026, examples=[2024])
    cnpj: str = Field(
        default="33.000.167/0001-01",
        description="CNPJ formatado da companhia aberta na B3 (padrão: Petrobras)",
        examples=["33.000.167/0001-01"],
    )


def get_openai_client() -> AzureOpenAI:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = os.getenv("AZURE_OPENAI_KEY")
    if not endpoint or not api_key:
        raise ValueError("Credenciais do Azure OpenAI não configuradas no ambiente.")

    return AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version="2024-08-01-preview",
    )


tools = [
    {
        "type": "function",
        "function": {
            "name": "calcular_indicadores_fundamentalistas",
            "description": "Calcula LPA, P/L, ROE e Dividend Yield a partir de dados contábeis.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preco_acao": {"type": "number", "description": "Cotação atual da ação em R$"},
                    "lucro_liquido": {"type": "number", "description": "Lucro líquido anual em R$"},
                    "patrimonio_liquido": {"type": "number", "description": "Patrimônio líquido em R$"},
                    "numero_acoes": {"type": "integer", "description": "Quantidade total de ações emitidas"},
                    "dividendos_pagos_12m": {
                        "type": "number",
                        "description": "Dividendos pagos por ação nos últimos 12 meses",
                    },
                },
                "required": [
                    "preco_acao",
                    "lucro_liquido",
                    "numero_acoes",
                ],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "buscar_dados_cvm_rag",
            "description": (
                "Consulta demonstrativos financeiros oficiais (DRE, Receita, Lucro) "
                "de empresas da B3 registrados na CVM."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "consulta": {
                        "type": "string",
                        "description": "Pergunta ou termo contábil para buscar nos balanços da CVM (ex: 'Receita líquida Petrobras 2024')",
                    }
                },
                "required": ["consulta"],
            },
        },
    },
]


def consultar_copiloto(pergunta_usuario: str) -> dict:
    client = get_openai_client()
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "ai-copilot-finance")
    tracker = FinOpsTracker(modelo=deployment)

    mensagens = [
        {
            "role": "system",
            "content": (
                "Você é um Analista de Investimentos Sênior especializado no mercado brasileiro (B3). "
                "Use 'buscar_dados_cvm_rag' sempre que precisar de números contábeis oficiais de empresas. "
                "Use 'calcular_indicadores_fundamentalistas' para calcular múltiplos com precisão. "
                "Se 'auditoria_anomalias.anomalia_detectada' for verdadeiro, destaque obrigatoriamente uma seção "
                "Alertas de Auditoria e Anomalias' explicando os riscos identificados. "
                "Nunca invente dados contábeis ou faça cálculos de cabeça. Cite a fonte CVM."

            ),
        },
        {"role": "user", "content": pergunta_usuario},
    ]

    resposta = client.chat.completions.create(
        model=deployment,
        messages=mensagens,
        tools=tools,
        tool_choice="auto",
    )
    tracker.registrar_chamada_llm(resposta.usage)

    msg_resposta = resposta.choices[0].message
    ferramentas_usadas = []

    while msg_resposta.tool_calls:
        mensagens.append(msg_resposta)

        for tool_call in msg_resposta.tool_calls:
            nome_funcao = tool_call.function.name
            args = json.loads(tool_call.function.arguments)
            ferramentas_usadas.append(nome_funcao)

            if nome_funcao == "calcular_indicadores_fundamentalistas":
                resultado = calcular_indicadores_fundamentalistas(**args)
            elif nome_funcao == "buscar_dados_cvm_rag":
                tracker.registrar_chamada_embedding(args.get("consulta", ""))
                resultado = buscar_dados_cvm_rag(**args)
            else:
                resultado = "Ferramenta não reconhecida."

            mensagens.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": resultado,
                }
            )

        resposta = client.chat.completions.create(
            model=deployment,
            messages=mensagens,
            tools=tools,
            tool_choice="auto",
        )
        tracker.registrar_chamada_llm(resposta.usage)
        msg_resposta = resposta.choices[0].message

    return {
        "analise": msg_resposta.content,
        "ferramentas_acionadas": ferramentas_usadas,
        "telemetria_finops": tracker.gerar_relatorio(),
    }



@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/", include_in_schema=False)
def interface_visual():
    """Serve a interface web estática na URL principal sem custo adicional."""
    caminho_html = Path(__file__).parent / "static" / "index.html"
    return FileResponse(caminho_html)



@app.post("/analisar")
def analisar_ativo(payload: PerguntaInvestimento):
    try:
        return consultar_copiloto(payload.pergunta)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

@app.post("/indexar-cvm")
def endpoint_indexar_cvm(payload: RequisicaoIndexacao):
    """Baixa os demonstrativos oficiais da CVM, gera embeddings e indexa no Azure AI Search."""
    try:
        return indexar_balanco_cvm(ano=payload.ano, cnpj_alvo=payload.cnpj)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e