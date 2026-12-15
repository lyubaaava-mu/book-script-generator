"""Локальный полнотекстовый поиск по подготовленным фрагментам книги."""
import argparse
import json
import math
import re
import sqlite3
import tempfile
from pathlib import Path

DATABASE = Path(".local/search.sqlite3")
STOP_WORDS = set("почему как что когда где автор почему многим про для это том под над она оно они чем словам виду имеет".split())


def build(chunks, database=DATABASE):
    database.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=database.parent) as folder:
        path = Path(folder) / "index.sqlite3"
        db = sqlite3.connect(path)
        try:
            db.execute("CREATE VIRTUAL TABLE passages USING fts5(text, source UNINDEXED, section UNINDEXED, chunk_index UNINDEXED)")
            with chunks.open(encoding="utf-8") as stream:
                if chunks.suffix.lower() == ".txt":
                    paragraphs = [p.strip() for p in stream.read().split("\n\n") if p.strip()]
                    records = (dict(text=p, source=chunks.name, section=str(i), chunk_index=i)
                               for i, p in enumerate(paragraphs))
                else:
                    records = (json.loads(line) for line in stream)
                db.executemany("INSERT INTO passages VALUES (:text,:source,:section,:chunk_index)", records)
            db.commit()
        finally:
            db.close()
        path.replace(database)


def search(topic, limit=5, database=DATABASE):
    terms = [w[:5] for w in re.findall(r"[^\W\d_]+", topic.lower()) if len(w) >= 3 and w not in STOP_WORDS]
    if not terms:
        return []
    query = " OR ".join(f'"{word}"*' for word in dict.fromkeys(terms))
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        rows = db.execute("SELECT text, source, section, chunk_index FROM passages WHERE passages MATCH ? ORDER BY rank, rowid LIMIT ?", (query, limit))
        return [dict(row) for row in rows]
    finally:
        db.close()


def search_weighted(topic, limit=5, database=DATABASE):
    """Ранжирует фрагменты по покрытию запроса с повышенным весом редких слов."""
    stop = STOP_WORDS | {"кто", "этом", "этих", "пишет", "объяснение", "привычное", "расскажи"}
    stems = {w[:5] for w in re.findall(r"[^\W\d_]+", topic.lower())
             if len(w) >= 3 and w not in stop}
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", topic))
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        count = connection.execute("SELECT count(*) FROM passages").fetchone()[0]
        scores = {}
        for stem in sorted(stems):
            ids = connection.execute("SELECT rowid FROM passages WHERE passages MATCH ?",
                                     (f'"{stem}"*',)).fetchall()
            if not ids:
                continue
            weight = math.log1p(count / len(ids)) ** 2
            for row in ids:
                scores[row[0]] = scores.get(row[0], 0) + weight
        results = []
        for rid in sorted(scores, key=lambda i: (-scores[i], i)):
            row = connection.execute("SELECT text, source, section, chunk_index FROM passages WHERE rowid=?", (rid,)).fetchone()
            if years and not all(year in row["text"] for year in years):
                continue
            results.append(dict(row))
            if len(results) == limit:
                break
        return results
    finally:
        connection.close()


def search_window(topic, database=DATABASE):
    """Возвращает лучший результат и продолжение того же раздела."""
    best = search_weighted(topic, limit=1, database=database)
    if not best:
        return []
    first = best[0]
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        following = db.execute("SELECT text, source, section, chunk_index FROM passages WHERE chunk_index=? AND section=?",
                               (first["chunk_index"] + 1, first["section"])).fetchone()
        return best + ([dict(following)] if following else [])
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--topic")
    args = parser.parse_args()
    if args.index:
        build(args.index)
    if args.topic:
        for item in search(args.topic):
            print(f"{item['section']} · фрагмент {item['chunk_index']}")
