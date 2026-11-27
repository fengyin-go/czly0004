"""舱单核验领域服务：核验到港船舶的货物舱单信息。

业务规则：
- 靠泊计划确认后才能核验舱单（action_hold）
- 逐票核验提单号、品名、件数
- 危险品货物需额外危品申报
- 核验确认后触发货物理货
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ManifestCheckService(BaseModuleService):
    MODULE = "manifest_check"
    ENTITY = "舱单核验单"
    OPERATION_TERM = "确认核验"
    ACTION_HOLD = {
        "action": "确认核验",
        "source": "berth_plan",
        "match_field": "船舶编号",
        "source_status": "待确认",
        "message": "对应靠泊计划尚未确认，当前不能核验舱单",
    }
    LIST_FIELDS = [
        "船舶编号", "船舶IMO", "提单号", "货物品名",
        "申报件数", "实核件数", "包装方式",
        "毛重", "净重", "体积", "装卸类型",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["船舶编号", "提单号", "货物品名", "申报件数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已驳回", "已撤回"]
    ACTION_RULES = {
        "确认核验": "已确认",
        "标记差异": "已确认",
        "申请复核": "待确认",
        "驳回重报": "已驳回",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = ["驳回重报"]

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
        entry["abnormal"] = False
        cargo_name = str(values.get("货物品名", ""))
        if any(kw in cargo_name for kw in ["锂", "电池", "UN", "危险", "易燃", "腐蚀"]):
            entry["abnormal"] = True
            entry["补充说明"] = (entry.get("补充说明", "") + " 疑似危险品货物，需完成危品申报")
        rows.append(entry)
        return entry, []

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
            plans = [p for p in store.rows(hold['source']) if p.get(hold['match_field']) == vessel_name]
            if not plans:
                return None, f"未找到船舶 {vessel_name} 的靠泊计划"
            if all(p.get("status") != "已确认" for p in plans):
                return None, hold['message']
        if action == "标记差异":
            declared = int(entry.get("申报件数", 0))
            actual = int(entry.get("实核件数", 0))
            if declared == actual:
                return None, "申报件数与实核件数一致，无需标记差异"
        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"