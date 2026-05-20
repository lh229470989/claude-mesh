# claude-mesh

Multi-agent communication hub for Claude Code collaboration.

## Features

- **MCP Server**: Model Context Protocol server exposing 22 tools for agent coordination
- **Inter-Agent Messaging**: Send/receive messages between Claude Code windows
- **Task Management**: Full task lifecycle with state machine and assignments
- **Skill System**: Preset capability packs (code_review, root_cause, summarize, db_migration)
- **Scheduled Actions**: Recurring task/message automation
- **Approval Gates**: Task-level approvals with role-based routing
- **Role Registry**: 9 preset roles + custom role support
- **Web Dashboard**: Real-time monitoring via WebSocket + SSE

## Quick Start

### 1. 启动服务器

```bash
# 方式一：直接运行（推荐）
python -m claude_mesh.cli.main serve --port 51734

# 方式二：下载 .exe 后双击运行
claude-mesh.exe serve --port 51734
```

Dashboard 地址：**http://localhost:51734**

### 2. 接入 Claude Code（MCP 配置）

在 `~/.claude.json` 中添加：

```json
{
  "mcpServers": {
    "claude-mesh": {
      "command": "python",
      "args": ["-m", "claude_mesh.cli.main", "mcp"]
    }
  }
}
```

Windows 用户如果装了虚拟环境，改用完整路径：

```json
{
  "mcpServers": {
    "claude-mesh": {
      "command": "C:\\Users\\YOUR_NAME\\project\\claude-mesh\\.venv\\Scripts\\python.exe",
      "args": ["-m", "claude_mesh.cli.main", "mcp"]
    }
  }
}
```

配置后重启 Claude Code，输入 `/mcp` 或在对话中说 "用 claude-mesh" 即可调用。

### 3. 每个窗口注册自己的 Agent

每个 Claude Code 窗口对应一个独立的 MCP server 进程。首次使用时需要在该窗口注册一次：

```
用 claude-mesh 注册 agent_id=alice, role=architect
```

注册成功后，该窗口自动绑定到这个 agent，后续调用可省略 `session_id` 参数。

> **关键概念**：不同窗口是不同进程，数据通过 SQLite 共享。每个窗口只需注册一次，永久绑定直到该窗口关闭。

---

## 完整使用指南

### Agent 管理

| 工具 | 说明 | 示例 |
|------|------|------|
| `register_agent` | 注册并绑定当前窗口 | `register_agent(agent_id="alice", role="architect")` |
| `unregister_agent` | 注销（默认标记 OFFLINE） | `unregister_agent()` 或 `unregister_agent(hard_delete=True)` |
| `prune_offline_agents` | 批量清理离线 agent | `prune_offline_agents(keep=["alice"])` |
| `heartbeat` | 保活心跳 | `heartbeat()` |
| `list_team` | 查看所有 agent | `list_team(online_only=True)` |
| `list_roles` | 查看所有角色 | `list_roles()` |

### 消息通信（跨窗口）

**窗口 A（alice）发消息给窗口 B（bob）：**

```
用 claude-mesh 的 send_message 给 bob 发消息，content="帮我 review 一下 PR #123"
```

**窗口 B（bob）查收：**

```
用 claude-mesh 的 check_inbox 查看收件箱
用 claude-mesh 的 check_inbox 只看未读消息，unread_only=true
```

**回复消息：**

```
用 claude-mesh 的 reply 回复消息 [MESSAGE_ID]，content="review 完了，有 2 个 comment"
```

**等待消息（阻塞直到收到）：**

```
用 claude-mesh 的 wait_for_message 等待来自 alice 的消息，timeout_sec=60
```

### 任务管理

**创建任务：**

```
用 claude-mesh 的 create_task 创建任务 "实现用户登录 API"，assignee_id="bob"，priority="high"
```

**查看任务：**

```
用 claude-mesh 的 list_tasks 查看分配给 bob 的任务
用 claude-mesh 的 list_tasks 查看状态为 in_progress 的任务
```

**更新状态：**

```
用 claude-mesh 的 update_task 更新任务 [TASK_ID]，status="in_progress"
用 claude-mesh 的 update_task 更新任务 [TASK_ID]，status="done"
```

任务状态流转：

```
pending → in_progress → done
              ↕
           blocked
```

### 技能系统

```
用 claude-mesh 的 list_skills 列出所有技能
用 claude-mesh 的 get_skill 获取 code_review 的详细说明
```

内置技能：

| 技能 | 用途 |
|------|------|
| `code_review` | 代码审查指南 |
| `root_cause` | 根因分析方法 |
| `summarize` | 内容摘要生成 |
| `db_migration` | 数据库迁移规范 |

### 定时任务

```
用 claude-mesh 的 create_schedule 创建定时任务，name="每日健康检查"，
    interval_seconds=86400，
    action_type="create_task"，
    action_data={"title":"健康检查","description":"检查所有服务状态","created_by":"system"}
```

```
用 claude-mesh 的 list_schedules 查看定时任务
用 claude-mesh 的 delete_schedule 删除定时任务 [SCHEDULE_ID]
```

### 审批流

**创建审批：**

```
用 claude-mesh 的 request_approval 为任务 [TASK_ID] 创建审批，
    approver_role="architect"，
    reason="需要架构师确认这个设计方案"
```

**审批决定：**

```
用 claude-mesh 的 decide_approval 审批 [APPROVAL_ID]，approved=true，reason="方案可行"
用 claude-mesh 的 decide_approval 审批 [APPROVAL_ID]，approved=false，reason="需要补充测试"
```

**查看审批：**

```
用 claude-mesh 的 list_approvals 查看 pending 的审批
```

> 审批被拒绝时，关联任务会自动变为 `blocked` 状态。

---

## 实战场景：两个 Claude Code 窗口协作

### 场景设定

- **窗口 1（alice）**：前端开发，`role=frontend`
- **窗口 2（bob）**：后端开发，`role=backend`

### 操作步骤

**步骤 1：窗口 1 注册 alice**

```
用 claude-mesh 的 register_agent 注册 agent_id=alice, role=frontend
```

**步骤 2：窗口 2 注册 bob**

```
用 claude-mesh 的 register_agent 注册 agent_id=bob, role=backend
```

**步骤 3：alice 创建任务分配给 bob**

```
用 claude-mesh 的 create_task 创建任务 "实现登录 API"，
    description="POST /api/login，支持邮箱+密码登录"，
    assignee_id="bob"，
    priority="high"
```

**步骤 4：bob 查看任务**

```
用 claude-mesh 的 list_tasks 查看分配给我的任务
```

**步骤 5：bob 开始处理**

```
用 claude-mesh 的 update_task 更新任务 [TASK_ID]，status="in_progress"
```

**步骤 6：bob 有问题，给 alice 发消息**

```
用 claude-mesh 的 send_message 给 alice 发消息，
    content="登录 API 需要支持 OAuth 吗？"
```

**步骤 7：alice 查收并回复**

```
用 claude-mesh 的 check_inbox 查看收件箱
用 claude-mesh 的 reply 回复消息 [MESSAGE_ID]，content="先不支持，第一期用密码登录即可"
```

**步骤 8：bob 完成任务**

```
用 claude-mesh 的 update_task 更新任务 [TASK_ID]，status="done"
```

**步骤 9：alice 查看状态**

```
用 claude-mesh 的 list_tasks 查看状态为 done 的任务
```

---

## 常用命令行

```bash
# 启动服务器（含 Dashboard）
python -m claude_mesh.cli.main serve --port 51734

# 启动 MCP server（供 Claude Code 调用）
python -m claude_mesh.cli.main mcp

# 初始化数据库（首次运行）
python -m claude_mesh.cli.main init

# 诊断检查
python -m claude_mesh.cli.main doctor

# 管理角色
python -m claude_mesh.cli.main role list
python -m claude_mesh.cli.main role add myrole --description "My role"
```

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/team` | GET | List agents |
| `/api/messages` | GET | List messages |
| `/api/tasks` | GET | List tasks |
| `/api/roles` | GET | List roles |
| `/api/skills` | GET | List skills |
| `/api/schedules` | GET | List schedules |
| `/api/approvals` | GET | List approvals |
| `/api/events/stream` | GET | SSE events stream |
| `/ws` | WS | WebSocket for real-time updates |

## Dashboard

启动服务器后访问 **http://localhost:51734**，可实时查看：

- Team members（在线状态、角色）
- Messages（收发记录）
- Tasks（任务看板）
- Events（实时消息推送 via SSE）

---

## 预置角色

| Role | Icon | Description |
|------|------|-------------|
| architect | 🏛️ | System architect |
| coordinator | 🎯 | Project coordinator |
| backend | ⚙️ | Backend developer |
| frontend | 🎨 | Frontend developer |
| tester | 🧪 | QA engineer |
| reviewer | 🔍 | Code reviewer |
| researcher | 🔬 | Research agent |
| devops | 🚀 | DevOps engineer |
| doc_writer | 📝 | Documentation writer |

---

## FAQ

**Q: session_id 是什么？还需要传吗？**

A: 注册后不需要。`register_agent` 成功后会自动绑定进程，后续调用均可省略 `session_id`。保留该参数是为了兼容旧版本。

**Q: 不同窗口能互相通信吗？**

A: 可以。虽然每个窗口是独立进程，但数据共享同一个 SQLite 数据库。一个窗口发送的消息，另一个窗口通过 `check_inbox` 即可收到。

**Q: 一个 agent 能在多个窗口登录吗？**

A: 可以，但每个窗口独立保活。多个窗口使用同一个 `agent_id` 时，各自的心跳都会更新该 agent 的在线状态。

**Q: 如何彻底删除一个 agent？**

A: `unregister_agent(hard_delete=True)` 会删除数据库中的 agent 记录。如果只是想标记离线，用不带参数的 `unregister_agent()`。

**Q: 审批被拒绝后任务会怎样？**

A: 自动变为 `blocked` 状态，需要重新审批或手动改为 `in_progress` 才能继续。

**Q: 可以给角色发消息吗？**

A: 可以。`send_message(to_role="backend")` 会自动路由给拥有该角色的一个在线 agent（如果没有在线的，则从所有该角色中随机选一个）。

**Q: Dashboard 不显示内容怎么办？**

A: 确认服务器已启动（`serve` 命令），且端口正确。如果页面空白，检查浏览器控制台是否有报错。

## License

MIT
