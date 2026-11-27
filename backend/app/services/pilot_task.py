"""引航任务领域服务：管理船舶进出港的引航安排。

业务规则：
- 靠泊计划确认后才能分配引航任务
- 外籍船舶强制引航
- 超大型船舶需一级引航员
- 引航确认后触发拖轮配置
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PilotTaskService(BaseModuleService):
    MODULE = "pilot_task"
    ENTITY = "引航任务单"
    OPERATION_TERM = "确认引航"
    ACTION_HOLD = {
        "action": "确认引航",
        "source": "berth_plan",
        "match_field": "船舶编号",
        "source_status": "待确认",
        "message": "对应靠泊计划尚未确认，当前不能确认引航任务",
    }
    LIST_FIELDS = [
        "船舶编号", "船舶IMO", "引航员姓名", "引航员编号",
        "引航等级", "引航起点", "引航终点",
        "引航开始时段", "引航结束时段", "引航方式",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船舶编号", "引航员姓名", "引航起点", "引航终点"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认引航": "已确认",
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
            vessel_name = entry.get("船舶编号", "")
            plans = [
                p for p in store.rows(hold['source'])
                if p.get(hold['match_field']) == vessel_name
            ]
            if not plans:
                return None, f"未找到船舶 {vessel_name} 的靠泊计划"
            if all(p.get("status") != "已确认" for p in plans):
                return None, hold['message']

        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"