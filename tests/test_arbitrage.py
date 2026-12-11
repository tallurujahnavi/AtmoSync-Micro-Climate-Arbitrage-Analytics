
"""
Unit tests for src/arbitrage.py
Tests band scoring, suitability index calculation,
Haversine distance, and climate row validation.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from arbitrage import (
    band_score,
    calculate_crop_suitability,
    haversine_distance,
    find_microclimate_arbitrage,
    validate_climate_row,
    CROPS,
)


def test_band_score_inside_ideal():
    scores = band_score(
        np.array([22.0, 25.0, 32.0]),
        lo=22.0,
        hi=32.0,
        tol=10.0,
    )
    assert np.allclose(scores, [1.0, 1.0, 1.0])


def test_band_score_outside_tolerance():
    scores = band_score(
        np.array([10.0, 45.0]),
        lo=22.0,
        hi=32.0,
        tol=10.0,
    )
    assert np.allclose(scores, [0.0, 0.0])


def test_band_score_partial_linear_decay():
    score = band_score(
        np.array([37.0]),
        lo=22.0,
        hi=32.0,
        tol=10.0,
    )
    assert np.isclose(score[0], 0.5)


def test_calculate_crop_suitability():
    sample_data = pd.DataFrame({
        "temperature_celsius": [25.0, 38.0],
        "humidity": [75.0, 30.0],
        "precip_mm": [5.0, 20.0],
        "uv_index": [6.0, 11.0],
    })

    csi = calculate_crop_suitability(sample_data, crop="Rice")

    assert len(csi) == 2
    assert csi.iloc[0] == 100.0
    assert csi.iloc[1] < csi.iloc[0]


def test_haversine_distance():
    dist = haversine_distance(
        12.97, 77.59,
        12.30, 76.64,
    )
    assert 120.0 < dist < 140.0


def test_find_microclimate_arbitrage():
    loc_summary = pd.DataFrame([
        {
            "location_name": "Bengaluru",
            "latitude": 12.97,
            "longitude": 77.59,
            "csi": 72.0,
            "temp": 24.0,
            "hum": 65.0,
            "rain": 2.0,
        },
        {
            "location_name": "Mysore",
            "latitude": 12.30,
            "longitude": 76.64,
            "csi": 85.0,
            "temp": 26.0,
            "hum": 70.0,
            "rain": 4.0,
        },
        {
            "location_name": "Delhi",
            "latitude": 28.61,
            "longitude": 77.20,
            "csi": 50.0,
            "temp": 35.0,
            "hum": 40.0,
            "rain": 1.0,
        },
    ])

    origin, candidates = find_microclimate_arbitrage(
        loc_summary,
        origin_location="Bengaluru",
        max_radius_km=300.0,
    )

    assert origin["location_name"] == "Bengaluru"
    assert len(candidates) == 1
    assert candidates.iloc[0]["location_name"] == "Mysore"
    assert candidates.iloc[0]["csi_gain"] == 13.0


# Climate row validation tests

def test_validate_climate_row_valid_values():
    row = {
        "temperature_celsius": 25.0,
        "humidity": 70.0,
        "precip_mm": 5.0,
        "uv_index": 6.0,
    }

    assert validate_climate_row(row) == []


def test_validate_climate_row_boundary_values():
    row = {
        "temperature_celsius": -90.0,
        "humidity": 0.0,
        "rain_mm": 0.0,
        "uv_index": 0.0,
    }

    assert validate_climate_row(row) == []

    row["temperature_celsius"] = 60.0
    row["humidity"] = 100.0
    row["uv_index"] = 20.0

    assert validate_climate_row(row) == []


def test_validate_climate_row_temperature_out_of_range():
    low_row = {
        "temperature_celsius": -91.0,
        "humidity": 70.0,
        "precip_mm": 5.0,
        "uv_index": 6.0,
    }

    high_row = {
        "temperature_celsius": 61.0,
        "humidity": 70.0,
        "precip_mm": 5.0,
        "uv_index": 6.0,
    }

    assert any(
        "temperature_celsius" in error
        for error in validate_climate_row(low_row)
    )

    assert any(
        "temperature_celsius" in error
        for error in validate_climate_row(high_row)
    )


def test_validate_climate_row_invalid_humidity():
    row = {
        "temperature_celsius": 25.0,
        "humidity": 101.0,
        "precip_mm": 5.0,
        "uv_index": 6.0,
    }

    assert any(
        "humidity" in error
        for error in validate_climate_row(row)
    )


def test_validate_climate_row_infinite_values():
    row = {
        "temperature_celsius": float("inf"),
        "humidity": 70.0,
        "precip_mm": 5.0,
        "uv_index": 6.0,
    }

    assert any(
        "temperature_celsius" in error
        for error in validate_climate_row(row)
    )


if __name__ == "__main__":
    print("Run tests using: py -3.13 -m pytest -v")
