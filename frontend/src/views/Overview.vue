<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>港口运营概览</h2>
        <p class="page-desc">实时监控泊位、船舶、计划、理货等核心业务指标</p>
      </div>
    </header>

    <!-- 看板卡片 -->
    <div class="stat-row">
      <article class="stat-card">
        <span class="stat-label">总泊位</span>
        <strong class="stat-value">{{ berthSummary.total }}</strong>
        <div class="stat-detail">
          <span class="tag tag-green">空闲 {{ berthSummary.available }}</span>
          <span class="tag tag-blue">占用 {{ berthSummary.occupied }}</span>
          <span class="tag tag-red" v-if="berthSummary.maintenance > 0">维修 {{ berthSummary.maintenance }}</span>
        </div>
      </article>
      <article class="stat-card">
        <span class="stat-label">船舶申报</span>
        <strong class="stat-value">{{ vesselSummary.total_declared }}</strong>
        <div class="stat-detail">
          <span class="tag tag-green">已确认 {{ vesselSummary.confirmed }}</span>
          <span class="tag tag-orange" v-if="vesselSummary.pending > 0">待处理 {{ vesselSummary.pending }}</span>
        </div>
      </article>
      <article class="stat-card">
        <span class="stat-label">靠泊计划</span>
        <strong class="stat-value">{{ planSummary.confirmed }}</strong>
        <div class="stat-detail">
          <span class="tag tag-blue">已确认 {{ planSummary.confirmed }}</span>
          <span class="tag tag-green">进行中 {{ planSummary.in_progress }}</span>
        </div>
      </article>
      <article class="stat-card">
        <span class="stat-label">理货状态</span>
        <strong class="stat-value">{{ cargoSummary.completed }}</strong>
        <div class="stat-detail">
          <span class="tag tag-green">已完成 {{ cargoSummary.completed }}</span>
          <span class="tag tag-red" v-if="cargoSummary.with_damage > 0">含残损 {{ cargoSummary.with_damage }}</span>
        </div>
      </article>
    </div>

    <!-- 泊位占用状态 -->
    <section class="panel">
      <h3>泊位状态</h3>
      <table class="data-table">
        <thead>
          <tr>
            <th>泊位编号</th>
            <th>类型</th>
            <th>最大吃水</th>
            <th>当前状态</th>
            <th>占用船舶</th>
            <th>岸桥配置</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="b in berths" :key="b['泊位编号']">
            <td>{{ b['泊位编号'] }}</td>
            <td>{{ b['泊位类型'] }}</td>
            <td>{{ b['最大吃水'] }}m</td>
            <td>
              <span :class="berthStatusClass(b['当前状态'])">{{ b['当前状态'] }}</span>
            </td>
            <td>{{ b['占用船舶'] || '-' }}</td>
            <td>{{ b['岸桥配置'] }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <!-- 在港船舶 -->
    <section class="panel">
      <h3>在港船舶</h3>
      <table class="data-table">
        <thead>
          <tr>
            <th>船名</th>
            <th>船舶类型</th>
            <th>吨位</th>
            <th>最大吃水</th>
            <th>核准泊位</th>
            <th>预计到港</th>
            <th>装载状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="v in vessels" :key="v['IMO编号']">
            <td>{{ v['船名'] }}</td>
            <td>{{ v['船舶类型'] }}</td>
            <td>{{ v['总吨'] }}吨</td>
            <td>{{ v['最大吃水'] }}m</td>
            <td>{{ v['核准泊位'] }}</td>
            <td>{{ v['预计到港'] }}</td>
            <td>{{ v['装载状态'] }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <!-- 模块状态表 -->
    <section class="panel">
      <h3>业务模块总览</h3>
      <table class="data-table">
        <thead>
          <tr><th>业务模块</th><th>记录总数</th><th>待处理</th><th>异常量</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in moduleRows" :key="row.name">
            <td>{{ row.name }}</td>
            <td>{{ row.created }}</td>
            <td>
              <span :class="row.pending > 0 ? 'tag tag-orange' : ''">{{ row.pending }}</span>
            </td>
            <td>
              <span :class="row.abnormal > 0 ? 'tag tag-red' : 'tag tag-green'">{{ row.abnormal }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { fetchJson } from '@/api/client'

type Overview = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

type Dashboard = {
  berth_summary: { total: number; available: number; occupied: number; maintenance: number }
  vessel_summary: { total_declared: number; confirmed: number; pending: number }
  plan_summary: { total: number; confirmed: number; in_progress: number }
  cargo_summary: { total_tallies: number; completed: number; with_damage: number }
  hazard_summary: { total: number; confirmed: number }
}

const moduleRows = ref<Overview['modules']>([])
const dashboard = ref<Dashboard>({
  berth_summary: { total: 0, available: 0, occupied: 0, maintenance: 0 },
  vessel_summary: { total_declared: 0, confirmed: 0, pending: 0 },
  plan_summary: { total: 0, confirmed: 0, in_progress: 0 },
  cargo_summary: { total_tallies: 0, completed: 0, with_damage: 0 },
  hazard_summary: { total: 0, confirmed: 0 },
})

const berths = ref<any[]>([])
const vessels = ref<any[]>([])

const berthSummary = computed(() => dashboard.value.berth_summary)
const vesselSummary = computed(() => dashboard.value.vessel_summary)
const planSummary = computed(() => dashboard.value.plan_summary)
const cargoSummary = computed(() => dashboard.value.cargo_summary)

function berthStatusClass(status: string) {
  if (status === '空闲') return 'tag tag-green'
  if (status === '占用') return 'tag tag-blue'
  if (status === '维修') return 'tag tag-red'
  return ''
}

onMounted(async () => {
  try {
    const [overviewData, dashboardData, berthData, vesselData] = await Promise.all([
      fetchJson<Overview>('/api/overview'),
      fetchJson<Dashboard>('/api/dashboard'),
      fetchJson<any>('/api/berth_status?size=200'),
      fetchJson<any>('/api/vessel_declare?size=200'),
    ])
    moduleRows.value = overviewData.modules
    dashboard.value = dashboardData
    berths.value = berthData.items || []
    vessels.value = vesselData.items || []
  } catch {
    moduleRows.value = []
  }
})
</script>

<style scoped>
.stat-detail {
  display: flex;
  gap: 6px;
  margin-top: 8px;
  flex-wrap: wrap;
}
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}
.tag-green { background: #e6f7e6; color: #1a7a1a; }
.tag-blue { background: #e6f0ff; color: #1a5faa; }
.tag-red { background: #ffe6e6; color: #aa1a1a; }
.tag-orange { background: #fff3e6; color: #aa5a1a; }
.panel {
  margin-top: 24px;
}
.panel h3 {
  font-size: 16px;
  margin-bottom: 12px;
  color: var(--color-text-primary);
}
</style>