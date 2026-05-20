"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { fetchTeam, type TeamMember } from "@/lib/api";
import { useTeamStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { Users, Wifi, WifiOff, Clock, MoreVertical, UserMinus, Loader2 } from "lucide-react";

const statusConfig = {
  active: { label: "Active", color: "bg-emerald-500", icon: Wifi },
  idle: { label: "Idle", color: "bg-amber-500", icon: Clock },
  offline: { label: "Offline", color: "bg-zinc-400", icon: WifiOff },
};

function formatLastSeen(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);

  if (diffMins < 1) return "Just now";
  if (diffMins < 60) return `${diffMins}m ago`;
  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  return `${diffDays}d ago`;
}

interface MemberCardProps {
  member: TeamMember;
  onRemove?: (agentId: string) => void;
}

function MemberCard({ member, onRemove }: MemberCardProps) {
  const [showMenu, setShowMenu] = useState(false);
  const [isRemoving, setIsRemoving] = useState(false);
  const status = statusConfig[member.status];
  const StatusIcon = status.icon;

  async function handleRemove() {
    setIsRemoving(true);
    try {
      await onRemove?.(member.agent_id);
    } finally {
      setIsRemoving(false);
      setShowMenu(false);
    }
  }

  const initials = (member.display_name || member.role || "??")
    .split(" ")
    .map((n) => n[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <Card className="relative">
      <CardHeader className="pb-2">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <Avatar className="h-10 w-10" style={{ backgroundColor: member.color || "#6366f1" }}>
              <AvatarFallback className="text-white text-sm font-medium">
                {initials}
              </AvatarFallback>
            </Avatar>
            <div>
              <CardTitle className="text-sm font-medium">
                {member.display_name || member.role}
              </CardTitle>
              <p className="text-xs text-muted-foreground">@{member.role}</p>
            </div>
          </div>
          {member.status !== "offline" && (
            <div className="relative">
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8"
                onClick={() => setShowMenu(!showMenu)}
              >
                <MoreVertical className="h-4 w-4" />
              </Button>
              {showMenu && (
                <div className="absolute right-0 top-8 z-10 bg-card border border-border rounded-lg shadow-lg py-1 min-w-32">
                  <Button
                    variant="ghost"
                    size="sm"
                    className="w-full justify-start text-destructive hover:text-destructive"
                    onClick={handleRemove}
                    disabled={isRemoving}
                  >
                    {isRemoving ? (
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    ) : (
                      <UserMinus className="h-4 w-4 mr-2" />
                    )}
                    Remove
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex items-center gap-2">
          <span className={cn("h-2 w-2 rounded-full", status.color)} />
          <span className="text-xs text-muted-foreground">{status.label}</span>
          {member.last_seen && (
            <span className="text-xs text-muted-foreground ml-auto">
              {formatLastSeen(member.last_seen)}
            </span>
          )}
        </div>

        {member.capabilities && member.capabilities.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {member.capabilities.slice(0, 5).map((cap) => (
              <Badge key={cap} variant="secondary" className="text-xs">
                {cap}
              </Badge>
            ))}
            {member.capabilities.length > 5 && (
              <Badge variant="secondary" className="text-xs">
                +{member.capabilities.length - 5}
              </Badge>
            )}
          </div>
        )}

        {member.session_id && (
          <p className="text-xs text-muted-foreground font-mono truncate">
            Session: {member.session_id.slice(0, 12)}...
          </p>
        )}
      </CardContent>
    </Card>
  );
}

export default function TeamPage() {
  const { members, setMembers } = useTeamStore();
  const [loading, setLoading] = useState(true);
  const [showOffline, setShowOffline] = useState(false);

  useEffect(() => {
    async function loadTeam() {
      try {
        const data = await fetchTeam().catch(() => []);
        setMembers(data as TeamMember[]);
      } catch (error) {
        console.error("Failed to load team:", error);
      } finally {
        setLoading(false);
      }
    }
    loadTeam();
  }, [setMembers]);

  const onlineMembers = members.filter((m) => m.status === "active" || m.status === "idle");
  const offlineMembers = members.filter((m) => m.status === "offline");

  const handleRemoveMember = async (agentId: string) => {
    console.log("Remove member:", agentId);
    setMembers(members.filter((m) => m.agent_id !== agentId));
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="text-muted-foreground">Loading team...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-background">
      <header className="border-b border-border bg-card px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-foreground">Team</h1>
            <p className="text-sm text-muted-foreground">
              {onlineMembers.length} members online
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowOffline(!showOffline)}
          >
            <Users className="h-4 w-4 mr-2" />
            {showOffline ? "Hide" : "Show"} offline ({offlineMembers.length})
          </Button>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto p-6">
        {onlineMembers.length > 0 && (
          <div className="mb-8">
            <h2 className="text-sm font-medium text-muted-foreground mb-4">Online</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {onlineMembers.map((member) => (
                <MemberCard
                  key={member.agent_id}
                  member={member}
                  onRemove={handleRemoveMember}
                />
              ))}
            </div>
          </div>
        )}

        {showOffline && offlineMembers.length > 0 && (
          <div>
            <h2 className="text-sm font-medium text-muted-foreground mb-4">
              Offline ({offlineMembers.length})
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 opacity-60">
              {offlineMembers.map((member) => (
                <MemberCard
                  key={member.agent_id}
                  member={member}
                  onRemove={handleRemoveMember}
                />
              ))}
            </div>
          </div>
        )}

        {onlineMembers.length === 0 && (!showOffline || offlineMembers.length === 0) && (
          <div className="text-center py-12">
            <Users className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
            <p className="text-muted-foreground">No team members yet</p>
            <p className="text-sm text-muted-foreground mt-1">
              Connect Claude Code windows to see them here
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
