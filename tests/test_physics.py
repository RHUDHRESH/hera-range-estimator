"""Route geometry smoke tests."""

import numpy as np

from hera.route import Route, haversine, load_sample_route, smooth_elevation


def test_haversine_nonzero():
    d = haversine(13.08, 80.27, 13.09, 80.28)
    assert d > 100


def test_smooth_elevation_reduces_noise():
    x = np.linspace(0, 10, 21)
    noisy = x + np.array([((-1) ** i) * 0.5 for i in range(21)])
    smooth = smooth_elevation(noisy, window=7)
    assert np.std(np.diff(smooth)) < np.std(np.diff(noisy))


def test_load_sample_routes():
    flat = load_sample_route("flat_20km")
    grade = load_sample_route("grade_5p5_20km")
    assert flat.total_distance_km > 19.0
    assert grade.total_distance_km > 19.0
    mean_g = np.mean([s.grade for s in grade.segments])
    assert mean_g > 0.04
