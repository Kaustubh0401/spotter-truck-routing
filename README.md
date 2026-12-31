# Weather-Aware Truck Routing

A dispatch planning tool that compares up to three driving routes by the
weather the truck will actually meet along the way — not the weather at
departure time. Built with React (frontend) and Django REST Framework
(backend).

Given an origin, destination, departure time and load weight, the planner:

1. Geocodes both places (Nominatim) and fetches up to three route
   alternatives (OSRM).
2. Drops weather checkpoints every 10, 25 or 50 miles along each route.
3. For each checkpoint, estimates when the truck arrives there
   (`departure + distance fraction × route duration`) and reads the
   hourly forecast for that place and hour (Open-Meteo).
4. Classifies each checkpoint's risk from wind, rain and snow, then
   applies load-based wind limits.
5. Recommends one route, balancing safety against drive time, and
   explains the choice in one line.
6. Shows a corridor risk heatmap with a 0–48 hour slider so a dispatcher
   can see whether leaving later would help.

## Risk model

Levels: Low (0), Moderate (1), High (2), Severe (3), No Travel (4).
A checkpoint's risk is the worst of its three weather bands:

| Factor | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | < 20 | 20–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/hr) | < 0.05 | 0.05–0.19 | 0.20–0.49 | ≥ 0.50 | — |
| Snow (in/hr) | 0 | > 0–0.24 | 0.25–0.99 | ≥ 1.00 | — |

Load rules apply on top and can only raise the level:

- Wind ≥ 55 mph is No Travel for any load.
- Wind 45–54 mph with a load over 30,000 lb is No Travel.
- Wind 35–44 mph with a load over 40,000 lb is at least Severe.

Each checkpoint represents the segment of road around it, so route
summaries report severe miles and high miles, not just checkpoint counts.
The recommendation is lexicographic: fewest severe miles, then fewest
high miles, then lowest average risk, then shortest drive time. Safety
wins over speed; time only breaks ties between equally risky routes.

## Architecture

```
frontend/   React + Vite + TypeScript, Leaflet map, leaflet.heat
backend/    Django + DRF, one endpoint: POST /api/plan
```

Backend modules:

- `planner/risk.py` — the risk table, load rules, route summaries and
  recommendation ordering. Pure functions, fully unit-tested.
- `planner/services.py` — Nominatim/OSRM/Open-Meteo clients, checkpoint
  sampling along the route geometry, ETA calculation, heatmap assembly.
- `planner/views.py` — request validation and the API endpoint.

Design choices worth noting:

- **Weather anchors.** Checkpoints that fall in the same quarter-degree
  grid cell (about 17 miles) share one forecast. Forecasts do not change
  meaningfully over that distance, and sharing keeps long trips inside
  the weather service's free daily allowance. The heatmap reuses the same
  anchor forecasts, so it costs no extra weather calls.
- **The slider never calls the network.** All 49 hours of heatmap scores
  arrive with the plan; moving the slider only re-renders cached data.
- **No invented data.** If a place cannot be found, no route exists, or
  a service is down, the API returns a plain error and the UI shows it.
- **Units are handled once.** Open-Meteo is asked for mph and inches
  directly (`wind_speed_unit=mph`, `precipitation_unit=inch`), which also
  makes snowfall come back in inches, so no conversion code can drift.

## Running locally

Backend (Python 3.12):

```bash
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python manage.py runserver   # http://127.0.0.1:8000
.venv/bin/python -m pytest -q          # 37 tests
```

Frontend (Node 20+):

```bash
cd frontend
npm install
npm run dev                            # http://127.0.0.1:5173
```

Vite proxies `/api` to Django in development. For production, set
`VITE_API_BASE` to the deployed backend URL (see `frontend/.env.example`)
and `CORS_ALLOWED_ORIGINS` on the backend if you want to restrict CORS.

Try Chicago, IL to Denver, CO with a 35,000 lb load: it is a long route
where the load rules visibly matter when the plains are windy.

## Deployment notes

- Frontend: any static host (Vercel config included). Build command
  `npm run build`, output `frontend/dist`.
- Backend: any Python host (Render config included). Start command:
  `gunicorn config.wsgi`. Set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, and
  `DJANGO_ALLOWED_HOSTS`.
- OSRM sometimes returns fewer than three alternatives, especially on
  short or single-highway trips. The UI says so instead of padding the
  list.

## Limitations

- ETAs assume a constant average speed over the whole route; rest stops,
  traffic and terrain are not modelled.
- Weather is sampled at the nearest forecast hour, and checkpoints share
  anchor forecasts within about 17 miles.
- The public OSRM/Nominatim/Open-Meteo services are rate-limited; the
  backend caches geocoding for a day and weather for 30 minutes, but a
  busy deployment should use paid or self-hosted equivalents.
