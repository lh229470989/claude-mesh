"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { fetchTasks, updateTask, fetchTeam, type Task, type TaskState, type TeamMember } from "@/lib/api";
import { useTasksStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { Loader2, GripVertical, AlertCircle, CheckCircle2, Clock, ListTodo } from "lucide-react";

const stateConfig: Record<TaskState, { label: string; icon: typeof ListTodo; color: string; border: string }> = {
  todo: { label: "To Do", icon: ListTodo, color: "text-zinc-400", border: "border-zinc-500/30" },
  in_progress: { label: "In Progress", icon: Clock, color: "text-blue-400", border: "border-blue-500/30" },
  blocked: { label: "Blocked", icon: AlertCircle, color: "text-red-400", border: "border-red-500/30" },
  done: { label: "Done", icon: CheckCircle2, color: "text-emerald-400", border: "border-emerald-500/30" },
};

const nextStates: Record<TaskState, TaskState[]> = {
  todo: ["in_progress"],
  in_progress: ["blocked", "done"],
  blocked: ["in_progress"],
  done: [],
};

function formatTime(dateStr: string): string {
  const date = new Date(dateStr);
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

interface TaskDetailProps {
  task: Task;
  members: TeamMember[];
  onUpdate: (taskId: string, updates: { state?: TaskState; blocked_reason?: string }) => Promise<void>;
}

function TaskDetail({ task, members, onUpdate }: TaskDetailProps) {
  const [blockedReason, setBlockedReason] = useState(task.blocked_reason || "");
  const [isUpdating, setIsUpdating] = useState(false);
  const config = stateConfig[task.state];

  async function handleStateChange(newState: TaskState) {
    setIsUpdating(true);
    try {
      const updates: { state: TaskState; blocked_reason?: string } = { state: newState };
      if (newState === "blocked" && !task.blocked_reason) {
        updates.blocked_reason = blockedReason || "No reason provided";
      }
      await onUpdate(task.task_id, updates);
    } finally {
      setIsUpdating(false);
    }
  }

  const creator = members.find((m) => m.role === task.creator_role);
  const assignee = task.assignee_role ? members.find((m) => m.role === task.assignee_role) : null;

  return (
    <>
      <SheetHeader className="px-1">
        <SheetTitle className="flex items-center gap-2">
          {task.title}
          <Badge variant="outline" className={cn("text-xs", config.color)}>
            {config.label}
          </Badge>
        </SheetTitle>
      </SheetHeader>
      <div className="mt-6 space-y-4">
        {task.description && (
          <div>
            <h3 className="text-sm font-medium text-muted-foreground mb-1">Description</h3>
            <p className="text-foreground whitespace-pre-wrap">{task.description}</p>
          </div>
        )}

        <div className="grid grid-cols-2 gap-4">
          <div>
            <h3 className="text-sm font-medium text-muted-foreground mb-1">Creator</h3>
            <p className="text-sm text-foreground">
              {creator?.display_name || task.creator_role}
            </p>
          </div>
          {task.assignee_role && (
            <div>
              <h3 className="text-sm font-medium text-muted-foreground mb-1">Assignee</h3>
              <p className="text-sm text-foreground">
                {assignee?.display_name || task.assignee_role}
              </p>
            </div>
          )}
        </div>

        {task.state === "blocked" && task.blocked_reason && (
          <div>
            <h3 className="text-sm font-medium text-muted-foreground mb-1">Blocked Reason</h3>
            <p className="text-sm text-red-400">{task.blocked_reason}</p>
          </div>
        )}

        <div className="flex flex-wrap gap-4">
          <div>
            <h3 className="text-sm font-medium text-muted-foreground mb-1">Created</h3>
            <p className="text-sm text-foreground">{formatTime(task.created_at)}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-muted-foreground mb-1">Updated</h3>
            <p className="text-sm text-foreground">{formatTime(task.updated_at)}</p>
          </div>
        </div>

        <div className="pt-4 border-t">
          <h3 className="text-sm font-medium text-muted-foreground mb-2">Actions</h3>
          <div className="flex flex-wrap gap-2">
            {nextStates[task.state].map((state) => {
              const Icon = stateConfig[state].icon;
              return (
                <Button
                  key={state}
                  variant="outline"
                  size="sm"
                  onClick={() => handleStateChange(state)}
                  disabled={isUpdating}
                  className={cn(stateConfig[state].color)}
                >
                  {isUpdating ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-1" />
                  ) : Icon ? (
                    <Icon className="h-4 w-4 mr-1" />
                  ) : null}
                  Move to {stateConfig[state].label}
                </Button>
              );
            })}
          </div>

          {task.state === "blocked" && !task.blocked_reason && (
            <div className="mt-3">
              <label className="text-xs text-muted-foreground mb-1 block">Blocked Reason</label>
              <textarea
                className="w-full rounded border border-input bg-background px-3 py-2 text-sm"
                rows={2}
                value={blockedReason}
                onChange={(e) => setBlockedReason(e.target.value)}
                placeholder="Enter reason for blocking..."
              />
            </div>
          )}
        </div>
      </div>
    </>
  );
}

export default function TasksPage() {
  const { tasks, setTasks, updateTask: updateTaskInStore } = useTasksStore();
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [selectedTask, setSelectedTask] = useState<Task | null>(null);
  const [viewMode, setViewMode] = useState<"kanban" | "list">("kanban");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [tasksData, teamData] = await Promise.all([
          fetchTasks().catch(() => []),
          fetchTeam().catch(() => []),
        ]);
        setTasks(tasksData as Task[]);
        setMembers(teamData as TeamMember[]);
      } catch (error) {
        console.error("Failed to load tasks:", error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [setTasks]);

  const tasksByState = {
    todo: tasks.filter((t) => t.state === "todo"),
    in_progress: tasks.filter((t) => t.state === "in_progress"),
    blocked: tasks.filter((t) => t.state === "blocked"),
    done: tasks.filter((t) => t.state === "done"),
  };

  async function handleUpdateTask(taskId: string, updates: { state?: TaskState; blocked_reason?: string }) {
    try {
      const updated = await updateTask(taskId, updates);
      updateTaskInStore(taskId, updated);
      setSelectedTask(updated);
    } catch (error) {
      console.error("Failed to update task:", error);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="text-muted-foreground">Loading tasks...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-background">
      <header className="border-b border-border bg-card px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-foreground">Tasks</h1>
            <p className="text-sm text-muted-foreground">
              {tasks.length} tasks across all columns
            </p>
          </div>
          <Tabs value={viewMode} onValueChange={(v) => setViewMode(v as "kanban" | "list")}>
            <TabsList>
              <TabsTrigger value="kanban">Kanban</TabsTrigger>
              <TabsTrigger value="list">List</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
      </header>

      {viewMode === "kanban" ? (
        <main className="flex-1 overflow-x-auto p-6">
          <div className="flex gap-4 h-full min-w-max">
            {(["todo", "in_progress", "blocked", "done"] as const).map((state) => {
              const config = stateConfig[state];
              const stateTasks = tasksByState[state];
              return (
                <div key={state} className="w-80 flex flex-col bg-muted/30 rounded-xl">
                  <div className="p-4 border-b border-border flex items-center gap-2">
                    <config.icon className={cn("h-4 w-4", config.color)} />
                    <h2 className={cn("font-semibold text-sm", config.color)}>{config.label}</h2>
                    <Badge variant="secondary" className="ml-auto text-xs">
                      {stateTasks.length}
                    </Badge>
                  </div>
                  <div className="flex-1 overflow-y-auto p-3 space-y-3">
                    {stateTasks.map((task) => (
                      <Card
                        key={task.task_id}
                        className={cn(
                          "cursor-pointer hover:bg-accent/50 transition-colors border-l-4",
                          config.border
                        )}
                        onClick={() => setSelectedTask(task)}
                      >
                        <CardHeader className="p-3 pb-1">
                          <CardTitle className="text-sm font-medium">
                            {task.title}
                          </CardTitle>
                        </CardHeader>
                        <CardContent className="p-3 pt-1">
                          {task.assignee_role && (
                            <p className="text-xs text-muted-foreground">
                              {task.assignee_role}
                            </p>
                          )}
                          <p className="text-xs text-muted-foreground mt-1">
                            {formatTime(task.created_at)}
                          </p>
                        </CardContent>
                      </Card>
                    ))}
                    {stateTasks.length === 0 && (
                      <div className="text-center py-8">
                        <p className="text-xs text-muted-foreground">No tasks</p>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </main>
      ) : (
        <main className="flex-1 overflow-y-auto p-6">
          <div className="space-y-3 max-w-4xl">
            {tasks.map((task) => {
              const config = stateConfig[task.state];
              return (
                <Card
                  key={task.task_id}
                  className={cn("cursor-pointer hover:bg-accent/50 transition-colors border-l-4", config.border)}
                  onClick={() => setSelectedTask(task)}
                >
                  <CardContent className="p-4">
                    <div className="flex items-center gap-4">
                      <GripVertical className="h-4 w-4 text-muted-foreground cursor-grab" />
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-foreground">{task.title}</span>
                          <Badge variant="outline" className={cn("text-xs", config.color)}>
                            {config.label}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-4 mt-1">
                          {task.assignee_role && (
                            <span className="text-xs text-muted-foreground">
                              {task.assignee_role}
                            </span>
                          )}
                          <span className="text-xs text-muted-foreground">
                            {formatTime(task.created_at)}
                          </span>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
            {tasks.length === 0 && (
              <div className="text-center py-12">
                <p className="text-muted-foreground">No tasks found</p>
              </div>
            )}
          </div>
        </main>
      )}

      <Sheet open={!!selectedTask} onOpenChange={() => setSelectedTask(null)}>
        <SheetContent side="right" className="w-full sm:max-w-lg">
          {selectedTask && (
            <TaskDetail
              task={selectedTask}
              members={members}
              onUpdate={handleUpdateTask}
            />
          )}
        </SheetContent>
      </Sheet>
    </div>
  );
}
