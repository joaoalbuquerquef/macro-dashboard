from ferramentas.verificar import problemas_de_arquivo


def test_barra_planilha_env_e_dado_fora_das_pastas_publicas():
    erros = problemas_de_arquivo(["carteira.xlsx", ".env", "data/privado/x.csv.gz"])
    assert len(erros) == 3


def test_aceita_codigo_e_dado_publico():
    assert problemas_de_arquivo(["data/base_macro/series.csv.gz", "data/indicadores/notas.csv.gz"]) == []
