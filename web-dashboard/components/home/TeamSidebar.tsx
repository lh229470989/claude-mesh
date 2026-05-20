"use client";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { TeamMember } from "@/lib/api";

interface TeamSidebarProps {
  members: TeamMember[];
  collapsed?: boolean;
}

const statusColors = {
  active: "bg-emerald-500",
  idle: "bg-amber-500",
  offline: "bg-zinc-500",
};

function getInitials(name: string): string {
  return name
    .split(" ")
    .map((n) => n[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}

export function TeamSidebar({ members, collapsed = false }: TeamSidebarProps) {
  const sortedMembers = [...members].sort((a, b) => {
    const statusOrder = { active: 0, idle: 1, offline: 2 };
    const statusDiff = statusOrder[a.status] - statusOrder[b.status];
    if (statusDiff !== 0) return statusDiff;
    return new Date(a.joined_at).getTime() - new Date(b.joined_at).getTime();
  });

  return (
    <aside
      className={cn(
        "flex flex-col border-r border-border bg-card transition-all duration-300",
        collapsed ? "w-16" : "w-64"
      )}
    >
      <div className="p-4 border-b border-border">
        {!collapsed && (
          <h2 className="font-semibold text-sm text-foreground">Team Members</h2>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {sortedMembers.map((member) => (
          <div
            key={member.agent_id}
            className="flex items-center gap-3 p-2 rounded-lg hover:bg-accent transition-colors cursor-pointer"
          >
            <div className="relative">
              <Avatar className="h-8 w-8">
                <AvatarFallback
                  className="text-xs"
                  style={{ backgroundColor: member.color || "var(--primary)" }}
                >
                  {getInitials(member.display_name || member.role)}
                </AvatarFallback>
              </Avatar>
              <span
                className={cn(
                  "absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-card",
                  statusColors[member.status]
                )}
              />
            </div>

            {!collapsed && (
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground truncate">
                  {member.display_name || member.role}
                </p>
                <p className="text-xs text-muted-foreground capitalize">
                  {member.status}
                </p>
              </div>
            )}

            {!collapsed && member.capabilities && member.capabilities.length > 0 && (
              <Badge variant="secondary" className="text-xs">
                {member.capabilities[0]}
              </Badge>
            )}
          </div>
        ))}

        {sortedMembers.length === 0 && !collapsed && (
          <p className="text-sm text-muted-foreground p-4 text-center">
            No team members yet
          </p>
        )}
      </div>

      {!collapsed && (
        <div className="p-4 border-t border-border">
          <div className="text-xs text-muted-foreground">
            <span className="font-medium text-foreground">
              {members.filter((m) => m.status === "active").length}
            </span>{" "}
            active / {members.length} total
          </div>
        </div>
      )}
    </aside>
  );
}