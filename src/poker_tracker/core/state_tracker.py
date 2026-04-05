from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from poker_tracker.model.hand import TableState


@dataclass
class SnapshotDelta:
    previous_stage: Optional[str]
    current_stage: Optional[str]
    pot_changed: bool = False
    current_bet_changed: bool = False
    hero_changed: bool = False
    player_changes: List[Dict[str, Any]] = field(default_factory=list)


# 比较两帧桌面状态并提取高层变化摘要。
def compare_snapshots(previous: Optional[TableState], current: TableState) -> SnapshotDelta:
    if previous is None:
        return SnapshotDelta(
            previous_stage=None,
            current_stage=current.stage,
            pot_changed=current.pot is not None,
            current_bet_changed=current.current_bet is not None,
            hero_changed=True,
            player_changes=[
                {
                    "seat": player.seat,
                    "name": player.name,
                    "chips": player.chips,
                    "bet": player.bet,
                    "status": player.status,
                }
                for player in current.players
            ],
        )

    previous_players = {player.seat: player for player in previous.players}
    current_seats = {player.seat for player in current.players}
    player_changes: List[Dict[str, Any]] = []

    for player in current.players:
        old_player = previous_players.get(player.seat)
        if old_player is None:
            player_changes.append(
                {
                    "seat": player.seat,
                    "change": "added",
                    "current": {
                        "name": player.name,
                        "chips": player.chips,
                        "bet": player.bet,
                        "status": player.status,
                    },
                }
            )
            continue

        changed_fields = {}
        for field_name in ("name", "chips", "bet", "status", "position"):
            old_value = getattr(old_player, field_name)
            new_value = getattr(player, field_name)
            if old_value != new_value:
                changed_fields[field_name] = {"previous": old_value, "current": new_value}

        if changed_fields:
            player_changes.append({"seat": player.seat, "change": "updated", "fields": changed_fields})

    for seat, old_player in previous_players.items():
        if seat in current_seats:
            continue
        player_changes.append(
            {
                "seat": seat,
                "change": "removed",
                "previous": {
                    "name": old_player.name,
                    "chips": old_player.chips,
                    "bet": old_player.bet,
                    "status": old_player.status,
                    "position": old_player.position,
                },
            }
        )

    hero_changed = (
        previous.hero.name != current.hero.name
        or previous.hero.chips != current.hero.chips
        or previous.hero.bet != current.hero.bet
        or previous.hero.status != current.hero.status
        or previous.hero.cards != current.hero.cards
    )

    return SnapshotDelta(
        previous_stage=previous.stage,
        current_stage=current.stage,
        pot_changed=previous.pot != current.pot,
        current_bet_changed=previous.current_bet != current.current_bet,
        hero_changed=hero_changed,
        player_changes=player_changes,
    )


class StateTracker:
    # 维护上一帧与当前帧缓存，便于后续做动作还原。
    def __init__(self) -> None:
        self.previous: Optional[TableState] = None
        self.current: Optional[TableState] = None

    # 推入一帧新的桌面状态，并返回与上一帧的差异。
    def push_snapshot(self, snapshot: TableState) -> SnapshotDelta:
        delta = compare_snapshots(self.current, snapshot)
        self.previous = self.current
        self.current = snapshot
        return delta

    # 清空当前缓存的前后帧状态。
    def reset(self) -> None:
        self.previous = None
        self.current = None
