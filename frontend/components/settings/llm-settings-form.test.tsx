import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { LlmSettingsForm } from "./llm-settings-form";

const mockGetLlmSettings = vi.fn();
const mockTestLlmConnection = vi.fn();
const mockUpdateLlmSettings = vi.fn();

vi.mock("@/lib/api", () => ({
  getLlmSettings: () => mockGetLlmSettings(),
  testLlmConnection: (input: unknown) => mockTestLlmConnection(input),
  updateLlmSettings: (input: unknown) => mockUpdateLlmSettings(input),
}));

const defaultSettings = {
  provider: "openai",
  base_url: "https://api.openai.com/v1",
  model: "gpt-4o-mini",
  api_key_masked: "sk-...abc",
  timeout_seconds: 120,
};

beforeEach(() => {
  vi.clearAllMocks();
  mockGetLlmSettings.mockResolvedValue(defaultSettings);
  mockTestLlmConnection.mockResolvedValue({ status: "ok", message: "Connection successful" });
  mockUpdateLlmSettings.mockResolvedValue({ status: "ok", message: "Settings saved" });
});

describe("LlmSettingsForm", () => {
  it("loads and displays current settings", async () => {
    render(<LlmSettingsForm />);
    expect(await screen.findByText("LLM Provider")).toBeInTheDocument();
    expect(screen.getByDisplayValue("https://api.openai.com/v1")).toBeInTheDocument();
    expect(screen.getByDisplayValue("gpt-4o-mini")).toBeInTheDocument();
  });

  it("auto-fills base URL and model when provider preset is selected", async () => {
    const user = userEvent.setup();
    render(<LlmSettingsForm />);
    await screen.findByText("LLM Provider");

    await user.selectOptions(screen.getByLabelText("Provider"), "ollama");
    expect(screen.getByDisplayValue("http://localhost:11434/v1")).toBeInTheDocument();
    expect(screen.getByDisplayValue("llama3.2")).toBeInTheDocument();
  });

  it("shows test result after clicking Test Connection", async () => {
    const user = userEvent.setup();
    render(<LlmSettingsForm />);
    await screen.findByText("LLM Provider");

    await user.click(screen.getByText("Test Connection"));
    expect(await screen.findByText("Connection successful")).toBeInTheDocument();
  });

  it("shows error when test connection fails", async () => {
    const user = userEvent.setup();
    mockTestLlmConnection.mockResolvedValue({ status: "down", message: "Connection failed" });
    render(<LlmSettingsForm />);
    await screen.findByText("LLM Provider");

    await user.click(screen.getByText("Test Connection"));
    expect(await screen.findByText("Connection failed")).toBeInTheDocument();
  });

  it("calls updateLlmSettings when Save is clicked", async () => {
    const user = userEvent.setup();
    render(<LlmSettingsForm />);
    await screen.findByText("LLM Provider");

    await user.click(screen.getByText("Save"));
    expect(mockUpdateLlmSettings).toHaveBeenCalledWith(
      expect.objectContaining({
        base_url: "https://api.openai.com/v1",
        model: "gpt-4o-mini",
      })
    );
  });

  it("toggles API key visibility", async () => {
    const user = userEvent.setup();
    render(<LlmSettingsForm />);
    await screen.findByText("LLM Provider");

    const toggle = screen.getByRole("button", { name: "" });
    await user.click(toggle);
    const input = screen.getByPlaceholderText(/required|empty/i) as HTMLInputElement;
    expect(input.type).toBe("text");
  });

  it("shows error when save fails", async () => {
    const user = userEvent.setup();
    mockUpdateLlmSettings.mockRejectedValue(new Error("Save failed"));
    render(<LlmSettingsForm />);
    await screen.findByText("LLM Provider");

    await user.click(screen.getByText("Save"));
    expect(await screen.findByText("Save failed")).toBeInTheDocument();
  });
});
