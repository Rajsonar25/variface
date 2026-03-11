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
import { fetchStats, fetchHistory, type StatsResponse } from "@/lib/api";

export default function DashboardPageWrapper() {
  return <ClientShell><DashboardPageInner /></ClientShell>;
}

function DashboardPageInner() {
  const { settings } = useSettings();
  const { user, session } = useAuth();
  const historyScope = user?.id || user?.email || "guest";
  const accessToken = session?.access_token;
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [loading, setLoading] = useState(true);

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
    fetchStats().then(setStats).catch(() => {});
  }, [accessToken, historyScope]);

  const handleRemove = useCallback((id: string) => {
    const updated = removeHistoryEntry(id, historyScope);
    setHistory(updated);
  }, [historyScope]);

  const handleClear = useCallback(() => {
    const updated = clearHistoryStore(historyScope);
    setHistory(updated);
  }, [historyScope]);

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
    const headers = [
      "id", "createdAt", "mediaType", "fileName", "label",
      "confidence", "processedTimeMs",
    ];
    const rows = history.map((e) => [
      e.id, e.createdAt, e.mediaType, e.fileName, e.label,
      (e.confidence ?? 0).toFixed(6), (e.processedTimeMs ?? 0).toFixed(2),
    ]);
    const csv = [headers, ...rows].map((r) => r.join(",")).join("\n");
    downloadBlob(csv, "variface-history.csv", "text/csv;charset=utf-8;");
  }, [history]);

  // Summary stats from local history
  const total = history.length;
  const realCount = history.filter((e) => e.label === "REAL").length;
  const fakeCount = history.filter(
    (e) => e.label === "DEEPFAKE" || e.label === "FAKE",
  ).length;
  const imageCount = history.filter((e) => e.mediaType === "image").length;
  const videoCount = history.filter((e) => e.mediaType === "video").length;
  const avgConf = total
    ? Math.round(
        (history.reduce((s, e) => s + e.confidence, 0) / total) * 100,
      )
    : 0;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <h1 className="text-2xl font-bold" style={{ color: "var(--text-primary)" }}>
        Dashboard
      </h1>

      {/* Summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4">
        <StatCard label="Total" value={total} />
        <StatCard label="Images" value={imageCount} />
        <StatCard label="Videos" value={videoCount} />
        <StatCard label="Real" value={realCount} color="var(--success-color)" />
        <StatCard label="Deepfake" value={fakeCount} color="var(--danger-color)" />
        <StatCard label="Avg Conf" value={`${avgConf}%`} />
      </div>

      {/* API Stats */}
      {stats && (
        <div
          className="rounded-xl p-5"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          <p className="text-sm font-medium mb-3" style={{ color: "var(--text-secondary)" }}>
            API Statistics
          </p>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4 text-sm">
            <div>
              <p style={{ color: "var(--text-muted)" }}>Server Predictions</p>
              <p className="font-semibold" style={{ color: "var(--text-primary)" }}>{stats.total_predictions}</p>
            </div>
            <div>
              <p style={{ color: "var(--text-muted)" }}>Avg Processing</p>
              <p className="font-semibold" style={{ color: "var(--text-primary)" }}>
                {(stats.average_processing_time_ms ?? 0).toFixed(1)} ms
              </p>
            </div>
            <div>
              <p style={{ color: "var(--text-muted)" }}>Video Predictions</p>
              <p className="font-semibold" style={{ color: "var(--text-primary)" }}>{stats.video_predictions}</p>
            </div>
            <div>
              <p style={{ color: "var(--text-muted)" }}>Uptime</p>
              <p className="font-semibold" style={{ color: "var(--text-primary)" }}>
                {Math.floor(stats.uptime_seconds / 60)} min
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-2 sm:gap-3 flex-wrap">
        <ActionButton onClick={handleExportJSON}>Export JSON</ActionButton>
        <ActionButton onClick={handleExportCSV}>Export CSV</ActionButton>
        <ActionButton onClick={handleClear} danger>
          Clear History
        </ActionButton>
      </div>

      {/* History list */}
      {loading ? (
        <HistorySkeleton />
      ) : history.length === 0 ? (
        <div
          className="rounded-xl p-10 text-center"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          <p className="text-lg mb-1" style={{ color: "var(--text-primary)" }}>
            No history yet
          </p>
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            Run an analysis to populate this dashboard.
          </p>
        </div>
      ) : (
        <div className={`${settings.viewMode === "grid" ? "grid grid-cols-1 md:grid-cols-2 gap-4" : "flex flex-col gap-3"}`}>
          {history.map((entry) => (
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

function StatCard({
  label,
  value,
  color,
}: {
  label: string;
  value: number | string;
  color?: string;
}) {
  return (
    <div
      className="rounded-xl p-4"
      style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
    >
      <p className="text-xs" style={{ color: "var(--text-muted)" }}>{label}</p>
      <p className="text-xl font-bold" style={{ color: color || "var(--text-primary)" }}>
        {value}
      </p>
    </div>
  );
}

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
  const displayName = hideFileName
    ? `${isVideo ? "Video" : "Image"} file`
    : entry.fileName;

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
            isReal ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300" : "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300"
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
