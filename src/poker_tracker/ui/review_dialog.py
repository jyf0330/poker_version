from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class ReviewDialog:
    original_payload: Dict[str, Any]
    corrected_payload: Dict[str, Any] = field(default_factory=dict)

    # 用人工校正结果覆盖原始识别字段。
    def apply_correction(self, field_name: str, value: Any) -> None:
        self.corrected_payload[field_name] = value

    # 合并原始结果和人工校正结果，得到最终输出。
    def build_payload(self) -> Dict[str, Any]:
        payload = dict(self.original_payload)
        payload.update(self.corrected_payload)
        return payload
