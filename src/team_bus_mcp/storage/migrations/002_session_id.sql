-- Add session_id to messages and tasks so callers can scope work to a thread.
-- Nullable + no foreign key — sessions are opaque user-supplied strings, not
-- a managed entity. Index for fast filtering by session.

ALTER TABLE messages ADD COLUMN session_id TEXT;
ALTER TABLE tasks ADD COLUMN session_id TEXT;

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
CREATE INDEX IF NOT EXISTS idx_tasks_session ON tasks(session_id);
