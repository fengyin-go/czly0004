"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.berth_status import BerthStatusService
from app.services.vessel_declare import VesselDeclareService
from app.services.tide_window import TideWindowService
from app.services.berth_plan import BerthPlanService
from app.services.pilot_task import PilotTaskService
from app.services.tug_arrange import TugArrangeService
from app.services.manifest_check import ManifestCheckService
from app.services.stevedore_shift import StevedoreShiftService
from app.services.cargo_tally import CargoTallyService
from app.services.shift_handover import ShiftHandoverService
from app.services.damage_report import DamageReportService
from app.services.hazard_declare import HazardDeclareService
from app.services.customs_clear import CustomsClearService
from app.services.yard_allocate import YardAllocateService
from app.services.bunker_service import BunkerServiceService
from app.services.mooring_check import MooringCheckService
from app.services.demurrage_calc import DemurrageCalcService
from app.services.completion_report import CompletionReportService

SERVICES: dict[str, BaseModuleService] = {
    "berth_status": BerthStatusService(),
    "vessel_declare": VesselDeclareService(),
    "tide_window": TideWindowService(),
    "berth_plan": BerthPlanService(),
    "pilot_task": PilotTaskService(),
    "tug_arrange": TugArrangeService(),
    "manifest_check": ManifestCheckService(),
    "stevedore_shift": StevedoreShiftService(),
    "cargo_tally": CargoTallyService(),
    "shift_handover": ShiftHandoverService(),
    "damage_report": DamageReportService(),
    "hazard_declare": HazardDeclareService(),
    "customs_clear": CustomsClearService(),
    "yard_allocate": YardAllocateService(),
    "bunker_service": BunkerServiceService(),
    "mooring_check": MooringCheckService(),
    "demurrage_calc": DemurrageCalcService(),
    "completion_report": CompletionReportService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
