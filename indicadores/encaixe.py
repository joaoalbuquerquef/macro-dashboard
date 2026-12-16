"""
Encaixe do cenário com as carteiras (EC01), metodologia seção 6, versão de 03/12/2026.

Para cada carteira k e data t, olha as janelas históricas de 12 meses (início s nos 10 anos
anteriores, já terminadas em t) e pergunta: com o carrego a mais de hoje, quanto a carteira
teria ganhado sobre o CDI se os juros pré e real se mexessem como naquela janela?

    E_k,j = (t_k − CDI esperado 12m)  −  D̄_pre,k · Δy_pre,j  −  D̄_real,k · Δy_real,j  −  D̄_spr,k · Δs_j

As carteiras provisórias não têm crédito privado, então o termo de spread é zero (e não há
série oficial de spread). Só contam as janelas cujo termômetro no início estava perto do de
hoje (±10, abrindo para ±15 e ±20 se faltar janela); a versão sem condição sai ao lado.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def exposicoes(carteiras: dict | None = None) -> pd.DataFrame:
    """Duration média por fator, perda no choque do orçamento e consumo do orçamento (em X)."""
    linhas = {}
    for k, w in (carteiras or C.CARTEIRAS).items():
        perda_choque = (w["pre"] * C.DURATION_PRE + w["real"] * C.DURATION_REAL) * C.CHOQUE_ORCAMENTO_PP
        linhas[k] = dict(peso_pre=w["pre"], peso_real=w["real"], peso_cdi=1 - w["pre"] - w["real"],
                         d_pre=w["pre"] * (C.DURATION_PRE - 0.5), d_real=w["real"] * (C.DURATION_REAL - 0.5),
                         perda_choque=perda_choque, orcamento=w["multiplo"] * C.X_PCT,
                         consumo_x=perda_choque / C.X_PCT)
    return pd.DataFrame(linhas).T


def choque_historico(aux: pd.DataFrame, carteiras: dict | None = None) -> pd.DataFrame:
    """Teste extra: perda de cada carteira na pior janela histórica de 12 meses, em múltiplos de X.

    Usa a mesma conta do choque do orçamento (peso × duration × alta de juros), mas com a alta
    de pré e de real que de fato veio em cada janela de 12 meses iniciada desde
    C.CHOQUE_HISTORICO_DESDE. A pior janela é a que dá a maior perda para a carteira (como todas
    têm a mesma proporção pré/real, é a mesma janela para todas). Sem carrego: é um teste de
    estresse da marcação, comparável ao +200 pb.
    """
    dy = choques(aux).loc[C.CHOQUE_HISTORICO_DESDE:].dropna()
    linhas = {}
    for k, w in (carteiras or C.CARTEIRAS).items():
        perda = w["pre"] * C.DURATION_PRE * dy["pre"] + w["real"] * C.DURATION_REAL * dy["real"]
        if perda.empty:
            linhas[k] = dict(inicio=pd.NaT, alta_pre=np.nan, alta_real=np.nan, perda=np.nan,
                             consumo_x=np.nan, vezes_orcamento=np.nan, passa=np.nan)
            continue
        t = perda.idxmax()
        consumo = perda[t] / C.X_PCT
        vezes = consumo / w["multiplo"]  # limite relativo: vezes o orçamento da própria carteira
        linhas[k] = dict(inicio=t, alta_pre=dy.at[t, "pre"], alta_real=dy.at[t, "real"], perda=perda[t],
                         consumo_x=consumo, vezes_orcamento=vezes,
                         passa=float(vezes <= C.CHOQUE_HISTORICO_LIMITE_VEZES))
    return pd.DataFrame(linhas).T


def credito_bancario() -> dict:
    """Retorno a mais esperado do crédito bancário AAA pós: spread menos perda esperada (p.p. a.a.)."""
    c = C.CREDITO_BANCARIO
    perda_esperada = c["pd_pct"] / 100 * c["lgd_pct"]
    return dict(spread=c["spread_pp"], perda_esperada=perda_esperada, excesso=c["spread_pp"] - perda_esperada)


def carrego(aux: pd.DataFrame, k: str) -> pd.Series:
    """t_k − CDI esperado 12m, em p.p.: o retorno a mais que se compra hoje."""
    w = C.CARTEIRAS[k]
    nominal_real = ((1 + aux["real_5a"] / 100) * (1 + aux["focus_ipca_12m"] / 100) - 1) * 100
    return (w["pre"] * (aux["pre_3a"] - aux["cdi_esp_12m"])
            + w["real"] * (nominal_real - aux["cdi_esp_12m"]))


def choques(aux: pd.DataFrame) -> pd.DataFrame:
    """Variação de cada fator na janela que começa em cada dia útil (p.p.)."""
    h = C.HORIZONTE_DU
    return pd.DataFrame({
        "pre": aux["pre_3a"].shift(-h) - aux["pre_3a"],
        "real": aux["real_5a"].shift(-h) - aux["real_5a"],
    })


def calcular_encaixe(aux: pd.DataFrame, termometro: pd.Series) -> pd.DataFrame:
    exp = exposicoes()
    dy = choques(aux)
    datas = aux.index
    T = termometro.to_numpy(dtype=float)
    inicio = np.searchsorted(datas.values, (datas - pd.DateOffset(years=C.JANELA_ANOS)).values, side="right")
    colunas = {}
    for k, e in exp.iterrows():
        c = carrego(aux, k).to_numpy(dtype=float)
        perda = (e["d_pre"] * dy["pre"] + e["d_real"] * dy["real"]).to_numpy(dtype=float)
        res = {n: np.full(len(datas), np.nan) for n in
               ("ec01", "ec01_sem_condicao", "perda_media", "pior_caso", "janelas_indep", "faixa_usada")}
        for i in range(len(datas)):
            fim = i - C.HORIZONTE_DU  # última janela que já terminou em t
            if fim <= inicio[i] or np.isnan(c[i]) or np.isnan(T[i]):
                continue
            p = perda[inicio[i]:fim + 1]
            t0 = T[inicio[i]:fim + 1]
            ok = ~np.isnan(p)
            if ok.sum() < C.JANELAS_MINIMAS:
                continue
            e_j = c[i] - p
            res["ec01_sem_condicao"][i] = 100 * np.mean(e_j[ok] > 0)
            for faixa in C.FAIXAS_CONDICAO:
                sel = ok & ~np.isnan(t0) & (np.abs(t0 - T[i]) <= faixa)
                if sel.sum() >= C.JANELAS_MINIMAS:
                    break
            if sel.sum() < C.JANELAS_MINIMAS:
                continue
            ej = e_j[sel]
            res["ec01"][i] = 100 * np.mean(ej > 0)
            res["perda_media"][i] = ej[ej < 0].mean() if (ej < 0).any() else 0.0
            res["pior_caso"][i] = ej.min()
            res["janelas_indep"][i] = sel.sum() / C.HORIZONTE_DU
            res["faixa_usada"][i] = faixa
        colunas[f"carrego_{k}"] = c
        for n, v in res.items():
            colunas[f"{n}_{k}"] = v
        favorece = ((res["ec01"] > C.ENCAIXE_MINIMO)
                    & (res["pior_caso"] >= -e["orcamento"])
                    & (T > C.TERMOMETRO_MINIMO))
        colunas[f"favorece_{k}"] = np.where(np.isnan(res["ec01"]), np.nan, favorece.astype(float))
        # Conferência (não entra na nota): excesso que a carteira de fato teria entregue nos
        # 12 meses seguintes, com o carrego do dia e o choque realizado depois.
        colunas[f"realizado_12m_{k}"] = c - perda
    return pd.DataFrame(colunas, index=datas)
