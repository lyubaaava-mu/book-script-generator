"""Повторная оценка сохранённых реальных ответов и выпуск манифеста."""
import argparse
import csv
import hashlib
import json
import os
import tempfile
from pathlib import Path

from pipeline.validate import validate

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dataset_paths(dataset):
    if dataset == "workshop":
        return ARTIFACTS / "workshop", ROOT / "eval/workshop.csv"
    if dataset == "book":
        return ARTIFACTS, ROOT / "eval/cases.csv"
    raise ValueError("Неизвестный набор")


def prepare(version, dataset="book"):
    directory, cases = dataset_paths(dataset)
    if version not in {"v1", "v2", "v3", "v4", "v5", "v6", "v7"}:
        raise ValueError("Неизвестная версия")
    answers = directory / f"{version}.json"
    evaluations = directory / f"{version}-grades.json"
    report = json.loads(answers.read_text())
    grades = json.loads(evaluations.read_text())
    with cases.open(encoding="utf-8-sig", newline="") as stream:
        topics = list(csv.DictReader(stream))
    if report["eval_sha256"] != fingerprint(cases) or grades["answers_sha256"] != fingerprint(answers):
        raise ValueError("Версии набора, ответов и оценок расходятся")
    if dataset == "workshop":
        source_hash = fingerprint(ROOT / "books/video-workshop.txt")
        if grades["source_sha256"] != source_hash:
            raise ValueError("Изменился текст источника")
    if report["version"]["version"] != version:
        raise ValueError("Ответы принадлежат другой версии")
    expected = [(int(row["Номер"]), row["Тема видео"]) for row in topics]
    if [(r["id"], r["topic"]) for r in report["records"]] != expected:
        raise ValueError("Изменился состав или порядок вопросов")
    if len(grades["reasons"]) != len(expected):
        raise ValueError("Для каждого ответа нужно обоснование")
    return dict(version=version, eval_sha256=fingerprint(cases), answers_sha256=fingerprint(answers),
                grades_sha256=fingerprint(evaluations), scores=grades["scores"],
                invented_survey=grades["invented_survey"])


def evaluate(bundle):
    total, passed = validate(bundle["scores"], bundle["invented_survey"])
    return dict(**bundle, total=total, fraction=total/8, passed=passed)


def check(report):
    if not report["passed"]:
        raise ValueError(f"Выпуск заблокирован: {report['total']}/8")
    return report


def publish(report, destination):
    check(report)
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=target.parent, delete=False) as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    os.replace(stream.name, target)
    return str(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["v1","v2","v3","v4","v5","v6","v7"])
    parser.add_argument("--output", default=".local/release.json")
    parser.add_argument("--dataset", choices=["book", "workshop"], default="book")
    args = parser.parse_args()
    print(publish(check(evaluate(prepare(args.version, args.dataset))), args.output))
