from functools import lru_cache
from pathlib import Path


SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


@lru_cache(maxsize=32)
def load_queries(filename):
    path = SQL_DIR / filename
    queries = {}
    current_name = None
    current_lines = []

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("-- name:"):
            if current_name:
                queries[current_name] = "\n".join(current_lines).strip()
            current_name = line.split(":", 1)[1].strip()
            current_lines = []
            continue
        if current_name:
            current_lines.append(line)

    if current_name:
        queries[current_name] = "\n".join(current_lines).strip()

    return queries


def get_query(filename, name):
    try:
        return load_queries(filename)[name]
    except KeyError as exc:
        raise KeyError(f"SQL query '{name}' not found in {filename}") from exc

