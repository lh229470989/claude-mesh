"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { fetchMessages, fetchTeam, type Message, type TeamMember } from "@/lib/api";
import { useMessagesStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { List, MessageSquare, Filter, X, Loader2 } from "lucide-react";

type ViewMode = "list" | "thread";

const typeColors: Record<string, string> = {
  task: "bg-blue-500/20 text-blue-400",
  result: "bg-emerald-500/20 text-emerald-400",
  question: "bg-amber-500/20 text-amber-400",
  status: "bg-purple-500/20 text-purple-400",
  reply: "bg-cyan-500/20 text-cyan-400",
  broadcast: "bg-pink-500/20 text-pink-400",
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

interface MessageFilters {
  from_agent?: string;
  to_role?: string;
  type?: string;
}

function MessagesContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { messages, setMessages } = useMessagesStore();
  const [viewMode, setViewMode] = useState<ViewMode>("list");
  const [selectedMessage, setSelectedMessage] = useState<Message | null>(null);
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [filters, setFilters] = useState<MessageFilters>({});
  const [showFilters, setShowFilters] = useState(false);

  useEffect(() => {
    const from = searchParams.get("from");
    const to = searchParams.get("to");
    const type = searchParams.get("type");

    setFilters({
      from_agent: from || undefined,
      to_role: to || undefined,
      type: type || undefined,
    });
  }, [searchParams]);

  useEffect(() => {
    fetchMessages({ limit: 100 })
      .then((data) => setMessages(data.messages))
      .catch(console.error);
    fetchTeam()
      .then(setMembers)
      .catch(console.error);
  }, [setMessages]);

  const filteredMessages = messages.filter((msg) => {
    if (filters.from_agent && msg.from_agent_id !== filters.from_agent) return false;
    if (filters.to_role && !msg.to_roles.includes(filters.to_role)) return false;
    if (filters.type && msg.type !== filters.type) return false;
    return true;
  });

  const threadMessages = filteredMessages.reduce((acc, msg) => {
    const key = msg.ref_task_id || msg.ref_message_id || msg.message_id;
    if (!acc[key]) acc[key] = [];
    acc[key].push(msg);
    return acc;
  }, {} as Record<string, Message[]>);

  function updateFilters(newFilters: Partial<MessageFilters>) {
    const params = new URLSearchParams();
    const merged = { ...filters, ...newFilters };
    if (merged.from_agent) params.set("from", merged.from_agent);
    if (merged.to_role) params.set("to", merged.to_role);
    if (merged.type) params.set("type", merged.type);
    router.push(`/messages?${params.toString()}`);
  }

  function clearFilters() {
    setFilters({});
    router.push("/messages");
  }

  const hasActiveFilters = Object.values(filters).some(Boolean);

  return (
    <>
      <header className="border-b border-border bg-card px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-foreground">Messages</h1>
            <p className="text-sm text-muted-foreground">
              {filteredMessages.length} messages
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Tabs value={viewMode} onValueChange={(v) => setViewMode(v as ViewMode)}>
              <TabsList>
                <TabsTrigger value="list">
                  <List className="h-4 w-4 mr-1" />
                  List
                </TabsTrigger>
                <TabsTrigger value="thread">
                  <MessageSquare className="h-4 w-4 mr-1" />
                  Thread
                </TabsTrigger>
              </TabsList>
            </Tabs>
            <Button
              variant={showFilters ? "secondary" : "outline"}
              size="sm"
              onClick={() => setShowFilters(!showFilters)}
            >
              <Filter className="h-4 w-4 mr-1" />
              Filters
              {hasActiveFilters && (
                <Badge variant="default" className="ml-2 h-5 w-5 p-0 justify-center">
                  {Object.values(filters).filter(Boolean).length}
                </Badge>
              )}
            </Button>
          </div>
        </div>

        {showFilters && (
          <div className="mt-4 flex flex-wrap gap-4 p-4 bg-muted/50 rounded-lg">
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">From Agent</label>
              <select
                className="w-full rounded border border-input bg-background px-3 py-1.5 text-sm"
                value={filters.from_agent || ""}
                onChange={(e) => updateFilters({ from_agent: e.target.value || undefined })}
              >
                <option value="">All agents</option>
                {members.map((m) => (
                  <option key={m.agent_id} value={m.agent_id}>
                    {m.display_name || m.role}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">To Role</label>
              <select
                className="w-full rounded border border-input bg-background px-3 py-1.5 text-sm"
                value={filters.to_role || ""}
                onChange={(e) => updateFilters({ to_role: e.target.value || undefined })}
              >
                <option value="">All roles</option>
                {Array.from(new Set(members.map((m) => m.role))).map((role) => (
                  <option key={role} value={role}>
                    {role}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Type</label>
              <select
                className="w-full rounded border border-input bg-background px-3 py-1.5 text-sm"
                value={filters.type || ""}
                onChange={(e) => updateFilters({ type: e.target.value || undefined })}
              >
                <option value="">All types</option>
                <option value="task">Task</option>
                <option value="result">Result</option>
                <option value="question">Question</option>
                <option value="status">Status</option>
                <option value="reply">Reply</option>
                <option value="broadcast">Broadcast</option>
              </select>
            </div>

            {hasActiveFilters && (
              <Button variant="ghost" size="sm" onClick={clearFilters} className="self-end">
                <X className="h-4 w-4 mr-1" />
                Clear
              </Button>
            )}
          </div>
        )}
      </header>

      <main className="p-6">
        {viewMode === "list" ? (
          <div className="space-y-3">
            {filteredMessages.map((message) => (
              <Card
                key={message.message_id}
                className="cursor-pointer hover:bg-accent/50 transition-colors"
                onClick={() => setSelectedMessage(message)}
              >
                <CardContent className="p-4">
                  <div className="flex items-start gap-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-sm font-medium text-foreground">
                          {message.from_display_name || message.from_role}
                        </span>
                        <Badge className={cn("text-xs", typeColors[message.type])}>
                          {message.type}
                        </Badge>
                        {message.ref_task_id && (
                          <Badge variant="secondary" className="text-xs">
                            Task
                          </Badge>
                        )}
                        <span className="text-xs text-muted-foreground ml-auto">
                          {formatTime(message.created_at)}
                        </span>
                      </div>
                      {message.subject && (
                        <p className="text-sm font-medium text-foreground mb-1 truncate">
                          {message.subject}
                        </p>
                      )}
                      {message.body && (
                        <p className="text-sm text-muted-foreground line-clamp-2">
                          {message.body}
                        </p>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}

            {filteredMessages.length === 0 && (
              <div className="text-center py-12">
                <p className="text-muted-foreground">No messages found</p>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {Object.entries(threadMessages).map(([key, msgs]) => (
              <Card key={key}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm flex items-center gap-2">
                    {msgs[0].subject || `Thread ${key.slice(0, 8)}`}
                    <Badge variant="secondary">{msgs.length} messages</Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {msgs.map((msg) => (
                    <div
                      key={msg.message_id}
                      className="pl-4 border-l-2 border-border cursor-pointer hover:bg-accent/30 transition-colors"
                      onClick={() => setSelectedMessage(msg)}
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-medium text-foreground">
                          {msg.from_display_name || msg.from_role}
                        </span>
                        <Badge className={cn("text-xs", typeColors[msg.type])}>
                          {msg.type}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          {formatTime(msg.created_at)}
                        </span>
                      </div>
                      {msg.body && (
                        <p className="text-sm text-muted-foreground line-clamp-2">
                          {msg.body}
                        </p>
                      )}
                    </div>
                  ))}
                </CardContent>
              </Card>
            ))}

            {Object.keys(threadMessages).length === 0 && (
              <div className="text-center py-12">
                <p className="text-muted-foreground">No threads found</p>
              </div>
            )}
          </div>
        )}
      </main>

      <Sheet open={!!selectedMessage} onOpenChange={() => setSelectedMessage(null)}>
        <SheetContent side="right" className="w-full sm:max-w-lg">
          {selectedMessage && (
            <>
              <SheetHeader>
                <SheetTitle className="flex items-center gap-2">
                  {selectedMessage.from_display_name || selectedMessage.from_role}
                  <Badge variant="outline">{selectedMessage.type}</Badge>
                </SheetTitle>
              </SheetHeader>
              <div className="mt-6 space-y-4">
                {selectedMessage.subject && (
                  <div>
                    <h3 className="text-sm font-medium text-muted-foreground mb-1">Subject</h3>
                    <p className="text-foreground">{selectedMessage.subject}</p>
                  </div>
                )}
                {selectedMessage.body && (
                  <div>
                    <h3 className="text-sm font-medium text-muted-foreground mb-1">Message</h3>
                    <p className="text-foreground whitespace-pre-wrap">{selectedMessage.body}</p>
                  </div>
                )}
                <div className="flex flex-wrap gap-4">
                  <div>
                    <h3 className="text-sm font-medium text-muted-foreground mb-1">To</h3>
                    <div className="flex gap-1 flex-wrap">
                      {selectedMessage.to_roles.map((role) => (
                        <Badge key={role} variant="secondary">{role}</Badge>
                      ))}
                    </div>
                  </div>
                  {selectedMessage.ref_task_id && (
                    <div>
                      <h3 className="text-sm font-medium text-muted-foreground mb-1">Task</h3>
                      <Badge variant="outline">{selectedMessage.ref_task_id}</Badge>
                    </div>
                  )}
                  {selectedMessage.ref_message_id && (
                    <div>
                      <h3 className="text-sm font-medium text-muted-foreground mb-1">In reply to</h3>
                      <Badge variant="outline">{selectedMessage.ref_message_id}</Badge>
                    </div>
                  )}
                  <div>
                    <h3 className="text-sm font-medium text-muted-foreground mb-1">Time</h3>
                    <p className="text-sm text-foreground">
                      {new Date(selectedMessage.created_at).toLocaleString()}
                    </p>
                  </div>
                </div>
              </div>
            </>
          )}
        </SheetContent>
      </Sheet>
    </>
  );
}

function MessagesLoading() {
  return (
    <div className="min-h-screen bg-background flex items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-muted-foreground">Loading messages...</p>
      </div>
    </div>
  );
}

export default function MessagesPage() {
  return (
    <Suspense fallback={<MessagesLoading />}>
      <MessagesContent />
    </Suspense>
  );
}