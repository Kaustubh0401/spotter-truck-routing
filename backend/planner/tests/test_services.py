from datetime import datetime, timezone

from planner.services import sample_checkpoints, weather_at


def test_sample_checkpoints_spacing():
    # Roughly 1 degree of longitude at the equator, about 69 miles.
    geometry = [[0.0, 0.0], [1.0, 0.0]]
    checkpoints = sample_checkpoints(geometry, spacing_mi=25)
    distances = [c["distance_mi"] for c in checkpoints]
    assert distances[0] == 0
    assert distances[1] == 25
    assert distances[2] == 50
    # Destination is appended even though it is not a full segment away.
    assert distances[-1] > 65


def test_sample_checkpoints_short_route():
    geometry = [[0.0, 0.0], [0.05, 0.0]]  # about 3.5 miles
    checkpoints = sample_checkpoints(geometry, spacing_mi=25)
    assert len(checkpoints) == 2
    assert checkpoints[0]["distance_mi"] == 0


def test_weather_at_picks_nearest_hour():
    series = {
        "time": ["2027-01-01T10:00", "2027-01-01T11:00", "2027-01-01T12:00"],
        "wind_mph": [10, 30, 50],
        "rain_in": [0, 0, 0],
        "snow_in": [0, 0, 0],
    }
    wx = weather_at(series, datetime(2027, 1, 1, 11, 40, tzinfo=timezone.utc))
    assert wx.wind_mph == 50


def test_weather_at_missing_values_are_calm():
    series = {"time": ["2027-01-01T10:00"], "wind_mph": [None], "rain_in": [], "snow_in": []}
    wx = weather_at(series, datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc))
    assert wx.wind_mph == 0
    assert wx.rain_in_per_hr == 0
