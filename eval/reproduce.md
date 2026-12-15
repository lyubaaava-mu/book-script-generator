# Проверка проекта после клонирования

Склонируйте репозиторий командой `git clone https://github.com/lyubaaava-mu/book-script-generator.git`, перейдите в `book-script-generator`. Для команд ниже нужен Python 3.13 и терминал macOS/Linux.

```bash
python3.13 -m venv .local/service
source .local/service/bin/activate
python -m pip install -r requirements-service.txt
python -m unittest discover -s tests
python pipeline/search.py --index books/video-workshop.txt --topic "Как проверить звук перед интервью?"
```

Для запуска на учебном индексе выполните `ollama pull qwen3:8b`, затем `PROMPT_VERSION=v7 python -m uvicorn service:app --port 8000`. На http://127.0.0.1:8000/docs откройте POST /ask и введите тему «Как проверить звук перед интервью?».

Полная памятка для проверочного эксперимента находится в books/video-workshop.txt. Он позволяет запустить сервис без личной копии книги. Для повторения эксперимента по «Невидимым женщинам» нужен EPUB с хешем из паспорта. Подготовьте его по README либо повторите проверку качества по сохранённым реальным ответам в artifacts/. Индексы содержат текст книги, поэтому хранятся локально.

## MLflow

Создайте отдельное чистое окружение Python, установите зависимости из requirements-tracking.txt и выполните из корня проекта:

```bash
python -m pipeline.track v1 --dataset workshop
python -m pipeline.track v6 --dataset workshop
python -m pipeline.track v7 --dataset workshop
```

Каждая команда создаёт новый run, сохраняет оценки, ответы, версии, шаблон инструкции и регистрирует его в Prompt Registry. Повтор добавляет новую версию в реестр. URI локальной базы — sqlite:///<абсолютный-путь-к-проекту>/.local/mlflow.db. Для просмотра из Python используйте mlflow.MlflowClient(tracking_uri=...) и get_run по выданному ID. Исходные ID преподаватель найдёт в artifacts/workshop/*-mlflow.json, при повторе MLflow выдаст новые. Для новой трассы запустите сервис и выполните `python -m pipeline.observe --dataset workshop --url http://127.0.0.1:8000`.

## Airflow

DAG использует сохранённые ответы, потому что оценка сценариев выполняется человеком. Шаг prepare сверяет вопросы и контрольные суммы, evaluate считает метрику, validate проверяет порог, publish атомарно записывает JSON с версией для запуска. Части обработки текста и получения новых ответов описаны в README. Docker Desktop должен работать.

```bash
mkdir -p .local/release
docker run -d --name book-release-lab -v "$PWD:/work:ro" -v "$PWD/.local/release:/release" -e AIRFLOW__CORE__DAGS_FOLDER=/work/dags -e AIRFLOW__CORE__LOAD_EXAMPLES=False -e BOOK_RELEASE_FILE=/release/current.json --entrypoint bash apache/airflow:2.10.5-python3.11 -c 'airflow db migrate && sleep infinity'
docker exec book-release-lab airflow dags test -c '{"version":"v1","dataset":"workshop"}' book_release 2026-12-10
docker exec book-release-lab airflow dags test -c '{"version":"v7","dataset":"workshop"}' book_release 2026-12-11
docker exec book-release-lab airflow dags test -c '{"version":"v7","dataset":"workshop"}' book_release 2026-12-12
```

Для диагностики смотрите задачу validate и баллы в artifacts/workshop/*-grades.json. Сервис можно запустить с опубликованной версией командой:

```bash
PROMPT_VERSION="$(python -c 'import json;print(json.load(open(".local/release/current.json"))["version"])')" python -m uvicorn service:app --port 8000
```

## Эксплуатация

Оператор указывает ID запроса и сверяет его с безопасным журналом: статус, версия и время в миллисекундах. Текст книги и запрос клиента в журнал не включаются. Предел ввода — 1000 символов. При ошибке связи с Ollama сервис отвечает 503. При пустом запросе — 422. Подтверждённая выдумка о содержании источника или падение результата ниже 7/8 при повторе проверок блокирует выпуск. Для обратной связи блогер может передать ID и отметить спорный тезис, после чего редактор сверяет тезис с книгой и повторяет набор.

При росте ошибок 503 сначала проверьте Ollama и список установленных моделей. Для отката остановите контейнер текущего выпуска и повторите команду docker run из README с прежними тегом и PROMPT_VERSION. Проверьте /health, /version и отправьте один запрос к /ask. По отчёту о качестве отдельно определите, пригодна ли резервная версия для пользователей.

CI выполняет тесты без Ollama и GPU. Фактические результаты проверки в GitHub Actions появятся после отправки коммита на GitHub.
