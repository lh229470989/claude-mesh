"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { fetchRoles, createRole, updateRole, deleteRole, type Role } from "@/lib/api";
import { useRolesStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import {
  Shield,
  Plus,
  Copy,
  Trash2,
  Download,
  Upload,
  Loader2,
  AlertCircle,
  Check,
  FileText,
} from "lucide-react";

const defaultYaml = `name: new_role
display_name: "New Role"
description: "Description of the role"
responsibilities: []
capabilities: []
icon: "👤"
color: "#6366f1"
`;

export default function RolesPage() {
  const { roles, setRoles, addRole, updateRole: updateRoleInStore, removeRole } = useRolesStore();
  const [selectedRole, setSelectedRole] = useState<Role | null>(null);
  const [yamlContent, setYamlContent] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [filter, setFilter] = useState<"all" | "preset" | "custom">("all");
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  useEffect(() => {
    async function loadRoles() {
      try {
        const data = await fetchRoles().catch(() => []);
        setRoles(data as Role[]);
      } catch (error) {
        console.error("Failed to load roles:", error);
      } finally {
        setLoading(false);
      }
    }
    loadRoles();
  }, [setRoles]);

  const filteredRoles = roles.filter((role) => {
    if (filter === "preset") return role.preset;
    if (filter === "custom") return !role.preset;
    return true;
  });

  const presetRoles = roles.filter((r) => r.preset);
  const customRoles = roles.filter((r) => !r.preset);

  function handleSelectRole(role: Role) {
    setSelectedRole(role);
    const yaml = roleToYaml(role);
    setYamlContent(yaml);
    setShowDeleteConfirm(false);
  }

  function handleNewRole() {
    const newRole: Role = {
      name: `custom_role_${Date.now()}`,
      display_name: "New Custom Role",
      description: "",
      responsibilities: [],
      capabilities: [],
      icon: "👤",
      color: "#6366f1",
      preset: false,
      version: 1,
    };
    setSelectedRole(newRole);
    setYamlContent(defaultYaml);
    setShowDeleteConfirm(false);
  }

  function roleToYaml(role: Role): string {
    return `name: ${role.name}
display_name: "${role.display_name}"
description: "${role.description || ""}"
${role.responsibilities?.length ? `responsibilities:\n${role.responsibilities.map((r) => `  - ${r}`).join("\n")}` : "responsibilities: []"}
${role.capabilities?.length ? `capabilities:\n${role.capabilities.map((c) => `  - ${c}`).join("\n")}` : "capabilities: []"}
${role.subscribes_to?.length ? `subscribes_to:\n${role.subscribes_to.map((s) => `  - type: ${s.type}`).join("\n")}` : ""}
default_reply_to: ${role.default_reply_to || ""}
system_prompt_hint: |
  ${(role.system_prompt_hint || "").split("\n").join("\n  ")}
icon: "${role.icon || "👤"}"
color: "${role.color || "#6366f1"}"
preset: ${role.preset}
version: ${role.version}
`;
  }

  function yamlToRole(yaml: string, original?: Role): Partial<Role> {
    const lines = yaml.split("\n");
    const result: Record<string, unknown> = {};

    for (const line of lines) {
      const colonIdx = line.indexOf(":");
      if (colonIdx === -1) continue;
      const key = line.slice(0, colonIdx).trim();
      let value = line.slice(colonIdx + 1).trim();

      if (value === "" || value === "[]") continue;

      if (key === "responsibilities" || key === "capabilities" || key === "subscribes_to") {
        continue;
      }

      if (value === "true") value = "true";
      else if (value === "false") value = "false";
      else if (!isNaN(Number(value))) value = String(Number(value));
      else value = value.replace(/^["']|["']$/g, "");

      if (key !== "preset" && key !== "version") {
        result[key] = value;
      } else if (key === "preset") {
        result[key] = value === "true";
      } else {
        result[key] = Number(value);
      }
    }

    return result as Partial<Role>;
  }

  async function handleSave() {
    if (!selectedRole) return;
    setSaving(true);
    try {
      const updates = yamlToRole(yamlContent, selectedRole);
      if (selectedRole.preset) {
        console.warn("Cannot edit preset roles");
        return;
      }
      const updated = await updateRole(selectedRole.name, { ...selectedRole, ...updates });
      updateRoleInStore(selectedRole.name, updated);
      setSelectedRole(updated);
    } catch (error) {
      console.error("Failed to save role:", error);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!selectedRole || selectedRole.preset) return;
    try {
      await deleteRole(selectedRole.name);
      removeRole(selectedRole.name);
      setSelectedRole(null);
      setYamlContent("");
      setShowDeleteConfirm(false);
    } catch (error) {
      console.error("Failed to delete role:", error);
    }
  }

  async function handleDuplicate() {
    if (!selectedRole) return;
    const newRole: Role = {
      ...selectedRole,
      name: `${selectedRole.name}_copy`,
      display_name: `${selectedRole.display_name} (Copy)`,
      preset: false,
    };
    try {
      const created = await createRole(newRole);
      addRole(created);
      setSelectedRole(created);
    } catch (error) {
      console.error("Failed to duplicate role:", error);
    }
  }

  function handleExport() {
    if (!selectedRole) return;
    const yaml = roleToYaml(selectedRole);
    const blob = new Blob([yaml], { type: "text/yaml" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${selectedRole.name}.yaml`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function handleCopyYaml() {
    navigator.clipboard.writeText(yamlContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  function handleImport() {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".yaml,.yml";
    input.onchange = async (e) => {
      const file = (e.target as HTMLInputElement).files?.[0];
      if (!file) return;
      const text = await file.text();
      setYamlContent(text);
    };
    input.click();
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="text-muted-foreground">Loading roles...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex bg-background">
      <aside className="w-72 border-r border-border flex flex-col bg-card">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <h2 className="font-semibold text-sm">Roles</h2>
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={handleNewRole}>
            <Plus className="h-4 w-4" />
          </Button>
        </div>

        <Tabs value={filter} onValueChange={(v) => setFilter(v as typeof filter)} className="px-2 pt-2">
          <TabsList className="w-full">
            <TabsTrigger value="all" className="flex-1 text-xs">All</TabsTrigger>
            <TabsTrigger value="preset" className="flex-1 text-xs">Preset</TabsTrigger>
            <TabsTrigger value="custom" className="flex-1 text-xs">Custom</TabsTrigger>
          </TabsList>
        </Tabs>

        <div className="flex-1 overflow-y-auto p-2">
          {presetRoles.length > 0 && (filter === "all" || filter === "preset") && (
            <div className="mb-4">
              <p className="text-xs text-muted-foreground px-2 py-1">Preset</p>
              {presetRoles.map((role) => (
                <button
                  key={role.name}
                  onClick={() => handleSelectRole(role)}
                  className={cn(
                    "w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-sm text-left hover:bg-accent transition-colors",
                    selectedRole?.name === role.name && "bg-accent"
                  )}
                >
                  <span className="text-base">{role.icon || "👤"}</span>
                  <span className="flex-1 truncate">{role.display_name || role.name}</span>
                </button>
              ))}
            </div>
          )}

          {customRoles.length > 0 && (filter === "all" || filter === "custom") && (
            <div>
              <p className="text-xs text-muted-foreground px-2 py-1">Custom</p>
              {customRoles.map((role) => (
                <button
                  key={role.name}
                  onClick={() => handleSelectRole(role)}
                  className={cn(
                    "w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-sm text-left hover:bg-accent transition-colors",
                    selectedRole?.name === role.name && "bg-accent"
                  )}
                >
                  <span className="text-base">{role.icon || "👤"}</span>
                  <span className="flex-1 truncate">{role.display_name || role.name}</span>
                </button>
              ))}
            </div>
          )}

          {filteredRoles.length === 0 && (
            <div className="text-center py-8">
              <p className="text-xs text-muted-foreground">No roles found</p>
            </div>
          )}
        </div>
      </aside>

      <main className="flex-1 flex flex-col overflow-hidden">
        {selectedRole ? (
          <>
            <header className="border-b border-border bg-card px-6 py-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className="text-2xl">{selectedRole.icon || "👤"}</span>
                  <div>
                    <h1 className="text-xl font-semibold text-foreground">
                      {selectedRole.display_name || selectedRole.name}
                    </h1>
                    <p className="text-sm text-muted-foreground">@{selectedRole.name}</p>
                  </div>
                  {selectedRole.preset && (
                    <Badge variant="secondary" className="ml-2">
                      <Shield className="h-3 w-3 mr-1" />
                      Preset
                    </Badge>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <Button variant="outline" size="sm" onClick={handleCopyYaml}>
                    {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                  </Button>
                  <Button variant="outline" size="sm" onClick={handleExport}>
                    <Download className="h-4 w-4" />
                  </Button>
                  <Button variant="outline" size="sm" onClick={handleDuplicate}>
                    <Copy className="h-4 w-4" />
                  </Button>
                  {!selectedRole.preset && (
                    <>
                      <Button variant="outline" size="sm" onClick={handleImport}>
                        <Upload className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        className="text-destructive border-destructive/50"
                        onClick={() => setShowDeleteConfirm(true)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </header>

            <div className="flex-1 overflow-auto p-6">
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <FileText className="h-4 w-4" />
                    YAML Configuration
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <textarea
                    className="w-full h-96 bg-muted rounded-lg p-4 text-sm font-mono resize-none focus:outline-none focus:ring-2 focus:ring-primary"
                    value={yamlContent}
                    onChange={(e) => setYamlContent(e.target.value)}
                    spellCheck={false}
                  />
                </CardContent>
              </Card>

              {showDeleteConfirm && (
                <Card className="mt-4 border-destructive/50">
                  <CardContent className="p-4">
                    <div className="flex items-center gap-3">
                      <AlertCircle className="h-5 w-5 text-destructive" />
                      <p className="flex-1 text-sm text-destructive">
                        Delete role &quot;{selectedRole.name}&quot;? This cannot be undone.
                      </p>
                      <Button variant="destructive" size="sm" onClick={handleDelete}>
                        Delete
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => setShowDeleteConfirm(false)}>
                        Cancel
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>

            {!selectedRole.preset && (
              <footer className="border-t border-border bg-card px-6 py-4">
                <div className="flex justify-end">
                  <Button onClick={handleSave} disabled={saving}>
                    {saving && <Loader2 className="h-4 w-4 animate-spin mr-2" />}
                    Save Changes
                  </Button>
                </div>
              </footer>
            )}
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <Shield className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
              <p className="text-muted-foreground">Select a role to view or edit</p>
              <Button variant="outline" className="mt-4" onClick={handleNewRole}>
                <Plus className="h-4 w-4 mr-2" />
                Create New Role
              </Button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
