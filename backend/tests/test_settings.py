from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.services.settings import (
    get_effective_settings,
    get_llm_settings,
    reset_llm_settings,
    update_llm_settings,
)


@pytest.fixture()
def settings_client(
    client: tuple[TestClient, Path]
) -> tuple[TestClient, Path]:
    return client


def test_get_llm_settings_returns_masked_key(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(api_key="sk-test123456789")
    client, _ = settings_client
    res = client.get("/api/v1/settings/llm")
    assert res.status_code == 200
    body = res.json()
    assert body["api_key_masked"] == "sk-...6789"
    assert "sk-test123456789" not in str(body)


def test_get_llm_settings_null_masked_key_when_empty(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(api_key="")
    client, _ = settings_client
    res = client.get("/api/v1/settings/llm")
    assert res.status_code == 200
    assert res.json()["api_key_masked"] is None


def test_get_llm_settings_detects_openai_provider(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="https://api.openai.com/v1")
    client, _ = settings_client
    res = client.get("/api/v1/settings/llm")
    assert res.json()["provider"] == "openai"


def test_get_llm_settings_detects_ollama_provider(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="http://localhost:11434/v1")
    client, _ = settings_client
    res = client.get("/api/v1/settings/llm")
    assert res.json()["provider"] == "ollama"


def test_get_llm_settings_detects_openrouter_provider(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="https://openrouter.ai/api/v1")
    client, _ = settings_client
    res = client.get("/api/v1/settings/llm")
    assert res.json()["provider"] == "openrouter"


def test_get_llm_settings_detects_custom_provider(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="https://my-llm.example.com/v1")
    client, _ = settings_client
    res = client.get("/api/v1/settings/llm")
    assert res.json()["provider"] == "custom"


def test_update_llm_settings_persists_to_db(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm()
    client, _ = settings_client
    res = client.put(
        "/api/v1/settings/llm",
        json={
            "base_url": "http://localhost:11434/v1",
            "model": "llama3.2",
            "api_key": "",
            "timeout_seconds": 60.0,
        },
    )
    assert res.status_code == 200
    effective = get_effective_settings()
    assert effective["base_url"] == "http://localhost:11434/v1"
    assert effective["model"] == "llama3.2"
    assert effective["timeout_seconds"] == 60.0


def test_update_llm_settings_clears_cache(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    update_llm_settings(
        base_url="http://localhost:11434/v1",
        model="llama3.2",
        api_key="",
        timeout_seconds=30.0,
    )
    effective = get_effective_settings()
    assert effective["base_url"] == "http://localhost:11434/v1"
    assert effective["model"] == "llama3.2"


def test_update_llm_settings_rejects_invalid_url(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm()
    client, _ = settings_client
    res = client.put(
        "/api/v1/settings/llm",
        json={
            "base_url": "not-a-url",
            "model": "test",
            "api_key": "",
            "timeout_seconds": 60.0,
        },
    )
    assert res.status_code == 422


def test_update_llm_settings_rejects_invalid_timeout(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm()
    client, _ = settings_client
    res = client.put(
        "/api/v1/settings/llm",
        json={
            "base_url": "http://localhost:11434/v1",
            "model": "test",
            "api_key": "",
            "timeout_seconds": 0,
        },
    )
    assert res.status_code == 422


def test_update_llm_settings_rejects_empty_model(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm()
    client, _ = settings_client
    res = client.put(
        "/api/v1/settings/llm",
        json={
            "base_url": "http://localhost:11434/v1",
            "model": "",
            "api_key": "",
            "timeout_seconds": 60.0,
        },
    )
    assert res.status_code == 422


def test_test_connection_ok(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm()
    client, _ = settings_client
    res = client.post(
        "/api/v1/settings/llm/test",
        json={
            "base_url": "http://localhost:11434/v1",
            "model": "llama3.2",
            "api_key": "",
            "timeout_seconds": 60.0,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_test_connection_down(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm()
    llm_http.models_status_is(503)
    client, _ = settings_client
    res = client.post(
        "/api/v1/settings/llm/test",
        json={
            "base_url": "http://localhost:11434/v1",
            "model": "llama3.2",
            "api_key": "",
            "timeout_seconds": 60.0,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "down"


def test_test_connection_unconfigured(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="")
    client, _ = settings_client
    res = client.post(
        "/api/v1/settings/llm/test",
        json={
            "base_url": "",
            "model": "test",
            "api_key": "",
            "timeout_seconds": 60.0,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "unconfigured"


def test_reset_llm_settings(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    update_llm_settings(
        base_url="http://localhost:11434/v1",
        model="llama3.2",
        api_key="",
        timeout_seconds=30.0,
    )
    client, _ = settings_client
    res = client.delete("/api/v1/settings/llm")
    assert res.status_code == 200
    effective = get_effective_settings()
    assert effective["base_url"] == "https://api.openai.com/v1"
    assert effective["model"] == "gpt-4o-mini"


def test_effective_settings_db_overrides_env(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    update_llm_settings(
        base_url="http://localhost:11434/v1",
        model="llama3.2",
        api_key="",
        timeout_seconds=30.0,
    )
    effective = get_effective_settings()
    assert effective["base_url"] == "http://localhost:11434/v1"
    assert effective["model"] == "llama3.2"
    assert effective["timeout_seconds"] == 30.0


def test_effective_settings_falls_back_to_env(
    settings_client: tuple[TestClient, Path], configure_llm: Any, llm_http: Any
) -> None:
    configure_llm(
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        api_key="sk-test",
    )
    effective = get_effective_settings()
    assert effective["base_url"] == "https://api.openai.com/v1"
    assert effective["model"] == "gpt-4o-mini"
    assert effective["api_key"] == "sk-test"
