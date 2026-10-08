import asyncio
import logging
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import llm
from app.services.settings import get_llm_settings, reset_llm_settings, update_llm_settings

logger = logging.getLogger(__name__)

router = APIRouter()


class LlmSettingsResponse(BaseModel):
    provider: str
    base_url: str
    model: str
    api_key_masked: str | None
    timeout_seconds: float


class LlmUpdateRequest(BaseModel):
    base_url: str = ""
    model: str = Field(..., min_length=1)
    api_key: str = ""
    timeout_seconds: float = Field(..., ge=1, le=600)


class LlmTestResponse(BaseModel):
    status: str
    message: str


@router.get("/settings/llm", response_model=LlmSettingsResponse)
async def get_settings() -> LlmSettingsResponse:
    return get_llm_settings()


@router.put("/settings/llm", response_model=LlmTestResponse)
async def update_settings(request: LlmUpdateRequest) -> LlmTestResponse:
    _validate_base_url(request.base_url)
    update_llm_settings(
        base_url=request.base_url,
        model=request.model,
        api_key=request.api_key,
        timeout_seconds=request.timeout_seconds,
    )
    status = await asyncio.to_thread(llm.check_connection)
    if status == "ok":
        return LlmTestResponse(status="ok", message="Settings saved and connection verified")
    if status == "unconfigured":
        return LlmTestResponse(status="unconfigured", message="Settings saved but LLM is unconfigured")
    return LlmTestResponse(status="down", message="Settings saved but connection test failed")


@router.post("/settings/llm/test", response_model=LlmTestResponse)
async def test_settings(request: LlmUpdateRequest) -> LlmTestResponse:
    _validate_base_url(request.base_url)
    if not request.base_url:
        return LlmTestResponse(status="unconfigured", message="LLM is unconfigured")
    try:
        response = await asyncio.to_thread(
            httpx.get,
            f"{request.base_url.rstrip('/')}/models",
            headers=_test_headers(request.api_key),
            timeout=5.0,
        )
    except httpx.RequestError as exc:
        return LlmTestResponse(status="down", message=f"Connection failed: {exc}")
    if response.status_code == 200:
        return LlmTestResponse(status="ok", message="Connection successful")
    return LlmTestResponse(
        status="down",
        message=f"Connection failed with status {response.status_code}",
    )


@router.delete("/settings/llm")
async def reset_settings() -> dict:
    reset_llm_settings()
    return {"message": "LLM settings reset to defaults"}


def _validate_base_url(base_url: str) -> None:
    if not base_url:
        return
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=422, detail="base_url must be a valid HTTP/HTTPS URL")


def _test_headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers
