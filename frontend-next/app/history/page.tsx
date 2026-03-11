"use client";

import { useState, useEffect, useCallback } from "react";
import ClientShell from "../ClientShell";
import { useSettings } from "@/contexts/SettingsContext";
import { useAuth } from "@/contexts/AuthContext";
import { HistorySkeleton } from "@/components/SkeletonLoader";
import {
  loadHistory,
  removeHistoryEntry,
  clearHistory as clearHistoryStore,
  saveHistory,
  type HistoryEntry,
} from "@/lib/history";
import { fetchHistory, clearHistoryApi, deleteHistoryItemApi } from "@/lib/api";

export default function HistoryPageWrapper() {
  return (
    <ClientShell>
      <HistoryPageInner />
    </ClientShell>
  );
}

function HistoryPageInner() {
  const { settings } = useSettings();
  const { user, session } = useAuth();
  const historyScope = user?.id || user?.email || "guest";
  const accessToken = session?.access_token;
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"all" | "image" | "video">("all");
  const [labelFilter, setLabelFilter] = useState<"all" | "REAL" | "DEEPFAKE">("all");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        if (accessToken) {
          const serverEntries = await fetchHistory(accessToken, 100);
          setHistory(serverEntries as HistoryEntry[]);
          saveHistory(serverEntries as HistoryEntry[], historyScope);
        } else {
          setHistory(loadHistory(historyScope));
        }
      } catch {
        setHistory(loadHistory(historyScope));
      } finally {
        setLoading(false);
      }
    };

    load();
  }, [accessToken, historyScope]);

  const handleRemove = useCallback(async (id: string) => {
    if (accessToken) {
      try {
        await deleteHistoryItemApi(id, accessToken);
      } catch {
        // still remove locally even if server fails
      }
    }
    setHistory(removeHistoryEntry(id, historyScope));
  }, [historyScope, accessToken]);

  const handleClear = useCallback(async () => {
    if (!confirm("Clear all history? This cannot be undone.")) return;
    // Clear from database if authenticated
    if (accessToken) {
      try {
        await clearHistoryApi(accessToken);
      } catch {
        // still clear locally even if server fails
      }
    }
    setHistory(clearHistoryStore(historyScope));
  }, [historyScope, accessToken]);

  const handleExportJSON = useCallback(() => {
    const payload = {
      reportType: "history",
      generatedAt: new Date().toISOString(),
      totalRecords: history.length,
      records: history,
    };
    downloadBlob(
      JSON.stringify(payload, null, 2),
      "variface-history.json",
      "application/json",
    );
  }, [history]);

  const handleExportCSV = useCallback(() => {
    const headers = ["id", "createdAt", "mediaType", "fileName", "label", "confidence", "processedTimeMs"];
    const rows = history.map((e) => [
      e.id, e.createdAt, e.mediaType, e.fileName, e.label,
      (e.confidence ?? 0).toFixed(6), (e.processedTimeMs ?? 0).toFixed(2),
    ]);
    const csv = [headers, ...rows].map((r) => r.join(",")).join("\n");
    downloadBlob(csv, "variface-history.csv", "text/csv;charset=utf-8;");
  }, [history]);

  const filtered = history.filter((e) => {
    if (filter !== "all" && e.mediaType !== filter) return false;
    if (labelFilter === "REAL" && e.label !== "REAL") return false;
    if (labelFilter === "DEEPFAKE" && e.label !== "DEEPFAKE" && e.label !== "FAKE") return false;
    return true;
  });

  const total = history.length;
  const realCount = history.filter((e) => e.label === "REAL").length;
  const fakeCount = history.filter((e) => e.label === "DEEPFAKE" || e.label === "FAKE").length;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: "var(--text-primary)" }}>History</h1>
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            {total} total analyses &middot; {realCount} real &middot; {fakeCount} deepfake
          </p>
        </div>
        <div className="flex gap-2 flex-wrap">
          <ActionButton onClick={handleExportJSON}>Export JSON</ActionButton>
          <ActionButton onClick={handleExportCSV}>Export CSV</ActionButton>
          <ActionButton onClick={handleClear} danger>Clear All</ActionButton>
        </div>
      </div>

      {/* Filters */}
      <div className="flex gap-2 flex-wrap">
        {(["all", "image", "video"] as const).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className="px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors capitalize"
            style={{
              backgroundColor: filter === f ? "var(--primary-light)" : "var(--bg-elevated)",
              borderColor: filter === f ? "var(--primary-color)" : "var(--border-color)",
              color: filter === f ? "var(--primary-color)" : "var(--text-secondary)",
            }}
          >
            {f === "all" ? "All Types" : f + "s"}
          </button>
        ))}
        <div className="w-px h-6 self-center" style={{ backgroundColor: "var(--border-color)" }} />
        {(["all", "REAL", "DEEPFAKE"] as const).map((f) => (
          <button
            key={f}
            onClick={() => setLabelFilter(f)}
            className="px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors"
            style={{
              backgroundColor: labelFilter === f ? "var(--primary-light)" : "var(--bg-elevated)",
              borderColor: labelFilter === f ? "var(--primary-color)" : "var(--border-color)",
              color: labelFilter === f ? "var(--primary-color)" : "var(--text-secondary)",
            }}
          >
            {f === "all" ? "All Labels" : f}
          </button>
        ))}
      </div>

      {/* List */}
      {loading ? (
        <HistorySkeleton />
      ) : filtered.length === 0 ? (
        <div
          className="rounded-xl p-10 text-center"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          <p className="text-lg mb-1" style={{ color: "var(--text-primary)" }}>
            {total === 0 ? "No history yet" : "No matching results"}
          </p>
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            {total === 0 ? "Run an analysis to populate history." : "Try changing the filters above."}
          </p>
        </div>
      ) : (
        <div className={settings.viewMode === "grid" ? "grid grid-cols-1 md:grid-cols-2 gap-4" : "flex flex-col gap-3"}>
          {filtered.map((entry) => (
            <HistoryCard
              key={entry.id}
              entry={entry}
              onRemove={handleRemove}
              hideFileName={settings.hideFileNames}
              viewMode={settings.viewMode}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/* ============ Sub-components ============ */

function ActionButton({
  onClick,
  children,
  danger,
}: {
  onClick: () => void;
  children: React.ReactNode;
  danger?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      className="px-4 py-2 text-sm font-medium rounded-lg border transition-colors"
      style={{
        borderColor: danger ? "var(--danger-color)" : "var(--border-color)",
        color: danger ? "var(--danger-color)" : "var(--text-secondary)",
        backgroundColor: danger ? "var(--danger-bg, #fef2f2)" : "var(--bg-elevated)",
      }}
    >
      {children}
    </button>
  );
}

function HistoryCard({
  entry,
  onRemove,
  hideFileName,
  viewMode,
}: {
  entry: HistoryEntry;
  onRemove: (id: string) => void;
  hideFileName?: boolean;
  viewMode?: string;
}) {
  const isVideo = entry.mediaType === "video";
  const confidence = Math.max(0, Math.min(100, Math.round((entry.confidence ?? 0) * 100)));
  const isReal = entry.label === "REAL";
  const displayName = hideFileName ? `${isVideo ? "Video" : "Image"} file` : entry.fileName;

  return (
    <div
      className={`rounded-xl p-3 sm:p-4 flex ${viewMode === "list" ? "items-center flex-wrap" : "flex-col"} gap-3 sm:gap-4`}
      style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
    >
      <div className={`flex items-center gap-3 ${viewMode === "list" ? "flex-1 min-w-0" : ""}`}>
        <div
          className="w-10 h-10 rounded-lg flex items-center justify-center text-lg flex-shrink-0"
          style={{ backgroundColor: "var(--bg-tertiary)" }}
        >
          {isVideo ? "🎬" : "🖼"}
        </div>
        <div className="min-w-0">
          <p className="text-sm font-medium truncate" style={{ color: "var(--text-primary)" }}>
            {displayName}
          </p>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            {new Date(entry.createdAt).toLocaleString()}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3 flex-wrap">
        <span
          className={`px-2 py-0.5 text-xs font-bold rounded ${
            isReal
              ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300"
              : "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300"
          }`}
        >
          {entry.label}
        </span>
        <span className="text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
          {confidence}%
        </span>
        <span className="text-xs" style={{ color: "var(--text-muted)" }}>
          {(entry.processedTimeMs ?? 0).toFixed(0)} ms
        </span>
        <button
          onClick={() => onRemove(entry.id)}
          className="ml-auto text-xs px-2 py-1 rounded"
          style={{ color: "var(--danger-color)" }}
        >
          Delete
        </button>
      </div>
    </div>
  );
}

function downloadBlob(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
