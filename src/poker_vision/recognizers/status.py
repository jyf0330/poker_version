from __future__ import annotations

from typing import Optional


# 根据 OCR 文本推断玩家状态。
def infer_player_status(text: str | None, default_status: str = "unknown") -> str:
    if not text:
        return default_status

    value = text.replace(" ", "")
    if "弃牌" in value:
        return "folded"
    if "全下" in value:
        return "all-in"
    if value.lower().endswith("s"):
        return "active"
    if "审核" in value or "旁观" in value or "等待" in value:
        return "sitting-out"
    if "让牌" in value or "跟注" in value or "加注" in value or "下注" in value:
        return "active"
    return default_status


# 从名字识别结果中排除明显是状态词的误判。
def normalize_player_name(text: str | None) -> Optional[str]:
    if not text:
        return None

    value = text.replace(" ", "")
    blocked = ("弃牌", "让牌", "加注", "跟注", "下注", "审核", "等待")
    if any(keyword in value for keyword in blocked):
        return None
    return value
