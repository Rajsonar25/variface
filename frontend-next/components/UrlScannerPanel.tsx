"use client";

import { useState, useCallback } from "react";

/**
 * URL input panel for scanning social-media / direct video links.
 */

export default function UrlScannerPanel({
  onAnalyze,
  disabled,
}: {
  onAnalyze: (url: string) => void;
  disabled?: boolean;
}) {
  const [url, setUrl] = useState("");

  const handleSubmit = useCallback(() => {
    const trimmed = url.trim();
    if (!trimmed) return;
    onAnalyze(trimmed);
  }, [url, onAnalyze]);

  const handlePaste = useCallback(async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) setUrl(text.trim());
    } catch {
      /* clipboard unavailable */
    }
  }, []);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "Enter" && !disabled) handleSubmit();
    },
    [disabled, handleSubmit],
  );

  return (
    <div
      className="rounded-xl p-6"
      style={{
        backgroundColor: "var(--bg-elevated)",
        border: "1px solid var(--border-color)",
      }}
    >
      <p className="font-medium mb-1 text-sm" style={{ color: "var(--text-primary)" }}>
        Scan a Video URL
      </p>
      <p className="text-xs mb-4" style={{ color: "var(--text-muted)" }}>
        Paste a YouTube, TikTok, Instagram, Twitter/X, or direct video link
      </p>

      <div className="flex flex-col sm:flex-row gap-2">
        <div className="flex-1 relative">
          <input
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="https://www.youtube.com/watch?v=..."
            disabled={disabled}
            className="w-full px-4 py-2.5 rounded-lg text-sm outline-none transition-colors disabled:opacity-50"
            style={{
              backgroundColor: "var(--bg-tertiary)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-color)",
            }}
          />
          <button
            type="button"
            onClick={handlePaste}
            disabled={disabled}
            className="absolute right-2 top-1/2 -translate-y-1/2 px-2 py-1 rounded text-xs transition-colors hover:opacity-80 disabled:opacity-30"
            style={{ color: "var(--primary-color)" }}
            title="Paste from clipboard"
          >
            Paste
          </button>
        </div>

        <button
          onClick={handleSubmit}
          disabled={disabled || !url.trim()}
          className="px-5 py-2.5 rounded-lg text-white text-sm font-semibold transition-all disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90 sm:w-auto w-full"
          style={{ backgroundColor: "var(--primary-color)" }}
        >
          Scan URL
        </button>
      </div>
    </div>
  );
}
