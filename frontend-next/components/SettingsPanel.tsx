"use client";

import { useSettings } from "@/contexts/SettingsContext";
import { useToast } from "@/contexts/ToastContext";
import type { AppSettings } from "@/lib/settings";

const themeOptions: { value: AppSettings["theme"]; label: string }[] = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System Default" },
];

const accentOptions: { value: AppSettings["accentColor"]; label: string; swatch: string }[] = [
  { value: "teal", label: "Teal", swatch: "#00ADB5" },
  { value: "purple", label: "Purple", swatch: "#8b5cf6" },
  { value: "green", label: "Green", swatch: "#10b981" },
  { value: "orange", label: "Orange", swatch: "#f59e0b" },
];

const fontOptions: { value: AppSettings["fontSize"]; label: string }[] = [
  { value: "small", label: "Small" },
  { value: "medium", label: "Medium" },
  { value: "large", label: "Large" },
];

const sidebarOptions: { value: AppSettings["sidebarLayout"]; label: string }[] = [
  { value: "expanded", label: "Expanded" },
  { value: "collapsed", label: "Collapsed" },
  { value: "auto", label: "Auto-hide" },
];

const viewOptions: { value: AppSettings["viewMode"]; label: string }[] = [
  { value: "grid", label: "Grid View" },
  { value: "list", label: "List View" },
];

export default function SettingsPanel() {
  const { settings, updateSettings, resetSettings, clearAll } = useSettings();
  const { addToast } = useToast();

  const handleReset = () => {
    resetSettings();
    addToast("info", "Settings reset to defaults");
  };

  const handleClearAll = () => {
    clearAll();
    addToast("warning", "All local data cleared");
  };

  return (
    <div className="space-y-8 max-w-2xl">
      {/* Appearance */}
      <Section title="Appearance">
        <OptionGroup label="Theme Mode">
          <div className="flex gap-2 flex-wrap">
            {themeOptions.map((o) => (
              <PillButton
                key={o.value}
                active={settings.theme === o.value}
                onClick={() => updateSettings({ theme: o.value })}
              >
                {o.label}
              </PillButton>
            ))}
          </div>
        </OptionGroup>

        <OptionGroup label="Accent Color">
          <div className="flex gap-3">
            {accentOptions.map((o) => (
              <button
                key={o.value}
                className={`w-10 h-10 rounded-full border-2 transition-all ${
                  settings.accentColor === o.value
                    ? "border-[var(--text-primary)] scale-110"
                    : "border-transparent opacity-70 hover:opacity-100"
                }`}
                style={{ backgroundColor: o.swatch }}
                title={o.label}
                onClick={() => updateSettings({ accentColor: o.value })}
              />
            ))}
          </div>
        </OptionGroup>

        <OptionGroup label="Font Size">
          <div className="flex gap-2">
            {fontOptions.map((o) => (
              <PillButton
                key={o.value}
                active={settings.fontSize === o.value}
                onClick={() => updateSettings({ fontSize: o.value })}
              >
                {o.label}
              </PillButton>
            ))}
          </div>
        </OptionGroup>
      </Section>

      {/* Layout */}
      <Section title="Layout">
        <OptionGroup label="Sidebar">
          <div className="flex gap-2 flex-wrap">
            {sidebarOptions.map((o) => (
              <PillButton
                key={o.value}
                active={settings.sidebarLayout === o.value}
                onClick={() => updateSettings({ sidebarLayout: o.value })}
              >
                {o.label}
              </PillButton>
            ))}
          </div>
        </OptionGroup>

        <OptionGroup label="View Mode">
          <div className="flex gap-2">
            {viewOptions.map((o) => (
              <PillButton
                key={o.value}
                active={settings.viewMode === o.value}
                onClick={() => updateSettings({ viewMode: o.value })}
              >
                {o.label}
              </PillButton>
            ))}
          </div>
        </OptionGroup>

        <Toggle
          label="Compact Mode"
          description="Reduce UI spacing"
          checked={settings.compactMode}
          onChange={(v) => updateSettings({ compactMode: v })}
        />
      </Section>

      {/* Notifications */}
      <Section title="Notifications">
        <Toggle
          label="Toast Notifications"
          description="Show alerts for success, errors, and info"
          checked={settings.notificationsEnabled}
          onChange={(v) => updateSettings({ notificationsEnabled: v })}
        />
      </Section>

      {/* Privacy */}
      <Section title="Privacy">
        <Toggle
          label="Blur Media Previews"
          description="Blur uploaded images in the UI"
          checked={settings.blurMedia}
          onChange={(v) => updateSettings({ blurMedia: v })}
        />
        <Toggle
          label="Hide File Names"
          description="Replace file names with generic labels"
          checked={settings.hideFileNames}
          onChange={(v) => updateSettings({ hideFileNames: v })}
        />
        <div className="pt-2">
          <button
            onClick={handleClearAll}
            className="px-4 py-2 text-sm font-medium rounded-lg"
            style={{ backgroundColor: "var(--danger-bg, #fef2f2)", color: "var(--danger-color)" }}
          >
            Clear Local History &amp; Data
          </button>
        </div>
      </Section>

      {/* System */}
      <Section title="System">
        <button
          onClick={handleReset}
          className="px-4 py-2 text-sm font-medium rounded-lg border"
          style={{ borderColor: "var(--border-color)", color: "var(--text-secondary)" }}
        >
          Reset All Settings to Default
        </button>
      </Section>
    </div>
  );
}

/* ============ Helper Components ============ */

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section
      className="rounded-xl p-6"
      style={{ backgroundColor: "var(--bg-elevated)", border: "1px solid var(--border-color)" }}
    >
      <h3 className="text-base font-semibold mb-4" style={{ color: "var(--text-primary)" }}>
        {title}
      </h3>
      <div className="space-y-5">{children}</div>
    </section>
  );
}

function OptionGroup({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-sm font-medium mb-2" style={{ color: "var(--text-secondary)" }}>
        {label}
      </p>
      {children}
    </div>
  );
}

function PillButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      className="px-4 py-2 text-sm font-medium rounded-lg transition-colors"
      style={{
        backgroundColor: active ? "var(--primary-color)" : "var(--bg-tertiary)",
        color: active ? "#fff" : "var(--text-secondary)",
      }}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

function Toggle({
  label,
  description,
  checked,
  onChange,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="flex items-center justify-between gap-4 cursor-pointer">
      <div>
        <p className="text-sm font-medium" style={{ color: "var(--text-primary)" }}>{label}</p>
        {description && (
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>{description}</p>
        )}
      </div>
      <button
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className="relative w-11 h-6 rounded-full transition-colors flex-shrink-0"
        style={{ backgroundColor: checked ? "var(--primary-color)" : "var(--bg-tertiary)" }}
      >
        <span
          className="absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white shadow transition-transform"
          style={{ transform: checked ? "translateX(20px)" : "translateX(0)" }}
        />
      </button>
    </label>
  );
}
