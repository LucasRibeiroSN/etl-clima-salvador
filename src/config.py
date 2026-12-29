"""Configurações do pipeline, lidas de variáveis de ambiente.

Os valores padrão permitem rodar a extração/transformação localmente sem
nenhuma configuração. Para a carga no PostgreSQL, ajuste as variáveis
POSTGRES_* (veja .env.example).
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # Salvador-BA
    latitude: float = float(os.getenv("LATITUDE", "-12.9714"))
    longitude: float = float(os.getenv("LONGITUDE", "-38.5014"))
    timezone: str = os.getenv("TIMEZONE", "America/Bahia")
    # Janela de coleta: quantos dias de histórico/previsão pedir à API
    past_days: int = int(os.getenv("PAST_DAYS", "7"))
    forecast_days: int = int(os.getenv("FORECAST_DAYS", "1"))

    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_db: str = os.getenv("POSTGRES_DB", "clima")
    postgres_user: str = os.getenv("POSTGRES_USER", "clima")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "clima")

    @property
    def sqlalchemy_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )
