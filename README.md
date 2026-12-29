# ETL Clima Salvador 🌦️

Pipeline de engenharia de dados que coleta dados meteorológicos horários de
**Salvador-BA** da API pública [Open-Meteo](https://open-meteo.com) (gratuita,
sem chave), transforma com **Pandas**, carrega em **PostgreSQL** com carga
idempotente (upsert) e é orquestrado diariamente pelo **Apache Airflow** —
tudo rodando localmente com **Docker Compose**.

## O problema

Dados de clima são um caso clássico de série temporal: chegam em fluxo
contínuo, precisam ser coletados de forma confiável, limpos, tipados e
armazenados de um jeito que permita responder perguntas como *"qual foi a
hora mais quente da semana?"* ou *"quanto choveu por dia?"* — sem duplicar
registros quando o pipeline reexecuta.

Este projeto implementa esse fluxo de ponta a ponta, no mesmo padrão que uso
em pipelines de produção: extração isolada, transformação testada, carga
idempotente e orquestração com retries.

## Arquitetura

```mermaid
flowchart LR
    A[Open-Meteo API<br/>clima horário] -->|requests| B[Extração<br/>src/extract.py]
    B -->|JSON bruto| C[Transformação<br/>src/transform.py · Pandas]
    C -->|DataFrame limpo| D[Carga<br/>src/load.py · upsert]
    D --> E[(PostgreSQL<br/>staging + fato)]
    F[Apache Airflow<br/>DAG diária] -.orquestra.-> B
    F -.orquestra.-> C
    F -.orquestra.-> D
    E --> G[Consultas analíticas<br/>sql/consultas_analiticas.sql]
```

**Modelagem (simples, de propósito):**
- `staging_clima_horario` — área de pouso do lote, truncada a cada execução.
- `fato_clima_horario` — tabela final, uma linha por hora medida, com
  `medido_em` como chave primária e colunas derivadas `data`/`hora` para
  agregações comuns. A carga usa `INSERT ... ON CONFLICT DO UPDATE`: reexecutar
  a DAG atualiza os valores em vez de duplicar.

## Stack

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| Extração | requests → Open-Meteo API |
| Transformação | Pandas |
| Banco | PostgreSQL 16 |
| Orquestração | Apache Airflow 2.9 (TaskFlow API) |
| Infra local | Docker Compose |
| Testes | pytest |

## Como rodar

### Opção 1 — stack completa (Airflow + PostgreSQL)

Pré-requisito: Docker com Compose.

```bash
git clone https://github.com/LucasRibeiroSN/etl-clima-salvador.git
cd etl-clima-salvador
docker compose up -d
```

- UI do Airflow: http://localhost:8080 (usuário `admin`, senha `admin` no modo standalone)
- Ative a DAG `etl_clima_salvador` e dispare uma execução manual, ou aguarde o agendamento diário.
- PostgreSQL em `localhost:5432` (banco/usuário/senha: `clima`).

> O Airflow roda em modo *standalone* (webserver + scheduler em um container),
> suficiente para desenvolvimento e demonstração. Em produção, o desenho
> seria separar webserver, scheduler e workers, com banco de metadados próprio.

### Opção 2 — só o pipeline, sem Airflow

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.pipeline --dry-run   # extrai e transforma, mostra um resumo
python -m src.pipeline             # carrega no PostgreSQL (precisa dele de pé)
```

Para subir só o banco: `docker compose up -d postgres`.

### Testes

```bash
pip install -r requirements-dev.txt
pytest
```

Os testes cobrem extração (com sessão HTTP falsa, sem rede) e transformação
(tipos, fuso, duplicatas, nulos, ordenação).

## O que é coletado

Variáveis horárias para Salvador-BA (lat -12.9714, lon -38.5014, fuso
`America/Bahia`), em janela móvel de 7 dias de histórico + 1 dia de previsão:

| Coluna | Descrição |
|---|---|
| `medido_em` | timestamp da medição (com fuso) |
| `temperatura_c` | temperatura a 2 m (°C) |
| `umidade_pct` | umidade relativa (%) |
| `precipitacao_mm` | precipitação na hora (mm) |
| `vento_kmh` | velocidade do vento a 10 m (km/h) |
| `data`, `hora` | derivadas para agregação |

A janela móvel + upsert fazem o pipeline se autocorrigir: se um dia falhar, a
execução seguinte recobre o período e atualiza o que faltava.

## Exemplos de consultas

Em [`sql/consultas_analiticas.sql`](sql/consultas_analiticas.sql): resumo
diário, hora mais quente de cada dia, padrão diurno de temperatura/umidade,
horas de chuva forte e variação hora a hora com função de janela (`LAG`).

```sql
-- Temperatura média por hora do dia
SELECT hora,
       ROUND(AVG(temperatura_c)::numeric, 1) AS temp_media_c
FROM fato_clima_horario
GROUP BY hora
ORDER BY hora;
```

## Estrutura do projeto

```
├── dags/
│   └── etl_clima_salvador.py   # DAG: extrair → transformar → carregar
├── src/
│   ├── config.py               # configurações via variáveis de ambiente
│   ├── extract.py              # coleta na Open-Meteo
│   ├── transform.py            # limpeza e tipagem com Pandas
│   ├── load.py                 # staging + upsert na fato
│   └── pipeline.py             # execução sem Airflow (CLI)
├── sql/
│   └── consultas_analiticas.sql
├── tests/
│   ├── test_extract.py
│   └── test_transform.py
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Decisões e aprendizados

- **Idempotência primeiro**: a chave natural é o horário da medição; upsert
  por `medido_em` torna reexecuções e backfills seguros.
- **Staging antes da fato**: separar pouso de tabela final facilita depurar o
  lote e aplicar a regra de conflito em SQL, onde ela é atômica.
- **Sem XCom para dados**: as tarefas da DAG trocam arquivos temporários, não
  empurram o dataset pelo banco de metadados do Airflow.
- **Transformação pura e testada**: `transform_weather` recebe dict e devolve
  DataFrame, sem rede nem banco — fácil de testar e reutilizar fora da DAG.
- **Fuso explícito**: horários gravados como `TIMESTAMPTZ` em `America/Bahia`,
  evitando ambiguidade de horário local vs. UTC nas análises.

## Próximos passos

- [ ] Dashboard (Metabase ou Power BI) sobre a tabela fato
- [ ] Alertas de qualidade de dados (ex.: horas faltantes, valores fora da faixa)
- [ ] Coleta de outras cidades da RMS para comparação
- [ ] CI com GitHub Actions rodando os testes a cada push

---

Feito por **Lucas Ribeiro** — engenheiro de dados júnior em Salvador-BA.
[LinkedIn](https://www.linkedin.com/in/lucas-ribeiro-santiago) ·
[GitHub](https://github.com/LucasRibeiroSN)
