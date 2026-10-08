"use client";

import { useEffect, useState } from "react";
import { Eye, EyeOff, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  getLlmSettings,
  testLlmConnection,
  updateLlmSettings,
  type LlmTestResult,
} from "@/lib/api";

const PRESETS: Record<string, { baseUrl: string; model: string; needsKey: boolean }> = {
  openai: { baseUrl: "https://api.openai.com/v1", model: "gpt-4o-mini", needsKey: true },
  ollama: { baseUrl: "http://localhost:11434/v1", model: "llama3.2", needsKey: false },
  lmstudio: { baseUrl: "http://localhost:1234/v1", model: "local-model", needsKey: false },
  openrouter: { baseUrl: "https://openrouter.ai/api/v1", model: "openai/gpt-4o-mini", needsKey: true },
  custom: { baseUrl: "", model: "", needsKey: false },
};

const PROVIDER_LABELS: Record<string, string> = {
  openai: "OpenAI",
  ollama: "Ollama (local)",
  lmstudio: "LM Studio (local)",
  openrouter: "OpenRouter",
  custom: "Custom",
};

export function LlmSettingsForm() {
  const [provider, setProvider] = useState("openai");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [timeout, setTimeout_] = useState(120);
  const [showApiKey, setShowApiKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState<LlmTestResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getLlmSettings()
      .then((settings) => {
        setBaseUrl(settings.base_url);
        setModel(settings.model);
        setTimeout_(settings.timeout_seconds);
        const matched = Object.entries(PRESETS).find(
          ([key, p]) => key !== "custom" && p.baseUrl === settings.base_url
        );
        setProvider(matched ? matched[0] : "custom");
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  function handleProviderChange(newProvider: string) {
    setProvider(newProvider);
    const preset = PRESETS[newProvider];
    setBaseUrl(preset.baseUrl);
    setModel(preset.model);
  }

  async function handleTest() {
    setTesting(true);
    setTestResult(null);
    setError(null);
    try {
      const result = await testLlmConnection({
        base_url: baseUrl,
        model: model,
        api_key: apiKey,
        timeout_seconds: timeout,
      });
      setTestResult(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test failed");
    } finally {
      setTesting(false);
    }
  }

  async function handleSave() {
    setSaving(true);
    setError(null);
    try {
      const result = await updateLlmSettings({
        base_url: baseUrl,
        model: model,
        api_key: apiKey,
        timeout_seconds: timeout,
      });
      setTestResult(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <Card className="max-w-2xl">
      <CardHeader>
        <CardTitle>LLM Provider</CardTitle>
        <CardDescription>
          Configure the OpenAI-compatible endpoint used by the Mind. Changes take effect immediately.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="provider">Provider</Label>
          <Select
            id="provider"
            value={provider}
            onChange={(e) => handleProviderChange(e.target.value)}
          >
            {Object.entries(PROVIDER_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </div>

        <div className="space-y-2">
          <Label htmlFor="base-url">Base URL</Label>
          <Input
            id="base-url"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="https://api.openai.com/v1"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="model">Model</Label>
          <Input
            id="model"
            value={model}
            onChange={(e) => setModel(e.target.value)}
            placeholder="gpt-4o-mini"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="api-key">API Key</Label>
          <div className="relative">
            <Input
              id="api-key"
              type={showApiKey ? "text" : "password"}
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder={
                PRESETS[provider]?.needsKey
                  ? "Required for this provider"
                  : "Leave empty for local servers"
              }
              className="pr-10"
            />
            <button
              type="button"
              onClick={() => setShowApiKey(!showApiKey)}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              {showApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        <div className="space-y-2">
          <Label htmlFor="timeout">Timeout (seconds)</Label>
          <Input
            id="timeout"
            type="number"
            min={1}
            max={600}
            value={timeout}
            onChange={(e) => setTimeout_(Number(e.target.value))}
          />
        </div>

        {testResult && (
          <div
            className={`rounded-lg border px-4 py-3 text-sm ${
              testResult.status === "ok"
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                : testResult.status === "down"
                  ? "border-red-500/30 bg-red-500/10 text-red-400"
                  : "border-zinc-500/30 bg-zinc-500/10 text-zinc-400"
            }`}
          >
            {testResult.message}
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        <div className="flex gap-3 pt-2">
          <Button
            variant="outline"
            onClick={handleTest}
            disabled={testing || saving}
          >
            {testing && <Loader2 className="h-4 w-4 animate-spin" />}
            Test Connection
          </Button>
          <Button onClick={handleSave} disabled={testing || saving}>
            {saving && <Loader2 className="h-4 w-4 animate-spin" />}
            Save
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
