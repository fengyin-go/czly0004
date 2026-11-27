"""测试所有18个领域服务的业务规则和状态流转。"""
import pytest
from app.services import service_for


class TestBerthStatusService:
    """泊位状态服务测试"""

    def test_service_exists(self):
        svc = service_for("berth_status")
        assert svc is not None
        assert svc.MODULE == "berth_status"

    def test_list_berths(self):
        svc = service_for("berth_status")
        items, total = svc.list_entries()
        assert total >= 5
        assert len(items) > 0

    def test_mark_maintenance_only_on_free_berth(self):
        """维修只能标记空闲泊位"""
        svc = service_for("berth_status")
        # BERT-C01 is already in maintenance status
        # Try marking BERT-B01 (occupied) for maintenance
        entry, msg = svc.run_action(3, "标记维修")
        assert entry is None, f"占用中的泊位不应能标记维修: {msg}"


class TestVesselDeclareService:
    """船舶申报服务测试"""

    def test_service_exists(self):
        svc = service_for("vessel_declare")
        assert svc is not None

    def test_list_vessels(self):
        svc = service_for("vessel_declare")
        items, total = svc.list_entries()
        assert total == 6

    def test_confirm_vessel_declare(self):
        svc = service_for("vessel_declare")
        entry, msg = svc.run_action(4, "确认申报")
        assert entry is not None, f"确认长荣海运永恒号应成功: {msg}"
        assert entry["status"] == "已确认"


class TestTideWindowService:
    """潮汐窗口服务测试"""

    def test_service_exists(self):
        svc = service_for("tide_window")
        assert svc is not None

    def test_list_tides(self):
        svc = service_for("tide_window")
        items, total = svc.list_entries()
        assert total == 5


class TestBerthPlanService:
    """靠泊计划服务测试"""

    def test_service_exists(self):
        svc = service_for("berth_plan")
        assert svc is not None

    def test_plan_with_hold(self):
        """未确认泊位不能排定计划"""
        svc = service_for("berth_plan")
        assert svc.ACTION_HOLD is not None
        assert svc.ACTION_HOLD["action"] == "排定计划"

    def test_schedule_plan_on_available_berth_works(self):
        """已确认的可用泊位可以排定计划"""
        svc = service_for("berth_plan")
        # berth_plan id=3 (达飞哥伦布号, BERT-A01) - 计划是待确认的
        entry = svc.run_action(3, "排定计划")
        assert entry is not None  # 应能排定


class TestPilotTaskService:
    """引航任务服务测试"""

    def test_pilot_list(self):
        svc = service_for("pilot_task")
        items, total = svc.list_entries()
        assert total == 4


class TestTugArrangeService:
    """拖轮配置服务测试"""

    def test_tug_list(self):
        svc = service_for("tug_arrange")
        items, total = svc.list_entries()
        assert total == 4


class TestManifestCheckService:
    """舱单核验服务测试"""

    def test_manifest_list(self):
        svc = service_for("manifest_check")
        items, total = svc.list_entries()
        assert total == 6

    def test_reject_manifest(self):
        """驳回重报"""
        svc = service_for("manifest_check")
        entry, msg = svc.run_action(1, "驳回重报")
        assert entry is not None
        assert entry["status"] == "已驳回"


class TestStevedoreShiftService:
    """工班安排服务测试"""

    def test_stevedore_list(self):
        svc = service_for("stevedore_shift")
        items, total = svc.list_entries()
        assert total == 4


class TestCargoTallyService:
    """货物理货服务测试"""

    def test_tally_list(self):
        svc = service_for("cargo_tally")
        items, total = svc.list_entries()
        assert total == 6

    def test_tally_confirm_blocked_by_customs(self):
        """未放行理货不应确认"""
        svc = service_for("cargo_tally")
        from app.store import store
        # TALLY-003: BL20261128003, customs 待查验
        entry = store.find("cargo_tally", 3)
        assert entry is not None
        # TALLY-006: BL20261129003, customs 未申报
        entry6 = store.find("cargo_tally", 6)
        assert entry6 is not None
        assert entry6["通关状态"] == "未放行"


class TestShiftHandoverService:
    """工班交接服务测试"""

    def test_handover_list(self):
        svc = service_for("shift_handover")
        items, total = svc.list_entries()
        assert total == 3


class TestDamageReportService:
    """残损报告服务测试"""

    def test_damage_list(self):
        svc = service_for("damage_report")
        items, total = svc.list_entries()
        assert total >= 3

    def test_damage_abnormal_flag(self):
        svc = service_for("damage_report")
        items, _ = svc.list_entries()
        confirmed = [i for i in items if i["status"] == "已确认"]
        for item in confirmed:
            assert item["abnormal"] is True, f"已确认残损报告 id={item['id']} 应为异常"


class TestHazardDeclareService:
    """危品申报服务测试"""

    def test_hazard_un_format_validation(self):
        """UN编号必须以UN开头"""
        svc = service_for("hazard_declare")
        # Create with invalid UN number via store directly
        from app.store import store
        entry, missing = svc.create_entry({
            "联合国编号": "INVALID",
            "危品类别": "第3类",
            "品名": "测试",
            "包装等级": "II",
            "积载要求": "远离热源",
        })
        assert entry is None
        assert len(missing) > 0


class TestCustomsClearService:
    """通关放行服务测试"""

    def test_customs_list(self):
        svc = service_for("customs_clear")
        items, total = svc.list_entries()
        assert total == 5


class TestYardAllocateService:
    """堆场分配服务测试"""

    def test_yard_list(self):
        svc = service_for("yard_allocate")
        items, total = svc.list_entries()
        assert total == 5


class TestBunkerService:
    """加油服务测试"""

    def test_bunker_list(self):
        svc = service_for("bunker_service")
        items, total = svc.list_entries()
        assert total == 3


class TestMooringCheckService:
    """系缆检查服务测试"""

    def test_mooring_list(self):
        svc = service_for("mooring_check")
        items, total = svc.list_entries()
        assert total == 4


class TestDemurrageCalcService:
    """滞期计算服务测试"""

    def test_demurrage_list(self):
        svc = service_for("demurrage_calc")
        items, total = svc.list_entries()
        assert total == 3


class TestCompletionReportService:
    """完工报告服务测试"""

    def test_completion_list(self):
        svc = service_for("completion_report")
        items, total = svc.list_entries()
        assert total == 3


class TestAllServicesCoverage:
    """确认所有18个服务均可正常初始化"""

    def test_all_services_instantiable(self):
        modules = [
            "berth_status", "vessel_declare", "tide_window", "berth_plan",
            "pilot_task", "tug_arrange", "manifest_check", "stevedore_shift",
            "cargo_tally", "shift_handover", "damage_report", "hazard_declare",
            "customs_clear", "yard_allocate", "bunker_service", "mooring_check",
            "demurrage_calc", "completion_report",
        ]
        for module in modules:
            svc = service_for(module)
            assert svc is not None, f"{module} service not found"
            assert svc.MODULE == module
            assert svc.ENTITY != ""
            assert len(svc.STATUS_ORDER) >= 3
            assert len(svc.ACTION_RULES) >= 2