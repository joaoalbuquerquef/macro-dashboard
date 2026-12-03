# Macro Dashboard

🇺🇸 [English](README.md) · 🇧🇷 **Português**

**Um dashboard macroeconômico ao vivo com indicadores dos EUA e do Brasil — e comentário gerado por IA no estilo de um estrategista macro de sell-side.**

![Python](https://img.shields.io/badge/Python-3.11+-informational?style=flat-square)
![Flask](https://img.shields.io/badge/Flask-3.x-lightgrey?style=flat-square)
![Plotly](https://img.shields.io/badge/Plotly-5.x-3F4F75?style=flat-square)

---

## O que faz

- **Busca dados macro ao vivo** em três APIs públicas — Federal Reserve (FRED), Bureau of Labor Statistics (BLS) e Banco Central do Brasil (BCB) — e junta tudo em uma única base consolidada, sob demanda.
- **Mostra cinco gráficos interativos**: Fed Funds vs. desemprego, inflação ao consumidor dos EUA (CPI, 12 meses), nível e variação mensal do Nonfarm Payrolls, emprego privado por setor (bens vs. serviços, área empilhada) e Selic vs. IPCA.
- **Exibe sete indicadores em tempo real** — Fed Funds, desemprego, CPI, payrolls total e privado (EUA), Selic e IPCA — cada um com a variação mensal em cores, indicando se a leitura melhorou ou piorou em relação ao período anterior.
- **Gera comentário estruturado por IA** via API da Anthropic (Claude): uma nota a clientes em três seções, cobrindo o cenário macro americano, o ciclo de política monetária brasileiro e as implicações de posicionamento entre classes de ativos.

---

## Por que isso importa para gestores de portfólio

Os indicadores acompanhados aqui são exatamente os dados que orientam as decisões de alocação em renda fixa e ações nas gestoras brasileiras que atuam nos mercados doméstico e internacional:

**Fed Funds e CPI (EUA)** definem o juro real no maior mercado de títulos do mundo. Quando o juro real americano está muito positivo, ele atrai capital para fora dos emergentes e pressiona o real — algo diretamente relevante para qualquer fundo com exposição internacional.

**Payrolls e desemprego (EUA)** são o segundo mandato do Fed. Um mercado de trabalho que não desacelera obriga o FOMC a manter os juros altos por mais tempo, reduzindo o apetite a risco global e apertando as condições financeiras dos emergentes.

**Selic e IPCA (Brasil)** definem a taxa livre de risco doméstica e o juro real que a renda fixa brasileira oferece em relação aos EUA. O diferencial entre Selic e Fed Funds — e a direção em que ele se move — é um dado central para o posicionamento em duration em títulos locais e para operações de carry com o real.

Para um gestor de uma casa brasileira, ler os sete números ao mesmo tempo — e entender como eles interagem — é o ponto de partida de qualquer discussão de alocação.

---

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.11, Flask |
| Pipeline de dados | Pandas, Requests |
| Visualização | Plotly (graph_objects, make_subplots) |
| Comentário por IA | Anthropic Python SDK (Claude, modelo definido em `ANTHROPIC_MODEL`) |
| Frontend | JavaScript puro, HTML/CSS (sem framework) |
| Servidor | Gunicorn (produção), servidor de desenvolvimento do Flask (local) |
| Ambiente | python-dotenv |

---

## Fontes de dados

| Fonte | O que fornece | API |
|---|---|---|
| [FRED](https://fred.stlouisfed.org) — Federal Reserve Bank of St. Louis | Fed Funds (`FEDFUNDS`), taxa de desemprego (`UNRATE`), CPI (`CPIAUCSL`) | [FRED API](https://fred.stlouisfed.org/docs/api/fred/) |
| [BLS](https://www.bls.gov) — Bureau of Labor Statistics | Payrolls total e do setor privado, emprego na produção de bens e em serviços privados | [BLS Public Data API](https://www.bls.gov/developers/) |
| [BCB](https://www.bcb.gov.br) — Banco Central do Brasil | Meta da Selic (série 432), IPCA acumulado em 12 meses (série 13522) | [API SGS do BCB](https://www.bcb.gov.br/content/config/docs/APISeries_en.pdf) |

As três APIs são gratuitas e não exigem chave de autenticação para as séries usadas aqui (uma chave registrada no BLS aumenta o limite de requisições, mas é opcional).

---

## Como funciona o comentário por IA

Ao clicar em **Generate Commentary**, o dashboard:

1. Lê a linha mais recente da base consolidada e monta um bloco de dados enxuto — Fed Funds, desemprego, CPI em 12 meses, variação mensal do payrolls, Selic e IPCA em 12 meses.
2. Envia esse bloco ao Claude pela API da Anthropic, com um prompt de sistema cuidadosamente construído que pede três seções distintas:
   - **Estados Unidos** — 4 a 5 frases sobre o nível do juro real, a trajetória da inflação e o que ela implica para o calendário de cortes, o ritmo do mercado de trabalho e os riscos de curto prazo.
   - **Brasil** — 4 a 5 frases sobre a Selic real, o ritmo de convergência do IPCA, as restrições fiscais ao ciclo de cortes e uma comparação direta entre os ciclos do BCB e do Fed, com a implicação para o real.
   - **Implicações para gestão de ativos** — exatamente três frases, uma por classe de ativo: uma visão de duration para renda fixa, cíclicas vs. defensivas para ações e uma postura risk-on/risk-off para emergentes.
3. Guarda o resultado em cache por 12 horas (configurável) para evitar chamadas repetidas à API a cada carregamento da página. O cache é invalidado automaticamente quando os dados são atualizados.

O prompt usa `cache_control: ephemeral` no prompt de sistema, que o mantém no cache de prompts da Anthropic e reduz latência e custo em chamadas repetidas com as mesmas instruções.

---

## Como rodar localmente

**Pré-requisitos:** Python 3.11+, uma chave da API do FRED (gratuita) e uma chave da API da Anthropic (para o comentário por IA).

```bash
# 1. Clone o repositório
git clone https://github.com/joaoalbuquerquef/macro-dashboard.git
cd macro-dashboard

# 2. Crie e ative um ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Configure as variáveis de ambiente
cp .env.example .env
# Edite o .env e preencha:
#   FRED_API_KEY=sua_chave_fred
#   ANTHROPIC_API_KEY=sua_chave_anthropic
#   BLS_API_KEY=sua_chave_bls   # opcional — o nível público funciona sem ela

# 5. Baixe os dados e monte a base consolidada
python -m pipeline              # busca FRED, BLS e BCB, valida e grava data/master.csv
                                # se o BCB falhar, os últimos dados do Brasil são mantidos

# 6. Suba o servidor de desenvolvimento do Flask
python app.py
```

Abra [http://localhost:5000](http://localhost:5000). Use o botão **Atualizar dados** (só admins) no cabeçalho para rodar o pipeline completo em segundo plano; a página recarrega sozinha ao terminar.

---

## Variáveis de ambiente

| Variável | Obrigatória | Para que serve |
|---|---|---|
| `FRED_API_KEY` | sim | Chave da API do FRED |
| `ANTHROPIC_API_KEY` | para o comentário | Chave da API da Anthropic |
| `APP_USERS` | no Railway | Usuários individuais (`usuario:papel:hash`, um por linha ou separados por `;`). Papéis: `admin` (pode atualizar os dados) e `viewer` (só consulta) |
| `APP_PASSWORD` | não | Modo legado: senha única, vale como admin. Ignorada quando `APP_USERS` existe |
| `SECRET_KEY` | com login ou no Railway | Assina o cookie de sessão. Sem ela o app não sobe. Gere com `python -c "import secrets; print(secrets.token_hex(32))"` |
| `BLS_API_KEY` | não | Aumenta o limite de requisições do BLS |
| `ANTHROPIC_MODEL` | não | Modelo do comentário (padrão `claude-sonnet-4-6`) |
| `STALE_AFTER_DAYS` | não | Dias até a tela avisar que os dados estão desatualizados (padrão 80) |
| `LOG_LEVEL` | não | Nível de log (padrão `INFO`) |
| `AI_PROVIDER` | não | `anthropic` (padrão) ou `foundry` (Claude no Microsoft Foundry/Azure, com `ANTHROPIC_FOUNDRY_RESOURCE` e `ANTHROPIC_FOUNDRY_API_KEY`) |
| `COMMENTARY_CACHE_HOURS` | não | Horas de cache do comentário (padrão 12) |
| `DATA_START_YEAR` | não | Primeiro ano buscado nas fontes (padrão 2021) |
| `DATA_DIR` | não | Pasta das tabelas (padrão `data`) |
| `LOGIN_RATE_LIMIT` | não | Tentativas de login por IP (padrão `5 per minute;30 per hour`) |
| `COMMENTARY_RATE_LIMIT` | não | Comentários gerados por usuário; respostas em cache não contam (padrão `10 per hour`) |
| `REFRESH_RATE_LIMIT` | não | Atualizações de dados por usuário (padrão `6 per hour`) |

**Criar um usuário:** rode `python manage_users.py joao admin`, digite a senha e copie a linha impressa para `APP_USERS`. Formulários e chamadas `POST` exigem token CSRF.

A rota `/health` não exige login e pode ser usada como health check no Railway.

---

## Painel em HTML (arquivo único)

Gera o painel como um único arquivo `.html`, com os mesmos cartões, faixa de datas e gráficos interativos (zoom, hover, legenda). Abre em qualquer navegador, sem servidor, e dá para mandar por e-mail, Teams ou OneDrive. Não tem login, botão de atualizar nem comentário por IA: é uma foto dos dados do momento em que foi gerado.

```bash
python -m pipeline                      # atualiza data/master.csv (opcional)
python -m services.report               # gera data/painel_macro.html
python -m services.report --out painel.html --cdn
python -m services.report --comentario  # + comentário de IA, precisa de ANTHROPIC_API_KEY
```

Por padrão o Plotly.js vai dentro do arquivo (cerca de 5 MB), para funcionar em redes que bloqueiam CDN. Com `--cdn` o arquivo fica com menos de 1 MB, mas precisa de internet para mostrar os gráficos. Em código: `services.report.write_html(df, caminho)`.

O comentário de IA vem desligado. Com `--comentario` o relatório faz uma chamada ao Claude ao gerar o arquivo (cerca de 600 tokens de entrada e até 800 de saída, por volta de US$ 0,01) e grava o texto com o aviso de IA. Sem a chave, ou se a chamada falhar, o arquivo sai sem o comentário.

---

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

Cobrem as colunas derivadas, a validação, os cartões e o leitor do Lakehouse (com um Lakehouse simulado numa pasta temporária).

---

## Rodar no Microsoft Fabric

Quando os dados já chegam ao Lakehouse por pipelines de outra equipe, o painel não precisa chamar as APIs: `pipeline/sources/lakehouse.py` lê as séries de lá e o mesmo `run_pipeline` monta, valida e grava o master como tabela Delta (`DeltaStore`).

1. Copie `fabric/lakehouse_sources.example.json` para `lakehouse_sources.json` e ajuste caminhos e formatos ao que os pipelines gravam. Formatos aceitos: resposta bruta das APIs (`bcb_json`, `fred_json`, `bls_json`), tabela `delta` ou `csv`. Séries diárias viram mensais pelo último valor do mês ou pela média (`monthly`). Uma série com `"optional": true` é pulada (com aviso no log) enquanto ainda não chega ao Lakehouse.
2. Suba a pasta `pipeline/` e o JSON para os Resources do notebook (ou para um Environment).
3. Use `fabric/notebook_macro.py` como notebook Python (sem Spark), rodando logo depois das cópias no mesmo pipeline.

O BCB continua opcional: se faltar, ficam os últimos dados do Brasil. Se FRED ou BLS faltarem, ou se a validação reprovar, o notebook falha e o master anterior é mantido.

---

## Estrutura do projeto

```
macro-dashboard/
├── app.py                 # Ponto de entrada Flask (create_app)
├── auth.py                # Login, papéis, CSRF e limite de chamadas
├── manage_users.py        # Gera a linha de um usuário para APP_USERS
├── pipeline/              # Coleta de dados, sem dependência do Flask
│   ├── sources/           # fred.py, bls.py, bcb.py (APIs) e lakehouse.py (Fabric) — fetch() -> DataFrame
│   ├── transform.py       # Junta as fontes e calcula as colunas derivadas
│   ├── validate.py        # Checagens antes de substituir o master
│   ├── storage.py         # CsvStore (local) e DeltaStore (Lakehouse)
│   └── run.py             # Orquestra: buscar → montar → validar → gravar
├── services/              # Indicadores, gráficos, comentário por IA, refresh e painel em HTML (report.py)
├── prompts/               # Prompt do comentário (commentary_system.md)
├── routes/                # Rotas: páginas (dashboard.py) e API JSON (api.py)
├── fabric/                # Config de exemplo e notebook para o Fabric
├── tests/                 # pytest
├── templates/             # index.html (Flask), report.html (arquivo único), partials/panel.html (comum aos dois)
├── static/                # css/dashboard.css, js/charts.js (gráficos) e js/dashboard.js (botões)
├── data/                  # CSVs gerados (só o master.csv vai para o git)
├── requirements.txt
└── .env.example
```

---

## Autor

Desenvolvido como parte de um portfólio de finanças quantitativas durante os estudos na Sciences Po Paris, na preparação para uma carreira em gestão de ativos no Brasil.

O projeto é propositalmente completo de ponta a ponta — pipeline de dados, visualização e integração com IA — para refletir o tipo de trabalho que fica na interseção entre pesquisa macro, tecnologia e comunicação com clientes em uma gestora moderna.
