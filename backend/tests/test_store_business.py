"""测试 store 层业务校验规则和跨模块操作。"""
import pytest
from app.store import Store


@pytest.fixture
def store():
    return Store()


class TestDraftValidation:
    """吃水校验测试：船舶吃水必须≤泊位最大吃水"""

    def test_draft_within_limit_passes(self, store):
        ok, msg = store.check_draft_limit(15.8, "BERT-A01")
        assert ok is True
        assert "通过" in msg

    def test_draft_exceeds_limit_fails(self, store):
        ok, msg = store.check_draft_limit(17.2, "BERT-A01")
        assert ok is False
        assert "超出" in msg

    def test_draft_exact_at_limit_passes(self, store):
        ok, msg = store.check_draft_limit(16.5, "BERT-A01")
        assert ok is True

    def test_draft_check_nonexistent_berth(self, store):
        ok, msg = store.check_draft_limit(10.0, "BERT-Z99")
        assert ok is False
        assert "不存在" in msg

    def test_multi_berth_draft_limits(self, store):
        """不同泊位有不同的吃水限制"""
        # BERT-A01: 16.5m, BERT-A02: 14.0m, BERT-B01: 18.2m, BERT-C01: 12.0m
        assert store.check_draft_limit(15.0, "BERT-A01")[0] is True
        assert store.check_draft_limit(15.0, "BERT-A02")[0] is False
        assert store.check_draft_limit(15.0, "BERT-B01")[0] is True
        assert store.check_draft_limit(15.0, "BERT-C01")[0] is False


class TestBerthAvailability:
    """泊位可用性测试"""

    def test_free_berth_is_available(self, store):
        ok, msg = store.check_berth_available("BERT-A02")
        assert ok is True

    def test_occupied_berth_not_available(self, store):
        ok, msg = store.check_berth_available("BERT-B01")
        assert ok is False
        assert "占" in msg

    def test_maintenance_berth_not_available(self, store):
        ok, msg = store.check_berth_available("BERT-C01")
        assert ok is False
        assert "维修" in msg


class TestBerthConfirmation:
    """泊位确认状态测试"""

    def test_confirmed_berth_passes(self, store):
        ok, msg = store.check_berth_confirmed("BERT-A01")
        assert ok is True

    def test_unconfirmed_berth_fails(self, store):
        ok, msg = store.check_berth_confirmed("BERT-C01")
        assert ok is False
        assert "尚未确认" in msg


class TestTideWindowValidation:
    """潮汐窗口校验测试"""

    def test_tide_window_availability(self, store):
        """查找满足吃水限制的潮汐窗口"""
        # draft 15.8: BERT-A01限制16.5
        available = store.find_available_tide_for_draft(15.8)
        assert len(available) >= 1
        for t in available:
            assert float(t.get("通航吃水限制", 0)) >= 15.8

    def test_tide_window_too_deep_draft(self, store):
        """超过所有潮汐窗口限制的吃水"""
        available = store.find_available_tide_for_draft(20.0)
        assert len(available) == 0

    def test_tide_window_time_check(self, store):
        """计划时间在潮汐窗口内的校验"""
        ok, msg = store.check_tide_window("2026-11-28T03:00:00", 1)
        assert ok is True


class TestCustomsClearance:
    """海关放行检查测试"""

    def test_cleared_bl_passes(self, store):
        ok, msg = store.check_customs_cleared("BL20261128001")
        assert ok is True

    def test_pending_customs_fails(self, store):
        ok, msg = store.check_customs_cleared("BL20261128003")
        assert ok is False

    def test_undeclared_bl_fails(self, store):
        ok, msg = store.check_customs_cleared("NONEXISTENT")
        assert ok is False


class TestHazardDeclaration:
    """危品申报检查测试"""

    def test_hazard_declared_bl(self, store):
        ok, msg, hazard = store.check_hazard_declared("BL20261129003")
        assert ok is True
        assert hazard is not None
        assert "锂" in hazard.get("品名", "")

    def test_non_hazard_bl(self, store):
        ok, msg, hazard = store.check_hazard_declared("BL20261128001")
        assert ok is False


class TestShipLookup:
    """船舶查找测试"""

    def test_find_ship_by_name(self, store):
        vessel = store.get_vessel_by_name("振华23号")
        assert vessel is not None
        assert vessel["IMO编号"] == "IMO9123456"
        assert vessel["船籍"] == "中国"

    def test_find_ship_not_found(self, store):
        vessel = store.get_vessel_by_name("不存在的船")
        assert vessel is None

    def test_find_ship_by_imo(self, store):
        vessel = store.get_vessel_by_imo("IMO9123456")
        assert vessel is not None
        assert vessel["船名"] == "振华23号"


class TestSnapshotOperations:
    """跨模块快照测试"""

    def test_snapshot_berth_plans(self, store):
        plans = store.snapshot_berth_plans_for_vessel("振华23号")
        assert len(plans) == 1
        assert plans[0]["泊位编号"] == "BERT-A01"

    def test_snapshot_manifests(self, store):
        manifests = store.snapshot_manifests_for_vessel("振华23号")
        assert len(manifests) == 3

    def test_snapshot_tallies(self, store):
        tallies = store.snapshot_tallies_for_manifest("BL20261128001")
        assert len(tallies) >= 1
        assert tallies[0]["理货编号"] == "TALLY-001"

    def test_snapshot_demurrage(self, store):
        dems = store.snapshot_demurrage_for_vessel("振华23号")
        assert len(dems) >= 1


class TestDashboardStats:
    """看板统计测试"""

    def test_dashboard_has_all_sections(self, store):
        stats = store.dashboard_stats()
        assert "berth_summary" in stats
        assert "vessel_summary" in stats
        assert "plan_summary" in stats
        assert "cargo_summary" in stats
        assert "hazard_summary" in stats

    def test_berth_summary_counts(self, store):
        stats = store.dashboard_stats()
        bs = stats["berth_summary"]
        assert bs["total"] == 5
        assert bs["available"] + bs["occupied"] + bs["maintenance"] == bs["total"]

    def test_vessel_summary_counts(self, store):
        stats = store.dashboard_stats()
        vs = stats["vessel_summary"]
        assert vs["total_declared"] == 6
        assert vs["confirmed"] + vs["pending"] == vs["total_declared"]


class TestOverview:
    """概览统计测试"""

    def test_overview_returns_18_modules(self, store):
        overview = store.overview()
        assert len(overview["modules"]) == 18

    def test_overview_card_totals(self, store):
        overview = store.overview()
        cards = {c["label"]: c["value"] for c in overview["cards"]}
        assert cards["业务模块"] == 18
        assert cards["今日新增"] > 0
        assert cards["待处理"] >= 0
        assert cards["异常量"] >= 0