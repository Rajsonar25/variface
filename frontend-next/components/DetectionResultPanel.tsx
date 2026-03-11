"use client";

import type { ImagePredictionResult, VideoPredictionResult } from "@/lib/api";
import FrameTimeline from "@/components/FrameTimeline";

function toPercent(v: number): number {
  const n = Number(v);
  if (!Number.isFinite(n)) return 0;
  return Math.max(0, Math.min(100, Math.round(n * 100)));
}

/* ============ IMAGE RESULT ============ */

export function ImageResultPanel({
  result,
  imageUrl,
  blurMedia,
}: {
  result: ImagePredictionResult;
  imageUrl: string | null;
  blurMedia?: boolean;
}) {
  const isReal = result.label === "REAL";
  const confidence = toPercent(result.confidence);
  const realProb = toPercent(
    result.probabilities?.REAL ?? result.probabilities?.real ?? 0,
  );
  const fakeProb = toPercent(
    result.probabilities?.DEEPFAKE ??
    result.probabilities?.deepfake ??
    result.probabilities?.FAKE ??
    result.probabilities?.fake ??
    0,
  );

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-semibold" style={{ color: "var(--text-primary)" }}>
        Image Analysis Results
      </h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 sm:gap-4">
        {/* Prediction Card */}
        <div className="rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
          <div
            className={`inline-block px-4 py-2 rounded-lg text-sm font-bold text-white mb-4 ${
              isReal ? "bg-emerald-500" : "bg-red-500"
            }`}
          >
            {result.label}
          </div>
          <div>
            <p className="text-sm mb-2" style={{ color: "var(--text-secondary)" }}>Confidence</p>
            <div className="h-3 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: `${confidence}%`,
                  backgroundColor: isReal ? "var(--success-color)" : "var(--danger-color)",
                }}
              />
            </div>
            <p className="text-right text-sm font-semibold mt-1" style={{ color: "var(--text-primary)" }}>
              {confidence}%
            </p>
          </div>
          <p className="text-xs mt-2" style={{ color: "var(--text-muted)" }}>
            Processing: {Number(result.processed_time_ms || 0).toFixed(1)} ms
          </p>
        </div>

        {/* Probabilities */}
        <div className="rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
          <p className="font-medium mb-4" style={{ color: "var(--text-primary)" }}>
            Probability Distribution
          </p>
          <div className="space-y-3">
            <ProbBar label="Real" value={realProb} color="var(--success-color)" />
            <ProbBar label="Deepfake" value={fakeProb} color="var(--danger-color)" />
          </div>
        </div>

        {/* Image preview */}
        {imageUrl && (
          <div className="rounded-xl p-4" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <p className="font-medium mb-2" style={{ color: "var(--text-primary)" }}>Uploaded Image</p>
            <img
              src={imageUrl}
              alt="Uploaded"
              className={`w-full rounded-lg object-contain max-h-64 ${blurMedia ? "blur-lg" : ""}`}
            />
          </div>
        )}

        {/* Heatmap */}
        {result.heatmap_base64 && (
          <div className="rounded-xl p-4" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <p className="font-medium mb-2" style={{ color: "var(--text-primary)" }}>Attention Heatmap</p>
            <img
              src={`data:image/jpeg;base64,${result.heatmap_base64}`}
              alt="Heatmap"
              className="w-full rounded-lg object-contain max-h-64"
            />
          </div>
        )}

        {/* Blended overlay */}
        {result.blended_base64 && (
          <div className="rounded-xl p-4 md:col-span-2" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <p className="font-medium mb-2" style={{ color: "var(--text-primary)" }}>Heatmap Overlay</p>
            <img
              src={`data:image/jpeg;base64,${result.blended_base64}`}
              alt="Blended"
              className="w-full rounded-lg object-contain max-h-64"
            />
          </div>
        )}
      </div>
    </div>
  );
}

/* ============ VIDEO RESULT ============ */

export function VideoResultPanel({
  result,
}: {
  result: VideoPredictionResult;
}) {
  const isReal = result.prediction === "REAL";
  const confidence = toPercent(result.confidence);

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-semibold" style={{ color: "var(--text-primary)" }}>
        Video Analysis Results
      </h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 sm:gap-4">
        {/* Verdict */}
        <div className="rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
          <div
            className={`inline-block px-4 py-2 rounded-lg text-sm font-bold text-white mb-4 ${
              isReal ? "bg-emerald-500" : "bg-red-500"
            }`}
          >
            {result.prediction}
          </div>
          <div>
            <p className="text-sm mb-2" style={{ color: "var(--text-secondary)" }}>Confidence</p>
            <div className="h-3 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: `${confidence}%`,
                  backgroundColor: isReal ? "var(--success-color)" : "var(--danger-color)",
                }}
              />
            </div>
            <p className="text-right text-sm font-semibold mt-1" style={{ color: "var(--text-primary)" }}>
              {confidence}%
            </p>
          </div>
          <p className="text-xs mt-2" style={{ color: "var(--text-muted)" }}>
            Processing: {Number(result.processed_time_ms || 0).toFixed(0)} ms
          </p>
        </div>

        {/* Stats */}
        <div className="rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
          <p className="font-medium mb-3" style={{ color: "var(--text-primary)" }}>Video Details</p>
          <div className="space-y-2 text-sm">
            <StatRow label="Frames Analyzed" value={result.frames_analyzed} />
            <StatRow label="Frames Skipped" value={result.frames_without_face} />
            <StatRow label="Faces Detected" value={result.faces_detected} />
            <StatRow label="Deepfake Ratio" value={`${toPercent(result.deepfake_ratio)}%`} />
            <StatRow label="Duration" value={`${Number(result.duration_sec).toFixed(1)}s`} />
            <StatRow label="Avg Score" value={Number(result.confidence).toFixed(4)} />
          </div>
          {result.aggregation_detail && (
            <p className="text-xs mt-3 pt-2 border-t" style={{ color: "var(--text-muted)", borderColor: "var(--border-color)" }}>
              Trimmed Mean: {Number(result.aggregation_detail.trimmed_mean).toFixed(4)} ·
              Median: {Number(result.aggregation_detail.median).toFixed(4)} ·
              Majority: {result.aggregation_detail.majority_vote}
            </p>
          )}
        </div>

        {/* Audio Analysis */}
        {result.audio && result.audio.audio_available && (
          <div className="rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <p className="font-medium mb-3" style={{ color: "var(--text-primary)" }}>Audio Analysis</p>
            <div
              className={`inline-block px-3 py-1.5 rounded-lg text-xs font-bold text-white mb-3 ${
                result.audio.audio_label === "REAL" ? "bg-emerald-500" : "bg-red-500"
              }`}
            >
              Audio: {result.audio.audio_label}
            </div>
            <div>
              <p className="text-sm mb-2" style={{ color: "var(--text-secondary)" }}>Audio Deepfake Score</p>
              <div className="h-3 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${toPercent(result.audio.audio_score)}%`,
                    backgroundColor: result.audio.audio_label === "REAL" ? "var(--success-color)" : "var(--danger-color)",
                  }}
                />
              </div>
              <p className="text-right text-sm font-semibold mt-1" style={{ color: "var(--text-primary)" }}>
                {toPercent(result.audio.audio_score)}%
              </p>
            </div>
          </div>
        )}

        {/* Combined Score */}
        {result.combined && result.combined.audio_available && (
          <div className="rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <p className="font-medium mb-3" style={{ color: "var(--text-primary)" }}>Combined Score</p>
            <div
              className={`inline-block px-3 py-1.5 rounded-lg text-xs font-bold text-white mb-3 ${
                result.combined.combined_label === "REAL" ? "bg-emerald-500" : "bg-red-500"
              }`}
            >
              {result.combined.combined_label}
            </div>
            <div className="space-y-3">
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span style={{ color: "var(--text-secondary)" }}>Visual</span>
                  <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{toPercent(result.combined.visual_score)}%</span>
                </div>
                <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
                  <div className="h-full rounded-full" style={{ width: `${toPercent(result.combined.visual_score)}%`, backgroundColor: "#00ADB5" }} />
                </div>
              </div>
              {result.combined.audio_score != null && (
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span style={{ color: "var(--text-secondary)" }}>Audio</span>
                    <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{toPercent(result.combined.audio_score)}%</span>
                  </div>
                  <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
                    <div className="h-full rounded-full" style={{ width: `${toPercent(result.combined.audio_score)}%`, backgroundColor: "#f59e0b" }} />
                  </div>
                </div>
              )}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span style={{ color: "var(--text-secondary)" }}>Fused (70/30)</span>
                  <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{toPercent(result.combined.combined_score)}%</span>
                </div>
                <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${toPercent(result.combined.combined_score)}%`,
                      backgroundColor: result.combined.combined_label === "REAL" ? "var(--success-color)" : "var(--danger-color)",
                    }}
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Frame-level Timeline Graph */}
        {result.frame_timeline && result.frame_timeline.length > 0 && (
          <div className="md:col-span-2 rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <FrameTimeline timeline={result.frame_timeline} />
          </div>
        )}

        {/* Legacy bar chart fallback (when no timeline data) */}
        {(!result.frame_timeline || result.frame_timeline.length === 0) && result.frame_scores.length > 0 && (
          <div className="md:col-span-2 rounded-xl p-4 sm:p-6" style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}>
            <p className="font-medium mb-3" style={{ color: "var(--text-primary)" }}>Per-Frame Scores</p>
            <div className="flex items-end gap-px h-32">
              {result.frame_scores.map((score, i) => {
                const pct = Math.max(Math.round(score * 100), 2);
                return (
                  <div
                    key={i}
                    title={`Frame ${i + 1}: ${Math.round(score * 100)}%`}
                    className="flex-1 rounded-t-sm transition-all min-w-[2px]"
                    style={{
                      height: `${pct}%`,
                      backgroundColor: score > 0.5 ? "var(--danger-color)" : "var(--success-color)",
                    }}
                  />
                );
              })}
            </div>
            <div className="flex justify-between text-xs mt-1" style={{ color: "var(--text-muted)" }}>
              <span>Frame 1</span>
              <span>Frame {result.frame_scores.length}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* ============ Helpers ============ */

function ProbBar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div>
      <div className="flex justify-between text-sm mb-1">
        <span style={{ color: "var(--text-secondary)" }}>{label}</span>
        <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{value}%</span>
      </div>
      <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bg-tertiary)" }}>
        <div
          className="h-full rounded-full transition-all duration-500"
          style={{ width: `${value}%`, backgroundColor: color }}
        />
      </div>
    </div>
  );
}

function StatRow({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex justify-between">
      <span style={{ color: "var(--text-secondary)" }}>{label}</span>
      <span className="font-medium" style={{ color: "var(--text-primary)" }}>{value}</span>
    </div>
  );
}
