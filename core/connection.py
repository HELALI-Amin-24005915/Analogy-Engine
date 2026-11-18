"""Small, bounded probe for the configured chat protocol; never expose credentials."""

from typing import Any

import anthropic
from openai import APIConnectionError, APIStatusError, APITimeoutError, AzureOpenAI, OpenAI


class ConnectionCheckError(RuntimeError):
    """A connection failure safe to display without raw provider responses."""


def check_connection(llm_config: dict[str, Any]) -> str:
    """Send a minimal chat request, verifying inference rather than just model listing.

    This consumes a small request. Success proves chat connectivity only, not
    scientific quality, JSON support, or availability of tools.
    """
    entry = llm_config["config_list"][0]
    if entry.get("api_type") == "anthropic":
        return _check_anthropic(entry)
    client: OpenAI
    if entry.get("api_type") == "azure":
        client = AzureOpenAI(
            api_key=entry["api_key"],
            azure_endpoint=entry["base_url"],
            api_version=entry["api_version"],
            timeout=15.0,
            max_retries=0,
        )
    else:
        client = OpenAI(
            api_key=entry["api_key"],
            base_url=entry["base_url"],
            timeout=15.0,
            max_retries=0,
        )
    try:
        with client:
            response = client.chat.completions.create(
                model=entry["model"],
                messages=[{"role": "user", "content": "Reply with OK."}],
            )
        if not response.choices or not response.choices[0].message.content:
            raise ConnectionCheckError(
                "The server returned no chat text. Check model capabilities."
            )
    except APITimeoutError:
        raise ConnectionCheckError("The model did not respond within 15 seconds.") from None
    except APIConnectionError:
        raise ConnectionCheckError(
            "Cannot reach the server. Check its address and that it is running."
        ) from None
    except APIStatusError as error:
        if error.status_code in {401, 403}:
            message = "Access refused. Check the API key and model permissions."
        elif error.status_code == 404:
            message = "Model or route not found. Check the model name and endpoint URL."
        elif error.status_code == 429:
            message = "Request limit reached. Check quota or retry later."
        else:
            message = f"The provider refused the chat request (HTTP {error.status_code})."
        raise ConnectionCheckError(message) from None
    return "Chat connection verified. Scientific quality and JSON output are not yet evaluated."


def _check_anthropic(entry: dict[str, Any]) -> str:
    try:
        with anthropic.Anthropic(
            api_key=entry["api_key"],
            base_url=entry["base_url"],
            timeout=15.0,
            max_retries=0,
        ) as client:
            response = client.messages.create(
                model=entry["model"],
                max_tokens=32,
                messages=[{"role": "user", "content": "Reply with OK."}],
            )
        if not any(getattr(block, "text", "") for block in response.content):
            raise ConnectionCheckError("The server returned no chat text.")
    except anthropic.APITimeoutError:
        raise ConnectionCheckError("The model did not respond within 15 seconds.") from None
    except anthropic.APIConnectionError:
        raise ConnectionCheckError("Cannot reach the Anthropic-compatible server.") from None
    except anthropic.APIStatusError as error:
        raise ConnectionCheckError(
            f"Anthropic request refused (HTTP {error.status_code}). Check key, model and quota."
        ) from None
    return "Chat connection verified. Scientific quality and JSON output are not yet evaluated."
