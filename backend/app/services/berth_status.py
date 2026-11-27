"""泊位状态领域服务：管理港口泊位的基本信息和可用状态。

业务规则：
- 泊位状态流转：空闲 → 占用 → 空闲（靠泊/离泊触发）
- 维修中的泊位不能用于靠泊计划
- 泊位最大吃水决定可接纳船舶类型
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class BerthStatusService(BaseModuleService):
    MODULE = "berth_status"
    ENTITY = "泊位单"
    OPERATION_TERM = "确认泊位"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "泊位编号", "最大吃水", "当前状态", "占用船舶",
        "泊位类型", "岸桥配置", "责任岗位", "登记批号",
        "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["泊位编号", "最大吃水", "当前状态"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已维修", "已撤回"]
    ACTION_RULES = {
        "确认泊位": "已确认",
        "申请复核": "待确认",
        "标记维修": "已维修",
        "恢复使用": "已确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = ["标记维修"]

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        if action == "标记维修":
            if entry.get("当前状态") == "占用":
                return None, f"泊位{entry.get('泊位编号')}正在被{entry.get('占用船舶')}占用，无法标记维修"
            entry["当前状态"] = "维修"

        if action == "恢复使用":
            entry["当前状态"] = "空闲"
            entry["占用船舶"] = ""

        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"