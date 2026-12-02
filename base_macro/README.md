# Base macro (Indicadores CNC)

Séries macro brasileiras com fonte e data de coleta, para o índice e o dashboard do projeto
Indicadores CNC e para o relatório mensal do `cnc-relatorios`. Os outros projetos **leem os
arquivos**; não importam este código.

## Como rodar

```bash
pip install -r requirements.txt
python -m base_macro.coletar                     # 2005-01-01 até hoje (~2 min)
python -m base_macro.coletar --inicio 2015-01-01
python -m base_macro.coletar --series selic_meta ipca_12m --saida /tmp/teste
```

## Saída (`data/base_macro/`)

**`series.csv.gz`**, formato longo, uma linha por observação:

| coluna | conteúdo |
|---|---|
| `data` | data da observação (AAAA-MM-DD). Mensais usam o 1º dia do mês de referência. Focus: data da pesquisa. |
| `serie` | nome da série (ver catálogo) |
| `referencia` | Focus anual: ano projetado. Tesouro Direto: vencimento do título. Vazio nas demais. |
| `valor` | valor publicado pela fonte, sem ajuste |
| `unidade`, `fonte`, `codigo` | de onde veio o número |
| `data_coleta` | quando o coletor baixou |

```python
import pandas as pd
base = pd.read_csv("data/base_macro/series.csv.gz", parse_dates=["data"], dtype={"referencia": str})
selic = base.query("serie == 'selic_meta'").set_index("data")["valor"]
```

**`catalogo.csv`**: uma linha por série, com fonte, código, frequência, unidade, início, fim,
número de linhas, meses faltando (séries mensais) e observações.

## Séries

| série | fonte | código |
|---|---|---|
| Selic meta, CDI diário e anualizado | BCB/SGS | 432, 12, 4389 |
| IPCA mensal e 12 meses | BCB/SGS (IBGE) | 433, 13522 |
| PTAX venda e compra | BCB/SGS | 1, 10813 |
| IBC-Br dessazonalizado | BCB/SGS | 24364 |
| Focus: IPCA, Selic, PIB e câmbio por ano; IPCA 12 meses à frente | BCB/Focus (Olinda) | ExpectativasMercadoAnuais, ExpectativasMercadoInflacao12Meses |
| Curva pré (Tesouro Prefixado) e real (Tesouro IPCA+) | Tesouro Transparente | taxa de compra, manhã |
| Ibovespa | Ipeadata (B3) | GM366_IBVSP366 |
| EMBI+ Risco-Brasil (**inativa desde 30/07/2024**) | Ipeadata (JP Morgan) | JPM366_EMBI366 |

## Regras

- Só fontes oficiais e citadas. Nenhum valor é estimado, interpolado ou preenchido (sem ffill):
  dia sem dado na fonte é dia sem linha.
- Sem IA no cálculo.
- A Selic meta (SGS 432) vem da fonte com datas futuras até a próxima reunião do Copom; o
  coletor corta tudo depois da data de coleta.
- O SGS às vezes responde HTTP 304 sem corpo para uma URL; o coletor divide a janela e consulta
  de novo, e falha alto se não conseguir.

## Pendências conhecidas

- **Risco país**: o EMBI+ no Ipeadata parou em 30/07/2024. Falta escolher outra fonte oficial.
- **ETTJ da ANBIMA**: a página pública só oferece os últimos dias, sem histórico. A curva usa os
  títulos do Tesouro Direto, que têm histórico desde 2005 mas só nos vencimentos ofertados.
