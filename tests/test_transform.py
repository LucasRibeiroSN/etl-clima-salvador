"""Testes da transformação (não acessam rede nem banco)."""

import pandas as pd
import pytest

from src.transform import transform_weather


def payload_exemplo() -> dict:
    return {
        "hourly": {
            "time": [
                "2026-12-29T00:00",
                "2026-12-29T01:00",
                "2026-12-29T02:00",
                "2026-12-29T02:00",  # duplicata: deve ficar só a última
                "2026-12-29T03:00",
            ],
            "temperature_2m": [26.1, 25.8, 25.5, 25.9, None],  # nulo: descartado
            "relative_humidity_2m": [82, 84, 85, 85, 86],
            "precipitation": [0.0, 0.2, 0.0, 0.0, 0.0],
            "wind_speed_10m": [12.0, 11.5, 10.0, 10.0, 9.0],
        }
    }


def test_colunas_e_tipos():
    df = transform_weather(payload_exemplo())
    assert list(df.columns) == [
        "medido_em",
        "temperatura_c",
        "umidade_pct",
        "precipitacao_mm",
        "vento_kmh",
        "data",
        "hora",
    ]
    assert str(df["medido_em"].dt.tz) == "America/Bahia"
    assert pd.api.types.is_float_dtype(df["temperatura_c"])


def test_remove_duplicatas_e_nulos():
    df = transform_weather(payload_exemplo())
    # 5 registros - 1 duplicata - 1 sem temperatura = 3
    assert len(df) == 3
    # Na duplicata das 02:00, vale a última ocorrência (25.9)
    linha_2h = df[df["hora"] == 2].iloc[0]
    assert linha_2h["temperatura_c"] == 25.9


def test_ordenacao_e_derivadas():
    df = transform_weather(payload_exemplo())
    assert df["medido_em"].is_monotonic_increasing
    assert df["hora"].tolist() == [0, 1, 2]
    assert df["data"].iloc[0].isoformat() == "2026-12-29"


def test_payload_vazio_levanta_erro():
    with pytest.raises(ValueError):
        transform_weather({"hourly": {"time": []}})
    with pytest.raises(ValueError):
        transform_weather({})
