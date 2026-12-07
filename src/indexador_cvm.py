import io
import os
import zipfile

import pandas as pd
import requests
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()

INDEX_NAME = "idx-demonstrativos-cvm"


def get_clients():
    openai_client = AzureOpenAI(
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_key=os.getenv("AZURE_OPENAI_KEY"),
        api_version="2024-08-01-preview",
    )
    search_endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
    search_cred = AzureKeyCredential(os.getenv("AZURE_SEARCH_KEY"))

    index_client = SearchIndexClient(endpoint=search_endpoint, credential=search_cred)
    search_client = SearchClient(endpoint=search_endpoint, index_name=INDEX_NAME, credential=search_cred)
    return openai_client, index_client, search_client


def criar_indice_vetorial(index_client: SearchIndexClient):
    """Cria a estrutura do índice no Azure AI Search com suporte a busca híbrida."""
    campos = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SearchableField(name="empresa", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="ano", type=SearchFieldDataType.Int32, filterable=True),
        SearchableField(name="conteudo", type=SearchFieldDataType.String),
        SearchField(
            name="vetor_conteudo",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=1536,
            vector_search_profile_name="perfil-hnsw",
        ),
    ]

    vector_search = VectorSearch(
        algorithms=[
            HnswAlgorithmConfiguration(name="algoritmo-hnsw"),
        ],
        profiles=[
            VectorSearchProfile(
                name="perfil-hnsw",
                algorithm_configuration_name="algoritmo-hnsw",
            )
        ],
    )

    indice = SearchIndex(name=INDEX_NAME, fields=campos, vector_search=vector_search)
    index_client.create_or_update_index(indice)



def gerar_embedding(openai_client: AzureOpenAI, texto: str) -> list[float]:
    deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")
    resposta = openai_client.embeddings.create(input=texto, model=deployment)
    return resposta.data[0].embedding


def indexar_balanco_cvm(ano: int = 2024, cnpj_alvo: str = "33.000.167/0001-01") -> dict:
    """Baixa o DFP da CVM, converte em documentos semânticos e envia ao Azure AI Search."""
    openai_client, index_client, search_client = get_clients()
    criar_indice_vetorial(index_client)

    url = f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip"
    resposta = requests.get(url, timeout=45)
    resposta.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(resposta.content)) as z:
        with z.open(f"dfp_cia_aberta_DRE_con_{ano}.csv") as f_dre:
            df_dre = pd.read_csv(f_dre, sep=";", encoding="ISO-8859-1")
        with z.open(f"dfp_cia_aberta_BPP_con_{ano}.csv") as f_bpp:
            df_bpp = pd.read_csv(f_bpp, sep=";", encoding="ISO-8859-1")

    dre_empresa = df_dre[(df_dre["CNPJ_CIA"] == cnpj_alvo) & (df_dre["ORDEM_EXERC"] == "ÚLTIMO")].head(25)
    # Filtra apenas as contas principais do Passivo e Patrimônio Líquido (nível 1 e 2, ex: "2", "2.03")
    bpp_empresa = df_bpp[
        (df_bpp["CNPJ_CIA"] == cnpj_alvo)
        & (df_bpp["ORDEM_EXERC"] == "ÚLTIMO")
        & (df_bpp["CD_CONTA"].str.len() <= 4)
    ]

    df_empresa = pd.concat([dre_empresa, bpp_empresa], ignore_index=True)


    if df_empresa.empty:
        return {"status": "aviso", "mensagem": f"Nenhum dado encontrado para o CNPJ {cnpj_alvo} em {ano}."}

    nome_empresa = str(df_empresa.iloc[0]["DENOM_CIA"])
    documentos = []

    for idx, row in df_empresa.iterrows():
        texto_semantico = (
            f"Empresa: {row['DENOM_CIA']} (CNPJ: {row['CNPJ_CIA']}) | Ano: {ano} | "
            f"Conta Contábil ({row['CD_CONTA']}): {row['DS_CONTA']} | "
            f"Valor: {row['VL_CONTA']} ({row['ESCALA_MOEDA']} de Reais)."
        )
        vetor = gerar_embedding(openai_client, texto_semantico)

        documentos.append(
            {
                "id": f"{cnpj_alvo.replace('/', '').replace('.', '').replace('-', '')}-{ano}-{idx}",
                "empresa": nome_empresa,
                "ano": ano,
                "conteudo": texto_semantico,
                "vetor_conteudo": vetor,
            }
        )

    search_client.upload_documents(documents=documentos)

    return {
        "status": "sucesso",
        "empresa": nome_empresa,
        "cnpj": cnpj_alvo,
        "ano": ano,
        "linhas_indexadas": len(documentos),
        "indice_destino": INDEX_NAME,
    }
