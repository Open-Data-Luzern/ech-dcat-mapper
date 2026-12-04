"""Example DAG: transform all eCH-0271 XML files of a folder once a day.

Set the environment variables ECH2DCAT_INPUT_DIR and ECH2DCAT_OUTPUT_DIR for the
Airflow workers and install the ech2dcat package in their Python environment.
"""

from __future__ import annotations

import os

import pendulum

try:  # Airflow 3
    from airflow.sdk import dag, task
except ImportError:  # Airflow 2
    from airflow.decorators import dag, task


@dag(
    dag_id="ech2dcat",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Zurich"),
    catchup=False,
    tags=["metadata", "dcat"],
)
def ech2dcat_dag():
    @task
    def transform_metadata() -> list[str]:
        from ech2dcat import transform

        result = transform(
            os.environ.get("ECH2DCAT_INPUT_DIR", "/data/ech0271"),
            output_dir=os.environ.get("ECH2DCAT_OUTPUT_DIR", "/data/dcat"),
            ttl=False,
            rdfxml=False,
        )
        print(f"{len(result.written)} file(s) written, log: {result.log_file}")
        # All other files have been processed at this point. Failing the task
        # makes skipped files visible in the Airflow UI.
        if result.skipped:
            details = "; ".join(f"{path.name}: {reason}" for path, reason in result.skipped.items())
            raise RuntimeError(f"{len(result.skipped)} file(s) skipped: {details}")
        return [str(path) for path in result.written]

    transform_metadata()


ech2dcat_dag()
