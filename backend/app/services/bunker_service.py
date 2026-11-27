"""加油服务领域服务：管理船舶在港加油安排。

业务规则：
- 靠泊计划确认后才能安排加油
- 加油时段不能与装卸作业冲突
- 大型船舶需大量燃油，加油与作业需协调
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class BunkerServiceService(BaseModuleService):
    MODULE = "bunker_service"
    ENTITY = "加油服务单"
    OPERATION_TERM = "确认加油"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "船舶编号", "船舶IMO", "燃油类型",
        "申请数量", "数量单位",
        "加油时段开始", "加油时段结束",
        "加油方式",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船舶编号", "船舶IMO", "燃油类型", "申请数量"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认加油": "已确认",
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

        vessel_imo = values.get("船舶IMO", "")
        vessel = store._find_by_key("vessel_declare", "IMO编号", vessel_imo)
        if vessel is None:
            return None, [f"船舶IMO={vessel_imo} 未申报"]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False

        # 检查与装卸作业时间冲突
        bunker_start = str(values.get("加油时段开始", ""))
        bunker_end = str(values.get("加油时段结束", ""))
        vessel_name = vessel.get("船名", "")
        for plan in store.snapshot_berth_plans_for_vessel(vessel_name):
            if plan.get("status") == "已确认":
                cargo_start = str(plan.get("计划靠泊", ""))
                cargo_end = str(plan.get("计划离泊", ""))
                if bunker_start < cargo_end and bunker_end > cargo_start:
                    entry["abnormal"] = True
                    entry["补充说明"] = (entry.get("补充说明", "") +
                        f" 加油时段与装卸作业({cargo_start}~{cargo_end})存在重叠")

        rows.append(entry)
        return entry, []