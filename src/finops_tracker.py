import os


class FinOpsTracker:
    """
    Rastreador de Unit Economics e Governança de Custos (FinOps) para Azure AI Foundry.
    Preços de referência Azure OpenAI (Standard - por 1 milhão de tokens):
    - gpt-4o-mini: US$ 0.15 / 1M input tokens | US$ 0.60 / 1M output tokens
    - text-embedding-3-small: US$ 0.02 / 1M input tokens
    """

    PRECOS_POR_MILHAO_USD = {
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "ai-copilot-finance": {"input": 0.15, "output": 0.60},  # Alias do seu deployment
        "text-embedding-3-small": {"input": 0.02, "output": 0.00},
    }

    def __init__(self, modelo: str, cotacao_usd_brl: float | None = None):
        self.modelo = modelo
        self.cotacao_usd_brl = cotacao_usd_brl or float(os.getenv("COTACAO_USD_BRL", "5.80"))
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.embedding_tokens = 0
        self.chamadas_llm = 0
        self.chamadas_rag = 0

    def registrar_chamada_llm(self, usage) -> None:
        """Soma tokens de entrada e saída de cada turno do agente."""
        self.chamadas_llm += 1
        if usage:
            self.prompt_tokens += getattr(usage, "prompt_tokens", 0)
            self.completion_tokens += getattr(usage, "completion_tokens", 0)

    def registrar_chamada_embedding(self, texto: str) -> None:
        """Estima tokens gastos na vetorização da consulta RAG (~1 token a cada 4 caracteres)."""
        self.chamadas_rag += 1
        self.embedding_tokens += max(1, len(texto) // 4)

    def gerar_relatorio(self) -> dict:
        tabela = self.PRECOS_POR_MILHAO_USD.get(
            self.modelo, self.PRECOS_POR_MILHAO_USD["gpt-4o-mini"]
        )
        preco_emb = self.PRECOS_POR_MILHAO_USD["text-embedding-3-small"]["input"]

        custo_input_usd = (self.prompt_tokens / 1_000_000) * tabela["input"]
        custo_output_usd = (self.completion_tokens / 1_000_000) * tabela["output"]
        custo_emb_usd = (self.embedding_tokens / 1_000_000) * preco_emb

        custo_total_usd = custo_input_usd + custo_output_usd + custo_emb_usd
        custo_total_brl = custo_total_usd * self.cotacao_usd_brl
        tokens_totais = self.prompt_tokens + self.completion_tokens + self.embedding_tokens

        return {
            "modelo_llm": self.modelo,
            "chamadas_executadas": {
                "turnos_llm": self.chamadas_llm,
                "consultas_rag": self.chamadas_rag,
            },
            "consumo_tokens": {
                "entrada_prompt": self.prompt_tokens,
                "saida_completion": self.completion_tokens,
                "embeddings_rag": self.embedding_tokens,
                "total": tokens_totais,
            },
            "unit_economics": {
                "custo_estimado_usd": round(custo_total_usd, 6),
                "custo_estimado_brl": round(custo_total_brl, 6),
                "cotacao_usd_referencia": self.cotacao_usd_brl,
                "projecao_10k_requisicoes_brl": round(custo_total_brl * 10_000, 2),
            },
        }
