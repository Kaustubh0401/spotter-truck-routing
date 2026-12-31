"""
Risk classification for a single weather checkpoint.

The assessment brief fixes the load rules; the base weather bands below are
the ones documented in the README. They are intentionally simple, ordered
thresholds so a dispatcher can read the table and predict the result.

Levels are integers so routes can be compared numerically:

    0 Low, 1 Moderate, 2 High, 3 Severe, 4 No Travel

Base bands
----------
Wind (mph):        <20 Low | 20-34 Moderate | 35-44 High | 45-54 Severe | >=55 No Travel
Rain (in/hour):    <0.05 Low | 0.05-0.19 Moderate | 0.20-0.49 High | >=0.50 Severe
Snow (in/hour):    0 Low | >0-0.24 Moderate | 0.25-0.99 High | >=1.00 Severe

Checkpoint risk is the worst of the three bands. Load rules then apply on
top and can only raise the level:

    wind >= 55 mph                      -> No Travel, any load
    wind 45-54 mph and load > 30,000 lb -> No Travel
    wind 35-44 mph and load > 40,000 lb -> at least Severe
"""

from dataclasses import dataclass

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = 0, 1, 2, 3, 4
LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"]


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_per_hr: float
    snow_in_per_hr: float


def wind_level(wind_mph: float) -> int:
    if wind_mph >= 55:
        return NO_TRAVEL
    if wind_mph >= 45:
        return SEVERE
    if wind_mph >= 35:
        return HIGH
    if wind_mph >= 20:
        return MODERATE
    return LOW


def rain_level(rain_in_per_hr: float) -> int:
    if rain_in_per_hr >= 0.50:
        return SEVERE
    if rain_in_per_hr >= 0.20:
        return HIGH
    if rain_in_per_hr >= 0.05:
        return MODERATE
    return LOW


def snow_level(snow_in_per_hr: float) -> int:
    if snow_in_per_hr >= 1.00:
        return SEVERE
    if snow_in_per_hr >= 0.25:
        return HIGH
    if snow_in_per_hr > 0:
        return MODERATE
    return LOW


def checkpoint_risk(weather: Weather, load_lb: float) -> tuple[int, str]:
    """Return (level, short reason naming the factor that set the level)."""
    parts = [
        (wind_level(weather.wind_mph), f"wind {weather.wind_mph:.0f} mph"),
        (rain_level(weather.rain_in_per_hr), f"rain {weather.rain_in_per_hr:.2f} in/hr"),
        (snow_level(weather.snow_in_per_hr), f"snow {weather.snow_in_per_hr:.2f} in/hr"),
    ]
    level, reason = max(parts, key=lambda p: p[0])

    # Load rules from the brief. A heavier trailer is pushed around more by
    # crosswind, so the same wind becomes a hard stop at lower speeds.
    if weather.wind_mph >= 55:
        return NO_TRAVEL, f"wind {weather.wind_mph:.0f} mph is a no-travel limit for any load"
    if 45 <= weather.wind_mph < 55 and load_lb > 30_000:
        return NO_TRAVEL, (
            f"wind {weather.wind_mph:.0f} mph with a {load_lb:,.0f} lb load "
            "exceeds the 30,000 lb limit for 45+ mph wind"
        )
    if 35 <= weather.wind_mph < 45 and load_lb > 40_000 and level < SEVERE:
        return SEVERE, (
            f"wind {weather.wind_mph:.0f} mph with a {load_lb:,.0f} lb load "
            "exceeds the 40,000 lb limit for 35+ mph wind"
        )
    return level, reason


def summarise_route(checkpoints: list[dict], spacing_mi: float) -> dict:
    """
    Attribute miles to risk bands. Each checkpoint stands for the segment
    of road around it, so a checkpoint at Severe with 25-mile spacing
    counts as roughly 25 severe miles. The first and last checkpoints sit
    at the endpoints, so they represent half a segment each; the total
    attributed miles therefore tracks the route distance closely.
    """
    severe_mi = high_mi = no_travel_mi = 0.0
    weighted = 0.0
    total_weight = 0.0
    for i, cp in enumerate(checkpoints):
        weight = spacing_mi
        if i in (0, len(checkpoints) - 1) and len(checkpoints) > 1:
            weight = spacing_mi / 2
        level = cp["risk_level"]
        if level >= SEVERE:
            severe_mi += weight
        if level == HIGH:
            high_mi += weight
        if level == NO_TRAVEL:
            no_travel_mi += weight
        weighted += level * weight
        total_weight += weight
    return {
        "severe_miles": round(severe_mi, 1),
        "high_miles": round(high_mi, 1),
        "no_travel_miles": round(no_travel_mi, 1),
        "average_risk": round(weighted / total_weight, 3) if total_weight else 0.0,
        "worst_level": max((c["risk_level"] for c in checkpoints), default=LOW),
    }


def recommendation_key(route: dict) -> tuple:
    """
    Lexicographic ordering: safety first, then time. A route with fewer
    severe miles wins even if it is slower; drive time only breaks ties
    between routes that look equally risky.
    """
    s = route["summary"]
    return (s["severe_miles"], s["high_miles"], s["average_risk"], route["duration_min"])
