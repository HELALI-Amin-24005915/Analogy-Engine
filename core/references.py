"""DOI metadata lookup on a fixed registry, without following user supplied URLs."""

import re
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import quote, unquote, urlsplit

import httpx
from pydantic import BaseModel


class ReferenceMetadata(BaseModel):
    doi: str
    title: str
    authors: list[str]
    publisher: str | None = None
    publication_year: int | None = None
    registry: Literal["Crossref"] = "Crossref"
    retrieved_at: datetime
    status: Literal["metadata_found"] = "metadata_found"
    claim_support: Literal["not_assessed"] = "not_assessed"


class ReferenceLookupError(ValueError):
    """A registry failure that does not mislabel an unavailable service as an invalid DOI."""


def normalize_doi(value: str) -> str:
    """Accept a bare DOI or doi.org URL; reject unrelated URLs and ambiguous input."""
    text = value.strip()
    if text.casefold().startswith("doi:"):
        text = text[4:].strip()
    if "://" in text:
        parsed = urlsplit(text)
        if (
            parsed.scheme not in {"http", "https"}
            or parsed.netloc.casefold() not in {"doi.org", "dx.doi.org"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Enter a DOI or a plain doi.org URL.")
        text = unquote(parsed.path.lstrip("/"))
    if len(text) > 512 or not re.fullmatch(r"10\.\d{4,9}/[^\s]+", text):
        raise ValueError("DOI format expected: 10.xxxx/identifier.")
    return text.casefold()


def lookup_doi(value: str, *, transport: httpx.BaseTransport | None = None) -> ReferenceMetadata:
    """Read bibliographic metadata; this does not assess support for report claims."""
    doi = normalize_doi(value)
    try:
        with httpx.Client(timeout=10.0, follow_redirects=False, transport=transport) as client:
            response = client.get(
                "https://api.crossref.org/works/" + quote(doi, safe=""),
                headers={"User-Agent": "Analogy-Engine/0.1 (research metadata lookup)"},
            )
        if response.status_code == 404:
            raise ReferenceLookupError(
                "No record found in Crossref. Other DOI registries may hold it."
            )
        if response.status_code == 429:
            raise ReferenceLookupError("Crossref request limit reached. Retry later.")
        response.raise_for_status()
        message = response.json()["message"]
        returned_doi = normalize_doi(message["DOI"])
        if returned_doi != doi:
            raise ReferenceLookupError(
                "The registry returned a different DOI; metadata was not attached."
            )
        titles = message.get("title", [])
        if not isinstance(titles, list) or not titles or not isinstance(titles[0], str):
            raise ReferenceLookupError("The registry record has no usable title.")
        authors = [
            " ".join(str(a.get(k, "")) for k in ("given", "family")).strip()
            for a in message.get("author", [])
            if isinstance(a, dict)
        ]
        dates = message.get("published", {}).get("date-parts", [])
        year = dates[0][0] if dates and dates[0] else None
        return ReferenceMetadata(
            doi=doi,
            title=titles[0],
            authors=[a for a in authors if a],
            publisher=message.get("publisher"),
            publication_year=year,
            retrieved_at=datetime.now(timezone.utc),
        )
    except ReferenceLookupError:
        raise
    except httpx.HTTPError:
        raise ReferenceLookupError(
            "Crossref is unavailable or refused the request. No conclusion about this DOI."
        ) from None
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise ReferenceLookupError(
            "Crossref returned unusable metadata. No reference was attached."
        ) from None
