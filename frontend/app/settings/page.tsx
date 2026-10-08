import { LlmSettingsForm } from "@/components/settings/llm-settings-form";

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Configure your LLM provider and other preferences.
        </p>
      </div>
      <LlmSettingsForm />
    </div>
  );
}
