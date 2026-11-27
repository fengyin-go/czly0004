"""残损报告领域服务：记录理货过程中发现的货物残损。

业务规则：
- 货物理货发现残损时登记（依赖理货残损标记）
- 登记残损类型、程度和责任归属
- 严重残损触发环保应急处理
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DamageReportService(BaseModuleService):
    MODULE = "damage_report"
    ENTITY = "残损报告单"
    OPERATION_TERM = "确认残损"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "理货编号", "残损类型", "残损程度", "残损数量",
        "责任归属", "发现时刻", "处理方式", "理赔状态",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["理货编号", "残损类型", "残损程度", "责任归属"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认残损": "已确认",
        "申请复核": "待确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing

        tally_id = values.get("理货编号", "")
        tally = store._find_by_key("cargo_tally", "理货编号", tally_id)
        if tally is None:
            return None, [f"理货编号 {tally_id} 不存在"]
        if str(tally.get("残损标记", "")) in ("", "无", "待确认"):
            return None, [f"理货记录 {tally_id} 未标记残损"]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = True
        rows.append(entry)

        # 更新理货记录的异常标记
        tally["abnormal"] = True
        return entry, []