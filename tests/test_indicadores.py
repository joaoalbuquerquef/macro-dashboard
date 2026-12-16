"""Termômetro macro e encaixe: régua, insumos e regras de dados."""

import numpy as np
import pandas as pd
import pytest

from indicadores import config as C
from indicadores import insumos as I
from indicadores.encaixe import calcular_encaixe, exposicoes
from indicadores.termometro import faixa, media_ponderada, nota_percentil


def _dias(n, inicio="2010-01-01"):
    return pd.bdate_range(inicio, periods=n)


def test_percentil_conta_empates_pela_metade_e_inverte():
    s = pd.Series([1.0, 2.0, 2.0, 3.0, 2.0], index=_dias(5))
    n = nota_percentil(s, +1, minimo=4)
    # H = [1, 2, 2, 3], v = 2: (1 menor + ½·2 iguais) / 4 = 50
    assert n.iloc[-1] == pytest.approx(50.0)
    assert nota_percentil(s, -1, minimo=4).iloc[-1] == pytest.approx(50.0)
    s.iloc[-1] = 3.5
    assert nota_percentil(s, +1, minimo=4).iloc[-1] == 100
    assert nota_percentil(s, -1, minimo=4).iloc[-1] == 0


def test_percentil_sem_historico_minimo_fica_vazio_e_nao_usa_o_proprio_dia():
    s = pd.Series(np.arange(10.0), index=_dias(10))
    n = nota_percentil(s, +1, minimo=5)
    assert n.iloc[:5].isna().all()
    assert n.iloc[5:].eq(100).all()  # série crescente: cada dia é maior que todo o passado


def test_percentil_usa_so_a_janela_de_anos():
    idx = pd.DatetimeIndex(["2000-01-03", "2009-06-01", "2009-07-01", "2011-01-03"])
    s = pd.Series([100.0, 1.0, 2.0, 1.5], index=idx)
    # Em 2011 a janela de 10 anos já não tem o valor de 2000.
    assert nota_percentil(s, +1, minimo=2).iloc[-1] == pytest.approx(50.0)


def test_media_ponderada_redistribui_peso_e_mostra_cobertura():
    notas = pd.DataFrame({"a": [80.0, np.nan, np.nan], "b": [40.0, 40.0, np.nan]})
    media, cob = media_ponderada(notas, {"a": 0.75, "b": 0.25})
    assert media.iloc[0] == pytest.approx(70.0)
    assert media.iloc[1] == pytest.approx(40.0) and cob.iloc[1] == pytest.approx(0.25)
    assert np.isnan(media.iloc[2]) and cob.iloc[2] == 0  # sem dado nunca vira zero


def test_faixas_semiabertas():
    assert faixa(20) == "muito desfavorável"
    assert faixa(20.01) == "desfavorável"
    assert faixa(60) == "neutro" and faixa(60.5) == "favorável"
    assert faixa(np.nan) == "sem nota"


def test_meta_vigente_e_media_dos_12_meses():
    assert I.meta_cmn(2016) == 4.5 and I.meta_cmn(2021) == 3.75 and I.meta_cmn(2030) == 3.0
    # Em 15/06/2018: jul–dez/2018 (6 meses a 4,5) e jan–jun/2019 (6 meses a 4,25).
    assert I.meta_media_12m(pd.Timestamp("2018-06-15")) == pytest.approx(4.375)


def test_dado_mensal_so_vale_depois_de_publicado_e_dentro_da_validade():
    cal = pd.bdate_range("2020-01-01", "2020-06-30")
    s = pd.Series([5.0], index=pd.DatetimeIndex(["2020-01-01"]))  # referência jan/2020
    out = I.mensal_publicado(s, "ipca_12m", cal)
    assert out[:"2020-02-14"].isna().all()           # publicado só em meados de fevereiro
    assert out["2020-02-17":"2020-04-29"].eq(5.0).all()
    assert out["2020-05-01":].isna().all()            # passou a validade: buraco, não ffill


def _base_curva(linhas):
    return pd.DataFrame([dict(data=pd.Timestamp(d), serie="td_prefixado", referencia=v, valor=x)
                         for d, v, x in linhas])


def test_vertice_interpola_sem_extrapolar_e_marca_troca_de_titulos():
    base = _base_curva([
        ("2020-01-02", "2022-01-01", 10.0), ("2020-01-02", "2024-01-01", 12.0),
        ("2020-01-03", "2022-01-01", 10.0),                                   # só um lado: sem vértice
        ("2020-01-06", "2022-01-01", 10.0), ("2020-01-06", "2025-01-01", 13.0),  # par mudou
    ])
    cal = pd.DatetimeIndex(pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06"]))
    v = I.vertice(base, "td_prefixado", 3.0, cal)
    assert 10.9 < v["taxa"].iloc[0] < 11.1
    assert np.isnan(v["taxa"].iloc[1])
    assert not v["troca"].iloc[0]
    assert not v["troca"].iloc[2]  # dia anterior sem vértice: não há troca a marcar
    cal2 = pd.DatetimeIndex(pd.to_datetime(["2020-01-02", "2020-01-06"]))
    assert I.vertice(base, "td_prefixado", 3.0, cal2)["troca"].iloc[1]


def test_focus_horizonte_constante():
    d = pd.Timestamp("2020-07-01")
    f = I.fracao_restante_do_ano(d)
    assert 0.49 < f < 0.51
    base = pd.DataFrame([dict(data=d, serie="focus_pib_ano", referencia="2020", valor=1.0),
                         dict(data=d, serie="focus_pib_ano", referencia="2021", valor=3.0)])
    out = I.focus_horizonte_12m(base, "focus_pib_ano", pd.DatetimeIndex([d]))
    assert out.iloc[0] == pytest.approx(f * 1.0 + (1 - f) * 3.0)


def test_encaixe_condiciona_ao_termometro():
    n = 252 * 10
    cal = _dias(n, "2005-01-03")
    rng = np.random.default_rng(0)
    pre = 10 + np.cumsum(rng.normal(0, 0.05, n))
    aux = pd.DataFrame({"pre_3a": pre, "real_5a": 5.0, "focus_ipca_12m": 4.0, "cdi_esp_12m": 10.0}, index=cal)
    # Termômetro alterna entre regimes de 20 e 80; hoje está em 80.
    T = pd.Series(np.where((np.arange(n) // 252) % 2 == 0, 20.0, 80.0), index=cal)
    enc = calcular_encaixe(aux, T)
    ult = enc.iloc[-1]
    for k in C.CARTEIRAS:
        assert 0 <= ult[f"ec01_{k}"] <= 100
        assert ult[f"faixa_usada_{k}"] in C.FAIXAS_CONDICAO
        assert ult[f"pior_caso_{k}"] <= ult[f"perda_media_{k}"] <= 0
    assert enc["ec01_X"].notna().sum() < enc["ec01_sem_condicao_X"].notna().sum()
    # Os orçamentos seguem X, 2X, 3X.
    o = exposicoes()["orcamento"]
    assert o["2X"] == pytest.approx(2 * o["X"]) and o["3X"] == pytest.approx(3 * o["X"])


def test_leitura_preco_do_risco_so_inverte_os_sentidos_listados():
    from indicadores.termometro import sentidos
    calma, preco = sentidos("calma"), sentidos("preco_do_risco")
    for k in C.INDICADORES:
        if k in C.LEITURAS["preco_do_risco"]:
            assert preco[k] == -calma[k]
        else:
            assert preco[k] == calma[k]


def test_leituras_dao_notas_espelhadas_nos_indicadores_invertidos():
    from indicadores.termometro import calcular_termometro
    cal = _dias(1200)
    rng = np.random.default_rng(1)
    ind = pd.DataFrame({k: rng.normal(size=len(cal)) for k in C.INDICADORES}, index=cal)
    a, b = calcular_termometro(ind, "calma"), calcular_termometro(ind, "preco_do_risco")
    pd.testing.assert_series_equal(a["nota_VJ01"], 100 - b["nota_VJ01"], check_names=False)
    pd.testing.assert_series_equal(a["nota_JR01"], b["nota_JR01"])


def test_carteiras_provisorias_cabem_no_orcamento_e_exemplos_antigos_nao():
    exp = exposicoes()
    for k, e in exp.iterrows():
        assert e["orcamento"] == C.CARTEIRAS[k]["multiplo"] * C.X_PCT
        assert e["consumo_x"] == pytest.approx(C.CARTEIRAS[k]["multiplo"], rel=0.06)
        assert e["peso_cdi"] + e["peso_pre"] + e["peso_real"] == pytest.approx(1)
    ant = exposicoes(C.EXEMPLOS_ANTERIORES)
    assert (ant["consumo_x"] > ant["orcamento"] / C.X_PCT).all()


def test_credito_bancario_desconta_perda_esperada():
    from indicadores.encaixe import credito_bancario
    cb = credito_bancario()
    assert cb["perda_esperada"] == pytest.approx(C.CREDITO_BANCARIO["pd_pct"] / 100 * C.CREDITO_BANCARIO["lgd_pct"])
    assert cb["excesso"] == pytest.approx(cb["spread"] - cb["perda_esperada"])


def test_choque_historico_pega_a_pior_janela_e_mede_em_x():
    from indicadores.encaixe import choque_historico
    h = C.HORIZONTE_DU
    datas = pd.bdate_range("2014-01-01", periods=3 * h)
    pre = np.r_[np.full(h, 10.0), np.linspace(10.0, 13.0, h), np.full(h, 13.0)]
    real = np.full(3 * h, 5.0)
    aux = pd.DataFrame({"pre_3a": pre, "real_5a": real}, index=datas)
    r = choque_historico(aux)
    # pior janela: a que pega a alta inteira de 3 p.p. no pré
    assert abs(r.loc["X", "alta_pre"] - 3.0) < 1e-9
    esperado = 0.10 * C.DURATION_PRE * 3.0
    assert abs(r.loc["X", "perda"] - esperado) < 1e-9
    assert abs(r.loc["2X", "consumo_x"] - 2 * esperado / C.X_PCT) < 1e-9
    # limite relativo: a carteira 2X tem o dobro da perda e o dobro do orçamento
    assert abs(r.loc["2X", "vezes_orcamento"] - r.loc["X", "vezes_orcamento"]) < 1e-9
    assert r.loc["X", "passa"] == float(esperado / C.X_PCT <= C.CHOQUE_HISTORICO_LIMITE_VEZES)
