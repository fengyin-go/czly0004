"""危品申报领域服务：管理危险品货物的申报和积载要求。

业务规则：
- 危险品需特殊积载和堆场区域
- 联合国编号（UN编号）唯一标识危险品类型
- 危品申报确认后才能分配给危品专用堆场
- 第9类（锂电池等）需特殊存储条件
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class HazardDeclareService(BaseModuleService):
    MODULE = "hazard_declare"
    ENTITY = "危品申报单"
    OPERATION_TERM = "确认申报"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "联合国编号", "危品类别", "品名",
        "包装等级", "积载要求", "堆场要求",
        "应急措施", "关联舱单",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["联合国编号", "危品类别", "品名", "包装等级", "积载要求"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认申报": "已确认",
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

        un_no = str(values.get("联合国编号", ""))
        if not un_no.startswith("UN"):
            return None, [f"联合国编号 {un_no} 格式不正确，需以UN开头"]

        rows = store.rows(self.MODULE)
        entry = {"id": store._next_id(self.MODULE)}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False

        # Class 9 hazardous goods need special attention
        if "第9类" in str(values.get("危品类别", "")):
            entry["补充说明"] = (entry.get("补充说明", "") + " 第9类杂项危险品，需温控存储")

        rows.append(entry)
        return entry, []