-- Scheduled actions: fire create_task or send_message on an interval.
-- Cron expressions can be layered on later by adding a cron_expression column
-- and a parser. For the MVP we keep interval-based scheduling, which avoids
-- a new dependency while covering the common "every N minutes/hours" case.

CREATE TABLE IF NOT EXISTS schedules (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL,
    action_type TEXT NOT NULL,    -- 'create_task' | 'send_message'
    action_data TEXT NOT NULL,    -- JSON-encoded params for the action
    enabled INTEGER NOT NULL DEFAULT 1,
    last_run_at TEXT,
    next_run_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_schedules_enabled_next ON schedules(enabled, next_run_at);
