"""
Leitores das fontes oficiais. Cada função devolve um DataFrame com as colunas
data (datetime), valor (float) e referencia (str, vazia quando não se aplica).

Nada aqui preenche buracos, interpola ou ajusta valores: o que a fonte publica é o que entra.
"""

import io
import time
from datetime import date
from urllib.parse import quote

import pandas as pd
import requests

from .catalogo import FOCUS_URL, IPEA_URL, SGS_URL, TD_URL

TIMEOUT = 120
SESSAO = requests.Session()
SESSAO.headers["User-Agent"] = "base-macro/1.0"


def _get(url, tentativas=4, **kw):
    """GET com novas tentativas para quedas de conexão e erros 5xx (espera 5, 10, 20 s)."""
    for i in range(tentativas):
        try:
            r = SESSAO.get(url, timeout=TIMEOUT, **kw)
            if r.status_code < 500:
                r.raise_for_status()
                return r
            erro = requests.HTTPError(f"{r.status_code} em {url}")
        except (requests.ConnectionError, requests.Timeout) as e:
            erro = e
        if i < tentativas - 1:
            time.sleep(5 * 2 ** i)
    raise erro


def _sgs_janela(codigo: str, ini: date, fim: date, profundidade: int = 0) -> list:
    """Uma consulta ao SGS. Algumas URLs voltam HTTP 304 sem corpo (cache do lado do BCB);
    nesse caso a janela é dividida ao meio e consultada de novo, sem perder datas."""
    r = SESSAO.get(SGS_URL.format(codigo=codigo), timeout=TIMEOUT, params={
        "formato": "json", "dataInicial": ini.strftime("%d/%m/%Y"), "dataFinal": fim.strftime("%d/%m/%Y"),
    })
    if r.status_code == 304 or (r.status_code == 200 and not r.text.strip()):
        if profundidade >= 4 or ini >= fim:
            raise RuntimeError(f"SGS {codigo}: sem resposta para {ini}..{fim}")
        meio = ini + (fim - ini) // 2
        return (_sgs_janela(codigo, ini, meio, profundidade + 1)
                + _sgs_janela(codigo, meio + pd.Timedelta(days=1).to_pytimedelta(), fim, profundidade + 1))
    if r.status_code == 404:  # o SGS responde 404 quando não há dado no intervalo
        return []
    r.raise_for_status()
    dados = r.json()
    return dados if isinstance(dados, list) else []


def sgs(codigo: str, inicio: date, fim: date) -> pd.DataFrame:
    """BCB/SGS. A API recusa (HTTP 406) janelas acima de 10 anos em séries diárias, então baixa ano a ano."""
    linhas = []
    for ano in range(inicio.year, fim.year + 1):
        ini, fim_bloco = max(inicio, date(ano, 1, 1)), min(fim, date(ano, 12, 31))
        for tentativa in range(3):
            try:
                linhas += _sgs_janela(codigo, ini, fim_bloco)
                break
            except (requests.ConnectionError, requests.Timeout):
                if tentativa == 2:
                    raise
                time.sleep(5 * 2 ** tentativa)
    if not linhas:
        return pd.DataFrame(columns=["data", "valor", "referencia"])
    df = pd.DataFrame(linhas)
    df["data"] = pd.to_datetime(df["data"], format="%d/%m/%Y")
    df["valor"] = pd.to_numeric(df["valor"].astype(str).str.replace(",", "."), errors="coerce")
    df["referencia"] = ""
    return df[["data", "valor", "referencia"]].drop_duplicates()


def _olinda(recurso: str, filtro: str, campos: str) -> pd.DataFrame:
    linhas, pulo, lote = [], 0, 10000
    while True:
        # O Olinda recusa espaço codificado como "+", então a URL é montada com %20.
        params = {"$filter": filtro, "$select": campos, "$format": "json",
                  "$orderby": "Data asc", "$top": lote, "$skip": pulo}
        seguro = "',"
        qs = "&".join(f"{k}={quote(str(v), safe=seguro)}" for k, v in params.items())
        r = _get(FOCUS_URL.format(recurso=recurso) + "?" + qs)
        valor = r.json()["value"]
        linhas.extend(valor)
        if len(valor) < lote:
            break
        pulo += lote
    return pd.DataFrame(linhas)


def focus_anual(codigo: str, inicio: date, fim: date) -> pd.DataFrame:
    recurso, indicador = codigo.split("|")
    filtro = (f"Indicador eq '{indicador}' and baseCalculo eq 0 "
              f"and Data ge '{inicio:%Y-%m-%d}' and Data le '{fim:%Y-%m-%d}'")
    df = _olinda(recurso, filtro, "Indicador,IndicadorDetalhe,Data,DataReferencia,Mediana,baseCalculo")
    if df.empty:
        return pd.DataFrame(columns=["data", "valor", "referencia"])
    # Indicadores com detalhe (ex.: balança comercial) não entram aqui; os quatro usados não têm.
    df = df[df["IndicadorDetalhe"].isna()]
    return pd.DataFrame({
        "data": pd.to_datetime(df["Data"]),
        "valor": pd.to_numeric(df["Mediana"]),
        "referencia": df["DataReferencia"].astype(str),
    })


def focus_12m(codigo: str, inicio: date, fim: date) -> pd.DataFrame:
    recurso, indicador, suavizada = codigo.split("|")
    filtro = (f"Indicador eq '{indicador}' and baseCalculo eq 0 and Suavizada eq '{suavizada}' "
              f"and Data ge '{inicio:%Y-%m-%d}' and Data le '{fim:%Y-%m-%d}'")
    df = _olinda(recurso, filtro, "Indicador,Data,Suavizada,Mediana,baseCalculo")
    if df.empty:
        return pd.DataFrame(columns=["data", "valor", "referencia"])
    return pd.DataFrame({"data": pd.to_datetime(df["Data"]), "valor": pd.to_numeric(df["Mediana"]), "referencia": ""})


_td_cache = {}


def _tesouro_direto_bruto() -> pd.DataFrame:
    if "df" not in _td_cache:
        r = _get(TD_URL)
        df = pd.read_csv(io.BytesIO(r.content), sep=";", decimal=",")
        df["Data Base"] = pd.to_datetime(df["Data Base"], format="%d/%m/%Y")
        df["Data Vencimento"] = pd.to_datetime(df["Data Vencimento"], format="%d/%m/%Y")
        _td_cache["df"] = df
    return _td_cache["df"]


def tesouro_direto(codigo: str, inicio: date, fim: date) -> pd.DataFrame:
    df = _tesouro_direto_bruto()
    df = df[(df["Tipo Titulo"] == codigo)
            & (df["Data Base"] >= pd.Timestamp(inicio)) & (df["Data Base"] <= pd.Timestamp(fim))]
    # Taxa de compra = taxa que o investidor obtém ao comprar. Dias sem oferta ficam sem linha (taxa vazia ou zero).
    df = df[df["Taxa Compra Manha"].notna() & (df["Taxa Compra Manha"] != 0)]
    return pd.DataFrame({
        "data": df["Data Base"],
        "valor": df["Taxa Compra Manha"].astype(float),
        "referencia": df["Data Vencimento"].dt.strftime("%Y-%m-%d"),
    })


def ipeadata(codigo: str, inicio: date, fim: date) -> pd.DataFrame:
    r = _get(IPEA_URL.format(codigo=codigo))
    df = pd.DataFrame(r.json()["value"])
    if df.empty:
        return pd.DataFrame(columns=["data", "valor", "referencia"])
    df["data"] = pd.to_datetime(df["VALDATA"].str[:10])
    df = df[(df["data"] >= pd.Timestamp(inicio)) & (df["data"] <= pd.Timestamp(fim)) & df["VALVALOR"].notna()]
    return pd.DataFrame({"data": df["data"], "valor": df["VALVALOR"].astype(float), "referencia": ""})


LEITORES = {
    "sgs": sgs,
    "focus_anual": focus_anual,
    "focus_12m": focus_12m,
    "tesouro_direto": tesouro_direto,
    "ipeadata": ipeadata,
}
