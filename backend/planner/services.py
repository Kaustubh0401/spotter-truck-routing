"""
External data: Nominatim for geocoding, OSRM for routes, Open-Meteo for
hourly weather. All three are key-free public services, which keeps the
assessment runnable by anyone who clones the repo.

Nothing here invents data. If a service is down or a place cannot be
found, PlannerError is raised and the API returns a plain error message.
"""

import hashlib
import math
from datetime import datetime, timedelta, timezone

import requests
from django.core.cache import cache

from .risk import Weather, checkpoint_risk, recommendation_key, summarise_route

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Nominatim asks callers to identify themselves.
HEADERS = {"User-Agent": "spotter-truck-routing/1.0 (assessment project)"}
TIMEOUT = 20
MILES_PER_KM = 0.621371
METERS_PER_MILE = 1609.344


class PlannerError(Exception):
    """User-facing planning failure (bad place, no route, service down)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def geocode(place: str) -> dict:
    key = "geocode:" + hashlib.sha1(place.strip().lower().encode()).hexdigest()
    cached = cache.get(key)
    if cached:
        return cached
    try:
        resp = requests.get(
            NOMINATIM_URL,
            params={"q": place, "format": "jsonv2", "limit": 1},
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        results = resp.json()
    except requests.RequestException:
        raise PlannerError("Place lookup is unavailable right now. Try again in a minute.", 502)
    if not results:
        raise PlannerError(f'Could not find "{place}". Try adding a state, e.g. "Denver, CO".')
    top = results[0]
    result = {
        "name": top.get("display_name", place),
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),
    }
    cache.set(key, result, timeout=60 * 60 * 24)
    return result


def fetch_routes(origin: dict, destination: dict) -> list[dict]:
    coords = f"{origin['lon']},{origin['lat']};{destination['lon']},{destination['lat']}"
    try:
        resp = requests.get(
            f"{OSRM_URL}/{coords}",
            params={"alternatives": 3, "overview": "full", "geometries": "geojson"},
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        payload = resp.json()
    except requests.RequestException:
        raise PlannerError("Routing service is unavailable right now. Try again in a minute.", 502)
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise PlannerError("No driving route found between those places.")
    return payload["routes"]


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def sample_checkpoints(geometry: list[list[float]], spacing_mi: float) -> list[dict]:
    """
    Walk the route polyline and drop a checkpoint every `spacing_mi` miles.
    Geometry from OSRM is [lon, lat] pairs. Each checkpoint records how far
    along the route it sits so the ETA can be derived from total duration.
    """
    points = [(lat, lon) for lon, lat in geometry]
    if len(points) < 2:
        return [{"lat": points[0][0], "lon": points[0][1], "distance_mi": 0.0}] if points else []

    spacing_m = spacing_mi * METERS_PER_MILE
    checkpoints = [{"lat": points[0][0], "lon": points[0][1], "distance_mi": 0.0}]
    travelled = 0.0
    next_at = spacing_m
    for a, b in zip(points, points[1:]):
        segment = haversine_m(a, b)
        while travelled + segment >= next_at and segment > 0:
            frac = (next_at - travelled) / segment
            checkpoints.append(
                {
                    "lat": a[0] + (b[0] - a[0]) * frac,
                    "lon": a[1] + (b[1] - a[1]) * frac,
                    "distance_mi": next_at / METERS_PER_MILE,
                }
            )
            next_at += spacing_m
        travelled += segment
    total_mi = travelled / METERS_PER_MILE
    # Always include the destination, unless a checkpoint already landed on it.
    if len(checkpoints) == 1 or total_mi - checkpoints[-1]["distance_mi"] > spacing_mi * 0.25:
        checkpoints.append({"lat": points[-1][0], "lon": points[-1][1], "distance_mi": total_mi})
    return checkpoints


def fetch_weather(points: list[tuple[float, float]], start: datetime, hours: int) -> list[dict]:
    """
    Hourly weather for many points in as few calls as possible. Open-Meteo
    accepts comma-separated coordinates and returns one object per point.
    Results are cached per rounded coordinate and start date so repeat
    plans and the heatmap slider stay fast.
    """
    end = start + timedelta(hours=hours)
    results: list[dict | None] = [None] * len(points)
    missing: list[int] = []
    for i, (lat, lon) in enumerate(points):
        key = f"wx:{lat:.3f},{lon:.3f}:{start.date()}:{hours}"
        hit = cache.get(key)
        if hit is not None:
            results[i] = hit
        else:
            missing.append(i)

    for chunk_start in range(0, len(missing), 25):
        idx = missing[chunk_start : chunk_start + 25]
        lats = ",".join(f"{points[i][0]:.4f}" for i in idx)
        lons = ",".join(f"{points[i][1]:.4f}" for i in idx)
        try:
            resp = requests.get(
                OPEN_METEO_URL,
                params={
                    "latitude": lats,
                    "longitude": lons,
                    "hourly": "wind_speed_10m,precipitation,snowfall",
                    "wind_speed_unit": "mph",
                    "precipitation_unit": "inch",
                    "timezone": "UTC",
                    "start_date": start.date().isoformat(),
                    "end_date": end.date().isoformat(),
                },
                headers=HEADERS,
                timeout=TIMEOUT,
            )
            if resp.status_code == 429:
                raise PlannerError(
                    "Weather service daily limit reached for this server. Try again later.", 502
                )
            resp.raise_for_status()
            payload = resp.json()
        except PlannerError:
            raise
        except requests.RequestException:
            raise PlannerError("Weather service is unavailable right now. Try again in a minute.", 502)
        # A single location returns an object, several return a list.
        entries = payload if isinstance(payload, list) else [payload]
        if len(entries) != len(idx):
            raise PlannerError("Weather service returned an unexpected response.", 502)
        for i, entry in zip(idx, entries):
            hourly = entry.get("hourly") or {}
            parsed = {
                "time": hourly.get("time", []),
                "wind_mph": hourly.get("wind_speed_10m", []),
                # With precipitation_unit=inch, Open-Meteo reports both
                # precipitation and snowfall in inches (verified against
                # hourly_units in the live response), so no conversion here.
                "rain_in": hourly.get("precipitation", []),
                "snow_in": hourly.get("snowfall", []),
            }
            results[i] = parsed
            lat, lon = points[i]
            cache.set(f"wx:{lat:.3f},{lon:.3f}:{start.date()}:{hours}", parsed, timeout=60 * 30)
    return [r or {"time": [], "wind_mph": [], "rain_in": [], "snow_in": []} for r in results]


def weather_at(series: dict, when: datetime) -> Weather:
    """Hourly value nearest to `when`. Missing values read as calm/dry."""
    times = series.get("time") or []
    if not times:
        return Weather(0.0, 0.0, 0.0)
    target = when.astimezone(timezone.utc).replace(tzinfo=None)
    best_i, best_delta = 0, None
    for i, stamp in enumerate(times):
        try:
            parsed = datetime.fromisoformat(stamp)
        except ValueError:
            continue
        delta = abs((parsed - target).total_seconds())
        if best_delta is None or delta < best_delta:
            best_i, best_delta = i, delta

    def value(key: str) -> float:
        values = series.get(key) or []
        if best_i < len(values) and values[best_i] is not None:
            return float(values[best_i])
        return 0.0

    return Weather(value("wind_mph"), value("rain_in"), value("snow_in"))


def build_plan(origin_name: str, destination_name: str, departure: datetime,
               load_lb: float, spacing_mi: float) -> dict:
    origin = geocode(origin_name)
    destination = geocode(destination_name)
    raw_routes = fetch_routes(origin, destination)

    # First pass: geometry and checkpoints. Weather is fetched for
    # "anchor" points only: checkpoints that round to the same quarter
    # degree (about 17 miles) share one forecast. Forecasts do not change
    # meaningfully over that distance, and sharing keeps us well inside
    # the weather service's free daily allowance on long trips, where
    # three routes at 10-mile spacing would otherwise mean 300+ points.
    prepared = []
    anchors: list[tuple[float, float]] = []
    anchor_index: dict[tuple[float, float], int] = {}

    def anchor_for(lat: float, lon: float) -> int:
        key = (round(lat * 4) / 4, round(lon * 4) / 4)
        if key not in anchor_index:
            anchor_index[key] = len(anchors)
            anchors.append((lat, lon))
        return anchor_index[key]

    for raw in raw_routes:
        geometry = raw["geometry"]["coordinates"]
        checkpoints = sample_checkpoints(geometry, spacing_mi)
        for cp in checkpoints:
            cp["anchor"] = anchor_for(cp["lat"], cp["lon"])
        prepared.append((raw, geometry, checkpoints))

    longest_hours = max(r["duration"] for r in raw_routes) / 3600
    # 49 hours covers the heatmap slider even for the longest drive.
    anchor_weather = fetch_weather(anchors, departure, hours=int(longest_hours) + 49)

    routes = []
    for index, (raw, geometry, checkpoints) in enumerate(prepared):
        distance_mi = raw["distance"] / METERS_PER_MILE
        duration_min = raw["duration"] / 60
        enriched = []
        for cp in checkpoints:
            series = anchor_weather[cp["anchor"]]
            fraction = cp["distance_mi"] / distance_mi if distance_mi else 0
            eta = departure + timedelta(minutes=duration_min * fraction)
            wx = weather_at(series, eta)
            level, reason = checkpoint_risk(wx, load_lb)
            enriched.append(
                {
                    "lat": round(cp["lat"], 5),
                    "lon": round(cp["lon"], 5),
                    "distance_mi": round(cp["distance_mi"], 1),
                    "eta": eta.isoformat(),
                    "wind_mph": round(wx.wind_mph, 1),
                    "rain_in_per_hr": round(wx.rain_in_per_hr, 3),
                    "snow_in_per_hr": round(wx.snow_in_per_hr, 3),
                    "risk_level": level,
                    "reason": reason,
                }
            )
        routes.append(
            {
                "id": index,
                "label": f"Route {chr(65 + index)}",
                "distance_mi": round(distance_mi, 1),
                "duration_min": round(duration_min),
                "eta": (departure + timedelta(minutes=duration_min)).isoformat(),
                # Downsampled polyline: full OSRM geometry can be tens of
                # thousands of points, which the map does not need.
                "geometry": [[round(lat, 5), round(lon, 5)] for lon, lat in geometry[:: max(1, len(geometry) // 800)]],
                "checkpoints": enriched,
                "summary": summarise_route(enriched, spacing_mi),
            }
        )

    recommended = min(routes, key=recommendation_key)
    fastest = min(routes, key=lambda r: r["duration_min"])
    extra = recommended["duration_min"] - fastest["duration_min"]
    s = recommended["summary"]
    if len(routes) == 1:
        why = "Only one driving route was returned for this trip."
    elif recommended["id"] == fastest["id"]:
        why = (
            f"{recommended['label']} is both the fastest option and the lowest risk "
            f"({s['severe_miles']:.0f} severe miles, {s['high_miles']:.0f} high miles)."
        )
    else:
        why = (
            f"{recommended['label']} has {s['severe_miles']:.0f} severe miles and "
            f"{s['high_miles']:.0f} high miles, trading {extra} extra minutes "
            f"against {fastest['label']} for safer conditions."
        )

    return {
        "origin": origin,
        "destination": destination,
        "departure": departure.isoformat(),
        "load_lb": load_lb,
        "spacing_mi": spacing_mi,
        "routes": routes,
        "recommended_route_id": recommended["id"],
        "recommendation_reason": why,
        "heatmap": build_heatmap(anchors, anchor_weather, departure, load_lb),
    }


def build_heatmap(anchors: list, anchor_weather: list, departure: datetime, load_lb: float) -> dict:
    """
    Risk along the corridor for departure +0h..+48h, reusing the anchor
    forecasts already fetched for the checkpoints, so the heatmap costs
    no extra weather calls. The frontend slider only re-renders this
    data; sliding never triggers a network call.
    """
    heat_points = []
    for (lat, lon), series in zip(anchors, anchor_weather):
        scores = []
        for hour in range(49):
            wx = weather_at(series, departure + timedelta(hours=hour))
            level, _ = checkpoint_risk(wx, load_lb)
            # leaflet.heat intensity is 0..1; No Travel should saturate.
            scores.append(round(level / 4, 2))
        heat_points.append({"lat": round(lat, 4), "lon": round(lon, 4), "scores": scores})
    return {"start": departure.isoformat(), "hours": 49, "points": heat_points}
