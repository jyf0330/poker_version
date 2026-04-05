from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from poker_vision.app.parse_table import (
    build_table_state as _build_table_state,
    infer_stage as _infer_stage,
    parse_image as _parse_image,
)
from poker_tracker.core.table_layout import DEFAULT_LAYOUT_NAME


# 复用现有解析流程，把截图解析成结构化 JSON。
def parse_image(
    image_path: Path,
    layout_path: Path | None,
    layout_name: str = DEFAULT_LAYOUT_NAME,
) -> str:
    return _parse_image(image_path=image_path, layout_path=layout_path, layout_name=layout_name)


# 组装单帧截图的完整桌面状态对象。
def build_table_state(
    layout: Dict[str, Any],
    image_path: Path,
    layout_path: Path,
    crops: Dict[str, Any],
    image=None,
):
    return _build_table_state(
        layout=layout,
        image_path=image_path,
        layout_path=layout_path,
        crops=crops,
        image=image,
    )


# 根据公共牌数量和 hero 手牌数量推断当前牌局阶段。
def infer_stage(layout: Dict[str, Any], board_count: int, hero_cards: list[str]) -> str:
    return _infer_stage(layout=layout, board_count=board_count, hero_cards=hero_cards)


# 作为统一入口别名，方便后续把更多步骤收敛到流水线模块。
def run_pipeline(
    image_path: Path,
    layout_path: Path | None,
    layout_name: str = DEFAULT_LAYOUT_NAME,
) -> str:
    return parse_image(image_path=image_path, layout_path=layout_path, layout_name=layout_name)
