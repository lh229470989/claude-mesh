# Quick Start Guide

Get claude-mesh running in 5 minutes.

## 方式一：下载 .exe 直接运行（推荐）

1. 从 Release 页面下载 `claude-mesh.exe`
2. 双击运行
3. 浏览器打开 **http://localhost:51734**

## 方式二：从源码构建 .exe

```bash
pip install pyinstaller
python build-exe.py
dist\team-bus\claude-mesh.exe serve --port 51734
```

## 方式三：pip 安装后运行

```bash
pip install -e .
python -m claude_mesh.cli.main serve --port 51734
```

## Initialize（首次只需运行一次）

```bash
python -m claude_mesh.cli.main init
```

This creates configuration in `~/.team-bus/`.

## 启动服务器

```bash
python -m claude_mesh.cli.main serve --port 51734
```

You should see:
```
Starting claude-mesh server on 0.0.0.0:51734...
```

## 打开 Dashboard

Navigate to `http://localhost:51734` in your browser.

## 5. Register Your First Agent

Using MCP Inspector or an MCP client:

```json
{
  "tool": "register_agent",
  "arguments": {
    "agent_id": "my-agent-1",
    "session_name": "My First Agent",
    "role": "backend"
  }
}
```

## 6. Send a Message

```json
{
  "tool": "send_message",
  "arguments": {
    "from_agent_id": "my-agent-1",
    "to_role": "coordinator",
    "content": "Hello, coordinator!"
  }
}
```

## 7. Create a Task

```json
{
  "tool": "create_task",
  "arguments": {
    "title": "Build user auth",
    "description": "Implement login/logout",
    "priority": "high",
    "assignee_id": "backend-dev-1"
  }
}
```

## 8. Check Team

```json
{
  "tool": "list_team",
  "arguments": {}
}
```

## Next Steps

- Read [ROLES_GUIDE.md](ROLES_GUIDE.md) to customize roles
- Check the API docs in README.md
- Run `claude-mesh doctor` to verify setup

## Troubleshooting

**Server won't start:**
```bash
python -m claude_mesh.cli.main doctor
```

**Can't connect:**
- Check firewall settings
- Verify port 51734 is free

**Agent not found:**
- Ensure you called `register_agent` first
- Check heartbeat timeout (5 minutes default)

**`team-bus: command not found`:**
这是正常的。用 `python -m claude_mesh.cli.main` 代替：
```bash
python -m claude_mesh.cli.main serve --port 51734
```
