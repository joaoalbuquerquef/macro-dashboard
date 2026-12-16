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
from .encaixe import calcular_encaixe, choque_historico, credito_bancario, exposicoes
from .insumos import BASE_PADRAO, ler_base
from .termometro import calcular_indicadores, calcular_termometro, faixa


def calcular(base: pd.DataFrame) -> pd.DataFrame:
    ind, aux = calcular_indicadores(base)
    term = calcular_termometro(ind)
    outras = []
    for leitura in C.LEITURAS:
        if leitura == C.LEITURA_PADRAO:
            continue
        t = calcular_termometro(ind, leitura)
        outras.append(t[["termometro", "faixa"] + [f"pilar_{p}" for p in C.PILARES]].add_suffix(f"_{leitura}"))
    enc = calcular_encaixe(aux, term["termometro"])
    return pd.concat([ind.add_prefix("valor_"), term, *outras, aux, enc], axis=1)


def coluna_termometro(leitura: str) -> str:
    return "termometro" if leitura == C.LEITURA_PADRAO else f"termometro_{leitura}"


def _postos(a: pd.Series, b: pd.Series) -> float:
    d = pd.concat([a, b], axis=1, sort=True).dropna()
    return d.iloc[:, 0].rank().corr(d.iloc[:, 1].rank()) if len(d) > 2 else np.nan


PERIODOS = {"todo o histórico": (None, None), "2014–2019": (None, "2019"), "2020 em diante": ("2020", None)}


def comparar_leituras(notas: pd.DataFrame, carteira: str = "X") -> pd.DataFrame:
    """Correlação de postos entre cada termômetro e o excesso realizado, por período e por ano."""
    y = notas[f"realizado_12m_{carteira}"]
    linhas = []
    for leitura in C.LEITURAS:
        t = notas[coluna_termometro(leitura)]
        lin = {"leitura": C.NOME_LEITURA[leitura], "hoje": t.dropna().iloc[-1]}
        for nome, (a, b) in PERIODOS.items():
            lin[nome] = _postos(t[a:b], y)
        anos = sorted(set(t.dropna().index.year) & set(y.dropna().index.year))
        por_ano = [_postos(t[str(a)], y) for a in anos]
        lin["anos com sinal a favor"] = f"{sum(r > 0 for r in por_ano if pd.notna(r))} de {sum(pd.notna(por_ano))}"
        linhas.append(lin)
    return pd.DataFrame(linhas)


def conferencia(notas: pd.DataFrame, leitura: str = C.LEITURA_PADRAO) -> pd.DataFrame:
    """Média do excesso realizado em 12 meses e % de janelas positivas, por faixa do termômetro."""
    col = coluna_termometro(leitura)
    linhas = []
    for k in C.CARTEIRAS:
        d = notas[[col, f"realizado_12m_{k}"]].dropna().rename(columns={col: "termometro"})
        d["faixa"] = pd.Categorical(d["termometro"].map(faixa), [n for _, n in C.FAIXAS], ordered=True)
        g = d.groupby("faixa", observed=False)[f"realizado_12m_{k}"]
        tab = pd.DataFrame({"dias": g.size(), "excesso_medio_pp": g.mean(),
                            "pct_positivo": g.apply(lambda s: 100 * (s > 0).mean() if len(s) else np.nan),
                            "pior_pp": g.min()})
        tab["anos_indep"] = tab["dias"] / C.HORIZONTE_DU
        tab.insert(0, "carteira", k)
        tab.insert(0, "leitura", leitura)
        linhas.append(tab.reset_index())
    out = pd.concat(linhas, ignore_index=True)
    out.attrs["correlacao"] = {k: _postos(notas[col], notas[f"realizado_12m_{k}"]) for k in C.CARTEIRAS}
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
    L += ["", f"## Encaixe das carteiras ({C.ESTADO_CARTEIRAS})", "",
          f"Orçamento: X = perda de {_fmt(C.X_PCT, 0)}% num choque paralelo de +{_fmt(100 * C.CHOQUE_ORCAMENTO_PP, 0)} pb em pré e real "
          "(proposta do Novos investimentos; a gerência decide).", "",
          "| Carteira | CDI | Pré ~3a | IPCA+ ~5a | Perda no choque | Consumo do orçamento |", "|---|---|---|---|---|---|"]
    for k, e in exp.iterrows():
        L.append(f"| {k} | {_fmt(100 * e['peso_cdi'], 0)}% | {_fmt(100 * e['peso_pre'], 0)}% | {_fmt(100 * e['peso_real'], 0)}% | "
                 f"−{_fmt(e['perda_choque'], 2)}% | {_fmt(e['consumo_x'], 1)}X |")
    hist = choque_historico(notas)
    if hist["perda"].notna().any():
        L += ["", f"**Teste extra, choque histórico** (proposta do Novos investimentos; precisa do João): pior janela de 12 meses "
              f"desde {pd.Timestamp(C.CHOQUE_HISTORICO_DESDE):%Y}, com a alta de pré e real que de fato veio. Leitura proposta: passa se a "
              f"perda for até {_fmt(C.CHOQUE_HISTORICO_LIMITE_VEZES, 0)} vezes o orçamento da própria carteira; acima, alerta.", "",
              "| Carteira | Janela iniciada em | Alta do pré 3a | Alta do real 5a | Perda | Em X | Vezes o próprio orçamento | Teste |",
              "|---|---|---|---|---|---|---|---|"]
        for k, h in hist.iterrows():
            L.append(f"| {k} | {h['inicio']:%d/%m/%Y} | {_fmt(100 * h['alta_pre'], 0)} pb | {_fmt(100 * h['alta_real'], 0)} pb | "
                     f"−{_fmt(h['perda'], 2)}% | {_fmt(h['consumo_x'], 1)}X | {_fmt(h['vezes_orcamento'], 1)} | "
                     f"{'passa' if h['passa'] else 'alerta'} |")
    ant = exposicoes(C.EXEMPLOS_ANTERIORES)
    L += ["", "Os exemplos usados até 15/12 passavam do orçamento: "
          + "; ".join(f"{k} consumia {_fmt(e['consumo_x'], 1)}X" for k, e in ant.iterrows()) + ".", "",
          "| Carteira | Retorno a mais esperado | EC01 condicionado | EC01 sem condição | Perda média | Pior caso | Orçamento | Janelas indep. | Faixa | Cenário favorece? |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for k in C.CARTEIRAS:
        fav = r[f"favorece_{k}"]
        L.append(f"| {k} | {_fmt(r[f'carrego_{k}'], 2)} p.p. | {_fmt(r[f'ec01_{k}'])} | {_fmt(r[f'ec01_sem_condicao_{k}'])} | "
                 f"{_fmt(r[f'perda_media_{k}'], 2)} p.p. | {_fmt(r[f'pior_caso_{k}'], 2)} p.p. | −{_fmt(exp.loc[k, 'orcamento'], 2)} p.p. | "
                 f"{_fmt(r[f'janelas_indep_{k}'])} | ±{_fmt(r[f'faixa_usada_{k}'], 0)} | "
                 f"{'—' if pd.isna(fav) else ('sim' if fav else 'não')} |")
    comp = comparar_leituras(notas)
    cb = credito_bancario()
    L += ["", f"**Crédito bancário AAA pós (CDB / LF sênior; hipótese):** retorno a mais esperado de "
          f"{_fmt(cb['excesso'], 2)} p.p. a.a. (spread de CDI + {_fmt(cb['spread'], 2)} menos perda esperada de "
          f"{_fmt(cb['perda_esperada'], 2)} p.p.: PD {_fmt(C.CREDITO_BANCARIO['pd_pct'], 2)}% × perda {_fmt(C.CREDITO_BANCARIO['lgd_pct'], 0)}%). "
          "Não consome o orçamento de juros. Não tem EC01 nem pior caso histórico: não há série oficial de spread "
          "bancário nem histórico de default para montar as janelas. Pode ocupar parte do CDI de qualquer carteira, "
          "dentro do limite de 50% em bancos privados.", "",
          "Continuar no CDI é a referência (excesso zero, sem perda por marcação).", "",
          "## Conferência: o termômetro antecipou o excesso sobre o CDI?", "",
          "Excesso realizado pela carteira X nos 12 meses seguintes a cada dia (carrego do dia menos o choque que "
          "de fato veio). Correlação de postos (Spearman) entre o termômetro do dia e esse excesso: positiva = o "
          "termômetro alto antecedeu ganho sobre o CDI. As janelas se sobrepõem; cada metade tem ~5 anos independentes.", "",
          "| Leitura | Hoje | " + " | ".join(PERIODOS) + " | Anos com sinal a favor |",
          "|---|---|" + "---|" * len(PERIODOS) + "---|"]
    for _, x in comp.iterrows():
        L.append(f"| {x['leitura']} | {_fmt(x['hoje'])} | " + " | ".join(_fmt(x[n], 2) for n in PERIODOS)
                 + f" | {x['anos com sinal a favor']} |")
    L += ["", "Excesso da carteira X por faixa do termômetro:", "",
          "| Leitura | Faixa | Anos indep. | Excesso médio | % positivo | Pior |", "|---|---|---|---|---|---|"]
    for _, x in conf[(conf["carteira"] == "X") & (conf["dias"] > 0)].iterrows():
        L.append(f"| {C.NOME_LEITURA[x['leitura']]} | {x['faixa']} | {_fmt(x['anos_indep'])} | "
                 f"{_fmt(x['excesso_medio_pp'], 2)} p.p. | {_fmt(x['pct_positivo'], 0)}% | {_fmt(x['pior_pp'], 2)} p.p. |")
    L += ["", "As carteiras provisórias são proporcionais (X, 2X, 3X), então 2X e 3X têm o mesmo sinal e o dobro e "
          "o triplo do excesso; as tabelas completas estão em conferencia.csv."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=BASE_PADRAO)
    ap.add_argument("--saida", default="data/indicadores")
    a = ap.parse_args(argv)
    notas = calcular(ler_base(a.base))
    conf = pd.concat([conferencia(notas, leitura) for leitura in C.LEITURAS], ignore_index=True)
    os.makedirs(a.saida, exist_ok=True)
    notas.drop(columns=["pre_troca"]).round(4).to_csv(os.path.join(a.saida, "notas.csv.gz"), index_label="data")
    conf.round(3).to_csv(os.path.join(a.saida, "conferencia.csv"), index=False)
    texto = resumo(notas, conf)
    with open(os.path.join(a.saida, "resumo.md"), "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto)


if __name__ == "__main__":
    main()
