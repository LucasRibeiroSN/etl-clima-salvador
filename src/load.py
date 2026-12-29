"""Carga: grava o DataFrame no PostgreSQL com upsert (idempotente).

Modelagem simples, em duas camadas:
- `staging_clima_horario`: área de pouso, recebe o lote como veio da
  transformação (truncada a cada execução).
- `fato_clima_horario`: tabela final, uma linha por hora medida, com
  `medido_em` como chave primária. A carga usa INSERT ... ON CONFLICT
  DO UPDATE, então reexecutar o pipeline para a mesma janela atualiza os
  valores em vez de duplicar linhas — é isso que torna a DAG segura para
  reexecuções e backfills.

A dimensão de tempo é derivada nas consultas (colunas `data` e `hora` já
vêm materializadas na fato para simplificar as agregações mais comuns).
"""

import logging

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src.config import Config

logger = logging.getLogger(__name__)

DDL = """
CREATE TABLE IF NOT EXISTS staging_clima_horario (
    medido_em        TIMESTAMPTZ NOT NULL,
    temperatura_c    DOUBLE PRECISION,
    umidade_pct      DOUBLE PRECISION,
    precipitacao_mm  DOUBLE PRECISION,
    vento_kmh        DOUBLE PRECISION,
    data             DATE,
    hora             SMALLINT
);

CREATE TABLE IF NOT EXISTS fato_clima_horario (
    medido_em        TIMESTAMPTZ PRIMARY KEY,
    temperatura_c    DOUBLE PRECISION NOT NULL,
    umidade_pct      DOUBLE PRECISION,
    precipitacao_mm  DOUBLE PRECISION,
    vento_kmh        DOUBLE PRECISION,
    data             DATE NOT NULL,
    hora             SMALLINT NOT NULL,
    atualizado_em    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fato_clima_data ON fato_clima_horario (data);
"""

UPSERT = """
INSERT INTO fato_clima_horario
    (medido_em, temperatura_c, umidade_pct, precipitacao_mm, vento_kmh, data, hora)
SELECT medido_em, temperatura_c, umidade_pct, precipitacao_mm, vento_kmh, data, hora
FROM staging_clima_horario
ON CONFLICT (medido_em) DO UPDATE SET
    temperatura_c   = EXCLUDED.temperatura_c,
    umidade_pct     = EXCLUDED.umidade_pct,
    precipitacao_mm = EXCLUDED.precipitacao_mm,
    vento_kmh       = EXCLUDED.vento_kmh,
    atualizado_em   = now();
"""


def load_weather(df: pd.DataFrame, config: Config, engine: Engine | None = None) -> int:
    """Carrega o lote na staging e faz upsert na fato. Retorna nº de linhas do lote."""
    if df.empty:
        logger.warning("DataFrame vazio: nada para carregar")
        return 0

    engine = engine or create_engine(config.sqlalchemy_url)
    with engine.begin() as conn:
        conn.execute(text(DDL))
        conn.execute(text("TRUNCATE staging_clima_horario"))
        df.to_sql("staging_clima_horario", conn, if_exists="append", index=False)
        conn.execute(text(UPSERT))

    logger.info("Carga concluída: %d linhas processadas (upsert por medido_em)", len(df))
    return len(df)
