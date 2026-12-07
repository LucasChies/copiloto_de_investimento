import pandas as pd
import zipfile
import io
import requests

def baixar_demonstrativo_cvm(ano: int = 2024, cnpj_alvo: str = "33.000.167/0001-01"): # Ex: Petrobras
    """
    Baixa o arquivo DFP (Demonstrações Financeiras Padronizadas) direto da CVM
    e filtra os dados contábeis da empresa desejada.
    """
    url = f"https://cvm.gov.br_{ano}.zip"
    print(f"Baixando dados da CVM para o ano {ano}...")
    
    resposta = requests.get(url)
    resposta.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(resposta.content)) as z:
        # Lendo a Demonstração do Resultado do Exercício (DRE) Consolidada
        nome_arquivo = f"dfp_cia_aberta_DRE_con_{ano}.csv"
        with z.open(nome_arquivo) as f:
            df = pd.read_csv(f, sep=";", encoding="ISO-8859-1")

    # Filtra pelo CNPJ e pega apenas o último exercício (ORDEM_EXERC == 'ÚLTIMO')
    df_empresa = df[(df["CNPJ_CIA"] == cnpj_alvo) & (df["ORDEM_EXERC"] == "ÚLTIMO")]
    
    # Seleciona colunas essenciais para o agente ler
    resumo = df_empresa[["DENOM_CIA", "DS_CONTA", "VL_CONTA", "ESCALA_MOEDA"]].head(15)
    return resumo.to_string(index=False)

if __name__ == "__main__":
    print(baixar_demonstrativo_cvm())
