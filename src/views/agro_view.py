"""
AtmoSync: Agronomist — Crop Suitability & Climate Lab
Theme: Green — farm science, soil-climate fit, yield forecasting.
Unique focus: LAND. Every screen answers "which region grows this crop best and what profit can I expect?"
"""

import os
import pandas as pd
import plotly.express as px
import streamlit as st
from scipy import stats

from arbitrage import (CROPS, COLS, SEASONS_MAPPING as SEASON,
                       calculate_crop_suitability as suitability,
                       haversine_distance as haversine)
from economics import compute_location_economic_rankings, CROP_ECONOMIC_BENCHMARKS
from ml_forecaster import (ClimateFeatures, train_models, run_scenario_forecast,
                            WARMING_SCENARIOS, COMMODITIES as ML_COMMODITIES)

_AGRO_CSS = """
<style>
[data-testid="stMetricValue"] { color: #15803d !important; font-weight: 700; }
</style>
"""


@st.cache_data(show_spinner="Loading and cleaning weather records…")
def _load_data(file_path: str) -> pd.DataFrame:
    raw = pd.read_csv(file_path)
    if "region" not in raw.columns:
        raw["region"] = (
            raw["timezone"].astype(str)
            .apply(lambda tz: tz.split("/")[-1].replace("_", " ") if pd.notna(tz) else "General")
            if "timezone" in raw.columns else "General"
        )
    df = raw.drop_duplicates().copy()
    df["last_updated"] = pd.to_datetime(df["last_updated"], errors="coerce")
    df = df.dropna(subset=["last_updated", "latitude", "longitude"])
    df["region"] = df["region"].fillna("Unknown")
    for c in COLS.values():
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df[c] = df.groupby("location_name")[c].transform(lambda s: s.fillna(s.median()))
        q1, q3 = df[c].quantile([.25, .75]); iqr = q3 - q1
        df[c] = df[c].clip(q1 - 3 * iqr, q3 + 3 * iqr)
    df = df.dropna(subset=list(COLS.values()))
    df["date"] = df["last_updated"].dt.normalize()
    df["month"] = df["last_updated"].dt.month
    df["season"] = df["month"].map(SEASON)
    return df


@st.cache_resource(show_spinner="Training Random Forest climate models…")
def _get_trained_ml_models():
    """Caches trained Random Forest models across repeated forecast runs."""
    return train_models()


def render_agro_suitability_view():
    """Agronomist: Crop Suitability Index, regional maps, yield profit & ML forecast."""
    st.markdown(_AGRO_CSS, unsafe_allow_html=True)

    # ── Sidebar controls ──────────────────────────────────────────────────────
    available = {
        f: f"data/raw/{f}"
        for f in ["sample_SYNTHETIC.csv", "GlobalWeatherRepository.csv"]
        if os.path.exists(f"data/raw/{f}")
    }
    up = st.sidebar.file_uploader("📁 Upload Weather CSV", type="csv")
    if up:
        src = up
    elif available:
        src = available[st.sidebar.selectbox("Weather Dataset", list(available.keys()))]
    else:
        src = None

    if not src:
        st.warning("Please upload a weather CSV or place one in `data/raw/`.")
        return

    df = _load_data(src)
    country = st.sidebar.selectbox(
        "🌍 Country", sorted(df.country.unique()),
        index=sorted(df.country.unique()).index("India") if "India" in df.country.unique() else 0,
    )
    d = df[df.country == country]
    crop = st.sidebar.selectbox("🌱 Crop", list(CROPS.keys()))
    regions = st.sidebar.multiselect(
        "🗺️ States / Regions", sorted(d.region.unique()),
        default=sorted(d.region.unique()),
    )
    d = d[d.region.isin(regions)].copy()
    if d.empty:
        st.warning("No records match selected filters.")
        return

    d["csi"] = suitability(d, crop)
    loc = d.groupby(["location_name", "region", "latitude", "longitude"], as_index=False).agg(
        csi=("csi", "mean"), temp=(COLS["temp"], "mean"), hum=(COLS["hum"], "mean"),
        rain=(COLS["rain"], "mean"), uv=(COLS["uv"], "mean"),
    )
    base_csi = loc.csi.mean()
    loc["score_vs_avg"] = (loc.csi - base_csi).round(2)
    loc["rank"] = loc.csi.rank(ascending=False).astype(int)
    best = loc.loc[loc.csi.idxmax()]
    worst = loc.loc[loc.csi.idxmin()]

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown("## 🌾 Agronomist — Crop Suitability & Climate Lab")
    st.caption(f"Crop Suitability Index (0–100) for **{crop}** in **{country}**  |  "
               f"Regions: {len(regions)}  |  Cities: {len(loc)}")

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Cities Monitored", len(loc))
    k2.metric("Avg Suitability (CSI)", f"{base_csi:.1f} / 100")
    k3.metric("🏆 Best District", best.location_name, f"{best.csi:.1f} pts")
    k4.metric("Best vs Worst Gap", f"{best.csi - worst.csi:.1f} pts")

    st.divider()

    tabs = st.tabs([
        "📊 Regional Rankings",
        "🗺️ Suitability Map",
        "📍 Find Better Hubs",
        "💵 Farm Yield & Profit",
        "🌦️ Seasonal Trends",
        "🤖 ML Climate Forecast",
    ])

    # ── Tab 1: Regional Rankings ──────────────────────────────────────────────
    with tabs[0]:
        st.markdown("### 📊 Crop Suitability Rankings by Region")
        st.info(
            "CSI = 0–100 score combining temperature fit, humidity, rainfall and UV. "
            "Score vs Avg shows how much better/worse a city is than the country average.",
            icon="📌"
        )
        tbl = loc.sort_values("rank")[[
            "rank", "location_name", "region", "csi", "score_vs_avg",
            "temp", "hum", "rain", "uv"
        ]].round(2).rename(columns={
            "rank": "Rank", "location_name": "City", "region": "State",
            "csi": "CSI Score", "score_vs_avg": "Score vs Avg",
            "temp": "Temp (°C)", "hum": "Humidity (%)", "rain": "Rain (mm)", "uv": "UV Index",
        })

        st.dataframe(tbl, width="stretch", hide_index=True)

        st.plotly_chart(
            px.bar(tbl.head(15), x="City", y="CSI Score", color="CSI Score",
                   color_continuous_scale="RdYlGn", range_color=[0, 100],
                   title=f"Top 15 Cities — {crop} Suitability"),
            width="stretch",
        )

        st.download_button(
            f"📥 Download {crop} Suitability Rankings (.csv)",
            data=tbl.to_csv(index=False),
            file_name=f"atmosync_{crop.lower().replace(' ', '_')}_csi_rankings.csv",
            mime="text/csv",
            width="stretch",
        )

    # ── Tab 2: Suitability Map ────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("### 🗺️ Regional Crop Suitability Map")
        st.info("Green = high suitability, Red = climate stress. Bubble size = CSI score.", icon="🗺️")
        scatter_fn = getattr(px, "scatter_map", None) or px.scatter_mapbox
        fig = scatter_fn(
            loc, lat="latitude", lon="longitude",
            color="score_vs_avg", size="csi",
            hover_name="location_name",
            hover_data={"csi": True, "temp": True, "hum": True, "region": True},
            color_continuous_scale="RdYlGn", zoom=4, height=520,
        )
        key = "map_style" if hasattr(px, "scatter_map") else "mapbox_style"
        fig.update_layout(**{key: "open-street-map"}, margin=dict(l=0, r=0, t=20, b=0))
        st.plotly_chart(fig, width="stretch")

    # ── Tab 3: Find Better Hubs ───────────────────────────────────────────────
    with tabs[2]:
        st.markdown("### 📍 Find Nearby Cities with Better Crop Suitability")
        st.info("Enter your current farming hub and radius to discover better-suited nearby locations.", icon="🔍")
        f1, f2 = st.columns(2)
        base_city = f1.selectbox("Your Current Hub", sorted(loc.location_name))
        radius = f2.slider("Search Radius (km)", 50, 1500, 500, 50)

        curr = loc[loc.location_name == base_city].iloc[0]
        loc["km_away"] = haversine(curr.latitude, curr.longitude, loc.latitude, loc.longitude).round(1)
        nearby = loc[(loc.location_name != base_city) & (loc.km_away <= radius)].copy()
        nearby["csi_gain"] = (nearby.csi - curr.csi).round(2)
        nearby = nearby.sort_values("csi_gain", ascending=False)

        st.markdown(f"**Your hub:** {base_city} — CSI: **{curr.csi:.1f}**")
        if not nearby.empty:
            top = nearby.iloc[0]
            if top.csi_gain > 0:
                st.success(f"🏆 Best upgrade: **{top.location_name}** ({top.region}), "
                           f"{top.km_away:.0f} km away, CSI gain: **+{top.csi_gain} pts**")
            else:
                st.info("Your hub already has the best suitability in this radius!")
            st.dataframe(
                nearby[["location_name", "region", "km_away", "csi", "csi_gain",
                         "temp", "hum", "rain"]].round(2).rename(columns={
                    "location_name": "City", "region": "State", "km_away": "Distance (km)",
                    "csi": "CSI Score", "csi_gain": "CSI Gain vs Your Hub",
                    "temp": "Temp (°C)", "hum": "Humidity (%)", "rain": "Rain (mm)",
                }),
                width="stretch", hide_index=True,
            )
        else:
            st.info("No cities found within this radius. Try increasing the search range.")

    # ── Tab 4: Farm Yield & Profit ────────────────────────────────────────────
    with tabs[3]:
        st.markdown("### 💵 Estimated Farm Yield & Net Profit (INR)")
        st.info("Computes expected yield (quintals/ha) and net profit after haulage, based on CSI score and MSP rates.", icon="🌾")

        p1, p2 = st.columns(2)
        hub = p1.selectbox("Home Farming Hub", sorted(loc.location_name), key="p_hub")
        farm_ha = p2.slider("Farm Size (Hectares)", 1.0, 50.0, 5.0, 0.5)

        bench = CROP_ECONOMIC_BENCHMARKS.get(crop, CROP_ECONOMIC_BENCHMARKS["Rice"])
        b1, b2 = st.columns(2)
        b1.metric(f"{crop} MSP / Market Rate", f"₹{bench['msp_price_inr_per_q']:,.0f} / quintal")
        b2.metric("Base Yield Estimate", f"{bench['base_yield_q_per_ha']} q/ha")

        curr_pt = loc[loc.location_name == hub].iloc[0]
        loc["distance_km"] = haversine(curr_pt.latitude, curr_pt.longitude,
                                       loc.latitude, loc.longitude).round(1)
        ranked = compute_location_economic_rankings(loc, crop=crop, base_loc_name=hub,
                                                    farm_size_ha=farm_ha)
        if not ranked.empty:
            econ_tbl = ranked[[
                "location_name", "region", "distance_km", "target_csi",
                "csi_gain", "yield_gain_q", "gross_revenue_inr",
                "haulage_cost_inr", "net_profit_inr", "breakeven_km"
            ]].round(2).rename(columns={
                "location_name": "City", "region": "State",
                "distance_km": "Distance (km)", "target_csi": "CSI",
                "csi_gain": "CSI Gain", "yield_gain_q": "Extra Yield (q)",
                "gross_revenue_inr": "Revenue (₹)", "haulage_cost_inr": "Haulage (₹)",
                "net_profit_inr": "Net Profit (₹)", "breakeven_km": "Breakeven (km)",
            })
            st.dataframe(econ_tbl, width="stretch", hide_index=True)
            st.plotly_chart(
                px.bar(ranked.head(10), x="location_name", y="net_profit_inr",
                       color="net_profit_inr", color_continuous_scale="RdYlGn",
                       title=f"Top 10 Locations by Net Profit (₹) vs {hub}",
                       labels={"location_name": "City", "net_profit_inr": "Net Profit (₹)"}),
                width="stretch",
            )
            st.download_button(
                f"📥 Download {crop} Yield & Profit (.csv)",
                data=econ_tbl.to_csv(index=False),
                file_name=f"atmosync_{crop.lower().replace(' ', '_')}_profit_rankings.csv",
                mime="text/csv",
                width="stretch",
            )

    # ── Tab 5: Seasonal Trends ────────────────────────────────────────────────
    with tabs[4]:
        st.markdown("### 🌦️ Historical Trends & Seasonal Suitability")
        st.info("Compare CSI over time and across Kharif / Rabi / Zaid seasons for different cities.", icon="📅")

        sf1, sf2, sf3 = st.columns([2, 1, 1])
        picks = sf1.multiselect(
            "Compare Cities",
            sorted(loc.location_name),
            default=list(loc.sort_values("csi", ascending=False).location_name[:3]),
        )
        season_opts = ["All Seasons"] + [s for s in ["Kharif", "Rabi", "Zaid"] if s in d["season"].dropna().unique()]
        sel_season = sf2.selectbox("Filter Season", season_opts, key="agro_season_filter")
        roll_days = sf3.slider("Rolling Avg (days)", 1, 30, 7)

        min_dt, max_dt = d["date"].min().date(), d["date"].max().date()
        if min_dt < max_dt:
            date_range = st.slider(
                "Historical Date Range",
                min_value=min_dt,
                max_value=max_dt,
                value=(min_dt, max_dt),
                key="agro_date_range",
            )
            d_trend = d[(d["date"].dt.date >= date_range[0]) & (d["date"].dt.date <= date_range[1])]
        else:
            d_trend = d

        if sel_season != "All Seasons":
            d_trend = d_trend[d_trend["season"] == sel_season]

        if picks and not d_trend.empty:
            ts = d_trend[d_trend.location_name.isin(picks)].groupby(["date", "location_name"],
                                                                    as_index=False).csi.mean()
            ts["roll"] = ts.groupby("location_name").csi.transform(
                lambda s: s.rolling(roll_days, min_periods=1).mean()
            )
            st.plotly_chart(
                px.line(ts, x="date", y="roll", color="location_name",
                        title=f"{crop} Suitability Over Time ({roll_days}-Day Moving Avg)",
                        labels={"roll": "CSI (smoothed)", "location_name": "City"}),
                width="stretch",
            )
        else:
            st.info("Select at least one city with matching seasonal records to plot trends.")

        s_df = d_trend.groupby(["season", "region"], as_index=False).csi.mean()
        if not s_df.empty:
            st.plotly_chart(
                px.bar(s_df, x="region", y="csi", color="season", barmode="group",
                       title="Average Suitability by Season & Region",
                       labels={"csi": "Avg CSI", "region": "State"}),
                width="stretch",
            )

    # ── Tab 6: ML Climate Forecast ────────────────────────────────────────────
    with tabs[5]:
        st.markdown("### 🤖 Random Forest — Climate Warming Forecast")
        st.info(
            "Trains a scikit-learn Random Forest to predict CSI and yield loss "
            "under +1.5°C, +2.0°C, and +3.0°C warming scenarios.",
            icon="🔮"
        )

        st.markdown("#### 📐 Weather Correlation Matrix")
        corr = d[list(COLS.values()) + ["csi"]].corr()
        st.plotly_chart(
            px.imshow(corr.round(2), text_auto=True, color_continuous_scale="RdBu_r",
                      zmin=-1, zmax=1, title="Weather Features vs Crop Suitability (Pearson r)"),
            width="stretch",
        )

        groups = [g.csi.values for _, g in d.groupby("region") if len(g) > 1]
        if len(groups) >= 2:
            f_stat, p_val = stats.f_oneway(*groups)
            verdict = ("✅ Suitability **varies significantly** across regions (p < 0.05) "
                       if p_val < 0.05 else "⚠️ Suitability is **similar** across regions.")
            st.markdown(f"**ANOVA test:** F = {f_stat:.2f}, p = {p_val:.4g} → {verdict}")

        st.divider()
        st.markdown("#### 🔮 Run Warming Scenario Predictions")
        ml1, ml2, ml3 = st.columns(3)
        ml_comm = ml1.selectbox("Commodity", ML_COMMODITIES)
        ml_temp = ml2.slider("Current Ambient Temp (°C)", 5.0, 50.0, 28.0, 0.5)
        ml_hum = ml3.slider("Humidity (%)", 30, 100, 65)
        ml4, ml5 = st.columns(2)
        ml_transit = ml4.slider("Post-Harvest Transit (hrs)", 2, 72, 24)
        ml_precool = ml5.checkbox("Pre-cooling Applied?", value=True)

        if st.button("🔮 Run ML Forecast", type="primary"):
            models, reports = _get_trained_ml_models()
            features = ClimateFeatures(
                ambient_temp=ml_temp, humidity_pct=float(ml_hum),
                transit_hours=float(ml_transit), precooling_done=ml_precool,
            )
            results = run_scenario_forecast(models, ml_comm, features)
            rows = [{
                "Climate Scenario": r.scenario,
                "Temp Increase (°C)": WARMING_SCENARIOS[r.scenario],
                "Predicted CSI": r.predicted_csi,
                "Yield Loss (%)": r.predicted_yield_loss_pct,
                "Risk Level": r.spoilage_risk,
                "Recommendation": r.recommendation,
            } for r in results]
            st.dataframe(rows, width="stretch", hide_index=True)
            chart_df = pd.DataFrame({
                "Scenario": [r.scenario for r in results],
                "CSI": [r.predicted_csi for r in results],
            })
            st.plotly_chart(
                px.bar(chart_df, x="Scenario", y="CSI", color="CSI",
                       color_continuous_scale="RdYlGn", range_y=[0, 100],
                       title=f"{ml_comm} — Predicted CSI Across Warming Scenarios"),
                width="stretch",
            )
            if reports:
                st.markdown("#### Model Accuracy (Test Split)")
                st.dataframe(
                    [{"Commodity": r.commodity, "MAE": r.mae, "R²": r.r2} for r in reports],
                    width="stretch", hide_index=True,
                )
        else:
            st.info("Set parameters above and click **Run ML Forecast** to see predictions.")
