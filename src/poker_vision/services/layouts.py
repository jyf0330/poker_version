from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from poker_vision.utils.io import deep_merge_dict, load_json


PROJECT_ROOT = Path(__file__).resolve().parents[3]
LAYOUT_INDEX_PATH = PROJECT_ROOT / "configs" / "tables" / "layout_index.json"
DEFAULT_LAYOUT_NAME = str(load_json(LAYOUT_INDEX_PATH).get("default", "default_8max"))


# 优先使用显式路径，否则按布局名称解析配置文件路径。
def resolve_layout_path(layout_path: Path | None, layout_name: str) -> Path:
    if layout_path is not None:
        return layout_path.resolve()

    index = load_json(LAYOUT_INDEX_PATH)
    for entry in index.get("layouts", []):
        if entry.get("name") == layout_name:
            return (PROJECT_ROOT / entry["path"]).resolve()

    default_name = index.get("default")
    if layout_name == default_name:
        return (PROJECT_ROOT / "configs" / "tables" / f"{layout_name}.json").resolve()

    raise FileNotFoundError(f"Unknown layout name: {layout_name}")


# 加载布局配置，并递归合并继承的父布局。
def load_layout(
    layout_path: Path,
    image_size: tuple[int, int] | None = None,
) -> Dict[str, Any]:
    layout = load_json(layout_path)
    parent_name = layout.get("inherits")
    if parent_name:
        parent_path = resolve_layout_path(None, parent_name)
        parent_layout = load_layout(parent_path)
        layout = deep_merge_dict(parent_layout, layout)

    if image_size is None:
        return layout
    return resolve_layout_boxes(layout, image_size)


# 校验截图尺寸是否与布局配置要求一致。
def validate_image_size(size: tuple[int, int], layout: Dict[str, Any]) -> None:
    expected = layout.get("image_size")
    width, height = size
    if expected and (
        width != expected.get("width") or height != expected.get("height")
    ):
        raise ValueError(
            f"Image size mismatch: got {width}x{height}, "
            f"expected {expected.get('width')}x{expected.get('height')}"
        )

    bounds = layout.get("image_bounds")
    if not bounds:
        return

    min_width = int(bounds.get("min_width", 0))
    max_width = int(bounds.get("max_width", width))
    min_height = int(bounds.get("min_height", 0))
    max_height = int(bounds.get("max_height", height))
    if not (min_width <= width <= max_width and min_height <= height <= max_height):
        raise ValueError(
            f"Image size out of bounds: got {width}x{height}, "
            f"expected width {min_width}-{max_width}, height {min_height}-{max_height}"
        )


# 把布局中的锚点相对坐标统一转换成绝对像素坐标。
def resolve_layout_boxes(
    layout: Dict[str, Any],
    image_size: tuple[int, int] | None = None,
) -> Dict[str, Any]:
    anchors = layout.get("anchors", {})
    resolved_anchors = {
        name: _resolve_anchor(anchor, image_size)
        for name, anchor in anchors.items()
    }
    resolved = _resolve_value(layout, resolved_anchors)
    if isinstance(resolved, dict):
        return resolved
    return layout


# 递归遍历布局值，并把其中的锚点框解析成普通矩形框。
def _resolve_value(value: Any, anchors: Dict[str, Dict[str, Any]]) -> Any:
    if isinstance(value, list):
        return [_resolve_value(item, anchors) for item in value]

    if isinstance(value, dict):
        if _is_anchor_box(value):
            return _resolve_anchor_box(value, anchors)
        if _is_absolute_box(value):
            return dict(value)
        return {key: _resolve_value(item, anchors) for key, item in value.items()}

    return value


# 判断一个字典是否已经是绝对坐标矩形框。
def _is_absolute_box(value: Dict[str, Any]) -> bool:
    return {"x", "y", "w", "h"}.issubset(value.keys())


# 判断一个字典是否是基于锚点定义的相对坐标矩形框。
def _is_anchor_box(value: Dict[str, Any]) -> bool:
    return {"anchor", "dx", "dy", "w", "h"}.issubset(value.keys())


# 根据锚点坐标和偏移量计算出最终的绝对矩形框。
def _resolve_anchor_box(value: Dict[str, Any], anchors: Dict[str, Dict[str, Any]]) -> Dict[str, int]:
    anchor_name = str(value["anchor"])
    anchor = anchors.get(anchor_name)
    if not anchor:
        raise KeyError(f"Unknown anchor: {anchor_name}")

    return {
        "x": int(anchor["x"]) + int(value["dx"]),
        "y": int(anchor["y"]) + int(value["dy"]),
        "w": int(value["w"]),
        "h": int(value["h"]),
    }


# 把锚点定义统一解析成绝对像素坐标。
def _resolve_anchor(
    anchor: Dict[str, Any],
    image_size: tuple[int, int] | None,
) -> Dict[str, int]:
    if {"x", "y"}.issubset(anchor.keys()):
        return {"x": int(anchor["x"]), "y": int(anchor["y"])}

    if anchor.get("mode") != "relative":
        raise ValueError(f"Unsupported anchor definition: {anchor}")

    if image_size is None:
        raise ValueError("Relative anchor requires image size")

    width, height = image_size
    x_ratio = float(anchor.get("x_ratio", 0.0))
    y_ratio = float(anchor.get("y_ratio", 0.0))
    x_offset = int(anchor.get("x_offset", 0))
    y_offset = int(anchor.get("y_offset", 0))
    return {
        "x": int(round(width * x_ratio)) + x_offset,
        "y": int(round(height * y_ratio)) + y_offset,
    }
