"""
classes/food_product.py
Core data model. Uses @dataclass to auto-generate __init__, __repr__, __eq__.
Every other class communicates through FoodProduct objects.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class FoodProduct:
    """Represents a single food product with all its scraped data.

    Attributes:
        barcode      : EAN-8, UPC-A, or EAN-13 barcode string
        name         : Product display name
        ingredients  : Cleaned list of ingredient strings
        nutrients    : Dict of nutrient values per 100g
                       e.g. {'sugars': 10.6, 'fat': 0.0, ...}
        allergens    : List of detected allergen strings
        image_url    : Product photo URL from Open Food Facts
        brands       : Brand name string
        quantity     : Package size e.g. '330ml'
        categories   : Comma-separated category tags
        nutriscore   : Nutri-Score grade A–E or None
    """

    # ── Required ──────────────────────────────────────────────────────────────
    barcode: str
    name: str

    # ── Optional with sensible defaults ───────────────────────────────────────
    ingredients: list[str]     = field(default_factory=list)
    nutrients:   dict          = field(default_factory=dict)
    allergens:   list[str]     = field(default_factory=list)
    image_url:   Optional[str] = None
    brands:      Optional[str] = None
    quantity:    Optional[str] = None
    categories:  Optional[str] = None
    nutriscore:  Optional[str] = None

    # ── String representation ──────────────────────────────────────────────────
    def __str__(self) -> str:
        brand = f" by {self.brands}" if self.brands else ""
        return f"{self.name}{brand} [{self.barcode}]"

    # ── Serialization ──────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        """Convert to plain dict for JSON serialization.
        dataclasses.asdict() recursively handles nested dicts/lists.
        """
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "FoodProduct":
        """Create a FoodProduct from a plain dict.
        Filters to only known fields to avoid TypeError on extra keys
        (e.g. 'logged_at' added by FoodLog).
        """
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)

    # ── Utility helpers ────────────────────────────────────────────────────────
    def get_nutrient(self, key: str, default=None):
        """Safely get a nutrient value, returning default if missing.

        Preferred over self.nutrients[key] to avoid KeyError.
        Example:
            sugar = product.get_nutrient('sugars', 0.0)
        """
        return self.nutrients.get(key, default)

    def has_allergen(self, allergen: str) -> bool:
        """Case-insensitive check for a specific allergen.

        Example:
            if product.has_allergen('gluten'):
                st.error('Contains gluten!')
        """
        return any(allergen.lower() in a.lower() for a in self.allergens)

    def is_complete(self) -> bool:
        """Returns True if the product has enough data to analyze.
        A product with no name AND no nutrients is too incomplete.
        """
        return bool(self.name and self.name != "Unknown Product"
                    and (self.nutrients or self.ingredients))
