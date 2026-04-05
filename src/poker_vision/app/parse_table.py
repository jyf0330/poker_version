from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

from poker_vision.domain.models import HeroState, PlayerState, TableState
from poker_vision.recognizers.cards import recognize_board_cards, recognize_hero_cards
from poker_vision.recognizers.chips import (
    recognize_chips,
    recognize_numeric_region,
    recognize_scene_texts_from_path,
    recognize_text_region,
)
from poker_vision.recognizers.status import infer_player_status, normalize_player_name
from poker_vision.services.debug_exports import DEBUG_ROOT, export_debug_crops, summarize_crops
from poker_vision.services.layouts import (
    DEFAULT_LAYOUT_NAME,
    load_layout,
    resolve_layout_path,
    validate_image_size,
)
from poker_vision.utils.image import load_image


# 按指定布局解析整张截图，并返回最终 JSON 字符串。
def parse_image(
    image_path: Path,
    layout_path: Path | None,
    layout_name: str = DEFAULT_LAYOUT_NAME,
) -> str:
    image_path = image_path.resolve()
    resolved_layout = resolve_layout_path(layout_path, layout_name)
    image = load_image(image_path)
    raw_layout = load_layout(resolved_layout)

    validate_image_size(image.size, raw_layout)
    layout = load_layout(resolved_layout, image.size)
    debug_dir = debug_dir_for(image_path, layout)
    crops = (
        export_debug_crops(image, layout, debug_dir)
        if should_export_debug_crops()
        else empty_crops(layout)
    )

    state = build_table_state(layout, image_path, resolved_layout, crops, image=image)
    return state.model_dump_json(indent=2)


# 把识别结果、裁图信息和布局配置组装成统一的桌面状态对象。
def build_table_state(
    layout: Dict[str, Any],
    image_path: Path,
    layout_path: Path,
    crops: Dict[str, Any],
    image=None,
) -> TableState:
    hero_config = layout.get("hero", {})
    template_set = layout.get("template_set") or layout.get("layout_name", "default_8max")
    debug_dir = debug_dir_for(image_path, layout)
    scene_texts = (
        recognize_scene_texts_from_path(image_path)
        if image is not None
        else []
    )

    card_result = (
        recognize_hero_cards(
            image,
            layout,
            None,
        )
        if image is not None
        else {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}
    )
    board_result = (
        recognize_board_cards(
            image,
            layout,
            None,
        )
        if image is not None
        else {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}
    )
    pot_result = infer_numeric_region_from_scene(
        scene_texts,
        layout.get("regions", {}).get("pot_search") or layout.get("regions", {}).get("pot"),
        min_digits=3,
    )
    if pot_result["value"] is None:
        pot_result = (
            recognize_numeric_region(
                image,
                layout.get("regions", {}).get("pot"),
                search_box=layout.get("regions", {}).get("pot_search"),
                debug_dir=None,
                min_digits=3,
            )
            if image is not None
            else {"value": None, "raw_text": None, "confidence": None}
        )

    current_bet_result = infer_numeric_region_from_scene(
        scene_texts,
        layout.get("regions", {}).get("current_bet_search") or layout.get("regions", {}).get("current_bet"),
        min_digits=2,
    )
    if current_bet_result["value"] is None:
        current_bet_result = (
            recognize_numeric_region(
                image,
                layout.get("regions", {}).get("current_bet"),
                search_box=layout.get("regions", {}).get("current_bet_search"),
                debug_dir=None,
                min_digits=2,
            )
            if image is not None
            else {"value": None, "raw_text": None, "confidence": None}
        )
    pot_result, current_bet_result = normalize_center_numbers(pot_result, current_bet_result)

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
        seat_id = seat.get("seat", index)
        seat_debug_dir = debug_dir / "recognized_seats" / f"seat_{seat_id}"
        scene_chips_value = infer_player_chips_from_scene(scene_texts, seat)
        if scene_chips_value is None and image is not None:
            chips_result = recognize_chips(
                image,
                seat,
                template_set,
                seat_debug_dir / "chips",
            )
        else:
            chips_result = {
                "value": scene_chips_value,
                "digits": list(str(scene_chips_value)) if scene_chips_value is not None else [],
                "matches": [],
                "template_count": 0,
                "ocr_text": str(scene_chips_value) if scene_chips_value is not None else None,
                "ocr_confidence": 1.0 if scene_chips_value is not None else None,
                "ocr_value": scene_chips_value,
            }

        scene_bet_value = infer_player_bet_from_scene(scene_texts, seat)
        if scene_bet_value is None and image is not None:
            bet_result = recognize_numeric_region(
                image,
                seat.get("bet"),
                search_box=seat.get("bet_search"),
                debug_dir=None,
                min_digits=1,
            )
        else:
            bet_result = {
                "value": scene_bet_value,
                "raw_text": str(scene_bet_value) if scene_bet_value is not None else None,
                "confidence": 1.0 if scene_bet_value is not None else None,
            }
        name_result = (
            {"text": None, "confidence": None}
        )
        scene_status_text = infer_player_status_text_from_scene(scene_texts, seat)
        status_result = (
            recognize_text_region(
                image,
                seat.get("status"),
                debug_dir=None,
            )
            if image is not None and scene_status_text is None
            else {"text": None, "confidence": None}
        )
        chips_value = chips_result["value"] if chips_result["value"] is not None else scene_chips_value
        bet_value = normalize_player_bet(
            seat_id=seat_id,
            scene_status_text=scene_status_text,
            region_bet=bet_result["value"],
            scene_bet=scene_bet_value,
            chips_value=chips_value,
        )

        player = PlayerState(
            seat=seat_id,
            name=normalize_player_name(
                name_result["text"] or infer_player_name_from_scene(scene_texts, seat)
            ) or seat.get("name", ""),
            chips=chips_value,
            bet=bet_value,
            position=seat.get("position", ""),
            status=infer_player_status(
                status_result["text"] or scene_status_text,
                default_status=seat.get("default_status", "unknown"),
            ),
            meta={
                "crop_paths": crops["seats"][index],
                "chip_digits": chips_result["digits"],
                "chip_matches": chips_result["matches"],
                "digit_template_count": chips_result["template_count"],
                "ocr_text": chips_result["ocr_text"],
                "ocr_confidence": chips_result["ocr_confidence"],
                "ocr_value": chips_result["ocr_value"],
                "bet_text": bet_result["raw_text"],
                "bet_confidence": bet_result["confidence"],
                "name_text": name_result["text"],
                "name_confidence": name_result["confidence"],
                "status_text": status_result["text"] or scene_status_text,
                "status_confidence": status_result["confidence"],
            },
        )
        players.append(player)

    hero_player = next((player for player in players if player.seat == hero.seat), None)
    if hero_player is not None:
        hero.chips = hero_player.chips
        hero.bet = hero_player.bet
        hero.status = hero_player.status
        if hero_player.name:
            hero.name = hero_player.name
        if hero.cards and hero.status == "folded":
            hero.status = "active"
            hero_player.status = "active"

    action_on = infer_action_on_from_scene(scene_texts, layout)
    if action_on is None:
        action_on = next(
            (
                player.seat
                for player in players
                if str(player.meta.get("status_text") or "").lower().endswith("s")
            ),
            None,
        )
    if action_on is None:
        action_on = layout.get("defaults", {}).get("action_on")

    current_bet = max((player.bet or 0 for player in players), default=0) or current_bet_result["value"]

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

    return TableState(
        stage=infer_stage(layout, board_count=len(board_result["cards"]), hero_cards=hero.cards),
        board=board_result["cards"],
        pot=pot_result["value"],
        current_bet=current_bet,
        action_on=action_on,
        hero=hero,
        players=players,
        meta={
            "image": str(image_path),
            "layout_name": layout.get("layout_name", ""),
            "layout_path": str(layout_path),
            "debug_dir": str(debug_dir.resolve()),
            "exported_regions": summarize_crops(crops),
            "board_matches": board_result["matches"],
            "pot_text": pot_result["raw_text"],
            "pot_confidence": pot_result["confidence"],
            "current_bet_text": current_bet_result["raw_text"],
            "current_bet_confidence": current_bet_result["confidence"],
            "scene_text_count": len(scene_texts),
        },
    )


# 根据图片名和布局名计算当前解析任务的调试输出目录。
def debug_dir_for(image_path: Path, layout: Dict[str, Any]) -> Path:
    return DEBUG_ROOT / image_path.stem / layout["layout_name"]


# 读取环境变量，决定当前是否需要导出调试裁图。
def should_export_debug_crops() -> bool:
    return os.environ.get("POKER_VISION_EXPORT_DEBUG", "").strip() == "1"


# 在关闭调试裁图导出时，返回与原结构兼容的空结果。
def empty_crops(layout: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "regions": {},
        "seats": [{} for _ in layout.get("seats", [])],
    }


# 根据公共牌数量和 hero 手牌数量推断当前牌局阶段。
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


# 对底池和当前下注做轻量纠偏，处理上下两行 OCR 读反的情况。
def normalize_center_numbers(
    pot_result: Dict[str, Any],
    current_bet_result: Dict[str, Any],
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    pot_value = pot_result.get("value")
    current_bet_value = current_bet_result.get("value")
    if pot_value is None or current_bet_value is None:
        return pot_result, current_bet_result
    if pot_value < 1000 and current_bet_value >= 1000:
        return current_bet_result, pot_result
    return pot_result, current_bet_result


# 从整图 OCR 文本中提取某个中心数字区域的数值。
def infer_numeric_region_from_scene(
    scene_texts: List[Dict[str, Any]],
    box: Dict[str, Any] | None,
    min_digits: int,
) -> Dict[str, Any]:
    if not box:
        return {"value": None, "raw_text": None, "confidence": None}

    candidates = []
    for item in scene_texts:
        text = item.get("text") or ""
        if not text.isdigit() or len(text) < min_digits:
            continue
        if not (
            box["x"] - 18 <= item["cx"] <= box["x"] + box["w"] + 18
            and box["y"] - 18 <= item["cy"] <= box["y"] + box["h"] + 18
        ):
            continue
        candidates.append(item)

    if not candidates:
        return {"value": None, "raw_text": None, "confidence": None}

    box_center_x = box["x"] + box["w"] / 2
    box_center_y = box["y"] + box["h"] / 2
    best = min(
        candidates,
        key=lambda item: abs(item["cx"] - box_center_x) + abs(item["cy"] - box_center_y),
    )
    return {
        "value": int(best["text"]),
        "raw_text": str(best["text"]),
        "confidence": round(float(best["confidence"]), 4),
    }


# 从整图 OCR 结果中推断玩家名称。
def infer_player_name_from_scene(scene_texts: List[Dict[str, Any]], seat: Dict[str, Any]) -> str | None:
    avatar = seat.get("avatar")
    if not avatar:
        return None
    ax = avatar["x"] + avatar["w"] / 2
    ay = avatar["y"] + avatar["h"] / 2
    candidates = []
    for item in scene_texts:
        text = item.get("text") or ""
        if not text or any(char.isdigit() for char in text):
            continue
        if any(keyword in text for keyword in ("弃牌", "让牌", "加注", "跟注", "下注", "审核", "等待", "WePoker", "牌局", "保险")):
            continue
        if abs(item["cx"] - ax) > 95:
            continue
        if not (ay - 90 <= item["cy"] <= ay + 10):
            continue
        candidates.append(item)
    if not candidates:
        return None
    best = max(candidates, key=lambda item: (item["cy"], item["confidence"]))
    return str(best["text"])


# 从整图 OCR 结果中推断玩家状态文本。
def infer_player_status_text_from_scene(scene_texts: List[Dict[str, Any]], seat: Dict[str, Any]) -> str | None:
    avatar = seat.get("avatar")
    if not avatar:
        return None
    ax = avatar["x"] + avatar["w"] / 2
    ay = avatar["y"] + avatar["h"] / 2
    keywords = ("弃牌", "让牌", "加注", "跟注", "下注", "等待审核", "等待", "全下")
    candidates = []
    for item in scene_texts:
        text = item.get("text") or ""
        if not text:
            continue
        is_timer = text.lower().endswith("s")
        if not is_timer and not any(keyword in text for keyword in keywords):
            continue
        if abs(item["cx"] - ax) > 95:
            continue
        if not (ay - 65 <= item["cy"] <= ay + 35):
            continue
        candidates.append(item)
    if not candidates:
        return None
    best = max(candidates, key=lambda item: (item["confidence"], -abs(item["cx"] - ax)))
    return str(best["text"])


# 从整图 OCR 结果中兜底识别玩家筹码。
def infer_player_chips_from_scene(scene_texts: List[Dict[str, Any]], seat: Dict[str, Any]) -> int | None:
    avatar = seat.get("avatar")
    if not avatar:
        return None
    ax = avatar["x"] + avatar["w"] / 2
    ay = avatar["y"] + avatar["h"] / 2
    candidates = []
    for item in scene_texts:
        text = item.get("text") or ""
        if not text.isdigit():
            continue
        if len(text) < 3:
            continue
        if abs(item["cx"] - ax) > 90:
            continue
        if not (ay + 10 <= item["cy"] <= ay + 180):
            continue
        candidates.append(item)
    if not candidates:
        return None
    best = max(candidates, key=lambda item: (item["cy"], len(str(item["text"]))))
    return int(best["text"])


# 从整图 OCR 结果中识别玩家下注额。
def infer_player_bet_from_scene(scene_texts: List[Dict[str, Any]], seat: Dict[str, Any]) -> int | None:
    box = seat.get("bet_search") or seat.get("bet")
    if not box:
        return None
    candidates = []
    for item in scene_texts:
        text = item.get("text") or ""
        if not text.isdigit():
            continue
        if not (
            box["x"] - 12 <= item["cx"] <= box["x"] + box["w"] + 12
            and box["y"] - 12 <= item["cy"] <= box["y"] + box["h"] + 12
        ):
            continue
        candidates.append(item)
    if not candidates:
        return None
    box_center_x = box["x"] + box["w"] / 2
    box_center_y = box["y"] + box["h"] / 2
    best = min(
        candidates,
        key=lambda item: abs(item["cx"] - box_center_x) + abs(item["cy"] - box_center_y),
    )
    return int(best["text"])


# 根据倒计时文本推断当前轮到哪个座位行动。
def infer_action_on_from_scene(scene_texts: List[Dict[str, Any]], layout: Dict[str, Any]) -> int | None:
    timer_items = [item for item in scene_texts if str(item.get("text") or "").lower().endswith("s")]
    if not timer_items:
        return None
    timer = max(timer_items, key=lambda item: item["confidence"])
    best_seat = None
    best_distance = None
    for seat in layout.get("seats", []):
        avatar = seat.get("avatar")
        if not avatar:
            continue
        ax = avatar["x"] + avatar["w"] / 2
        ay = avatar["y"] + avatar["h"] / 2
        distance = abs(timer["cx"] - ax) + abs(timer["cy"] - ay)
        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_seat = seat.get("seat")
    return best_seat


# 过滤下注候选，避免把按钮数值、底池或筹码误当作 bet。
def normalize_player_bet(
    seat_id: int,
    scene_status_text: str | None,
    region_bet: int | None,
    scene_bet: int | None,
    chips_value: int | None,
) -> int | None:
    candidates = [value for value in (region_bet, scene_bet) if value is not None]
    if not candidates:
        return None

    has_action_status = bool(
        scene_status_text
        and any(keyword in scene_status_text for keyword in ("加注", "下注", "跟注", "全下"))
    )
    if seat_id != 0 and not has_action_status:
        return None

    filtered = [value for value in candidates if chips_value is None or value != chips_value]
    if not filtered:
        filtered = candidates

    if seat_id == 0:
        filtered = [value for value in filtered if value < 1200] or filtered

    return min(filtered)
