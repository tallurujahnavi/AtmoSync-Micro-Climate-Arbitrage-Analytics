"""
AtmoSync - Micro Climate Arbitrage Analytics
Crop suitability scoring, climate validation and spatial analysis.
"""

import numpy as np
import pandas as pd
from scipy import stats


# ============================================================
# CROP CLIMATE REQUIREMENTS
# ============================================================

CROPS = {
    "Rice": {
    "temp": (25, 5),
    "humidity": (75, 15),
    "rain": (5, 5),
    "uv": (6, 2),
},
    "Wheat": {
        "temp": (20, 5),
        "humidity": (55, 15),
        "rain": (100, 50),
        "uv": (5, 2),
    },
    "Maize": {
        "temp": (25, 5),
        "humidity": (65, 15),
        "rain": (150, 75),
        "uv": (6, 2),
    },
    "Cotton": {
        "temp": (30, 5),
        "humidity": (60, 15),
        "rain": (100, 50),
        "uv": (7, 2),
    },
    "Sugarcane": {
        "temp": (30, 5),
        "humidity": (75, 15),
        "rain": (250, 100),
        "uv": (6, 2),
    },
    "Groundnut": {
        "temp": (28, 5),
        "humidity": (60, 15),
        "rain": (100, 50),
        "uv": (6, 2),
    },
    "Soybean": {
        "temp": (25, 5),
        "humidity": (70, 15),
        "rain": (150, 75),
        "uv": (6, 2),
    },
    "Tomato": {
        "temp": (24, 5),
        "humidity": (65, 15),
        "rain": (100, 50),
        "uv": (5, 2),
    },
}

def band_score(value, lo, hi, tol):
    """
    Vectorized climate band scoring.
    Ideal range score = 1.0.
    Outside the ideal range, score decays linearly
    within the tolerance.
    """

    values = np.asarray(value, dtype=float)

    if tol <= 0:
        return np.where(
            (values >= lo) & (values <= hi),
            1.0,
            0.0,
        )

    lower_score = np.clip(
        1.0 - (lo - values) / tol,
        0.0,
        1.0,
    )

    upper_score = np.clip(
        1.0 - (values - hi) / tol,
        0.0,
        1.0,
    )

    scores = np.where(
        values < lo,
        lower_score,
        np.where(
            values > hi,
            upper_score,
            1.0,
        ),
    )

    return scores

def calculate_crop_suitability(
    row,
    crop_name=None,
    crop=None,
):
    """
    Calculate Crop Suitability Index for climate data.
    Supports both a single row and a dataframe.
    """

    if crop is not None:
        crop_name = crop

    if crop_name not in CROPS:
        raise ValueError(
            f"Unknown crop: {crop_name}"
        )

    crop_data = CROPS[crop_name]

    def score_row(data):
        temp = data["temperature_celsius"]
        humidity = data["humidity"]

        rainfall = data.get(
            "precip_mm",
            data.get("rain_mm"),
        )

        uv = data["uv_index"]

        if rainfall is None:
            raise KeyError(
                "Missing rainfall column: precip_mm or rain_mm"
            )

        scores = [
            band_score(
                temp,
                crop_data["temp"][0] - crop_data["temp"][1],
                crop_data["temp"][0] + crop_data["temp"][1],
                crop_data["temp"][1],
            ),
            band_score(
                humidity,
                crop_data["humidity"][0] - crop_data["humidity"][1],
                crop_data["humidity"][0] + crop_data["humidity"][1],
                crop_data["humidity"][1],
            ),
            band_score(
                rainfall,
                crop_data["rain"][0] - crop_data["rain"][1],
                crop_data["rain"][0] + crop_data["rain"][1],
                crop_data["rain"][1],
            ),
            band_score(
                uv,
                crop_data["uv"][0] - crop_data["uv"][1],
                crop_data["uv"][0] + crop_data["uv"][1],
                crop_data["uv"][1],
            ),
        ]

        return np.mean(scores, axis=0)

    if isinstance(row, pd.DataFrame):
        result = row.copy()

    result["CSI"] = score_row(result) * 100
    return result["CSI"]

    if isinstance(row, pd.Series):
        return float(score_row(row) * 100)

    return score_row(row)


# ============================================================
# HAVERSINE DISTANCE
# ============================================================

def haversine_distance(lat1, lon1, lat2, lon2) -> float:
    """
    Calculate the great-circle distance between two geographic
    coordinates using the Haversine formula.

    Returns distance in kilometers.
    """

    def convert_scalar(value):
        arr = np.asarray(value)

        if arr.size != 1:
            raise ValueError(
                "Each coordinate must contain exactly one value."
            )

        return float(arr.reshape(-1)[0])

    lat1, lon1, lat2, lon2 = map(
        convert_scalar,
        [lat1, lon1, lat2, lon2],
    )

    coordinates = [lat1, lon1, lat2, lon2]

    if not all(np.isfinite(value) for value in coordinates):
        raise ValueError(
            "Coordinates must be finite numeric values."
        )

    if not (-90 <= lat1 <= 90 and -90 <= lat2 <= 90):
        raise ValueError(
            "Latitude must be between -90 and 90 degrees."
        )

    if not (-180 <= lon1 <= 180 and -180 <= lon2 <= 180):
        raise ValueError(
            "Longitude must be between -180 and 180 degrees."
        )

    p = np.pi / 180.0

    dlat = (lat2 - lat1) * p
    dlon = (lon2 - lon1) * p

    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1 * p)
        * np.cos(lat2 * p)
        * np.sin(dlon / 2.0) ** 2
    )

    a = np.clip(a, 0.0, 1.0)

    c = 2.0 * np.arctan2(
        np.sqrt(a),
        np.sqrt(1.0 - a),
    )

    return float(6371.0 * c)


# ============================================================
# REGIONAL ANOVA
# ============================================================

def run_regional_anova(
    df,
    group_column,
    value_column,
):
    """
    Perform one-way ANOVA across regional groups.

    Returns a dictionary containing F-statistic, p-value
    and interpretation.
    """

    if group_column not in df.columns:
        raise KeyError(
            f"Group column '{group_column}' not found."
        )

    if value_column not in df.columns:
        raise KeyError(
            f"Value column '{value_column}' not found."
        )

    cleaned = df[[group_column, value_column]].copy()

    cleaned[value_column] = pd.to_numeric(
        cleaned[value_column],
        errors="coerce",
    )

    cleaned = cleaned.dropna()

    groups = [
        group[value_column].to_numpy(dtype=float)
        for _, group in cleaned.groupby(group_column)
    ]

    groups = [
        group for group in groups
        if len(group) >= 2
    ]

    if len(groups) < 2:
        return {
            "f_statistic": None,
            "p_value": None,
            "interpretation": (
                "Insufficient groups for ANOVA."
            ),
        }

    try:
        f_statistic, p_value = stats.f_oneway(*groups)

    except ValueError as exc:
        return {
            "f_statistic": None,
            "p_value": None,
            "interpretation": str(exc),
        }

    if not np.isfinite(f_statistic) or not np.isfinite(p_value):
        return {
            "f_statistic": None,
            "p_value": None,
            "interpretation": (
                "ANOVA returned non-finite results."
            ),
        }

    if p_value < 0.05:
        interpretation = (
            "Statistically significant differences "
            "exist between regional groups."
        )
    else:
        interpretation = (
            "No statistically significant differences "
            "were detected between regional groups."
        )

    return {
        "f_statistic": float(f_statistic),
        "p_value": float(p_value),
        "interpretation": interpretation,
    }


# ============================================================
# CROP SUITABILITY FOR ALL CROPS
# ============================================================

def calculate_all_crop_scores(row):
    """
    Calculate suitability scores for all available crops
    for a single climate observation.
    """

    results = {}

    for crop_name in CROPS:
        results[crop_name] = calculate_crop_suitability(
            row,
            crop_name,
        )

    return results


# ============================================================
# CROP RANKING
# ============================================================

def rank_crops(row):
    """
    Rank crops from highest to lowest climate suitability.
    """

    scores = calculate_all_crop_scores(row)

    ranking = sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    return ranking


# ============================================================
# ARBITRAGE SCORE
# ============================================================

def calculate_arbitrage_score(
    location_score,
    regional_average,
):
    """
    Calculate climate suitability arbitrage.

    Arbitrage Score = Location CSI - Regional Average CSI

    This is a climate suitability comparison and not a
    financial profit or agricultural yield prediction.
    """

    location_score = float(location_score)
    regional_average = float(regional_average)

    if not np.isfinite(location_score):
        raise ValueError(
            "Location score must be finite."
        )

    if not np.isfinite(regional_average):
        raise ValueError(
            "Regional average must be finite."
        )

    return round(
        location_score - regional_average,
        2,
    )


# ============================================================
# REGIONAL AVERAGE
# ============================================================

def calculate_regional_average(
    df,
    score_column,
):
    """
    Calculate the mean suitability score for a region.
    """

    if score_column not in df.columns:
        raise KeyError(
            f"Score column '{score_column}' not found."
        )

    values = pd.to_numeric(
        df[score_column],
        errors="coerce",
    ).dropna()

    if values.empty:
        return 0.0

    return float(values.mean())


# ============================================================
# CLIMATE DATA VALIDATION
# ============================================================


def validate_climate_row(row):
    """
    Validate climate values in a single data row.

    Checks missing, non-numeric, infinite and out-of-range
    climate values. Supports rain_mm and precip_mm.
    """

    errors = []

    required_columns = [
        "temperature_celsius",
        "humidity",
        "uv_index",
    ]

    for column in required_columns:
        if column not in row:
            errors.append(f"Missing column: {column}")

    rainfall_column = None

    if "precip_mm" in row:
        rainfall_column = "precip_mm"
    elif "rain_mm" in row:
        rainfall_column = "rain_mm"
    else:
        errors.append(
            "Missing rainfall column: precip_mm or rain_mm"
        )

    validation_ranges = {
        "temperature_celsius": (-90, 60),
        "humidity": (0, 100),
        "uv_index": (0, 20),
    }

    if rainfall_column is not None:
        validation_ranges[rainfall_column] = (0, None)

    for column, (minimum, maximum) in validation_ranges.items():

        if column not in row:
            continue

        try:
            value = float(row[column])

            if not np.isfinite(value):
                errors.append(
                    f"{column} must be a finite number."
                )
                continue

            if value < minimum:
                errors.append(
                    f"{column} must be at least {minimum}."
                )

            if maximum is not None and value > maximum:
                errors.append(
                    f"{column} must not exceed {maximum}."
                )

        except (TypeError, ValueError):
            errors.append(
                f"{column} must be numeric."
            )

    return errors


# ============================================================
# SUITABILITY CLASSIFICATION
# ============================================================

def classify_suitability(score):
    """
    Convert numerical suitability score into a category.
    """

    score = float(score)

    if not np.isfinite(score):
        return "Invalid"

    if score >= 80:
        return "Excellent"

    if score >= 60:
        return "Good"

    if score >= 40:
        return "Moderate"

    if score >= 20:
        return "Low"

    return "Poor"


# ============================================================
# DATAFRAME CROP SCORING
# ============================================================

def add_crop_suitability_column(
    df,
    crop_name,
):
    """
    Add crop suitability score to a dataframe.
    """

    if crop_name not in CROPS:
        raise ValueError(
            f"Unknown crop: {crop_name}"
        )

    result = df.copy()

    result["CSI"] = result.apply(
        lambda row: calculate_crop_suitability(
            row,
            crop_name,
        ),
        axis=1,
    )

    result["Suitability_Category"] = result[
        "CSI"
    ].apply(classify_suitability)

    return result


# ============================================================
# DISTANCE COLUMN
# ============================================================

def add_distance_column(
    df,
    reference_latitude,
    reference_longitude,
):
    """
    Add distance from a reference location to each
    dataframe row.
    """

    required_columns = [
        "latitude",
        "longitude",
    ]

    for column in required_columns:
        if column not in df.columns:
            raise KeyError(
                f"Missing coordinate column: {column}"
            )

    result = df.copy()

    result["km"] = result.apply(
        lambda row: haversine_distance(
            reference_latitude,
            reference_longitude,
            row["latitude"],
            row["longitude"],
        ),
        axis=1,
    )

    result["km"] = result["km"].round(2)

    return result


# ============================================================
# DATA SUMMARY
# ============================================================

def get_climate_summary(df):
    """
    Return descriptive statistics for climate indicators.
    """

    climate_columns = [
        "temperature_celsius",
        "humidity",
        "rain_mm",
        "uv_index",
    ]

    available_columns = [
        column
        for column in climate_columns
        if column in df.columns
    ]

    if not available_columns:
        return pd.DataFrame()

    return df[available_columns].describe()


# ============================================================
# TOP SUITABLE LOCATIONS
# ============================================================

def get_top_suitable_locations(
    df,
    crop_name,
    top_n=10,
):
    """
    Return locations sorted by crop suitability.
    """

    scored_df = add_crop_suitability_column(
        df,
        crop_name,
    )

    if "location_name" not in scored_df.columns:
        if "name" in scored_df.columns:
            scored_df["location_name"] = (
                scored_df["name"]
            )
        else:
            scored_df["location_name"] = (
                scored_df.index.astype(str)
            )

    return scored_df.sort_values(
        by="CSI",
        ascending=False,
    ).head(top_n)


# ============================================================
# END OF ARBITRAGE MODULE
# ============================================================

# ============================================================
# MICROCLIMATE ARBITRAGE FINDER
# ============================================================

def find_microclimate_arbitrage(
    loc_summary,
    origin_location,
    max_radius_km=300.0,
):
    """
    Find nearby locations with higher crop suitability
    than the selected origin location.

    Returns:
        origin: Selected origin row.
        candidates: Nearby locations with higher CSI.
    """

    required_columns = [
        "location_name",
        "latitude",
        "longitude",
        "csi",
    ]

    for column in required_columns:
        if column not in loc_summary.columns:
            raise KeyError(
                f"Missing required column: {column}"
            )

    if max_radius_km < 0:
        raise ValueError(
            "Maximum radius cannot be negative."
        )

    origin_matches = loc_summary[
        loc_summary["location_name"] == origin_location
    ]

    if origin_matches.empty:
        raise ValueError(
            f"Origin location '{origin_location}' not found."
        )

    origin = origin_matches.iloc[0]

    candidates = loc_summary[
        loc_summary["location_name"] != origin_location
    ].copy()

    candidates["distance_km"] = candidates.apply(
        lambda row: haversine_distance(
            origin["latitude"],
            origin["longitude"],
            row["latitude"],
            row["longitude"],
        ),
        axis=1,
    )

    candidates["csi_gain"] = (
        candidates["csi"] - origin["csi"]
    )

    candidates = candidates[
        (candidates["distance_km"] <= max_radius_km)
        & (candidates["csi_gain"] > 0)
    ].copy()

    candidates = candidates.sort_values(
        by="csi_gain",
        ascending=False,
    ).reset_index(drop=True)

    return origin, candidates
