# 港口船舶靠泊调度与理货台

调度员根据泊位状态与潮汐窗口编排靠泊计划，引航员确认引航任务与拖轮配置，理货员按舱单逐票核验装卸进度并在完工后签收交接。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 泊位状态 | `berth_status` | 泊位单 | 泊位编号、最大吃水、当前状态 |
| 船舶申报 | `vessel_declare` | 申报单 | 船名、呼号、总吨 |
| 潮汐窗口 | `tide_window` | 窗口单 | 窗口编号、高潮时刻、潮高预测 |
| 靠泊计划 | `berth_plan` | 计划单 | 船舶编号、泊位编号、计划靠泊 |
| 引航任务 | `pilot_task` | 引航单 | 船舶编号、引航员姓名、引航起点 |
| 拖轮配置 | `tug_arrange` | 拖轮单 | 拖轮编号、马力、配置时段 |
| 舱单核验 | `manifest_check` | 舱单单 | 船舶编号、提单号、货物品名 |
| 工班安排 | `stevedore_shift` | 工班单 | 计划编号、工班编号、作业岸桥 |
| 货物理货 | `cargo_tally` | 理货单 | 舱单编号、实卸件数、残损标记 |
| 工班交接 | `shift_handover` | 交接单 | 工班编号、交班进度、待作业票数 |
| 残损报告 | `damage_report` | 残损单 | 理货编号、残损类型、残损程度 |
| 危品申报 | `hazard_declare` | 危品单 | 联合国编号、危品类别、包装等级 |
| 通关放行 | `customs_clear` | 放行单 | 舱单编号、海关状态、查验要求 |
| 堆场分配 | `yard_allocate` | 分配单 | 货物品名、堆场区域、分配面积 |
| 加油服务 | `bunker_service` | 加油单 | 船舶编号、燃油类型、申请数量 |
| 系缆检查 | `mooring_check` | 检查单 | 泊位编号、缆绳根数、受力状态 |
| 滞期计算 | `demurrage_calc` | 滞期单 | 船舶编号、约定装卸率、实际用时 |
| 完工报告 | `completion_report` | 结船单 | 计划编号、实际靠泊、实际离泊 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
  `frontend/src/domain/<模块>.ts`，用于承载真实业务差异并维持36题位容量。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

领域：其它垂类行业
子方向：其他
