"""潮汐窗口领域服务：管理港口潮汐预报和可通航时段。

业务规则：
- 潮汐窗口定义可通航时段和吃水限制
- 靠泊计划必须在潮汐可通航时段内
- 高潮时段通航能力更强
- 涨落潮时需重新检查系缆受力
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class TideWindowService(BaseModuleService):
    MODULE = "tide_window"
    ENTITY = "潮汐窗口单"
    OPERATION_TERM = "确认窗口"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "窗口编号", "窗口日期", "潮汐类型",
        "高潮时刻", "低潮时刻", "潮高预测",
        "可通航时段开始", "可通航时段结束", "通航吃水限制",
        "责任岗位", "登记批号", "业务版本", "补充说明",
    ]
    REQUIRED_FIELDS = ["窗口编号", "高潮时刻", "潮高预测", "可通航时段开始", "可通航时段结束"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "确认窗口": "已确认",
        "申请复核": "待确认",
        "撤回记录": "已撤回",
    }
    NEGATIVE_ACTIONS = []

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["available_windows"] = sum(
            1 for row in store.rows(self.MODULE) if row.get("status") == "已确认"
        )
        return base