"""滞期计算领域服务：计算船舶装卸超时滞期费。

业务规则：
- 完工报告确认后计算滞期
- 实际用时 > 约定装卸率允许用时，产生滞期费
- 滞期费率按合同约定
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DemurrageCalcService(BaseModuleService):
    MODULE = "demurrage_calc"
    ENTITY = "滞期计算单"
    OPERATION_TERM = "确认滞期"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "船舶编号", "完工报告ID",
        "约定装卸率", "实际用时", "允许用时",
        "是否滞期", "滞期费率", "滞期费用", "滞期天数",
        "合同编号",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船舶编号", "约定装卸率", "实际用时", "允许用时", "合同编号"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认滞期": "已确认",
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

        actual_time = float(values.get("实际用时", 0))
        allowed_time = float(values.get("允许用时", 0))
        rate = float(values.get("滞期费率", 0))
        is_demurrage = actual_time > allowed_time

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["是否滞期"] = is_demurrage
        entry["滞期天数"] = round(max(0, actual_time - allowed_time), 2)
        entry["滞期费用"] = round(entry["滞期天数"] * rate * 10000, 2) if is_demurrage else 0
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = is_demurrage

        if is_demurrage:
            entry["补充说明"] = (entry.get("补充说明", "") +
                f" 已产生滞期费 ¥{entry['滞期费用']}")

        rows.append(entry)
        return entry, []