"""User supplied passage reviews, kept separate from automated bibliographic checks."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.references import normalize_doi


class EvidenceNote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: str = Field(min_length=1, max_length=10000)
    doi: str
    source_passage: str = Field(min_length=1, max_length=20000)
    excerpt: str = Field(min_length=1, max_length=3000)
    locator: str = Field(min_length=1, max_length=1000)
    assessment: Literal["supports", "contradicts", "uncertain"]
    provenance: Literal["user_supplied_not_independently_verified"] = (
        "user_supplied_not_independently_verified"
    )
    reviewed_at: datetime

    @field_validator("doi")
    @classmethod
    def valid_doi(cls, value: str) -> str:
        return normalize_doi(value)

    @field_validator("claim", "source_passage", "excerpt", "locator")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Evidence fields must contain text.")
        return value

    @model_validator(mode="after")
    def excerpt_is_in_passage(self) -> "EvidenceNote":
        if self.excerpt not in self.source_passage:
            raise ValueError("The exact excerpt must occur in the supplied source passage.")
        return self
