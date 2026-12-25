"""DAG diária de vendas do marketplace (Cloud Composer / Airflow 2)."""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="vendas_diario",
    start_date=datetime.now() - timedelta(days=1),
    schedule_interval="0 3 * * *",
    catchup=True,
) as dag:
    pipeline = BashOperator(
        task_id="rodar_pipeline",
        bash_command="cd /home/airflow/gcs/data/marketplace && python3 scripts/run_pipeline.py",
    )
    exportar = BashOperator(
        task_id="exportar_financeiro",
        bash_command="cd /home/airflow/gcs/data/marketplace && MES={{ ds[:7] }} python3 scripts/exportar_financeiro.py",
    )
    pipeline >> exportar
