"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSettings } from "@/contexts/SettingsContext";
import { useState, useEffect } from "react";

const navItems = [
  { href: "/analyze", label: "Analyze", icon: "🔍" },
  { href: "/dashboard", label: "Dashboard", icon: "📊" },
  { href: "/history", label: "History", icon: "📜" },
  { href: "/settings", label: "Settings", icon: "⚙️" },
];

export default function Sidebar() {
  const pathname = usePathname();
  const { settings } = useSettings();
  const [collapsed, setCollapsed] = useState(false);
  const [autoHidden, setAutoHidden] = useState(false);

  useEffect(() => {
    if (settings.sidebarLayout === "collapsed") {
      setCollapsed(true);
      setAutoHidden(false);
    } else if (settings.sidebarLayout === "expanded") {
      setCollapsed(false);
      setAutoHidden(false);
    } else {
      // auto mode: full sidebar on desktop, slide-over on mobile
      const mq = window.matchMedia("(max-width: 768px)");
      const handler = (e: MediaQueryListEvent | MediaQueryList) => {
        setAutoHidden(e.matches);
        setCollapsed(e.matches);
      };
      handler(mq);
      mq.addEventListener("change", handler);
      return () => mq.removeEventListener("change", handler);
    }
  }, [settings.sidebarLayout]);

  const isActive = (href: string) => {
    return pathname.startsWith(href);
  };

  return (
    <>
      {/* Mobile overlay */}
      {autoHidden && !collapsed && (
        <div
          className="fixed inset-0 z-30 bg-black/30 md:hidden"
          onClick={() => setCollapsed(true)}
        />
      )}

      {/* Mobile hamburger */}
      {autoHidden && collapsed && (
        <button
          className="fixed top-4 left-4 z-40 p-2 rounded-lg md:hidden"
          style={{ backgroundColor: "var(--bg-elevated)", color: "var(--text-primary)" }}
          onClick={() => setCollapsed(false)}
        >
          ☰
        </button>
      )}

      <aside
        className="fixed left-0 top-0 h-screen z-30 flex flex-col transition-all duration-300 border-r"
        style={{
          width: collapsed ? "var(--sidebar-collapsed-width)" : "var(--sidebar-width)",
          backgroundColor: "var(--bg-elevated)",
          borderColor: "var(--border-color)",
          transform: autoHidden && collapsed ? "translateX(-100%)" : "translateX(0)",
        }}
      >
        {/* Brand */}
        <div className="flex items-center justify-center h-16 border-b" style={{ borderColor: "var(--border-color)" }}>
          <Image
            src="/logo.png"
            alt="Variface"
            width={56}
            height={56}
            className="rounded-lg flex-shrink-0 h-14 w-auto object-contain"
          />
        </div>

        {/* Nav links */}
        <nav className="flex-1 py-4 px-3 flex flex-col gap-1">
          {navItems.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive(item.href) ? "font-semibold" : "hover:opacity-80"
              }`}
              style={{
                backgroundColor: isActive(item.href) ? "var(--primary-light)" : "transparent",
                color: isActive(item.href) ? "var(--primary-color)" : "var(--text-secondary)",
              }}
              onClick={() => {
                if (autoHidden) setCollapsed(true);
              }}
            >
              <span className="text-lg flex-shrink-0">{item.icon}</span>
              {!collapsed && <span>{item.label}</span>}
            </Link>
          ))}
        </nav>

        {/* Collapse toggle (for non-auto mode) */}
        {!autoHidden && (
          <button
            className="px-4 py-3 border-t text-sm flex items-center gap-2"
            style={{
              borderColor: "var(--border-color)",
              color: "var(--text-muted)",
            }}
            onClick={() => setCollapsed((p) => !p)}
          >
            <span>{collapsed ? "▸" : "◂"}</span>
            {!collapsed && <span>Collapse</span>}
          </button>
        )}
      </aside>
    </>
  );
}
