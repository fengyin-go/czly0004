"""工班安排领域服务：安排装卸作业的岸桥和工班。

业务规则：
- 靠泊计划确认后才能安排工班（action_hold）
- 根据装卸箱量和船型分配岸桥数量和工班人数
- 白班/夜班需要交接（触发工班交接）
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class StevedoreShiftService(BaseModuleService):
    MODULE = "stevedore_shift"
    ENTITY = "工班安排单"
    OPERATION_TERM = "确认工班"
    ACTION_HOLD = {
        "action": "确认工班",
        "source": "berth_plan",
        "match_field": "船舶编号",
        "source_status": "待确认",
        "message": "对应靠泊计划尚未确认，当前不能安排工班",
    }
    LIST_FIELDS = [
        "计划编号", "工班编号", "作业岸桥",
        "作业时段开始", "作业时段结束",
        "岸桥数量", "工班人数", "作业类型",
        "目标效率", "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["计划编号", "工班编号", "作业岸桥", "岸桥数量", "工班人数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认工班": "已确认",
        "申请复核": "待确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = []

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"
        hold = self.ACTION_HOLD
        if hold and action == hold['action']:
            plan_name = entry.get("计划编号", "")
            vessel_name = plan_name.split("-")[0] if "-" in plan_name else plan_name
            plans = [p for p in store.rows(hold['source']) if p.get(hold['match_field']) == vessel_name]
            if not plans:
                return None, f"未找到船舶 {vessel_name} 的靠泊计划"
            if all(p.get("status") != "已确认" for p in plans):
                return None, hold['message']
        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"