"""
Termômetro macro: indicadores → nota 0–100 por percentil histórico → pilares → termômetro.

Nota do indicador (metodologia, seção 4): com v o valor do dia e H os valores dos 10 anos
anteriores, N = 100 · (#{h < v} + ½ #{h = v}) / |H|; invertida (100 − N) quando maior é pior.
Pilar = média ponderada dos indicadores com dado; termômetro = média ponderada dos pilares
com dado, só quando a cobertura (peso com dado) passa do mínimo.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import insumos as I


# ---------------------------------------------------------------- indicadores brutos
def calcular_indicadores(base: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valores brutos de cada indicador no calendário de dias úteis, e os insumos auxiliares."""
    cal = I.calendario(base)
    pre = I.vertice(base, "td_prefixado", C.VERTICE_PRE_ANOS, cal)
    real = I.vertice(base, "td_ipca", C.VERTICE_REAL_ANOS, cal)
    cdi3 = I.cdi_esperado(base, cal, 3.0)
    cdi1 = I.cdi_esperado(base, cal, 1.0)

    ipca12 = I.mensal_publicado(I.serie(base, "ipca_12m"), "ipca_12m", cal)
    # IN01 usa a meta do ano do mês de referência: monta já a diferença na série mensal.
    ipca_ref = I.serie(base, "ipca_12m")
    in01_mensal = ipca_ref - np.array([I.meta_cmn(d.year) for d in ipca_ref.index])
    in01 = I.mensal_publicado(in01_mensal, "ipca_12m", cal)

    focus_ipca12 = I.no_calendario(I.serie(base, "focus_ipca_12m"), cal, C.VALIDADE_FOCUS_DIAS)
    in02 = focus_ipca12 - np.array([I.meta_media_12m(d) for d in cal])

    # VJ01: desvio-padrão das variações diárias (bp), sem os dias de troca do par de títulos.
    dpre = pre["taxa"].diff() * 100
    dpre[pre["troca"]] = np.nan
    vj01 = dpre.rolling(C.JANELA_VOL_DU, min_periods=40).std()

    ibc = I.serie(base, "ibc_br_dessaz")
    ibc_12m = (ibc / ibc.shift(12, freq="MS") - 1).dropna() * 100
    at01 = I.mensal_publicado(ibc_12m, "ibc_br_dessaz", cal)
    at02 = I.focus_horizonte_12m(base, "focus_pib_ano", cal)

    ptax = I.serie(base, "ptax_venda").reindex(cal)
    ex01 = np.log(ptax).diff().rolling(C.JANELA_VOL_DU, min_periods=40).std() * np.sqrt(252) * 100
    ibov = I.serie(base, "ibovespa").reindex(cal)
    ex02 = (1 - ibov / ibov.rolling(252, min_periods=200).max()) * 100

    ind = pd.DataFrame({
        "JR01": real["taxa"], "JR03": pre["taxa"] - cdi3,
        "IN01": in01, "IN02": in02, "VJ01": vj01,
        "AT01": at01, "AT02": at02, "EX01": ex01, "EX02": ex02,
    }, index=cal)
    aux = pd.DataFrame({
        "pre_3a": pre["taxa"], "pre_troca": pre["troca"], "real_5a": real["taxa"],
        "cdi_esp_3a": cdi3, "cdi_esp_12m": cdi1, "ipca_12m": ipca12, "focus_ipca_12m": focus_ipca12,
    }, index=cal)
    return ind, aux


# ---------------------------------------------------------------- régua
def nota_percentil(valores: pd.Series, sentido: int = +1, anos: int = C.JANELA_ANOS,
                   minimo: int = C.HISTORICO_MINIMO_DU) -> pd.Series:
    """Nota 0–100 de cada dia contra os valores dos `anos` anteriores (sem o próprio dia)."""
    datas = valores.index
    v = valores.to_numpy(dtype=float)
    inicio = np.searchsorted(datas.values, (datas - pd.DateOffset(years=anos)).values, side="right")
    out = np.full(len(v), np.nan)
    for i in range(len(v)):
        if np.isnan(v[i]):
            continue
        h = v[inicio[i]:i]
        h = h[~np.isnan(h)]
        if len(h) < minimo:
            continue
        h.sort()
        menores = np.searchsorted(h, v[i], side="left")
        iguais = np.searchsorted(h, v[i], side="right") - menores
        out[i] = 100 * (menores + 0.5 * iguais) / len(h)
    nota = pd.Series(out, index=datas)
    return nota if sentido > 0 else 100 - nota


def media_ponderada(notas: pd.DataFrame, pesos: dict[str, float]) -> tuple[pd.Series, pd.Series]:
    """Média ponderada só com as colunas com dado; devolve também a cobertura (peso com dado)."""
    w = pd.Series(pesos, dtype=float)
    presentes = notas[w.index].notna()
    peso_dia = presentes.mul(w, axis=1).sum(axis=1)
    soma = notas[w.index].fillna(0).mul(w, axis=1).sum(axis=1)
    media = (soma / peso_dia).where(peso_dia > 0)
    return media, peso_dia / w.sum()


def faixa(nota: float) -> str:
    if pd.isna(nota):
        return "sem nota"
    for teto, nome in C.FAIXAS:
        if nota <= teto:
            return nome
    return C.FAIXAS[-1][1]


def sentidos(leitura: str = C.LEITURA_PADRAO) -> dict[str, int]:
    base = {k: d["sentido"] for k, d in C.INDICADORES.items()}
    return {**base, **C.LEITURAS[leitura]}


def calcular_termometro(ind: pd.DataFrame, leitura: str = C.LEITURA_PADRAO) -> pd.DataFrame:
    """Notas dos indicadores, dos pilares, termômetro e cobertura, por dia útil."""
    sent = sentidos(leitura)
    notas = pd.DataFrame({k: nota_percentil(ind[k], sent[k]) for k in C.INDICADORES})
    out = notas.add_prefix("nota_")
    cobertura_total = pd.Series(0.0, index=ind.index)
    pilares = {}
    for p, dp in C.PILARES.items():
        pesos = {k: d["peso"] for k, d in C.INDICADORES.items() if d["pilar"] == p}
        pilares[p], cob = media_ponderada(notas, pesos)
        cobertura_total += dp["peso"] * cob
        out[f"pilar_{p}"] = pilares[p]
    pil = pd.DataFrame(pilares)
    term, _ = media_ponderada(pil, {p: d["peso"] for p, d in C.PILARES.items()})
    out["cobertura"] = cobertura_total
    out["termometro"] = term.where(cobertura_total >= C.COBERTURA_MINIMA)
    out["faixa"] = out["termometro"].map(faixa)
    return out
