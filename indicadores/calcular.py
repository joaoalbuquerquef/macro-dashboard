"""
Calcula o histórico do termômetro e do encaixe e grava em data/indicadores/.

    python -m indicadores.calcular
    python -m indicadores.calcular --base data/base_macro/series.csv.gz --saida data/indicadores

Saídas:
  notas.csv.gz      uma linha por dia útil: indicadores brutos, notas, pilares, termômetro,
                    cobertura e encaixe de cada carteira (formato largo)
  conferencia.csv   termômetro no início × excesso realizado nos 12 meses seguintes, por faixa
  resumo.md         leitura da última data, pendências e conferência
"""

from __future__ import annotations

import argparse
import os

import numpy as np
import pandas as pd

from . import config as C
from .encaixe import calcular_encaixe, exposicoes
from .insumos import BASE_PADRAO, ler_base
from .termometro import calcular_indicadores, calcular_termometro, faixa


def calcular(base: pd.DataFrame) -> pd.DataFrame:
    ind, aux = calcular_indicadores(base)
    term = calcular_termometro(ind)
    enc = calcular_encaixe(aux, term["termometro"])
    return pd.concat([ind.add_prefix("valor_"), term, aux, enc], axis=1)


def conferencia(notas: pd.DataFrame) -> pd.DataFrame:
    """Média do excesso realizado em 12 meses e % de janelas positivas, por faixa do termômetro."""
    linhas = []
    for k in C.CARTEIRAS:
        d = notas[["termometro", f"realizado_12m_{k}"]].dropna()
        d["faixa"] = pd.Categorical(d["termometro"].map(faixa), [n for _, n in C.FAIXAS], ordered=True)
        g = d.groupby("faixa", observed=False)[f"realizado_12m_{k}"]
        tab = pd.DataFrame({"dias": g.size(), "excesso_medio_pp": g.mean(),
                            "pct_positivo": g.apply(lambda s: 100 * (s > 0).mean() if len(s) else np.nan),
                            "pior_pp": g.min()})
        tab["anos_indep"] = tab["dias"] / C.HORIZONTE_DU
        tab.insert(0, "carteira", k)
        linhas.append(tab.reset_index())
    out = pd.concat(linhas, ignore_index=True)
    corr = {k: notas["termometro"].rank().corr(notas[f"realizado_12m_{k}"].where(notas["termometro"].notna()).rank()) for k in C.CARTEIRAS}
    out.attrs["correlacao"] = corr
    return out


def _fmt(x, casas=1):
    return "—" if pd.isna(x) else f"{x:.{casas}f}".replace(".", ",")


def resumo(notas: pd.DataFrame, conf: pd.DataFrame) -> str:
    ult = notas["termometro"].last_valid_index()
    r = notas.loc[ult]
    ini = notas["termometro"].first_valid_index()
    L = [f"# Termômetro macro: resumo em {ult:%d/%m/%Y}", "",
         f"Histórico do termômetro de {ini:%d/%m/%Y} a {ult:%d/%m/%Y} "
         f"({notas['termometro'].notna().sum()} dias úteis). Cobertura no último dia: {_fmt(100 * r['cobertura'], 0)}% do peso.", "",
         f"**Termômetro: {_fmt(r['termometro'])} ({r['faixa']})**", "",
         "| Pilar | Peso | Nota |", "|---|---|---|"]
    for p, d in C.PILARES.items():
        L.append(f"| {d['nome']} | {int(d['peso'] * 100)}% | {_fmt(r[f'pilar_{p}'])} |")
    L += ["", "| Indicador | Valor | Nota |", "|---|---|---|"]
    for k, d in C.INDICADORES.items():
        L.append(f"| {k} {d['nome']} | {_fmt(r[f'valor_{k}'], 2)} {d['unidade']} | {_fmt(r[f'nota_{k}'])} |")
    for k, txt in C.PENDENTES.items():
        L.append(f"| {k} | pendente | {txt} |")
    exp = exposicoes()
    L += ["", "## Encaixe das carteiras de exemplo (hipótese)", "",
          "| Carteira | Retorno a mais esperado | EC01 condicionado | EC01 sem condição | Perda média | Pior caso | Orçamento | Janelas indep. | Faixa | Cenário favorece? |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for k in C.CARTEIRAS:
        fav = r[f"favorece_{k}"]
        L.append(f"| {k} | {_fmt(r[f'carrego_{k}'], 2)} p.p. | {_fmt(r[f'ec01_{k}'])} | {_fmt(r[f'ec01_sem_condicao_{k}'])} | "
                 f"{_fmt(r[f'perda_media_{k}'], 2)} p.p. | {_fmt(r[f'pior_caso_{k}'], 2)} p.p. | −{_fmt(exp.loc[k, 'orcamento'], 2)} p.p. | "
                 f"{_fmt(r[f'janelas_indep_{k}'])} | ±{_fmt(r[f'faixa_usada_{k}'], 0)} | "
                 f"{'—' if pd.isna(fav) else ('sim' if fav else 'não')} |")
    L += ["", "Continuar no CDI é a referência (excesso zero, sem perda por marcação).", "",
          "## Conferência: o termômetro antecipou o excesso sobre o CDI?", "",
          "Excesso realizado nos 12 meses seguintes a cada dia (carrego do dia menos o choque que de fato veio), "
          "agrupado pela faixa do termômetro no dia. Janelas se sobrepõem: o número que importa é `anos indep.`.", "",
          "| Carteira | Faixa | Anos indep. | Excesso médio | % positivo | Pior |", "|---|---|---|---|---|---|"]
    for _, x in conf.iterrows():
        L.append(f"| {x['carteira']} | {x['faixa']} | {_fmt(x['anos_indep'])} | {_fmt(x['excesso_medio_pp'], 2)} p.p. | "
                 f"{_fmt(x['pct_positivo'], 0)}% | {_fmt(x['pior_pp'], 2)} p.p. |")
    L += ["", "Correlação de postos (Spearman) entre termômetro e excesso realizado: "
          + "; ".join(f"{k} {_fmt(v, 2)}" for k, v in conf.attrs["correlacao"].items()) + "."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=BASE_PADRAO)
    ap.add_argument("--saida", default="data/indicadores")
    a = ap.parse_args(argv)
    notas = calcular(ler_base(a.base))
    conf = conferencia(notas)
    os.makedirs(a.saida, exist_ok=True)
    notas.drop(columns=["pre_troca"]).round(4).to_csv(os.path.join(a.saida, "notas.csv.gz"), index_label="data")
    conf.round(3).to_csv(os.path.join(a.saida, "conferencia.csv"), index=False)
    texto = resumo(notas, conf)
    with open(os.path.join(a.saida, "resumo.md"), "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto)


if __name__ == "__main__":
    main()
