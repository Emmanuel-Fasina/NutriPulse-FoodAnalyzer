import os
import html
import time
import streamlit as st
from dotenv import load_dotenv
import pandas as pd

from classes import (
    FoodProduct,
    OpenFoodFactsClient,
    NutritionAnalyzer,
    MealSuggestionGenerator,
    FoodLog,
    InvalidBarcodeError,
    ProductNotFoundError,
    APIConnectionError,
    IncompleteDataError,
    GeminiAPIError,
    APIHTTPError,
)

# Force reload the .env file in case it was changed
load_dotenv(override=True)

# ── PAGE CONFIG ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NUTRIPULSE",
    page_icon=":material/restaurant:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined" rel="stylesheet" />
<style>
    .main { padding-top: 1rem; }
    h1, h2, h3, h4 { color: var(--text-color); }
    .material-symbols-outlined {
        font-variation-settings: 'FILL' 1, 'wght' 400, 'GRAD' 0, 'opsz' 24;
    }
    .stTabs [data-baseweb="tab"] { font-size: 1.1rem; padding: 12px 24px; font-weight: 600; }

    /* FIXED: Removed green border, perfectly matches the other 4 boxes now */
    .alt-card {
        padding: 10px 0;
        border-bottom: 1px solid var(--border-color);
    }
    .alt-card:last-child { border-bottom: none; }
    .alt-card h4 { margin: 0 0 4px 0; font-size: 1.05rem; }
    .alt-card p  { margin: 0; font-size: 0.95rem; opacity: 0.9; }
    .alt-card small { font-size: 0.85rem; opacity: 0.6; display: block; margin-top: 4px; }
</style>
""", unsafe_allow_html=True)

# ── CACHED CLIENTS ────────────────────────────────────────────────────────────
@st.cache_resource
def get_clients():
    return OpenFoodFactsClient(timeout=30), NutritionAnalyzer(), FoodLog()

off_client, analyzer, food_log = get_clients()

# ── SESSION STATE ─────────────────────────────────────────────────────────────
for key in ["product", "analysis", "ai_result", "search_error", "multi_results"]:
    if key not in st.session_state:
        st.session_state[key] = None

# ── HEADER ────────────────────────────────────────────────────────────────────
col_title, col_stat = st.columns([3, 1])
with col_title:
    st.markdown("# :material/analytics: NUTRIPULSE: AI FOOD LABEL ANALYZER")
    st.markdown("""
        <p style='margin-top:-15px; color:#64748b; font-size:0.9rem;'>
            Scan, Analyze, and Eat Smarter.<br>
            <i>Group 5 Python Advanced Project</i>
        </p>
    """, unsafe_allow_html=True)
with col_stat:
    st.metric("Scanned Items", len(food_log))

st.divider()

# ── TABS ──────────────────────────────────────────────────────────────────────
tab_search, tab_history = st.tabs([
    ":material/search: Analyze Product",
    ":material/list_alt: My Food Log"
])

# ══════════════════════════════════════════════════════════════════════════════
#  TAB 1 — SEARCH & ANALYZE
# ══════════════════════════════════════════════════════════════════════════════
with tab_search:

    # FIXED: Wrapped in an st.form to completely eliminate the "Enter Key" lag glitch
    with st.form(key="search_form", clear_on_submit=False):
        col_input, col_btn = st.columns([4, 1])
        with col_input:
            search_query = st.text_input(
                "Search",
                placeholder="Enter a Barcode (e.g. 5449000000996) OR a Product Name (e.g. Nutella)...",
                label_visibility="collapsed"
            )
        with col_btn:
            search_btn = st.form_submit_button(
                "Analyze", icon=":material/search:", type="primary", use_container_width=True
            )

    # ── Search logic ──────────────────────────────────────────────────────────
    if search_btn and search_query.strip():
        st.session_state.ai_result     = None
        st.session_state.search_error  = None
        st.session_state.multi_results = None

        clean_query = search_query.strip()
        # NEW: stop short searches before any network call
        if not clean_query.isdigit() and len(clean_query) < 2:
            st.session_state.search_error = ("warning", "Enter at least 2 characters to search.")
        else:
            is_barcode  = clean_query.isdigit() and len(clean_query) in [8, 12, 13]
        
        max_retries = 3
        retry_delay = 1.5

        with st.spinner("Fetching data from Open Food Facts..."):
            for attempt in range(max_retries):
                try:
                    if is_barcode:
                        product = off_client.fetch_by_barcode(clean_query)
                        st.session_state.product  = product
                        st.session_state.analysis = analyzer.analyze(product)
                    else:
                        results = off_client.fetch_by_name(clean_query)
                        if len(results) == 1:
                            st.session_state.product  = results[0]
                            st.session_state.analysis = analyzer.analyze(results[0])
                        else:
                            st.session_state.multi_results = results
                            st.session_state.product       = None
                    
                    break # Success, exit retry loop

                except InvalidBarcodeError:
                    st.session_state.search_error = ("error", "That barcode doesn't look right. Please double-check the numbers.")
                    break
                    
                except ProductNotFoundError:
                    st.session_state.search_error = ("warning", f"We couldn't find '{clean_query}' in the database.")
                    break
                    
                # except (APIConnectionError, Exception) as e:
                #     if attempt < max_retries - 1:
                #         time.sleep(retry_delay)
                #         continue
                #     else:
                #         error_str = str(e).lower()
                #         if "503" in error_str or "502" in error_str or "500" in error_str:
                #             msg = "The Open Food Facts database is currently overloaded or undergoing maintenance. Please try again in a few minutes."
                #         elif "timeout" in error_str:
                #             msg = "The database is responding too slowly right now. Please try again."
                #         else:
                #             msg = "We couldn't connect to the database. Please check your internet connection and try again."
                        
                #         st.session_state.search_error = ("error", msg)
                
                except InvalidBarcodeError:
                    st.session_state.search_error = ("error", "That barcode doesn't look right. Please double-check the numbers.")
                    break

                except ProductNotFoundError:
                    st.session_state.search_error = ("warning", f"We couldn't find '{clean_query}' in the database.")
                    break

                except ValueError as e:
                    # Bad input, e.g. a search that's too short; retrying won't help
                    st.session_state.search_error = ("warning", str(e))
                    break

                except APIHTTPError as e:
                    # Server rejected the request (4xx); retrying won't help
                    st.session_state.search_error = ("error", str(e))
                    break

                except APIConnectionError as e:
                    # Only temporary problems are retried: no connection, timeout, 429, 5xx
                    if attempt < max_retries - 1:
                        time.sleep(retry_delay * (attempt + 1))   # 1.5s, then 3s
                        continue
                    st.session_state.search_error = ("error", str(e))

                except Exception as e:
                    # Unexpected bug: report it once, don't retry, don't blame the network
                    st.session_state.search_error = ("error", f"Something went wrong while loading this product: {e}")
                    break

        if st.session_state.search_error:
            level, msg = st.session_state.search_error
            (st.error if level == "error" else st.warning)(msg)

    # ── Multiple results picker ───────────────────────────────────────────────
    if st.session_state.multi_results:
        st.info(
            f"Found {len(st.session_state.multi_results)} results. Select one:",
            icon=":material/list:"
        )
        for i, p in enumerate(st.session_state.multi_results):
            label = p.name
            if p.brands:   label += f" — {p.brands}"
            if p.quantity: label += f" ({p.quantity})"
            if st.button(label, key=f"pick_{i}", icon=":material/chevron_right:"):
                st.session_state.product       = p
                st.session_state.analysis      = analyzer.analyze(p)
                st.session_state.multi_results = None
                st.session_state.ai_result     = None
                st.rerun()

    # ── Display product ───────────────────────────────────────────────────────
    if st.session_state.product:
        product  = st.session_state.product
        analysis = st.session_state.analysis
        verdict  = analyzer.get_summary_verdict(product)
        daily    = analyzer.get_daily_percent(product)
        concerns = analyzer.get_concerns(product)

        st.divider()

        # Product header
        col_img, col_info = st.columns([1, 4])
        with col_img:
            if product.image_url:
                st.image(product.image_url, use_container_width=True)
            else:
                st.markdown(
                    '<div style="aspect-ratio:1/1;background:#f1f5f9;border-radius:12px;'
                    'display:flex;align-items:center;justify-content:center;color:#94a3b8;">'
                    '<span class="material-symbols-outlined" style="font-size:4rem">set_meal</span></div>',
                    unsafe_allow_html=True
                )
        with col_info:
            st.markdown(f"## {product.name}")
            meta_parts = []
            if product.brands:   meta_parts.append(f":material/sell: {product.brands}")
            if product.quantity: meta_parts.append(f":material/inventory_2: {product.quantity}")
            if product.barcode:  meta_parts.append(f":material/barcode: {product.barcode}")
            st.caption("  ·  ".join(meta_parts))
            st.markdown("")

            verdict_styles = {
                "good":     ("check_circle", "Good choice",   "#dcfce7", "#166534"),
                "moderate": ("warning",      "Moderate",      "#fef9c3", "#92400e"),
                "poor":     ("error",        "Use sparingly", "#fee2e2", "#991b1b"),
            }
            icon_name, label, bg, fg = verdict_styles.get(
                verdict, ("help", "Unknown", "#f1f5f9", "#374151")
            )
            badge_html = (
                f"<div style='display:flex;gap:10px;flex-wrap:wrap;margin-bottom:15px;'>"
                f"<div style='background:{bg};color:{fg};padding:6px 14px;"
                f"border-radius:99px;font-weight:600;font-size:0.95rem;display:inline-flex;"
                f"align-items:center;gap:6px;'>"
                f"<span class='material-symbols-outlined' style='font-size:1.2rem'>{icon_name}</span>"
                f" {label}</div>"
            )
            if product.nutriscore:
                score_color = {"A":"#166534","B":"#4d7c0f","C":"#92400e","D":"#b45309","E":"#991b1b"}
                color = score_color.get(product.nutriscore, "#374151")
                badge_html += (
                    f"<div style='background:{color};color:white;padding:8px 14px;"
                    f"border-radius:99px;font-weight:700;font-size:0.95rem;'>"
                    f"Nutri-Score {html.escape(str(product.nutriscore))}</div>"
                )
            badge_html += "</div>"
            st.markdown(badge_html, unsafe_allow_html=True)

        st.divider()

        # ── Nutrition + Ingredients side-by-side ─────────────────────────────
        col_nutri, col_ingred = st.columns(2, gap="large")

        with col_nutri:
            st.markdown("### :material/bar_chart: Nutrition per 100g")
            nutrient_display = {
                "energy_kcal":   ("Calories",      "kcal"),
                "fat":           ("Fat",           "g"),
                "saturated_fat": ("Saturated Fat", "g"),
                "sugars":        ("Sugars",        "g"),
                "salt":          ("Salt",          "g"),
                "proteins":      ("Protein",       "g"),
            }
            icon_map = {
                "green": ":material/check_circle:",
                "amber": ":material/warning:",
                "red":   ":material/error:",
                "gray":  ":material/radio_button_unchecked:",
            }
            n_cols = st.columns(2)
            for i, (key, (label, unit)) in enumerate(nutrient_display.items()):
                val  = product.nutrients.get(key)
                flag = analysis.get(key, {})
                icon = icon_map.get(flag.get("color", "gray"), ":material/radio_button_unchecked:")
                pct  = daily.get(key)
                with n_cols[i % 2]:
                    if val is not None:
                        st.metric(
                            label=f"{icon} {label}",
                            value=f"{val}{unit}",
                            delta=f"{pct}% daily" if pct else None,
                            delta_color="off"
                        )
                    else:
                        st.metric(label=f":material/remove: {label}", value="N/A")

        with col_ingred:
            st.markdown("### :material/science: Ingredients")
            if product.ingredients:
                ing_col1, ing_col2 = st.columns(2)
                half = (len(product.ingredients) + 1) // 2
                with ing_col1:
                    for ing in product.ingredients[:half]:
                        st.markdown(f"- {ing}")
                with ing_col2:
                    for ing in product.ingredients[half:]:
                        st.markdown(f"- {ing}")
            else:
                st.info("No ingredient list available.", icon=":material/info:")

            st.markdown("### :material/medical_information: Allergens")
            if product.allergens:
                allergen_html = "  ".join(
                    f'<span style="background:#fee2e2;color:#991b1b;padding:4px 12px;'
                    f'border-radius:6px;font-weight:600;font-size:0.85rem;'
                    f'display:inline-block;margin:2px 4px 4px 0;">'
                    f'⚠ {html.escape(str(a))}</span>'
                    for a in product.allergens
                )
                st.markdown(allergen_html, unsafe_allow_html=True)
            else:
                st.success("No common allergens detected.", icon=":material/check_circle:")

        # ── AI Analysis ───────────────────────────────────────────────────────
        st.divider()
        st.markdown("### :material/smart_toy: AI Nutrition Breakdown")

        if st.session_state.ai_result is None:
            if st.button(
                "Generate AI Breakdown",
                icon=":material/auto_awesome:",
                use_container_width=True
            ):
                gemini_key = os.environ.get("GEMINI_API_KEY")
                if not gemini_key:
                    st.error(
                        "**Missing API Key!**\n\n"
                        "We couldn't detect your `GEMINI_API_KEY`.\n\n"
                        "**To fix this:**\n"
                        "1. Ensure your file is named exactly `.env` and has the line `GEMINI_API_KEY=your_actual_key_here`\n"
                        "2. **IMPORTANT:** If you just added the key, Streamlit won't see it yet. Go to your terminal, press **`Ctrl + C`** to stop the app, and run **`streamlit run main.py`** again.",
                        icon=":material/key_off:"
                    )
                else:
                    with st.spinner("Analyzing with Gemini..."):
                        try:
                            gen = MealSuggestionGenerator()
                            st.session_state.ai_result = gen.generate_analysis(product)
                            st.rerun()
                        except GeminiAPIError as e:
                            st.error(f"AI encountered an issue: {e}", icon=":material/error:")
                        except Exception as e:
                            st.error(f"An unexpected error occurred: {e}", icon=":material/error:")

        if st.session_state.ai_result:
            r = st.session_state.ai_result

            # ── LAYOUT: ROW 1 (3 Columns) ────────────────────────────────
            top_c1, top_c2, top_c3 = st.columns(3)

            with top_c1:
                with st.container(border=True):
                    st.markdown("#### :material/notes: Breakdown")
                    st.write(r.get("explanation", "*No explanation generated.*"))

            with top_c2:
                with st.container(border=True):
                    st.markdown("#### :material/warning: Concerns")
                    st.write(r.get("health_concerns", "*No concerns flagged.*"))

            with top_c3:
                with st.container(border=True):
                    st.markdown("#### :material/medical_information: Allergens")
                    st.write(r.get("allergen_notes", "*No allergen notes.*"))

            # ── LAYOUT: ROW 2 (2 Columns) ────────────────────────────────
            bot_c1, bot_c2 = st.columns(2)

            with bot_c1:
                with st.container(border=True):
                    st.markdown("#### :material/health_and_safety: Healthier Alternatives")
                    alts = r.get("alternatives_list", [])
                    if alts:
                        for alt in alts:
                            name        = alt.get("name", "Alternative")
                            reason      = alt.get("reason", "")
                            ingredients = alt.get("ingredients", "")
                            card_html = (
                                f"<div class='alt-card'>"
                                f"<h4>{html.escape(str(name))}</h4>"
                                f"<p>{html.escape(str(reason))}</p>"
                            )
                            if ingredients:
                                card_html += f"<small>Ingredients: {html.escape(str(ingredients))}</small>"
                            card_html += "</div>"
                            st.markdown(card_html, unsafe_allow_html=True)
                    else:
                        st.info("No alternatives generated.")

            with bot_c2:
                with st.container(border=True):
                    st.markdown("#### :material/restaurant_menu: Healthy Recipe")
                    recipe = r.get("recipe", "")
                    if recipe:
                        st.markdown(recipe)
                    else:
                        st.info("No recipe generated.")

        # ── Save to log ───────────────────────────────────────────────────────
        st.divider()
        st.markdown("### :material/save: Save to Food Log")
        
        # Wrapped the save input inside a form as well to prevent enter-key glitches here too
        with st.form(key="save_form", clear_on_submit=True):
            col_note, col_save = st.columns([4, 1])
            with col_note:
                note = st.text_input(
                    "Note", label_visibility="collapsed",
                    placeholder="Add a note (e.g. Had this for breakfast)..."
                )
            with col_save:
                save_btn = st.form_submit_button("Save to Log", icon=":material/save:", use_container_width=True)
                
            if save_btn:
                try:
                    food_log.add_entry(product, notes=note)
                    st.success("Saved!", icon=":material/check_circle:")
                    st.cache_resource.clear()
                except IOError as e:
                    st.error(f"We couldn't save this to your log. Reason: {e}", icon=":material/error:")

# ══════════════════════════════════════════════════════════════════════════════
#  TAB 2 — FOOD LOG HISTORY
# ══════════════════════════════════════════════════════════════════════════════
with tab_history:
    st.markdown(f"### :material/list_alt: Your Food Log ({len(food_log)} saved)")

    if len(food_log) == 0:
        st.info("Your food log is empty. Search for a product and save it.", icon=":material/info:")
    else:
        df = food_log.to_dataframe()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Products", len(food_log))
        if "nutrient_sugars"     in df.columns: c2.metric("Avg Sugar / 100g",    f"{df['nutrient_sugars'].dropna().mean():.1f}g")
        if "nutrient_energy_kcal"in df.columns: c3.metric("Avg Calories / 100g", f"{df['nutrient_energy_kcal'].dropna().mean():.0f}")
        if "nutrient_salt"       in df.columns: c4.metric("Avg Salt / 100g",     f"{df['nutrient_salt'].dropna().mean():.2f}g")

        st.divider()

        display_cols = [c for c in [
            "logged_at","name","brands","nutriscore",
            "nutrient_energy_kcal","nutrient_sugars","nutrient_fat","nutrient_salt","notes"
        ] if c in df.columns]

        rename_map = {
            "logged_at":"Date","name":"Product","brands":"Brand","nutriscore":"Score",
            "nutrient_energy_kcal":"Calories","nutrient_sugars":"Sugars (g)",
            "nutrient_fat":"Fat (g)","nutrient_salt":"Salt (g)","notes":"Notes"
        }
        display_df = df[display_cols].rename(columns=rename_map)
        if "Date" in display_df.columns:
            display_df["Date"] = pd.to_datetime(
                display_df["Date"], errors="coerce"
            ).dt.strftime("%d %b %Y, %H:%M")

        st.dataframe(display_df, use_container_width=True, hide_index=True)
        st.divider()

        col_dl, col_clr, _ = st.columns([1, 1, 4])
        with col_dl:
            st.download_button(
                "Download CSV", icon=":material/download:",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name="food_log.csv", mime="text/csv",
                use_container_width=True
            )
        with col_clr:
            if st.button("Clear All", icon=":material/delete:", type="secondary", use_container_width=True):
                food_log.clear()
                st.cache_resource.clear()
                st.rerun()