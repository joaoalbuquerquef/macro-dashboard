"""
Parâmetros do termômetro macro e do encaixe das carteiras.

Tudo o que é escolha de método (pesos, janelas, réguas, carteiras provisórias) fica aqui,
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

# Orçamento de risco (Novos investimentos, resposta de 15/12/2026; PROPOSTA, a gerência decide):
# X = perda de 1% do valor realocado num choque fixo de +200 pb, paralelo, em pré e real juntos.
X_PCT = 1.0
CHOQUE_ORCAMENTO_PP = 2.0
# Duration modificada dos títulos de referência (mesma resposta, curva ANBIMA de 11/12/2026):
# LTN jan/2030 (pré ~3 anos) e NTN-B mai/2031 (real ~4,4 anos, com cupom).
DURATION_PRE = 2.65
DURATION_REAL = 3.62

# Carteiras PROVISÓRIAS: não são as da I7, que ainda não existem. Mesma estrutura dos exemplos
# anteriores (CDI + pré ~3 anos + IPCA+ ~5 anos, proporção 3:2, sem crédito), com pesos
# recalibrados pelo Novos investimentos para a perda no choque caber em X, 2X e 3X.
ESTADO_CARTEIRAS = "provisório, calibrado pelo orçamento, não é a I7"
CARTEIRAS = {
    "X":  dict(pre=0.10, real=0.07, multiplo=1),
    "2X": dict(pre=0.20, real=0.14, multiplo=2),
    "3X": dict(pre=0.30, real=0.21, multiplo=3),
}
# Choque histórico (Novos investimentos, novidade de 15/12/2026; PROPOSTA, precisa do João):
# teste complementar ao +200 pb, sem trocar a régua. Pior janela de 12 meses desde 2014, com pré e
# real na mesma janela. Limite RELATIVO (esclarecido pelo Novos investimentos em 16/12/2026): a
# carteira passa se a perda for no máximo 2 vezes o próprio orçamento (X: 2%, 2X: 4%, 3X: 6%).
CHOQUE_HISTORICO_DESDE = "2014-01-01"
CHOQUE_HISTORICO_LIMITE_VEZES = 2.0

# Exemplos usados até 15/12/2026, mantidos só para mostrar quanto passavam do orçamento.
EXEMPLOS_ANTERIORES = {
    "X (exemplo 15/10)":  dict(pre=0.15, real=0.10, multiplo=1),
    "2X (exemplo 30/20)": dict(pre=0.30, real=0.20, multiplo=2),
    "3X (exemplo 45/30)": dict(pre=0.45, real=0.30, multiplo=3),
}

# Crédito bancário AAA pós-fixado (CDB / LF sênior): sem marcação por juros; risco por evento.
# Tudo HIPÓTESE do Novos investimentos (sem cotação nem fonte externa). Não há série oficial de
# spread bancário, então não há janela histórica: só a conta esperada.
CREDITO_BANCARIO = dict(
    spread_pp=0.50,   # LF sênior AAA a CDI + 0,40 a 0,60% a.a. (ponto médio)
    pd_pct=0.10,      # probabilidade anual de default, AAA
    lgd_pct=60.0,     # perda dado o default
)
