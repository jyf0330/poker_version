from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from poker_vision.recognizers.cards import recognize_board_cards, recognize_hero_cards
from poker_vision.recognizers.chips import recognize_chips
from poker_vision.schema import HeroState, PlayerState, TableState
from poker_vision.utils.image import crop_box, load_image
from poker_vision.utils.io import deep_merge_dict, load_json


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LAYOUT_INDEX_PATH = PROJECT_ROOT / "configs" / "tables" / "layout_index.json"
DEBUG_ROOT = PROJECT_ROOT / "samples" / "debug"


def parse_image(image_path: Path, layout_path: Path | None, layout_name: str = "default_8max") -> str:
    image_path = image_path.resolve()
    resolved_layout = resolve_layout_path(layout_path, layout_name)
    layout = load_layout(resolved_layout)
    image = load_image(image_path)

    validate_image_size(image.size, layout)
    debug_dir = DEBUG_ROOT / image_path.stem / layout["layout_name"]
    crops = export_debug_crops(image, layout, debug_dir)

    state = build_table_state(layout, image_path, resolved_layout, crops, image=image)
    return state.model_dump_json(indent=2)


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


def load_layout(layout_path: Path) -> Dict[str, Any]:
    layout = load_json(layout_path)
    parent_name = layout.get("inherits")
    if parent_name:
        parent_path = resolve_layout_path(None, parent_name)
        parent_layout = load_layout(parent_path)
        layout = deep_merge_dict(parent_layout, layout)
    return layout


def validate_image_size(size: tuple[int, int], layout: Dict[str, Any]) -> None:
    expected = layout.get("image_size")
    if not expected:
        return
    width, height = size
    if width != expected.get("width") or height != expected.get("height"):
        raise ValueError(
            f"Image size mismatch: got {width}x{height}, "
            f"expected {expected.get('width')}x{expected.get('height')}"
        )


def export_debug_crops(image, layout: Dict[str, Any], debug_dir: Path) -> Dict[str, Any]:
    debug_dir.mkdir(parents=True, exist_ok=True)
    regions = layout.get("regions", {})
    seats = layout.get("seats", [])

    result = {
        "regions": export_named_regions(image, regions, debug_dir / "regions"),
        "seats": export_seat_regions(image, seats, debug_dir / "seats"),
    }
    return result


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


def export_seat_regions(image, seats: List[Dict[str, Any]], output_dir: Path) -> List[Dict[str, Any]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results: List[Dict[str, Any]] = []
    for seat in seats:
        seat_id = seat.get("seat", len(results))
        seat_dir = output_dir / f"seat_{seat_id}"
        seat_dir.mkdir(parents=True, exist_ok=True)
        seat_result: Dict[str, Any] = {"seat": seat_id}
        for field in ("avatar", "chips", "bet", "dealer", "status", "empty_marker"):
            spec = seat.get(field)
            if is_box(spec):
                seat_result[field] = save_region_crop(image, spec, seat_dir / f"{field}.png")
            else:
                seat_result[field] = None
        results.append(seat_result)
    return results


def save_region_crop(image, box: Dict[str, Any], output_path: Path) -> str:
    crop = crop_box(image, box)
    crop.save(output_path)
    return str(output_path)


def is_box(value: Any) -> bool:
    return isinstance(value, dict) and {"x", "y", "w", "h"}.issubset(value.keys())


def build_table_state(
    layout: Dict[str, Any],
    image_path: Path,
    layout_path: Path,
    crops: Dict[str, Any],
    image=None,
) -> TableState:
    hero_config = layout.get("hero", {})
    template_set = layout.get("template_set") or layout.get("layout_name", "default_8max")
    card_result = (
        recognize_hero_cards(
            image,
            layout,
            DEBUG_ROOT / image_path.stem / layout["layout_name"] / "recognized_cards",
        )
        if image is not None
        else {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}
    )
    board_result = (
        recognize_board_cards(
            image,
            layout,
            DEBUG_ROOT / image_path.stem / layout["layout_name"] / "recognized_board",
        )
        if image is not None
        else {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}
    )
    hero = HeroState(
        seat=hero_config.get("seat", 0),
        name=hero_config.get("name", "hero"),
        position=hero_config.get("position", ""),
        status=hero_config.get("status", "unknown"),
        cards=card_result["cards"],
        meta={
            "crop_paths": crops["regions"].get("hero_cards", []),
            "group_crop": crops["regions"].get("hero_cards_group"),
            "matches": card_result["matches"],
            "template_set": card_result.get("template_set"),
            "template_count": card_result.get("template_count"),
        },
    )

    players = []
    for index, seat in enumerate(layout.get("seats", [])):
        chips_result = (
            recognize_chips(
                image,
                seat,
                template_set,
                DEBUG_ROOT / image_path.stem / layout["layout_name"] / "recognized_digits" / f"seat_{seat.get('seat', index)}",
            )
            if image is not None
            else {"value": None, "digits": [], "matches": [], "template_count": 0}
        )
        player = PlayerState(
            seat=seat.get("seat", index),
            name=seat.get("name", ""),
            chips=chips_result["value"],
            position=seat.get("position", ""),
            status=seat.get("default_status", "unknown"),
            meta={
                "crop_paths": crops["seats"][index],
                "chip_digits": chips_result["digits"],
                "chip_matches": chips_result["matches"],
                "digit_template_count": chips_result["template_count"],
                "ocr_text": chips_result["ocr_text"],
                "ocr_confidence": chips_result["ocr_confidence"],
                "ocr_value": chips_result["ocr_value"],
            },
        )
        players.append(player)

    hero_player = next((player for player in players if player.seat == hero.seat), None)
    if hero_player is not None:
        hero.chips = hero_player.chips

    if not any(player.seat == hero.seat for player in players):
        players.insert(
            0,
            PlayerState(
                seat=hero.seat,
                name=hero.name,
                position=hero.position,
                status=hero.status,
                meta={"source": "hero_fallback"},
            ),
        )

    table = TableState(
        stage=infer_stage(layout, board_count=len(board_result["cards"]), hero_cards=hero.cards),
        board=board_result["cards"],
        pot=None,
        current_bet=None,
        action_on=layout.get("defaults", {}).get("action_on"),
        hero=hero,
        players=players,
        meta={
            "image": str(image_path),
            "layout_name": layout.get("layout_name", ""),
            "layout_path": str(layout_path),
            "debug_dir": str((DEBUG_ROOT / image_path.stem / layout["layout_name"]).resolve()),
            "exported_regions": summarize_crops(crops),
            "board_matches": board_result["matches"],
        },
    )
    return table


def infer_stage(layout: Dict[str, Any], board_count: int, hero_cards: List[str]) -> str:
    if board_count == 0 and hero_cards:
        return "preflop"
    if board_count == 3:
        return "flop"
    if board_count == 4:
        return "turn"
    if board_count == 5:
        return "river"
    return layout.get("defaults", {}).get("stage", "unknown")


def summarize_crops(crops: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "regions": {
            key: summarize_region_value(value)
            for key, value in crops.get("regions", {}).items()
        },
        "seat_count": len(crops.get("seats", [])),
    }


def summarize_region_value(value: Any) -> Any:
    if isinstance(value, list):
        return len(value)
    if isinstance(value, str):
        return True
    return value
