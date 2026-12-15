"""Сохраняет ответы работающего HTTP-сервиса. Запуск из корня проекта."""
import argparse
import csv
import hashlib
import json
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def evaluate(base, output, cases=Path("eval/cases.csv")):
    with urlopen(base + "/version", timeout=10) as response:
        version = json.load(response)
    with cases.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    records = []
    for row in rows:
        topic = row["Тема видео"]
        request = Request(base + "/ask", data=json.dumps({"topic": topic}).encode(),
                          headers={"Content-Type": "application/json"})
        start = time.monotonic()
        try:
            response = urlopen(request, timeout=210)
        except HTTPError as exc:
            if exc.code != 422 or topic:
                raise
            response = exc
        with response:
            records.append(dict(id=int(row["Номер"]), topic=topic, status=response.status,
                                request_id=response.headers.get("X-Request-ID"),
                                latency_ms=round((time.monotonic()-start)*1000),
                                response=json.load(response)))
        print(f"Готово: {len(records)} из {len(rows)}", flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(dict(version=version, eval_sha256=hashlib.sha256(cases.read_bytes()).hexdigest(),
                       records=records), stream, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--cases", type=Path, default=Path("eval/cases.csv"))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Для нового запуска укажите новое имя выходного файла.")
    evaluate(args.url.rstrip("/"), args.output, args.cases)
