import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class PlayerState:
    seat: int
    name: str = ""
    chips: Optional[float] = None
    bet: Optional[float] = None
    position: str = ""
    status: str = "unknown"
    confidence: Optional[float] = None
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HeroState(PlayerState):
    cards: List[str] = field(default_factory=list)


@dataclass
class TableState:
    hero: HeroState
    stage: str = "unknown"
    board: List[str] = field(default_factory=list)
    pot: Optional[float] = None
    current_bet: Optional[float] = None
    action_on: Optional[int] = None
    players: List[PlayerState] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    # 把当前桌面状态序列化为 JSON 字符串。
    def model_dump_json(self, indent: int = 2) -> str:
        return json.dumps(asdict(self), indent=indent, ensure_ascii=False)
