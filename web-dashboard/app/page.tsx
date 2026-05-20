"use client";

import { useEffect, useState } from "react";
import { TeamSidebar } from "@/components/home/TeamSidebar";
import { MessageTimeline } from "@/components/home/MessageTimeline";
import { TaskBoardCompact } from "@/components/home/TaskBoardCompact";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Badge } from "@/components/ui/badge";
import { useTeamStore, useMessagesStore, useTasksStore, useUIStore } from "@/lib/stores";
import { fetchTeam, fetchMessages, fetchTasks, type Message, type TeamMember, type Task } from "@/lib/api";
import { wsClient } from "@/lib/ws";
import { PanelLeftClose, PanelRightClose, PanelLeft, PanelRight, Settings } from "lucide-react";
import Link from "next/link";

export default function HomePage() {
  const { members, setMembers } = useTeamStore();
  const { messages, setMessages, addMessage } = useMessagesStore();
  const { tasks, setTasks } = useTasksStore();
  const { leftSidebarCollapsed, rightSidebarCollapsed, toggleLeftSidebar, toggleRightSidebar } = useUIStore();
  const [selectedMessage, setSelectedMessage] = useState<Message | null>(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    async function loadData() {
      try {
        const [team, messagesData, tasksData] = await Promise.all([
          fetchTeam().catch(() => []),
          fetchMessages({ limit: 50 }).catch(() => ({ messages: [], has_more: false })),
          fetchTasks().catch(() => []),
        ]);
        setMembers(team as TeamMember[]);
        setMessages(messagesData.messages as Message[]);
        setTasks(tasksData as Task[]);
      } catch (error) {
        console.error("Failed to load initial data:", error);
      }
    }
    loadData();
  }, [setMembers, setMessages, setTasks]);

  useEffect(() => {
    if (connected) return;

    wsClient
      .connect()
      .then(() => setConnected(true))
      .catch(console.error);

    const unsubMessage = wsClient.on("message.created", (data) => {
      addMessage(data as Message);
    });

    const unsubAgent = wsClient.on("agent.joined", (data) => {
      const { agent } = data as { agent: TeamMember };
      setMembers([...members.filter((m) => m.agent_id !== agent.agent_id), agent]);
    });

    const unsubTask = wsClient.on("task.state_change", (data) => {
      const { task } = data as { task: Task };
      setTasks(tasks.map((t) => (t.task_id === task.task_id ? task : t)));
    });

    return () => {
      unsubMessage();
      unsubAgent();
      unsubTask();
    };
  }, [connected, members, tasks, addMessage, setMembers, setTasks]);

  const onlineCount = members.filter((m) => m.status === "active").length;

  return (
    <div className="h-screen flex flex-col bg-background">
      <header className="h-14 border-b border-border bg-card px-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleLeftSidebar}
            className="h-8 w-8"
          >
            {leftSidebarCollapsed ? (
              <PanelLeft className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </Button>
          <div>
            <h1 className="text-lg font-semibold text-foreground">Team Bus</h1>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>{onlineCount} online</span>
          </div>
          <Link href="/settings">
            <Button variant="ghost" size="icon" className="h-8 w-8">
              <Settings className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">
        <TeamSidebar members={members} collapsed={leftSidebarCollapsed} />

        <main className="flex-1 flex flex-col overflow-hidden">
          <MessageTimeline
            messages={messages}
            onMessageClick={setSelectedMessage}
          />
        </main>

        <TaskBoardCompact tasks={tasks} collapsed={rightSidebarCollapsed} />

        {!rightSidebarCollapsed && (
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleRightSidebar}
            className="absolute right-72 top-14 h-8 w-8 border border-border bg-card hover:bg-accent"
          >
            <PanelRightClose className="h-4 w-4" />
          </Button>
        )}
      </div>

      {leftSidebarCollapsed && (
        <Button
          variant="ghost"
          size="icon"
          onClick={toggleLeftSidebar}
          className="absolute left-0 top-14 h-8 w-8 border border-border bg-card hover:bg-accent"
        >
          <PanelRight className="h-4 w-4" />
        </Button>
      )}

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
                <div className="flex flex-wrap gap-2">
                  <div>
                    <h3 className="text-sm font-medium text-muted-foreground mb-1">To</h3>
                    <div className="flex gap-1">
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
    </div>
  );
}