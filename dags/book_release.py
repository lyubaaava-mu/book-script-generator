"""Ручной DAG воспроизводимой оценки сохранённых ответов."""
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

from airflow.decorators import dag, task

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import release


@dag(dag_id="book_release", schedule=None, catchup=False,
     start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
     params={"version": "v1", "dataset": "book"}, max_active_runs=1)
def book_release():
    @task
    def prepare(params=None):
        return release.prepare(params["version"], params["dataset"])

    @task
    def evaluate(bundle):
        return release.evaluate(bundle)

    @task
    def validate(report):
        return release.check(report)

    @task
    def publish(report):
        return release.publish(report, os.getenv("BOOK_RELEASE_FILE", "/tmp/book-release.json"))

    publish(validate(evaluate(prepare())))


book_release()
