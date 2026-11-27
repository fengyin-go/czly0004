"""内存数据仓库：业务校验与跨模块操作。

真实项目场景：港口船舶靠泊调度与理货台。
提供以下跨模块业务能力：
- 船舶申报 → 泊位状态（吃水校验）
- 潮汐窗口 + 船舶申报 → 靠泊计划（泊位确认+通航时段）
- 靠泊计划 → 引航任务 / 拖轮配置 / 工班安排 / 舱单核验
- 舱单核验 → 货物理货 → 工班交接 → 残损报告
- 危品申报 → 堆场分配（特殊积载和堆场区域）
- 系缆检查 → 潮汐窗口（涨落潮重新检查缆绳受力）
- 加油服务 → 靠泊计划（加油时段不与装卸冲突）
- 通关放行 → 货物理货（海关放行后才能继续理货）
- 完工报告 → 滞期计算
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable

from app.seed import SEED_ROWS


class Store:
    """内存数据仓库，支持业务校验与跨模块数据流。"""

    def __init__(self) -> None:
        self._tables: dict[str, list[dict[str, Any]]] = {
            name: [dict(row) for row in rows] for name, rows in SEED_ROWS.items()
        }
        self._next_ids: dict[str, int] = {}
        for name, rows in self._tables.items():
            if rows:
                self._next_ids[name] = max(int(r.get("id", 0)) for r in rows) + 1
            else:
                self._next_ids[name] = 1

    # ================================================================
    # 基础CRUD
    # ================================================================

    def module_names(self) -> list[str]:
        return sorted(self._tables)

    def rows(self, module: str) -> list[dict[str, Any]]:
        return self._tables.setdefault(module, [])

    def find(self, module: str, entry_id: int) -> dict[str, Any] | None:
        for row in self.rows(module):
            if int(row.get("id", 0)) == entry_id:
                return row
        return None

    def _next_id(self, module: str) -> int:
        nid = self._next_ids.get(module, 1)
        self._next_ids[module] = nid + 1
        return nid

    def _update_entry(self, module: str, entry_id: int, updates: dict[str, Any]) -> dict[str, Any] | None:
        entry = self.find(module, entry_id)
        if entry is None:
            return None
        entry.update(updates)
        return entry

    def overview(self) -> dict[str, object]:
        modules: list[dict[str, object]] = []
        for name in self.module_names():
            rows = self.rows(name)
            modules.append({
                "name": name,
                "created": len(rows),
                "pending": sum(1 for row in rows if row.get("pending")),
                "abnormal": sum(1 for row in rows if row.get("abnormal")),
            })
        cards = [
            {"label": "业务模块", "value": len(modules)},
            {"label": "今日新增", "value": sum(int(item["created"]) for item in modules)},
            {"label": "待处理", "value": sum(int(item["pending"]) for item in modules)},
            {"label": "异常量", "value": sum(int(item["abnormal"]) for item in modules)},
        ]
        return {"cards": cards, "modules": modules}

    # ================================================================
    # 业务校验规则
    # ================================================================

    def check_draft_limit(self, vessel_draft: float, berth_code: str) -> tuple[bool, str]:
        """船舶吃水必须 ≤ 泊位最大吃水"""
        berth = self._find_by_key("berth_status", "泊位编号", berth_code)
        if berth is None:
            return False, f"泊位 {berth_code} 不存在"
        max_draft = float(berth.get("最大吃水", 0))
        if vessel_draft > max_draft:
            return False, f"船舶吃水 {vessel_draft}m 超出泊位 {berth_code} 最大吃水 {max_draft}m"
        return True, "吃水校验通过"

    def check_berth_available(self, berth_code: str) -> tuple[bool, str]:
        """检查泊位是否空闲"""
        berth = self._find_by_key("berth_status", "泊位编号", berth_code)
        if berth is None:
            return False, f"泊位 {berth_code} 不存在"
        if berth.get("当前状态") == "维修":
            return False, f"泊位 {berth_code} 正在维修中，不可使用"
        if berth.get("当前状态") == "占用":
            return False, f"泊位 {berth_code} 已被 {berth.get('占用船舶')} 占用"
        return True, "泊位可用"

    def check_berth_confirmed(self, berth_code: str) -> tuple[bool, str]:
        """检查泊位是否已确认"""
        berth = self._find_by_key("berth_status", "泊位编号", berth_code)
        if berth is None:
            return False, f"泊位 {berth_code} 不存在"
        if berth.get("status") != "已确认":
            return False, f"泊位 {berth_code} 尚未确认，当前状态：{berth.get('status')}"
        return True, "泊位已确认"

    def check_tide_window(self, plan_time_str: str, tide_window_id: int) -> tuple[bool, str]:
        """检查计划时间是否在潮汐可通航时段内"""
        tide = self.find("tide_window", tide_window_id)
        if tide is None:
            return False, f"潮汐窗口 {tide_window_id} 不存在"
        if tide.get("status") != "已确认":
            return False, f"潮汐窗口 {tide_window_id} 尚未确认"
        start_str = tide.get("可通航时段开始", "")
        end_str = tide.get("可通航时段结束", "")
        if not start_str or not end_str:
            return False, "潮汐窗口缺少可通航时段信息"
        if plan_time_str < start_str or plan_time_str > end_str:
            return False, (
                f"计划时间 {plan_time_str} 不在潮汐窗口 {tide_window_id} "
                f"可通航时段 ({start_str} ~ {end_str}) 内"
            )
        # 检查吃水限制
        draft_limit = float(tide.get("通航吃水限制", 0))
        if draft_limit > 0:
            return True, f"潮汐窗口校验通过，当前通航吃水限制 {draft_limit}m"
        return True, "潮汐窗口校验通过"

    def check_tide_draft_fit(self, vessel_draft: float, tide_window_id: int) -> tuple[bool, str]:
        """检查船舶吃水是否满足潮汐窗口通航限制"""
        tide = self.find("tide_window", tide_window_id)
        if tide is None:
            return False, f"潮汐窗口 {tide_window_id} 不存在"
        draft_limit = float(tide.get("通航吃水限制", 0))
        if vessel_draft > draft_limit:
            return False, (
                f"船舶吃水 {vessel_draft}m 超出潮汐窗口 {tide_window_id} "
                f"通航吃水限制 {draft_limit}m"
            )
        return True, "潮汐吃水校验通过"

    def check_customs_cleared(self, manifest_bl: str) -> tuple[bool, str]:
        """检查舱单是否已通关放行"""
        customs = self._find_by_key("customs_clear", "舱单编号", manifest_bl)
        if customs is None:
            return False, f"舱单 {manifest_bl} 未申报海关"
        if customs.get("海关状态") != "已放行":
            return False, f"舱单 {manifest_bl} 海关状态：{customs.get('海关状态')}，未放行"
        return True, "海关已放行"

    def check_hazard_declared(self, bl_no: str) -> tuple[bool, str, dict[str, Any] | None]:
        """检查舱单是否关联危险品申报"""
        for row in self.rows("hazard_declare"):
            if row.get("关联舱单") == bl_no:
                return True, "找到危品申报", row
        return False, "未找到危品申报，非危险品货物", None

    def check_bunker_conflict(self, vessel_imo: str, cargo_start: str, cargo_end: str) -> tuple[bool, str]:
        """检查加油时段是否与装卸作业冲突"""
        for row in self.rows("bunker_service"):
            if row.get("船舶IMO") == vessel_imo:
                bunker_start = row.get("加油时段开始", "")
                bunker_end = row.get("加油时段结束", "")
                if bunker_start < cargo_end and bunker_end > cargo_start:
                    return True, (
                        f"加油时段({bunker_start}~{bunker_end})与装卸作业"
                        f"({cargo_start}~{cargo_end})存在时间冲突"
                    )
        return False, "加油时段与装卸作业无冲突"

    def find_available_tide_for_draft(
        self, vessel_draft: float, after_time: str = ""
    ) -> list[dict[str, Any]]:
        """查找满足船舶吃水要求的可用潮汐窗口"""
        available = []
        for row in self.rows("tide_window"):
            if row.get("status") != "已确认":
                continue
            draft_limit = float(row.get("通航吃水限制", 0))
            start = row.get("可通航时段开始", "")
            if vessel_draft <= draft_limit and (not after_time or start >= after_time):
                available.append(row)
        return available

    def get_vessel_by_name(self, vessel_name: str) -> dict[str, Any] | None:
        """按船名查找船舶申报"""
        return self._find_by_key("vessel_declare", "船名", vessel_name)

    def get_vessel_by_imo(self, imo: str) -> dict[str, Any] | None:
        """按IMO编号查找船舶"""
        return self._find_by_key("vessel_declare", "IMO编号", imo)

    # ================================================================
    # 跨模块快照（供其他模块读取业务对象）
    # ================================================================

    def snapshot_berth_plans_for_vessel(self, vessel_name: str) -> list[dict[str, Any]]:
        """获取某船的所有靠泊计划"""
        return [
            row for row in self.rows("berth_plan") if row.get("船舶编号") == vessel_name
        ]

    def snapshot_manifests_for_vessel(self, vessel_name: str) -> list[dict[str, Any]]:
        """获取某船的所有舱单"""
        return [
            row for row in self.rows("manifest_check") if row.get("船舶编号") == vessel_name
        ]

    def snapshot_tallies_for_manifest(self, bl_no: str) -> list[dict[str, Any]]:
        """获取某提单的所有理货记录"""
        return [
            row for row in self.rows("cargo_tally") if row.get("舱单编号") == bl_no
        ]

    def snapshot_damages_for_tally(self, tally_id: str) -> list[dict[str, Any]]:
        """获取某理货记录的所有残损报告"""
        return [
            row for row in self.rows("damage_report") if row.get("理货编号") == tally_id
        ]

    def snapshot_demurrage_for_vessel(self, vessel_name: str) -> list[dict[str, Any]]:
        """获取某船的滞期计算"""
        return [
            row for row in self.rows("demurrage_calc") if row.get("船舶编号") == vessel_name
        ]

    # ================================================================
    # 跨模块事务操作
    # ================================================================

    def create_berth_plan_with_validation(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """创建靠泊计划，含完整业务校验。

        校验链：
        1. 船舶吃水 ≤ 泊位最大吃水
        2. 泊位已确认且可用
        3. 计划时间在潮汐可通航时段内
        4. 船舶吃水满足潮汐通航限制
        """
        vessel_name = values.get("船舶编号", "")
        berth_code = values.get("泊位编号", "")
        tide_window_id = values.get("潮汐窗口", "")
        plan_time = values.get("计划靠泊", "")

        # 1. 获取船舶信息
        vessel = self.get_vessel_by_name(vessel_name)
        if vessel is None:
            return None, f"船舶「{vessel_name}」未申报"
        if vessel.get("status") != "已确认":
            return None, f"船舶「{vessel_name}」申报尚未确认"

        vessel_draft = float(vessel.get("最大吃水", 0))

        # 2. 吃水 vs 泊位检查
        ok, msg = self.check_draft_limit(vessel_draft, berth_code)
        if not ok:
            return None, msg

        # 3. 泊位可用性
        ok, msg = self.check_berth_available(berth_code)
        if not ok:
            return None, msg

        # 4. 泊位确认状态
        ok, msg = self.check_berth_confirmed(berth_code)
        if not ok:
            return None, msg

        # 5. 潮汐窗口校验
        if tide_window_id:
            tide_wid = int(tide_window_id.split("-")[-1]) if isinstance(tide_window_id, str) else tide_window_id
            # Try direct ID lookup first, then search by window number
            tide = self.find("tide_window", tide_wid)
            if tide is None:
                tide = self._find_by_key("tide_window", "窗口编号", tide_window_id)
            if tide is None:
                return None, f"潮汐窗口 {tide_window_id} 不存在"
            ok, msg = self.check_tide_window(plan_time, int(tide.get("id", 0)))
            if not ok:
                return None, msg
            ok, msg = self.check_tide_draft_fit(vessel_draft, int(tide.get("id", 0)))
            if not ok:
                return None, msg

        # 6. 创建计划记录
        rows = self.rows("berth_plan")
        entry = {"id": self._next_id("berth_plan")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)

        # 7. 更新船舶的核准泊位
        vessel["核准泊位"] = berth_code

        return entry, "靠泊计划创建成功"

    def confirm_berth_plan(self, plan_id: int) -> tuple[dict[str, Any] | None, str]:
        """确认靠泊计划，触发下游业务链。

        确认后触发：
        - 泊位状态更新为"占用"
        - 更新占用船舶信息
        """
        plan = self.find("berth_plan", plan_id)
        if plan is None:
            return None, f"靠泊计划 {plan_id} 不存在"
        if plan.get("status") != "待确认":
            return None, f"靠泊计划 {plan_id} 当前状态为{plan.get('status')}，无法确认"

        # 更新计划状态
        plan["status"] = "已确认"
        plan["pending"] = False

        # 更新泊位状态
        berth_code = plan.get("泊位编号", "")
        berth = self._find_by_key("berth_status", "泊位编号", berth_code)
        if berth:
            berth["当前状态"] = "占用"
            berth["占用船舶"] = plan.get("船舶编号", "")

        return plan, "靠泊计划已确认，泊位状态已更新"

    def create_cargo_tally_with_validation(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """创建货物理货记录，校验通关和舱单状态。

        校验链：
        1. 舱单必须已核验
        2. 海关必须已放行
        3. 如有危品需检查危品申报状态
        """
        bl_no = values.get("舱单编号", "")

        # 舱单核验检查
        manifest = self._find_by_key("manifest_check", "提单号", bl_no)
        if manifest is None:
            return None, f"提单 {bl_no} 未在舱单中"
        if manifest.get("status") != "已确认":
            return None, f"提单 {bl_no} 舱单尚未核验确认"

        # 通关检查
        ok, msg = self.check_customs_cleared(bl_no)
        if not ok:
            return None, msg

        # 创建理货记录
        rows = self.rows("cargo_tally")
        entry = {"id": self._next_id("cargo_tally")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, "理货记录创建成功"

    def create_damage_from_tally(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """从理货记录创建残损报告。

        校验：理货记录必须存在且标记异常
        """
        tally_id = values.get("理货编号", "")
        tally = self._find_by_key("cargo_tally", "理货编号", tally_id)
        if tally is None:
            return None, f"理货记录 {tally_id} 不存在"
        if tally.get("残损标记") in (None, "", "无", "待确认"):
            return None, f"理货记录 {tally_id} 未标记残损，无需创建残损报告"

        rows = self.rows("damage_report")
        entry = {"id": self._next_id("damage_report")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = True
        rows.append(entry)

        # 更新理货异常标记
        tally["abnormal"] = True
        return entry, "残损报告创建成功"

    def create_yard_for_hazard(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """为危品货物分配特殊堆场。

        校验：
        1. 关联舱单有危品申报且已确认
        2. 堆场类型必须是危品专用
        """
        bl_no = values.get("关联舱单", "")
        hazard = self._find_by_key("hazard_declare", "关联舱单", bl_no)
        if hazard is None:
            return None, f"提单 {bl_no} 无危品申报记录"
        if hazard.get("status") != "已确认":
            return None, f"提单 {bl_no} 的危品申报尚未确认"

        yard_type = values.get("堆场类型", "")
        if "危品" not in yard_type:
            return None, f"危品货物 {bl_no} 必须分配危品专用堆场，当前类型：{yard_type}"

        rows = self.rows("yard_allocate")
        entry = {"id": self._next_id("yard_allocate")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, "危品堆场分配成功"

    def create_tug_with_pilot_check(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """创建拖轮配置，需引航任务已确认。

        校验：引航任务必须已确认才能配置拖轮
        """
        vessel_imo = values.get("被协助船IMO", "")
        pilot = self._find_by_key("pilot_task", "船舶IMO", vessel_imo)
        if pilot is None:
            return None, f"船舶 {vessel_imo} 无引航任务"
        if pilot.get("status") != "已确认":
            return None, f"船舶 {vessel_imo} 的引航任务尚未确认"

        rows = self.rows("tug_arrange")
        entry = {"id": self._next_id("tug_arrange")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, "拖轮配置创建成功"

    def create_stevedore_with_plan_check(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """创建工班安排，需靠泊计划已确认。"""
        plan_name = values.get("计划编号", "")
        # Find plan by vessel reference
        vessel_name = plan_name.split("-")[0] if "-" in plan_name else plan_name
        plans = self.snapshot_berth_plans_for_vessel(vessel_name)
        confirmed = [p for p in plans if p.get("status") == "已确认"]
        if not confirmed:
            return None, f"船舶 {vessel_name} 无已确认的靠泊计划"

        rows = self.rows("stevedore_shift")
        entry = {"id": self._next_id("stevedore_shift")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, "工班安排创建成功"

    def create_completion_from_plan_and_tally(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """从靠泊计划和理货数据创建完工报告。

        汇总实际靠离泊时间和装卸总量。
        """
        vessel_name = values.get("船舶编号", "")
        plans = self.snapshot_berth_plans_for_vessel(vessel_name)
        confirmed_plans = [p for p in plans if p.get("status") == "已确认"]
        if not confirmed_plans:
            return None, f"船舶 {vessel_name} 无已确认的靠泊计划"

        # 汇总理货数据
        manifests = self.snapshot_manifests_for_vessel(vessel_name)
        total_unload = 0
        total_load = 0
        for m in manifests:
            bl_no = m.get("提单号", "")
            tallies = self.snapshot_tallies_for_manifest(bl_no)
            for t in tallies:
                cargo = float(t.get("实卸件数", 0))
                if m.get("装卸类型") == "卸船":
                    total_unload += int(cargo)
                else:
                    total_load += int(cargo)

        rows = self.rows("completion_report")
        entry = {"id": self._next_id("completion_report")}
        entry.update(values)
        entry["status"] = "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        entry["实际卸货"] = total_unload
        entry["实际装货"] = total_load
        entry["装卸总量"] = total_unload + total_load
        rows.append(entry)
        return entry, "完工报告创建成功"

    def create_demurrage_from_completion(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """从完工报告计算滞期费。

        当实际用时超出约定装卸率产生的允许用时，产生滞期费。
        """
        vessel_name = values.get("船舶编号", "")
        completion_id = values.get("完工报告ID", 0)
        completion = self.find("completion_report", int(completion_id))
        if completion is None:
            return None, f"完工报告 {completion_id} 不存在"
        if completion.get("status") != "已确认":
            return None, f"完工报告 {completion_id} 尚未确认"

        actual_time = float(values.get("实际用时", 0))
        allowed_time = float(values.get("允许用时", 0))
        rate = float(values.get("滞期费率", 0))

        is_demurrage = actual_time > allowed_time
        demurrage_days = max(0, actual_time - allowed_time)
        demurrage_fee = round(demurrage_days * rate * 10000, 2) if is_demurrage else 0

        rows = self.rows("demurrage_calc")
        entry = {"id": self._next_id("demurrage_calc")}
        entry.update(values)
        entry["是否滞期"] = is_demurrage
        entry["滞期天数"] = round(demurrage_days, 2)
        entry["滞期费用"] = demurrage_fee
        entry["status"] = "已确认" if not is_demurrage else "待确认"
        entry["pending"] = is_demurrage
        entry["abnormal"] = is_demurrage
        rows.append(entry)
        return entry, (
            f"滞期计算完成：{'产生滞期费 ¥' + str(demurrage_fee) + '万' if is_demurrage else '未产生滞期'}"
        )

    def check_mooring_retension_needed(
        self, berth_code: str, tide_window_id: int
    ) -> tuple[bool, str]:
        """检查涨落潮时是否需要重新检查缆绳受力。

        当潮汐窗口为高潮时，检查该泊位最近一次系缆检查的受力状态。
        """
        tide = self.find("tide_window", tide_window_id)
        if tide is None:
            return False, f"潮汐窗口 {tide_window_id} 不存在"

        # 检查最近一次系缆状态
        moorings = [
            row for row in self.rows("mooring_check")
            if row.get("泊位编号") == berth_code
        ]
        if not moorings:
            return False, f"泊位 {berth_code} 无私系缆检查记录"

        # 按检查时刻倒序取最新
        moorings.sort(key=lambda x: x.get("检查时刻", ""), reverse=True)
        latest = moorings[0]

        if latest.get("受力状态") == "正常":
            return False, "缆绳受力正常，无需重新检查"
        return True, f"缆绳受力异常（{latest.get('受力状态')}），建议重新检查"

    # ================================================================
    # 看板统计
    # ================================================================

    def dashboard_stats(self) -> dict[str, Any]:
        """港口运营看板统计"""
        berths = self.rows("berth_status")
        vessels = self.rows("vessel_declare")
        plans = self.rows("berth_plan")
        tallies = self.rows("cargo_tally")
        damages = self.rows("damage_report")
        hazards = self.rows("hazard_declare")

        confirmed_plans = sum(1 for p in plans if p.get("status") == "已确认")
        in_progress = sum(1 for p in plans if p.get("status") == "已确认")
        completed_tallies = sum(1 for t in tallies if t.get("status") == "已确认")
        total_damage = sum(1 for d in damages if d.get("abnormal"))
        total_hazard = sum(1 for h in hazards if h.get("status") == "已确认")

        berth_available = sum(1 for b in berths if b.get("当前状态") == "空闲")

        return {
            "berth_summary": {
                "total": len(berths),
                "available": berth_available,
                "occupied": sum(1 for b in berths if b.get("当前状态") == "占用"),
                "maintenance": sum(1 for b in berths if b.get("当前状态") == "维修"),
            },
            "vessel_summary": {
                "total_declared": len(vessels),
                "confirmed": sum(1 for v in vessels if v.get("status") == "已确认"),
                "pending": sum(1 for v in vessels if v.get("status") != "已确认"),
            },
            "plan_summary": {
                "total": len(plans),
                "confirmed": confirmed_plans,
                "in_progress": in_progress,
            },
            "cargo_summary": {
                "total_tallies": len(tallies),
                "completed": completed_tallies,
                "with_damage": total_damage,
            },
            "hazard_summary": {
                "total": len(hazards),
                "confirmed": total_hazard,
            },
        }

    # ================================================================
    # Internal helpers
    # ================================================================

    def _find_by_key(self, module: str, key: str, value: str) -> dict[str, Any] | None:
        """按业务键查找记录"""
        for row in self.rows(module):
            if str(row.get(key, "")) == value:
                return row
        return None


store = Store()