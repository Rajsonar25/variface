"use client";

import { useCallback, useRef, useState } from "react";

interface UploadPanelProps {
  mediaType: "image" | "video" | "url";
  onMediaTypeChange: (type: "image" | "video" | "url") => void;
  onFileSelected: (file: File) => void;
  selectedFile: File | null;
  onClearFile: () => void;
  blurMedia?: boolean;
  hideFileName?: boolean;
}

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/bmp", "image/gif"];
const IMAGE_ACCEPT = "image/jpeg,image/png,image/bmp";
const VIDEO_TYPES = ["video/mp4", "video/avi", "video/quicktime", "video/x-matroska", "video/webm"];
const VIDEO_ACCEPT = "video/mp4,video/avi,video/quicktime,video/x-matroska,video/webm";
const IMAGE_MAX = 10 * 1024 * 1024;
const VIDEO_MAX = 100 * 1024 * 1024;

export default function UploadPanel({
  mediaType,
  onMediaTypeChange,
  onFileSelected,
  selectedFile,
  onClearFile,
  blurMedia = false,
  hideFileName = false,
}: UploadPanelProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const isImage = mediaType === "image";
  const isVideo = mediaType === "video";
  const isUrl = mediaType === "url";
  const maxSize = isImage ? IMAGE_MAX : VIDEO_MAX;
  const validTypes = isImage ? IMAGE_TYPES : VIDEO_TYPES;

  const validateAndSet = useCallback(
    (file: File) => {
      setError(null);
      if (!validTypes.includes(file.type)) {
        const ext = file.name.split(".").pop()?.toLowerCase() || "";
        const validExts = isImage
          ? ["jpg", "jpeg", "png", "bmp"]
          : ["mp4", "avi", "mov", "mkv", "webm"];
        if (!validExts.includes(ext)) {
          setError(`Invalid ${mediaType} format.`);
          return;
        }
      }
      if (file.size > maxSize) {
        setError(`File too large. Max ${isImage ? "10 MB" : "100 MB"}.`);
        return;
      }
      // Create preview
      if (isImage) {
        const url = URL.createObjectURL(file);
        setPreviewUrl(url);
      } else {
        setPreviewUrl(null);
      }
      onFileSelected(file);
    },
    [isImage, maxSize, mediaType, onFileSelected, validTypes],
  );

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      if (e.dataTransfer.files.length > 0) {
        validateAndSet(e.dataTransfer.files[0]);
      }
    },
    [validateAndSet],
  );

  const handleClear = () => {
    onClearFile();
    setPreviewUrl(null);
    setError(null);
    if (fileRef.current) fileRef.current.value = "";
  };

  const sizeMB = selectedFile ? (selectedFile.size / (1024 * 1024)).toFixed(1) : null;
  const displayName = hideFileName && selectedFile
    ? `${mediaType === "image" ? "Image" : "Video"} file (${sizeMB} MB)`
    : selectedFile
      ? `${selectedFile.name} (${sizeMB} MB)`
      : null;

  return (
    <div
      className="rounded-xl p-6"
      style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
    >
      {/* Media type toggle */}
      <div className="flex items-center gap-2 mb-4 flex-wrap">
        <button
          onClick={() => onMediaTypeChange("image")}
          className="px-4 py-2 rounded-lg text-sm font-medium transition-colors"
          style={{
            backgroundColor: isImage ? "var(--primary-color)" : "var(--bg-tertiary)",
            color: isImage ? "#fff" : "var(--text-secondary)",
          }}
        >
          Image Scan
        </button>
        <button
          onClick={() => onMediaTypeChange("video")}
          className="px-4 py-2 rounded-lg text-sm font-medium transition-colors"
          style={{
            backgroundColor: isVideo ? "var(--primary-color)" : "var(--bg-tertiary)",
            color: isVideo ? "#fff" : "var(--text-secondary)",
          }}
        >
          Video Scan
        </button>
        <button
          onClick={() => onMediaTypeChange("url")}
          className="px-4 py-2 rounded-lg text-sm font-medium transition-colors"
          style={{
            backgroundColor: isUrl ? "var(--primary-color)" : "var(--bg-tertiary)",
            color: isUrl ? "#fff" : "var(--text-secondary)",
          }}
        >
          URL Scan
        </button>
      </div>

      {/* URL mode: no dropzone */}
      {isUrl && (
        <div className="p-4 rounded-xl text-center" style={{ backgroundColor: "var(--bg-tertiary)" }}>
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            Use the URL scanner below to paste a video link
          </p>
        </div>
      )}

      {/* Dropzone or file info */}
      {!isUrl && !selectedFile ? (
        <div
          className={`border-2 border-dashed rounded-xl p-6 sm:p-10 text-center cursor-pointer transition-colors ${
            dragOver ? "border-[var(--primary-color)] bg-[var(--primary-light)]" : ""
          }`}
          style={{
            borderColor: dragOver ? "var(--primary-color)" : "var(--border-color)",
          }}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          onClick={() => fileRef.current?.click()}
        >
          <div className="mx-auto w-12 h-12 mb-3 rounded-full flex items-center justify-center text-2xl"
            style={{ backgroundColor: "var(--primary-light)", color: "var(--primary-color)" }}>
            {isImage ? "🖼" : "🎬"}
          </div>
          <p className="font-medium mb-1" style={{ color: "var(--text-primary)" }}>
            Drop {isImage ? "an image" : "a video"} here or click to browse
          </p>
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            {isImage ? "JPG, PNG, BMP • Max 10 MB" : "MP4, AVI, MOV, MKV, WebM • Max 100 MB"}
          </p>
          <input
            ref={fileRef}
            type="file"
            accept={isImage ? IMAGE_ACCEPT : VIDEO_ACCEPT}
            className="hidden"
            onChange={(e) => e.target.files?.[0] && validateAndSet(e.target.files[0])}
          />
        </div>
      ) : !isUrl ? (
        <div
          className="flex items-center gap-4 p-4 rounded-xl"
          style={{ backgroundColor: "var(--bg-tertiary)" }}
        >
          {previewUrl && isImage && (
            <img
              src={previewUrl}
              alt="Preview"
              className={`w-16 h-16 object-cover rounded-lg flex-shrink-0 ${blurMedia ? "blur-lg" : ""}`}
            />
          )}
          {!isImage && (
            <div className="w-16 h-16 rounded-lg flex items-center justify-center text-2xl flex-shrink-0"
              style={{ backgroundColor: "var(--primary-light)" }}>
              🎬
            </div>
          )}
          <div className="flex-1 min-w-0">
            <p className="font-medium truncate" style={{ color: "var(--text-primary)" }}>
              {displayName}
            </p>
            <p className="text-sm" style={{ color: "var(--text-muted)" }}>
              Ready for analysis
            </p>
          </div>
          <button
            onClick={handleClear}
            className="px-3 py-1.5 text-sm rounded-lg font-medium"
            style={{
              backgroundColor: "var(--danger-bg, #fef2f2)",
              color: "var(--danger-color)",
            }}
          >
            Remove
          </button>
        </div>
      ) : null}

      {error && (
        <p className="mt-3 text-sm font-medium" style={{ color: "var(--danger-color)" }}>
          {error}
        </p>
      )}
    </div>
  );
}
