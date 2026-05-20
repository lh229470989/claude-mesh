"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { Message } from "@/lib/api";
import { ChevronDown, ChevronUp } from "lucide-react";

interface MessageTimelineProps {
  messages: Message[];
  onMessageClick?: (message: Message) => void;
}

const typeColors: Record<string, string> = {
  task: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  result: "bg-emerald-500/20 text-emerald-400 border-emerald-500/30",
  question: "bg-amber-500/20 text-amber-400 border-amber-500/30",
  status: "bg-purple-500/20 text-purple-400 border-purple-500/30",
  reply: "bg-cyan-500/20 text-cyan-400 border-cyan-500/30",
  broadcast: "bg-pink-500/20 text-pink-400 border-pink-500/30",
};

function formatTime(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);

  if (diffMins < 1) return "just now";
  if (diffMins < 60) return `${diffMins}m ago`;

  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) return `${diffHours}h ago`;

  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function MessageCard({
  message,
  onClick,
  isHighlighted,
}: {
  message: Message;
  onClick?: () => void;
  isHighlighted?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const bodyLines = message.body?.split("\n").length || 0;
  const shouldTruncate = bodyLines > 3 && !expanded;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.3 }}
      className={cn(
        "p-4 rounded-lg border border-border bg-card transition-all cursor-pointer",
        isHighlighted && "ring-2 ring-primary ring-offset-2 ring-offset-background"
      )}
      onClick={onClick}
    >
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="text-sm font-medium text-foreground">
              {message.from_display_name || message.from_role}
            </span>
            <Badge
              variant="outline"
              className={cn("text-xs", typeColors[message.type] || typeColors.status)}
            >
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
            <h4 className="text-sm font-semibold text-foreground mb-1 truncate">
              {message.subject}
            </h4>
          )}

          {message.body && (
            <div className="relative">
              <p
                className={cn(
                  "text-sm text-muted-foreground whitespace-pre-wrap",
                  shouldTruncate && "line-clamp-3"
                )}
              >
                {message.body}
              </p>
              {shouldTruncate && (
                <button
                  className="flex items-center gap-1 text-xs text-primary hover:underline mt-1"
                  onClick={(e) => {
                    e.stopPropagation();
                    setExpanded(true);
                  }}
                >
                  <ChevronDown className="h-3 w-3" />
                  Show more
                </button>
              )}
              {expanded && bodyLines > 3 && (
                <button
                  className="flex items-center gap-1 text-xs text-primary hover:underline mt-1"
                  onClick={(e) => {
                    e.stopPropagation();
                    setExpanded(false);
                  }}
                >
                  <ChevronUp className="h-3 w-3" />
                  Show less
                </button>
              )}
            </div>
          )}

          {message.to_roles.length > 0 && (
            <div className="flex items-center gap-1 mt-2">
              <span className="text-xs text-muted-foreground">To:</span>
              {message.to_roles.map((role) => (
                <Badge key={role} variant="ghost" className="text-xs">
                  {role}
                </Badge>
              ))}
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}

export function MessageTimeline({ messages, onMessageClick }: MessageTimelineProps) {
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const prevMessagesRef = useRef<string[]>([]);

  useEffect(() => {
    const prevIds = prevMessagesRef.current;
    const newMessage = messages.find(
      (m) => !prevIds.includes(m.message_id) && prevIds.length > 0
    );

    if (newMessage) {
      setHighlightedId(newMessage.message_id);
      const timer = setTimeout(() => setHighlightedId(null), 2000);
      return () => clearTimeout(timer);
    }

    prevMessagesRef.current = messages.map((m) => m.message_id);
  }, [messages]);

  useEffect(() => {
    prevMessagesRef.current = messages.map((m) => m.message_id);
  }, [messages]);

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-3">
      <AnimatePresence mode="popLayout">
        {messages.map((message) => (
          <MessageCard
            key={message.message_id}
            message={message}
            onClick={() => onMessageClick?.(message)}
            isHighlighted={highlightedId === message.message_id}
          />
        ))}
      </AnimatePresence>

      {messages.length === 0 && (
        <div className="flex flex-col items-center justify-center h-64 text-center">
          <p className="text-muted-foreground">No messages yet</p>
          <p className="text-sm text-muted-foreground mt-1">
            Messages will appear here when agents start communicating
          </p>
        </div>
      )}
    </div>
  );
}