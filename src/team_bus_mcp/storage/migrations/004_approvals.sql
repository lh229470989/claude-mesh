-- Approval gates: each row asks an approver_role to approve/reject a task.
-- Independent of the task state machine. On rejection the manager transitions
-- the task to BLOCKED with the reason; on approval the task is unchanged so
-- the caller decides when to actually start it.

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    approver_role TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending', -- 'pending' | 'approved' | 'rejected'
    reason TEXT,
    decided_by TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_approvals_task ON approvals(task_id);
CREATE INDEX IF NOT EXISTS idx_approvals_role_status ON approvals(approver_role, status);
