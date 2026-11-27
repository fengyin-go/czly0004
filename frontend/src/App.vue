<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">港口船舶靠泊调度与理货台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">调度员根据泊位状态与潮汐窗口编排靠泊计划，引航员确认引航任务与拖轮配置，理货员按舱单逐票核验装卸进度并在完工后签收交接。</span>
        <span class="head-user">当前值班：业务协作组</span>
      </header>
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "泊位状态", path: "/berth_status" }, { label: "船舶申报", path: "/vessel_declare" }, { label: "潮汐窗口", path: "/tide_window" }, { label: "靠泊计划", path: "/berth_plan" }, { label: "引航任务", path: "/pilot_task" }, { label: "拖轮配置", path: "/tug_arrange" }, { label: "舱单核验", path: "/manifest_check" }, { label: "工班安排", path: "/stevedore_shift" }, { label: "货物理货", path: "/cargo_tally" }, { label: "工班交接", path: "/shift_handover" }, { label: "残损报告", path: "/damage_report" }, { label: "危品申报", path: "/hazard_declare" }, { label: "通关放行", path: "/customs_clear" }, { label: "堆场分配", path: "/yard_allocate" }, { label: "加油服务", path: "/bunker_service" }, { label: "系缆检查", path: "/mooring_check" }, { label: "滞期计算", path: "/demurrage_calc" }, { label: "完工报告", path: "/completion_report" }]
</script>
