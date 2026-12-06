
"""
AtmoSync: Micro-Climate Arbitrage Analytics
Agriculture-focused climate analytics dashboard.

Run:
    py -3.13 -m streamlit run app.py
"""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from scipy import stats

# --------------------------------------------------
# PROJECT PATH AND IMPORTS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"

sys.path.insert(0, str(SRC_DIR))

from arbitrage import (
    CROPS,
    calculate_crop_suitability as suitability,
    haversine_distance as haversine,
)

# Climate column mapping
COLS = {
    "temp": "temperature_celsius",
    "hum": "humidity",
    "rain": "precip_mm",
    "uv": "uv_index",
}

# Indian agricultural seasons
SEASON = {
    1: "Rabi",
    2: "Rabi",
    3: "Rabi",
    4: "Zaid",
    5: "Zaid",
    6: "Kharif",
    7: "Kharif",
    8: "Kharif",
    9: "Kharif",
    10: "Kharif",
    11: "Rabi",
    12: "Rabi",
}

st.set_page_config(
    page_title="AtmoSync",
    page_icon="🌾",
    layout="wide",
)


# --------------------------------------------------
# DATA LOADING AND CLEANING
# --------------------------------------------------

@st.cache_data(show_spinner="Loading and cleaning climate data...")
def load_clean(src):

    raw = pd.read_csv(src)

    if raw.empty:
        raise ValueError("The uploaded dataset is empty.")

    # Create region column if unavailable
    if "region" not in raw.columns:

        if "timezone" in raw.columns:
            raw["region"] = (
                raw["timezone"]
                .fillna("Unknown")
                .astype(str)
                .apply(
                    lambda tz: tz.split("/")[-1].replace("_", " ")
                )
            )
        else:
            raw["region"] = "General"

    # Required columns
    required_columns = [
        "country",
        "location_name",
        "region",
        "latitude",
        "longitude",
        "last_updated",
    ] + list(COLS.values())

    missing = [
        column
        for column in required_columns
        if column not in raw.columns
    ]

    if missing:
        raise ValueError(
            f"Dataset is missing required columns: {missing}"
        )

    # Initial data quality information
    quality = {
        "rows_raw": len(raw),
        "duplicates": int(raw.duplicated().sum()),
        "missing_before": int(
            raw[required_columns].isna().sum().sum()
        ),
    }

    # Remove duplicate rows
    df = raw.drop_duplicates().copy()

    # Convert date column
    df["last_updated"] = pd.to_datetime(
        df["last_updated"],
        errors="coerce"
    )

    # Convert coordinates
    for column in ["latitude", "longitude"]:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Remove records with invalid dates or coordinates
    df = df.dropna(
        subset=[
            "last_updated",
            "latitude",
            "longitude",
            "country",
            "location_name",
        ]
    )

    df = df[
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    ].copy()

    df["region"] = df["region"].fillna("Unknown")

    # Numeric conversion and missing-value treatment
    outliers_clipped = 0

    for column in COLS.values():

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        # Fill missing values using location median
        df[column] = df.groupby(
            "location_name"
        )[column].transform(
            lambda values: values.fillna(values.median())
        )

        # Fill remaining missing values using overall median
        median_value = df[column].median()

        if pd.notna(median_value):
            df[column] = df[column].fillna(median_value)

        # IQR-based outlier clipping
        if df[column].notna().any():

            q1 = df[column].quantile(0.25)
            q3 = df[column].quantile(0.75)

            iqr = q3 - q1

            lower = q1 - (3 * iqr)
            upper = q3 + (3 * iqr)

            outliers_clipped += int(
                (
                    (df[column] < lower)
                    | (df[column] > upper)
                ).sum()
            )

            df[column] = df[column].clip(
                lower,
                upper
            )

    # Remove records with remaining missing climate values
    df = df.dropna(
        subset=list(COLS.values())
    ).copy()

    if df.empty:
        raise ValueError(
            "No valid climate records remain after cleaning."
        )

    # Date and season features
    df["date"] = df["last_updated"].dt.normalize()
    df["month"] = df["last_updated"].dt.month
    df["season"] = df["month"].map(SEASON)

    quality.update({
        "outliers_clipped": outliers_clipped,
        "missing_after": int(
            df[required_columns].isna().sum().sum()
        ),
        "rows_clean": len(df),
    })

    return df, quality


# --------------------------------------------------
# SIDEBAR - DATASET SELECTION
# --------------------------------------------------

st.sidebar.title("🌾 AtmoSync")

available_files = {}

synthetic_path = BASE_DIR / "data" / "raw" / "sample_SYNTHETIC.csv"

weather_path = (
    BASE_DIR / "data" / "raw" / "GlobalWeatherRepository.csv"
)

if synthetic_path.exists():
    available_files[
        "Sample Synthetic - India Multi-location"
    ] = str(synthetic_path)

if weather_path.exists():
    available_files[
        "Global Weather Repository - Kaggle"
    ] = str(weather_path)

uploaded_file = st.sidebar.file_uploader(
    "Upload Weather CSV",
    type=["csv"]
)

if uploaded_file is not None:

    source = uploaded_file

elif available_files:

    selected_dataset = st.sidebar.selectbox(
        "Select Dataset",
        list(available_files.keys())
    )

    source = available_files[selected_dataset]

else:

    source = None


if source is None:

    st.title("🌾 AtmoSync: Micro-Climate Arbitrage Analytics")

    st.info(
        "Please upload a weather CSV file using the sidebar "
        "or place a dataset inside data/raw/."
    )

    st.stop()


# --------------------------------------------------
# LOAD AND CLEAN DATA
# --------------------------------------------------

try:

    df, dq = load_clean(source)

except Exception as error:

    st.error(f"Data loading error: {error}")
    st.stop()


# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------

st.sidebar.subheader("Analysis Filters")

countries = sorted(df["country"].dropna().unique())

if not countries:
    st.error("No valid countries found in the dataset.")
    st.stop()

country_index = (
    countries.index("India")
    if "India" in countries
    else 0
)

country = st.sidebar.selectbox(
    "Country",
    countries,
    index=country_index
)

d = df[df["country"] == country].copy()

crop = st.sidebar.selectbox(
    "Select Crop",
    list(CROPS)
)

# Date filter
dmin = d["date"].min().date()
dmax = d["date"].max().date()

date_range = st.sidebar.date_input(
    "Date Range",
    value=(dmin, dmax),
    min_value=dmin,
    max_value=dmax
)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:

    d = d[
        (d["date"] >= pd.Timestamp(date_range[0]))
        & (d["date"] <= pd.Timestamp(date_range[1]))
    ].copy()

# Region filter
available_regions = sorted(
    d["region"].dropna().unique()
)

regions = st.sidebar.multiselect(
    "States / Regions",
    available_regions,
    default=available_regions
)

d = d[d["region"].isin(regions)].copy()

if d.empty:

    st.warning(
        "No data available for the selected filters."
    )

    st.stop()


# --------------------------------------------------
# CROP SUITABILITY INDEX
# --------------------------------------------------

try:

    d["csi"] = suitability(
        d,
        crop
    )

except Exception as error:

    st.error(f"CSI calculation error: {error}")
    st.stop()


# --------------------------------------------------
# LOCATION LEVEL ANALYSIS
# --------------------------------------------------

loc = (
    d.groupby(
        [
            "location_name",
            "region",
            "latitude",
            "longitude",
        ],
        as_index=False
    )
    .agg(
        csi=("csi", "mean"),
        temp=(COLS["temp"], "mean"),
        hum=(COLS["hum"], "mean"),
        rain=(COLS["rain"], "mean"),
        uv=(COLS["uv"], "mean"),
        records=("csi", "size"),
    )
)

if loc.empty:
    st.error("No location-level data available.")
    st.stop()

base = loc["csi"].mean()

# Arbitrage score
loc["arbitrage"] = (
    loc["csi"] - base
).round(2)

# Location ranking
loc["rank"] = (
    loc["csi"]
    .rank(ascending=False, method="dense")
    .astype(int)
)


# --------------------------------------------------
# MAIN DASHBOARD HEADER
# --------------------------------------------------

st.title(
    "🌾 AtmoSync: Micro-Climate Arbitrage Analytics"
)

st.caption(
    f"Crop Suitability Index (CSI: 0-100) "
    f"for {crop} in {country}. "
    "Arbitrage Score represents the difference "
    "between location CSI and average CSI."
)

st.info(
    "This project identifies differences in growing conditions. "
    "It does not directly calculate agricultural profit or crop yield."
)


# --------------------------------------------------
# DASHBOARD TABS
# --------------------------------------------------

tabs = st.tabs([
    "📊 Overview",
    "🗺️ Map",
    "🔁 Arbitrage Finder",
    "📈 Trends",
    "🌦️ Seasons",
    "🧪 Statistics",
    "🧹 Data Quality",
])


# --------------------------------------------------
# 1. OVERVIEW
# --------------------------------------------------

with tabs[0]:

    st.header("Crop Suitability Overview")

    best = loc.loc[loc["csi"].idxmax()]
    worst = loc.loc[loc["csi"].idxmin()]

    columns = st.columns(5)

    columns[0].metric(
        "Total Locations",
        len(loc)
    )

    columns[1].metric(
        "Average CSI",
        f"{base:.2f}"
    )

    columns[2].metric(
        "Best Location",
        best["location_name"],
        f"{best['csi']:.2f}"
    )

    columns[3].metric(
        "Weakest Location",
        worst["location_name"],
        f"{worst['csi']:.2f}",
        delta_color="off"
    )

    columns[4].metric(
        "Maximum CSI Gap",
        f"{best['csi'] - worst['csi']:.2f}"
    )

    st.subheader("Top Locations by Crop Suitability")

    top = (
        loc.sort_values(
            "csi",
            ascending=False
        ).head(15)
    )

    fig_top = px.bar(
        top,
        x="csi",
        y="location_name",
        color="region",
        orientation="h",
        title="Top 15 Locations by CSI"
    )

    fig_top.update_yaxes(
        autorange="reversed"
    )

    st.plotly_chart(
        fig_top,
        use_container_width=True
    )

    st.subheader("Average CSI by Region")

    regional = (
        loc.groupby(
            "region",
            as_index=False
        )["csi"]
        .mean()
        .sort_values("csi")
    )

    fig_region = px.bar(
        regional,
        x="csi",
        y="region",
        orientation="h",
        title="Regional Crop Suitability"
    )

    st.plotly_chart(
        fig_region,
        use_container_width=True
    )

    st.subheader("Location Ranking Table")

    st.dataframe(
        loc.sort_values("rank")[
            [
                "rank",
                "location_name",
                "region",
                "csi",
                "arbitrage",
                "temp",
                "hum",
                "rain",
                "uv",
            ]
        ].round(2),
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "⬇️ Download Location Ranking CSV",
        loc.to_csv(index=False),
        "atmosync_ranking.csv",
        "text/csv"
    )


# --------------------------------------------------
# 2. INTERACTIVE MAP
# --------------------------------------------------

with tabs[1]:

    st.header("Micro-Climate Arbitrage Map")

    st.write(
        "Explore crop suitability differences "
        "across geographical locations."
    )

    if hasattr(px, "scatter_map"):

        map_fig = px.scatter_map(
            loc,
            lat="latitude",
            lon="longitude",
            color="arbitrage",
            size="csi",
            hover_name="location_name",
            hover_data=[
                "region",
                "csi",
                "arbitrage",
            ],
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=0,
            zoom=4,
            height=600,
            map_style="open-street-map",
            title="Crop Suitability Arbitrage Map"
        )

    else:

        map_fig = px.scatter_mapbox(
            loc,
            lat="latitude",
            lon="longitude",
            color="arbitrage",
            size="csi",
            hover_name="location_name",
            hover_data=[
                "region",
                "csi",
                "arbitrage",
            ],
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=0,
            zoom=4,
            height=600,
            mapbox_style="open-street-map",
            title="Crop Suitability Arbitrage Map"
        )

    map_fig.update_layout(
        margin=dict(
            l=0,
            r=0,
            t=40,
            b=0
        )
    )

    st.plotly_chart(
        map_fig,
        use_container_width=True
    )


# --------------------------------------------------
# 3. ARBITRAGE FINDER
# --------------------------------------------------

with tabs[2]:

    st.header("Micro-Climate Arbitrage Finder")

    st.write(
        "Find nearby locations with better "
        "crop-growing conditions."
    )

    col1, col2 = st.columns(2)

    selected_location = col1.selectbox(
        "Select Origin Location",
        sorted(loc["location_name"].unique())
    )

    radius = col2.slider(
        "Search Radius (KM)",
        min_value=50,
        max_value=1500,
        value=500,
        step=50
    )

    origin = loc[
        loc["location_name"] == selected_location
    ].iloc[0]

    distance_data = loc.copy()

    distance_data["km"] = distance_data.apply(
        lambda row: haversine(
            origin["latitude"],
            origin["longitude"],
            row["latitude"],
            row["longitude"]
        ),
        axis=1
    ).round(2)

    nearby = distance_data[
        (distance_data["location_name"] != selected_location)
        & (distance_data["km"] <= radius)
    ].copy()

    nearby["csi_gain"] = (
        nearby["csi"] - origin["csi"]
    ).round(2)

    nearby["temp_diff_C"] = (
        nearby["temp"] - origin["temp"]
    ).round(2)

    nearby["humidity_diff"] = (
        nearby["hum"] - origin["hum"]
    ).round(2)

    nearby["rain_diff_mm"] = (
        nearby["rain"] - origin["rain"]
    ).round(2)

    nearby = nearby.sort_values(
        "csi_gain",
        ascending=False
    )

    st.metric(
        f"CSI at {selected_location}",
        f"{origin['csi']:.2f}"
    )

    if nearby.empty:

        st.warning(
            "No nearby locations found within the selected radius."
        )

    else:

        best_nearby = nearby.iloc[0]

        st.success(
            f"Best nearby option: {best_nearby['location_name']} "
            f"({best_nearby['region']}), "
            f"{best_nearby['km']:.1f} km away. "
            f"CSI gain: {best_nearby['csi_gain']:+.2f}."
        )

        st.subheader("Nearby Location Comparison")

        st.dataframe(
            nearby[
                [
                    "location_name",
                    "region",
                    "km",
                    "csi",
                    "csi_gain",
                    "temp_diff_C",
                    "humidity_diff",
                    "rain_diff_mm",
                ]
            ].round(2),
            use_container_width=True,
            hide_index=True
        )

        fig_gain = px.bar(
            nearby.head(15),
            x="location_name",
            y="csi_gain",
            color="csi_gain",
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=0,
            title="CSI Gain Compared with Origin Location"
        )

        st.plotly_chart(
            fig_gain,
            use_container_width=True
        )


# --------------------------------------------------
# 4. CLIMATE AND CSI TRENDS
# --------------------------------------------------

with tabs[3]:

    st.header("Climate and Crop Suitability Trends")

    default_locations = list(
        loc.sort_values(
            "csi",
            ascending=False
        )["location_name"].head(3)
    )

    selected_locations = st.multiselect(
        "Compare Locations",
        sorted(loc["location_name"].unique()),
        default=default_locations
    )

    window = st.slider(
        "Rolling Window (Days)",
        1,
        30,
        7
    )

    trend_data = d[
        d["location_name"].isin(selected_locations)
    ].copy()

    if trend_data.empty:

        st.info("Select at least one location.")

    else:

        trend = (
            trend_data.groupby(
                ["date", "location_name"],
                as_index=False
            )["csi"]
            .mean()
        )

        trend["csi_roll"] = (
            trend.groupby("location_name")["csi"]
            .transform(
                lambda values: values.rolling(
                    window,
                    min_periods=1
                ).mean()
            )
        )

        fig_trend = px.line(
            trend,
            x="date",
            y="csi_roll",
            color="location_name",
            title=f"CSI Trend ({window}-Day Rolling Average)"
        )

        st.plotly_chart(
            fig_trend,
            use_container_width=True
        )

        st.subheader("Weather Variable Trends")

        selected_variable = st.selectbox(
            "Select Weather Variable",
            list(COLS.values())
        )

        variable_data = (
            trend_data.groupby(
                ["date", "location_name"],
                as_index=False
            )[selected_variable]
            .mean()
        )

        fig_weather = px.line(
            variable_data,
            x="date",
            y=selected_variable,
            color="location_name",
            title=f"{selected_variable} Trend"
        )

        st.plotly_chart(
            fig_weather,
            use_container_width=True
        )


# --------------------------------------------------
# 5. SEASONAL ANALYSIS
# --------------------------------------------------

with tabs[4]:

    st.header("Indian Agricultural Seasonal Analysis")

    seasonal_data = (
        d.groupby(
            ["season", "region"],
            as_index=False
        )["csi"]
        .mean()
    )

    fig_season = px.bar(
        seasonal_data,
        x="region",
        y="csi",
        color="season",
        barmode="group",
        title="Crop Suitability by Season and Region"
    )

    st.plotly_chart(
        fig_season,
        use_container_width=True
    )

    monthly_data = (
        d.groupby(
            ["month", "region"],
            as_index=False
        )["csi"]
        .mean()
    )

    fig_heatmap = px.density_heatmap(
        monthly_data,
        x="month",
        y="region",
        z="csi",
        histfunc="avg",
        color_continuous_scale="YlGn",
        title="Monthly Crop Suitability Heatmap"
    )

    st.plotly_chart(
        fig_heatmap,
        use_container_width=True
    )

    st.caption(
        "Kharif: June-October | "
        "Rabi: November-March | "
        "Zaid: April-May."
    )


# --------------------------------------------------
# 6. STATISTICAL ANALYSIS
# --------------------------------------------------

with tabs[5]:

    st.header("Statistical Analysis")

    st.subheader("Weather Variable Correlation")

    correlation_columns = (
        list(COLS.values()) + ["csi"]
    )

    for optional_column in [
        "pressure_mb",
        "wind_kph",
    ]:

        if optional_column in d.columns:
            correlation_columns.insert(
                -1,
                optional_column
            )

    correlation_data = d[
        correlation_columns
    ].copy()

    correlation = correlation_data.corr(
        numeric_only=True
    )

    fig_corr = px.imshow(
        correlation.round(2),
        text_auto=True,
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        title="Weather Variables and CSI Correlation"
    )

    st.plotly_chart(
        fig_corr,
        use_container_width=True
    )

    # One-way ANOVA
    st.subheader(
        "H1: Do regions differ in crop suitability?"
    )

    groups = [
        group["csi"].values
        for _, group in d.groupby("region")
        if len(group) > 1
    ]

    if len(groups) >= 2:

        f_value, p_value = stats.f_oneway(
            *groups
        )

        st.write(
            f"F-statistic: **{f_value:.3f}**"
        )

        st.write(
            f"P-value: **{p_value:.5f}**"
        )

        if p_value < 0.05:

            st.success(
                "Significant difference between regional CSI values."
            )

        else:

            st.info(
                "No statistically significant regional difference detected."
            )

    else:

        st.info(
            "At least two regions with multiple records are required for ANOVA."
        )

    # Welch t-test
    st.subheader(
        "H2: Compare crop suitability between two locations"
    )

    if len(loc) >= 2:

        col_a, col_b = st.columns(2)

        location_a = col_a.selectbox(
            "Location A",
            sorted(loc["location_name"].unique()),
            key="location_a"
        )

        location_b = col_b.selectbox(
            "Location B",
            sorted(loc["location_name"].unique()),
            index=1,
            key="location_b"
        )

        values_a = d[
            d["location_name"] == location_a
        ]["csi"]

        values_b = d[
            d["location_name"] == location_b
        ]["csi"]

        if (
            location_a != location_b
            and len(values_a) > 1
            and len(values_b) > 1
        ):

            t_value, t_p_value = stats.ttest_ind(
                values_a,
                values_b,
                equal_var=False
            )

            st.write(
                f"Mean CSI of {location_a}: "
                f"**{values_a.mean():.2f}**"
            )

            st.write(
                f"Mean CSI of {location_b}: "
                f"**{values_b.mean():.2f}**"
            )

            st.write(
                f"T-statistic: **{t_value:.3f}**"
            )

            st.write(
                f"P-value: **{t_p_value:.5f}**"
            )

        else:

            st.info(
                "Select two different locations with multiple records."
            )

    else:

        st.info(
            "At least two locations are required for comparison."
        )

    # Humidity correlation
    st.subheader(
        "H3: Relationship between humidity and CSI"
    )

    humidity_values = d[COLS["hum"]]

    if (
        len(d) > 2
        and humidity_values.std() > 0
        and d["csi"].std() > 0
    ):

        pearson_r, pearson_p = stats.pearsonr(
            humidity_values,
            d["csi"]
        )

        st.write(
            f"Pearson Correlation: **{pearson_r:.3f}**"
        )

        st.write(
            f"P-value: **{pearson_p:.5f}**"
        )

    else:

        st.info(
            "Insufficient variation for humidity correlation analysis."
        )


# --------------------------------------------------
# 7. DATA QUALITY AND VALIDATION
# --------------------------------------------------

with tabs[6]:

    st.header("Data Quality and Validation")

    st.write(
        "Data preparation includes duplicate removal, "
        "date conversion, missing-value treatment, "
        "and IQR-based outlier clipping."
    )

    st.subheader("Data Cleaning Summary")

    quality_table = pd.DataFrame(
        list(dq.items()),
        columns=["Quality Metric", "Value"]
    )

    st.dataframe(
        quality_table,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Data Dictionary")

    descriptions = {
        "temperature_celsius": "Temperature in degrees Celsius",
        "humidity": "Relative humidity percentage",
        "precip_mm": "Precipitation in millimeters",
        "uv_index": "Ultraviolet radiation index",
    }

    dictionary = pd.DataFrame({
        "Column": list(COLS.values()),
        "Description": [
            descriptions[column]
            for column in COLS.values()
        ],
    })

    st.dataframe(
        dictionary,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Cleaned Dataset Preview")

    st.dataframe(
        d.head(20),
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "⬇️ Download Cleaned Dataset",
        d.to_csv(index=False),
        "atmosync_cleaned_data.csv",
        "text/csv"
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "AtmoSync | Micro-Climate Arbitrage Analytics | "
    "Agricultural Data Analytics Project"
)
