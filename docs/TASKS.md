# team-bus-mcp 任务拆分文档

> 版本：v0.1 (draft)
> 日期：2026-04-23
> 使用说明：每个 Task 都是独立可交付单元。**领取任务的 agent 必须先阅读 `REQUIREMENTS.md` 和 `ARCHITECTURE.md`**，然后按本文档的验收标准完成。

---

## 阅读顺序（给执行 agent 的必读清单）

1. `docs/REQUIREMENTS.md` — 了解产品目标与功能边界
2. `docs/ARCHITECTURE.md` — 了解技术架构与接口契约
3. 本文档中你领到的 Task 章节

## 任务状态约定

- ⬜ TODO：未开始
- 🟡 IN_PROGRESS：进行中
- 🔴 BLOCKED：阻塞
- ✅ DONE：完成

## 优先级

- **P0**：MVP 必须
- **P1**：应该有
- **P2**：锦上添花

## 全局规约（所有 agent 必读）

1. **代码风格**
   - Python：black + ruff，行宽 100，类型注解必填（Pydantic / typing）
   - TypeScript：Prettier + ESLint，优先使用函数式组件与 hooks
2. **提交规范**
   - 分支命名：`feat/T{编号}-{短描述}`，例：`feat/T03-message-broker`
   - Commit message：`[T03] 实现消息广播核心逻辑`
3. **测试**
   - P0 任务的每个函数至少 1 个 pytest 单测
   - 关键业务逻辑（broker、状态机）覆盖率 ≥ 80%
4. **文档**
   - 代码自解释优先，注释只写 WHY
   - 新增的公共 API 必须更新 `ARCHITECTURE.md` 对应章节
5. **不要做的事**
   - ❌ 不要自行引入重量级依赖（Redis、Docker、Postgres）
   - ❌ 不要破坏跨平台能力（禁用 `/` vs `\` 硬编码，用 `pathlib`）
   - ❌ 不要在未跟任务负责人沟通前修改 MCP 工具接口契约

---

# Phase 1 — 项目骨架 (P0)

## T01 — 初始化项目结构 ⬜

**优先级**：P0
**依赖**：无
**预计工时**：0.5 天

**目标**：搭建 Python 项目骨架，确保 `uv`/`pip` 可安装运行。

**交付物**：
- `team-bus-mcp/pyproject.toml`（使用 hatch 构建，entry_points 暴露 `team-bus` CLI）
- `team-bus-mcp/README.md`（占位 + 快速开始章节）
- `team-bus-mcp/.gitignore`
- `team-bus-mcp/src/team_bus_mcp/__init__.py`（版本号）
- `team-bus-mcp/src/team_bus_mcp/cli/main.py`（argparse 框架，暂时只实现 `team-bus --version`）
- `team-bus-mcp/tests/` 目录 + 空 `conftest.py`

**依赖包** (pin 大版本)：
```
mcp >= 1.0
fastapi >= 0.110
uvicorn[standard] >= 0.27
aiosqlite >= 0.19
pydantic >= 2.6
pyyaml >= 6.0
click >= 8.1       # 或 typer，选一个
rich >= 13.0       # CLI 输出美化
```

**验收**：
- [ ] `uv pip install -e .` 成功
- [ ] `team-bus --version` 输出版本号
- [ ] `pytest` 能跑（空测试也行）

---

## T02 — 数据库与 ORM 层 ⬜

**优先级**：P0
**依赖**：T01
**预计工时**：1 天

**目标**：实现 SQLite 存储层，提供异步 CRUD 接口。

**交付物**：
- `src/team_bus_mcp/storage/db.py` — SQLite 连接管理，初始化
- `src/team_bus_mcp/storage/models.py` — Pydantic 模型：`Agent`、`Message`、`Task`
- `src/team_bus_mcp/storage/migrations/001_init.sql` — 初始 schema（见 `ARCHITECTURE.md` §3）
- `src/team_bus_mcp/storage/repo.py` — Repository 层：`AgentRepo`、`MessageRepo`、`TaskRepo`
  - 每个 Repo 提供 `create`、`get`、`list`、`update`、`delete`
- `tests/test_storage.py` — 覆盖所有 Repo 的基础 CRUD

**关键点**：
- 使用 `aiosqlite`，全部异步
- 所有 ID 使用 `ulid-py` 生成（按时间有序）
- `db.py` 提供 `get_db()` 依赖，支持通过环境变量覆盖路径（测试用）

**验收**：
- [ ] 数据库初始化自动 migrate
- [ ] Repo 层通过所有单测
- [ ] 可以手动 `sqlite3 ~/.team-bus/data.db` 查看表结构正确

---

# Phase 2 — 核心业务 (P0)

## T03 — 角色注册表 (Role Registry) ⬜

**优先级**：P0
**依赖**：T01
**预计工时**：1 天

**目标**：实现从 yaml 文件加载角色定义、校验、热重载。

**交付物**：
- `src/team_bus_mcp/broker/role_registry.py`
  - `class RoleRegistry`
  - `load_all()` — 扫描 `~/.team-bus/roles/*.yaml`
  - `get(name: str) -> Role | None`
  - `list_all() -> list[Role]`
  - `reload()` — 文件变更后重新加载
  - `save(role: Role)` — 写回 yaml
  - `delete(name: str)`
- `src/team_bus_mcp/schemas/role.schema.json`（对应 `ARCHITECTURE.md` §5）
- `src/team_bus_mcp/broker/role_model.py` — Pydantic `Role` 模型
- `src/team_bus_mcp/presets/` 下 9 个预设 yaml（见 REQUIREMENTS §3.4）
- 首次启动时自动 copy presets 到 `~/.team-bus/roles/`（由 `ensure_initialized()` 负责）
- `tests/test_role_registry.py`

**验收**：
- [ ] 9 个预设角色全部可加载
- [ ] 一个非法 yaml（缺失必填字段）时抛出清晰错误并跳过
- [ ] `check_inbox` 的订阅规则可被 Broker 正确消费

---

## T04 — 消息总线 (Message Broker) ⬜

**优先级**：P0
**依赖**：T02, T03
**预计工时**：2 天

**目标**：实现消息的路由、存储、订阅、等待机制。

**交付物**：
- `src/team_bus_mcp/broker/message_broker.py`
  - `class MessageBroker`
  - `async send(from_agent_id, to, type, subject, body, ...) -> Message`
    - 根据 `to` 参数解析目标 agents（role → agent_id 列表）
    - 存库
    - 触发所有等待中的 `waiters`
    - 通过事件总线 emit `message.created` (给 Dashboard WS)
  - `async check_inbox(agent_id, unread_only, limit) -> list[Message]`
    - 查 role 订阅规则
    - 过滤未读/已读
  - `async wait(agent_id, filter, timeout_sec) -> Message | None`
    - 使用 `asyncio.Event` 或 `asyncio.Queue`
    - 支持多个并发等待者
  - `async ack(agent_id, message_id)`
  - 内部事件总线：简单 `EventEmitter` 即可，暂不引入 redis/pub-sub 库
- `src/team_bus_mcp/broker/events.py` — 事件定义与 emit
- `tests/test_message_broker.py` — 至少覆盖：
  - 点对点发送
  - 多接收方（role 列表）
  - broadcast
  - `wait_for_message` 超时与命中两种场景
  - 订阅规则过滤（不同 role 看到的 inbox 不一样）

**关键点**：
- 注意 `wait_for_message` 的内存泄漏：超时后必须清理 waiter
- 并发安全：使用 `asyncio.Lock` 保护 waiter 注册

**验收**：
- [ ] 并发 10 个 agent 互发消息，无丢失无死锁
- [ ] `wait_for_message` 在超时后立刻释放内存

---

## T05 — Agent 注册 & 心跳 ⬜

**优先级**：P0
**依赖**：T02, T03
**预计工时**：0.5 天

**目标**：实现 agent 注册、在线状态管理、自动过期。

**交付物**：
- `src/team_bus_mcp/broker/agent_registry.py`
  - `async register(role, capabilities, session_id) -> Agent`
    - 校验 role 存在
    - 写库
  - `async heartbeat(agent_id)` — 更新 last_seen
  - `async list_team() -> list[Agent]`
  - `async cleanup_stale()` — 周期任务：5 分钟未心跳置为 offline
- 后台任务：`asyncio.create_task(periodic_cleanup())` 每 60s 跑一次
- `tests/test_agent_registry.py`

**验收**：
- [ ] 5 分钟无心跳的 agent 被标记 offline
- [ ] 关闭 MCP session 时 agent 不会残留（需 T06 协助）

---

## T06 — 任务管理 (Task Manager) ⬜

**优先级**：P1（可在 P0 核心完成后加入）
**依赖**：T02, T04
**预计工时**：1 天

**目标**：实现任务 CRUD 与状态机。

**交付物**：
- `src/team_bus_mcp/broker/task_manager.py`
  - `async create_task(...)`
  - `async update_task(task_id, state, blocked_reason=None)` — 校验状态转移合法性（见 REQUIREMENTS §3.7）
  - `async list_tasks(filter)`
  - 状态变更时自动通过 MessageBroker 广播 `status_change` 消息
- `tests/test_task_manager.py` — 覆盖所有状态转移（合法 + 非法）

**验收**：
- [ ] 非法状态转移（如 `done → todo`）返回错误
- [ ] 状态变更产生对应 message 且 Dashboard WS 收到

---

# Phase 3 — MCP 接入层 (P0)

## T07 — MCP Server 入口 & 工具注册 ⬜

**优先级**：P0
**依赖**：T04, T05
**预计工时**：1 天

**目标**：实现 MCP stdio server，暴露所有工具。

**交付物**：
- `src/team_bus_mcp/mcp_server/server.py` — 主入口
- `src/team_bus_mcp/mcp_server/tools/` 下一个文件一个工具：
  - `register_agent.py`
  - `send_message.py`
  - `check_inbox.py`
  - `wait_for_message.py`
  - `ack_message.py`
  - `reply.py`
  - `create_task.py`
  - `update_task.py`
  - `list_tasks.py`
  - `list_team.py`
  - `list_roles.py`
  - `heartbeat.py`
- 每个工具：
  - Pydantic Input / Output 模型
  - 从 MCP session 解析 agent_id（首次用 register_agent 绑定）
  - 所有工具调用自动 heartbeat
- `tests/test_mcp_tools.py` — 使用 MCP SDK 的测试客户端验证所有工具

**关键点**：
- MCP session 与 agent_id 的映射表（内存）：`dict[session_id, agent_id]`
- 未 register 就调用其他工具 → 返回清晰错误
- 工具返回值统一 JSON 序列化友好

**验收**：
- [ ] 用 MCP Inspector (`npx @modelcontextprotocol/inspector`) 能看到所有工具
- [ ] 在实际 Claude Code 里配置后，调用工具能走通完整流程
- [ ] 错误路径（未注册、参数缺失、非法状态）返回清晰错误

---

# Phase 4 — Web Dashboard (P0)

## T08 — 前端项目搭建 ⬜

**优先级**：P0
**依赖**：T01
**预计工时**：0.5 天

**目标**：搭建 Next.js + Tailwind + shadcn/ui 项目。

**交付物**：
- `team-bus-mcp/web-dashboard/` 目录
- Next.js 15 App Router，TypeScript strict 开
- Tailwind v4 + shadcn/ui 初始化
- Zustand store 骨架
- `lib/api.ts` 基础封装（fetch + 错误处理）
- `lib/ws.ts` WebSocket 客户端（支持重连）
- 深色主题为默认，浅色通过 Tailwind `class` 策略切换
- 设计 tokens：
  - 主色：`hsl(220, 90%, 56%)`
  - 背景：`hsl(220, 13%, 10%)`（深色）/ `hsl(0, 0%, 98%)`（浅色）
  - 字体：Inter（英文）+ 系统中文字体
- 构建产物输出到 `../src/team_bus_mcp/web/dist/`

**验收**：
- [ ] `npm run dev` 能起、`npm run build` 能成功产出静态资源
- [ ] 至少一个 shadcn/ui 组件（Button / Card）渲染正常
- [ ] WebSocket 连 mock server 能收到消息

**设计参考**：Linear、Raycast、Vercel Dashboard。**拒绝生成"通用 AI 风格"的界面**——要有辨识度、留白克制、细节精致。

---

## T09 — 总览页 (/) ⬜

**优先级**：P0
**依赖**：T08, T10 (HTTP API)
**预计工时**：2 天

**目标**：实现首页三栏布局与实时消息流。

**交付物**：
- `app/page.tsx`
- 左侧栏组件：`<TeamSidebar />`
  - 成员头像、role、状态点（绿/黄/灰）
  - 排序：active > idle > offline，同状态按 joined_at
- 中间区域：`<MessageTimeline />`
  - 消息卡片（ `<MessageCard />`）
  - 支持 type 徽章（task/result/question/…）
  - 消息入场动画（Framer Motion，从下往上淡入）
  - 虚拟滚动（`@tanstack/react-virtual`），历史消息 > 200 条时启用
- 右侧栏：`<TaskBoardCompact />`（4 列 Kanban 缩略，点击跳 /tasks）
- WebSocket 实时推送，新消息插入顶部并高亮 2s

**设计要点**：
- 头部栏：team 名称 + 在线人数 + 设置入口
- 三栏可收起（左侧 / 右侧）
- 消息卡片高度自适应，body 超过 3 行折叠 + "展开" 按钮

**验收**：
- [ ] 4 个 mock agent 发消息，Dashboard 实时可见
- [ ] 断线重连后历史消息保留，不丢失
- [ ] 1000 条消息下滚动流畅（60fps）

---

## T10 — HTTP / WebSocket API（Dashboard 侧） ⬜

**优先级**：P0
**依赖**：T04, T05, T06
**预计工时**：1 天

**目标**：为 Dashboard 提供 REST + WS 接口（ARCHITECTURE §6）。

**交付物**：
- `src/team_bus_mcp/api/app.py` — FastAPI app
- `src/team_bus_mcp/api/routes/`：
  - `team.py` — GET /api/team
  - `messages.py` — GET /api/messages, GET /api/messages/:id
  - `tasks.py` — GET, PATCH /api/tasks/:id
  - `roles.py` — GET/POST/PUT/DELETE
  - `settings.py`
- `src/team_bus_mcp/api/ws.py` — `/ws` endpoint，订阅内部 EventEmitter
- CORS：允许 `http://localhost:*`
- 静态文件挂载：`/` 指向 `web/dist/`
- `tests/test_api.py` — 基础 HTTP 冒烟 + WS 事件

**关键点**：
- MCP Server 和 HTTP Server 同进程（共用 event loop）
- `uvicorn` 起 HTTP，MCP stdio 走异步任务
- 启动命令：`team-bus serve --port 51734`

**验收**：
- [ ] 所有 REST 路由通过 curl 测试可用
- [ ] WS 收到 broker 的事件
- [ ] MCP 发消息 → Dashboard 立刻看到

---

## T11 — 消息页 (/messages) ⬜

**优先级**：P0
**依赖**：T08, T10
**预计工时**：1 天

**交付物**：
- 顶部筛选器（发送方 / 接收方 / 类型 / 时间范围）
- 列表视图 ↔ 对话树视图切换（对话树按 `ref_task_id` 或 `ref_message_id` 聚合）
- 单条点击 → Sheet 抽屉展示详情
- URL 反映当前筛选（方便分享链接）

---

## T12 — 任务看板页 (/tasks) ⬜

**优先级**：P0
**依赖**：T06, T08, T10
**预计工时**：1.5 天

**交付物**：
- 4 列 Kanban
- 拖拽换列（`dnd-kit`），拖动时调 PATCH /api/tasks
- 拖到 blocked 时弹窗要求输入 blocked_reason
- 卡片详情面板（description + 关联消息历史）

**验收**：
- [ ] 拖拽体验流畅（无闪烁）
- [ ] 非法状态转移（服务端拦截）时卡片回弹并 toast 错误

---

## T13 — 角色管理页 (/roles) ⬜

**优先级**：P0
**依赖**：T03, T08, T10
**预计工时**：1.5 天

**交付物**：
- 左栏：角色列表（预设 / 自定义分组）
- 右栏：Monaco Editor 编辑 yaml
- 新建 / 复制 / 删除 / 导出 / 导入
- yaml 实时校验（JSON Schema），错误标红
- 保存时触发 server 端 reload

**验收**：
- [ ] 新建自定义角色后，新开的 Claude Code 窗口能用该 role 注册
- [ ] 导入/导出 yaml 格式正确

---

## T14 — 设置页 (/settings) ⬜

**优先级**：P1
**依赖**：T08, T10
**预计工时**：0.5 天

**交付物**：
- 基础设置表单
- MCP 接入配置片段（代码块 + 一键复制）
- 主题切换
- 清空历史（二次确认）
- 会话导出（JSON / Markdown）

---

## T15 — 成员管理页 (/team) ⬜

**优先级**：P1
**依赖**：T05, T08, T10
**预计工时**：0.5 天

**交付物**：
- 成员卡片网格
- 手动踢出按钮（调 `DELETE /api/team/:agent_id`，需后端补该路由）
- 历史成员（offline 时长 > 1h）折叠显示

---

# Phase 5 — 打包与分发 (P0)

## T16 — CLI 完善 ⬜

**优先级**：P0
**依赖**：T07, T10
**预计工时**：0.5 天

**目标**：完善 `team-bus` CLI。

**交付物**：命令：
- `team-bus serve [--port N] [--host H]` — 启动 MCP + HTTP
- `team-bus mcp` — 仅启动 MCP stdio（供 Claude Code 调用）
- `team-bus role list / add / edit / rm / export / import`
- `team-bus init` — 显式触发初始化（幂等）
- `team-bus doctor` — 自检（目录、DB、预设角色是否齐全）
- `team-bus --version`

**验收**：
- [ ] `team-bus --help` 输出清晰
- [ ] 所有子命令 happy path 通过

---

## T17 — 打包与发布 ⬜

**优先级**：P0
**依赖**：T08 (web build), T16
**预计工时**：1 天

**目标**：打包到 PyPI，用户可 `uvx team-bus-mcp` 直接运行。

**交付物**：
- `pyproject.toml` 完善：classifiers、license、URLs、description
- 前端构建产物通过 `tool.hatch.build` 包含到 wheel
- GitHub Actions：tag push 自动发布到 PyPI（`pypa/gh-action-pypi-publish`）
- 测试：`pipx install .` 后所有命令可用
- LICENSE（MIT）

**验收**：
- [ ] `uvx --from . team-bus-mcp serve` 一键启动成功
- [ ] wheel 文件大小 < 5 MB
- [ ] 在干净的 Windows / macOS / Linux 各跑通一次

---

## T18 — 文档与示例 ⬜

**优先级**：P0
**依赖**：T17
**预计工时**：1 天

**交付物**：
- `README.md`：项目介绍、截图 / GIF、快速开始、配置示例、FAQ
- `docs/QUICKSTART.md`：从零到跑通 4 个窗口协作的完整 5 分钟教程
- `docs/ROLES_GUIDE.md`：如何自定义角色（含完整 yaml 注释）
- `examples/`：
  - `examples/web-dev/` — 架构师 + 后端 + 前端 + 中控 4 角色的 onboarding prompt 模板
  - `examples/research/` — 研究场景示例
- 为每个预设角色提供独立的 "复制粘贴即用" 的 prompt 片段

**验收**：
- [ ] 陌生人按 QUICKSTART 能 10 分钟内跑通
- [ ] README 在 GitHub 上观感良好（有截图 / 徽章 / 目录）

---

# Phase 6 — 优化与 v0.2 (P1/P2)

## T19 — 消息搜索 ⬜ (P2)
- FTS5 虚拟表，按 subject+body 搜索

## T20 — 多 Workspace 隔离 ⬜ (P2)
- 启动参数 `--workspace <name>`，每个 workspace 独立 DB

## T21 — 性能压测 ⬜ (P1)
- `scripts/benchmark.py`：10 agent × 100 msg/min 压测脚本
- 报告 p50/p95/p99 延迟

## T22 — E2E 测试 ⬜ (P1)
- Playwright 跑 Dashboard 主要交互
- MCP SDK Client + FastAPI TestClient 跑通完整流程

---

# 依赖关系图

```
T01 ──┬── T02 ──┬── T04 ──┬── T07 ──┐
      ├── T03 ──┘          │         │
      └── T08               ├── T05 ─┤
                            │         │
                            └── T06 ──┼── T10 ──┬── T09
                                      │         ├── T11
                                      │         ├── T12
                                      │         ├── T13
                                      │         ├── T14
                                      │         └── T15
                                      │
                                      └── T16 ── T17 ── T18
```

**并行机会**：
- T02 / T03 / T08 可并行开工（无互相依赖）
- T09 / T11 / T12 / T13 等 Dashboard 页面可由不同 agent 并行做
- 预设角色 yaml（T03 内部）可拆成子任务并行写

---

# 领取任务模板

新 agent 接手任务时，在本文档里把对应任务的 ⬜ 改为 🟡，并在任务标题旁注明：

```
## T04 — 消息总线 🟡
**领取人**：sonnet-backend
**开始时间**：2026-04-24 10:00
**分支**：feat/T04-message-broker
```

完成后改为 ✅ 并附 PR 链接。

---

# 验收 Checklist (整体 v0.1 发布前)

- [ ] 所有 P0 任务完成
- [ ] 4 个 Claude Code 窗口能组 team 跑通 REQUIREMENTS §2 的场景 A
- [ ] Dashboard 5 个核心页面全部可用
- [ ] `uvx team-bus-mcp serve` 一键启动
- [ ] README 有 GIF 演示
- [ ] 在 3 个平台测试通过（Win/macOS/Linux）
