# 📈 Copiloto de Investimentos B3 & FinOps (Azure AI Foundry + DevSecOps)

[![Python 3.11](https://shields.io)](https://python.org)
[![FastAPI](https://shields.io)](https://tiangolo.com)
[![Terraform](https://shields.io)](https://terraform.io)
[![Azure Container Apps](https://shields.io)](https://microsoft.com)
[![DevSecOps](https://shields.io)]()

Agente de análise fundamentalista para o mercado financeiro brasileiro (**B3**), construído sobre a arquitetura do **Azure AI Foundry**, combinando **Frontend Web embutido**, **RAG Híbrido** com demonstrativos oficiais da **CVM (DRE + Balanço Patrimonial)**, **Function Calling** com cálculos determinísticos em Python e governança de **Unit Economics (FinOps)** em tempo real.

---

## 🖼️ Demonstração em Execução

![Interface do Copiloto B3 & FinOps](docs/demo-copiloto.png)


---

## 🏗️ Arquitetura da Solução

```mermaid
flowchart LR
    User([Investidor / Portal Web]) -->|HTTPS| ACA[Azure Container Apps<br/>FastAPI + Frontend HTML/CSS/JS<br/>Scale-to-Zero]
    
    subgraph Governança & Segurança
        KV[Azure Key Vault<br/>Access Policies + Managed Identity] -.->|Injeção Segura de Segredos| ACA
        ACR[Azure Container Registry] -.->|Pull da imagem| ACA
    end

    subgraph Inteligência Artificial & Dados
        ACA <-->|Chat & Multi-Step Tool Calling| OAI[Azure OpenAI<br/>gpt-4o-mini]
        ACA <-->|Busca Híbrida Vetorial| SRCH[Azure AI Search<br/>Índice DRE + BPP CVM]
        ACA -->|Cálculo determinístico| PY[Motor Python<br/>LPA, P/L, ROE, DY]
        CVM[(Portal Dados Abertos CVM)] -->|Ingestão / Embeddings| SRCH
    end
```

---

## ✨ Diferenciais Técnicos & Arquiteturais

1. **Agente Multi-Tool com Encadeamento de Ferramentas:**
   - **Prevenção de Alucinação Matemática:** O LLM não calcula indicadores "de cabeça". Ele extrai os parâmetros contábeis e aciona funções determinísticas em Python (`calcular_indicadores_fundamentalistas`) para calcular **LPA, P/L, ROE e Dividend Yield** com exatidão.
   - **RAG Regulatório Multi-Demonstrativo (CVM):** Através de **Busca Híbrida (Texto + Vetores HNSW)** no **Azure AI Search** com `text-embedding-3-small`, o copiloto ingere e consulta tanto a **DRE** (Receita, Lucro Líquido) quanto o **Balanço Patrimonial Passivo — BPP** (Patrimônio Líquido) diretamente do Portal de Dados Abertos da CVM.
2. **Auditoria Contábil & Detecção de Anomalias Financeiras:**
   - Motor determinístico integrado que audita automaticamente os balanços e cenários simulados, emitindo alertas de risco sempre que identifica:
     - **Prejuízo / P/L Negativo** (deterioração operacional ou eventos não recorrentes);
     - **Passivo a Descoberto** (Patrimônio Líquido negativo na CVM / risco de solvência);
     - **ROE Negativo** (destruição de valor no exercício);
     - **Dividend Yield Atípico (> 25%)** (distorções de preço, desinvestimentos ou distribuições extraordinárias).
3. **FinOps & Unit Economics Nativo (Custo Zero Extra de Interface):**
   - **Frontend Embutido:** Interface web responsiva (HTML/CSS/JS) servida diretamente pelo FastAPI dentro do mesmo container, eliminando custos adicionais de hospedagem estática ou App Service extra.
   - **Telemetria em Tempo Real:** Cada análise exibe o custo estimado da requisição em **USD** e **BRL** (separando tokens de *Prompt*, *Completion* e *Embeddings*) e projeta o custo em escala para **10.000 consultas** (~R\$ 39,29).
   - **Hospedagem Serverless (`min_replicas = 0`):** Azure Container Apps configurado com *scale-to-zero*, zerando custos ociosos.
   - **Tagueamento FinOps:** Todos os recursos provisionados via Terraform possuem tags obrigatórias (`Projeto`, `CentroCusto`, `Ambiente`, `ManagedBy`) para rastreabilidade no *Azure Cost Management*.
   - 
---

## 🛡️ Arquitetura DevSecOps & Otimização de Custos (FinOps)

Toda a infraestrutura foi provisionada como código (**IaC com Terraform**) seguindo os princípios do *Azure Well-Architected Framework* para equilibrar segurança corporativa e eficiência financeira:

| Componente Azure | Pilar | Decisão Arquitetural & Impacto |
| :--- | :--- | :--- |
| **Azure Container Apps (`min_replicas = 0`)** | **FinOps** | Hospedagem *serverless* com **Scale-to-Zero**. Diferente de um App Service dedicado (que cobra 24/7 mesmo ocioso), o container escala a zero quando não há requisições, **eliminando custos ociosos** em ambientes de portfólio e homologação. |
| **Frontend Embutido no FastAPI** | **FinOps** | Interface web (HTML/CSS/JS) servida diretamente pelo mesmo container da API, evitando custos extras de provisionamento de *Static Web Apps*, *Storage Accounts* ou servidores frontend separados. |
| **Azure Key Vault + Managed Identity** | **DevSecOps** | Armazenamento centralizado de chaves críticas (`AZURE_OPENAI_KEY`, `AZURE_SEARCH_KEY`), injetadas no Container App a partir do Key Vault. O `.env` serve só para desenvolvimento local e está no `.gitignore`. |
| **Managed Identity** | **DevSecOps** | O Container App lê os segredos do Key Vault com identidade gerenciada pelo Entra ID, sem credencial armazenada para esse acesso. |
| **Azure Container Registry** | **DevSecOps** | Hoje o *pull* usa a credencial de administrador do ACR, guardada como segredo do Container App. A migração para a permissão `AcrPull` via Managed Identity está pendente. |
| **Azure AI Foundry (`gpt-4o-mini` + `text-embedding-3-small`)** | **FinOps** | Seleção de modelos de alta eficiência e baixo custo por token, mantendo o custo médio abaixo de **R$ 0,004 por análise completa** com RAG híbrido. |
| **Esteiras CI/CD (Azure DevOps)** | **DevSecOps** | Gates de qualidade antes do deploy: **Ruff**, **Bandit (SAST)** e **Pytest** na aplicação, que bloqueiam o deploy em caso de falha. Na infraestrutura, **TFLint** e **Checkov** (este em modo informativo). |


## 📂 Estrutura do Projeto

```text
├── .azure-pipelines/
│   ├── pipeline-infra.yaml         # CI/CD de Infraestrutura (TFLint + Checkov + Terraform)
│   └── pipeline-app.yaml           # CI/CD da Aplicação (Ruff + Bandit + Pytest + ACR/ACA)
├── infra/
│   ├── main.tf                     # Recursos Azure (OpenAI, AI Search, Key Vault, ACR, ACA)
│   └── output.tf                   # Endpoints públicos e referências
├── docs/
│   ├── demo-copiloto.png           # Evidência do funcionamento da ferramenta
│   └── Azure-Infra-copiloto.png    # Infraestrutura do Azure
├── src/
│   ├── agente_copiloto.py          # API FastAPI, rotas do Frontend e orquestrador Multi-Tool
│   ├── static/
│   │   └── index.html              # Interface Web do Copiloto com painel FinOps em tempo real
│   ├── ferramentas_financeiras.py  # Funções de cálculo fundamentalista e busca híbrida RAG
│   ├── indexador_cvm.py            # Pipeline ETL de ingestão (DRE + BPP CVM) e embeddings
│   └── finops_tracker.py           # Motor de telemetria e Unit Economics (USD/BRL)
├── tests/
│   ├── test_tools.py               # Testes unitários dos indicadores financeiros
│   └── test_finops.py              # Testes unitários de cálculo de custo por token
├── Dockerfile                      # Imagem otimizada Python 3.11-slim
├── pyproject.toml                  # Configurações do Ruff e Bandit
└── requirements.txt                # Dependências do projeto
```

---

## 🚀 Endpoints & Interface

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/` | Portal Web interativo do Copiloto de Investimentos & FinOps |
| `GET` | `/docs` | Documentação interativa OpenAPI / Swagger |
| `GET` | `/health` | Health check para monitoramento do Azure Container Apps |
| `POST` | `/indexar-cvm` | Baixa DRE + Balanço Patrimonial (BPP) da CVM por CNPJ/Ano e indexa no AI Search |
| `POST` | `/analisar` | Recebe perguntas em linguagem natural, consulta a CVM, calcula múltiplos e retorna telemetria FinOps |

---

## 📊 Exemplos Reais de Execução (Vale S.A. — DFP 2025)

### 1. Análise Fundamentalista Oficial (CVM)
* **Consulta:** *"Consulte os dados oficiais da CVM de 2025 da Vale (Receita, Lucro Líquido e Patrimônio Líquido) e calcule o P/L e o ROE considerando cotação de R$ 58,00 e 4,5 bilhões de ações."*
* **Ferramentas Acionadas Autonomamente:** `buscar_dados_cvm_rag` (3x) → `calcular_indicadores_fundamentalistas` (1x)
* **Dados Extraídos da CVM:** Receita R$ 213,6 bi | Lucro Líquido R$ 11,8 bi | Patrimônio Líquido R$ 188,9 bi
* **Múltiplos Calculados:** P/L = **22,1** | ROE = **6,25%**
* **Custo FinOps da Consulta:** **R$ 0,003929** ($ 0.000677 USD / 3.660 tokens) — Projeção 10k consultas: **R$ 39,29**

### 2. Teste de Estresse & Detecção de Anomalias Contábeis
* **Consulta:** *"Consulte os dados da Vale em 2025 na CVM, mas simule um cenário de estresse com prejuízo líquido de R$ 5 bilhões e dividendos pagos de R$ 18,00 por ação (cotação R$ 58,00 e 4,5 bilhões de ações) para avaliar os indicadores e possíveis anomalias."*
* **Indicadores Calculados:** LPA = **-R$ 1,11** | P/L = **-52,2** | ROE = **-2,65%** | Dividend Yield = **31,03%**
* **Alertas Disparados Automaticamente:**
  1. `ALERTA DE ANOMALIA (Prejuízo / P/L Negativo)`
  2. `ALERTA DE ANOMALIA (ROE Negativo - Destruição de Valor)`
  3. `ALERTA DE DISTORÇÃO (Dividend Yield > 25% - Rendimento Atípico)`