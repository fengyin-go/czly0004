"""工班交接领域服务：记录工班之间的作业进度交接。

业务规则：
- 货物理货完成后进行工班交接
- 记录交班进度、待作业票数和异常事项
- 交接时冻结当前理货进度
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ShiftHandoverService(BaseModuleService):
    MODULE = "shift_handover"
    ENTITY = "工班交接单"
    OPERATION_TERM = "签收交接"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "工班编号", "交班人", "接班人",
        "交班进度", "待作业票数", "交接时刻",
        "异常事项", "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["工班编号", "交班人", "接班人", "交班进度", "待作业票数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "签收交接": "已确认",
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

        # 校验工班是否存在
        shift_code = values.get("工班编号", "")
        shift = store._find_by_key("stevedore_shift", "工班编号", shift_code)
        if shift is None:
            return None, [f"工班编号 {shift_code} 不存在"]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = bool(str(values.get("异常事项", "")).strip())
        rows.append(entry)
        return entry, []