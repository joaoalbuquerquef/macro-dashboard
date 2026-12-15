# Termômetro macro e encaixe das carteiras (protótipo)

Calcula, para cada dia útil desde 2005, as notas 0–100 dos indicadores macro, dos 5 pilares,
o termômetro e o encaixe (EC01) de carteiras de exemplo contra "continuar no CDI". Lê só a
base macro (`data/base_macro/series.csv.gz`); não baixa nada.

```bash
python -m indicadores.calcular    # grava data/indicadores/{notas.csv.gz, conferencia.csv, resumo.md}
python -m indicadores.grafico     # grava data/indicadores/termometro.html (página de conferência)
```

## Módulos

| arquivo | o que faz |
|---|---|
| `config.py` | pesos, janelas, réguas, meta do CMN, carteiras de exemplo. Mudar um peso é só aqui. |
| `insumos.py` | vértices da curva (pré 3 anos, real 5 anos), Focus com horizonte constante de 12 meses, CDI esperado, dados mensais na data de publicação |
| `termometro.py` | indicadores brutos → nota por percentil (10 anos, empates pela metade) → pilares → termômetro |
| `encaixe.py` | EC01 condicionado ao termômetro (±10, abrindo para ±15/±20), sem condição, perda média, pior caso, janelas independentes |
| `calcular.py` | junta tudo, grava as saídas e a conferência (termômetro × excesso realizado em 12 meses) |
| `grafico.py` | página HTML de conferência (não é o painel final) |

## Duas leituras do termômetro

`config.LEITURAS` define quais indicadores mudam de sentido. A leitura **calma** (padrão, a da
metodologia) trata mercado calmo e economia forte como favoráveis; a de **preço do risco** trata
volatilidade de juros, câmbio estressado, bolsa em queda e crescimento fraco como oportunidade,
porque costumam vir com prêmio alto na curva. As duas saem em `notas.csv.gz`
(`termometro` e `termometro_preco_do_risco`) e o `resumo.md` compara as duas contra o excesso
realizado, no histórico inteiro, em 2014–2019, de 2020 em diante e ano a ano. O EC01 usa a
leitura padrão.

## Regras de dados

- Nenhum buraco é preenchido. Um dado vale do dia em que ficou público até o fim do prazo de
  validade (`config.PUBLICACAO`, `VALIDADE_*`); depois disso o dia fica vazio.
- IPCA e IBC-Br entram com a defasagem de publicação, para o histórico não olhar para a frente.
  O IBC-Br usado é a série revisada de hoje (viés conhecido).
- Dias em que o par de títulos do vértice pré muda ficam fora do VJ01.
- Sem nota com menos de 3 anos de história; termômetro só com ≥ 70% do peso com dado.

## Limitações conhecidas

- **Risco país (EX03)**: sem fonte oficial desde 30/07/2024; fica fora da soma de pesos.
- **Curva do Tesouro Direto**: só há título para o vértice pré de 3 anos desde 2011 e para o
  real de 5 anos desde 2010, então o termômetro começa em 2014.
- **CDI esperado**: usa as medianas Focus de fim de ano; o Focus por reunião do Copom ainda não
  está na base macro.
- **Carteiras X, 2X, 3X são provisórias** (CDI + pré 3 anos + IPCA+ 5 anos, 10/7, 20/14 e 30/21),
  calibradas pelo Novos investimentos para caber no orçamento proposto (X = 1% em +200 pb), mas
  não são as da fase I7, que ainda não existem. Como são proporcionais, têm o mesmo EC01.
- **Crédito bancário AAA pós** entra só como conta esperada (spread − PD × perda), com parâmetros
  hipotéticos: sem série oficial de spread bancário, não há janela histórica.
- O excesso realizado da conferência é aproximado (carrego − duration × choque; sem convexidade
  nem roll-down).
