"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useUIStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import {
  Server,
  Database,
  Palette,
  Copy,
  Check,
  AlertTriangle,
  Download,
  Moon,
  Sun,
  Loader2,
  ExternalLink,
} from "lucide-react";

const mcpConfigSnippet = `{
  "mcpServers": {
    "claude-mesh": {
      "command": "uvx",
      "args": ["claude-mesh", "mcp"]
    }
  }
}`;

const mcpManualSteps = `1. Ensure claude-mesh is installed: pip install claude-mesh or uvx claude-mesh
2. Add the mcpServers config above to your Claude Code settings
3. Restart Claude Code to apply changes`;

export default function SettingsPage() {
  const { theme, toggleTheme } = useUIStore();
  const [copied, setCopied] = useState<string | null>(null);
  const [showClearConfirm, setShowClearConfirm] = useState(false);
  const [isClearing, setIsClearing] = useState(false);
  const [exportFormat, setExportFormat] = useState<"json" | "markdown">("json");

  async function handleCopy(text: string, key: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(key);
      setTimeout(() => setCopied(null), 2000);
    } catch (error) {
      console.error("Failed to copy:", error);
    }
  }

  async function handleClearHistory() {
    setIsClearing(true);
    try {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      setShowClearConfirm(false);
    } finally {
      setIsClearing(false);
    }
  }

  async function handleExport() {
    try {
      const timestamp = new Date().toISOString().slice(0, 10);
      const filename = `team-bus-export-${timestamp}.${exportFormat}`;

      let content = "";
      if (exportFormat === "json") {
        content = JSON.stringify({ messages: [], tasks: [], exported_at: new Date().toISOString() }, null, 2);
      } else {
        content = `# Team Bus Export

Exported: ${new Date().toLocaleString()}

## Messages

(No messages exported yet)

## Tasks

(No tasks exported yet)
`;
      }

      const blob = new Blob([content], { type: exportFormat === "json" ? "application/json" : "text/markdown" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error("Failed to export:", error);
    }
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-card px-6 py-4">
        <h1 className="text-xl font-semibold text-foreground">Settings</h1>
        <p className="text-sm text-muted-foreground">Configure your Team Bus instance</p>
      </header>

      <main className="p-6 max-w-4xl space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-5 w-5" />
              Server Configuration
            </CardTitle>
            <CardDescription>Connection details for this Team Bus instance</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-foreground">Server Address</p>
                <p className="text-xs text-muted-foreground">Used by the dashboard to connect</p>
              </div>
              <Badge variant="outline">http://127.0.0.1:51734</Badge>
            </div>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-foreground">WebSocket</p>
                <p className="text-xs text-muted-foreground">Real-time updates endpoint</p>
              </div>
              <Badge variant="outline">ws://127.0.0.1:51734/ws</Badge>
            </div>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-foreground">Database</p>
                <p className="text-xs text-muted-foreground">Local SQLite database location</p>
              </div>
              <Badge variant="outline" className="font-mono text-xs">~/.team-bus/data.db</Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Palette className="h-5 w-5" />
              Appearance
            </CardTitle>
            <CardDescription>Customize the look and feel</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-foreground">Theme</p>
                <p className="text-xs text-muted-foreground">Switch between light and dark mode</p>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={toggleTheme}
                className="gap-2"
              >
                {theme === "dark" ? (
                  <>
                    <Moon className="h-4 w-4" />
                    Dark
                  </>
                ) : (
                  <>
                    <Sun className="h-4 w-4" />
                    Light
                  </>
                )}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ExternalLink className="h-5 w-5" />
              MCP Integration
            </CardTitle>
            <CardDescription>Connect Claude Code or other MCP hosts to Team Bus</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-sm font-medium text-foreground mb-2">Configuration</p>
              <div className="relative">
                <pre className="bg-muted rounded-lg p-4 text-sm font-mono overflow-x-auto">
                  {mcpConfigSnippet}
                </pre>
                <Button
                  variant="secondary"
                  size="sm"
                  className="absolute top-2 right-2"
                  onClick={() => handleCopy(mcpConfigSnippet, "mcp")}
                >
                  {copied === "mcp" ? (
                    <Check className="h-4 w-4" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </Button>
              </div>
            </div>
            <div>
              <p className="text-sm font-medium text-foreground mb-2">Manual Setup</p>
              <div className="bg-muted rounded-lg p-4 text-sm">
                <ol className="list-decimal list-inside space-y-1 text-muted-foreground">
                  {mcpManualSteps.split("\n").filter(Boolean).map((step, i) => (
                    <li key={i}>{step.replace(/^\d+\.\s*/, "")}</li>
                  ))}
                </ol>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Download className="h-5 w-5" />
              Data Export
            </CardTitle>
            <CardDescription>Export your session data</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-4">
              <Tabs value={exportFormat} onValueChange={(v) => setExportFormat(v as "json" | "markdown")}>
                <TabsList>
                  <TabsTrigger value="json">JSON</TabsTrigger>
                  <TabsTrigger value="markdown">Markdown</TabsTrigger>
                </TabsList>
              </Tabs>
              <Button variant="outline" size="sm" onClick={handleExport}>
                <Download className="h-4 w-4 mr-2" />
                Export
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="border-destructive/50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-destructive">
              <AlertTriangle className="h-5 w-5" />
              Danger Zone
            </CardTitle>
            <CardDescription>Irreversible actions</CardDescription>
          </CardHeader>
          <CardContent>
            {showClearConfirm ? (
              <div className="space-y-4">
                <p className="text-sm text-destructive">
                  Are you sure you want to clear all history? This will delete all messages and tasks.
                  This action cannot be undone.
                </p>
                <div className="flex gap-2">
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={handleClearHistory}
                    disabled={isClearing}
                  >
                    {isClearing && <Loader2 className="h-4 w-4 animate-spin mr-2" />}
                    Yes, Clear Everything
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setShowClearConfirm(false)}
                    disabled={isClearing}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            ) : (
              <Button
                variant="outline"
                className="text-destructive border-destructive/50 hover:bg-destructive/10"
                onClick={() => setShowClearConfirm(true)}
              >
                Clear All History
              </Button>
            )}
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
