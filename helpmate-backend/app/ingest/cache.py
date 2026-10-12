from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict


def load_cache(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"sources": {}}
    data.setdefault("sources", {})
    return data


def save_cache(path: Path, data: Dict[str, Any]) -> None:
    """Write atomically so a crash mid-write never leaves a half-written cache."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
