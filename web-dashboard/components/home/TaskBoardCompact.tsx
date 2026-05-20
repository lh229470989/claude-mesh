"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import Link from "next/link";
import { cn } from "@/lib/utils";
import type { Task } from "@/lib/api";

interface TaskBoardCompactProps {
  tasks: Task[];
  collapsed?: boolean;
}

const stateColors = {
  todo: "bg-zinc-500/20 text-zinc-400 border-zinc-500/30",
  in_progress: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  blocked: "bg-red-500/20 text-red-400 border-red-500/30",
  done: "bg-emerald-500/20 text-emerald-400 border-emerald-500/30",
};

export function TaskBoardCompact({ tasks, collapsed = false }: TaskBoardCompactProps) {
  const tasksByState = {
    todo: tasks.filter((t) => t.state === "todo"),
    in_progress: tasks.filter((t) => t.state === "in_progress"),
    blocked: tasks.filter((t) => t.state === "blocked"),
    done: tasks.filter((t) => t.state === "done"),
  };

  if (collapsed) {
    return (
      <div className="w-16 border-l border-border bg-card flex items-center justify-center p-2">
        <div className="flex flex-col gap-1">
          {Object.entries(tasksByState).map(([state, stateTasks]) => (
            <div
              key={state}
              className={cn(
                "w-8 h-8 rounded flex items-center justify-center text-xs font-medium",
                stateTasks.length > 0 ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"
              )}
            >
              {stateTasks.length}
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <aside className="w-72 border-l border-border bg-card flex flex-col">
      <div className="p-4 border-b border-border flex items-center justify-between">
        <h2 className="font-semibold text-sm text-foreground">Tasks</h2>
        <Link
          href="/tasks"
          className="text-xs text-primary hover:underline"
        >
          View all
        </Link>
      </div>

      <div className="flex-1 overflow-y-auto p-3">
        <div className="grid grid-cols-2 gap-3">
          {(["todo", "in_progress", "blocked", "done"] as const).map((state) => (
            <div key={state} className="space-y-2">
              <div className="flex items-center gap-2">
                <Badge
                  variant="outline"
                  className={cn("text-xs", stateColors[state])}
                >
                  {state.replace("_", " ")}
                </Badge>
                <span className="text-xs text-muted-foreground">
                  {tasksByState[state].length}
                </span>
              </div>

              <div className="space-y-1">
                {tasksByState[state].slice(0, 2).map((task) => (
                  <Card key={task.task_id} className="p-2">
                    <p className="text-xs font-medium text-foreground truncate">
                      {task.title}
                    </p>
                    {task.assignee_role && (
                      <p className="text-xs text-muted-foreground mt-1">
                        {task.assignee_role}
                      </p>
                    )}
                  </Card>
                ))}
                {tasksByState[state].length > 2 && (
                  <p className="text-xs text-muted-foreground text-center">
                    +{tasksByState[state].length - 2} more
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </aside>
  );
}