import json
import os
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from openai import AzureOpenAI


def calcular_indicadores_fundamentalistas(
    preco_acao: float | None = None,
    lucro_liquido: float | None = None,
    patrimonio_liquido: float | None = None,
    numero_acoes: int | None = None,
    dividendos_pagos_12m: float | None = None,
) -> str:
    """Calcula múltiplos fundamentalistas e audita anomalias contábeis ou distorções de mercado."""
    preco = preco_acao or 0.0
    lucro = lucro_liquido or 0.0
    patrimonio = patrimonio_liquido or 0.0
    acoes = numero_acoes or 0
    dividendos = dividendos_pagos_12m or 0.0

    lpa = (lucro / acoes) if acoes > 0 else 0.0
    # Calcula P/L mesmo com prejuízo (lucro negativo) para permitir detecção de anomalia
    p_l = (preco / lpa) if lpa != 0 and preco > 0 else 0.0
    roe = ((lucro / patrimonio) * 100) if patrimonio != 0 else 0.0
    dy = ((dividendos / preco) * 100) if preco > 0 and dividendos > 0 else 0.0

    alertas_anomalia = []

    if p_l < 0 or lucro < 0:
        alertas_anomalia.append(
            "ALERTA DE ANOMALIA (Prejuízo / P/L Negativo): A companhia apresentou lucro líquido negativo no período, "
            "exigindo investigação sobre eventos não recorrentes ou deterioração operacional."
        )

    if patrimonio < 0:
        alertas_anomalia.append(
            "ALERTA CRÍTICO (Passivo a Descoberto): Patrimônio Líquido negativo na CVM, indicando risco elevado de solvência."
        )
    elif patrimonio > 0 and roe < 0:
        alertas_anomalia.append(
            "ALERTA DE ANOMALIA (ROE Negativo): Retorno sobre o Patrimônio Líquido abaixo de 0%, sinalizando destruição de valor no exercício."
        )

    if dy > 25.0:
        alertas_anomalia.append(
            f"ALERTA DE DISTORÇÃO (Dividend Yield de {round(dy, 2)}% > 25%): Rendimento atípico, sugerindo distribuição extraordinária "
            "não recorrente, desinvestimento ou queda abrupta na cotação."
        )

    resultado = {
        "LPA (Lucro por Ação)": round(lpa, 2) if acoes > 0 else "Não informado",
        "P/L (Preço/Lucro)": round(p_l, 2) if lpa != 0 and preco > 0 else "Não aplicável/informado",
        "ROE (%)": round(roe, 2) if patrimonio != 0 else "Patrimônio líquido não informado",
        "Dividend Yield (%)": round(dy, 2) if dividendos > 0 else "Dividendos não informados",
        "auditoria_anomalias": {
            "anomalia_detectada": len(alertas_anomalia) > 0,
            "alertas": alertas_anomalia if alertas_anomalia else ["Nenhuma anomalia ou distorção contábil detectada."],
        },
    }
    return json.dumps(resultado, ensure_ascii=False)




def buscar_dados_cvm_rag(consulta: str) -> str:
    """Busca dados contábeis oficiais (DRE/Balanço da CVM) via Busca Híbrida no Azure AI Search."""
    openai_client = AzureOpenAI(
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_key=os.getenv("AZURE_OPENAI_KEY"),
        api_version="2024-08-01-preview",
    )
    search_client = SearchClient(
        endpoint=os.getenv("AZURE_SEARCH_ENDPOINT"),
        index_name="idx-demonstrativos-cvm",
        credential=AzureKeyCredential(os.getenv("AZURE_SEARCH_KEY")),
    )

    emb_deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")
    vetor_pergunta = openai_client.embeddings.create(input=consulta, model=emb_deployment).data[0].embedding

    vector_query = VectorizedQuery(vector=vetor_pergunta, k_nearest_neighbors=5, fields="vetor_conteudo")

    resultados = search_client.search(
        search_text=consulta,
        vector_queries=[vector_query],
        top=5,
    )

    trechos = [doc["conteudo"] for doc in resultados]
    if not trechos:
        return "Nenhum dado contábil encontrado na base da CVM para essa consulta."

    return "\n".join(trechos)

