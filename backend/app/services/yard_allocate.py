"""堆场分配领域服务：管理货物在堆场的存放位置。

业务规则：
- 危险品货物需危品专用堆场（需危品申报确认后）
- 普通货物根据类型分配区域
- 温控货物需指定温控条件
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class YardAllocateService(BaseModuleService):
    MODULE = "yard_allocate"
    ENTITY = "堆场分配单"
    OPERATION_TERM = "确认分配"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "货物品名", "堆场区域", "分配面积", "堆放时限",
        "堆场类型", "温控要求", "关联舱单",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["货物品名", "堆场区域", "分配面积", "堆场类型"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认分配": "已确认",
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

        # 危品堆场校验
        yard_type = str(values.get("堆场类型", ""))
        bl_no = values.get("关联舱单", "")
        if "危品" in yard_type and bl_no:
            hazard = store._find_by_key("hazard_declare", "关联舱单", bl_no)
            if hazard is None:
                return None, [f"提单 {bl_no} 无危品申报记录，不能分配危品堆场"]
            if hazard.get("status") != "已确认":
                return None, [f"提单 {bl_no} 的危品申报尚未确认"]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, []