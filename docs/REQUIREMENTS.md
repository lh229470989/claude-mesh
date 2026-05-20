# claude-mesh 产品需求文档 (PRD)

> 版本：v0.1 (draft)
> 日期：2026-04-23
> 作者：罗欢

---

## 1. 背景与目标

### 1.1 背景
当前在 Claude Code 多窗口协作场景下，用户通常会：
- 开一个 Opus 窗口做规划/架构
- 开多个 Sonnet / 其他模型（Minimax、Kimi 等）窗口做执行
- 按角色分工：架构师、中控、后端、前端、测试等

**痛点**：多个窗口之间无法直接通讯，人工在窗口间复制粘贴信息是主要瓶颈，角色流转缺乏状态管理，容易丢上下文。

### 1.2 产品目标
构建一个**轻量、可迁移、跨模型**的多 Agent 通讯中枢（team-bus），让多个 Claude Code 窗口（及其他 MCP 兼容 Host）能够：
- 按角色注册加入同一个 team group
- 通过消息传递协作（任务分派、结果反馈、问题咨询）
- 由中控（coordinator）角色进行路由决策
- 拥有可视化 Dashboard 观察整体协作状态

### 1.3 非目标 (Out of Scope)
- 不做模型推理本身（只做消息中枢）
- 不做权限/认证系统（v0.1 假设本机单用户环境）
- 不做跨机器分布式（v0.1 只支持 localhost）
- 不做代码执行沙箱

---

## 2. 用户场景

### 场景 A：功能开发
1. 用户开 4 个 Claude Code 窗口，分别注册为 `architect`、`coordinator`、`backend`、`frontend`
2. 架构师拆解需求，创建 task 并派发给 backend
3. backend 接到 task 后开始实现，完成后发 `result` 给 coordinator
4. coordinator 根据规则决策：需要前端配合 → 通知 frontend；需要验证 → 召唤 tester
5. 全程可在 Web Dashboard 看到消息流、任务看板、成员状态

### 场景 B：研究型任务
1. 开 `researcher` × 3（并行收集不同信息源）+ `synthesizer` × 1
2. researcher 并行工作，完成后统一汇报给 synthesizer
3. synthesizer 整合结论

### 场景 C：给他人分享使用
1. 用户 A 把 claude-mesh 配置分享给用户 B
2. 用户 B 执行 `uvx claude-mesh` + 复制 `.mcp.json` 片段
3. 5 分钟内即可使用

---

## 3. 功能需求

### 3.1 核心功能清单

| 编号 | 功能 | 优先级 |
|------|------|--------|
| F1 | MCP Server (消息总线核心) | P0 |
| F2 | 自定义角色系统 | P0 |
| F3 | 预设角色模板库 | P0 |
| F4 | Web Dashboard (图形化界面) | P0 |
| F5 | 消息持久化 (SQLite) | P0 |
| F6 | 任务状态机 | P1 |
| F7 | 角色在线状态 & 心跳 | P1 |
| F8 | 消息搜索 & 过滤 | P2 |
| F9 | 会话导出 (JSON/Markdown) | P2 |
| F10 | 多 team 隔离 (workspace) | P2 |

### 3.2 F1 — MCP Server 核心

**需求**：
- 提供标准 MCP 协议的 Server，支持 stdio 和 HTTP/SSE 两种传输
- 暴露以下工具（agent 可调用）：
  - `register_agent(role, capabilities?)` — 注册加入 team
  - `send_message(to, type, subject, body, ref_task_id?)` — 发消息
  - `check_inbox(unread_only?, limit?)` — 拉取未读消息（非阻塞）
  - `wait_for_message(filter, timeout_sec?)` — 阻塞等待消息（带超时）
  - `ack_message(message_id)` — 标记已读
  - `reply(message_id, body)` — 回复消息
  - `create_task(title, assignee_role, description)` — 创建任务
  - `update_task(task_id, state)` — 更新任务状态
  - `list_tasks(filter?)` — 列出任务
  - `list_team()` — 查看当前 team 成员与状态
  - `list_roles()` — 查看可用角色模板
- 所有工具返回 JSON，错误走 MCP 标准错误响应

### 3.3 F2 — 自定义角色系统

**需求**：
- 角色定义为声明式 YAML 文件，存储在 `~/.team-bus/roles/` 或项目本地 `.team-bus/roles/`
- 单个角色文件结构：
  ```yaml
  name: backend
  display_name: "后端工程师"
  description: "负责 API 和数据层实现"
  responsibilities:
    - 实现业务接口
    - 编写单元测试
    - 数据库设计
  subscribes_to:              # 默认订阅的消息类型
    - type: task
      filter: { assignee: self }
    - type: question
      filter: { to: backend }
  default_reply_to: coordinator   # 完成后默认汇报对象
  system_prompt_hint: |           # 注入到 agent 的 prompt 片段
    你是后端工程师。收到任务后先 check_inbox，
    完成任务后调 send_message(to="coordinator", type="result")。
  icon: "⚙️"                  # Dashboard 显示用
  color: "#4A90E2"
  ```
- 支持的操作：
  - CLI：`claude-mesh role add/edit/rm/list`
  - Web UI：角色管理页可视化增删改查
  - 导入/导出：`claude-mesh role export <name>` 生成可分享的 yaml 片段
- 用户自定义的角色与预设角色等价使用

### 3.4 F3 — 预设角色模板库

**需求**：首次启动时自动安装到 `~/.team-bus/roles/`，用户可修改或删除。

必须包含以下预设角色：

| name | 中文名 | 典型职责 |
|------|--------|---------|
| `architect` | 架构师 | 需求拆解、技术选型、任务派发 |
| `coordinator` | 中控 | 消息路由、流程调度、进度跟踪 |
| `backend` | 后端 | API/数据层实现 |
| `frontend` | 前端 | UI/交互实现 |
| `tester` | 测试 | 编写测试、验证功能 |
| `reviewer` | 代码审查 | Review PR、提出修改建议 |
| `researcher` | 研究员 | 信息搜集、资料整理 |
| `devops` | 运维 | 部署、监控、CI/CD |
| `doc_writer` | 文档 | 编写/更新文档 |

每个预设角色需要配套：
- 完整的 yaml 定义文件
- 一段推荐的 "onboarding prompt"（用户复制到对应窗口使用）

### 3.5 F4 — Web Dashboard（图形化界面）

**设计原则**：
- 现代、美观，避免廉价感
- 参考 Linear / Raycast / Vercel Dashboard 的设计语言
- 深色模式优先，支持浅色切换
- 响应式（至少支持 1280×720 ~ 2560×1440）

**页面清单**：

#### (1) 总览页 (/)
- 顶部：当前 team 名称、在线成员头像条（头像显示 icon + color）
- 左侧栏：成员列表（role、display_name、最后活跃时间、状态点：active/idle/offline）
- 主区域：消息时间线（实时流式更新，WebSocket 推送）
  - 每条消息卡片：发送方 avatar、to（可多人）、type badge、subject、body 预览、时间戳
  - 点击展开完整 body
  - 关联 task 的消息显示 task 徽标，点击跳转
- 右侧栏：任务看板缩略（4 列 Kanban：todo/in_progress/blocked/done）

#### (2) 消息页 (/messages)
- 筛选器：发送方、接收方、类型、时间范围、是否关联 task
- 列表视图 / 对话树视图（按 ref_task_id 聚合成线程）切换
- 点击单条 → 详情抽屉

#### (3) 任务看板 (/tasks)
- Kanban 视图（todo/in_progress/blocked/done 四列）
- 卡片显示：title、assignee avatar、关联消息数、创建时间
- 支持拖拽换状态（同步调 update_task）
- 点击卡片 → 详情面板（description、消息历史）

#### (4) 成员管理 (/team)
- 卡片列表展示所有角色（包括离线的历史角色）
- 每张卡片：icon、display_name、role、capabilities 标签、状态、"手动踢出" 按钮

#### (5) 角色管理 (/roles)
- 左栏：角色列表（预设 / 自定义 两个分组）
- 右栏：选中角色后显示 yaml 编辑器（Monaco Editor）
- 操作：新建、复制、编辑、删除、导出、导入
- 支持从 yaml 文件直接拖入导入

#### (6) 设置 (/settings)
- Server 地址与端口
- 数据库位置（只读显示）
- 主题切换
- 清空历史 / 导出会话
- MCP 接入配置片段（提供一键复制）

**技术选型建议**：
- 前端：Next.js 15 (App Router) + TypeScript + Tailwind CSS v4 + shadcn/ui
- 状态管理：Zustand
- WebSocket：原生或 socket.io-client
- 图标：Lucide React
- 代码编辑：Monaco Editor
- 动画：Framer Motion（消息入场动画、状态切换过渡）

### 3.6 F5 — 消息持久化

- 存储：SQLite 单文件数据库，路径 `~/.team-bus/data.db`
- 表结构见 ARCHITECTURE.md
- 支持历史回放：启动 Dashboard 时加载最近 N 条消息
- 保留策略：默认保留 30 天，可在设置中调整

### 3.7 F6 — 任务状态机

状态转移：
```
     ┌──────┐
     │ todo │
     └───┬──┘
         │ 认领
         ▼
  ┌─────────────┐     被阻塞     ┌─────────┐
  │ in_progress ├──────────────→ │ blocked │
  └──────┬──────┘ ←──────────────┴────┬────┘
         │ 完成         解除阻塞       │
         ▼                             │
     ┌──────┐                          │
     │ done │←─────────────────────────┘
     └──────┘
```
- 状态变更自动生成一条 `type=status_change` 的消息广播
- blocked 时必须写 `blocked_reason`

### 3.8 F7 — 心跳与在线状态

- Agent 每 30s 调一次 `heartbeat()`（或任何其他工具调用都自动更新 last_seen）
- 状态规则：
  - `active`：last_seen < 60s
  - `idle`：60s ≤ last_seen < 5min
  - `offline`：last_seen ≥ 5min
- Dashboard 用状态点颜色区分（绿/黄/灰）

---

## 4. 非功能需求

### 4.1 易部署 / 迁移性 (P0)
- 一条命令启动：`uvx claude-mesh` 或 `pipx install claude-mesh && claude-mesh serve`
- 零外部依赖（不依赖 Redis / Postgres / Docker）
- 配置零入门：无 `.mcp.json` 配置片段一键复制即用
- 跨平台：Windows / macOS / Linux

### 4.2 性能
- 单机支持 10 个并发 agent 无压力
- 消息写入延迟 < 50ms（p95）
- Dashboard WebSocket 推送延迟 < 200ms

### 4.3 可观测性
- 所有 MCP 工具调用记录结构化日志（JSON Lines）
- 日志文件 `~/.team-bus/logs/bus.jsonl`
- 支持 `--log-level debug` 启动参数

### 4.4 安全
- v0.1 只绑定 127.0.0.1（不暴露外网）
- Dashboard 如需远程访问，要求通过 SSH tunnel
- 未来版本考虑 Bearer Token 认证

---

## 5. 交付范围划分

### v0.1 (MVP) — 必须交付
- F1、F2、F3、F5 完整实现
- F4 的 (1)(2)(3)(5) 四个核心页面
- F7 基础心跳
- 一份 README + 快速上手指南

### v0.2
- F4 补齐 (4)(6)
- F6 任务状态机完整
- F8 消息搜索

### v0.3+
- F9、F10
- 认证与多用户
- 跨机器部署

---

## 6. 成功标准

- 用户 4 个 Claude Code 窗口能在 5 分钟内完成 team 组建并开始协作
- Dashboard 在消息到达后 < 1s 内可见
- 陌生用户按 README 从零部署 ≤ 10 分钟
- 自定义一个新角色 ≤ 3 分钟（通过 Web UI）
