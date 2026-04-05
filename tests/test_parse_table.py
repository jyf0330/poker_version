from pathlib import Path

import pytest

import poker_vision.app.parse_table as parse_table
from poker_vision.app.parse_table import parse_image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_ROOT = PROJECT_ROOT / "samples" / "raw"


# 返回 samples/raw 里第一张真实存在的样例图片，避免依赖失效路径。
def first_sample_image() -> Path:
    samples = sorted(SAMPLES_ROOT.glob("*.png"))
    assert samples, "samples/raw 下没有可用样例图片"
    return samples[0]


# 验证主流程可以用仓库内真实样例返回 JSON。
def test_parse_image_returns_json() -> None:
    raw = parse_image(first_sample_image(), None, "wepoker_mobile_8max")
    assert '"layout_name": "wepoker_mobile_8max"' in raw
    assert '"players"' in raw


# 验证 chips 为 0 时不会被真值合并吞掉。
def test_build_table_state_preserves_zero_chips(monkeypatch: pytest.MonkeyPatch) -> None:
    layout = {
        "layout_name": "wepoker_mobile_8max",
        "template_set": "wepoker_mobile_8max",
        "hero": {"seat": 0, "name": "hero", "position": "", "status": "unknown"},
        "defaults": {"stage": "unknown", "action_on": None},
        "regions": {},
        "seats": [
            {
                "seat": 0,
                "name": "hero",
                "position": "",
                "default_status": "active",
                "avatar": {"x": 10, "y": 10, "w": 20, "h": 20},
                "chips": {"x": 10, "y": 40, "w": 20, "h": 10},
                "bet": {"x": 10, "y": 60, "w": 20, "h": 10},
                "bet_search": {"x": 8, "y": 58, "w": 24, "h": 14},
            }
        ],
    }
    image_path = first_sample_image()
    crops = {"regions": {}, "seats": [{}]}

    monkeypatch.setattr(parse_table, "recognize_scene_texts_from_path", lambda *_: [])
    monkeypatch.setattr(
        parse_table,
        "recognize_hero_cards",
        lambda *args, **kwargs: {
            "cards": [],
            "matches": [],
            "template_set": "wepoker_mobile_8max",
            "template_count": 0,
        },
    )
    monkeypatch.setattr(
        parse_table,
        "recognize_board_cards",
        lambda *args, **kwargs: {
            "cards": [],
            "matches": [],
            "template_set": "wepoker_mobile_8max",
            "template_count": 0,
        },
    )
    monkeypatch.setattr(
        parse_table,
        "recognize_numeric_region",
        lambda *args, **kwargs: {"value": None, "raw_text": None, "confidence": None},
    )
    monkeypatch.setattr(
        parse_table,
        "recognize_chips",
        lambda *args, **kwargs: {
            "value": 0,
            "digits": ["0"],
            "matches": [],
            "template_count": 0,
            "ocr_text": "0",
            "ocr_confidence": 1.0,
            "ocr_value": 0,
        },
    )

    state = parse_table.build_table_state(layout, image_path, image_path, crops, image=object())

    assert state.players[0].chips == 0
    assert state.hero.chips == 0
    assert state.players[0].meta["ocr_value"] == 0
