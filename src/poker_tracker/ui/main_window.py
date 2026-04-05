from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class MainWindow:
    title: str = "Poker Tracker"
    status_text: str = "ready"
    snapshots: List[Any] = field(default_factory=list)
    selected_snapshot: Optional[Any] = None

    # 更新主界面的状态文本。
    def set_status(self, text: str) -> None:
        self.status_text = text

    # 把新的识别快照加入主界面列表。
    def add_snapshot(self, snapshot: Any) -> None:
        self.snapshots.append(snapshot)
        self.selected_snapshot = snapshot

    # 返回当前主界面需要展示的数据。
    def get_view_model(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "status_text": self.status_text,
            "snapshot_count": len(self.snapshots),
            "selected_snapshot": self.selected_snapshot,
        }
