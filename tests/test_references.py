"""Registry identity checks do not imply evidential support."""

import httpx
import pytest

from core.references import ReferenceLookupError, lookup_doi, normalize_doi


@pytest.mark.parametrize("value", ["10.1234/ABC", "doi:10.1234/ABC", "https://doi.org/10.1234/ABC"])
def test_normalization(value: str) -> None:
    assert normalize_doi(value) == "10.1234/abc"


@pytest.mark.parametrize(
    "value",
    ["https://evil.example/10.1234/x", "http://localhost/private", "10.1234/a b", "not-a-doi"],
)
def test_arbitrary_urls_and_invalid_input_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_doi(value)


def test_metadata_found_is_not_claim_support() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.crossref.org"
        return httpx.Response(
            200,
            json={
                "message": {
                    "DOI": "10.1234/abc",
                    "title": ["A test paper"],
                    "author": [{"given": "Ada", "family": "Example"}],
                    "published": {"date-parts": [[2024]]},
                }
            },
        )

    reference = lookup_doi("10.1234/ABC", transport=httpx.MockTransport(handler))
    assert reference.title == "A test paper"
    assert reference.publication_year == 2024
    assert reference.claim_support == "not_assessed"


@pytest.mark.parametrize("code", [404, 429, 500, 302])
def test_errors_do_not_attach_reference(code: int) -> None:
    with pytest.raises(ReferenceLookupError):
        lookup_doi("10.1234/abc", transport=httpx.MockTransport(lambda _: httpx.Response(code)))


def test_mismatched_doi_is_rejected() -> None:
    with pytest.raises(ReferenceLookupError, match="different DOI"):
        lookup_doi(
            "10.1234/abc",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, json={"message": {"DOI": "10.1234/other", "title": ["Wrong paper"]}}
                )
            ),
        )
