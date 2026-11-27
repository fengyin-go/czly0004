"""API 集成测试：业务接口的端到端验证。"""
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


class TestHealthAndOverview:
    """基础接口测试"""

    def test_health_ok(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["modules"] == 18

    def test_overview(self, client):
        r = client.get("/api/overview")
        assert r.status_code == 200
        data = r.json()
        assert len(data["cards"]) == 4
        assert len(data["modules"]) == 18


class TestDashboardAPI:
    """看板API测试"""

    def test_dashboard(self, client):
        r = client.get("/api/dashboard")
        assert r.status_code == 200
        data = r.json()
        assert "berth_summary" in data
        assert "vessel_summary" in data
        assert "plan_summary" in data

    def test_dashboard_numbers(self, client):
        r = client.get("/api/dashboard")
        data = r.json()
        assert data["berth_summary"]["total"] == 5
        assert data["vessel_summary"]["total_declared"] == 6
        assert data["plan_summary"]["confirmed"] > 0


class TestWorkflowAPI:
    """业务工作流API测试"""

    def test_workflow_for_vessel(self, client):
        r = client.get("/api/workflow?vessel=振华23号")
        assert r.status_code == 200
        data = r.json()
        assert data["vessel"] is not None
        assert data["vessel"]["船名"] == "振华23号"
        assert len(data["berth_plans"]) >= 1
        assert len(data["manifests"]) >= 1
        assert data["pilot_task"] is not None

    def test_workflow_missing_vessel(self, client):
        r = client.get("/api/workflow")
        assert r.status_code == 200
        data = r.json()
        assert "error" in data

    def test_workflow_nonexistent_vessel(self, client):
        r = client.get("/api/workflow?vessel=不存在的船")
        assert r.status_code == 200
        data = r.json()
        assert "未找到" in data["error"]


class TestBusinessValidationAPI:
    """业务校验API测试"""

    def test_check_draft_pass(self, client):
        r = client.get("/api/business/check-draft?vessel_draft=13.0&berth_code=BERT-A01")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True

    def test_check_draft_fail(self, client):
        r = client.get("/api/business/check-draft?vessel_draft=17.2&berth_code=BERT-A01")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is False

    def test_check_draft_nonexistent_berth(self, client):
        r = client.get("/api/business/check-draft?vessel_draft=10.0&berth_code=BERT-Z99")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is False


class TestTideAvailabilityAPI:
    """潮汐可用性API测试"""

    def test_available_tides(self, client):
        r = client.get("/api/tide/available?draft=15.8")
        assert r.status_code == 200
        tides = r.json()
        assert len(tides) > 0
        for t in tides:
            assert float(t["通航吃水限制"]) >= 15.8

    def test_no_tide_for_deep_draft(self, client):
        r = client.get("/api/tide/available?draft=25.0")
        assert r.status_code == 200
        tides = r.json()
        assert len(tides) == 0


class TestModuleCRUD:
    """模块CRUD API测试"""

    def test_list_berths(self, client):
        r = client.get("/api/berth_status")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 5
        assert len(data["items"]) > 0

    def test_list_vessels(self, client):
        r = client.get("/api/vessel_declare")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 6

    def test_get_single_entry(self, client):
        r = client.get("/api/berth_status/1")
        assert r.status_code == 200
        data = r.json()
        assert data["泊位编号"] == "BERT-A01"

    def test_get_nonexistent_entry(self, client):
        r = client.get("/api/berth_status/99999")
        assert r.status_code == 404

    def test_create_entry(self, client):
        r = client.post("/api/berth_status", json={
            "values": {
                "泊位编号": "BERT-TEST",
                "最大吃水": 14.5,
                "当前状态": "空闲",
            }
        })
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True

    def test_create_entry_missing_required(self, client):
        r = client.post("/api/vessel_declare", json={
            "values": {"船名": "测试船"}
        })
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is False
        assert "缺少必填字段" in data["message"]

    def test_filter_by_status(self, client):
        r = client.get("/api/berth_status?status=已确认")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 4  # 4 confirmed berths

    def test_run_action(self, client):
        """测试业务动作执行"""
        r = client.post("/api/vessel_declare/4/actions", json={"action": "确认申报"})
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["entry"]["status"] == "已确认"

    def test_export_csv(self, client):
        r = client.get("/api/berth_status/export")
        assert r.status_code == 200
        assert "text/csv" in r.headers["content-type"]


class TestBusinessFlowAPI:
    """端到端业务流程API测试"""

    def test_full_workflow_振华23号(self, client):
        """振华23号完整业务流程跟踪"""
        # 1. 船舶信息
        r = client.get("/api/vessel_declare?keyword=振华23号")
        data = r.json()
        assert data["total"] == 1
        vessel = data["items"][0]
        assert vessel["船名"] == "振华23号"
        assert vessel["status"] == "已确认"

        # 2. 靠泊计划
        r = client.get("/api/berth_plan?keyword=振华23号")
        data = r.json()
        assert data["total"] == 1
        plan = data["items"][0]
        assert plan["泊位编号"] == "BERT-A01"

        # 3. 工作流
        r = client.get("/api/workflow?vessel=振华23号")
        wf = r.json()
        assert wf["pilot_task"] is not None
        assert len(wf["cargo_tallies"]) > 0