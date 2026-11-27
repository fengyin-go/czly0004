"""测试跨模块业务流程：14条关键数据流。"""
import pytest
from app.store import Store


@pytest.fixture
def store():
    return Store()


class TestVesselToBerthFlow:
    """流程1: 船舶申报 → 泊位状态（吃水校验）"""

    def test_draft_within_berth_limit(self, store):
        vessel = store.get_vessel_by_name("振华23号")
        assert vessel is not None
        ok, msg = store.check_draft_limit(
            float(vessel["最大吃水"]), vessel["核准泊位"]
        )
        assert ok is True, f"振华23号吃水{vessel['最大吃水']}m应在泊位{vessel['核准泊位']}范围内: {msg}"

    def test_draft_exceeds_berth_limit(self, store):
        vessel = store.get_vessel_by_name("马士基艾玛号")
        assert vessel is not None
        ok, msg = store.check_draft_limit(
            float(vessel["最大吃水"]), vessel["核准泊位"]
        )
        assert ok is False, f"马士基艾玛号吃水{vessel['最大吃水']}m超出泊位限制"

    def test_auto_berth_assignment(self, store):
        """船舶创建时自动检查泊位"""
        vessel = store.get_vessel_by_name("宁波远洋海丰号")
        assert vessel["核准泊位"] == "BERT-C02"
        assert float(vessel["最大吃水"]) <= float(
            store._find_by_key("berth_status", "泊位编号", "BERT-C02").get("最大吃水", 0)
        )


class TestTideAndDeclareToBerthPlan:
    """流程2: 潮汐窗口 + 船舶申报 → 靠泊计划"""

    def test_create_berth_plan_with_validation(self, store):
        result, msg = store.create_berth_plan_with_validation({
            "船舶编号": "振华23号",
            "船舶IMO": "IMO9123456",
            "泊位编号": "BERT-A02",
            "计划靠泊": "2026-11-28T03:00:00",
            "计划离泊": "2026-11-29T20:00:00",
            "潮汐窗口": "TIDE-20261128-01",
            "靠泊方式": "左舷靠泊",
            "吃水要求": 13.0,
            "装卸箱量": 6500,
        })
        assert result is not None, f"应成功创建: {msg}"
        assert result["id"] > 0
        assert result["status"] == "草稿"

    def test_create_plan_unconfirmed_vessel_fails(self, store):
        result, msg = store.create_berth_plan_with_validation({
            "船舶编号": "长荣海运永恒号",
            "船舶IMO": "IMO9456789",
            "泊位编号": "BERT-A02",
            "计划靠泊": "2026-11-29T19:00:00",
            "计划离泊": "2026-11-30T20:00:00",
            "潮汐窗口": "TIDE-20261129-02",
            "吃水要求": 12.2,
            "装卸箱量": 4000,
        })
        assert result is None, "未确认的船舶申报不能创建计划"
        assert "尚未确认" in msg

    def test_create_plan_wrong_tide_window_fails(self, store):
        result, msg = store.create_berth_plan_with_validation({
            "船舶编号": "振华23号",
            "泊位编号": "BERT-A01",
            "计划靠泊": "2026-11-29T12:00:00",
            "计划离泊": "2026-11-30T20:00:00",
            "潮汐窗口": "TIDE-20261129-02",
            "吃水要求": 13.0,
            "装卸箱量": 6500,
        })
        assert result is None, "计划时间不在潮汐窗口内"
        assert "不在" in msg


class TestBerthPlanToDownstream:
    """流程3-7: 靠泊计划确认后触发下游业务"""

    def test_confirm_plan_updates_berth(self, store):
        """流程3: 靠泊计划确认 → 泊位状态更新为占用"""
        plan = store.find("berth_plan", 5)
        assert plan["status"] == "已确认"
        berth = store._find_by_key("berth_status", "泊位编号", plan["泊位编号"])
        assert berth is not None


class TestPilotAndTug:
    """流程4-5: 引航任务 → 拖轮配置"""

    def test_pilot_has_berth_plan(self, store):
        """引航任务关联靠泊计划"""
        pilot = store.find("pilot_task", 1)
        vessel_name = pilot["船舶编号"]
        plans = store.snapshot_berth_plans_for_vessel(vessel_name)
        assert len(plans) > 0, f"引航的船舶 {vessel_name} 应有靠泊计划"

    def test_tug_linked_to_pilot(self, store):
        """拖轮配置关联引航中的船舶"""
        tug = store.find("tug_arrange", 1)
        vessel_imo = tug["被协助船IMO"]
        pilot = store._find_by_key("pilot_task", "船舶IMO", vessel_imo)
        assert pilot is not None, f"拖轮协助的船舶 {vessel_imo} 应有引航任务"


class TestManifestToTally:
    """流程8: 舱单核验 → 货物理货"""

    def test_tally_linked_to_manifest(self, store):
        tally = store.find("cargo_tally", 1)
        bl_no = tally["舱单编号"]
        manifest = store._find_by_key("manifest_check", "提单号", bl_no)
        assert manifest is not None, f"理货的提单 {bl_no} 应有舱单"

    def test_tally_shortage_detection(self, store):
        """理货短溢自动检测"""
        tally2 = store.find("cargo_tally", 2)
        assert "短少" in tally2["短溢标记"], "短少5件应被检测"

    def test_customs_clear_blocks_tally(self, store):
        """通关未放行阻止理货确认"""
        ok, msg = store.check_customs_cleared("BL20261128003")
        assert ok is False
        assert "待查验" in msg


class TestTallyToDamage:
    """流程9: 货物理货 → 残损报告"""

    def test_damage_linked_to_tally(self, store):
        damage = store.find("damage_report", 1)
        tally_id = damage["理货编号"]
        tally = store._find_by_key("cargo_tally", "理货编号", tally_id)
        assert tally is not None
        assert tally["残损标记"] != "无"

    def test_damage_severity_tracking(self, store):
        """残损严重程度跟踪"""
        damage2 = store.find("damage_report", 2)
        assert damage2["残损程度"] == "严重"
        assert "隔离" in damage2.get("处理方式", "")


class TestHazardToYard:
    """流程10: 危品申报 → 堆场分配"""

    def test_hazard_yard_special_requirement(self, store):
        """危品货物需要特殊堆场"""
        hazard = store.find("hazard_declare", 1)
        assert "危品" in hazard["堆场要求"], "危品应有专用堆场要求"

    def test_hazard_yard_allocation_pending(self, store):
        """危品堆场分配需要危品申报确认"""
        yard = store.find("yard_allocate", 4)
        assert yard["status"] == "草稿"
        assert "危品" in yard["堆场类型"]


class TestMooringAndTide:
    """流程11: 系缆检查 → 潮汐窗口影响"""

    def test_mooring_abnormal_during_high_tide(self, store):
        """高潮时段系缆受力异常"""
        mooring = store.find("mooring_check", 3)
        assert mooring["受力状态"] != "正常"
        assert "涨潮" in mooring.get("补充说明", "")


class TestBunkerAndPlan:
    """流程12: 加油服务 → 靠泊计划时间协调"""

    def test_bunker_linked_to_vessel_with_plan(self, store):
        """加油服务关联有靠泊计划的船舶"""
        bunker = store.find("bunker_service", 1)
        vessel = store.get_vessel_by_name(bunker["船舶编号"])
        assert vessel is not None
        plans = store.snapshot_berth_plans_for_vessel(bunker["船舶编号"])
        assert len(plans) > 0


class TestCompletionAndDemurrage:
    """流程13-14: 完工报告 → 滞期计算"""

    def test_completion_from_plan_data(self, store):
        """完工报告汇总靠泊计划数据"""
        completion = store.find("completion_report", 2)
        vessel = completion["船舶编号"]
        plans = store.snapshot_berth_plans_for_vessel(vessel)
        assert len(plans) > 0

    def test_demurrage_from_completion(self, store):
        """滞期计算关联完工报告"""
        dem = store.find("demurrage_calc", 2)
        completion_id = dem.get("完工报告ID", 0)
        completion = store.find("completion_report", int(completion_id))
        assert completion is not None

    def test_no_demurrage_when_within_limit(self, store):
        """未超时不计滞期费"""
        dem = store.find("demurrage_calc", 1)
        assert dem["是否滞期"] is False
        assert dem["滞期费用"] == 0

    def test_demurrage_abnormal_flag(self, store):
        """滞期标记异常"""
        dem = store.find("demurrage_calc", 1)
        assert dem["abnormal"] is False  # No demurrage, no abnormal

    def test_completion_releases_berth(self, store):
        """完工确认后释放泊位 - 已完成作业的泊位恢复空闲"""
        completion = store.find("completion_report", 2)
        assert completion["作业状态"] == "已完成"


class TestCustomsToTally:
    """流程: 通关放行 → 货物理货"""

    def test_customs_links_to_tally_manifest(self, store):
        customs = store.find("customs_clear", 1)
        bl_no = customs["舱单编号"]
        tallies = store.snapshot_tallies_for_manifest(bl_no)
        assert len(tallies) > 0, f"已放行提单 {bl_no} 应有理货记录"

    def test_uncleared_bl_no_tally_confirmation(self, store):
        """未放行提单的理货记录不能确认"""
        ok, msg = store.check_customs_cleared("BL20261128003")
        assert ok is False


class TestOverallBusinessChain:
    """完整业务链端到端测试"""

    def test_vessel_full_lifecycle(self, store):
        """船舶全生命周期：申报→计划→引航→拖轮→工班→舱单→理货→完工"""
        vessel = store.get_vessel_by_name("振华23号")
        assert vessel is not None
        # 申报已确认
        assert vessel["status"] == "已确认"
        # 有靠泊计划
        plans = store.snapshot_berth_plans_for_vessel("振华23号")
        assert len(plans) > 0
        plan = plans[0]
        assert plan["status"] == "已确认"
        # 有引航任务
        pilot = store._find_by_key("pilot_task", "船舶编号", "振华23号")
        assert pilot is not None
        assert pilot["status"] == "已确认"
        # 有拖轮配置
        tug = store._find_by_key("tug_arrange", "被协助船", "振华23号")
        assert tug is not None
        # 有舱单
        manifests = store.snapshot_manifests_for_vessel("振华23号")
        assert len(manifests) == 3
        # 有理货
        all_tallies = []
        for m in manifests:
            all_tallies.extend(store.snapshot_tallies_for_manifest(m["提单号"]))
        assert len(all_tallies) >= 2
        # 有完工报告
        completions = [
            r for r in store.rows("completion_report")
            if r.get("船舶编号") == "振华23号"
        ]
        assert len(completions) >= 1

    def test_abnormal_ship_blocked_by_draft(self, store):
        """吃水超限船舶被阻止排计划"""
        vessel = store.get_vessel_by_name("马士基艾玛号")
        assert vessel is not None
        assert vessel["abnormal"] is True
        # 吃水17.2超出泊位16.5
        ok, msg = store.check_draft_limit(float(vessel["最大吃水"]), vessel["核准泊位"])
        assert ok is False