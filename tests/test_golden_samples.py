from __future__ import annotations

import json
from pathlib import Path

from poker_tracker import parse_image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_RAW_ROOT = PROJECT_ROOT / "samples" / "raw"
FIXTURES_ROOT = PROJECT_ROOT / "tests" / "fixtures"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _business_snapshot(payload: dict) -> dict:
    return {
        "stage": payload.get("stage"),
        "board": payload.get("board"),
        "pot": payload.get("pot"),
        "current_bet": payload.get("current_bet"),
        "action_on": payload.get("action_on"),
        "hero": {
            key: payload["hero"].get(key)
            for key in ("seat", "name", "cards", "chips", "bet", "status")
        },
        "players": [
            {
                key: player.get(key)
                for key in ("seat", "name", "chips", "bet", "status")
            }
            for player in payload.get("players", [])
        ],
    }


def test_sample_outputs_remain_stable() -> None:
    sample_pairs = {
        "sample_172516": "搜狗截图20260404172516.png",
        "sample_175818": "搜狗截图20260404175818.png",
        "sample_175900": "搜狗截图20260404175900.png",
    }
    expected_payloads = _load_json(FIXTURES_ROOT / "golden_samples.json")

    for sample_key, raw_name in sample_pairs.items():
        actual = json.loads(
            parse_image(
                SAMPLES_RAW_ROOT / raw_name,
                None,
                "wepoker_mobile_8max",
            )
        )
        expected = expected_payloads[sample_key]
        assert _business_snapshot(actual) == _business_snapshot(expected)
