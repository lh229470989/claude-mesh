# Research Team Example

Example configuration for a research team using team-bus-mcp.

## Team Setup

- **coordinator**: Project manager
- **researcher**: Investigation and analysis
- **architect**: Technical feasibility
- **reviewer**: Quality assurance
- **doc_writer**: Documentation

## Usage Example

```python
import mcp

client = mcp.Client()

# Register research agents
client.call_tool("register_agent", {
    "agent_id": "researcher-1",
    "session_name": "Research Lead",
    "role": "researcher"
})

# Send research request
client.call_tool("send_message", {
    "from_agent_id": "coordinator-1",
    "to_role": "researcher",
    "msg_type": "research_request",
    "content": "Investigate LLM options for production"
})

# Create research task
client.call_tool("create_task", {
    "title": "LLM Evaluation",
    "description": "Compare Claude vs GPT-4",
    "priority": "high",
    "assignee_id": "researcher-1"
})
```

## Research Flow

1. Coordinator assigns research topic
2. Researcher investigates
3. Architect evaluates feasibility
4. Reviewer checks quality
5. Doc writer creates report

## Key Features Used

- Message filtering by type
- Role-based routing
- Task assignment
- Unread message tracking
