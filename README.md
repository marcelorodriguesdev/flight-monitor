# ✈️ Monitor de Passagens Aéreas

Cadastre rotas (origem, destino, datas fixas ou flexíveis, passageiros, classe, escalas) e o
sistema consulta preços periodicamente, guarda o histórico, compara com coletas anteriores,
avisa quando o preço cai e mostra tudo num painel em português.

- **Back-end:** Python 3.12, FastAPI, SQLAlchemy 2 + Alembic, Pydantic, APScheduler, httpx, Playwright (opcional)
- **Front-end:** React 18 + TypeScript + Vite, Tailwind, Recharts (claro/escuro, responsivo)
- **Banco:** PostgreSQL no Docker, SQLite no modo simples

## Sumário

1. [Rodar em 1 comando](#rodar-em-1-comando)
2. [Rodar sem Docker (modo simples)](#rodar-sem-docker-modo-simples)
3. [Obter as chaves das APIs](#obter-as-chaves-das-apis)
4. [Como funciona](#como-funciona)
5. [Adicionar um novo provider](#adicionar-um-novo-provider)
6. [Testes e qualidade](#testes-e-qualidade)
7. [Limitações conhecidas](#limitações-conhecidas)
8. [Suposições registradas](#suposições-registradas)

---

## Rodar em 1 comando

Requer Docker com Compose v2.24+.

```bash
docker compose up --build
```

| O quê | Onde |
|---|---|
| Painel | http://localhost:8080 |
| API + OpenAPI (Swagger) | http://localhost:8001/docs |
| Health | http://localhost:8001/health |

Sem `.env` o sistema sobe com o provider **demo** e cria 3 rotas de exemplo com ~60 dias de
histórico sintético, para o painel funcionar sem nenhuma chave. Para usar fontes reais:

```bash
cp .env.example .env    # preencha as chaves que tiver
docker compose up --build
```

As portas podem ser alteradas com `API_PORT` e `WEB_PORT` no `.env`. Para habilitar o
scraping experimental: `INSTALL_PLAYWRIGHT=true` e `ENABLE_SCRAPING=true`.

## Rodar sem Docker (modo simples)

Requer Python 3.12 (recomendado: [uv](https://docs.astral.sh/uv/)) e Node 20+.

```bash
# API em http://localhost:8000 (SQLite em backend/flight_monitor.db)
cd backend
uv venv --python 3.12 && uv pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
# Painel em http://localhost:5173 (proxy de /api para a porta 8000)
cd frontend
npm install
npm run dev
```

Se a API estiver em outra porta: `VITE_API_PROXY=http://localhost:8010 npm run dev`.
Há atalhos no `Makefile` (`make up`, `make test`, `make lint`...).

## Obter as chaves das APIs

Todas as chaves ficam no `.env` (nunca no código). Ative/desative fontes com
`ENABLED_PROVIDERS`. Ao usar fontes reais, **remova `demo`** dessa lista para não misturar
dados sintéticos.

| Fonte | Variáveis | Como obter |
|---|---|---|
| **SerpAPI** (Google Flights) | `SERPAPI_API_KEY` | Crie conta em [serpapi.com](https://serpapi.com) → *API Key*. O plano gratuito tem poucas buscas/mês. Melhor cobertura (inclui companhias brasileiras) e traz link para o Google Flights. |
| **Duffel** | `DUFFEL_ACCESS_TOKEN` | [app.duffel.com](https://app.duffel.com) → *Developers → Access tokens*. Tokens `duffel_test_...` usam a companhia fictícia "Duffel Airways"; dados reais exigem conta live. |
| **Kiwi.com Tequila** | `KIWI_API_KEY` | [tequila.kiwi.com](https://tequila.kiwi.com) → *My solutions*. A Kiwi restringiu o acesso nos últimos anos; confirme no portal se novas contas ainda recebem chave de busca. |
| **Amadeus** | `AMADEUS_CLIENT_ID`, `AMADEUS_CLIENT_SECRET`, `AMADEUS_BASE_URL` | ⚠️ O portal **Self-Service foi desativado em 17/07/2026**. O adaptador continua útil para quem tem acesso **Enterprise**: aponte `AMADEUS_BASE_URL` para o endpoint fornecido pela Amadeus. |
| **E-mail** | `SMTP_*` | Qualquer SMTP. Gmail: `smtp.gmail.com:587` + [senha de app](https://myaccount.google.com/apppasswords). |
| **Telegram** | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Crie um bot com [@BotFather](https://t.me/BotFather), mande uma mensagem a ele e descubra seu chat id (ex.: [@userinfobot](https://t.me/userinfobot)). |

Teste um canal de alerta: `curl -X POST "http://localhost:8001/api/notifications/test?channel=telegram"`.
Com `&route_id=1`, o teste usa a melhor oferta da última coleta da rota.

O e-mail traz preço, datas e link da oferta. Para mudar o visual, edite
`backend/app/templates/alert_email.html`. Os campos são preenchidos em `services/email_template.py`.
`PUBLIC_APP_URL` define o endereço do link para o painel.

## Como funciona

```
┌──────────┐   REST    ┌──────────────── FastAPI ─────────────────┐
│  React   │ ────────▶ │ api/ ── services/ ── models/ (SQLAlchemy)│──▶ Postgres/SQLite
│ (nginx)  │           │            │                             │
└──────────┘           │  jobs/ (APScheduler: 1x, 2x ou 4x/dia)   │
                       │            ▼                             │
                       │  orchestrator ── providers/ em paralelo  │──▶ APIs / sites
                       │  (timeout, retry c/ backoff, isolamento) │
                       │            ▼                             │
                       │  câmbio → BRL · comparador · alertas ────│──▶ SMTP / Telegram
                       └──────────────────────────────────────────┘
```

**Coleta** (`services/collector.py`): a rota é expandida em datas concretas
(`services/dates.py`: fixa, ±N dias ou mês inteiro, até `MAX_DATES_PER_SEARCH`). Todos os
providers rodam em paralelo (`services/orchestrator.py`) com timeout por chamada, retry com
backoff exponencial e jitter. A falha de um nunca derruba a busca. Cada fonte recebe um status:
`ok`, `slow` (lenta), `blocked` (401/403/429, robots.txt, CAPTCHA; não insiste), `error` ou
`not_configured`. Os preços são convertidos para BRL com o câmbio do dia (Frankfurter/BCE, com
fallback configurável).

**Modelo de dados**

| Tabela | Conteúdo |
|---|---|
| `routes` | rota monitorada: IATA, tipo, modo de datas, passageiros, classe, escalas, preço-alvo, % de queda, canais, frequência |
| `searches` | cada execução de coleta: gatilho (agenda/manual/seed), status geral e status por fonte (JSON) |
| `offers` | oferta normalizada: preço total e por pessoa em BRL, preço e moeda originais, câmbio, companhia, voo, horários, duração, escalas e conexões, classe, bagagem, condições de remarcação/reembolso, fonte, link, data da coleta |
| `price_snapshots` | menor preço por (coleta, fonte, data de ida): base dos gráficos, calendário e comparações |
| `alerts` | alertas disparados, com o resultado da entrega em cada canal |

**Comparação** (`services/comparator.py`): para a série "menor preço de cada coleta", calcula
a variação vs. coleta anterior, média e mínimo de 30 e 90 dias, o menor preço já visto e o
**percentil** do preço atual (% das coletas anteriores com preço igual ou menor). "Bom momento
para comprar" = percentil ≤ `GOOD_MOMENT_PERCENTILE` (20) com pelo menos
`GOOD_MOMENT_MIN_SAMPLES` coletas anteriores. A tela mostra o cálculo por extenso.

**Alertas** (`services/alerts.py`): disparam quando o preço **cruza** para baixo do
preço-alvo (sem repetir a cada coleta enquanto continua abaixo) ou cai pelo menos X% vs. a
coleta anterior. Sempre ficam registrados no painel. E-mail e Telegram são opcionais por rota.

**Principais endpoints** (lista completa em `/docs`)

| Método | Caminho | Descrição |
|---|---|---|
| GET/POST | `/api/routes` | listar (com resumo para os cards) / criar |
| GET/PUT/DELETE | `/api/routes/{id}` | detalhe / editar / excluir |
| POST | `/api/routes/{id}/search` | "Buscar agora" |
| GET | `/api/routes/{id}/offers` | ofertas da última coleta |
| GET | `/api/routes/{id}/comparison` | comparação histórica + "bom momento" |
| GET | `/api/routes/{id}/history?days=90` | menor preço por coleta e fonte |
| GET | `/api/routes/{id}/calendar` | menor preço por data de ida |
| GET | `/api/routes/{id}/export.csv` | histórico em CSV (`;`, UTF-8 com BOM, abre no Excel) |
| GET | `/api/providers` | fontes, configuração e último status |
| GET | `/api/airports?q=` | autocomplete de cidade/aeroporto |

## Adicionar um novo provider

Basta **um arquivo** em `backend/app/providers/`. Ele é descoberto automaticamente.

```python
# backend/app/providers/minha_fonte.py
from app.config import get_settings
from app.providers.base import (
    HttpProvider, Offer, SearchQuery, raise_for_access, register_provider,
)


@register_provider
class MinhaFonteProvider(HttpProvider):
    name = "minha_fonte"          # usado em ENABLED_PROVIDERS e no campo "fonte"
    label = "Minha Fonte"

    def is_configured(self) -> bool:
        return bool(get_settings().minha_fonte_api_key)  # campo criado no passo 1

    async def search(self, query: SearchQuery) -> list[Offer]:
        resp = await self.client.get("https://api.exemplo.com/flights", params={
            "from": query.origin, "to": query.destination,
            "date": query.departure_date.isoformat(), "adults": query.adults,
        })
        raise_for_access(resp.status_code, self.label)  # 401/403/429 => "bloqueada"
        resp.raise_for_status()
        return [
            Offer(
                source=self.name, price_total=f["price"], currency=f["currency"],
                adults=query.adults, airline=f["airline"], flight_number=f["number"],
                departure_at=..., arrival_at=..., duration_minutes=..., stops=...,
                departure_date=query.departure_date, return_date=query.return_date,
                deeplink=f.get("url"),
            )
            for f in resp.json()["results"]
        ]
```

Depois:

1. Adicione as variáveis em `app/config.py` (`SecretStr` para chaves) e documente-as no `.env.example`.
2. Inclua o nome em `ENABLED_PROVIDERS`.
3. Escreva um teste com resposta mockada (veja `tests/test_more_providers.py`, que usa `respx`).
4. (Opcional) Dê um rótulo amigável em `frontend/src/lib/format.ts` (`sourceLabel`) e em `components/ProviderStatus.tsx`.

Timeout, retry, paralelismo, conversão de moeda, persistência, gráficos e alertas já funcionam
para a nova fonte sem mais nada. Use `timeout_s = ...` na classe se a fonte for lenta.

## Testes e qualidade

```bash
cd backend && .venv/bin/pytest -q                       # 27 testes
cd backend && .venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests && .venv/bin/mypy app
cd frontend && npm test                                 # Vitest
cd frontend && npm run lint && npm run typecheck
pre-commit install                                      # hooks de ruff, mypy, eslint e tsc
```

- **pytest:** providers com respostas mockadas (Amadeus, SerpAPI, Kiwi, Duffel), orquestrador (falha isolada, retry, timeout, bloqueio), scraper (robots.txt, CAPTCHA, parser), comparador, expansão de datas, agendador, regras de alerta e fluxo completo da API.
- **Vitest:** tabela de ofertas (filtros, ordenação, selos, link em nova aba), painel de comparação, card do dashboard, status das fontes, calendário heatmap, validação do formulário e formatação pt-BR.
- **Logs:** JSON estruturado (structlog) no stdout; `LOG_JSON=false` para leitura em dev.
- **mypy `--strict`** no back-end e **TypeScript `strict`** no front-end.

## Limitações conhecidas

- **Amadeus Self-Service foi desativado em 17/07/2026.** Sem acesso Enterprise, o provider `amadeus` aparece como "sem chave" ou "bloqueada".
- **Scraping é experimental e vem desligado.** A maioria dos sites de viagem (Google Flights, Kayak, Skyscanner, Decolar etc.) proíbe a coleta automatizada no `robots.txt` e/ou nos Termos de Uso, e usa proteção anti-bot. O sistema **respeita** isso: verifica o `robots.txt` antes de cada URL, usa User-Agent honesto, rate limit e cache, e ao primeiro bloqueio/CAPTCHA marca o site como indisponível por 6 h. Na prática, espere ver "bloqueada" na maior parte dos sites. Os seletores CSS mudam com frequência e não foram validados contra as páginas atuais. Nunca tentamos burlar CAPTCHA.
- **Sites das companhias (LATAM, GOL, Azul) e MaxMilhas** não têm API pública de busca. A forma suportada de ver esses voos é via SerpAPI (Google Flights), que os inclui.
- **Cotas:** cada data consultada é uma chamada por provider. Uma rota "qualquer dia do mês", coletada 4x/dia com 3 fontes, gera até 120 chamadas/dia. Ajuste `MAX_DATES_PER_SEARCH` e a frequência ao seu plano.
- **Volta em datas flexíveis:** a duração da viagem é mantida (ida ±N dias, volta deslocada junto). Não testamos todas as combinações ida × volta.
- **Preço de ida e volta:** a tabela mostra os horários do trecho de ida; o preço é o total da viagem.
- **Agendador em processo:** rode **uma** réplica do back-end (com várias, cada uma agendaria as coletas). Para escalar, troque por Celery beat ou um lock no banco.
- **Câmbio:** cotação de referência do BCE (Frankfurter), não a taxa cobrada pelo seu cartão.
- **"Bom momento para comprar"** é estatística descritiva do histórico coletado, não previsão.
- **Sem autenticação:** pensado para uso pessoal/local. Não exponha na internet sem colocar um proxy com login na frente.
- **Lista de aeroportos** do autocomplete é embutida (~100 aeroportos, foco no Brasil); qualquer código IATA de 3 letras também é aceito.

## Suposições registradas

Decisões tomadas onde o pedido era ambíguo (sempre o padrão mais simples):

- **Agendador:** APScheduler dentro do processo da API (em vez de Celery), com horários fixos no fuso `SCHEDULER_TIMEZONE`: 1x = 08h; 2x = 08h e 20h; 4x = 02h, 08h, 14h e 20h, com jitter de até 5 min.
- **"Melhor preço" das comparações** = menor preço total entre todas as fontes e datas de uma coleta.
- **Passageiros:** apenas adultos (1–9); crianças/bebês ficam para depois.
- **Preço-alvo** se refere ao **preço total** (todos os passageiros, ida e volta).
- **"Qualquer dia do mês":** amostra até `MAX_DATES_PER_SEARCH` datas espalhadas no mês; ida e volta usam uma duração fixa de viagem (padrão 7 noites).
- **"Buscar agora"** é síncrono (a requisição espera a coleta terminar); com o provider demo leva milissegundos, com APIs reais pode levar dezenas de segundos.
- **Horários de voo** são guardados no horário local do aeroporto (como as APIs devolvem); instantes de coleta são guardados em UTC.
- **Provider demo** fica habilitado por padrão e rotula suas ofertas como `demo:*`; os links levam a uma busca real no Google Flights.
- **Seed** só roda com o banco vazio e `SEED_DEMO=true`.
- **Porta da API no Docker** é 8001 (evita conflito com serviços comuns na 8000).

## Estrutura

```
backend/
  app/api/          rotas REST (routes.py, meta.py)
  app/providers/    base.py + um arquivo por fonte (demo, amadeus, serpapi, kiwi, duffel, scraper)
  app/services/     orchestrator, collector, dates, fx, comparator, alerts, notifier, export, seed
  app/jobs/         scheduler.py (APScheduler)
  app/models/       SQLAlchemy
  alembic/          migrações
  tests/            pytest
frontend/
  src/pages/        Dashboard, RouteDetail, RouteForm
  src/components/   cards, gráficos, tabela, calendário, estados de carregamento/erro
  src/api/          cliente tipado da API
  src/lib/          formatação pt-BR e lógica pura (filtros, validação)
docker-compose.yml  Postgres + API + painel (nginx)
```
