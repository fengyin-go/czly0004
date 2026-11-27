"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HazardDeclareService(BaseModuleService):
    MODULE = "hazard_declare"
    ENTITY = "危品单"
    OPERATION_TERM = "确认申报"
    ACTION_HOLD = None
    LIST_FIELDS = ["联合国编号", "危品类别", "包装等级", "积载要求", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["联合国编号", "危品类别", "包装等级"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认申报": "已确认", "申请复核": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []
