from pathlib import Path

from poker_vision.parser import load_layout, parse_image, resolve_layout_path


def test_resolve_layout_by_name() -> None:
    path = resolve_layout_path(None, "default_8max")
    assert path.name == "default_8max.json"


def test_load_layout_supports_inheritance() -> None:
    path = resolve_layout_path(None, "app_variant_a_8max")
    layout = load_layout(path)
    assert layout["layout_name"] == "app_variant_a_8max"
    assert "hero_cards" in layout["regions"]


def test_parse_image_returns_json() -> None:
    raw = parse_image(Path("D:/MyProject/images.jpg"), None, "default_8max")
    assert '"layout_name": "default_8max"' in raw
    assert '"players"' in raw
