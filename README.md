# IP Copilot · 知识产权管理工作台

> 一个面向专利/软著密集型团队的一站式知识产权管理系统。
> 统一台账、过程留痕、责任到人、期限预警，让 Excel 里散落的资产回到一张图。

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Vue](https://img.shields.io/badge/Vue-3-42b883)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-teal)
![TypeScript](https://img.shields.io/badge/TypeScript-5-blue)
![SQLite](https://img.shields.io/badge/SQLite-3-755847)
![Alembic](https://img.shields.io/badge/Alembic-migrations-9cf)
![Element Plus](https://img.shields.io/badge/Element%2B-UI-green)

![工作台总览](./Dashboard.png)

---

## 为什么做这件事

传统 Excel 台账的痛点：
- **状态覆盖，过程无痕**：交接、补正、答复反复改一张表，历史版本靠文件名区分
- **期限盲区**：答复、补正、缴费、复审的官方截止日散落在代理机构邮件和微信里
- **责任追踪成本高**：翻聊天记录找是谁、在哪天、处理到了哪一步
- **统计口径不一**：各部门各有一张"汇总表"，导出时互相矛盾

IP Copilot 把专利全生命周期拉进一个工作台，**离线运行**、**不依赖 AI/商业 API**，任何外部服务中断都不阻断核心业务。

---

## 核心功能

| 模块 | 一句话 | 亮点 |
|------|--------|------|
| 📋 台账管理 | 案件清单、筛选、批量处理 | 按类型/公司/中心/阶段/负责人多维筛选；终态自动聚合；Excel 导入自动同步字典 |
| 🔄 流程操作 | 阶段推进、法律状态联动（案件详情内） | 字典驱动法律状态，按专利生命周期排序（待核实 → 申请中 → 已受理 → 有效 → 被驳回/失效） |
| 📅 期限预警 | 官方期限 + 内部截止日 | 实时计算剩余天数；钉钉群机器人定时推送；过期/临期/待核实分级展示 |
| ✅ 待办复核 | 任务指派、复核工作台 | 待办卡片式展示；复核记录时间轴留痕 |
| 📊 数据概览 | 仪表盘 + 导出 | ECharts 可视化；导出 .xlsx 内嵌图表 |
| ⚙️ 系统设置 | 字段字典、流程阶段、流程模板 | 命名阶段序列的流程模板卡片化竖排展示，可指定给案件生命周期 |
| 👥 人员管理 | 角色权限、离职交接 | 一次性临时密码、密码策略、钉钉扫码绑定、多设备会话管理与强制下线 |
| 🤖 AI 助手 | 可选开关，默认关闭 | 抽象 Provider 层，无外部依赖时回退规则引擎 |

---

## 界面一览

**工作台概览** — 资产统计、生命周期分布、授权率与案件流程链一屏尽收

![工作台概览](./UI/01-工作台概览.png)

**案件列表** — 多维筛选，快速定位

![案件列表](./UI/02-案件列表.png)

**新建案件** — 结构化录入，字典驱动

![新建案件](./UI/03-新建案件.png)

**案件详情** — 完整过程留痕，任何人都能追溯

![案件详情](./UI/04-案件详情.png)

**期限管理** — 案件流程 / 缴费期限双类分开管理，预警分轨

![期限管理](./UI/06-期限管理.png)

**待办事项** — 到期事项聚合 + 筛选工作台

![待办事项](./UI/07-待办事项.png)

**AI 助手** — 可选开关，默认关闭

![AI 助手](./UI/08-AI助手.png)

---

## 技术栈

```
前端      Vue 3 + Vite + TypeScript + Element Plus + Pinia + ECharts
后端      Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic
数据      SQLite（生产可平滑迁移 MySQL）
集成      钉钉/企微群机器人 Webhook（加签）、Excel (openpyxl / xlrd)
测试      pytest（后端）、Vitest（前端）
```

---

## 架构设计

```
┌─────────────────────────────────────────────────────┐
│  Vue 3 SPA (Vite)  ←── Pinia 状态  ←──  Element Plus │
│  /api/v1  (Fetch + 统一错误处理 + X-AI-Report 头)    │
└────────────────────────┬────────────────────────────┘
                         │ FastAPI + Pydantic v2
┌────────────────────────▼────────────────────────────┐
│  应用服务层                                          │
│  ┌───────────┬──────────┬───────────┬─────────────┐  │
│  │ IpService │ ImportSvc│ NotifySvc │ ExportSvc   │  │
│  └───────────┴──────────┴───────────┴─────────────┘  │
│  · 事务边界 + 状态机校验                             │
│  · UTC 写入 / 本地时区展示（time.ParseServerDateTime）│
│  · 幂等键：通知事件 key = type + asset_id + date     │
└────────────────────────┬────────────────────────────┘
                         │ SQLAlchemy 2.0 ORM
┌────────────────────────▼────────────────────────────┐
│  SQLite (PRAGMA foreign_keys=ON)                    │
│  Alembic 统一迁移（已到 0031）                        │
│  核心表：ip_assets · asset_transitions · deadlines    │
│         · review_items · notify_channels ·           │
│           notify_deliveries                          │
└─────────────────────────────────────────────────────┘
```

### 工程要点

| 要点 | 设计 |
|------|------|
| 时间统一 | 后端 `utcnow()` 写入 UTC，前端 `parseServerDateTime()` 补 Z 后按本地解析，杜绝跨时区显示差 8 小时 |
| 法律状态字典驱动 | 阶段 → 法律状态完全由配置映射，字典排序即 UI 顺序，改一处全局生效 |
| 异步路由不阻塞 | openpyxl / matplotlib 等同步重活用 `run_in_threadpool` 包装，独立 SessionLocal |
| 数据库迁移 | Alembic 迁移打通历史；废弃启动时临时补列脚本，schema 变更一律走 migration |
| 通知安全 | 密钥前端不可见（只返回 `has_secret` 布尔标记）；支持钉钉 HMAC-SHA256 加签 |
| 幂等投递 | 通知事件 ref_key = `event:asset_id:date`，同渠道同一天只推一次；失败可重试 |
| 脏数据降级 | AI 返回结构异常时 `_normalize_analysis()` 收敛返回 None，不把脏数据带到 Excel |

---

## 快速上手

### 环境要求

- Python 3.12+
- Node.js 20+
- Git

### 后端

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
cp ../.env.example ../.env        # 按需填入 AI API Key 等（留空可离线运行）
python -m uvicorn app.main:app --reload --port 8000
```

首次访问会自动写入默认字典、默认流程模板、默认工作流策略（`ensure_defaults()` 幂等）。管理员账号由 `backend/app/db/init_auth.py` 创建。

### 前端

```bash
cd frontend
npm install
npm run dev                       # 默认 http://localhost:5173
```

Vite 已配置 `/api` 代理到 `http://127.0.0.1:8000`。

### 生产部署（单端口）

前端已构建在 `frontend/dist/` 中，后端直接托管静态资源，单进程单端口即可运行：

```bash
pip install -r requirements.txt      # 根目录 requirements.txt（Python 3.12）
python main.py                       # 默认监听 0.0.0.0:$PORT（未设置时 3000）
```

### High Fashion AI 平台部署说明

- 入口：根目录 `main.py`（`Procfile`: `web: python main.py`），监听 `0.0.0.0:${PORT:-3000}`，前后端同源，前端请求统一走相对路径 `/api/v1/...`。
- 运行环境：Linux x64，Python 3.12（见 `.python-version`）；平台按根目录 `requirements.txt` 安装依赖，无需再执行前端构建。
- 持久化：根文件系统只读，运行期写入全部位于 `/data`（`/data/ip_copilot.db`、`/data/uploads`、`/data/backups`、`/data/logs`），缓存与临时文件写入 `/tmp`。这些路径可通过 `DATA_DIR`、`UPLOAD_DIR`、`BACKUP_DIR`、`LOG_DIR`、`DATABASE_URL` 覆盖。
- 初始数据：随包携带 `data/seed/ip_copilot.db`，首次启动且 `/data/ip_copilot.db` 不存在时自动复制到 `/data`，并执行 `alembic upgrade head`（已是最新时为快速空操作）。
- 可选环境变量：`AI_API_KEY`（留空则 AI 相关功能走本地规则兜底）、`AI_BASE_URL`、`AI_MODEL`、`AI_MODELS`、`PUBLIC_BASE_URL`、`DEVELOPMENT`（默认 `true`，Cookie 不带 Secure，HTTP/HTTPS 均可登录；平台统一 HTTPS 时可设为 `false`）。其余见 `.env.example`，不要提交真实 `.env`。

---

## 目录结构

```
ip-copilot/
├── backend/
│   ├── app/
│   │   ├── api/v1/        # REST 路由
│   │   ├── services/      # 业务服务层（ip / import / notify / export / auth）
│   │   ├── models/        # SQLAlchemy 模型
│   │   ├── schemas/       # Pydantic 请求/响应模型
│   │   ├── integrations/  # Provider 接口（钉钉 / 企微 bot）
│   │   ├── core/          # 配置、时间、权限
│   │   ├── db/            # Session、初始化脚本、seed
│   │   └── main.py        # FastAPI 入口
│   ├── alembic/versions/  # 数据库迁移脚本
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── views/         # 页面（Assets / Workflow / Settings / Overview ...）
│       ├── components/    # 复用组件（AppLayout / StatusTag / NotifySettingsPanel）
│       ├── stores/        # Pinia stores
│       ├── api/           # 统一 Fetch 客户端
│       ├── types/         # TypeScript 类型
│       └── utils/         # format / breadcrumb ...
├── docs/                  # PRD / 技术方案 / 开发计划 / UI 原型
├── UI/                    # 界面截图
├── runtime/               # 运行时数据（.gitignore 忽略）
├── .env.example           # 环境变量示例
└── .gitignore
```

---

## 文档导航

| 文档 | 内容 |
|------|------|
| [产品需求](./docs/01_IP%20Copilot_产品需求文档.md) | 业务背景、流程、功能清单（FR-01 ~ FR-09）、数据治理约定 |
| [技术方案](./docs/02_IP%20Copilot_技术方案.md) | 架构选型、数据模型、API 契约、事务与状态机设计 |
| [开发计划](./docs/03_IP%20Copilot_开发计划（分阶段）.md) | M0/M1 分阶段交付里程碑 |
| [UI 原型](./docs/04_IP%20Copilot_UI原型设计文档.md) | 页面结构、交互细节 |

---

## License

MIT
