"""Transformação: do JSON bruto da Open-Meteo para um DataFrame limpo e tipado.

Decisões:
- Nomes de colunas em português, curtos e sem acento (amigáveis para SQL).
- `medido_em` como timestamp com fuso America/Bahia (a API já devolve os
  horários locais por causa do parâmetro timezone).
- Linhas sem temperatura são descartadas (registro inútil para análise);
  demais nulos são mantidos e tratados nas consultas.
- Duplicatas de horário são removidas mantendo a última ocorrência, o que
  torna a carga idempotente junto com o upsert por `medido_em`.
- Colunas derivadas simples: `data` e `hora`, para facilitar agregações.
"""

import logging

import pandas as pd

logger = logging.getLogger(__name__)

COLUMN_MAP = {
    "time": "medido_em",
    "temperature_2m": "temperatura_c",
    "relative_humidity_2m": "umidade_pct",
    "precipitation": "precipitacao_mm",
    "wind_speed_10m": "vento_kmh",
}


def transform_weather(payload: dict, timezone: str = "America/Bahia") -> pd.DataFrame:
    """Converte o payload da Open-Meteo em DataFrame pronto para carga."""
    hourly = payload.get("hourly") or {}
    if not hourly.get("time"):
        raise ValueError("Payload sem registros horários para transformar")

    df = pd.DataFrame({src: hourly[src] for src in COLUMN_MAP}).rename(columns=COLUMN_MAP)

    df["medido_em"] = pd.to_datetime(df["medido_em"]).dt.tz_localize(timezone)
    for col in ["temperatura_c", "umidade_pct", "precipitacao_mm", "vento_kmh"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    antes = len(df)
    df = df.dropna(subset=["temperatura_c"])
    df = df.drop_duplicates(subset=["medido_em"], keep="last")
    df = df.sort_values("medido_em").reset_index(drop=True)
    if len(df) < antes:
        logger.info("Transformação descartou %d linhas inválidas/duplicadas", antes - len(df))

    df["data"] = df["medido_em"].dt.date
    df["hora"] = df["medido_em"].dt.hour

    logger.info(
        "Transformação concluída: %d linhas, de %s até %s",
        len(df),
        df["medido_em"].min(),
        df["medido_em"].max(),
    )
    return df
