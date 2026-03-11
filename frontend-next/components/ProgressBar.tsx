"use client";

interface ProgressBarProps {
  /** 0–100 for determinate, undefined for indeterminate */
  value?: number;
  /** Show percentage text */
  showLabel?: boolean;
  /** Height in pixels */
  height?: number;
  className?: string;
}

export default function ProgressBar({
  value,
  showLabel = true,
  height = 8,
  className = "",
}: ProgressBarProps) {
  const indeterminate = value === undefined || value === null;
  const clamped = indeterminate ? 0 : Math.min(100, Math.max(0, value));

  return (
    <div className={className}>
      <div
        className="w-full rounded-full overflow-hidden"
        style={{
          height,
          backgroundColor: "var(--bg-tertiary)",
        }}
      >
        <div
          className={`h-full rounded-full transition-all duration-300 ease-out ${
            indeterminate ? "animate-indeterminate" : ""
          }`}
          style={{
            width: indeterminate ? "40%" : `${clamped}%`,
            background: `linear-gradient(90deg, var(--primary-color), var(--secondary-color, var(--primary-hover)))`,
          }}
        />
      </div>
      {showLabel && !indeterminate && (
        <p
          className="text-xs mt-1 text-right font-medium"
          style={{ color: "var(--text-secondary)" }}
        >
          {Math.round(clamped)}%
        </p>
      )}

      <style jsx>{`
        @keyframes indeterminate {
          0% { transform: translateX(-100%); }
          100% { transform: translateX(350%); }
        }
        .animate-indeterminate {
          animation: indeterminate 1.5s infinite ease-in-out;
        }
      `}</style>
    </div>
  );
}
