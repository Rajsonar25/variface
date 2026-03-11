"use client";

import { useRef, useEffect, useCallback } from "react";
import type { FrameTimelineEntry } from "@/lib/api";

/**
 * Interactive frame-level timeline graph for video deepfake analysis.
 *
 * - X-axis: time in seconds
 * - Y-axis: deepfake probability (0-1)
 * - Color zones: green (0-0.4), yellow (0.4-0.7), red (0.7-1.0)
 * - Hover tooltip showing time + score
 * - Click callback with frame index
 */

const ZONE_COLORS = {
  safe: "rgba(16, 185, 129, 0.12)",      // green zone 0-0.4
  warning: "rgba(245, 158, 11, 0.12)",    // yellow zone 0.4-0.7
  danger: "rgba(239, 68, 68, 0.12)",      // red zone 0.7-1.0
};

const DOT_RADIUS = 4;
const HOVER_RADIUS = 6;
const PADDING = { top: 24, right: 20, bottom: 36, left: 44 };

export default function FrameTimeline({
  timeline,
  onFrameClick,
}: {
  timeline: FrameTimelineEntry[];
  onFrameClick?: (entry: FrameTimelineEntry) => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const hoveredRef = useRef<number | null>(null);
  const entriesRef = useRef(timeline);

  useEffect(() => {
    entriesRef.current = timeline;
  }, [timeline]);

  const getSize = useCallback(() => {
    if (!containerRef.current) return { w: 600, h: 220 };
    const rect = containerRef.current.getBoundingClientRect();
    return { w: rect.width, h: Math.max(180, Math.min(260, rect.width * 0.35)) };
  }, []);

  const toCanvas = useCallback(
    (entry: FrameTimelineEntry, w: number, h: number) => {
      const data = entriesRef.current;
      if (data.length < 2) return { x: PADDING.left, y: h - PADDING.bottom };
      const maxTime = data[data.length - 1].time_sec || 1;
      const plotW = w - PADDING.left - PADDING.right;
      const plotH = h - PADDING.top - PADDING.bottom;
      const x = PADDING.left + (entry.time_sec / maxTime) * plotW;
      const y = PADDING.top + (1 - entry.score) * plotH;
      return { x, y };
    },
    [],
  );

  const draw = useCallback(
    (hovered: number | null = null) => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const { w, h } = getSize();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.scale(dpr, dpr);

      const data = entriesRef.current;
      const plotW = w - PADDING.left - PADDING.right;
      const plotH = h - PADDING.top - PADDING.bottom;

      // Background
      ctx.clearRect(0, 0, w, h);

      // Zone bands
      const zones: [string, number, number][] = [
        [ZONE_COLORS.safe, 0.6, 1.0],     // score 0-0.4 → y is inverted
        [ZONE_COLORS.warning, 0.3, 0.6],   // score 0.4-0.7
        [ZONE_COLORS.danger, 0.0, 0.3],    // score 0.7-1.0
      ];
      for (const [color, top, bottom] of zones) {
        ctx.fillStyle = color;
        ctx.fillRect(
          PADDING.left,
          PADDING.top + top * plotH,
          plotW,
          (bottom - top) * plotH,
        );
      }

      // Threshold line at 0.5
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = "rgba(239, 68, 68, 0.4)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      const y50 = PADDING.top + 0.5 * plotH;
      ctx.moveTo(PADDING.left, y50);
      ctx.lineTo(PADDING.left + plotW, y50);
      ctx.stroke();
      ctx.setLineDash([]);

      // Axes
      ctx.strokeStyle = "rgba(150,150,150,0.3)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(PADDING.left, PADDING.top);
      ctx.lineTo(PADDING.left, h - PADDING.bottom);
      ctx.lineTo(w - PADDING.right, h - PADDING.bottom);
      ctx.stroke();

      // Y-axis labels
      ctx.fillStyle = "rgba(160,160,160,0.9)";
      ctx.font = "11px system-ui, sans-serif";
      ctx.textAlign = "right";
      for (let v = 0; v <= 1; v += 0.25) {
        const y = PADDING.top + (1 - v) * plotH;
        ctx.fillText(`${(v * 100).toFixed(0)}%`, PADDING.left - 6, y + 4);
        // Grid line
        if (v > 0 && v < 1) {
          ctx.strokeStyle = "rgba(150,150,150,0.1)";
          ctx.beginPath();
          ctx.moveTo(PADDING.left, y);
          ctx.lineTo(w - PADDING.right, y);
          ctx.stroke();
        }
      }

      if (data.length === 0) {
        ctx.fillStyle = "rgba(160,160,160,0.6)";
        ctx.textAlign = "center";
        ctx.font = "13px system-ui, sans-serif";
        ctx.fillText("No frame data", w / 2, h / 2);
        return;
      }

      // X-axis labels
      const maxTime = data[data.length - 1].time_sec || 1;
      ctx.textAlign = "center";
      ctx.fillStyle = "rgba(160,160,160,0.9)";
      const tickCount = Math.min(6, data.length);
      for (let i = 0; i <= tickCount; i++) {
        const t = (i / tickCount) * maxTime;
        const x = PADDING.left + (t / maxTime) * plotW;
        ctx.fillText(`${t.toFixed(1)}s`, x, h - PADDING.bottom + 16);
      }

      // Line
      ctx.strokeStyle = "#00ADB5";
      ctx.lineWidth = 2;
      ctx.lineJoin = "round";
      ctx.beginPath();
      data.forEach((entry, i) => {
        const { x, y } = toCanvas(entry, w, h);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();

      // Area fill
      ctx.beginPath();
      data.forEach((entry, i) => {
        const { x, y } = toCanvas(entry, w, h);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      const lastPt = toCanvas(data[data.length - 1], w, h);
      const firstPt = toCanvas(data[0], w, h);
      ctx.lineTo(lastPt.x, h - PADDING.bottom);
      ctx.lineTo(firstPt.x, h - PADDING.bottom);
      ctx.closePath();
      ctx.fillStyle = "rgba(0, 173, 181, 0.08)";
      ctx.fill();

      // Dots
      data.forEach((entry, i) => {
        const { x, y } = toCanvas(entry, w, h);
        const isHovered = hovered === i;
        const r = isHovered ? HOVER_RADIUS : DOT_RADIUS;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fillStyle =
          entry.score >= 0.7
            ? "#ef4444"
            : entry.score >= 0.4
              ? "#f59e0b"
              : "#10b981";
        ctx.fill();
        if (isHovered) {
          ctx.strokeStyle = "#fff";
          ctx.lineWidth = 2;
          ctx.stroke();
        }
      });

      // Tooltip
      if (hovered !== null && hovered >= 0 && hovered < data.length) {
        const entry = data[hovered];
        const { x, y } = toCanvas(entry, w, h);
        const text = `${entry.time_sec.toFixed(1)}s — ${(entry.score * 100).toFixed(1)}%`;
        ctx.font = "12px system-ui, sans-serif";
        const tw = ctx.measureText(text).width + 12;
        const tx = Math.min(Math.max(x - tw / 2, 4), w - tw - 4);
        const ty = y - 28;
        ctx.fillStyle = "rgba(34,40,49,0.92)";
        ctx.beginPath();
        ctx.roundRect(tx, ty, tw, 22, 6);
        ctx.fill();
        ctx.fillStyle = "#eee";
        ctx.textAlign = "center";
        ctx.fillText(text, tx + tw / 2, ty + 15);
      }
    },
    [getSize, toCanvas],
  );

  // Resize + initial draw
  useEffect(() => {
    draw(hoveredRef.current);
    const onResize = () => draw(hoveredRef.current);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [draw, timeline]);

  // Mouse interactions
  const handleMouse = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const { w, h } = getSize();

      let closest = -1;
      let closestDist = Infinity;
      entriesRef.current.forEach((entry, i) => {
        const { x, y } = toCanvas(entry, w, h);
        const dist = Math.hypot(mx - x, my - y);
        if (dist < closestDist && dist < 20) {
          closestDist = dist;
          closest = i;
        }
      });

      if (closest !== hoveredRef.current) {
        hoveredRef.current = closest === -1 ? null : closest;
        draw(hoveredRef.current);
      }

      canvas.style.cursor = closest >= 0 ? "pointer" : "default";
    },
    [draw, getSize, toCanvas],
  );

  const handleClick = useCallback(
    () => {
      if (hoveredRef.current !== null && onFrameClick) {
        onFrameClick(entriesRef.current[hoveredRef.current]);
      }
    },
    [onFrameClick],
  );

  const handleLeave = useCallback(() => {
    hoveredRef.current = null;
    draw(null);
  }, [draw]);

  if (!timeline || timeline.length === 0) return null;

  return (
    <div ref={containerRef} className="w-full">
      <div className="flex items-center justify-between mb-2">
        <p className="font-medium text-sm" style={{ color: "var(--text-primary)" }}>
          Frame-Level Timeline
        </p>
        <div className="flex gap-3 text-xs" style={{ color: "var(--text-muted)" }}>
          <span className="flex items-center gap-1">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-emerald-500" /> Safe
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-amber-500" /> Suspicious
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-red-500" /> Deepfake
          </span>
        </div>
      </div>
      <canvas
        ref={canvasRef}
        className="w-full rounded-lg"
        style={{ backgroundColor: "var(--bg-tertiary)" }}
        onMouseMove={handleMouse}
        onMouseLeave={handleLeave}
        onClick={handleClick}
      />
      <div className="flex justify-between text-xs mt-1" style={{ color: "var(--text-muted)" }}>
        <span>0s</span>
        <span>Deepfake probability over time</span>
        <span>{timeline[timeline.length - 1]?.time_sec.toFixed(1)}s</span>
      </div>
    </div>
  );
}
