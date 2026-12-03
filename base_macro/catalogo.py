"""
Catálogo das séries da base macro.

Cada entrada descreve uma série: de onde vem, com que código, em que unidade.
O coletor (coletar.py) usa este catálogo para baixar as séries e grava uma cópia
dele em data/base_macro/catalogo.csv, junto com a data de início e fim de cada série.

Regras do projeto Indicadores CNC:
  - só fontes oficiais e citadas; nenhum valor é estimado, interpolado ou preenchido;
  - sem IA no cálculo.
"""

SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
FOCUS_URL = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/{recurso}"
TD_URL = (
    "https://www.tesourotransparente.gov.br/ckan/dataset/"
    "df56aa42-484a-4a59-8184-7676580c81e3/resource/"
    "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv"
)
IPEA_URL = "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='{codigo}')"

# tipo: sgs | focus_anual | focus_12m | tesouro_direto | ipeadata
SERIES = [
    # ---- Juros e inflação (BCB / SGS) ----
    dict(serie="selic_meta", nome="Taxa Selic meta definida pelo Copom", tipo="sgs", codigo="432",
         frequencia="diária", unidade="% a.a.", fonte="BCB/SGS",
         obs="A série do SGS traz a meta vigente até a próxima reunião; o coletor corta em datas posteriores à coleta."),
    dict(serie="cdi_dia", nome="Taxa DI (CDI) diária", tipo="sgs", codigo="12",
         frequencia="diária (dias úteis)", unidade="% a.d.", fonte="BCB/SGS",
         obs="Fonte oficial do CDI no projeto (mesma do cnc-relatorios)."),
    dict(serie="cdi_anual", nome="Taxa DI (CDI) anualizada base 252", tipo="sgs", codigo="4389",
         frequencia="diária (dias úteis)", unidade="% a.a.", fonte="BCB/SGS", obs=""),
    dict(serie="ipca_mensal", nome="IPCA variação mensal", tipo="sgs", codigo="433",
         frequencia="mensal", unidade="% a.m.", fonte="BCB/SGS (IBGE)", obs="Data = 1º dia do mês de referência."),
    dict(serie="ipca_12m", nome="IPCA acumulado em 12 meses", tipo="sgs", codigo="13522",
         frequencia="mensal", unidade="%", fonte="BCB/SGS (IBGE)", obs="Data = 1º dia do mês de referência."),
    # ---- Câmbio ----
    dict(serie="ptax_venda", nome="Dólar PTAX venda (R$/US$)", tipo="sgs", codigo="1",
         frequencia="diária (dias úteis)", unidade="R$/US$", fonte="BCB/SGS", obs=""),
    dict(serie="ptax_compra", nome="Dólar PTAX compra (R$/US$)", tipo="sgs", codigo="10813",
         frequencia="diária (dias úteis)", unidade="R$/US$", fonte="BCB/SGS", obs=""),
    # ---- Atividade ----
    dict(serie="ibc_br_dessaz", nome="IBC-Br com ajuste sazonal", tipo="sgs", codigo="24364",
         frequencia="mensal", unidade="índice (2002=100)", fonte="BCB/SGS",
         obs="Prévia mensal de atividade do BCB. Data = 1º dia do mês de referência."),
    # ---- Expectativas Focus (BCB / Olinda) ----
    dict(serie="focus_ipca_ano", nome="Focus: mediana do IPCA para o ano de referência", tipo="focus_anual",
         codigo="ExpectativasMercadoAnuais|IPCA", frequencia="diária (dias úteis)", unidade="%",
         fonte="BCB/Focus (Olinda)", obs="Coluna referencia = ano projetado. Base de cálculo 0 (todos os respondentes, 30 dias)."),
    dict(serie="focus_selic_ano", nome="Focus: mediana da Selic no fim do ano de referência", tipo="focus_anual",
         codigo="ExpectativasMercadoAnuais|Selic", frequencia="diária (dias úteis)", unidade="% a.a.",
         fonte="BCB/Focus (Olinda)", obs="Coluna referencia = ano projetado. Base de cálculo 0."),
    dict(serie="focus_pib_ano", nome="Focus: mediana do PIB total para o ano de referência", tipo="focus_anual",
         codigo="ExpectativasMercadoAnuais|PIB Total", frequencia="diária (dias úteis)", unidade="% a.a.",
         fonte="BCB/Focus (Olinda)", obs="Coluna referencia = ano projetado. Base de cálculo 0."),
    dict(serie="focus_cambio_ano", nome="Focus: mediana do câmbio no fim do ano de referência", tipo="focus_anual",
         codigo="ExpectativasMercadoAnuais|Câmbio", frequencia="diária (dias úteis)", unidade="R$/US$",
         fonte="BCB/Focus (Olinda)", obs="Coluna referencia = ano projetado. Base de cálculo 0."),
    dict(serie="focus_ipca_12m", nome="Focus: mediana do IPCA nos próximos 12 meses (suavizada)", tipo="focus_12m",
         codigo="ExpectativasMercadoInflacao12Meses|IPCA|S", frequencia="diária (dias úteis)", unidade="%",
         fonte="BCB/Focus (Olinda)", obs="Horizonte constante de 12 meses; útil para juro real ex-ante."),
    # ---- Curvas pré e real (Tesouro Direto) ----
    dict(serie="td_prefixado", nome="Tesouro Prefixado (LTN): taxa de compra, manhã", tipo="tesouro_direto",
         codigo="Tesouro Prefixado", frequencia="diária (dias úteis)", unidade="% a.a.",
         fonte="Tesouro Nacional / Tesouro Transparente",
         obs="Curva pré pelos títulos sem cupom. Coluna referencia = data de vencimento. Só os vencimentos ofertados em cada dia."),
    dict(serie="td_ipca", nome="Tesouro IPCA+ (NTN-B Principal): taxa de compra, manhã", tipo="tesouro_direto",
         codigo="Tesouro IPCA+", frequencia="diária (dias úteis)", unidade="% a.a. acima do IPCA",
         fonte="Tesouro Nacional / Tesouro Transparente",
         obs="Curva real pelos títulos sem cupom. Coluna referencia = data de vencimento. Só os vencimentos ofertados em cada dia."),
    # ---- Bolsa e risco país (Ipeadata) ----
    dict(serie="ibovespa", nome="Ibovespa, fechamento", tipo="ipeadata", codigo="GM366_IBVSP366",
         frequencia="diária (dias úteis)", unidade="pontos", fonte="Ipeadata (B3)",
         obs="O Ipeadata publica sem casas decimais."),
    dict(serie="embi_brasil", nome="EMBI+ Risco-Brasil (JP Morgan)", tipo="ipeadata", codigo="JPM366_EMBI366",
         frequencia="diária (dias úteis)", unidade="pontos-base", fonte="Ipeadata (JP Morgan)",
         obs="Série INATIVA no Ipeadata: último dado em 30/07/2024. Mantida só como histórico; risco país atual precisa de outra fonte oficial."),
]
