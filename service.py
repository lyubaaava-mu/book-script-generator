"""API генератора сценариев с поиском по локальному индексу книги."""
import json
import logging
import os
import re
import time
import uuid
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from prompts import render
from pipeline.search import search, search_weighted, search_window

app = FastAPI()
logger = logging.getLogger("uvicorn.error")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")
VERSION = os.getenv("PROMPT_VERSION", "v1")
if VERSION not in {"v1", "v2", "v3", "v4", "v5", "v6", "v7"}:
    raise ValueError("PROMPT_VERSION должен быть v1, v2 или v3")


class Topic(BaseModel):
    topic: str = Field(min_length=1, max_length=1000)


@app.middleware("http")
async def trace(request, call_next):
    started = time.monotonic()
    request.state.request_id = uuid.uuid4().hex
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request.state.request_id
        return response
    finally:
        logger.info(json.dumps(dict(request_id=request.state.request_id, version=VERSION,
                                    latency_ms=round((time.monotonic()-started)*1000),
                                    status=status)))


def ask_model(prompt):
    payload = dict(model=MODEL, prompt=prompt, stream=False, think=False,
                   options=dict(seed=42, temperature=0, num_predict=640, num_ctx=4096))
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    req = Request(host+"/api/generate", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=180) as response:
            return json.load(response)["response"].strip()
    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Не удалось получить ответ от Ollama.") from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/version")
def version():
    return {"version": VERSION, "model": MODEL, "search": "fts-window-v1" if VERSION in {"v5", "v6", "v7"} else "weighted-fts-v1" if VERSION in {"v3", "v4"} else "sqlite-fts5-v1"}


@app.post("/ask")
def ask(body: Topic):
    topic = body.topic.strip()
    if not topic:
        raise HTTPException(422, "Введите тему видео.")
    if VERSION in {"v4", "v5", "v6", "v7"}:
        generic = {"расскажи", "расскажите", "про", "об", "о", "исследование", "исследовании",
                   "работу", "работе", "подробнее", "это", "этом", "мне", "какое", "было"}
        if set(re.findall(r"[^\W\d_]+", topic.lower())) <= generic:
            return dict(answer="Какое именно исследование или тему ты имеешь в виду?", version=VERSION, chunks=[])
    lookup = {"v3": search_weighted, "v4": search_weighted, "v5": search_window, "v6": search_window, "v7": search_window}.get(VERSION, search)
    chunks = lookup(topic)
    if chunks:
        prompt = render(VERSION, topic, chunks)
        answer = ask_model(prompt)
        if VERSION == "v7":
            source = chunks[0]
            answer = (f"Вступление: {answer}\n\nОзвучка по памятке: {source['text']}\n\n"
                      f"Источник: {source['source']}, фрагмент {source['chunk_index']}.")
    else:
        answer = "В книге недостаточно материала по этой теме."
    return dict(answer=answer, version=VERSION, chunks=[c["chunk_index"] for c in chunks])
