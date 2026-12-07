from types import SimpleNamespace

from src.finops_tracker import FinOpsTracker


def test_calculo_custo_finops():
    tracker = FinOpsTracker(modelo="gpt-4o-mini", cotacao_usd_brl=5.00)
    tracker.registrar_chamada_llm(SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=1_000_000))
    tracker.registrar_chamada_embedding("x" * 4_000_000)  # ~1M tokens

    relatorio = tracker.gerar_relatorio()

    # 0.15 (input) + 0.60 (output) + 0.02 (embedding) = 0.77 USD
    assert relatorio["unit_economics"]["custo_estimado_usd"] == 0.77
    assert relatorio["unit_economics"]["custo_estimado_brl"] == 3.85
    assert relatorio["consumo_tokens"]["total"] == 3_000_000
