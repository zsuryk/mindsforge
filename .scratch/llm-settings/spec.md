# LLM Settings Page

## Goal

Add a settings page accessible from the left sidebar that allows users to configure the LLM provider, model, API key, and base URL at runtime — without editing `.env` and restarting the backend.

## Motivation

Currently, LLM configuration is entirely backend-side via `.env` (Pydantic `BaseSettings`). To switch providers (e.g., OpenAI → Ollama), a user must edit `.env` and restart the server. This is friction for a tool that supports any OpenAI-compatible endpoint. A runtime settings UI makes provider switching a 10-second task.

## Non-Goals

- Multi-user / multi-tenant settings (single-user local tool)
- Per-project or per-job LLM overrides (global setting only)
- Streaming or real-time config validation (validate on save)
- Encrypted API key storage at rest (document as future work — see Security)

## Settings Override Chain

Runtime settings (SQLite) take precedence over `.env`, which takes precedence over defaults:

```
Runtime (DB)  >  .env  >  Pydantic defaults
```

If no runtime value exists for a key, fall back to `.env`. This means zero breaking change for existing deployments.

## Provider Presets

The settings page offers one-click presets that auto-fill Base URL and suggest a model:

| Preset | Base URL | Suggested Model | API Key Required |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` | Yes |
| Ollama | `http://localhost:11434/v1` | `llama3.2` | No |
| LM Studio | `http://localhost:1234/v1` | `local-model` | No |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` | Yes |
| Custom | (user fills) | (user fills) | Depends |

Selecting a preset fills the fields but does not save — the user must still click "Save".

## UI Layout

### Sidebar Changes

Add a "Settings" nav item below the Studio group, separated by a divider:

```
Studio
  Dashboard
  Todo
  Chat
  Jobs
  A/B Experiments
  Memory Inspector
──────────
  Settings  ← NEW (Settings icon)
```

### Settings Page (`/settings`)

Single page with one card containing the form:

```
┌─────────────────────────────────────────────┐
│  LLM Provider                               │
│                                             │
│  Provider    [ OpenAI ▾ ]                   │
│                                             │
│  Base URL    [ https://api.openai.com/v1  ] │
│                                             │
│  Model       [ gpt-4o-mini               ]  │
│                                             │
│  API Key     [ ••••••••••••••••          ]  │
│              (leave empty for local servers) │
│                                             │
│  Timeout     [ 120 ] seconds                │
│                                             │
│  ┌─────────┐  ┌──────────┐                 │
│  │  Test   │  │   Save   │                 │
│  └─────────┘  └──────────┘                 │
│                                             │
│  Status: ● Connected (or ✗ Failed)          │
└─────────────────────────────────────────────┘
```

### Form Behavior

- **Provider dropdown**: Selecting a preset auto-fills Base URL + Model (but not API Key)
- **API Key field**: Password input with show/hide toggle. Placeholder text changes based on provider ("Required for OpenAI", "Not needed for local servers", etc.)
- **Test button**: Calls `POST /api/settings/llm/test` with current form values. Shows inline success/failure. Does NOT save.
- **Save button**: Calls `PUT /api/settings/llm`. On success, shows toast/alert and updates the SystemStatus indicator. On failure, shows error inline.
- **Status line**: After test or save, shows connection result with color (green=ok, red=down, gray=unconfigured)

## Backend Design

### New Database Table

```sql
CREATE TABLE llm_settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
```

Keys: `base_url`, `model`, `api_key`, `timeout_seconds`

### New Alembic Migration

Add migration to create `llm_settings` table.

### Settings Service (`backend/app/services/settings.py`)

```python
class SettingsService:
    def get_llm_settings(self) -> dict[str, str | float | None]:
        """Return LLM settings from DB, falling back to env/defaults."""
    
    def update_llm_settings(self, settings: dict) -> None:
        """Persist LLM settings to DB. Clears lru_cache on get_settings()."""
    
    def clear_cache(self) -> None:
        """Invalidate the settings cache."""
```

### Cache Invalidation

`get_settings()` in `config.py` is `@lru_cache`. After updating settings in DB, call `get_settings.cache_clear()`. The LLM service reads from `get_settings()` on each call, so cache clear is sufficient — no restart needed.

### API Endpoints (`backend/app/api/settings.py`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/settings/llm` | Return current LLM settings (API key masked) |
| `PUT` | `/api/v1/settings/llm` | Update LLM settings, validate, clear cache |
| `POST` | `/api/v1/settings/llm/test` | Test connection with provided settings (no save) |

#### GET Response

```json
{
  "provider": "openai",
  "base_url": "https://api.openai.com/v1",
  "model": "gpt-4o-mini",
  "api_key_masked": "sk-...abc",
  "timeout_seconds": 120.0
}
```

If no API key is set, `api_key_masked` is `null`.

#### PUT Request

```json
{
  "base_url": "http://localhost:11434/v1",
  "model": "llama3.2",
  "api_key": "",
  "timeout_seconds": 120.0
}
```

Validation:
- `base_url` must be a valid HTTP/HTTPS URL
- `model` must be non-empty
- `timeout_seconds` must be between 1 and 600
- `api_key` can be empty (for local servers)

After saving, the endpoint runs `check_connection()` and returns the result.

#### POST Test Request

Same body as PUT. Runs `check_connection()` with the provided settings without persisting. Returns:

```json
{
  "status": "ok",
  "message": "Connection successful"
}
```

or

```json
{
  "status": "down",
  "message": "Connection failed: <error detail>"
}
```

### LLM Service Refactor

The `llm.py` service currently reads settings from `get_settings()` at module level. Refactor to read settings per-call (or use a wrapper that checks DB first). The cleanest approach:

1. Add a `get_effective_settings()` function in `settings.py` that merges DB + env + defaults
2. Replace direct `get_settings()` calls in `llm.py` with `get_effective_settings()`
3. Keep `get_settings()` for non-LLM settings (database, media, etc.)

## Frontend Design

### New Files

| File | Purpose |
|---|---|
| `frontend/app/settings/page.tsx` | Settings page component |
| `frontend/components/settings/llm-settings-form.tsx` | The form component |

### Modified Files

| File | Change |
|---|---|
| `frontend/components/sidebar.tsx` | Add Settings nav item |
| `frontend/lib/api.ts` | Add `getLlmSettings()`, `updateLlmSettings()`, `testLlmConnection()` |

### API Client Additions

```typescript
export interface LlmSettings {
  provider: string;
  base_url: string;
  model: string;
  api_key_masked: string | null;
  timeout_seconds: number;
}

export interface LlmTestResult {
  status: "ok" | "down" | "unconfigured";
  message: string;
}

export async function getLlmSettings(): Promise<LlmSettings> { ... }
export async function updateLlmSettings(settings: { ... }): Promise<LlmTestResult> { ... }
export async function testLlmConnection(settings: { ... }): Promise<LlmTestResult> { ... }
```

### Form State Management

Follow existing patterns — raw `useState`, no form library:

```typescript
const [provider, setProvider] = useState("openai");
const [baseUrl, setBaseUrl] = useState("");
const [model, setModel] = useState("");
const [apiKey, setApiKey] = useState("");
const [timeout, setTimeout] = useState(120);
const [showApiKey, setShowApiKey] = useState(false);
const [testing, setTesting] = useState(false);
const [saving, setSaving] = useState(false);
const [testResult, setTestResult] = useState<LlmTestResult | null>(null);
const [error, setError] = useState<string | null>(null);
```

### Provider Preset Handler

```typescript
const PRESETS: Record<string, { baseUrl: string; model: string; needsKey: boolean }> = {
  openai:     { baseUrl: "https://api.openai.com/v1",          model: "gpt-4o-mini",   needsKey: true },
  ollama:     { baseUrl: "http://localhost:11434/v1",           model: "llama3.2",      needsKey: false },
  lmstudio:   { baseUrl: "http://localhost:1234/v1",            model: "local-model",   needsKey: false },
  openrouter: { baseUrl: "https://openrouter.ai/api/v1",        model: "openai/gpt-4o-mini", needsKey: true },
  custom:     { baseUrl: "",                                    model: "",              needsKey: false },
};

function handleProviderChange(provider: string) {
  const preset = PRESETS[provider];
  setBaseUrl(preset.baseUrl);
  setModel(preset.model);
}
```

### Page Load

On mount, call `getLlmSettings()` to populate the form with current values. Determine which preset matches the current `base_url` and set the provider dropdown accordingly (or "custom" if no match).

## Security Considerations

- **API key in transit**: Sent over localhost only (same as all API calls). Document that remote deployment should use HTTPS.
- **API key at rest**: Currently stored as plaintext in SQLite. This is acceptable for a local-first tool but should be documented as a known limitation. Future work: encrypt with Fernet, key derived from machine-specific secret.
- **API key masking**: GET endpoint returns masked key (`sk-...abc`). The form never receives the full key — if the user wants to change it, they type a new one.
- **No logging**: API keys must never appear in logs. The existing `llm.py` already follows this.

## Testing Strategy

### Backend Tests (`backend/tests/test_settings.py`)

- `test_get_llm_settings_default` — returns env defaults when no DB override
- `test_get_llm_settings_db_override` — DB values take precedence over env
- `test_update_llm_settings` — persists to DB, clears cache
- `test_update_llm_settings_invalid_url` — rejects malformed URL
- `test_update_llm_settings_invalid_timeout` — rejects out-of-range timeout
- `test_test_connection_ok` — returns ok when LLM reachable
- `test_test_connection_down` — returns down when LLM unreachable
- `test_test_connection_unconfigured` — returns unconfigured when no base URL
- `test_api_key_masked` — GET never returns full API key
- `test_cache_cleared_on_update` — get_settings() returns new values after update

### Frontend Tests (`frontend/app/settings/page.test.tsx`)

- Renders form with current settings
- Provider preset auto-fills base URL and model
- Test button shows success/failure
- Save button persists and shows result
- API key field toggles visibility
- Form validation (empty model, invalid URL)

## Migration Path

1. Deploy backend with new table + endpoints (no frontend changes yet)
2. Deploy frontend with settings page
3. Existing users see no change — settings fall back to `.env` as before
4. New users can configure via UI

## Future Work (Out of Scope)

- Encrypt API key at rest (Fernet)
- Per-model configuration (different models for different tasks)
- Settings export/import
- Multiple named profiles (e.g., "Work OpenAI", "Home Ollama")
- Connection history / latency tracking
