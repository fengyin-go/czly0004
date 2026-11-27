"""验证 seed 数据的完整性和业务正确性。"""
import pytest
from app.seed import SEED_ROWS


class TestSeedDataIntegrity:
    """种子数据完整性测试"""

    def test_all_18_modules_present(self):
        """18个业务模块全部存在"""
        expected = {
            "berth_status", "vessel_declare", "tide_window", "berth_plan",
            "pilot_task", "tug_arrange", "manifest_check", "stevedore_shift",
            "cargo_tally", "shift_handover", "damage_report", "hazard_declare",
            "customs_clear", "yard_allocate", "bunker_service", "mooring_check",
            "demurrage_calc", "completion_report",
        }
        assert set(SEED_ROWS.keys()) == expected

    def test_each_module_has_minimum_rows(self):
        """每个模块至少有2条数据"""
        for name, rows in SEED_ROWS.items():
            assert len(rows) >= 2, f"{name} should have at least 2 rows, got {len(rows)}"

    def test_each_row_has_required_fields(self):
        """每条记录有 id, status, pending, abnormal 字段"""
        for name, rows in SEED_ROWS.items():
            for row in rows:
                assert "id" in row, f"{name} row missing id"
                assert "status" in row, f"{name} row missing status"
                assert "pending" in row, f"{name} row missing pending"
                assert "abnormal" in row, f"{name} row missing abnormal"
                assert isinstance(row["id"], int), f"{name} id should be int"
                assert isinstance(row["pending"], bool), f"{name} pending should be bool"
                assert isinstance(row["abnormal"], bool), f"{name} abnormal should be bool"

    def test_berth_status_has_realistic_data(self):
        """泊位状态有真实吃水深度"""
        berths = SEED_ROWS["berth_status"]
        assert len(berths) == 5
        for b in berths:
            draft = float(b.get("最大吃水", 0))
            assert 8.0 <= draft <= 20.0, f"泊位 {b['泊位编号']} 吃水 {draft}m 不合理"
            assert b["泊位编号"].startswith("BERT-"), f"泊位编号格式错误: {b['泊位编号']}"

    def test_vessel_declare_has_realistic_ships(self):
        """船舶申报包含真实船名和IMO编号"""
        vessels = SEED_ROWS["vessel_declare"]
        assert len(vessels) >= 5
        for v in vessels:
            assert v.get("IMO编号", "").startswith("IMO"), f"IMO编号格式错误: {v.get('IMO编号')}"
            draft = float(v.get("最大吃水", 0))
            assert 5.0 <= draft <= 20.0, f"船舶 {v['船名']} 吃水 {draft}m 不合理"

    def test_tide_windows_have_valid_times(self):
        """潮汐窗口有合理的时间范围"""
        tides = SEED_ROWS["tide_window"]
        assert len(tides) >= 3
        for t in tides:
            assert "2026-11" in t.get("窗口日期", ""), f"窗口日期格式错误: {t.get('窗口日期')}"
            start = t.get("可通航时段开始", "")
            end = t.get("可通航时段结束", "")
            assert start < end, f"可通航时段开始应早于结束: {start} >= {end}"
            draft = float(t.get("通航吃水限制", 0))
            assert draft > 0, f"通航吃水限制应为正数: {draft}"

    def test_hazard_declare_has_valid_un_numbers(self):
        """危品申报有有效UN编号"""
        hazards = SEED_ROWS["hazard_declare"]
        for h in hazards:
            un_no = h.get("联合国编号", "")
            assert un_no.startswith("UN"), f"联合国编号应以UN开头: {un_no}"

    def test_demurrage_has_valid_rates(self):
        """滞期计算有合理费率"""
        dems = SEED_ROWS["demurrage_calc"]
        assert len(dems) >= 2
        for d in dems:
            rate = float(d.get("滞期费率", 0))
            assert rate > 0, f"滞期费率应为正数: {rate}"

    def test_abnormal_marking_consistent(self):
        """异常标记一致：abnormal=True的记录有合理的异常原因"""
        for name, rows in SEED_ROWS.items():
            for row in rows:
                if row["abnormal"]:
                    supplement = row.get("补充说明", "")
                    status = row.get("status", "")
                    # At least one of the abnormal indicators should be present
                    assert supplement or status == "待确认", (
                        f"{name} id={row['id']} marked abnormal but has no explanation"
                    )