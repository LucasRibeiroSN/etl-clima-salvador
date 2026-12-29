"""Testes da extração com sessão HTTP falsa (sem rede)."""

import pytest
import requests

from src.config import Config
from src.extract import fetch_weather


class RespostaFalsa:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class SessaoFalsa:
    def __init__(self, resposta):
        self.resposta = resposta
        self.ultima_url = None
        self.ultimos_params = None

    def get(self, url, params=None, timeout=None):
        self.ultima_url = url
        self.ultimos_params = params
        return self.resposta


PAYLOAD_OK = {
    "hourly": {
        "time": ["2026-12-29T00:00"],
        "temperature_2m": [26.1],
        "relative_humidity_2m": [82],
        "precipitation": [0.0],
        "wind_speed_10m": [12.0],
    }
}


def test_fetch_ok_e_parametros():
    sessao = SessaoFalsa(RespostaFalsa(PAYLOAD_OK))
    payload = fetch_weather(Config(), session=sessao)
    assert payload == PAYLOAD_OK
    assert sessao.ultimos_params["latitude"] == -12.9714
    assert sessao.ultimos_params["timezone"] == "America/Bahia"
    assert "temperature_2m" in sessao.ultimos_params["hourly"]


def test_fetch_erro_http():
    sessao = SessaoFalsa(RespostaFalsa({}, status=500))
    with pytest.raises(requests.HTTPError):
        fetch_weather(Config(), session=sessao)


def test_fetch_payload_incompleto():
    sessao = SessaoFalsa(RespostaFalsa({"hourly": {"time": []}}))
    with pytest.raises(ValueError):
        fetch_weather(Config(), session=sessao)
