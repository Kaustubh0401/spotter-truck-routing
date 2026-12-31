import pytest

from planner.risk import (
    HIGH,
    LOW,
    MODERATE,
    NO_TRAVEL,
    SEVERE,
    Weather,
    checkpoint_risk,
    recommendation_key,
    summarise_route,
)


@pytest.mark.parametrize(
    "wind,expected",
    [(0, LOW), (19.9, LOW), (20, MODERATE), (34.9, MODERATE),
     (35, HIGH), (44.9, HIGH), (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL)],
)
def test_wind_bands(wind, expected):
    level, _ = checkpoint_risk(Weather(wind, 0, 0), load_lb=0)
    assert level == expected


@pytest.mark.parametrize(
    "rain,expected",
    [(0, LOW), (0.04, LOW), (0.05, MODERATE), (0.19, MODERATE),
     (0.20, HIGH), (0.49, HIGH), (0.50, SEVERE)],
)
def test_rain_bands(rain, expected):
    level, _ = checkpoint_risk(Weather(0, rain, 0), load_lb=0)
    assert level == expected


@pytest.mark.parametrize(
    "snow,expected",
    [(0, LOW), (0.01, MODERATE), (0.24, MODERATE),
     (0.25, HIGH), (0.99, HIGH), (1.0, SEVERE)],
)
def test_snow_bands(snow, expected):
    level, _ = checkpoint_risk(Weather(0, 0, snow), load_lb=0)
    assert level == expected


def test_checkpoint_risk_is_worst_factor():
    level, reason = checkpoint_risk(Weather(10, 0.3, 0), load_lb=10_000)
    assert level == HIGH
    assert "rain" in reason


def test_load_rule_no_travel_any_load_at_55():
    level, _ = checkpoint_risk(Weather(56, 0, 0), load_lb=0)
    assert level == NO_TRAVEL


def test_load_rule_45_mph_over_30000_lb():
    assert checkpoint_risk(Weather(48, 0, 0), load_lb=30_000)[0] == SEVERE
    assert checkpoint_risk(Weather(48, 0, 0), load_lb=30_001)[0] == NO_TRAVEL


def test_load_rule_35_mph_over_40000_lb():
    assert checkpoint_risk(Weather(40, 0, 0), load_lb=40_000)[0] == HIGH
    assert checkpoint_risk(Weather(40, 0, 0), load_lb=40_001)[0] == SEVERE


def test_load_rules_do_not_lower_risk():
    # Heavy rain already makes this Severe; a light load must not soften it.
    level, _ = checkpoint_risk(Weather(40, 0.6, 0), load_lb=5_000)
    assert level == SEVERE


def test_summarise_route_attributes_miles():
    checkpoints = [
        {"risk_level": LOW},
        {"risk_level": SEVERE},
        {"risk_level": HIGH},
        {"risk_level": NO_TRAVEL},
        {"risk_level": LOW},
    ]
    summary = summarise_route(checkpoints, spacing_mi=25)
    assert summary["severe_miles"] == 50.0  # Severe + No Travel checkpoints
    assert summary["high_miles"] == 25.0
    assert summary["no_travel_miles"] == 25.0
    assert summary["worst_level"] == NO_TRAVEL


def _route(severe, high, average, duration):
    return {
        "duration_min": duration,
        "summary": {"severe_miles": severe, "high_miles": high, "average_risk": average},
    }


def test_recommendation_prefers_safety_over_speed():
    fast_but_severe = _route(25, 0, 1.0, 600)
    slow_but_safe = _route(0, 50, 1.2, 700)
    assert min([fast_but_severe, slow_but_safe], key=recommendation_key) is slow_but_safe


def test_recommendation_tie_breaks_on_time():
    a = _route(0, 25, 1.0, 640)
    b = _route(0, 25, 1.0, 610)
    assert min([a, b], key=recommendation_key) is b
