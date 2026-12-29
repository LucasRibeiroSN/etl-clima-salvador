"""Pipeline completo sem Airflow: extrair → transformar → carregar.

Útil para testar localmente e para depurar sem subir a stack inteira:

    python -m src.pipeline            # extrai, transforma e carrega no Postgres
    python -m src.pipeline --dry-run  # só extrai e transforma, imprime um resumo
"""

import argparse
import logging
import sys

from src.config import Config
from src.extract import fetch_weather
from src.load import load_weather
from src.transform import transform_weather

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def run(dry_run: bool = False) -> int:
    config = Config()
    payload = fetch_weather(config)
    df = transform_weather(payload, timezone=config.timezone)

    if dry_run:
        print(df.head(10).to_string(index=False))
        print(f"\n{len(df)} linhas | {df['medido_em'].min()} → {df['medido_em'].max()}")
        print(df[["temperatura_c", "umidade_pct", "precipitacao_mm", "vento_kmh"]].describe().round(2).to_string())
        return 0

    load_weather(df, config)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ETL de clima de Salvador (Open-Meteo → PostgreSQL)")
    parser.add_argument("--dry-run", action="store_true", help="não carrega no banco, só mostra o resultado")
    args = parser.parse_args()
    try:
        sys.exit(run(dry_run=args.dry_run))
    except Exception:
        logger.exception("Pipeline falhou")
        sys.exit(1)
