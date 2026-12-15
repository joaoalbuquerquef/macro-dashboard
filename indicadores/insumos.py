"""
Insumos do termômetro: lê a base macro e monta, no calendário de dias úteis, as séries
derivadas que os indicadores usam (vértices da curva, Focus com horizonte constante,
CDI esperado, dados mensais na data em que foram publicados).

Regra de dados: nenhum buraco é preenchido. Um dado só é usado entre a data em que ficou
público e o fim do seu prazo de validade; fora disso o dia fica sem valor.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

BASE_PADRAO = "data/base_macro/series.csv.gz"


# ---------------------------------------------------------------- leitura
def ler_base(caminho: str = BASE_PADRAO) -> pd.DataFrame:
    return pd.read_csv(caminho, parse_dates=["data"], dtype={"referencia": str})


def serie(base: pd.DataFrame, nome: str) -> pd.Series:
    s = base.loc[base["serie"] == nome].set_index("data")["valor"].sort_index()
    return s[~s.index.duplicated(keep="last")]


def calendario(base: pd.DataFrame) -> pd.DatetimeIndex:
    """Dias úteis = dias com CDI publicado (BCB/SGS 12)."""
    return pd.DatetimeIndex(serie(base, "cdi_dia").index, name="data")


def no_calendario(s: pd.Series, cal: pd.DatetimeIndex, validade_dias: int,
                  disponivel_em: pd.Series | None = None) -> pd.Series:
    """Último valor publicado até cada dia útil, desde que dentro do prazo de validade.

    `disponivel_em` (mesmo índice de `s`) é a data em que cada valor ficou público; sem ele,
    vale a própria data do valor. Isso não é ffill: passado o prazo, o dia fica vazio.
    """
    s = s.dropna()
    pub = pd.Series(s.index if disponivel_em is None else disponivel_em.values, index=s.index)
    tab = pd.DataFrame({"pub": pd.to_datetime(pub.values), "valor": s.values}).sort_values("pub")
    tab = tab.drop_duplicates("pub", keep="last")
    alvo = pd.DataFrame({"data": cal})
    m = pd.merge_asof(alvo, tab, left_on="data", right_on="pub", direction="backward",
                      tolerance=pd.Timedelta(days=validade_dias))
    return pd.Series(m["valor"].values, index=cal)


def mensal_publicado(s: pd.Series, nome: str, cal: pd.DatetimeIndex) -> pd.Series:
    meses, dia, validade = C.PUBLICACAO[nome]
    pub = pd.Series(s.index + pd.DateOffset(months=meses) + pd.Timedelta(days=dia - 1), index=s.index)
    return no_calendario(s, cal, validade, pub)


# ---------------------------------------------------------------- curva
def vertice(base: pd.DataFrame, nome: str, anos: float, cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Taxa no vértice de `anos`, interpolada entre os dois títulos ofertados mais próximos.

    Não extrapola. Devolve também `troca` = True no dia em que o par de títulos usado mudou
    em relação ao dia útil anterior (a taxa pode saltar sem o mercado ter mexido).
    """
    t = base.loc[base["serie"] == nome, ["data", "referencia", "valor"]].dropna()
    t = t.assign(venc=pd.to_datetime(t["referencia"]))
    t["prazo"] = (t["venc"] - t["data"]).dt.days / 365.25
    taxa, par = {}, {}
    for d, g in t.groupby("data"):
        g = g.sort_values("prazo")
        abaixo, acima = g[g["prazo"] <= anos], g[g["prazo"] >= anos]
        if abaixo.empty or acima.empty:
            continue
        a, b = abaixo.iloc[-1], acima.iloc[0]
        if b["prazo"] == a["prazo"]:
            taxa[d] = a["valor"]
        else:
            w = (anos - a["prazo"]) / (b["prazo"] - a["prazo"])
            taxa[d] = a["valor"] + w * (b["valor"] - a["valor"])
        par[d] = (a["venc"], b["venc"])
    out = pd.DataFrame({"taxa": pd.Series(taxa), "par": pd.Series(par)}).reindex(cal)
    anterior = out["par"].shift(1)
    out["troca"] = [isinstance(p, tuple) and isinstance(q, tuple) and p != q
                    for p, q in zip(out["par"], anterior)]
    return out[["taxa", "troca"]]


# ---------------------------------------------------------------- Focus
def focus_anual(base: pd.DataFrame, nome: str) -> pd.DataFrame:
    """Tabela pesquisa × ano projetado (mediana)."""
    t = base.loc[base["serie"] == nome, ["data", "referencia", "valor"]].dropna()
    t["referencia"] = t["referencia"].astype(float).astype(int)
    return t.pivot_table(index="data", columns="referencia", values="valor", aggfunc="last").sort_index()


def fracao_restante_do_ano(d: pd.Timestamp) -> float:
    fim = pd.Timestamp(year=d.year, month=12, day=31)
    ini = pd.Timestamp(year=d.year, month=1, day=1)
    return (fim - d).days / ((fim - ini).days + 1)


def focus_horizonte_12m(base: pd.DataFrame, nome: str, cal: pd.DatetimeIndex) -> pd.Series:
    """E12m(t) = m/12 · E_ano(t) + (12−m)/12 · E_ano+1(t), m = meses restantes no ano."""
    tab = focus_anual(base, nome)
    vals = {}
    for d, linha in tab.iterrows():
        f = fracao_restante_do_ano(d)
        e0, e1 = linha.get(d.year, np.nan), linha.get(d.year + 1, np.nan)
        vals[d] = f * e0 + (1 - f) * e1
    return no_calendario(pd.Series(vals), cal, C.VALIDADE_FOCUS_DIAS)


def meta_cmn(ano: int) -> float:
    return C.META_CMN.get(ano, C.META_CONTINUA)


def meta_media_12m(d: pd.Timestamp) -> float:
    """Meta média dos 12 meses seguintes a d, cada ano pesando pelos meses que caem nele."""
    meses = pd.date_range(d + pd.offsets.MonthBegin(1), periods=12, freq="MS")
    return float(np.mean([meta_cmn(m.year) for m in meses]))


def cdi_esperado(base: pd.DataFrame, cal: pd.DatetimeIndex, horizonte_anos: float) -> pd.Series:
    """CDI esperado médio nos próximos `horizonte_anos`.

    Trajetória da Selic: Selic meta de hoje, depois as medianas Focus de fim de cada ano,
    ligadas por reta; depois do último ano projetado, a trajetória fica no último valor.
    Soma o spread médio CDI − Selic meta dos últimos 63 dias úteis.
    (O Focus por reunião do Copom, previsto na metodologia, ainda não está na base macro.)
    """
    selic = no_calendario(serie(base, "selic_meta"), cal, C.VALIDADE_DIARIA_DIAS)
    cdi = serie(base, "cdi_anual").reindex(cal)
    spread = (cdi - selic).rolling(C.JANELA_VOL_DU, min_periods=40).mean()
    tab = focus_anual(base, "focus_selic_ano")
    pesq = pd.merge_asof(pd.DataFrame({"data": cal}), pd.DataFrame({"pesq": tab.index}),
                         left_on="data", right_on="pesq", direction="backward",
                         tolerance=pd.Timedelta(days=C.VALIDADE_FOCUS_DIAS))["pesq"]
    dias = int(round(horizonte_anos * 365.25))
    out = np.full(len(cal), np.nan)
    for i, (d, p) in enumerate(zip(cal, pesq)):
        s0 = selic.iloc[i]
        if pd.isna(p) or pd.isna(s0) or pd.isna(spread.iloc[i]):
            continue
        linha = tab.loc[p].dropna()
        anos = [a for a in linha.index if a >= d.year]
        if not anos:
            continue
        x = [0.0] + [(pd.Timestamp(year=a, month=12, day=31) - d).days for a in anos]
        y = [s0] + [linha[a] for a in anos]
        grade = np.arange(dias) + 0.5
        out[i] = np.interp(grade, x, y).mean() + spread.iloc[i]
    return pd.Series(out, index=cal)
