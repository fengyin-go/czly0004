"""船舶申报领域服务：管理到港船舶的申报信息。

业务规则：
- 船舶吃水必须 ≤ 核准泊位最大吃水
- 外籍船舶需强制引航
- 申报确认后可用于靠泊计划
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class VesselDeclareService(BaseModuleService):
    MODULE = "vessel_declare"
    ENTITY = "船舶申报单"
    OPERATION_TERM = "确认申报"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "船名", "呼号", "IMO编号", "总吨", "载重吨",
        "船长", "船宽", "前吃水", "后吃水", "最大吃水",
        "船籍", "船舶类型", "预计到港", "核准泊位",
        "装载状态", "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船名", "呼号", "IMO编号", "最大吃水", "船舶类型"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认申报": "已确认",
        "申请复核": "待确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        """创建船舶申报时校验吃水限制"""
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing

        berth_code = values.get("核准泊位", "")
        if berth_code:
            max_draft = float(values.get("最大吃水", 0))
            ok, msg = store.check_draft_limit(max_draft, berth_code)
            if not ok:
                return None, [msg]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)

        if berth_code:
            berth = store._find_by_key("berth_status", "泊位编号", berth_code)
            if berth and max_draft > float(berth.get("最大吃水", 0)):
                entry["abnormal"] = True
                entry["补充说明"] = (entry.get("补充说明", "") +
                    f" 吃水{max_draft}m超出泊位最大吃水{berth.get('最大吃水')}m")

        return entry, []