"""
classes/food_log.py
Persists scanned food products to a local JSON file.
Supports loading, saving, CSV export, and safe error recovery.
"""
import json
import shutil
from datetime import datetime
from pathlib import Path
import pandas as pd
from .food_product import FoodProduct

DEFAULT_LOG_PATH = Path(__file__).resolve().parent / "data" / "food_log.json"
class FoodLog:
    """Manages persistent storage of scanned food products.

    Products are saved as a JSON array. Each entry is a
    FoodProduct dict with 'logged_at' timestamp and 'notes'.

    Usage:
        log = FoodLog()                   # auto-loads existing entries
        log.add_entry(product, "Breakfast")
        history = log.get_history()       # newest first
        log.to_csv('my_log.csv')
    """
    
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_LOG_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.entries: list = []
        self.load()

    # ── LOADING AND SAVING ────────────────────────────────────────────────────

    def load(self) -> None:
        """Load entries from JSON. Handles 3 scenarios:
            1. File doesn't exist (first run) → start empty, no error
            2. File is corrupted (JSONDecodeError) → backup + reset
            3. File exists and valid → load entries list
        """
        if not self.path.exists():
            self.entries = []
            return

        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Guard: must be a list, not a dict or other type
                self.entries = data if isinstance(data, list) else []

        except json.JSONDecodeError:
            # File corrupted — back it up so user doesn't fully lose it
            backup = self.path.with_suffix(".backup.json")
            shutil.copy(self.path, backup)
            self.entries = []

        except PermissionError as e:
            raise IOError(f"Cannot read food log: {e}")

    def save(self) -> None:
        """Write all entries to the JSON file.

        Creates the data/ directory if it doesn't exist.
        Raises IOError on permission error or disk full.
        """
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(
                    self.entries, f,
                    indent=2,
                    ensure_ascii=False   # preserve Unicode characters
                )
        except PermissionError as e:
            raise IOError(f"Cannot save — permission denied: {e}")
        except OSError as e:
            raise IOError(f"Disk error when saving: {e}")

    # ── ENTRY MANAGEMENT ──────────────────────────────────────────────────────

    def add_entry(self, product: FoodProduct, notes: str = "") -> None:
        """Append a product to the log and immediately save.

        Adds 'logged_at' ISO timestamp and user notes to the dict.
        """
        entry = product.to_dict()
        entry["logged_at"] = datetime.now().isoformat()
        entry["notes"]     = notes
        self.entries.append(entry)
        self.save()

    def get_history(self) -> list:
        """Return all entries, newest first."""
        return list(reversed(self.entries))

    def find_by_barcode(self, barcode: str) -> list:
        """Return all log entries for a specific barcode."""
        return [e for e in self.entries if e.get("barcode") == barcode]

    def clear(self) -> None:
        """Delete all entries and save the empty log."""
        self.entries = []
        self.save()

    # ── EXPORT ────────────────────────────────────────────────────────────────

    def to_dataframe(self) -> pd.DataFrame:
        """Convert entries to a flat Pandas DataFrame.

        Nutrients are flattened: {'sugars': 10.6} → column 'nutrient_sugars'.
        This makes the table easy to display and filter in Streamlit.
        """
        if not self.entries:
            return pd.DataFrame()

        flat_rows = []
        for entry in self.entries:
            row = {
                "logged_at":  entry.get("logged_at", ""),
                "name":       entry.get("name", ""),
                "barcode":    entry.get("barcode", ""),
                "brands":     entry.get("brands", ""),
                "quantity":   entry.get("quantity", ""),
                "nutriscore": entry.get("nutriscore", ""),
                "notes":      entry.get("notes", ""),
            }
            for k, v in entry.get("nutrients", {}).items():
                row[f"nutrient_{k}"] = v
            flat_rows.append(row)

        return pd.DataFrame(flat_rows)

    def to_csv(self, output_path: str = "data/food_log.csv") -> str:
        """Export the log to a CSV file.

        Returns:
            The path the CSV was written to
        Raises:
            ValueError: log is empty
        """
        df = self.to_dataframe()
        if df.empty:
            raise ValueError("Nothing to export — food log is empty.")
        df.to_csv(output_path, index=False, encoding="utf-8")
        return output_path

    # ── DUNDER HELPERS ────────────────────────────────────────────────────────

    def __len__(self) -> int:
        return len(self.entries)

    def __repr__(self) -> str:
        return f"FoodLog(entries={len(self.entries)}, path={self.path})"

    def __contains__(self, barcode: str) -> bool:
        """Support: '5449000000996' in log"""
        return any(e.get("barcode") == barcode for e in self.entries)
