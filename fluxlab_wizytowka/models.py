"""Modele danych dla audytu Wizytowki Google."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Business:
    """Pojedyncza firma z local-packu Map Google (Wizytowka)."""

    name: str
    category: str = ""
    rating: float = 0.0  # srednia ocen 0-5
    reviews: int = 0  # liczba opinii
    has_photos: bool = False
    has_posts: bool = False  # czy publikuje Posty (aktualnosci)
    responds_to_reviews: bool = False  # czy odpowiada na opinie
    website: bool = False
    phone: bool = False
    address: str = ""
    is_client: bool = False  # czy to firma naszego klienta

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Business":
        allowed = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in data.items() if k in allowed}
        return cls(**clean)


@dataclass
class Dataset:
    """Zestaw wynikow local-packu dla jednej frazy + miasta."""

    query: str
    city: str
    source: str  # "live" albo "PRZYKLAD" / "json"
    businesses: list[Business] = field(default_factory=list)

    @property
    def client(self) -> Business | None:
        for b in self.businesses:
            if b.is_client:
                return b
        return None

    @property
    def competitors(self) -> list[Business]:
        return [b for b in self.businesses if not b.is_client]
