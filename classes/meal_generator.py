"""
classes/meal_generator.py
Calls Google Gemini API (gemini-2.5-flash) to generate AI nutrition analysis.
Enforces strict JSON output to ensure the Streamlit UI parses it flawlessly.
"""
import os
import json
from typing import Optional

# Import the standard Gemini SDK
# import google.generativeai as genai
from google import genai
from google.genai import types
from .food_product import FoodProduct
from .nutrition_analyzer import NutritionAnalyzer
from .exceptions import GeminiAPIError # Make sure this matches your exceptions.py


class MealSuggestionGenerator:
    # 2.5-flash is the fastest, most cost-effective model for the free tier
    MODEL = "gemini-2.5-flash"

    def __init__(self, api_key: Optional[str] = None):
        """Initializes the Gemini client."""
        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise GeminiAPIError(
                "GEMINI_API_KEY not set. Add it to your .env file. "
                "Get a free key at: https://aistudio.google.com/app/apikey"
            )
        self.client = genai.Client(api_key=key)
        self.analyzer = NutritionAnalyzer()

    def generate_analysis(self, product: FoodProduct) -> dict:
        """Sends the prompt to Gemini and parses the JSON response."""
        prompt = self._build_prompt(product)
        
        try:
            # We enforce JSON mode here so Gemini doesn't return markdown text
            response = self.client.models.generate_content(
                model = self.MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.3, # Low temperature keeps it factual and structured
                )
            )
            data = json.loads(response.text)
            
        except json.JSONDecodeError as e:
            raise GeminiAPIError(f"Gemini returned invalid JSON: {e}")
        except Exception as e:
            raise GeminiAPIError(f"Gemini API error: {e}")

        # Normalize alternatives — AI sometimes returns a string instead of a list
        raw_alts = data.get("alternatives_list", data.get("alternatives", []))
        if isinstance(raw_alts, str):
            alts = [{"name": "See note", "reason": raw_alts, "ingredients": ""}]
        elif isinstance(raw_alts, list):
            alts = []
            for item in raw_alts:
                if isinstance(item, dict):
                    alts.append({
                        "name": item.get("name", "Alternative"), 
                        "reason": item.get("reason", ""), 
                        "ingredients": item.get("ingredients", "")
                    })
                elif isinstance(item, str):
                    alts.append({"name": item, "reason": "", "ingredients": ""})
        else:
            alts = []

        return {
            "explanation":       data.get("explanation",     "No explanation provided."),
            "health_concerns":   data.get("health_concerns", "No health concerns flagged."),
            "allergen_notes":    data.get("allergen_notes",  "No allergen notes."),
            "alternatives_list": alts,
            "recipe":            data.get("recipe",          "No recipe provided."),
        }

    # Units for each nutrient key (Open Food Facts *_100g values)
    NUTRIENT_UNITS = {
        "energy_kcal": "kcal",
        "energy_kj": "kJ",
        "energy": "kJ",          # OFF's plain "energy" field is in kJ
    }
    NUTRIENT_LABELS = {
        "energy_kcal": "Energy",
        "energy_kj": "Energy",
        "saturated_fat": "Saturated Fat",
    }

    def _build_prompt(self, product: FoodProduct) -> str:
        """Builds the strict instructions for the AI."""
        flags = self.analyzer.analyze(product)
        daily = self.analyzer.get_daily_percent(product)
        
        nutrient_lines = []
        for key, flag in flags.items():
            if flag["value"] is not None:
                pct   = daily.get(key, "?")
                label = self.NUTRIENT_LABELS.get(key, key.replace("_", " ").title())
                unit  = self.NUTRIENT_UNITS.get(key, "g")   # default: grams
                level = flag["level"].upper()
                nutrient_lines.append(
                    f"  - {label}: {flag['value']} {unit} ({level} - {pct}% of daily intake)"
                )
        
        nutrients_str   = "\n".join(nutrient_lines) or "  No nutrient data available"
        ingredients_str = ", ".join(product.ingredients[:20]) if product.ingredients else "Not listed"
        allergens_str = ", ".join(product.allergens) if product.allergens else "None listed in the database"

        return f"""Analyze this food product. You are a helpful nutritionist.
Respond in STRICT JSON format. Do not use markdown blocks.

PRODUCT: {product.name}
BRAND: {product.brands or 'Unknown'}
INGREDIENTS (first 20): {ingredients_str}
NUTRITION PER 100g:
{nutrients_str}
ALLERGENS: {allergens_str}

Return EXACTLY this JSON structure:
{{
  "explanation": "3 simple sentences about what this product is and its health impact.",
  "health_concerns": "Specific concerns with numbers. Write 'None flagged' if all fine.",
  "allergen_notes": "Explain each allergen and who should avoid the product.",
  "alternatives_list": [
    {{"name": "Alternative 1 Name", "reason": "One sentence why healthier.", "ingredients": "Key ingredients"}},
    {{"name": "Alternative 2 Name", "reason": "One sentence why healthier.", "ingredients": "Key ingredients"}},
    {{"name": "Alternative 3 Name", "reason": "One sentence why healthier.", "ingredients": "Key ingredients"}}
  ],
  "recipe": "Title: ...\\nIngredients: ...\\n1. Step\\n2. Step\\n3. Step\\n4. Step\\n5. Step"
}}"""