"""Зарегистрировать воспроизводимый результат сравнения в локальном MLflow."""
import argparse
import hashlib
import json
import os
import platform

import mlflow
from mlflow import MlflowClient

from pipeline.release import ROOT, dataset_paths, evaluate, prepare
from prompts import registry_template


def track(version, dataset="book"):
    directory, cases = dataset_paths(dataset)
    report = evaluate(prepare(version, dataset))
    snapshot = json.loads((directory/f"{version}.json").read_text())
    metadata = json.loads((directory/"experiment.json").read_text())
    prompt = registry_template(version)
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{ROOT}/.local/mlflow.db"))
    experiment = "book-scripts-workshop" if dataset == "workshop" else "book-scripts-course"
    registry = "workshop-scenario" if dataset == "workshop" else "book-scenario"
    mlflow.set_experiment(experiment)
    client = MlflowClient()
    with mlflow.start_run(run_name=version) as run:
        rid = run.info.run_id
        mlflow.log_params(dict(prompt_version=version, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                               model=metadata["model"], model_digest=metadata["ollama_digest"],
                               seed=42, temperature=0, max_output_tokens=640, context_tokens=4096,
                               top_k=(1 if version in {"v5","v6","v7"} else 5), search=snapshot["version"]["search"]))
        mlflow.set_tags(dict(eval_sha256=report["eval_sha256"], book_sha256=metadata["book_sha256"],
                             answers_sha256=report["answers_sha256"], service_python=metadata["service_python"],
                             commit=metadata.get("version_commits", {}).get(version, metadata["code_commit"]), tracking_python=platform.python_version()))
        ms=[r["latency_ms"] for r in snapshot["records"]]
        mlflow.log_metrics(dict(score=report["total"], fraction=report["fraction"], passed=int(report["passed"]),
                                mean_latency_ms=sum(ms)/len(ms), max_latency_ms=max(ms)))
        for name in (f"{version}.json", f"{version}-grades.json", "experiment.json"):
            mlflow.log_artifact(str(directory/name))
        for file in (cases, "eval/workshop-rubric.md" if dataset == "workshop" else "eval/rubric.md", "requirements-service.txt"):
            mlflow.log_artifact(str(ROOT/file))
        registered=client.register_prompt(registry, prompt,
            commit_message=f"{version}: {report['total']}/8",version_metadata={"run_id":rid, "version":version})
        client.log_prompt(rid, registered)
        if report["passed"]:
            client.set_prompt_alias(registry,"release",registered.version)
        print(json.dumps(dict(version=version,run_id=rid,experiment_id=run.info.experiment_id,
                              registry_version=registered.version,metric=report["fraction"],passed=report["passed"])))
        return rid


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version",choices=["v1","v2","v3","v4","v5","v6","v7"])
    parser.add_argument("--dataset", choices=["book", "workshop"], default="book")
    args = parser.parse_args()
    track(args.version, args.dataset)
