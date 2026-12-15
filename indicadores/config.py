"""
Parâmetros do termômetro macro e do encaixe das carteiras.

Tudo o que é escolha de método (pesos, janelas, réguas, carteiras de exemplo) fica aqui,
para que mudar um peso não exija mexer no cálculo. Os valores são a proposta da
metodologia de 03/12/2026 e devem ser calibrados com o histórico.
"""

# ---------------------------------------------------------------- régua de percentil
JANELA_ANOS = 10          # H = valores do indicador nos 10 anos anteriores
HISTORICO_MINIMO_DU = 756  # sem 3 anos de história (dias úteis) não há nota
COBERTURA_MINIMA = 0.70   # termômetro só sai com >= 70% do peso com dado

# ---------------------------------------------------------------- pilares e indicadores
# sentido: +1 = maior é melhor (mais favorável a sair do CDI); -1 = maior é pior.
INDICADORES = {
    "JR01": dict(pilar="JR", peso=0.50, sentido=+1, nome="Juro real de mercado (IPCA+ ~5 anos)", unidade="% a.a."),
    "JR03": dict(pilar="JR", peso=0.50, sentido=+1, nome="Prêmio a termo: pré ~3 anos − CDI esperado 3 anos", unidade="p.p."),
    "IN01": dict(pilar="IN", peso=0.50, sentido=-1, nome="IPCA 12 meses − meta vigente", unidade="p.p."),
    "IN02": dict(pilar="IN", peso=0.50, sentido=-1, nome="Focus IPCA 12 meses − meta média 12 meses", unidade="p.p."),
    "VJ01": dict(pilar="VJ", peso=1.00, sentido=-1, nome="Volatilidade da taxa pré ~3 anos (63 du)", unidade="bp/dia"),
    "AT01": dict(pilar="AT", peso=0.50, sentido=+1, nome="IBC-Br dessazonalizado, variação em 12 meses", unidade="%"),
    "AT02": dict(pilar="AT", peso=0.50, sentido=+1, nome="Focus PIB, horizonte constante de 12 meses", unidade="%"),
    "EX01": dict(pilar="EX", peso=0.50, sentido=-1, nome="Volatilidade anualizada da PTAX (63 du)", unidade="% a.a."),
    "EX02": dict(pilar="EX", peso=0.50, sentido=-1, nome="Queda do Ibovespa desde o pico de 12 meses", unidade="%"),
}
# EX03 (risco país) é lacuna explícita: o EMBI+ do Ipeadata parou em 30/07/2024 e ainda não há
# fonte oficial substituta. Fica fora da soma de pesos e aparece como pendente na saída.
PENDENTES = {"EX03": "Risco país: sem fonte oficial desde 30/07/2024 (EMBI+ Ipeadata inativo)"}

# Leituras do termômetro. "calma" é a da metodologia de 03/12 (mercado calmo e economia forte =
# favorável). "preco_do_risco" trata estresse como oportunidade: volatilidade alta, câmbio
# estressado, bolsa em queda e crescimento fraco costumam vir com prêmio alto na curva, que
# depois paga o carrego. Só os sentidos mudam; pesos e réguas são os mesmos.
LEITURA_PADRAO = "calma"
LEITURAS = {
    "calma": {},
    "preco_do_risco": {"VJ01": +1, "EX01": +1, "EX02": +1, "AT01": -1, "AT02": -1},
}
NOME_LEITURA = {"calma": "calma (metodologia)", "preco_do_risco": "preço do risco"}

PILARES = {
    "JR": dict(peso=0.30, nome="Juros e política monetária"),
    "IN": dict(peso=0.20, nome="Inflação e expectativas"),
    "VJ": dict(peso=0.25, nome="Volatilidade de juros"),
    "AT": dict(peso=0.10, nome="Atividade"),
    "EX": dict(peso=0.15, nome="Externo e risco"),
}

FAIXAS = [  # intervalos semiabertos: [0,20], (20,40], (40,60], (60,80], (80,100]
    (20, "muito desfavorável"),
    (40, "desfavorável"),
    (60, "neutro"),
    (80, "favorável"),
    (100, "muito favorável"),
]

# ---------------------------------------------------------------- meta de inflação (CMN)
# Meta vigente por ano-calendário. Resoluções do CMN; meta contínua de 3,0% desde 2025.
META_CMN = {ano: 4.5 for ano in range(2005, 2019)}
META_CMN.update({2019: 4.25, 2020: 4.0, 2021: 3.75, 2022: 3.5, 2023: 3.25})
META_CONTINUA = 3.0  # 2024 em diante

# ---------------------------------------------------------------- dados mensais: quando ficam públicos
# Para não olhar para a frente, um dado mensal só vale a partir da data em que foi publicado
# (aproximada), e deixa de valer depois do prazo de validade (sem dado novo → buraco).
PUBLICACAO = {
    # série: (meses após o mês de referência, dia aproximado de publicação, validade em dias)
    "ipca_12m": (1, 15, 75),
    "ibc_br_dessaz": (2, 20, 100),
}
VALIDADE_FOCUS_DIAS = 10     # pesquisa Focus mais antiga aceita
VALIDADE_DIARIA_DIAS = 7     # séries diárias (curva, PTAX, Ibovespa)

# ---------------------------------------------------------------- vértices da curva
VERTICE_PRE_ANOS = 3.0
VERTICE_REAL_ANOS = 5.0
JANELA_VOL_DU = 63

# ---------------------------------------------------------------- encaixe (EC01)
HORIZONTE_DU = 252
FAIXAS_CONDICAO = (10, 15, 20)   # |T(início) − T(hoje)| <= faixa; abre se faltar janela
JANELAS_MINIMAS = 756            # 3 anos de inícios dentro da faixa
ENCAIXE_MINIMO = 50              # EC01 acima disso para "cenário favorece"
TERMOMETRO_MINIMO = 40           # termômetro acima disso (pelo menos neutro)

# Carteiras DE EXEMPLO (hipótese), até chegar a composição real da fase I7.
# Cada carteira é CDI + prefixado de ~3 anos + IPCA+ de ~5 anos, sem crédito privado
# (por isso o fator spread fica zerado). Os pesos crescem em proporção 1:2:3 para que a
# perda num choque de juros siga o orçamento X, 2X, 3X.
DURATION_PRE = 3.0 / 1.14     # duration modificada aproximada de um zero de 3 anos a ~14%
DURATION_REAL = 5.0 / 1.07    # idem, zero real de 5 anos a ~7%
CHOQUE_ORCAMENTO_PP = 2.0     # orçamento = perda num choque paralelo de +2 p.p. em pré e real
CARTEIRAS = {
    "X":  dict(pre=0.15, real=0.10),
    "2X": dict(pre=0.30, real=0.20),
    "3X": dict(pre=0.45, real=0.30),
}
