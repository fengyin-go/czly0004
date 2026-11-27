"""完工报告领域服务：记录船舶装卸作业完成情况。

业务规则：
- 靠泊计划 + 货物理货数据汇总生成完工报告
- 记录实际靠离泊时间和装卸总量
- 完工确认后触发滞期计算
- 完工后释放泊位
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class CompletionReportService(BaseModuleService):
    MODULE = "completion_report"
    ENTITY = "完工报告单"
    OPERATION_TERM = "确认完工"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "计划编号", "船舶编号",
        "实际靠泊", "实际离泊",
        "计划卸货", "实际卸货",
        "计划装货", "实际装货",
        "装卸总量", "作业状态",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船舶编号", "实际靠泊", "实际离泊"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认完工": "已确认",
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

        # 汇总靠泊计划和理货数据
        vessel_name = values.get("船舶编号", "")
        plans = store.snapshot_berth_plans_for_vessel(vessel_name)
        confirmed_plans = [p for p in plans if p.get("status") == "已确认"]
        if not confirmed_plans:
            return None, [f"船舶 {vessel_name} 无已确认的靠泊计划"]

        manifests = store.snapshot_manifests_for_vessel(vessel_name)
        total_unload = 0
        total_load = 0
        for m in manifests:
            bl_no = m.get("提单号", "")
            tallies = store.snapshot_tallies_for_manifest(bl_no)
            for t in tallies:
                cargo = int(t.get("实卸件数", 0))
                if m.get("装卸类型") == "卸船":
                    total_unload += cargo
                elif m.get("装卸类型") == "装船":
                    total_load += cargo

        plan_meta = confirmed_plans[0]
        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["计划编号"] = plan_meta.get("船舶编号", "")
        entry["计划卸货"] = int(plan_meta.get("装卸箱量", 0))
        entry["实际卸货"] = total_unload
        entry["实际装货"] = total_load
        entry["装卸总量"] = total_unload + total_load
        entry["作业状态"] = "已完成"
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, []

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        if action == "确认完工":
            # 释放泊位
            vessel_name = entry.get("船舶编号", "")
            plans = store.snapshot_berth_plans_for_vessel(vessel_name)
            for plan in plans:
                if plan.get("status") == "已确认":
                    berth_code = plan.get("泊位编号", "")
                    berth = store._find_by_key("berth_status", "泊位编号", berth_code)
                    if berth:
                        berth["当前状态"] = "空闲"
                        berth["占用船舶"] = ""
                    plan["status"] = "已完成"

        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"