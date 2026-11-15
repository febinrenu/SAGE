"use client";

import type { ReactNode } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge } from "@/components/ui/badges";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/errors";
import { useModels, useModelStatus, useOverview, useReady } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { clearHistory, useHistory } from "@/lib/storage/history";
import { toast } from "@/components/ui/toast";
import { usePreferences, type Preferences } from "@/lib/storage/preferences";

function Choice<T extends string>({
  label,
  description,
  value,
  options,
  onChange,
}: {
  label: string;
  description: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <div className="grid gap-3 border-b border-line py-5 last:border-b-0 md:grid-cols-[1fr_auto] md:items-center">
      <div>
        <p className="text-body font-medium">{label}</p>
        <p className="text-body-s text-muted">{description}</p>
      </div>
      <div role="radiogroup" aria-label={label} className="inline-flex rounded-pill border border-line-strong p-1">
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={value === option.value}
            onClick={() => onChange(option.value)}
            className={cn("rounded-pill px-4 py-1.5 text-body-s transition-colors", value === option.value ? "bg-ink text-paper" : "text-muted hover:text-text")}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line py-3 text-body-s last:border-b-0">
      <span className="text-muted">{label}</span>
      <span>{children}</span>
    </div>
  );
}

export function SettingsView() {
  const [prefs, update] = usePreferences();
  const history = useHistory();
  const ready = useReady();
  const overview = useOverview();
  const status = useModelStatus();
  const models = useModels();
  const set = <K extends keyof Preferences>(key: K) => (value: Preferences[K]) => update({ [key]: value } as Partial<Preferences>);
  const profiles = (models.data?.results ?? []).map((m) => m.profile).filter((p) => p !== "test");
  const readyError = ready.error instanceof ApiError ? ready.error : null;

  return (
    <PageBody>
      <PageHeader title="Settings" description="Preferences are kept in this browser only." />

      <Section title="Appearance">
        <div className="plate rounded-l px-5">
          <Choice
            label="Theme"
            description="Light unless you choose otherwise; System follows this device."
            value={prefs.theme}
            options={[
              { value: "light", label: "Light" },
              { value: "dark", label: "Dark" },
              { value: "system", label: "System" },
            ]}
            onChange={set("theme")}
          />
          <Choice
            label="Motion"
            description="Reduced turns off animation in the workspace and on the landing page."
            value={prefs.motion}
            options={[
              { value: "system", label: "System" },
              { value: "reduced", label: "Reduced" },
              { value: "full", label: "Full" },
            ]}
            onChange={set("motion")}
          />
          <Choice
            label="Density"
            description="Compact tightens spacing in lists and tables."
            value={prefs.density}
            options={[
              { value: "comfortable", label: "Comfortable" },
              { value: "compact", label: "Compact" },
            ]}
            onChange={set("density")}
          />
        </div>
      </Section>

      <Section title="Answers">
        <div className="plate rounded-l px-5">
          <Choice
            label="Show why each answer was given"
            description="Open the reasoning, the rule that decided and the timing breakdown by default."
            value={prefs.showDetails ? "on" : "off"}
            options={[
              { value: "off", label: "Collapsed" },
              { value: "on", label: "Open" },
            ]}
            onChange={(v) => update({ showDetails: v === "on" })}
          />
          {status.data?.per_request_selection && profiles.length > 0 && (
            <div className="grid gap-3 py-5 md:grid-cols-[1fr_auto] md:items-center">
              <div>
                <p id="default-profile" className="text-body font-medium">Default model profile</p>
                <p className="text-body-s text-muted">Which profile words your answers. The decision itself never depends on it.</p>
              </div>
              <select
                aria-labelledby="default-profile"
                value={prefs.profile ?? ""}
                onChange={(e) => update({ profile: e.target.value || null })}
                className="h-10 rounded-pill border border-line-strong bg-surface-raised px-3 text-body"
              >
                <option value="">Server default</option>
                {profiles.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      </Section>

      <Section title="Your data">
        <div className="plate flex flex-wrap items-center justify-between gap-3 rounded-l px-5 py-4">
          <p className="text-body-s text-muted">
            {history.length} conversation{history.length === 1 ? "" : "s"} remembered in this browser.
          </p>
          <Button size="s" onClick={() => { clearHistory(); toast("History cleared"); }} disabled={history.length === 0}>
            Clear history
          </Button>
        </div>
      </Section>

      <Section title="System" description="Read-only. Secrets are never shown.">
        <div className="plate rounded-l px-5">
          <Row label="Service">
            {ready.isSuccess ? <Badge tone="accent">ready</Badge> : ready.isPending ? "checking" : <Badge tone="amber">{readyError?.isOffline ? "unreachable" : "not ready"}</Badge>}
          </Row>
          {readyError?.reasons.length ? <Row label="Reasons">{readyError.reasons.join("; ")}</Row> : null}
          <Row label="Answer profile">{status.data?.active_profiles.answer ?? "–"}</Row>
          <Row label="Per-question model choice">{status.data ? (status.data.per_request_selection ? "enabled" : "disabled") : "–"}</Row>
          <Row label="Build">{overview.data?.build || "not set"}</Row>
        </div>
      </Section>
    </PageBody>
  );
}
