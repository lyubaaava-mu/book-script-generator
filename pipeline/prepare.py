"""Подготовка локальных фрагментов EPUB в порядке чтения глав."""

import argparse
import hashlib
import json
import posixpath
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET


def prepare(book, output):
    digest = hashlib.sha256(book.read_bytes()).hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"{digest}.jsonl"
    count = 0
    with zipfile.ZipFile(book) as archive:
        container = ET.fromstring(archive.read("META-INF/container.xml"))
        package = container.find(".//{*}rootfile").attrib["full-path"]
        root = ET.fromstring(archive.read(package))
        manifest = {item.attrib["id"]: item.attrib["href"] for item in root.findall("./{*}manifest/{*}item")}
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                for item in root.findall("./{*}spine/{*}itemref"):
                    href = unquote(manifest[item.attrib["idref"]].split("#")[0])
                    path = posixpath.normpath(posixpath.join(posixpath.dirname(package), href))
                    doc = ET.fromstring(archive.read(path))
                    body = doc.find(".//{*}body")
                    if body is None:
                        continue
                    text = " ".join(" ".join(body.itertext()).split())
                    for start in range(0, len(text), 700):
                        record = dict(chunk_index=count, section=href, source=book.name, text=text[start:start+800])
                        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                        count += 1
                        if start + 800 >= len(text):
                            break
                if not count:
                    raise ValueError("В книге не найден текст")
                stream.flush()
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
    return count, target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".local/chunks"))
    args = parser.parse_args()
    count, target = prepare(args.book, args.output)
    print(f"Фрагментов: {count}. Файл: {target}")
