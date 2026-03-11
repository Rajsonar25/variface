"use client";

import { useState, useCallback } from "react";
import ClientShell from "../ClientShell";
import UploadPanel from "@/components/UploadPanel";
import UrlScannerPanel from "@/components/UrlScannerPanel";
import { ImageResultPanel, VideoResultPanel } from "@/components/DetectionResultPanel";
import ProgressBar from "@/components/ProgressBar";
import { ResultsSkeleton } from "@/components/SkeletonLoader";
import { useToast } from "@/contexts/ToastContext";
import { useSettings } from "@/contexts/SettingsContext";
import { useAuth } from "@/contexts/AuthContext";
import {
  predictImage,
  predictVideo,
  analyzeUrl,
  type ImagePredictionResult,
  type VideoPredictionResult,
  type UrlAnalyzeResponse,
} from "@/lib/api";
import {
  addHistoryEntry,
  generateEntryId,
} from "@/lib/history";

type Phase = "idle" | "uploading" | "processing" | "done" | "error";

export default function AnalyzePageWrapper() {
  return <ClientShell><AnalyzePageInner /></ClientShell>;
}

function AnalyzePageInner() {
  const { addToast } = useToast();
  const { settings } = useSettings();
  const { user, session } = useAuth();
  const historyScope = user?.id || user?.email || "guest";
  const accessToken = session?.access_token;

  const [mediaType, setMediaType] = useState<"image" | "video" | "url">("image");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [heatmap, setHeatmap] = useState(false);

  const [phase, setPhase] = useState<Phase>("idle");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [imageResult, setImageResult] = useState<ImagePredictionResult | null>(null);
  const [videoResult, setVideoResult] = useState<VideoPredictionResult | null>(null);
  const [urlResult, setUrlResult] = useState<UrlAnalyzeResponse | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleFileSelected = useCallback((file: File) => {
    setSelectedFile(file);
    setPhase("idle");
    setImageResult(null);
    setVideoResult(null);
    setUrlResult(null);
    if (mediaType === "image") {
      setPreviewUrl(URL.createObjectURL(file));
    }
  }, [mediaType]);

  const handleClearFile = useCallback(() => {
    setSelectedFile(null);
    setPhase("idle");
    setImageResult(null);
    setVideoResult(null);
    setUrlResult(null);
    setPreviewUrl(null);
    setUploadProgress(0);
  }, []);

  const handleMediaTypeChange = useCallback((type: "image" | "video" | "url") => {
    setMediaType(type);
    handleClearFile();
  }, [handleClearFile]);

  const analyze = useCallback(async () => {
    if (!selectedFile) {
      if (settings.notificationsEnabled) addToast("warning", `Please select ${mediaType === "image" ? "an image" : "a video"} first`);
      return;
    }

    setPhase("uploading");
    setUploadProgress(0);
    setImageResult(null);
    setVideoResult(null);
    setUrlResult(null);
    setErrorMessage(null);

    if (settings.notificationsEnabled) addToast("info", `Analyzing ${mediaType}...`);

    try {
      if (mediaType === "image") {
        const result = await predictImage(
          selectedFile,
          heatmap,
          (pct) => {
            setUploadProgress(pct);
            if (pct >= 100) setPhase("processing");
          },
          accessToken,
        );
        setImageResult(result);
        setPhase("done");
        if (settings.notificationsEnabled) addToast("success", `Prediction: ${result.label} (${Math.round(result.confidence * 100)}%)`);

        addHistoryEntry({
          id: generateEntryId(),
          createdAt: new Date().toISOString(),
          mediaType: "image",
          fileName: selectedFile.name,
          label: result.label,
          confidence: result.confidence,
          probabilities: result.probabilities,
          processedTimeMs: result.processed_time_ms,
          heatmapIncluded: heatmap,
        }, historyScope);
      } else {
        const result = await predictVideo(
          selectedFile,
          (pct) => {
            setUploadProgress(pct);
            if (pct >= 100) setPhase("processing");
          },
          accessToken,
        );
        setVideoResult(result);
        setPhase("done");
        if (settings.notificationsEnabled) addToast("success", `Prediction: ${result.prediction} (${Math.round(result.confidence * 100)}%)`);

        addHistoryEntry({
          id: generateEntryId(),
          createdAt: new Date().toISOString(),
          mediaType: "video",
          fileName: selectedFile.name,
          label: result.prediction,
          confidence: result.confidence,
          processedTimeMs: result.processed_time_ms,
          framesAnalyzed: result.frames_analyzed,
          deepfakeRatio: result.deepfake_ratio,
          durationSec: result.duration_sec,
          frameScores: result.frame_scores,
        }, historyScope);
      }
    } catch (err) {
      setPhase("error");
      const msg = err instanceof Error ? err.message : "Analysis failed";
      setErrorMessage(msg);
      if (settings.notificationsEnabled) addToast("error", msg);
    }
  }, [selectedFile, mediaType, heatmap, addToast, settings.notificationsEnabled, accessToken, historyScope]);

  const analyzeFromUrl = useCallback(async (url: string) => {
    setPhase("processing");
    setImageResult(null);
    setVideoResult(null);
    setUrlResult(null);
    setErrorMessage(null);

    if (settings.notificationsEnabled) addToast("info", "Downloading and analyzing video from URL...");

    try {
      const result = await analyzeUrl(url, undefined, accessToken);
      setUrlResult(result);
      setPhase("done");
      if (settings.notificationsEnabled) addToast("success", `Prediction: ${result.prediction} (${Math.round(result.confidence * 100)}%)`);

      addHistoryEntry({
        id: generateEntryId(),
        createdAt: new Date().toISOString(),
        mediaType: "video",
        fileName: url.length > 60 ? url.slice(0, 57) + "..." : url,
        label: result.prediction,
        confidence: result.confidence,
        processedTimeMs: result.processed_time_ms,
        framesAnalyzed: result.frames_analyzed,
        deepfakeRatio: result.deepfake_ratio,
        durationSec: result.duration_sec,
        frameScores: result.frame_scores,
      }, historyScope);
    } catch (err) {
      setPhase("error");
      const msg = err instanceof Error ? err.message : "URL analysis failed";
      setErrorMessage(msg);
      if (settings.notificationsEnabled) addToast("error", msg);
    }
  }, [addToast, settings.notificationsEnabled, accessToken, historyScope]);

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Hero */}
      <div
        className="rounded-xl p-5 sm:p-8"
        style={{
          background: "linear-gradient(135deg, #222831 0%, var(--primary-color) 100%)",
          color: "#fff",
        }}
      >
        <p className="text-xs sm:text-sm opacity-80 font-medium tracking-wide uppercase mb-2">
          Real-time forensic screening
        </p>
        <h1 className="text-xl sm:text-2xl md:text-3xl font-bold mb-2">
          Screen images and videos for deepfake artifacts
        </h1>
        <p className="opacity-90 text-xs sm:text-sm max-w-xl">
          Upload media or paste a URL to run EfficientNet-B0 inference with optional audio analysis.
          Results include confidence scores, probability distributions, frame timelines, and heatmap overlays.
        </p>
        <div className="flex gap-3 sm:gap-4 mt-4 flex-wrap">
          <Metric label="Detector" value="EfficientNet-B0" />
          <Metric label="Modalities" value="Image + Video + URL + Audio" />
        </div>
      </div>

      {/* Upload */}
      <UploadPanel
        mediaType={mediaType}
        onMediaTypeChange={handleMediaTypeChange}
        onFileSelected={handleFileSelected}
        selectedFile={selectedFile}
        onClearFile={handleClearFile}
        blurMedia={settings.blurMedia}
        hideFileName={settings.hideFileNames}
      />

      {/* Options */}
      {mediaType === "image" && (
        <label
          className="flex items-center gap-3 px-6 py-4 rounded-xl cursor-pointer"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          <input
            type="checkbox"
            checked={heatmap}
            onChange={(e) => setHeatmap(e.target.checked)}
            className="w-4 h-4 rounded"
          />
          <div>
            <span className="text-sm font-medium" style={{ color: "var(--text-primary)" }}>
              Generate attention heatmap
            </span>
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              Shows which regions the detector focused on
            </p>
          </div>
        </label>
      )}

      {/* URL Scanner */}
      {mediaType === "url" && (
        <UrlScannerPanel
          onAnalyze={analyzeFromUrl}
          disabled={phase === "processing"}
        />
      )}

      {/* Analyze button (not shown for URL mode) */}
      {mediaType !== "url" && (
        <button
          onClick={analyze}
          disabled={!selectedFile || phase === "uploading" || phase === "processing"}
          className="w-full py-3.5 rounded-xl text-white font-semibold text-base transition-all disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90"
          style={{
            background: "var(--primary-color)",
          }}
        >
          {phase === "uploading" || phase === "processing"
            ? "Analyzing..."
            : `Analyze ${mediaType === "image" ? "Image" : "Video"}`}
        </button>
      )}

      {/* Progress */}
      {(phase === "uploading" || phase === "processing") && (
        <div
          className="rounded-xl p-6"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          {phase === "uploading" && (
            <>
              <p className="text-sm mb-2 font-medium" style={{ color: "var(--text-primary)" }}>
                Uploading...
              </p>
              <ProgressBar value={uploadProgress} />
            </>
          )}
          {phase === "processing" && (
            <>
              <p className="text-sm mb-2 font-medium" style={{ color: "var(--text-primary)" }}>
                {mediaType === "url" ? "Downloading and processing video from URL..." : `Processing ${mediaType}...`} Please wait
              </p>
              <ProgressBar />
            </>
          )}
        </div>
      )}

      {/* Skeleton while processing */}
      {phase === "processing" && <ResultsSkeleton />}

      {/* Results */}
      {phase === "done" && imageResult && (
        <div
          className="rounded-xl p-6"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          <ImageResultPanel
            result={imageResult}
            imageUrl={previewUrl}
            blurMedia={settings.blurMedia}
          />
        </div>
      )}
      {phase === "done" && videoResult && (
        <div
          className="rounded-xl p-6"
          style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
        >
          <VideoResultPanel result={videoResult} />
        </div>
      )}
      {phase === "done" && urlResult && (
        <div className="space-y-4">
          <div
            className="rounded-xl px-4 py-3 flex items-center gap-2"
            style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
          >
            <span className="text-xs font-medium" style={{ color: "var(--text-muted)" }}>Source:</span>
            <span className="text-xs truncate" style={{ color: "var(--primary-color)" }}>
              {urlResult.source_url}
            </span>
          </div>
          <div
            className="rounded-xl p-6"
            style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
          >
            <VideoResultPanel result={urlResult} />
          </div>
        </div>
      )}

      {/* Error */}
      {phase === "error" && (
        <div
          className="rounded-xl p-6 text-center"
          style={{ backgroundColor: "var(--danger-bg, #fef2f2)", border: "1px solid var(--danger-color)" }}
        >
          <p className="font-medium" style={{ color: "var(--danger-color)" }}>
            {errorMessage || "Analysis failed. Check that the API server is running and try again."}
          </p>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white/10 backdrop-blur-sm rounded-lg px-4 py-2">
      <p className="text-xs opacity-70">{label}</p>
      <p className="font-semibold text-sm">{value}</p>
    </div>
  );
}
