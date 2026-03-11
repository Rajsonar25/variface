"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/contexts/AuthContext";
import { fetchHealth } from "@/lib/api";

function UserAvatar({ user }: { user: { email?: string; user_metadata?: Record<string, unknown> } }) {
  const avatarUrl = user.user_metadata?.avatar_url as string | undefined;
  const name = (user.user_metadata?.full_name as string) || user.email || "";
  const initials = name
    .split(/[@\s]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0].toUpperCase())
    .join("");

  if (avatarUrl) {
    return (
      <img
        src={avatarUrl}
        alt="Profile"
        referrerPolicy="no-referrer"
        className="w-8 h-8 rounded-full object-cover flex-shrink-0"
      />
    );
  }

  return (
    <div
      className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0"
      style={{ backgroundColor: "var(--primary-color)", color: "var(--text-inverse)" }}
    >
      {initials || "U"}
    </div>
  );
}

export default function Header() {
  const { user, signOut } = useAuth();
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        await fetchHealth();
        if (active) setApiStatus("online");
      } catch {
        if (active) setApiStatus("offline");
      }
    };
    check();
    const iv = setInterval(check, 10000);
    return () => {
      active = false;
      clearInterval(iv);
    };
  }, []);

  const statusColor =
    apiStatus === "online"
      ? "bg-emerald-400"
      : apiStatus === "offline"
        ? "bg-red-400"
        : "bg-amber-400";

  return (
    <header
      className="sticky top-0 z-20 flex items-center justify-between px-4 pl-14 md:px-6 border-b backdrop-blur-md"
      style={{
        height: "var(--header-height)",
        backgroundColor: "color-mix(in srgb, var(--bg-primary) 85%, transparent)",
        borderColor: "var(--border-color)",
      }}
    >
      <h2 className="text-sm sm:text-lg font-semibold truncate mr-2" style={{ color: "var(--text-primary)" }}>
        Deepfake Detection Workspace
      </h2>
      <div className="flex items-center gap-2 sm:gap-4 flex-shrink-0">
        <div className="flex items-center gap-1.5 sm:gap-2 text-xs sm:text-sm" style={{ color: "var(--text-secondary)" }}>
          <span className={`w-2 h-2 rounded-full ${statusColor}`} />
          API {apiStatus === "checking" ? "..." : apiStatus}
        </div>
        {user ? (
          <div className="flex items-center gap-2 sm:gap-3">
            <UserAvatar user={user} />
            <span className="text-sm truncate max-w-[120px] hidden md:inline" style={{ color: "var(--text-secondary)" }}>
              {user.user_metadata?.full_name as string || user.email}
            </span>
            <button
              onClick={() => signOut()}
              className="text-xs px-2 sm:px-3 py-1.5 rounded-lg border transition-colors hover:opacity-80"
              style={{ borderColor: "var(--border-color)", color: "var(--text-secondary)" }}
            >
              Sign Out
            </button>
          </div>
        ) : (
          <Link
            href="/login"
            className="text-sm px-4 py-1.5 rounded-lg font-medium text-white"
            style={{ background: "linear-gradient(135deg, #222831, var(--primary-color))" }}
          >
            Sign In
          </Link>
        )}
      </div>
    </header>
  );
}
