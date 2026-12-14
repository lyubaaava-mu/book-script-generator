def group_by_source(chunks: list[dict]) -> dict[str, list[dict]]:
    """Группирует чанки по книге-источнику"""
    grouped: dict[str, list[dict]] = {}
    for ch in chunks:
        grouped.setdefault(ch["source"], []).append(ch)
    return grouped
