import json

from src.ferramentas_financeiras import calcular_indicadores_fundamentalistas


def test_calculo_indicadores_padrao():
    resultado_json = calcular_indicadores_fundamentalistas(
        preco_acao=35.00,
        lucro_liquido=2_000_000_000,
        patrimonio_liquido=10_000_000_000,
        numero_acoes=500_000_000,
        dividendos_pagos_12m=2.80
    )
    dados = json.loads(resultado_json)
    
    assert dados["LPA (Lucro por Ação)"] == 4.00
    assert dados["P/L (Preço/Lucro)"] == 8.75
    assert dados["ROE (%)"] == 20.00
    assert dados["Dividend Yield (%)"] == 8.00

def test_deteccao_anomalia_prejuizo_e_dy_atipico():
    resposta_json = calcular_indicadores_fundamentalistas(
        preco_acao=10.0,
        lucro_liquido=-500_000_000.0,
        patrimonio_liquido=2_000_000_000.0,
        numero_acoes=100_000_000,
        dividendos_pagos_12m=3.50,  # DY de 35% (> 25%)
    )
    dados = json.loads(resposta_json)

    assert dados["auditoria_anomalias"]["anomalia_detectada"] is True
    assert len(dados["auditoria_anomalias"]["alertas"]) == 3