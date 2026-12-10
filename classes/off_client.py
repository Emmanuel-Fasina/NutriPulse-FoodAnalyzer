"""
classes/off_client.py
Client for the Open Food Facts public REST API.
Handles barcode validation, HTTP requests, response parsing,
ingredient text cleaning, and allergen detection.
"""
import re
import requests
from .food_product import FoodProduct
from .exceptions import (
    InvalidBarcodeError, ProductNotFoundError, APIConnectionError, APIHTTPError
)

# ── Compiled regex patterns (compile once for performance) ────────────────────
BARCODE_PATTERN    = re.compile(r"^\d{8}$|^\d{12}$|^\d{13}$")
NUTRIENT_NUM       = re.compile(r"[\d.]+")          # extracts float from "12.5 g"
STRIP_PARENS       = re.compile(r"\([^)]*\)")        # removes (E150d) etc.
NORM_WHITESPACE    = re.compile(r"\s+")              # collapses spaces


class OpenFoodFactsClient:
    """Wrapper for the Open Food Facts REST API.

    Usage:
        client = OpenFoodFactsClient()
        product = client.fetch_by_barcode('5449000000996')
        results = client.fetch_by_name('Nutella')
    """

    BASE_URL   = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
    SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"

    # Request only the fields we need — keeps response payload small
    PRODUCT_FIELDS = (
        "code,product_name,brands,ingredients_text,nutriments,"
        "allergens_tags,image_url,nutriscore_grade,quantity,categories"
    )

    # Known allergens for text-scan fallback
    # COMMON_ALLERGENS = [
    #     "milk", "dairy", "lactose", "egg", "eggs", "wheat", "gluten",
    #     "soy", "soya", "peanut", "peanuts", "almond", "almonds",
    #     "cashew", "walnut", "walnuts", "hazelnut", "hazelnuts",
    #     "fish", "shellfish", "shrimp", "crab", "lobster", "sesame",
    #     "mustard", "celery", "lupin", "molluscs", "sulphite",
    # ]

    ALLERGEN_TERMS = {
            "Milk": ["milk", "buttermilk", "butter", "cream", "cheese", "whey", "casein",
                     "caseinate", "lactose", "yogurt", "yoghurt", "ghee"],
            "Egg": ["egg", "eggs", "albumin"],
            "Peanuts": ["peanut", "peanuts", "groundnut", "groundnuts", "arachis"],
            "Tree nuts": ["nuts", "almond", "almonds", "hazelnut", "hazelnuts", "walnut",
                          "walnuts", "cashew", "cashews", "pecan", "pecans", "pistachio",
                          "pistachios", "macadamia", "brazil nut", "brazil nuts"],
            "Gluten": ["gluten", "wheat", "barley", "rye", "spelt"],
            "Soy": ["soy", "soya", "soybean", "soybeans"],
            "Fish": ["fish", "anchovy", "anchovies", "cod", "salmon", "tuna"],
            "Shellfish": ["shellfish", "shrimp", "prawn", "prawns", "crab", "lobster"],
            "Sesame": ["sesame", "tahini"],
        }
    
        # Phrases that contain an allergen word but aren't that allergen.
        # The non-allergen word is rewritten and the rest is kept,
        # so "almond milk" still flags Tree nuts and "peanut butter" still flags Peanuts.
    NON_ALLERGEN_PHRASES = [
            (r"\b(coconut|almond|oat|soy|soya|rice|cashew|hemp) (milk|cream)\b", r"\1 drink"),
            (r"\b(cocoa|shea|peanut|almond|cashew|apple) butter\b", r"\1 spread"),
            (r"\bcream of tartar\b", "tartaric salt"),
        ]
    
    def __init__(self, timeout: int = 10):
        """
        Args:
            timeout: seconds before aborting an HTTP request
        """
        self.timeout = timeout
        # Session reuses TCP connections — faster for multiple calls
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "FoodLabelAnalyzer/1.0 (student educational project)"
        })

    # ── PUBLIC METHODS ────────────────────────────────────────────────────────

    def validate_barcode(self, barcode: str) -> str:
        """Validate barcode format with regex.

        Accepts EAN-8 (8 digits), UPC-A (12 digits), EAN-13 (13 digits).

        Raises:
            InvalidBarcodeError: if pattern doesn't match
        """
        clean = barcode.strip()
        if not BARCODE_PATTERN.match(clean):
            raise InvalidBarcodeError(
                f"'{barcode}' is not a valid barcode. "
                f"Expected 8, 12, or 13 digits (EAN-8, UPC-A, or EAN-13)."
            )
        return clean

    def fetch_by_barcode(self, barcode: str) -> FoodProduct:
        """Fetch a single product by its barcode.

        Raises:
            InvalidBarcodeError   – bad barcode format
            ProductNotFoundError  – not in OFF database
            APIConnectionError    – network / HTTP failure
        """
        # Step 1: validate before any network call
        clean = self.validate_barcode(barcode)

        # Step 2: HTTP GET
        url = self.BASE_URL.format(barcode=clean)
        try:
            resp = self.session.get(url, timeout=self.timeout)
            resp.raise_for_status()
        except requests.ConnectionError:
            raise APIConnectionError("No internet connection. Check your network.")
        except requests.Timeout:
            raise APIConnectionError(f"Timed out after {self.timeout}s. Try again.")
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else "?"
            if status == 429:
                raise APIConnectionError("Too many requests. Wait a moment and try again.")
            if isinstance(status, int) and status >= 500:
                raise APIConnectionError(f"Food database is unavailable right now (HTTP {status}). Try again later.")
            raise APIHTTPError(f"Request was rejected (HTTP {status}).")

        # Step 3: parse JSON and check product was found
        data = resp.json()
        if data.get("status") != 1 or "product" not in data:
            raise ProductNotFoundError(
                f"Barcode '{barcode}' not found in Open Food Facts. "
                "Try the product name search instead."
            )

        return self._parse_product(clean, data["product"])

    def fetch_by_name(self, name: str) -> list:
        """Search Open Food Facts by product name.

        Returns up to 5 matching FoodProduct objects sorted by relevance.

        Raises:
            ValueError           – name too short
            ProductNotFoundError – no results
            APIConnectionError   – network failure
        """
        if not name or len(name.strip()) < 2:
            raise ValueError("Product name must be at least 2 characters.")

        params = {
            "search_terms":  name.strip(),
            "search_simple": 1,
            "action":        "process",
            "json":          1,
            "page_size":     6,
            "fields":        self.PRODUCT_FIELDS,
        }

        try:
            resp = self.session.get(self.SEARCH_URL, params=params, timeout=self.timeout)
            resp.raise_for_status()
        except requests.ConnectionError:
            raise APIConnectionError("No internet connection.")
        except requests.Timeout:
            raise APIConnectionError("Search timed out. Try again.")
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else "?"
            if status == 429:
                raise APIConnectionError("Too many requests. Wait a moment and try again.")
            if isinstance(status, int) and status >= 500:
                raise APIConnectionError(f"Food database is unavailable right now (HTTP {status}). Try again later.")
            raise APIHTTPError(f"Request was rejected (HTTP {status}).")

        raw_products = resp.json().get("products", [])
        if not raw_products:
            raise ProductNotFoundError(f"No products found for '{name}'.")

        results = []
        for p in raw_products:
            if p.get("code") and p.get("product_name"):
                results.append(self._parse_product(p["code"], p))

        if not results:
            raise ProductNotFoundError(f"No usable results for '{name}'.")

        return results

    # ── PRIVATE PARSING METHODS ───────────────────────────────────────────────

    def _parse_product(self, barcode: str, raw: dict) -> FoodProduct:
        """Coordinate parsing of all fields from a raw OFF product dict."""
        name = (raw.get("product_name") or "Unknown Product").strip()
        # Only accept real Nutri-Score letters (OFF can send "unknown" etc.)
        grade = (raw.get("nutriscore_grade") or "").upper()
        if grade not in ("A", "B", "C", "D", "E"):
            grade = None
        return FoodProduct(
            barcode     = barcode,
            name        = name,
            ingredients = self._clean_ingredients(raw.get("ingredients_text", "")),
            nutrients   = self._parse_nutrients(raw.get("nutriments", {})),
            allergens   = self._detect_allergens(
                              raw.get("allergens_tags", []),
                              raw.get("ingredients_text", "")
                          ),
            image_url   = raw.get("image_url"),
            brands      = raw.get("brands", ""),
            quantity    = raw.get("quantity", ""),
            categories  = raw.get("categories", ""),
            nutriscore  = grade,
        )

    def _clean_ingredients(self, raw: str) -> list:
        """Clean and split a raw ingredients string into a list.

        Steps:
            1. Remove parenthetical notes: 'Sugar (E150d)' → 'Sugar'
            2. Collapse multiple whitespace into single space
            3. Split on commas or semicolons
            4. Strip and capitalize each ingredient
        """
        if not raw:
            return []
        text = STRIP_PARENS.sub("", raw)             # remove (parens)
        text = NORM_WHITESPACE.sub(" ", text).strip() # normalize spaces
        parts = re.split(r"[,;]\s*", text)            # split on , or ;
        return [
            p.strip().rstrip(".").strip().capitalize()
            for p in parts
            if len(p.strip()) > 1
        ]

    def _parse_nutrients(self, raw: dict) -> dict:
        """Extract standardized nutrient values per 100g.

        Uses regex to handle cases where the API returns a string
        like '12.5 g' instead of a plain float.
        """
        # Map our clean keys → possible OFF field names
        field_map = {
            "energy_kcal":   ["energy-kcal_100g"],
            "fat":           ["fat_100g"],
            "saturated_fat": ["saturated-fat_100g"],
            "carbohydrates": ["carbohydrates_100g"],
            "sugars":        ["sugars_100g"],
            "fiber":         ["fiber_100g"],
            "proteins":      ["proteins_100g"],
            "salt":          ["salt_100g"],
            "sodium":        ["sodium_100g"],
        }

        result = {}
        for our_key, candidates in field_map.items():
            for candidate in candidates:
                val = raw.get(candidate)
                if val is not None:
                    try:
                        number = float(val)                     # normal case: 12.5 or "12.5"
                    except (TypeError, ValueError):
                        match = NUTRIENT_NUM.search(str(val))   # messy case: "12.5 g"
                        number = float(match.group()) if match else None
                    if number is not None:
                        result[our_key] = round(number, 2)
                    break  # found a candidate — stop trying others

        # Fallback: convert kJ → kcal if only kJ available
        if "energy_kcal" not in result:
            kj = raw.get("energy-kj_100g") or raw.get("energy_100g")
            if kj:
                result["energy_kcal"] = round(float(kj) / 4.184, 1)

        return result

    # def _detect_allergens(self, tags: list, ingredients_text: str) -> list:
    #     """Detect allergens from official tags + ingredient text scan.

    #     Strategy:
    #         1. Parse OFF allergen_tags (authoritative)
    #         2. Scan ingredient text for known allergen keywords (fallback)
    #     """
    #     found = set()

    #     # Official tags: ['en:milk', 'en:gluten', ...]
    #     for tag in tags:
    #         clean = tag.replace("en:", "").replace("-", " ").strip()
    #         if clean:
    #             found.add(clean.capitalize())

    #     # Text scan fallback
    #     text_lower = ingredients_text.lower()
    #     for allergen in self.COMMON_ALLERGENS:
    #         if allergen in text_lower and allergen.capitalize() not in found:
    #             found.add(allergen.capitalize())

    #     return sorted(found)
    
    # One compiled pattern per allergen. \b = whole words only, so "eggplant" won't match "egg".
    _ALLERGEN_PATTERNS = {
        name: re.compile(
            r"\b(?:" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")\b"
        )
        for name, terms in ALLERGEN_TERMS.items()
    }

    NO_ALLERGENS_MESSAGE = "None listed in the database. Always check the package."

    def _match_allergens(self, text: str) -> set:
        """Return canonical allergen names whose whole-word terms appear in text."""
        return {name for name, pattern in self._ALLERGEN_PATTERNS.items() if pattern.search(text)}

    def _detect_allergens(self, tags: list, ingredients_text: str) -> list:
        """Detect allergens from official tags + whole-word ingredient text scan.

        Strategy:
            1. Parse OFF allergen_tags (authoritative), normalized to canonical names
            2. Scan ingredient text for whole-word allergen terms (fallback)
        """
        found = set()

        # Official tags: ['en:milk', 'en:peanuts', 'fr:lait', ...]
        for tag in tags or []:
            clean = re.sub(r"^[a-z]{2,3}:", "", tag.lower()).replace("-", " ").strip()
            if not clean:
                continue
            matches = self._match_allergens(clean)
            # Unknown tags are kept as-is rather than silently dropped
            found |= matches if matches else {clean.capitalize()}

        # Text scan fallback
        text = (ingredients_text or "").lower()
        for pattern, replacement in self.NON_ALLERGEN_PHRASES:
            text = re.sub(pattern, replacement, text)
        found |= self._match_allergens(text)

        return sorted(found)