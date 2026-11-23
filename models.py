"""
models.py
Data validation schemas for iTunes Music Search API records using Pydantic V2.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class RawTrackModel(BaseModel):
    """
    Validates incoming raw track records from the iTunes Search API.
    Guarantees data integrity, coerces types, and provides sensible defaults
    for missing or irregular API response values.
    """
    trackId: int = Field(..., description="Unique track identifier in Apple Music ecosystem")
    trackName: str = Field(..., min_length=1, description="Official title of the track")
    artistName: str = Field(..., min_length=1, description="Name of the performing artist or group")
    collectionName: Optional[str] = Field(default="Single / Unknown Album", description="Album or EP title")
    primaryGenreName: str = Field(default="Unclassified", description="Primary music genre categorization")
    trackPrice: Optional[float] = Field(default=0.99, description="Purchase price in local currency")
    currency: Optional[str] = Field(default="USD", description="Currency unit code")
    country: Optional[str] = Field(default="USA", description="Territory / Country storefront code")
    trackTimeMillis: Optional[int] = Field(default=0, ge=0, description="Duration in milliseconds")
    releaseDate: str = Field(..., description="ISO 8601 release timestamp string")
    trackExplicitness: Optional[str] = Field(default="notExplicit", description="Content advisory rating")
    isStreamable: Optional[bool] = Field(default=False, description="Streaming rights availability")

    @field_validator("trackPrice", mode="before")
    @classmethod
    def validate_price(cls, v):
        if v is None or v < 0:
            return 0.99
        return float(v)

    @field_validator("collectionName", mode="before")
    @classmethod
    def validate_collection(cls, v):
        if not v or not str(v).strip():
            return "Single / Unknown Album"
        return str(v).strip()

    @field_validator("primaryGenreName", mode="before")
    @classmethod
    def validate_genre(cls, v):
        if not v or not str(v).strip():
            return "Unclassified"
        return str(v).strip()
