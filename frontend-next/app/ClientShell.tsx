"use client";

import { useState, useEffect } from "react";
import { useSettings } from "@/contexts/SettingsContext";
import ToastContainer from "@/components/Toast";
import Sidebar from "@/components/Sidebar";
import Header from "@/components/Header";

export default function ClientShell({ children }: { children: React.ReactNode }) {
  const { settings } = useSettings();
  const collapsed = settings.sidebarLayout === "collapsed";
  const [isMobile, setIsMobile] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(max-width: 768px)");
    const handler = (e: MediaQueryListEvent | MediaQueryList) => setIsMobile(e.matches);
    handler(mq);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  // In auto mode: no padding on mobile (sidebar slides over), sidebar-width on desktop
  const paddingLeft =
    settings.sidebarLayout === "auto"
      ? isMobile
        ? 0
        : "var(--sidebar-width)"
      : collapsed
        ? "var(--sidebar-collapsed-width)"
        : "var(--sidebar-width)";

  return (
    <div
      className="min-h-screen transition-all duration-300"
      style={{
        backgroundColor: "var(--bg-secondary)",
        color: "var(--text-primary)",
        paddingLeft,
      }}
    >
      <Sidebar />
      <div className="flex flex-col min-h-screen">
        <Header />
        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
      <ToastContainer />
    </div>
  );
}
