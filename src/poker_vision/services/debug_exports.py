from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from poker_vision.utils.image import crop_box


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEBUG_ROOT = PROJECT_ROOT / "samples" / "debug"


# 按布局批量导出命名区域和座位区域的调试裁图。
def export_debug_crops(image, layout: Dict[str, Any], debug_dir: Path) -> Dict[str, Any]:
    debug_dir.mkdir(parents=True, exist_ok=True)
    regions = layout.get("regions", {})
    seats = layout.get("seats", [])

    return {
        "regions": export_named_regions(image, regions, debug_dir / "regions"),
        "seats": export_seat_regions(image, seats, debug_dir / "seats"),
    }


# 导出布局中定义的通用区域裁图。
def export_named_regions(image, regions: Dict[str, Any], output_dir: Path) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    result: Dict[str, Any] = {}
    for name, spec in regions.items():
        if spec is None:
            result[name] = None
            continue
        if isinstance(spec, list):
            result[name] = [
                save_region_crop(image, item, output_dir / f"{name}_{index}.png")
                for index, item in enumerate(spec)
                if is_box(item)
            ]
        elif is_box(spec):
            result[name] = save_region_crop(image, spec, output_dir / f"{name}.png")
        else:
            result[name] = spec
    return result


# 导出每个座位中所有矩形字段的裁图，方便后续调试和扩展。
def export_seat_regions(image, seats: List[Dict[str, Any]], output_dir: Path) -> List[Dict[str, Any]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results: List[Dict[str, Any]] = []
    for seat in seats:
        seat_id = seat.get("seat", len(results))
        seat_dir = output_dir / f"seat_{seat_id}"
        seat_dir.mkdir(parents=True, exist_ok=True)
        seat_result: Dict[str, Any] = {"seat": seat_id}
        for field, spec in seat.items():
            if field == "seat":
                continue
            if is_box(spec):
                seat_result[field] = save_region_crop(image, spec, seat_dir / f"{field}.png")
            elif isinstance(spec, list):
                seat_result[field] = [
                    save_region_crop(image, item, seat_dir / f"{field}_{index}.png")
                    for index, item in enumerate(spec)
                    if is_box(item)
                ]
            else:
                seat_result[field] = None
        results.append(seat_result)
    return results


# 裁切指定区域并保存到调试目录，返回保存路径。
def save_region_crop(image, box: Dict[str, Any], output_path: Path) -> str:
    crop = crop_box(image, box)
    crop.save(output_path)
    return str(output_path)


# 判断一个对象是否符合矩形裁剪框格式。
def is_box(value: Any) -> bool:
    return isinstance(value, dict) and {"x", "y", "w", "h"}.issubset(value.keys())


# 把详细裁图结果压缩成适合写入元数据的摘要。
def summarize_crops(crops: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "regions": {
            key: summarize_region_value(value)
            for key, value in crops.get("regions", {}).items()
        },
        "seat_count": len(crops.get("seats", [])),
    }


# 把区域裁图结果转换成摘要值。
def summarize_region_value(value: Any) -> Any:
    if isinstance(value, list):
        return len(value)
    if isinstance(value, str):
        return True
    return value
