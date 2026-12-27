"""Reading of the cirrussearch dump (ES bulk format)."""
import bz2
import json
import sys
from pathlib import Path
from typing import Iterator


def shard_paths(dump_dir: Path) -> list[Path]:
    return sorted(dump_dir.glob("*.json.bz2"))


def iter_docs(dump_dir: Path, progress: bool = True) -> Iterator[dict]:
    """Yield only content pages (namespace 0) in order. The order is deterministic: by file name, then by line."""
    paths = shard_paths(dump_dir)
    if not paths:
        raise FileNotFoundError(f"no dump shards in {dump_dir}; run `wiki-guessur fetch` first")
    for i, path in enumerate(paths):
        if progress:
            print(f"  shard {i + 1}/{len(paths)}: {path.name}", file=sys.stderr)
        with bz2.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                doc = json.loads(line)
                if "page_id" not in doc:  # action line {"index": ...}
                    continue
                if doc.get("namespace") != 0:
                    continue
                yield doc


def normalize_title(t: str) -> str:
    """outgoing_link may be separated by underscores, so align it with the title notation."""
    return t.replace("_", " ")
