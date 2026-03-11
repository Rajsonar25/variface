"use client";

interface SkeletonLoaderProps {
  /** Preset shape */
  variant?: "text" | "circle" | "rect" | "card";
  width?: string | number;
  height?: string | number;
  className?: string;
  count?: number;
}

function SkeletonBlock({
  variant = "rect",
  width,
  height,
  className = "",
}: Omit<SkeletonLoaderProps, "count">) {
  const baseClass = "animate-pulse rounded";
  const bg = "bg-gray-200 dark:bg-gray-700";

  const styles: React.CSSProperties = {};
  if (width) styles.width = typeof width === "number" ? `${width}px` : width;
  if (height) styles.height = typeof height === "number" ? `${height}px` : height;

  switch (variant) {
    case "text":
      return (
        <div
          className={`${baseClass} ${bg} ${className}`}
          style={{ height: height || "1em", width: width || "100%", borderRadius: 4, ...styles }}
        />
      );
    case "circle":
      return (
        <div
          className={`${baseClass} ${bg} rounded-full ${className}`}
          style={{ width: width || 40, height: height || 40, ...styles }}
        />
      );
    case "card":
      return (
        <div
          className={`${baseClass} ${bg} rounded-xl ${className}`}
          style={{ width: width || "100%", height: height || 180, ...styles }}
        />
      );
    default:
      return (
        <div
          className={`${baseClass} ${bg} ${className}`}
          style={{ width: width || "100%", height: height || 20, ...styles }}
        />
      );
  }
}

export default function SkeletonLoader({
  count = 1,
  ...props
}: SkeletonLoaderProps) {
  return (
    <div className="flex flex-col gap-2">
      {Array.from({ length: count }).map((_, i) => (
        <SkeletonBlock key={i} {...props} />
      ))}
    </div>
  );
}

/** Full card skeleton for results panel */
export function ResultsSkeleton() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <SkeletonBlock variant="card" height={200} />
      <SkeletonBlock variant="card" height={200} />
      <SkeletonBlock variant="card" height={160} />
      <SkeletonBlock variant="card" height={160} />
    </div>
  );
}

/** Skeleton for history list */
export function HistorySkeleton() {
  return (
    <div className="flex flex-col gap-3">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="flex items-center gap-4 p-4 rounded-xl bg-gray-100 dark:bg-gray-800/50 animate-pulse">
          <SkeletonBlock variant="rect" width={60} height={60} className="rounded-lg flex-shrink-0" />
          <div className="flex-1 space-y-2">
            <SkeletonBlock variant="text" width="60%" />
            <SkeletonBlock variant="text" width="40%" />
          </div>
        </div>
      ))}
    </div>
  );
}
