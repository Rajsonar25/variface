"use client";

import ClientShell from "../ClientShell";
import SettingsPanel from "@/components/SettingsPanel";

export default function SettingsPageWrapper() {
  return (
    <ClientShell>
      <div className="max-w-3xl mx-auto space-y-6">
        <h1 className="text-2xl font-bold" style={{ color: "var(--text-primary)" }}>
          Settings
        </h1>
        <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
          Customize the UI experience. All preferences are stored in your browser.
        </p>
        <SettingsPanel />
      </div>
    </ClientShell>
  );
}
