"""
Página HTML de conferência do histórico das notas (não é o painel da diretoria).

    python -m indicadores.grafico                      # lê data/indicadores/, grava termometro.html
    python -m indicadores.grafico --saida /tmp/x.html --cdn
"""

from __future__ import annotations

import argparse
import html
import os

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import config as C

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]  # paleta categórica validada, em ordem
TEXTO, TEXTO2, GRADE = "#191919", "#666666", "#e6e6e6"
FAIXA_COR = {"muito desfavorável": "#f6d5d5", "desfavorável": "#fbe9e0", "neutro": "#f2f2f2",
             "favorável": "#dff1e6", "muito favorável": "#c9e9d3"}


def figura(notas: pd.DataFrame, conf: pd.DataFrame) -> go.Figure:
    n = notas.loc[notas["termometro"].first_valid_index():]
    fig = make_subplots(rows=4, cols=1, vertical_spacing=0.07, row_heights=[0.28, 0.28, 0.22, 0.22],
                        subplot_titles=("Termômetro (0–100; maior = mais favorável a sair do CDI)",
                                        "Notas dos pilares (leitura da metodologia)",
                                        "EC01 da carteira X: % das janelas em que o carrego cobriu a marcação",
                                        "Conferência: excesso realizado da carteira X nos 12 meses seguintes, por faixa (azul = calma, laranja = preço do risco)"))
    lo = 0
    for teto, nome in C.FAIXAS:
        for r in (1, 2):
            fig.add_hrect(y0=lo, y1=teto, fillcolor=FAIXA_COR[nome], line_width=0, layer="below", row=r, col=1)
        lo = teto
    for i, leitura in enumerate(C.LEITURAS):
        suf = "" if leitura == C.LEITURA_PADRAO else f"_{leitura}"
        nome = f"Termômetro: {C.NOME_LEITURA[leitura]}"
        fig.add_trace(go.Scatter(x=n.index, y=n[f"termometro{suf}"], name=nome,
                                 line=dict(color=SERIES[i], width=2, dash="solid" if i == 0 else "dot"),
                                 customdata=n[[f"faixa{suf}"]],
                                 hovertemplate=f"{C.NOME_LEITURA[leitura]}: %{{y:.1f}} (%{{customdata[0]}})<extra></extra>"),
                      row=1, col=1)
    for i, (p, d) in enumerate(C.PILARES.items()):
        fig.add_trace(go.Scatter(x=n.index, y=n[f"pilar_{p}"], name=f"{d['nome']} ({int(d['peso'] * 100)}%)",
                                 line=dict(color=SERIES[i], width=1.5),
                                 hovertemplate=f"{d['nome']}: %{{y:.1f}}<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(x=n.index, y=n["ec01_X"], name="EC01 condicionado ao termômetro",
                             line=dict(color=SERIES[0], width=2), hovertemplate="condicionado: %{y:.0f}<extra></extra>"),
                  row=3, col=1)
    fig.add_trace(go.Scatter(x=n.index, y=n["ec01_sem_condicao_X"], name="EC01 sem condição",
                             line=dict(color=SERIES[1], width=2, dash="dot"),
                             hovertemplate="sem condição: %{y:.0f}<extra></extra>"), row=3, col=1)
    fig.add_hline(y=C.ENCAIXE_MINIMO, line=dict(color=TEXTO2, width=1, dash="dash"), row=3, col=1)
    for i, leitura in enumerate(C.LEITURAS):
        c = conf[(conf["leitura"] == leitura) & (conf["carteira"] == "X")]
        fig.add_trace(go.Bar(x=c["faixa"], y=c["excesso_medio_pp"], name=C.NOME_LEITURA[leitura], marker_color=SERIES[i],
                             customdata=c[["anos_indep", "pct_positivo"]], showlegend=False,
                             hovertemplate=f"{C.NOME_LEITURA[leitura]}, " + "%{x}: %{y:.2f} p.p.<br>%{customdata[0]:.1f} "
                                           "anos independentes; %{customdata[1]:.0f}% positivas<extra></extra>"),
                      row=4, col=1)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08)
    fig.update_xaxes(categoryorder="array", categoryarray=[n for _, n in C.FAIXAS], row=4, col=1)
    fig.update_yaxes(range=[0, 100], row=1, col=1)
    fig.update_yaxes(range=[0, 100], row=2, col=1)
    fig.update_yaxes(range=[0, 100], row=3, col=1)
    fig.update_yaxes(title_text="p.p. sobre o CDI", zeroline=True, zerolinecolor=TEXTO2, row=4, col=1)
    fig.update_xaxes(gridcolor=GRADE, linecolor=GRADE)
    fig.update_yaxes(gridcolor=GRADE, linecolor=GRADE)
    fig.update_layout(height=1300, template="plotly_white", font=dict(color=TEXTO, family="system-ui, sans-serif"),
                      hovermode="x unified", legend=dict(orientation="h", y=1.03, x=0),
                      margin=dict(l=60, r=20, t=80, b=40))
    return fig


def pagina(notas: pd.DataFrame, conf: pd.DataFrame, resumo_md: str, cdn: bool = False) -> str:
    corpo = figura(notas, conf).to_html(full_html=False, include_plotlyjs="cdn" if cdn else True)
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Termômetro macro: histórico das notas</title>
<style>body{{font-family:system-ui,sans-serif;color:{TEXTO};max-width:1100px;margin:24px auto;padding:0 16px}}
pre{{white-space:pre-wrap;font-size:13px;background:#f7f7f7;padding:12px;border-radius:6px}}</style></head><body>
<h1>Termômetro macro: histórico das notas (protótipo)</h1>
<p>Carteiras X, 2X e 3X são <b>provisórias</b> (calibradas pelo orçamento de X = 1% em +200 pb; não são as da I7). Risco país (EX03) sem fonte oficial.</p>
{corpo}
<h2>Resumo e tabelas</h2><pre>{html.escape(resumo_md)}</pre></body></html>"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dados", default="data/indicadores")
    ap.add_argument("--saida", default=None)
    ap.add_argument("--cdn", action="store_true", help="carrega o Plotly da internet (arquivo menor)")
    a = ap.parse_args(argv)
    notas = pd.read_csv(os.path.join(a.dados, "notas.csv.gz"), parse_dates=["data"], index_col="data")
    conf = pd.read_csv(os.path.join(a.dados, "conferencia.csv"))
    with open(os.path.join(a.dados, "resumo.md"), encoding="utf-8") as f:
        resumo_md = f.read()
    saida = a.saida or os.path.join(a.dados, "termometro.html")
    with open(saida, "w", encoding="utf-8") as f:
        f.write(pagina(notas, conf, resumo_md, a.cdn))
    print(saida)


if __name__ == "__main__":
    main()
