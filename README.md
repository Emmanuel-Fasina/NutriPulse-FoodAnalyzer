# NutriPulse Food Analyzer

A Streamlit-based food label analyzer that scans, inspects, and compares food products using the Open Food Facts API — with nutrition scoring, allergen detection, historical logging, and optional Gemini AI-powered breakdowns.

## Table of Contents
- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Installation](#installation)
- [Run the App](#run-the-app)
- [Usage](#usage)
- [Configuration](#configuration)
- [Notes](#notes)
- [License](#license)

## Overview
NutriPulse lets users search for a food product by barcode or name, pulls its nutrition data from Open Food Facts, and gives a clear health verdict. Optional Gemini AI integration adds deeper food breakdowns, healthier alternative suggestions, and recipe ideas.

## Features
- 🔍 Search by barcode or product name via Open Food Facts
- 📊 View nutrition facts, ingredient list, allergens, and Nutri-Score
- 🧮 Custom nutrition heuristics to assess a product's health impact
- 🤖 AI-powered food breakdowns, healthier alternatives, and recipe suggestions via Google Gemini
- 📝 Save scanned products to a local food log
- 📤 Export food log data as CSV

## Tech Stack
| Component | Technology |
|---|---|
| Language | Python 3.11+ |
| Web App | Streamlit |
| Data Source | Open Food Facts API |
| AI Analysis | Google Gemini (`google-genai`) |
| Data Handling | pandas |

## Project Structure
```
NutriPulse-FoodAnalyzer/
├── main.py                     # Streamlit app entry point
├── classes/
│   ├── off_client.py           # Open Food Facts API client
│   ├── nutrition_analyzer.py   # Nutrition scoring and daily % logic
│   ├── meal_generator.py       # Gemini AI prompt builder and response parser
│   ├── food_log.py             # Persistent JSON food log management
│   ├── food_product.py         # Structured product model
│   └── exceptions.py           # Custom application exceptions
├── data/food_log.json          # Saved food log entries
├── requirements.txt            # Python dependencies
└── README.md                   # Project documentation
```

## Requirements
- Python 3.11+ recommended
- `streamlit`
- `requests`
- `pandas`
- `python-dotenv`
- `google-genai>=0.8.0` (Gemini client)

> If `google-genai` fails to install, `requirements.txt` includes an alternative line for `google-generativeai`.

## Installation
```bash
git clone https://github.com/Emmanuel-Fasina/NutriPulse-FoodAnalyzer.git
cd NutriPulse-FoodAnalyzer

python -m venv .venv
.\.venv\Scripts\activate

pip install -r requirements.txt
```
Create a `.env` file in the project root with your Gemini API key:
```
GEMINI_API_KEY=your_actual_key_here
```

## Run the App
```bash
streamlit run main.py
```
Then open the local URL shown in your terminal.

## Usage
1. Enter a barcode (EAN-8, UPC-A, or EAN-13) or a product name in the search box.
2. If multiple products match, select the correct one from the results.
3. Review nutrition details, ingredients, allergens, and the health verdict.
4. Click **Generate AI Breakdown** for Gemini-powered analysis and recipe ideas.
5. Add a note and click **Save to Log** to persist the product to `data/food_log.json`.
6. Use the **My Food Log** tab to view saved products, download as CSV, or clear the log.

## Configuration
- `GEMINI_API_KEY` is required for AI analysis features.
- Log entries are stored in `data/food_log.json`.

## Notes
- Gracefully handles invalid barcodes, missing products, and API connection issues.
- The food log persists across sessions and supports CSV export from the UI.

## License
This project was built as part of my participation in NCAIR Python Advanced Cohort 34 program.

---
Built by [Emmanuel Fasina](https://github.com/Emmanuel-Fasina)
