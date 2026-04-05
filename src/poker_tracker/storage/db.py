from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any


# 从 JSON 文件读取结构化数据。
def load_json_file(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# 把结构化数据写入 JSON 文件。
def save_json_file(path: Path, payload: Any, indent: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serializable = asdict(payload) if is_dataclass(payload) else payload
    path.write_text(
        json.dumps(serializable, indent=indent, ensure_ascii=False),
        encoding="utf-8",
    )


# 把单帧快照保存成 JSON 文件。
def save_snapshot(path: Path, snapshot: Any, indent: int = 2) -> None:
    save_json_file(path=path, payload=snapshot, indent=indent)


# 以 JSONL 形式追加一条记录，适合持续追踪多帧结果。
def append_jsonl_record(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serializable = asdict(payload) if is_dataclass(payload) else payload
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(serializable, ensure_ascii=False) + "\n")
