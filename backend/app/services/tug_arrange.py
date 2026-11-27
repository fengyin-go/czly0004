"""拖轮配置领域服务：管理船舶靠离泊所需拖轮安排。

业务规则：
- 引航任务确认后才能配置拖轮（action_hold）
- 按船舶吨位确定拖轮数量和马力
- 拖轮配置时段需与引航时段协调
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class TugArrangeService(BaseModuleService):
    MODULE = "tug_arrange"
    ENTITY = "拖轮配置单"
    OPERATION_TERM = "确认配置"
    ACTION_HOLD = {
        "action": "确认配置",
        "source": "pilot_task",
        "match_field": "船舶IMO",
        "source_status": "待确认",
        "message": "对应引航任务尚未确认，当前不能配置拖轮",
    }
    LIST_FIELDS = [
        "拖轮编号", "拖轮名称", "马力", "配置时段",
        "作业时长", "作业区域", "被协助船", "被协助船IMO",
        "拖轮数量", "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["拖轮编号", "拖轮名称", "马力", "被协助船", "被协助船IMO"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认配置": "已确认",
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
            ship_imo = entry.get("被协助船IMO", "")
            if not ship_imo:
                return None, "缺少被协助船IMO编号"
            pilot = store._find_by_key(hold['source'], hold['match_field'], ship_imo)
            if pilot is None:
                return None, f"未找到船舶IMO={ship_imo}的引航任务"
            if pilot.get("status") == hold['source_status']:
                return None, hold['message']

        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"