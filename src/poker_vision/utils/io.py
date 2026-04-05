import json
from pathlib import Path
from typing import Any, Dict


# 以 UTF-8 编码读取 JSON 文件。
def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# 递归合并两个字典，后者覆盖前者同名字段。
def deep_merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge_dict(merged[key], value)
        else:
            merged[key] = value
    return merged
