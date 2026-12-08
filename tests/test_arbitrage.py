"""
Unit tests for src/arbitrage.py
Tests band scoring, suitability index calculation, and Haversine distance.
"""

import sys
import unittest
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
)


class TestArbitrage(unittest.TestCase):

    def test_band_score_inside_ideal(self):
        scores = band_score(np.array([22.0, 25.0, 32.0]), lo=22.0, hi=32.0, tol=10.0)
        self.assertTrue(np.allclose(scores, [1.0, 1.0, 1.0]))

    def test_band_score_outside_tolerance(self):
        scores = band_score(np.array([10.0, 45.0]), lo=22.0, hi=32.0, tol=10.0)
        self.assertTrue(np.allclose(scores, [0.0, 0.0]))

    def test_band_score_partial_linear_decay(self):
        score = band_score(np.array([37.0]), lo=22.0, hi=32.0, tol=10.0)
        self.assertTrue(np.isclose(score[0], 0.5))

    def test_calculate_crop_suitability(self):
        sample_data = pd.DataFrame({
            "temperature_celsius": [25.0, 38.0],
            "humidity": [75.0, 30.0],
            "precip_mm": [5.0, 20.0],
            "uv_index": [6.0, 11.0],
        })
        csi = calculate_crop_suitability(sample_data, crop="Rice")
        self.assertEqual(len(csi), 2)
        self.assertEqual(csi.iloc[0], 100.0)
        self.assertLess(csi.iloc[1], csi.iloc[0])

    def test_haversine_distance(self):
        dist = haversine_distance(12.97, 77.59, 12.30, 76.64)
        self.assertTrue(120.0 < dist < 140.0)

    def test_find_microclimate_arbitrage(self):
        loc_summary = pd.DataFrame([
            {"location_name": "Bengaluru", "latitude": 12.97, "longitude": 77.59, "csi": 72.0, "temp": 24.0, "hum": 65.0, "rain": 2.0},
            {"location_name": "Mysore", "latitude": 12.30, "longitude": 76.64, "csi": 85.0, "temp": 26.0, "hum": 70.0, "rain": 4.0},
            {"location_name": "Delhi", "latitude": 28.61, "longitude": 77.20, "csi": 50.0, "temp": 35.0, "hum": 40.0, "rain": 1.0},
        ])
        origin, candidates = find_microclimate_arbitrage(loc_summary, origin_location="Bengaluru", max_radius_km=300.0)
        self.assertEqual(origin["location_name"], "Bengaluru")
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates.iloc[0]["location_name"], "Mysore")
        self.assertEqual(candidates.iloc[0]["csi_gain"], 13.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
