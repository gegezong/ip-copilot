# IP Copilot · 待办中心实施设计

> 本文是《待办复核自动化改造》方案的实施版，描述怎么落地。
> 实施状态：**已按本文完成开发**——数据层迁移 `0018_todo_center`、规则引擎、todos 接口与兼容层、通知切换、前端三栏待办中心均已落地；验收测试见 `backend/tests/test_todo_center.py`。
> 目标：把当前「复核列表 + 浏览器本地便签 + 期限提醒」三套割裂数据，收敛为案件驱动的统一待办中心，并在交互上借鉴钉钉「待办」的分类视图、卡片列表、筛选/批量与详情处理面板。

## 0. 实施边界与约定

| 项 | 约定 |
| --- | --- |
| 基线 | 当前 Alembic 已到 `0017_company_agency_dict`，本文新增迁移为 `0018_todo_center`，`down_revision = "0017_company_agency_dict"`。 |
| 命名 | 后端服务 `app/services/todo_service.py`，API `app/api/v1/todos.py`，Schema `app/schemas/todo.py`，前端页面 `views/TodosView.vue`，前端类型 `types/todo.ts`，Pinia store `stores/todos.ts`。 |
| 兼容 | 旧 `/reviews` 与 `ReviewsView.vue` 保留一个版本做兼容转发；路由 `/reviews` 重定向到 `/todos`。 |
| 时间 | 统一写 UTC（`app.core.time.utcnow()`），前端继续用既有的 `parseServerDateTime()` 展示本地时间。 |
| 权限 | 沿用 `main.py` 全局鉴权：写操作仅管理员可用；`can_decide` 由后端按 reviewer/管理员二次判定。 |
| 样式 | 沿用 `styles/theme.css` 的 `--fs-*`、`--surface`、`--line`、`--primary` 等变量，禁止在组件里写裸 px 字号。 |
| 数据真实性 | 不再用 `seed.py` 手工造复核数据；演示数据也必须经规则引擎生成。 |

---

## 1. 数据库字段

### 1.1 模型总览

```
ip_assets (现有)
   │
   ├──< tasks                 # 统一待办主表（由原 tasks 表扩展）
   │        ├── source_type=review  ──> review_items.todo_id
   │        ├── source_type=deadline ─> deadlines.id
   │        └── source_type=manual / material / system
   │
   ├──< review_items          # 复核详情，增加 todo_id、decided_by、勾选结果
   ├──< deadlines             # 官方/内部期限，保留原表，生成期限类待办
   └──< activities            # 所有生成/关闭/决策动作留痕

todo_tags                     # 标签字典（独立于 dict_options）
system_configs[key=todo_rules] # 规则配置 JSON
```

### 1.2 `tasks` 扩展为统一待办主表

保留表名 `tasks` 以减少迁移风险；`kind` 字段继续保留兼容旧展示，**`source_type` 成为权威来源字段**。

| 字段 | 类型 | 默认/约束 | 说明 |
| --- | --- | --- | --- |
| `id` | Integer | PK | 原字段。 |
| `asset_id` | Integer | FK → `ip_assets.id`，nullable | 手动便签可为空；系统生成待办必填。 |
| `title` | String(128) | NOT NULL | 原字段。 |
| `assignee` | String(64) | `""` | 原字段。主处理人：案件负责人或材料处理人。 |
| `reviewer` | String(64) | `""` | 新增。复核人显示名；仅 `source_type=review` 必填。 |
| `created_by` | String(64) | `"system"` | 新增。创建人显示名，系统生成写 `system`。 |
| `completed_by` | String(64) | `""` | 新增。完成/取消操作人显示名。 |
| `status` | String(16) | `"待处理"`，index | 原字段，扩展取值：`待处理 / 处理中 / 待复核 / 稍后处理 / 已完成 / 已取消`。 |
| `priority` | String(8) | `"普通"` | 原字段，取值 `高 / 普通 / 低`。 |
| `due_on` | Date | nullable | 原字段，语义改为**任务级内部截止日**。 |
| `kind` | String(32) | `"材料准备"` | 原字段，兼容旧值。 |
| `source_type` | String(24) | `"manual"`，index | 新增，取值 `review / deadline / material / manual / system`。 |
| `source_id` | Integer | nullable | 新增，指向 `review_items.id` / `deadlines.id`；手动为 NULL。 |
| `rule_key` | String(64) | `""` | 新增，生成它的规则 key，便于追溯与调优。 |
| `dedupe_key` | String(128) | nullable，**UNIQUE index** | 新增，幂等键；手动待办为 NULL（SQLite 允许多个 NULL）。 |
| `starred` | Boolean | `False` | 新增，星标。 |
| `tags` | Text | `"[]"` | 新增，标签名数组 JSON。 |
| `note` | Text | `""` | 新增，备注/处理说明。复核意见仍以 `review_items.note` 为准。 |
| `manual_override` | Boolean | `False` | 新增。用户手工改过标题/负责人/期限后为 True，规则引擎不再覆盖这些字段。 |
| `created_at` | DateTime | `func.now()` | 原字段。 |
| `updated_at` | DateTime | `func.now()`，`onupdate` | 新增。 |
| `completed_at` | DateTime | nullable | 新增。 |

新增索引：`ix_tasks_assignee(assignee)`、`ix_tasks_reviewer(reviewer)`、`ix_tasks_due_on(due_on)`、`ix_tasks_source(source_type, source_id)`、`uq_tasks_dedupe_key(dedupe_key)`。

### 1.3 `review_items` 扩展

| 字段 | 类型 | 默认/约束 | 说明 |
| --- | --- | --- | --- |
| `todo_id` | Integer | FK → `tasks.id`，nullable，index | 新增。关联统一待办主记录。 |
| `decided_by` | String(64) | `""` | 新增。决策人显示名，填 `request.state.user.display_name`。 |
| `checklist_checked` | Text | `"[]"` | 新增。与 `checklist` 等长的布尔数组 JSON。 |
| `due_on` | Date | nullable | 新增。冗余快照，展示时优先取 `tasks.due_on`；保留用于历史复核记录。 |

原 `status` 取值不变：`待复核 / 通过复核 / 退回修改`；`note`、`decided_at`、`checklist` 保持原义。

### 1.4 `todo_tags` 新表

| 字段 | 类型 | 默认/约束 | 说明 |
| --- | --- | --- | --- |
| `id` | Integer | PK | |
| `name` | String(32) | NOT NULL，UNIQUE | 标签名。 |
| `color` | String(16) | `""` | 复用 `theme.css` 色名，如 `blue / amber / green`。 |
| `sort_order` | Integer | `0` | 展示顺序。 |
| `enabled` | Boolean | `True` | 删除时改为禁用，不物理删除。 |
| `created_at` | DateTime | `func.now()` | |

### 1.5 迁移 `0018_todo_center` 要点

1. `op.add_column` 逐列新增上述字段，全部带 `server_default` 以兼容已有 SQLite 数据。
2. 创建 `todo_tags` 表与索引。
3. **数据回填（幂等）**：
   - 对每条 `review_items`：若 `todo_id` 为空，插入一条 `tasks`：`source_type='review'`、`source_id=review_items.id`、`status` 按 `待复核/通过复核/退回修改` 映射为 `待复核/已完成/已完成`、`assignee` 取关联案件 `owner`、`reviewer` 取 `workflow_policy.admins[0]` 或留空、`dedupe_key=f"legacy:review:{id}"`；再回写 `review_items.todo_id`。
   - 对每条存量 `tasks`：设置 `source_type='material'`（kind 为材料准备/进度跟进）或 `'manual'`，`dedupe_key=f"legacy:task:{id}"`。
4. `downgrade()` 逆序 drop column / index / table；SQLite 下逐列 `op.drop_column`。
5. 回填后运行 `PRAGMA foreign_keys=ON` 校验，确保 `review_items.todo_id` 无悬空引用。

---

## 2. 规则表配置

### 2.1 存放位置

沿用 `SystemConfig` 键值表，key 为 `todo_rules`，由 `settings_service.py` 提供 `get_todo_rules()` / `update_todo_rules()`，与 `annual_fee_rule`、`workflow_policy` 同一套模式。API：`GET/PUT /settings/todo-rules`。

### 2.2 配置结构

```json
{
  "enabled": true,
  "default_due_days": 3,
  "require_all_checklist": true,
  "auto_back_stage_on_return": false,
  "checklists": {
    "spec_claims": [
      "说明书与权利要求书的保护范围一致",
      "技术方案、实施方式与术语表述已核对",
      "独立权利要求、从属关系与引用无误"
    ],
    "submit_docs": [
      "提交文件与文件清单一致",
      "申请主体与发明人信息已核对",
      "已确认收件及后续办理时间"
    ]
  },
  "rules": [
    {
      "key": "review_on_audit",
      "name": "进入审核中派发复核",
      "enabled": true,
      "event": "stage_changed",
      "conditions": { "to_stage": ["审核中"] },
      "action": {
        "type": "create_review",
        "title": "说明书与权利要求复核",
        "checklist_key": "spec_claims",
        "reviewer": "admin_role",
        "due": { "mode": "asset_due", "fallback_days": 3 },
        "priority": "高"
      },
      "dedupe": "review:{asset_id}:审核中:{rule_key}"
    }
  ]
}
```

### 2.3 字段语义

| 配置段 | 键 | 说明 |
| --- | --- | --- |
| 顶层 | `enabled` | 总开关；关闭后只保留手动待办与已存在待办。 |
| 顶层 | `default_due_days` | 无法从案件取日期时的默认内部天数。 |
| 顶层 | `require_all_checklist` | 通过复核是否必须勾选全部要点。 |
| 顶层 | `auto_back_stage_on_return` | 退回修改是否自动把案件阶段回退到「撰写中」；默认 false，由人工流转。 |
| 规则 | `event` | `asset_created / asset_updated / stage_changed / review_decided / deadline_changed / stage_closed`。 |
| 规则 | `conditions` | 简单包含匹配：`to_stage / from_stage / ip_type / company / center / template_id / legal_status`，空数组表示不限。 |
| 动作 | `type` | `create_review / create_task / close_todos / update_todos / sync_owner / sync_due`。 |
| 动作 | `reviewer` | `admin_role`（取 `workflow_policy.admins`）、`asset_owner`、`fixed:<姓名>`。 |
| 动作 | `due.mode` | `asset_due`（案件 due_on）、`transition_due`（流转携带的 due_on）、`fixed_days`、`none`。 |
| 规则 | `dedupe` | 支持 `{asset_id} / {rule_key} / {source_id} / {date}` 占位符；生成后写入 `tasks.dedupe_key`。 |

### 2.4 默认规则清单（初始化写入）

| key | 事件 | 动作 | 结果 |
| --- | --- | --- | --- |
| `review_on_audit` | `stage_changed` → 审核中 | `create_review` | 说明书与权利要求复核，复核人=管理员角色，期限取案件期限/3 天。 |
| `review_on_ready` | `stage_changed` → 待提交 | `create_review` | 提交材料复核，要点用 `submit_docs`。 |
| `close_review_on_pass` | `review_decided` 且通过 | `close_todos` + 条件触发下一阶段规则 | 关闭当前复核待办；若新阶段命中复核规则则生成新复核，否则按阶段生成递交/跟进任务。 |
| `correction_on_return` | `review_decided` 且退回 | `close_todos` + `create_task` | 关闭复核待办，生成「按复核意见补正材料」给案件负责人，期限 3 天；可选自动回退阶段。 |
| `close_on_archive` | `stage_changed` → 已授权/已驳回/已失效 | `close_todos` | 关闭该案件全部未完成待办，写活动记录。 |
| `sync_on_owner_change` | `asset_updated` 且 owner 变化 | `sync_owner` | 同步 `assignee`，跳过 `manual_override=True` 的记录。 |
| `sync_on_due_change` | `asset_updated` / `stage_changed` 期限变化 | `sync_due` | 同步 `due_on`，跳过手工覆盖。 |
| `deadline_warning` | `deadline_changed` / 每日扫描 | `create_task`（`source_type=deadline`，只读） | 已核验且进入预警窗口时生成期限待办；完成/关闭期限时自动关闭。 |

### 2.5 规则引擎调用点

新增 `todo_service.sync_case_todos(session, asset_id, event, *, operator="", context=None) -> dict`，返回 `{created, updated, closed, skipped}`。

必须在以下现有服务的 `session.commit()` **之前**调用（保证同事务）：

- `ip_service.create_asset` → `asset_created`
- `ip_service.update_asset` → `asset_updated`（携带 `changed_fields`）
- `ip_service.transition_asset` / `batch_transition` → `stage_changed`
- `ip_service.decide_review` → `review_decided`
- `ip_service.create_deadline` / 期限状态更新 → `deadline_changed`
- `import_service.commit` 每行写入后 → `asset_created` 或 `asset_updated`
- `main.py` 的定时循环增加每日 `deadline_warning` 扫描（频率同通知策略，默认 30 分钟即可，按日期分桶去重）

幂等策略：按 `dedupe_key` 查存在则更新可变字段；若 `manual_override=True` 只更新时间戳不覆盖用户字段；关闭动作按 `source_id + rule_key` 定位。

---

## 3. 接口契约

### 3.1 Schema 文件

新建 `backend/app/schemas/todo.py`，包含 `TodoCreate / TodoPatch / TodoBatch / TodoDecision / TodoRulesConfig / TodoTagIn`；`ReviewDecision` 保留但由 `TodoDecision` 替代。

### 3.2 接口清单

| 方法 | 路径 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/todos` | query | `TodoPage` | 主列表，一次返回 items + counts + facets。 |
| GET | `/api/v1/todos/summary` | - | `TodoSummary` | 供侧边栏角标使用，不拉全量列表。 |
| GET | `/api/v1/todos/{id}` | - | `TodoDetail` | 详情：要点、复核信息、时间轴、案件摘要。 |
| POST | `/api/v1/todos` | `TodoCreate` | `TodoItem` (201) | 手动新建，`source_type=manual`。 |
| PATCH | `/api/v1/todos/{id}` | `TodoPatch` | `TodoItem` | 完成/取消/恢复/星标/稍后/改期/指派/标签。 |
| POST | `/api/v1/todos/batch` | `TodoBatch` | `{updated: number}` | 批量处理；系统待办「删除」映射为已取消。 |
| POST | `/api/v1/todos/{id}/decision` | `TodoDecision` | `{todo_id, status, review_status, stage}` | 复核决策，替代 `/reviews/{id}/decision`。 |
| GET | `/api/v1/todo-tags` | - | `{items: TodoTag[]}` | 标签列表。 |
| POST | `/api/v1/todo-tags` | `TodoTagIn` | `TodoTag` (201) | 新建标签（管理员）。 |
| PATCH | `/api/v1/todo-tags/{id}` | `TodoTagIn` | `TodoTag` | 改标签。 |
| DELETE | `/api/v1/todo-tags/{id}` | - | 204 | 逻辑禁用。 |
| GET | `/api/v1/settings/todo-rules` | - | `TodoRulesConfig` | 读取规则配置。 |
| PUT | `/api/v1/settings/todo-rules` | `TodoRulesConfig` | `TodoRulesConfig` | 更新规则（管理员）。 |

兼容层：`GET /reviews`、`POST /reviews/{id}/decision` 保留一个版本，内部转发到 todos 服务，响应保持旧 `ReviewPayload` 形状。

### 3.3 查询参数

| 参数 | 取值 | 默认 | 说明 |
| --- | --- | --- | --- |
| `view` | `assigned / priority / starred / done / created / participated / later / all` | `priority` | 钉钉式视图。 |
| `status` | 逗号分隔状态 | 空 | 与 view 叠加。 |
| `source_type` | `review / deadline / material / manual / system` | 空 | 来源筛选。 |
| `asset_id` | number | 空 | 案件详情「本案件待办」使用。 |
| `tag` | 标签名 | 空 | |
| `keyword` | string | 空 | 标题/案号/案件名/负责人模糊匹配。 |
| `due_range` | `overdue / today / 3days / week / none` | 空 | |
| `sort` | `priority / due_asc / created_desc` | `priority` | |
| `page / page_size` | 同现有分页 | `1 / 20`，上限 100 | |

### 3.4 响应结构

```ts
interface TodoCountSet {
  assigned: number; priority: number; starred: number; done: number;
  created: number; participated: number; later: number; overdue: number;
}

interface TodoPage {
  items: TodoItem[];
  total: number;
  page: number;
  page_size: number;
  counts: TodoCountSet;
  facets: {
    source_types: { value: string; label: string; count: number }[];
    tags: { value: string; count: number }[];
    assignees: { value: string; count: number }[];
  };
}

type TodoSummary = TodoCountSet;

interface TodoBatch {
  ids: number[];
  op: "complete" | "star" | "unstar" | "later" | "tag" | "untag" | "cancel" | "assign";
  value?: string;
}

interface TodoItem {
  id: number;
  title: string;
  source_type: "review" | "deadline" | "material" | "manual" | "system";
  source_id: number | null;
  rule_key: string;
  asset_id: number | null;
  asset_name: string;
  case_no: string;
  stage: string;
  owner: string;
  assignee: string;
  reviewer: string;
  created_by: string;
  status: string;
  priority: "高" | "普通" | "低";
  due_on: string | null;
  due_label: string;
  days_left: number | null;
  starred: boolean;
  tags: string[];
  note: string;
  checklist: string[];
  checklist_checked: boolean[];
  can_decide: boolean;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  actions: ("complete" | "star" | "later" | "review" | "open_asset")[];
}
```

`TodoDetail` = `TodoItem` + `review: {status, note, decided_by, decided_at} | null` + `history: ActivityLike[]` + `asset_summary: AssetBrief | null`。

`TodoDecision`：

```ts
interface TodoDecision {
  decision: "通过复核" | "退回修改";
  note: string;
  checklist_checked: boolean[];
}
```

校验：`source_type === "review"` 且 `status === "待复核"`；`checklist_checked` 长度与 checklist 一致；`require_all_checklist=true` 时通过必须全勾；重复决策返回 409。

### 3.5 状态与错误约定

| 场景 | 状态码 | detail |
| --- | --- | --- |
| 待办不存在 | 404 | `待办事项不存在` |
| 重复决策 / 非法状态流转 | 409 | `该事项已处理，不能重复操作` |
| 非复核事项调用 decision | 409 | `该事项不是复核任务` |
| 要点未勾全 | 422 | `请先完成全部复核要点` |
| 只读用户写操作 | 403 | 由现有全局中间件返回 |

通知侧同步修改 `notify_service.collect_events()`：事件源由 `review_items` 改为 `todo_items` 中 `source_type=review|deadline` 且未完成项；`ref_key=f"{event}:{todo.id}:{today}"`；`link_url` 指向 `/todos?view=priority&id={todo_id}`。

---

## 4. 前端组件拆分

### 4.1 目录与组件树

```
frontend/src/
├─ views/TodosView.vue                 # 页面容器：布局、数据加载、路由参数
├─ stores/todos.ts                     # Pinia：筛选态、列表、当前项、操作
├─ types/todo.ts                       # TodoItem / TodoPage / TodoDecision 等
├─ api/client.ts                       # 增加 todoApi（沿用 api 对象风格）
└─ components/todos/
   ├─ TodoSidebar.vue                  # 左侧视图分类 + 角标
   │  └─ TodoViewItem.vue
   ├─ TodoToolbar.vue                  # 搜索 / 新建 / 排序 / 筛选 / 批量入口
   │  ├─ TodoFilterPopover.vue
   │  └─ TodoBatchMenu.vue
   ├─ TodoTagBar.vue                   # 标签管理入口 + 逾期快捷筛选
   │  └─ TodoTagManager.vue
   ├─ TodoList.vue                     # 列表、分页、空态、加载态
   │  └─ TodoCard.vue                  # 单条卡片
   │     ├─ TodoCheck.vue
   │     ├─ TodoMeta.vue
   │     └─ TodoCardActions.vue
   ├─ TodoDetailPanel.vue              # 右侧详情
   │  ├─ TodoChecklist.vue
   │  ├─ TodoDecisionBar.vue
   │  ├─ TodoTimeline.vue
   │  └─ TodoAssetFacts.vue
   └─ TodoCreateDialog.vue             # 手动新建 / 编辑
```

### 4.2 各组件职责

| 组件 | 职责 | 关键 props | 关键 emits |
| --- | --- | --- | --- |
| `TodosView.vue` | 三栏布局、读 query (`view/asset_id/id`)、首屏加载、页面标题与刷新 | - | - |
| `TodoSidebar.vue` | 渲染 8 个视图和角标，点击切换 | `counts`, `activeView` | `change(view)` |
| `TodoViewItem.vue` | 单个视图项，激活态与计数徽章 | `label`, `count`, `active` | `select` |
| `TodoToolbar.vue` | 关键词、排序、筛选条件入口、新建按钮 | `filters`, `sort`, `keyword` | `search / sort / filter / create / batch` |
| `TodoFilterPopover.vue` | 来源/负责人/标签/期限/案件多选筛选 | `facets`, `modelValue` | `update:modelValue` |
| `TodoBatchMenu.vue` | 批量完成/星标/稍后/标签/取消 | `selectedIds` | `apply(op, value)` |
| `TodoTagBar.vue` | 标签快捷筛选 + 已逾期 chips | `tags`, `overdue` | `filter(tag) / clear` |
| `TodoTagManager.vue` | 增删改标签（管理员） | `tags` | `saved` |
| `TodoList.vue` | 虚拟化/分页列表、空态、骨架、选中联动 | `items`, `loading`, `currentId` | `select / toggle / star / page` |
| `TodoCard.vue` | 单卡：标题、来源徽章、案件元信息、期限、操作区 | `item`, `selected`, `readonly` | `open / toggle / star / later / decide` |
| `TodoCheck.vue` | 完成勾选框，防重复提交 | `done`, `disabled` | `change` |
| `TodoMeta.vue` | 案号/负责人/来源/期限行，统一 `due_label` | `item` | - |
| `TodoCardActions.vue` | 「去处理 / 查看案件 / 更多」下拉 | `item`, `actions` | `action(name)` |
| `TodoDetailPanel.vue` | 右侧详情容器，按来源切换内容块 | `item`, `detail` | `decide / patch / openAsset` |
| `TodoChecklist.vue` | 要点勾选，写入本地 draft，提交时上传 | `checklist`, `checked`, `disabled` | `update:checked` |
| `TodoDecisionBar.vue` | 通过/退回 + 意见输入 + 提交锁 | `canDecide`, `submitting` | `decide(payload)` |
| `TodoTimeline.vue` | 复用案件时间轴样式，展示待办生命周期事件 | `history` | - |
| `TodoAssetFacts.vue` | 关联案件摘要：阶段、期限、类型、材料份数 | `asset` | `openAsset` |
| `TodoCreateDialog.vue` | 新建/编辑手动待办 | `modelValue`, `item?` | `submit(payload) / close` |

### 4.3 Pinia store `stores/todos.ts`

```ts
state: {
  view: "priority", keyword: "", filters: {}, sort: "priority",
  page: 1, pageSize: 20, items: [], total: 0, selectedIds: [],
  counts: {}, facets: { source_types: [], tags: [], assignees: [] },
  currentId: null, detail: null, loading: false, submitting: false
}
getters: {
  current: state => state.items.find(i => i.id === state.currentId) ?? null,
  selected: state => state.items.filter(i => state.selectedIds.includes(i.id)),
  overdueCount: state => state.counts.overdue ?? 0
}
actions: {
  load(), loadSummary(), setView(v), setFilter(f), setSort(s), setKeyword(k),
  setCurrent(id), toggleSelected(id), clearSelected(),
  patch(id, payload), batch(ids, op, value),
  decide(id, payload), create(payload), refresh(), resetFilters()
}
```

约定：所有变异操作先做乐观更新（或局部 loading），失败回滚并 `ElMessage.error`；成功后调用 `load()` + `loadSummary()` 保持侧边栏角标一致。

### 4.4 API 与类型接入

- `types/todo.ts` 定义 `TodoItem / TodoPage / TodoSummary / TodoDetail / TodoDecision / TodoRulesConfig / TodoTag`。
- `api/client.ts` 在现有 `api` 对象内新增：`todos(params)`、`todoSummary()`、`todo(id)`、`createTodo`、`patchTodo`、`batchTodos`、`decideTodo`、`todoTags()`、`saveTodoTag()`、`todoRules()`、`saveTodoRules()`。
- 路由：新增 `{ path: "todos", name: "todos", component: TodosView, meta: { title: "待办" } }`；`{ path: "reviews", redirect: "/todos" }`。
- `AppLayout.vue`：侧栏标签改为「待办」，`badge` 取 `todos.counts.priority` 或 `assigned`；顶部搜索跳转 `/todos?keyword=`。
- `OverviewView.vue` / `AssetDetailView.vue`：原 `/reviews` 链接改为 `/todos`，案件详情链接改为 `/todos?asset_id={id}`。
- `ReviewsView.vue`：删除本地 `localStorage` 待办块；先改为重定向壳，后续版本删除文件。
- `AppIcon.vue`：补充 `star / tag / refresh / sort / more` 五个图标路径，其余沿用现有 `search / filter / plus / check / trash / pencil / clock / review`。

### 4.5 交互细节

1. 默认视图 `priority`，排序 `高优先级 → 逾期 → 今天 → 3 天内 → 其他`。
2. 卡片 checkbox 只切换状态，不物理删除；系统来源待办不允许删除，只能取消并填原因。
3. 卡片 hover 显示：星标、稍后处理、标签、查看案件；点击卡片打开右侧详情。
4. 复核详情勾选结果先存本地 draft，点击「通过复核/退回修改」时随 `TodoDecision` 一次性提交。
5. 批量处理作用于当前筛选结果中已勾选的卡片；跨页选择在当前页内生效，明确提示。
6. 新建待办支持关联案件；关联后允许选择负责人、期限、标签。
7. 无结果时区分「筛选无结果 / 首次无数据 / 加载失败」三种空态，不显示虚构计数。

---

## 5. 落地顺序与验收

1. **迁移与服务**：`0018_todo_center` → `todo_service` 规则引擎 → 各写入点接入 → 回填校验。
2. **接口与兼容**：`todos.py` + schemas + router 注册 → `/reviews` 转发 → 通知链接切换。
3. **前端替换**：store/types/api → 组件树 → 路由与侧栏 → 删除 localStorage 逻辑。
4. **规则配置界面**：系统设置新增「待办规则」页（复用 `TodoRulesConfig` 表单），管理员可启停规则。

验收用例（写入 `backend/tests/test_todo_center.py`）：

- 新建「审核中」案件只生成 1 条复核待办，重复导入不重复生成。
- 复核通过：旧待办关闭，下一阶段复核/材料待办按规则生成，活动记录完整。
- 复核退回：旧待办关闭，生成补正任务给案件负责人；重复决策返回 409。
- 案件归档：该案件所有未完成待办自动关闭。
- 负责人 / 截止日变化：关联待办同步；手工改过的字段不被覆盖。
- 要点未勾全且 `require_all_checklist=true`：通过复核返回 422。
- 只读账号无法执行任何待办写操作；列表按 `view` 正确过滤且计数一致。
