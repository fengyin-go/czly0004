"""系缆检查领域服务：检查靠泊船舶的缆绳受力状态。

业务规则：
- 靠泊计划确认后需进行系缆检查
- 涨落潮时需重新检查缆绳受力
- 缆绳受力异常需及时调整
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class MooringCheckService(BaseModuleService):
    MODULE = "mooring_check"
    ENTITY = "系缆检查单"
    OPERATION_TERM = "确认检查"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "泊位编号", "船舶编号", "缆绳根数", "缆绳布置",
        "受力状态", "检查时刻", "检查结果",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["泊位编号", "船舶编号", "缆绳根数", "受力状态", "检查结果"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认检查": "已确认",
        "标记异常": "已确认",
        "申请复核": "待确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = ["标记异常"]

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = str(values.get("受力状态", "")) != "正常"
        rows.append(entry)

        # 标记异常时检查潮汐影响
        if entry["abnormal"]:
            berth_code = values.get("泊位编号", "")
            entry["补充说明"] = (entry.get("补充说明", "") +
                f" 缆绳受力异常（{values.get('受力状态')}），建议检查潮汐窗口影响并调整")

        return entry, []

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        if action == "标记异常":
            entry["检查结果"] = "需调整"

        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"