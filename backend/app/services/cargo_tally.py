"""货物理货领域服务：逐票核验实卸件数、残损标记。

业务规则（跨模块）：
- 舱单必须已核验才能开始理货
- 海关必须已放行才能继续理货（action_hold on 确认理货）
- 理货发现残损时触发残损报告
- 理货数据用于工班交接
- 理货数据汇总用于完工报告
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class CargoTallyService(BaseModuleService):
    MODULE = "cargo_tally"
    ENTITY = "货物理货单"
    OPERATION_TERM = "确认理货"
    ACTION_HOLD = {
        "action": "确认理货",
        "source": "customs_clear",
        "match_field": "舱单编号",
        "source_status": "待查验",
        "message": "对应舱单海关尚未放行，当前不能确认理货",
    }
    LIST_FIELDS = [
        "舱单编号", "理货编号", "实卸件数",
        "短溢标记", "残损标记", "理货人员",
        "理货开始时刻", "理货完成时刻", "通关状态",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["舱单编号", "理货编号", "实卸件数", "残损标记", "理货人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认理货": "已确认",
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

        bl_no = values.get("舱单编号", "")
        manifest = store._find_by_key("manifest_check", "提单号", bl_no)
        if manifest is None:
            return None, [f"提单 {bl_no} 未在舱单中登记"]
        if manifest.get("status") != "已确认":
            return None, [f"提单 {bl_no} 舱单尚未核验确认"]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False

        # 自动从舱单获取通关状态
        customs = store._find_by_key("customs_clear", "舱单编号", bl_no)
        entry["通关状态"] = customs.get("海关状态", "未申报") if customs else "未申报"

        # 检查运短和残损
        actual = int(values.get("实卸件数", 0))
        declared = int(manifest.get("申报件数", 0))
        if actual < declared:
            entry["短溢标记"] = f"短少{declared - actual}件"
            entry["abnormal"] = True
        elif actual > declared:
            entry["短溢标记"] = f"多出{actual - declared}件"
            entry["abnormal"] = True
        else:
            entry["短溢标记"] = "正常"

        if str(values.get("残损标记", "")) not in ("", "无", "待确认"):
            entry["abnormal"] = True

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
            bl_no = entry.get("舱单编号", "")
            customs = store._find_by_key(hold['source'], hold['match_field'], bl_no)
            if customs is None:
                return None, f"提单 {bl_no} 尚未申报海关"
            if customs.get("海关状态") in ("待查验", "未申报", "申报中"):
                return None, f"提单 {bl_no} 海关状态：{customs.get('海关状态')}，尚未放行"

        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"