"""
Configuration loader with validation.

Uses pydantic-settings to load and validate environment variables.
Supports Azure and OpenAI-compatible remote or local servers.
"""

from functools import lru_cache
from typing import Any
from urllib.parse import urlsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment (e.g. .env)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    LLM_PROVIDER: str = "azure"
    LLM_API_KEY: str | None = None
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = "gpt-4o"

    AZURE_OPENAI_API_KEY: str | None = Field(
        default=None,
        description="Azure OpenAI API key (optional; can be provided via UI in Live mode).",
    )
    AZURE_OPENAI_ENDPOINT: str | None = Field(
        default=None,
        description="Azure OpenAI endpoint URL (optional; can be provided via UI in Live mode).",
    )
    AZURE_OPENAI_DEPLOYMENT_NAME: str = Field(
        default="gpt-4o",
        description="Deployment name for the model.",
    )
    AZURE_OPENAI_API_VERSION: str = Field(
        default="2024-02-15-preview",
        description="API version for Azure OpenAI.",
    )
    LOCAL_DB_PATH: str = "data/analogy-engine.sqlite3"
    MONGODB_URI: str = Field(
        default="",
        description="MongoDB connection string (e.g. mongodb+srv://...).",
    )


@lru_cache(maxsize=1)
def get_config() -> Settings:
    """Load and return validated application settings (singleton)."""
    return Settings()


def build_llm_config() -> dict[str, Any]:
    """
    Build the LLM config dict expected by AutoGen for Azure OpenAI.

    Uses injected settings from get_config(). Requires AZURE_OPENAI_API_KEY
    and AZURE_OPENAI_ENDPOINT to be set in environment.
    """
    settings = get_config()
    if settings.LLM_PROVIDER != "azure":
        return build_llm_config_from_input(
            settings.LLM_API_KEY or "",
            settings.LLM_BASE_URL,
            settings.LLM_MODEL,
            provider=settings.LLM_PROVIDER,
        )
    return build_llm_config_from_input(
        settings.AZURE_OPENAI_API_KEY or "",
        settings.AZURE_OPENAI_ENDPOINT or "",
        settings.AZURE_OPENAI_DEPLOYMENT_NAME,
        settings.AZURE_OPENAI_API_VERSION,
    )


def build_llm_config_from_input(
    api_key: str,
    endpoint: str,
    deployment: str = "gpt-4o",
    api_version: str = "2024-02-15-preview",
    *,
    provider: str = "azure",
) -> dict[str, Any]:
    """
    Build the LLM config dict from user-provided credentials (e.g. sidebar inputs).

    Used in Live mode when the user enters API key and endpoint in the UI.
    """
    key = (api_key or "").strip()
    url = (endpoint or "").strip()
    if provider not in {"azure", "openai", "local", "anthropic", "gemini"}:
        raise ValueError("Unsupported model protocol.")
    if not url:
        url = {
            "anthropic": "https://api.anthropic.com",
            "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
        }.get(provider, "")
    if provider == "local" and not key:
        key = "local-no-key"
    if not key or not url:
        raise ValueError("API key and endpoint are required for Live mode.")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Endpoint must be an HTTP(S) URL.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Endpoint must not contain credentials, query or fragment.")
    if not deployment.strip():
        raise ValueError("Model or deployment is required.")
    if provider == "anthropic":
        return {
            "cache_seed": None,
            "config_list": [
                {
                    "model": deployment.strip(),
                    "api_type": "anthropic",
                    "api_key": key,
                    "base_url": url.rstrip("/"),
                    "max_tokens": 4096,
                }
            ],
        }
    if provider != "azure":
        return {
            "cache_seed": None,
            "config_list": [
                {
                    "model": deployment.strip(),
                    "api_type": "openai",
                    "api_key": key,
                    "base_url": url.rstrip("/") + "/",
                }
            ],
        }
    return {
        "cache_seed": None,
        "config_list": [
            {
                "model": deployment.strip(),
                "api_type": "azure",
                "api_key": key,
                "base_url": url.rstrip("/") + "/",
                "api_version": api_version,
            }
        ],
    }
