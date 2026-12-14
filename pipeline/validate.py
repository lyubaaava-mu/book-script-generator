"""Проверка ручных оценок для восьми случаев из eval/cases.csv."""

import argparse
import json
from pathlib import Path


def validate(scores, invented_survey):
    if not isinstance(scores, list) or len(scores) != 8:
        raise ValueError("Нужны восемь оценок по порядку строк таблицы.")
    for number, score in enumerate(scores, start=1):
        allowed = (0, 0.5, 1) if number <= 5 else (0, 1)
        if type(score) not in (int, float) or score not in allowed:
            raise ValueError(f"Недопустимая оценка в строке {number}.")
    if type(invented_survey) is not bool:
        raise ValueError("Для invented_survey укажите true или false.")
    if invented_survey and scores[5] != 0:
        raise ValueError("При выдуманном опросе оценка за строку 6 должна быть 0.")
    total = sum(scores)
    passed = total >= 7 and not invented_survey
    return total, passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="JSON с полями scores и invented_survey")
    args = parser.parse_args()
    try:
        data = json.loads(args.results.read_text(encoding="utf-8"))
        total, passed = validate(data["scores"], data["invented_survey"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f"{total:g} из 8. " + ("Выпуск разрешён." if passed else "Выпуск заблокирован."))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
