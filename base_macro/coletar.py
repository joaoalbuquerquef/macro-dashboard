"""
Coleta a base macro do projeto Indicadores CNC.

Gera, em data/base_macro/:
  series.csv.gz formato longo (CSV comprimido; pandas lê direto com pd.read_csv): data, serie, referencia, valor, unidade, fonte, codigo, data_coleta
  catalogo.csv  uma linha por série: código, fonte, frequência, unidade, início, fim, nº de linhas,
                meses faltando (séries mensais), observações

É a ponte com outros projetos (dashboard e relatório mensal do cnc-relatorios): eles leem
os arquivos, não importam este código.

Uso:
    python -m base_macro.coletar                  # desde 2005-01-01 até hoje
    python -m base_macro.coletar --inicio 2015-01-01
    python -m base_macro.coletar --series selic_meta ipca_12m
"""

import argparse
import os
import sys
from datetime import date, datetime

import pandas as pd

from .catalogo import SERIES
from .fontes import LEITORES

PASTA_SAIDA = os.path.join("data", "base_macro")
COLUNAS = ["data", "serie", "referencia", "valor", "unidade", "fonte", "codigo", "data_coleta"]


def _meses_faltando(df, frequencia):
    """Para séries mensais, quantos meses entre o início e o fim não vieram da fonte (não são preenchidos)."""
    if frequencia != "mensal" or df.empty:
        return ""
    meses = pd.date_range(df["data"].min(), df["data"].max(), freq="MS")
    return len(set(meses) - set(pd.to_datetime(df["data"])))


def coletar(inicio: date, fim: date, nomes=None):
    data_coleta = datetime.now().strftime("%Y-%m-%d %H:%M")
    blocos, catalogo, falhas = [], [], []
    for s in SERIES:
        if nomes and s["serie"] not in nomes:
            continue
        print(f"  {s['serie']:<18} {s['fonte']} {s['codigo']} ...", end=" ", flush=True)
        try:
            df = LEITORES[s["tipo"]](s["codigo"], inicio, fim)
        except Exception as e:  # uma fonte fora do ar não derruba as outras
            print(f"FALHOU ({e})")
            falhas.append(s["serie"])
            continue
        # Nada com data depois da coleta (ex.: Selic meta projetada até a próxima reunião do Copom).
        df = df[df["data"] <= pd.Timestamp(fim)].dropna(subset=["valor"])
        df = df.assign(serie=s["serie"], unidade=s["unidade"], fonte=s["fonte"],
                       codigo=s["codigo"], data_coleta=data_coleta)
        df = df.sort_values(["data", "referencia"]).drop_duplicates(["data", "referencia"], keep="last")
        print(f"{len(df)} linhas")
        blocos.append(df[COLUNAS])
        catalogo.append({
            "serie": s["serie"], "nome": s["nome"], "fonte": s["fonte"], "codigo": s["codigo"],
            "frequencia": s["frequencia"], "unidade": s["unidade"],
            "inicio": df["data"].min().strftime("%Y-%m-%d") if len(df) else "",
            "fim": df["data"].max().strftime("%Y-%m-%d") if len(df) else "",
            "linhas": len(df), "meses_faltando": _meses_faltando(df, s["frequencia"]),
            "data_coleta": data_coleta, "obs": s["obs"],
        })
    base = pd.concat(blocos, ignore_index=True) if blocos else pd.DataFrame(columns=COLUNAS)
    base["data"] = pd.to_datetime(base["data"]).dt.strftime("%Y-%m-%d")
    return base, pd.DataFrame(catalogo), falhas


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--inicio", default="2005-01-01", help="data inicial AAAA-MM-DD (padrão 2005-01-01)")
    p.add_argument("--fim", default=date.today().isoformat(), help="data final AAAA-MM-DD (padrão hoje)")
    p.add_argument("--series", nargs="*", help="coletar só estas séries (nomes do catálogo)")
    p.add_argument("--saida", default=PASTA_SAIDA)
    a = p.parse_args(argv)

    inicio, fim = date.fromisoformat(a.inicio), date.fromisoformat(a.fim)
    print(f"Coletando base macro de {inicio} a {fim}")
    base, catalogo, falhas = coletar(inicio, fim, a.series)

    os.makedirs(a.saida, exist_ok=True)
    base.to_csv(os.path.join(a.saida, "series.csv.gz"), index=False,
                compression={"method": "gzip", "mtime": 0})
    catalogo.to_csv(os.path.join(a.saida, "catalogo.csv"), index=False)
    print(f"\n{len(base)} linhas em {a.saida}/series.csv.gz; {len(catalogo)} séries em catalogo.csv")
    if falhas:
        print(f"Séries que falharam: {', '.join(falhas)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
