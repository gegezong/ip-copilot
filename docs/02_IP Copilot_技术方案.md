# IP Copilot 知识产权管理系统

## 技术方案

V1.0 评审稿　　2026 年 12 月 2 日　　内部使用

直接以 Vue3 + FastAPI + SQLite 构建可维护的正式系统地基。当前开发环境为个人 Windows 笔记本；生产数据、长期运行及后续模型服务由公司受管环境承载。

我当前的技术环境如下：

PS C:\Users\86133> python --version

Python 3.12.2

PS C:\Users\86133> node --version

v24.14.0

PS C:\Users\86133> npm --version

11.9.0

PS C:\Users\86133> git --version

git version 2.46.1.windows.1

## 1. 架构原则与选型

| **层级** | **技术** | **选型原因** |
| --- | --- | --- |
| 前端 | Vue3、Vite、TypeScript、Element Plus、Vue Router、Pinia、ECharts | 熟悉的管理端开发栈，组件化、路由、类型约束。 |
| 后端 | Python 3.12、FastAPI、Pydantic v2、SQLAlchemy 2.0、Alembic | API 契约、验证、业务逻辑与持久层解耦。 |
| 数据 | SQLite（本地磁盘），后续 MySQL | 单部门低写并发先行；ORM、迁移脚本及测试降低升级成本。 |
| 导入与文件 | Pandas、xlrd、OpenPyXL；本地文件服务；按需 python-docx、pypdf | 兼容旧版 .xls，附件先归档，后续再解析。 |
| 开发与测试 | VS Code、Git、Node.js LTS、pytest、Vitest（关键前端逻辑）、Navicat/DBeaver | 本地版本控制；没有企业 Git 也能开发。 |
| AI 与第三方 | M1 仅抽象适配器，默认关闭 | 无外部依赖；后续再引入 HTTPX、模型 SDK、MCP 客户端。 |

### 1.1 逻辑架构

浏览器（Vue SPA） → /api/v1（FastAPI） → 应用服务层（业务规则、事务） → Repository（SQLAlchemy） → SQLite；附件服务 → 本地受控目录。期限计算在业务服务层，调度独立于前端。模型／专利服务属于独立的可选适配层，禁用时业务服务不调用。

### 1.2 部署决策

开发：Windows 10/11，i7-11800H、16 GB RAM、RTX 3060 Laptop 6 GB、约 185 GB 可用空间。无需 GPU。首期不增加 Docker、Redis、Celery 或微服务。正式试点先申请公司受管电脑或内网虚拟机；不把个人笔记本当生产服务器。

## 2. 工程框架与开发启动规范（M0）

| **目录** | **职责** |
| --- | --- |
| frontend/src/router, views, components | 页面、路由与复用组件；先空壳导航，再逐页实现。 |
| frontend/src/api, types, stores | 统一 HTTP 客户端、接口类型、登录状态；禁止调用数据库或模型密钥。 |
| backend/app/api/v1, schemas | REST 路由、Pydantic 请求与响应模型、错误响应。 |
| backend/app/services, repositories | 业务规则、状态机、导入、任务、期限、文件及 ORM 查询。 |
| backend/app/models, core, db | ORM 模型、配置、权限、会话、事务；统一日志与时间处理。 |
| backend/app/integrations | Provider 接口（DisabledProvider）及未来模型、专业数据适配器。 |
| backend/alembic, tests, scripts | 数据库版本迁移、测试、初始化、备份与恢复脚本。 |
| runtime/data, uploads, backups | 运行时数据，均在 Git 之外，位置可由环境变量配置。 |
| README.md、.env.example、.gitignore | 运行说明，非密钥参数示例；真实 .env 不提交。 |

### 2.1 起步命令与约定

后端：python -m venv .venv；安装锁定的 requirements.txt；alembic upgrade head；uvicorn app.main:app --reload。前端：在 frontend 运行 npm ci、npm run dev；Vite 代理 /api 到本机后端；正式部署改为同源反向代理。所有命令、工作目录、依赖版本写入 README。

M0 的 API：GET /api/v1/health 返回运行状态；GET /api/v1/ready 校验数据库；登录及初始化账号；空壳导航；第一张资产表的 migration + smoke test。初始账号由本地脚本创建，不写默认口令。

### 2.2 版本规范

本地 git init。每个可验收任务单独 commit；代码版本、数据库 migration、测试同步提交。禁止提交数据库、Excel、附件、日志明文、.env、node_modules；公司批准前不上传个人远程仓库。备份至公司指定位置。

## 3. 数据模型与状态规则

| **表** | **关键字段（建议）** |
| --- | --- |
| users | id, username, password_hash, role, is_active, created_at |
| contacts | id, name, contact_role, organization, department, contact_info, is_active |
| ip_assets | id(UUID), name, ip_type, company, center, jurisdiction, application_no, granted_no, registration_no, filed_on, accepted_on, granted_on, first_inventor, inventors_text, agency_contact_id, owner_id, current_handler_id, workflow_stage, legal_status, verified_at, status_source, pledge_status, rd_code, version, archived_at |
| ip_events | id, asset_id, event_type, occurred_at, recorded_at, actor_id, handler_id, from_stage, to_stage, content, source_type, source_ref, correction_of |
| ip_tasks | id, asset_id, event_id, title, assignee_id, internal_due_on, status, priority, completed_at |
| ip_deadlines | id, asset_id, event_id, deadline_type, official_due_on（可空）, source_ref, verification_state, verified_by, verified_at, status, completed_at |
| ip_documents | id, asset_id, event_id, file_name, storage_key, sha256, size_bytes, media_type, version, created_by, uploaded_at |
| ip_fees | id, asset_id, fee_type, fee_cycle, expected_amount, paid_amount, currency, paid_on, payment_status, source_ref |
| import_batches / import_rows | 批次文件、源文件哈希、状态、计数、创建人；每源行的 sheet、row_no、raw_json、validation、匹配资产 ID、处理决策 |
| audit_logs | id, actor_id, entity_type, entity_id, action, timestamp, before/after 摘要；敏感长文本另行受控存储 |

### 3.1 约束与索引

外键启用（SQLite PRAGMA foreign_keys=ON）；采用资产内部 ID 关联；申请号、授权号、登记号为字符串，保留原编号来源；标准化编号按辖区和编号类型建立去重检查。按 workflow_stage、owner、company、ip_type、due_on、任务状态及 asset_id+occurred_at 建索引，分页查询。

以 Alembic 管理 schema；日期字段使用 ISO 日期（法定期限）和具时区时间戳（事件），按 Asia/Shanghai 显示。金额使用定点整数分或 Decimal，禁止浮点汇总误差。

## 4. 业务状态机与应用服务规则

### 4.1 内部阶段枚举（首期建议，待业务确认）

| **代码** | **显示名称** | **允许的主要下一步** |
| --- | --- | --- |
| draft | 草拟 | internal_review；closed |
| internal_review | 内部审核 | draft（退回）；agency_preparation；closed |
| agency_preparation | 代理准备 | internal_review；filed；closed |
| filed | 已提交 | accepted；agency_preparation（补录/退回）；closed |
| accepted | 已受理 | examination；office_action；granted；rejected；closed |
| examination | 审查中 | office_action；granted；rejected；closed |
| office_action | 待答复 | examination；office_action（再次通知）；rejected；closed |
| granted | 授权 | 维持任务与费用；closed（按确认流程） |
| rejected | 驳回 | reexamination；closed |
| reexamination | 复审中 | examination；granted；rejected；closed |
| closed | 关闭 | 仅授权更正/重新开启，需原因 |

*该枚举描述内部跟踪工作，不是法定流程判定。不同资产类型可使用不同子集；初次导入允许待核实阶段，正式状态更改需业务确认。*

### 4.2 应用服务边界

AssetService 承担生命周期管理和合法状态检查；EventService 只追加记录；TaskService 与 DeadlineService 分别管理内部事项和已核验官方期限；ImportService 管理预览、冲突及幂等；DocumentService 负责受控文件访问；ReportingService 统一统计口径。

状态码和提醒标签分开：任务状态 pending/in_progress/done/cancelled；期限状态 open/done/cancelled，verification_state=unverified/verified。剩余天数是实时派生值，不以定期写库覆盖原日期，不等于专利法律失效。

## 5. API 契约与关键事务

| **接口（/api/v1）** | **功能／核心约束** |
| --- | --- |
| POST /auth/login；POST /auth/logout；GET /auth/me | 登录，注销，当前用户；先管理员角色，所有业务路由认证。 |
| GET /assets；POST /assets；GET /assets/{id}；PATCH /assets/{id} | 分页、条件查询、创建、详情、编辑；version 并发冲突返回 409。 |
| POST /assets/{id}/updates；GET /assets/{id}/events | 原子新增事件、可选状态更新和关联待办／期限；更新前校验转换规则。 |
| GET /tasks；POST /tasks；PATCH /tasks/{id} | 独立待办查询和状态变更，不删除完成记录。 |
| GET /deadlines；POST /deadlines；PATCH /deadlines/{id} | 录入、核验、关闭期限；待核实独立展示。 |
| POST /assets/{id}/documents；GET /documents/{id}/download | multipart 上传、文件校验、按授权下载。 |
| POST /imports/preview；POST /imports/{id}/commit；GET /imports/{id} | 上传及预览、确认映射与冲突处理、获取报告；重复确认幂等。 |
| GET /dashboard；GET /assets/export；GET /fees；POST /fees | 统计、同条件导出、费用记录；导出权限同查询。 |
| GET /contacts；POST /contacts；PATCH /contacts/{id} | 维护内部人员和代理联系人。 |

### 5.1 原子更新与历史保留

新增进展时：校验当前版本及状态 → 写 ip_events → 更新 ip_assets 当前阶段／处理方 → 可选创建 ip_tasks、ip_deadlines → 写 audit_logs → 统一提交。失败全部回滚；附件先存临时位置、校验后登记，失败清理，不能留下孤立文件。状态更正以新增事件，不允许普通更新删除历史。

统一分页 page/page_size，返回 items/total；输入不合法返回 422，未登录 401，无权限 403，冲突 409，异常请求带 request_id。查询使用 ORM 参数化条件；不允许客户端自由 SQL。

## 6. 导入、提醒、运维与安全

### 6.1 导入与期限逻辑

- 导入预览保存原始快照，不修改原 Excel；按来源工作表建立映射模板，解析日期、字符串编号、去空行、标准类别与状态。大文件分批解析与入库；不加载所有附件；只对已确认行提交。
- 新增/更新/跳过/冲突分别统计；无编号先建立内部 ID，疑似同名记录必须人工确认；不覆盖已确认的期限和历史。
- 预警以北京时间当天比较已核验 official_due_on，区间为已超期、0–7 天、8–30 天、30 天以上；另列待核实。完成或取消的期限退出活动提醒。内部任务独立计算。
- M1 工作台实时查询，到期提醒依赖打开系统；后续在常驻内网服务器运行定时检查任务，再接入经授权的通知渠道。关机时不承诺主动推送。

### 6.2 生产与交接

| **项目** | **要求** |
| --- | --- |
| 首期服务器（拟申请） | 公司内网，可用 4 vCPU、8–16 GB RAM、100 GB 或按附件实测扩容；无 GPU。公司确定操作系统及端口。 |
| 应用发布 | 前端构建静态文件，Nginx 或公司标准反向代理；Uvicorn 进程托管；HTTPS/内网访问控制，SQLite 在服务端本地磁盘。 |
| 数据保护 | 真实数据仅存获准受管环境，磁盘加密、最小权限；开发仅脱敏样本。账号密码 Argon2id 哈希；短期 JWT Bearer 凭证，仅保存在前端内存，生产 TLS。 |
| 附件与日志 | 随机文件名/哈希，大小及 MIME 检查，阻止路径穿越；下载鉴权；日志不记录密钥、敏感正文。 |
| 备份及恢复 | 数据库用 SQLite 在线备份或停写一致性快照；同一批次附件清单与哈希；定期备份到指定位置并验证恢复。 |
| 升级 MySQL | 迁移前验证字段长度、约束、排序、分页、事务和日期；导入并对账，再切换数据库地址；不在多人环境直接共享 .db 文件。 |

## 7. 混合模型架构与能力门槛（M2/M3）

不要求首期安装 Ollama。未来其他部门同事通过浏览器调用后端；模型服务在受管服务器（或独立推理服务器）上运行，由后端统一鉴权、排队和调用。用户不需要在个人电脑安装模型。Ollama 默认绑定 127.0.0.1:11434，不直接暴露到办公网或公网。

依据：[Ollama 本地服务与网络配置 FAQ](https://docs.ollama.com/faq)

| **模块** | **需要准备** | **能力与限制** |
| --- | --- | --- |
| 统一 LLMService | Provider 接口、配置开关、超时重试、Pydantic 输出校验、预算、人工确认 | 只给草稿，不自动写入关键状态或官方期限；禁用时手动操作。 |
| 本地推理（可选） | 公司受管设备、Ollama、量化 Qwen3:4b（先在 6 GB 显存开发机测试）、本地 API 与安全策略 | 短文本摘要、候选字段提取；模型文件大小不等于显存占用；多人服务需压测，不保证专业检索。 |
| 通用云模型（可选） | 企业账户、API Key、合法数据外发授权、额度与限流；Qwen / DeepSeek | 复杂文本草稿、翻译、结构提取；不等于专业专利库。 |
| 专业服务（可选） | 智慧芽等数据授权、API Key、可用接口、积分、覆盖评估、数据保密合同 | 专业检索与分析辅助；报告不替代专利代理人、律师判断。 |
| 零预算降级 | 手工复制公开／获准内容，生成标准 Prompt、回填 JSON；官方检索入口／人工导入 | 人工操作，不是自动集成；仍存在外传风险，不调用非官方接口。 |

### 7.1 专业查新接入建议

智慧芽 MCP 的 novelty_lite_submit/get 可提交并查询端到端任务；REST POST https://connect.zhihuiya.com/ai/novelty-search/submit 仅创建任务，后续需调用技术要点、特征、检索与报告接口。生产工作流建议 REST 或受控 MCP，保存 task_id、状态、证据和人工确认结果。未获批准不得提交真实未公开方案。

[智慧芽查新 MCP 文档](https://open.zhihuiya.com/marketplace/mcp-servers/novelty-search-lite)

[智慧芽查新创建任务 API](https://open.zhihuiya.com/devportal/api-reference/ai/novelty-search/submit)

## 8. 成本、采购与验收要求

| **成本项** | **第一阶段** | **后续条件与费用** |
| --- | --- | --- |
| 软件开发栈 | 开源组件，无新增模型费用 | 核对依赖许可；Navicat 需确认授权，可用 DBeaver。 |
| 基础硬件 | 现有笔记本仅开发 | 公司内网服务器/专用机及备份占用；报价由 IT 评估，不虚构金额。 |
| 模型 API | 0 元调用费（不接入） | 按输入、输出及缓存 token 等项计费；免费额度仅试用。 |
| 本地推理 | 不部署，不购 GPU | 权重下载和维护、电力、内存/显存、并发压测；自建 GPU 服务器前评估总成本。 |
| 专业查新 | 人工使用公开查询入口，无专业 API 采购 | 智慧芽入门版当前公布 10,000 积分 / 90 天；专业版最低充值 US$100 得 10,000 积分/1 年，具体任务消耗及授权需验证。 |
| 人员与运维 | 开发、数据核验、培训时间 | 后续代理／专利专业审核、安全审查与维护，可能另有成本。 |

[智慧芽开放平台计费与套餐（核对日：2026-12-02）](https://open.zhihuiya.com/pricing)

### 8.1 预算估算方式

通用模型月费＝输入 token（百万）×输入单价＋输出 token（百万）×输出单价＋其他计费项。例如 200 次/月、每次 2,000 输入和 500 输出，仅为 0.4M 输入＋0.1M 输出；乘采购时确认的价格即可。专业服务月费＝任务数×实测每任务积分×积分单价＋其他服务费。设用量上限、费用告警、审批和超额停用；试用先用公开样例。

[阿里云百炼模型价格](https://help.aliyun.com/zh/model-studio/model-pricing)

[DeepSeek 模型与价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)

### 8.2 技术验收

pytest 覆盖解析、去重、日期边界、状态转换、权限、事务回滚及导出；用代表性完整数据压测（建议列表页 P95≤2 秒作为待确认目标）；验证断网、禁用模型后可运行；用受控模拟数据进行一次完整业务回放和备份恢复。
