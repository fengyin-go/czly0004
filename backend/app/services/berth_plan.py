"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BerthPlanService(BaseModuleService):
    MODULE = "berth_plan"
    ENTITY = "计划单"
    OPERATION_TERM = "排定计划"
    ACTION_HOLD = {'action': '排定计划', 'source': 'berth_status', 'match_field': '泊位编号', 'source_status': '待确认', 'message': '对应泊位状态尚未确认，当前不能排定靠泊计划'}
    LIST_FIELDS = ["船舶编号", "泊位编号", "计划靠泊", "计划离泊", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["船舶编号", "泊位编号", "计划靠泊"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"排定计划": "已确认", "申请复核": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []
