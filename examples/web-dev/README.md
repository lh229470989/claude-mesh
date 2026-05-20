# Web Development Team Example

Example configuration for a web development team using team-bus-mcp.

## Team Setup

- **coordinator**: Project manager
- **architect**: System design
- **backend**: API and database
- **frontend**: UI/UX development
- **tester**: Quality assurance
- **reviewer**: Code review

## Usage Example

```python
import mcp

client = mcp.Client()

# Register agents
client.call_tool("register_agent", {
    "agent_id": "backend-1",
    "session_name": "Backend Dev Alice",
    "role": "backend"
})

# Create a task
client.call_tool("create_task", {
    "title": "Build user API",
    "description": "Implement CRUD for users",
    "priority": "high",
    "assignee_id": "backend-1"
})

# Send message to backend team
client.call_tool("send_message", {
    "from_agent_id": "coordinator-1",
    "to_role": "backend",
    "content": "New task: User API"
})
```

## Task Flow

1. Coordinator creates task
2. Task assigned to backend agent
3. Backend agent implements
4. Reviewer approves
5. Tester validates
6. Done!

## Key Features Used

- Role-based message routing
- Task state machine
- Agent heartbeat
- Real-time dashboard
