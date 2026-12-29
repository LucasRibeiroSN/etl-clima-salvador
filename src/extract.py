"""Extração: coleta dados meteorológicos horários da API pública Open-Meteo.

A Open-Meteo (https://open-meteo.com) é gratuita e não exige chave de API.
Pedimos as variáveis horárias de temperatura, umidade, precipitação e vento
para as coordenadas de Salvador-BA, já no fuso America/Bahia.
"""

import logging

import requests

from src.config import Config

logger = logging.getLogger(__name__)

API_URL = "https://api.open-meteo.com/v1/forecast"

HOURLY_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
]


def fetch_weather(config: Config, session: requests.Session | None = None) -> dict:
    """Busca o payload bruto da Open-Meteo e devolve o JSON como dict.

    Levanta requests.HTTPError se a API responder com erro e ValueError se o
    payload não tiver o bloco "hourly" esperado.
    """
    params = {
        "latitude": config.latitude,
        "longitude": config.longitude,
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": config.timezone,
        "past_days": config.past_days,
        "forecast_days": config.forecast_days,
    }
    http = session or requests.Session()
    logger.info(
        "Coletando dados da Open-Meteo (lat=%s, lon=%s, past_days=%s)",
        config.latitude,
        config.longitude,
        config.past_days,
    )
    response = http.get(API_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()

    hourly = payload.get("hourly") or {}
    missing = [v for v in ["time", *HOURLY_VARIABLES] if v not in hourly]
    if missing:
        raise ValueError(f"Payload da Open-Meteo sem as variáveis esperadas: {missing}")

    logger.info("Coleta concluída: %d registros horários", len(hourly["time"]))
    return payload
