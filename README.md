# NutriPulse

 NutriPulse is a Streamlit-based food label analyzer that helps users scan, inspect, and compare food products via the Open Food Facts API. It includes nutrition scoring, allergen detection, historical logging, and optional Gemini AI-powered food breakdowns.

## Features

- Search by barcode or product name using Open Food Facts
- Display nutrition facts, ingredient list, allergens, and Nutri-Score
- Analyze product health impact with custom nutrition heuristics
- Generate AI-powered food breakdowns, healthier alternatives, and recipe suggestions via Google Gemini
- Save scanned products to a local food log
- Export food log data as CSV

## Project Structure

- `main.py` - Streamlit app entry point
- `classes/` - core application classes
  - `off_client.py` - Open Food Facts API client
  - `nutrition_analyzer.py` - nutrition scoring and daily percentage logic
  - `meal_generator.py` - Gemini AI prompt builder and response parser
  - `food_log.py` - persistent JSON food log management
  - `food_product.py` - structured product model
  - `exceptions.py` - custom application exceptions
- `data/food_log.json` - saved food log entries
- `requirements.txt` - Python dependencies

## Requirements

- Python 3.11+ recommended
- `streamlit`
- `requests`
- `pandas`
- `python-dotenv`
- Google Gemini client: `google-genai>=0.8.0`

> If `google-genai` fails to install, the project includes an alternative dependency line for `google-generativeai` in `requirements.txt`.

## Installation

1. Clone or download the repository.
2. Create and activate a Python virtual environment.

```bash
python -m venv .venv
.\.venv\Scripts\activate
```

3. Install dependencies.

```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the project root with your Gemini API key.

```bash
GEMINI_API_KEY=your_actual_key_here
```

## Run the App

Start the Streamlit app from the repository root:

```bash
streamlit run main.py
```

Then open the local URL shown in the terminal.

## Usage

- Enter a barcode (EAN-8, UPC-A, or EAN-13) or a product name in the search box.
- If multiple products match, choose the correct one from the results.
- Review nutrition details, ingredients, allergens, and health verdict.
- Click **Generate AI Breakdown** to get Gemini-powered analysis and recipe ideas.
- Add a note and click **Save to Log** to persist the product to `data/food_log.json`.
- Use the **My Food Log** tab to view saved products, download CSV, or clear the log.

## Configuration

- `GEMINI_API_KEY` is required for AI analysis.
- The app stores log entries in `data/food_log.json`.

## Notes

- The app gracefully handles invalid barcodes, missing products, and API connection issues.
- The food log persists across sessions and supports export to CSV via the UI.

## License

This project is provided for educational use as a NCAIR Python advanced Cohort 34 project demo.
