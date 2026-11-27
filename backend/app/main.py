"""港口船舶靠泊调度与理货台 后端服务入口。

启动：uvicorn app.main:app --host 127.0.0.1 --port 8000
健康检查：GET /api/health
业务分析：GET /api/dashboard, GET /api/workflow
"""
from __future__ import annotations

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import ROUTERS
from app.store import store

app = FastAPI(title="港口船舶靠泊调度与理货台", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, object]:
    """健康检查"""
    return {"ok": True, "app": settings.app_name, "modules": len(store.module_names())}


@app.get("/api/overview")
def overview() -> dict[str, object]:
    """运营概览"""
    return store.overview()


@app.get("/api/dashboard")
def dashboard() -> dict[str, object]:
    """港口运营看板：泊位、船舶、计划、理货、危品核心指标"""
    return store.dashboard_stats()


@app.get("/api/workflow")
def workflow(vessel: str = Query(default="")) -> dict[str, object]:
    """查看某船的业务流程状态链

    返回：船舶申报 → 泊位状态 → 靠泊计划 → 引航 → 拖轮
         → 工班 → 舱单 → 理货 → 残损 → 通关 → 堆场
         → 加油 → 系缆 → 完工 → 滞期
    """
    if not vessel:
        return {"error": "请指定船名参数 ?vessel=船名"}

    vessel_data = store.get_vessel_by_name(vessel)
    if vessel_data is None:
        return {"error": f"船舶 {vessel} 未找到"}

    plans = store.snapshot_berth_plans_for_vessel(vessel)
    manifests = store.snapshot_manifests_for_vessel(vessel)
    damages = []
    tallies = []
    for m in manifests:
        bl_no = m.get("提单号", "")
        tallies.extend(store.snapshot_tallies_for_manifest(bl_no))
        for t in store.snapshot_tallies_for_manifest(bl_no):
            damages.extend(store.snapshot_damages_for_tally(t.get("理货编号", "")))

    demurrages = store.snapshot_demurrage_for_vessel(vessel)

    pilot = store._find_by_key("pilot_task", "船舶编号", vessel)
    tug = store._find_by_key("tug_arrange", "被协助船", vessel)

    return {
        "vessel": vessel_data,
        "berth_status": store._find_by_key("berth_status", "泊位编号", vessel_data.get("核准泊位", "")),
        "berth_plans": plans,
        "pilot_task": pilot,
        "tug_arrangement": tug,
        "manifests": manifests,
        "cargo_tallies": tallies,
        "damage_reports": damages,
        "completion_reports": [
            r for r in store.rows("completion_report")
            if r.get("船舶编号") == vessel
        ],
        "demurrage_calcs": demurrages,
    }


@app.get("/api/tide/available")
def available_tides(draft: float = Query(ge=0), after: str = Query(default="")) -> list[dict[str, object]]:
    """查找满足吃水要求的可用潮汐窗口"""
    return store.find_available_tide_for_draft(draft, after)


@app.get("/api/business/check-draft")
def check_vessel_draft(vessel_draft: float = Query(ge=0), berth_code: str = Query()):
    """校验船舶吃水是否满足泊位要求"""
    ok, msg = store.check_draft_limit(vessel_draft, berth_code)
    return {"ok": ok, "message": msg}


# 资源路由含 /api/{module}，必须放在固定路径之后注册
for module in ROUTERS:
    app.include_router(module.router)
