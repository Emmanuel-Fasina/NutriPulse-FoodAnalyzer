"""
classes/nutrition_analyzer.py
Analyzes nutrient values and produces traffic-light flags
based on UK FSA / WHO thresholds per 100g.
"""
import re
from .exceptions import IncompleteDataError
from .food_product import FoodProduct

NUTRIENT_REGEX = re.compile(r"[\d.]+")  # extracts number from "12.5 g"


class NutritionAnalyzer:
    """Classifies nutrient levels and generates health flags.

    Traffic light system per 100g (UK Food Standards Agency):
        GREEN  = LOW    (good)
        AMBER  = MEDIUM (moderate)
        RED    = HIGH   (concern)

    Usage:
        analyzer = NutritionAnalyzer()
        flags = analyzer.analyze(product)
        verdict = analyzer.get_summary_verdict(product)
    """

    # Thresholds per 100g
    THRESHOLDS = {
        "fat":           {"low": 3.0,  "high": 17.5},
        "saturated_fat": {"low": 1.5,  "high": 5.0},
        "sugars":        {"low": 5.0,  "high": 22.5},
        "salt":          {"low": 0.3,  "high": 1.5},
        "sodium":        {"low": 0.1,  "high": 0.6},
        "energy_kcal":   {"low": 40,   "high": 450},
    }

    VERDICT_NUTRIENTS = ("fat", "saturated_fat", "sugars", "salt")
    # EU Nutrient Reference Values (daily recommended intake)
    DAILY_REFERENCE = {
        "energy_kcal":   2000,
        "fat":           70,
        "saturated_fat": 20,
        "sugars":        90,
        "carbohydrates": 260,
        "fiber":         30,
        "proteins":      50,
        "salt":          6,
    }

    def analyze(self, product: FoodProduct) -> dict:
        """Produce a traffic-light dict for every nutrient.

        Returns:
            dict mapping nutrient name to:
                {
                  'value': float | None,
                  'level': 'low' | 'medium' | 'high' | 'unknown',
                  'color': 'green' | 'amber' | 'red' | 'gray'
                }
        """
        # Testing on my own with no help from CLAUDE
        if not product.is_complete():
            raise IncompleteDataError("Product data is incomplete. Cannot analyze nutrients.")
        
        n = product.nutrients
        flags = {}

        for nutrient, limits in self.THRESHOLDS.items():
            val = n.get(nutrient)

            if val is None:
                flags[nutrient] = {"value": None, "level": "unknown", "color": "gray"}
            elif val <= limits["low"]:
                flags[nutrient] = {"value": val, "level": "low",    "color": "green"}
            elif val <= limits["high"]:
                flags[nutrient] = {"value": val, "level": "medium", "color": "amber"}
            else:
                flags[nutrient] = {"value": val, "level": "high",   "color": "red"}

        return flags

    def get_daily_percent(self, product: FoodProduct) -> dict:
        """Calculate % of daily recommended intake per 100g.

        Returns:
            dict e.g. {'sugars': 14.5, 'fat': 22.0, ...}
        """
        result = {}
        for nutrient, daily_val in self.DAILY_REFERENCE.items():
            val = product.nutrients.get(nutrient)
            if val is not None and daily_val > 0:
                result[nutrient] = round((val / daily_val) * 100, 1)
        return result

    def get_summary_verdict(self, product: FoodProduct) -> str:
        """Overall health verdict based on flag counts.

        Returns:
            'good'     – 0 high flags, ≥3 low flags
            'moderate' – 1–2 high flags
            'poor'     – 3+ high flags
        """
        # flags = self.analyze(product)
        flags = {k: v for k, v in self.analyze(product).items() if k in self.VERDICT_NUTRIENTS}
        high  = sum(1 for f in flags.values() if f["level"] == "high")
        low   = sum(1 for f in flags.values() if f["level"] == "low")

        if high >= 3:
            return "poor"
        elif high >= 1:
            return "moderate"
        elif low >= 3:
            return "good"
        return "moderate"

    def get_concerns(self, product: FoodProduct) -> list:
        """Return list of nutrients flagged as HIGH.

        Returns:
            List of nutrient name strings e.g. ['sugars', 'fat']
        """
        # flags = self.analyze(product)
        flags = {k: v for k, v in self.analyze(product).items() if k in self.VERDICT_NUTRIENTS}
        return [k for k, v in flags.items() if v["level"] == "high"]

    @staticmethod
    def extract_number(text: str):
        """Extract a float from a string like '12.5 g' or '350 kcal'.

        Returns:
            float if a number is found, else None
        """
        if text is None or text == "":
            return None

        # Try a direct conversion first: handles real numbers and scientific notation
        try:
            return float(text)
        except (TypeError, ValueError):
            pass

        # Fall back to the regex for values with units or extra text
        match = NUTRIENT_REGEX.search(str(text).replace(",", ""))
        return float(match.group()) if match else None
