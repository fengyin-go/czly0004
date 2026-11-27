"""靠泊计划领域服务：管理船舶靠离泊计划。

核心业务校验链（跨模块）：
- action_hold '排定计划'：泊位必须已确认才能排定计划
- 计划时间必须在潮汐可通航时段内
- 船舶吃水必须 ≤ 泊位最大吃水 且 ≤ 潮汐窗口通航吃水限制
- 计划确认后触发：引航任务、拖轮配置、工班安排、舱单核验
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class BerthPlanService(BaseModuleService):
    MODULE = "berth_plan"
    ENTITY = "靠泊计划单"
    OPERATION_TERM = "排定计划"
    ACTION_HOLD = {
        "action": "排定计划",
        "source": "berth_status",
        "match_field": "泊位编号",
        "source_status": "待确认",
        "message": "对应泊位状态尚未确认，当前不能排定靠泊计划",
    }
    LIST_FIELDS = [
        "船舶编号", "船舶IMO", "泊位编号", "计划靠泊", "计划离泊",
        "潮汐窗口", "靠泊方式", "吃水要求", "装卸箱量",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船舶编号", "泊位编号", "计划靠泊", "计划离泊"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已完成", "已撤回"]
    ACTION_RULES = {
        "排定计划": "已确认",
        "完成作业": "已完成",
        "申请复核": "待确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = []

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        """执行靠泊计划动作，含额外业务校验"""
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        # action_hold: 泊位确认检查
        hold = self.ACTION_HOLD
        if hold and action == hold['action']:
            field = hold['match_field']
            if not entry.get(field):
                return None, f"缺少{field}信息"
            berth = store._find_by_key(hold['source'], field, str(entry[field]))
            if berth is None:
                return None, f"泊位 {entry[field]} 不存在"
            if berth.get("status") == hold['source_status']:
                return None, hold['message']
            if berth.get("当前状态") == "维修":
                return None, f"泊位 {entry[field]} 正在维修中，无法排定计划"
            if berth.get("当前状态") == "占用":
                return None, f"泊位 {entry[field]} 已被 {berth.get('占用船舶')} 占用"

        if action == "排定计划":
            # 潮汐窗口校验
            tide_win = entry.get("潮汐窗口", "")
            plan_time = entry.get("计划靠泊", "")
            if tide_win:
                tide = store._find_by_key("tide_window", "窗口编号", tide_win)
                if tide is None:
                    return None, f"潮汐窗口 {tide_win} 不存在"
                if plan_time < tide.get("可通航时段开始", "") or plan_time > tide.get("可通航时段结束", ""):
                    return None, (
                        f"计划靠泊时间 {plan_time} 不在潮汐窗口 {tide_win} "
                        f"可通航时段({tide.get('可通航时段开始', '')} ~ {tide.get('可通航时段结束', '')})内"
                    )
                vessel_draft = float(entry.get("吃水要求", 0))
                draft_limit = float(tide.get("通航吃水限制", 0))
                if vessel_draft > draft_limit:
                    return None, (
                        f"船舶吃水 {vessel_draft}m 超出潮汐窗口通航限制 {draft_limit}m"
                    )

            # 吃水 vs 泊位校验
            berth_code = entry.get("泊位编号", "")
            vessel_draft = float(entry.get("吃水要求", 0))
            ok, msg = store.check_draft_limit(vessel_draft, berth_code)
            if not ok:
                return None, msg

            # 更新泊位状态
            berth = store._find_by_key("berth_status", "泊位编号", berth_code)
            if berth:
                berth["当前状态"] = "占用"
                berth["占用船舶"] = entry.get("船舶编号", "")

        if action == "完成作业":
            # 释放泊位
            berth_code = entry.get("泊位编号", "")
            berth = store._find_by_key("berth_status", "泊位编号", berth_code)
            if berth:
                berth["当前状态"] = "空闲"
                berth["占用船舶"] = ""

        entry["status"] = target
        entry["pending"] = target not in (self.STATUS_ORDER[-1], "已完成")
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["confirmed_plans"] = sum(
            1 for row in store.rows(self.MODULE) if row.get("status") == "已确认"
        )
        return base