"""DAG do Airflow: ETL de clima de Salvador (Open-Meteo → PostgreSQL).

Roda uma vez por dia e coleta uma janela móvel de 7 dias de histórico + 1 dia
de previsão. Como a carga é upsert por `medido_em`, reexecutar a DAG (ou fazer
backfill) não duplica dados: os valores mais recentes simplesmente atualizam
as linhas existentes. A janela móvel também corrige sozinha eventuais falhas
de um dia, pois a execução seguinte recobre o período.

As tarefas se comunicam por arquivos temporários em /tmp (payload JSON e CSV
intermediário) em vez de XCom, para não empurrar dados grandes pelo banco de
metadados do Airflow.
"""

import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.decorators import dag, task

# O código do projeto é montado em /opt/airflow/project pelo docker-compose.
sys.path.insert(0, "/opt/airflow/project")

logger = logging.getLogger(__name__)

TMP_PAYLOAD = Path("/tmp/clima_payload.json")
TMP_CSV = Path("/tmp/clima_transformado.csv")


@dag(
    dag_id="etl_clima_salvador",
    description="Coleta clima horário de Salvador (Open-Meteo) e carrega no PostgreSQL",
    schedule="@daily",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    default_args={
        "owner": "lucas-ribeiro",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    },
    tags=["etl", "clima", "salvador"],
)
def etl_clima_salvador():
    @task
    def extrair() -> str:
        from src.config import Config
        from src.extract import fetch_weather

        payload = fetch_weather(Config())
        TMP_PAYLOAD.write_text(json.dumps(payload), encoding="utf-8")
        logger.info("Payload salvo em %s", TMP_PAYLOAD)
        return str(TMP_PAYLOAD)

    @task
    def transformar(payload_path: str) -> str:
        import pandas as pd

        from src.config import Config
        from src.transform import transform_weather

        payload = json.loads(Path(payload_path).read_text(encoding="utf-8"))
        df = transform_weather(payload, timezone=Config().timezone)
        df.to_csv(TMP_CSV, index=False)
        logger.info("CSV intermediário salvo em %s (%d linhas)", TMP_CSV, len(df))
        return str(TMP_CSV)

    @task
    def carregar(csv_path: str) -> int:
        import pandas as pd

        from src.config import Config
        from src.load import load_weather

        df = pd.read_csv(csv_path, parse_dates=["medido_em", "data"])
        df["data"] = pd.to_datetime(df["data"]).dt.date
        return load_weather(df, Config())

    carregar(transformar(extrair()))


etl_clima_salvador()
