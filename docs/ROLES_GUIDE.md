# Custom Roles Guide

Learn how to create and manage custom roles for claude-mesh.

## What is a Role?

A role defines:
- How an agent behaves
- What messages it receives
- Display properties (icon, color)
- Onboarding instructions

## Role File Format

Roles are YAML files in `~/.team-bus/roles/`:

```yaml
name: myrole
icon: "🤖"
color: "#FF5733"
description: My custom role
system_prompt_hint: You are a helpful assistant
subscription_rules:
  - msg_type: task_assigned
    pattern: "myrole"
  - msg_type: broadcast
onboarding_prompt: |
  Welcome to the team as a myrole agent!
  Your responsibilities are...
```

## Creating a Role

### Method 1: CLI

```bash
claude-mesh role add myrole \
  --icon "🤖" \
  --color "#FF5733" \
  --description "My custom role"
```

### Method 2: YAML File

Create `~/.team-bus/roles/myrole.yaml`:

```yaml
name: myrole
icon: "🤖"
color: "#FF5733"
description: My custom role
system_prompt_hint: You are a myrole specialist
subscription_rules: []
onboarding_prompt: Welcome!
```

## Role Schema

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Unique role identifier |
| `icon` | string | Yes | Emoji icon |
| `color` | string | Yes | Hex color (e.g., #FF5733) |
| `description` | string | Yes | Role description |
| `system_prompt_hint` | string | Yes | Hint for system prompt |
| `subscription_rules` | array | Yes | Message routing rules |
| `onboarding_prompt` | string | Yes | Onboarding instructions |

## Subscription Rules

Rules define which messages an agent with this role receives:

```yaml
subscription_rules:
  - msg_type: task_assigned      # Receive task assignments
    pattern: "backend"            # Only if content matches
  - msg_type: broadcast           # Receive all broadcasts
  - msg_type: direct             # Receive direct messages
```

### Pattern Matching

The `pattern` field filters messages by content:

```yaml
- msg_type: task_assigned
  pattern: "backend"  # Only tasks with "backend" in content
```

## Exporting and Importing

### Export

```bash
claude-mesh role export architect --output architect.yaml
```

### Import

```bash
claude-mesh role import architect.yaml
```

## Modifying Preset Roles

Don't edit preset files directly. Instead:

1. Export the preset:
   ```bash
   claude-mesh role export architect
   ```

2. Edit the exported file

3. Delete the preset:
   ```bash
   claude-mesh role rm architect
   ```

4. Import your modified version:
   ```bash
   claude-mesh role import architect.yaml
   ```

## Best Practices

1. **Use descriptive icons**: Pick emojis that match the role's purpose
2. **Choose contrasting colors**: Make agents visually distinguishable
3. **Write clear descriptions**: Help humans understand the role
4. **Be specific with patterns**: Avoid catching too many messages
5. **Document onboarding**: Help new agents understand their job

## Example: Data Scientist Role

```yaml
name: data_scientist
icon: "📊"
color: "#0EA5E9"
description: Data analysis and machine learning specialist
system_prompt_hint: |
  You are a data scientist. You help with:
  - Data analysis and visualization
  - Machine learning model development
  - Statistical analysis
subscription_rules:
  - msg_type: research_request
  - msg_type: data_query
    pattern: "analysis"
onboarding_prompt: |
  Welcome, Data Scientist!

  You specialize in analyzing data and building ML models.
  When asked to analyze data:
  1. Understand the business question
  2. Explore the available data
  3. Build and validate models
  4. Present findings clearly
```

## Troubleshooting

**Role not loading:**
- Check YAML syntax (use quotes for special chars)
- Verify `name` matches filename
- Run `claude-mesh doctor` for diagnostics

**Messages not received:**
- Check subscription rules match message type
- Verify pattern matches message content
- Agent must be registered with the correct role
