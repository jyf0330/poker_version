from pathlib import Path
import json


def test_default_layout_exists() -> None:
    path = Path("configs/tables/default_8max.json")
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["layout_name"] == "default_8max"
