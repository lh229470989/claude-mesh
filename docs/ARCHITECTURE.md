# claude-mesh 架构设计文档

> 版本：v0.1 (draft)
> 日期：2026-04-23

---

## 1. 系统总览

```
 ┌───────────────────────────────────────────────────────────────┐
 │                      Claude Code Windows                       │
 │                                                                │
 │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
 │  │ Window A │  │ Window B │  │ Window C │  │ Window D │       │
 │  │ architect│  │ backend  │  │ frontend │  │coordinator│       │
 │  └─────┬────┘  └─────┬────┘  └─────┬────┘  └─────┬────┘       │
 │        │ MCP (stdio) │             │             │             │
 └────────┼─────────────┼─────────────┼─────────────┼─────────────┘
          ▼             ▼             ▼             ▼
   ┌──────────────────────────────────────────────────────┐
   │                claude-mesh MCP Server                    │
   │                                                       │
   │  ┌──────────┐  ┌──────────┐  ┌──────────────────┐    │
   │  │  Tools   │  │ Message  │  │   Role Registry  │    │
   │  │ Dispatch │  │  Broker  │  │  (yaml loader)   │    │
   │  └──────────┘  └──────────┘  └──────────────────┘    │
   │        │            │                  │             │
   │        └────────────┴──────────────────┘             │
   │                     │                                │
   │              ┌──────▼───────┐                        │
   │              │ SQLite (data │                        │
   │              │    .db)      │                        │
   │              └──────┬───────┘                        │
   │                     │                                │
   │              ┌──────▼───────┐                        │
   │              │  HTTP/WS API │◄───────┐               │
   │              │  (FastAPI)   │        │               │
   │              └──────────────┘        │               │
   └───────────────────────────────────── │ ──────────────┘
                                          │
                                 ┌────────▼────────┐
                                 │   Web Dashboard │
                                 │  (Next.js)      │
                                 │  browser @ :5173│
                                 └─────────────────┘
```

两个进程：
1. **MCP Server 进程**（Python）——对接 Claude Code / 其他 MCP Host
2. **Dashboard 前端**（Next.js，静态构建后可由 MCP Server 的 FastAPI 同进程 serve）

---

## 2. 组件分层

```
claude_mesh/
├── mcp_server/          # MCP 协议层（stdio）
│   ├── server.py        # 入口，注册所有 tools
│   └── tools/           # 每个 MCP 工具一个文件
├── broker/              # 核心业务逻辑
│   ├── message_broker.py
│   ├── task_manager.py
│   ├── agent_registry.py
│   └── role_registry.py
├── storage/             # 数据层
│   ├── db.py            # SQLite 封装
│   ├── models.py        # ORM 模型
│   └── migrations/
├── api/                 # HTTP/WS 给 Dashboard 用
│   ├── app.py           # FastAPI
│   ├── routes/
│   └── ws.py            # WebSocket
├── cli/                 # CLI 命令
│   └── main.py          # `team-bus` 命令
├── presets/             # 预设角色 yaml 文件
│   ├── architect.yaml
│   ├── coordinator.yaml
│   └── ...
└── web/                 # Dashboard 构建产物（前端单独一个仓内目录）
    └── dist/
```

前端仓：
```
web-dashboard/
├── app/
│   ├── page.tsx               # 总览
│   ├── messages/
│   ├── tasks/
│   ├── team/
│   ├── roles/
│   └── settings/
├── components/
├── lib/
│   ├── api.ts                 # 封装 HTTP 调用
│   └── ws.ts                  # WebSocket 客户端
└── package.json
```

---

## 3. 数据模型 (SQLite)

```sql
-- 代理（一次 session 一条记录；role 可重复上线）
CREATE TABLE agents (
  agent_id        TEXT PRIMARY KEY,          -- a_01HX...
  role            TEXT NOT NULL,             -- 匹配 roles.name
  session_id      TEXT,                      -- MCP session id
  capabilities    TEXT,                      -- JSON array
  status          TEXT DEFAULT 'active',     -- active/idle/offline
  joined_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  last_seen       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_agents_role ON agents(role);
CREATE INDEX idx_agents_status ON agents(status);

-- 消息
CREATE TABLE messages (
  message_id      TEXT PRIMARY KEY,          -- msg_01HX...
  from_agent_id   TEXT NOT NULL,
  from_role       TEXT NOT NULL,
  to_roles        TEXT NOT NULL,             -- JSON array of roles (or ["broadcast"])
  type            TEXT NOT NULL,             -- task/result/question/status/status_change/reply
  subject         TEXT,
  body            TEXT,
  ref_task_id     TEXT,
  ref_message_id  TEXT,                      -- 若是 reply，指向被回复的消息
  read_by         TEXT DEFAULT '[]',         -- JSON array of agent_ids
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (from_agent_id) REFERENCES agents(agent_id),
  FOREIGN KEY (ref_task_id)   REFERENCES tasks(task_id)
);
CREATE INDEX idx_messages_created ON messages(created_at DESC);
CREATE INDEX idx_messages_ref_task ON messages(ref_task_id);

-- 任务
CREATE TABLE tasks (
  task_id         TEXT PRIMARY KEY,          -- task_01HX...
  title           TEXT NOT NULL,
  description     TEXT,
  creator_role    TEXT NOT NULL,
  assignee_role   TEXT,
  state           TEXT DEFAULT 'todo',       -- todo/in_progress/blocked/done
  blocked_reason  TEXT,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_tasks_assignee ON tasks(assignee_role);
CREATE INDEX idx_tasks_state    ON tasks(state);
```

注：`roles` 不入库，直接从 yaml 文件系统加载（便于用户编辑 / 版本控制）。

---

## 4. MCP 工具详细契约

### 4.1 register_agent

```python
register_agent(role: str, capabilities: list[str] = None) -> dict
```

- 输入校验：`role` 必须存在于 role registry（即 yaml 文件存在）
- 副作用：创建 `agents` 记录，返回 `agent_id` 后，所有后续工具调用必须携带此 id（通过 MCP session 关联）
- 返回：
  ```json
  {
    "agent_id": "a_01HX...",
    "role": "backend",
    "display_name": "后端工程师",
    "team_members": [
      {"role": "architect", "status": "active"},
      ...
    ],
    "onboarding_hint": "…system_prompt_hint 内容…"
  }
  ```

### 4.2 send_message

```python
send_message(
  to: str | list[str],
  type: str,               # task | result | question | status | reply
  subject: str,
  body: str,
  ref_task_id: str = None,
  ref_message_id: str = None
) -> dict
```

- `to` 可为：role 名、role 列表、或 `"broadcast"`
- 返回：`{ "message_id": "...", "delivered_to_agents": ["a_01", "a_02"] }`
- 副作用：触发 WebSocket 广播给 Dashboard

### 4.3 check_inbox

```python
check_inbox(unread_only: bool = True, limit: int = 10) -> list[dict]
```
- 根据当前 agent 的 role 和 role yaml 中的 `subscribes_to` 规则过滤
- 返回消息列表（数组，按时间倒序）

### 4.4 wait_for_message

```python
wait_for_message(
  filter: dict = None,   # {"from": "backend", "type": "result", "ref_task_id": "..."}
  timeout_sec: int = 300
) -> dict | None
```
- 阻塞实现：server 端 `asyncio.Event` 或 `asyncio.Queue`
- 超时返回 `None`（不抛异常）
- `filter` 的每个字段都是 AND 关系

### 4.5 create_task / update_task / list_tasks

```python
create_task(title: str, assignee_role: str, description: str = "") -> dict
update_task(task_id: str, state: str, blocked_reason: str = None) -> dict
list_tasks(filter: dict = None) -> list[dict]
```

状态转移校验：
- `todo → in_progress → done`
- `in_progress ↔ blocked`
- 非法转移返回错误 `invalid_state_transition`

### 4.6 list_team / list_roles

```python
list_team() -> list[dict]
# 返回 agents 表中所有非 offline 的记录

list_roles() -> list[dict]
# 返回所有已加载的角色 yaml（含 preset 和 custom 标识）
```

---

## 5. 角色定义 Schema

`~/.team-bus/roles/<name>.yaml`

```yaml
# 必需字段
name: backend
display_name: "后端工程师"
description: "负责 API 和数据层实现"

# 可选字段
responsibilities:
  - 实现业务接口
  - 编写单元测试
capabilities:
  - python
  - postgres

# 消息订阅规则（check_inbox 时使用）
subscribes_to:
  - type: task
    filter: { assignee_role: self }
  - type: question
    filter: { to: self }
  - type: broadcast

# 默认回报对象（用于 prompt 提示，非强制）
default_reply_to: coordinator

# Onboarding 提示（注入到 agent 的首条 user message）
system_prompt_hint: |
  你是后端工程师。工作流程：
  1. 每轮先调 check_inbox() 查看新任务
  2. 完成任务后调 send_message(to="coordinator", type="result", ref_task_id=...)
  3. 遇到阻塞时调 update_task(state="blocked", blocked_reason=...)

# UI 展示
icon: "⚙️"
color: "#4A90E2"

# 元信息
preset: false        # 是否为官方预设
version: 1
```

JSON Schema 校验文件：`claude_mesh/schemas/role.schema.json`

---

## 6. HTTP / WebSocket API (Dashboard 用)

### REST
```
GET  /api/team                    # list_team
GET  /api/messages?limit=&before= # 分页消息
GET  /api/messages/:id
GET  /api/tasks
PATCH /api/tasks/:id              # 更新任务（拖拽 Kanban 时用）
GET  /api/roles
POST /api/roles                   # 新建
PUT  /api/roles/:name             # 编辑
DELETE /api/roles/:name
GET  /api/settings
```

### WebSocket `/ws`
推送事件：
```json
{ "event": "message.created",     "data": { ... } }
{ "event": "agent.joined",        "data": { ... } }
{ "event": "agent.status_change", "data": { ... } }
{ "event": "task.state_change",   "data": { ... } }
```

---

## 7. 运行时

### 7.1 启动流程
```
uvx claude-mesh serve
  ├─ 加载 ~/.team-bus/roles/ 所有 yaml
  ├─ 初始化 SQLite（若不存在则 migrate）
  ├─ 启动 FastAPI (127.0.0.1:5173)
  │   └─ 静态文件 serve Web Dashboard
  └─ 主进程进入 MCP stdio 循环
```

### 7.2 Claude Code 接入
`.mcp.json` 或 `~/.claude.json`：
```json
{
  "mcpServers": {
    "claude-mesh": {
      "command": "uvx",
      "args": ["claude-mesh", "mcp"]
    }
  }
}
```

### 7.3 首次运行初始化
- 创建 `~/.team-bus/` 目录
- 复制 `presets/*.yaml` 到 `~/.team-bus/roles/`
- 创建 `~/.team-bus/data.db`
- 创建 `~/.team-bus/config.toml`

---

## 8. 技术栈总结

| 层 | 选型 | 理由 |
|----|------|------|
| MCP SDK | `mcp` (Python 官方) | 最成熟、更新最快 |
| HTTP | FastAPI | 异步、WebSocket 友好、OpenAPI 自动 |
| DB | SQLite (via `aiosqlite`) | 零依赖、单文件、够用 |
| 校验 | Pydantic v2 | FastAPI 原生、类型友好 |
| 前端框架 | Next.js 15 (App Router) | 生态成熟、SSG 便于打包 |
| 样式 | Tailwind CSS v4 | 开发速度、一致性 |
| 组件 | shadcn/ui | 可定制、零运行时依赖 |
| 状态 | Zustand | 轻量、比 Redux 简洁 |
| WS 客户端 | 原生 WebSocket + 自写 reconnect | 无需额外依赖 |
| 打包 | `hatch` / `uv` | PyPI 发布友好 |
| 前端打包进 Python 包 | `importlib.resources` | 标准做法 |

---

## 9. 未决问题 (待用户确认)

1. **Server 端口**：默认 5173 是否合适？Vite 默认端口，可能冲突。建议改为 `51734`（随机选定但方便记忆）。
2. **MCP Session 与 agent_id 的持久化**：关窗口再开会是新 session，是否应该让用户通过 `session_name` 参数延续 agent_id？
3. **消息的 "to"**：按 role 发送 vs 按 agent_id 发送。当前设计按 role——如果同一 role 有多个窗口，默认全部送达还是轮询？
4. **Dashboard 是否要内嵌到 MCP Server 进程**，还是独立一个端口？倾向前者（零配置）。
