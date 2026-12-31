import { useState } from "react";
import PlanForm from "./components/PlanForm";
import RouteCards from "./components/RouteCards";
import RouteMap from "./components/RouteMap";
import { fetchPlan } from "./lib/api";
import { formatDateTime } from "./lib/format";
import { RISK_COLORS, RISK_NAMES, type Plan, type PlanRequest } from "./lib/types";

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [selectedId, setSelectedId] = useState(0);
  const [heatHour, setHeatHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (request: PlanRequest) => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchPlan(request);
      setPlan(result);
      setSelectedId(result.recommended_route_id);
      setHeatHour(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Planning failed. Try again.");
    } finally {
      setLoading(false);
    }
  };

  const heatTime = plan
    ? new Date(new Date(plan.heatmap.start).getTime() + heatHour * 3600_000).toISOString()
    : null;

  return (
    <div className="layout">
      <header className="app-header">
        <h1>Weather-Aware Truck Routing</h1>
        <p>
          Compare up to three routes by the weather the truck will actually meet on the way,
          not the weather at departure.
        </p>
      </header>

      <div className="content">
        <aside className="sidebar">
          <PlanForm loading={loading} onSubmit={handleSubmit} />
          {error && (
            <div className="error-box" role="alert">
              {error}
            </div>
          )}
          {plan && (
            <>
              <div className="recommendation">
                <strong>Recommendation</strong>
                <p>{plan.recommendation_reason}</p>
              </div>
              <RouteCards plan={plan} selectedId={selectedId} onSelect={setSelectedId} />
              <div className="legend">
                <strong>Checkpoint risk</strong>
                <ul>
                  {RISK_NAMES.map((name, i) => (
                    <li key={name}>
                      <span className="legend-dot" style={{ background: RISK_COLORS[i] }} />
                      {name}
                    </li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </aside>

        <main className="map-area">
          {plan ? (
            <>
              <RouteMap plan={plan} selectedId={selectedId} heatHour={heatHour} showHeat={showHeat} />
              <div className="heatmap-controls">
                <label className="heat-toggle">
                  <input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} />
                  Weather risk heatmap
                </label>
                <input
                  type="range"
                  min={0}
                  max={48}
                  step={1}
                  value={heatHour}
                  disabled={!showHeat}
                  onChange={(e) => setHeatHour(Number(e.target.value))}
                  aria-label="Forecast hour"
                />
                <span className="heat-time">
                  {heatTime ? `+${heatHour}h · ${formatDateTime(heatTime)}` : ""}
                </span>
              </div>
              <p className="muted small">
                Heat shows forecast risk along the corridor for the selected hour. Checkpoints on the
                selected route are coloured by risk at the truck's estimated arrival time. Click a
                checkpoint for wind, rain and snow detail.
              </p>
            </>
          ) : (
            <div className="empty-state">
              <h2>Plan a trip to see routes on the map</h2>
              <p>
                Enter an origin, destination, departure time and load weight. The planner fetches up to
                three driving routes, samples the forecast at checkpoints along each one at the truck's
                estimated arrival time, and recommends the route that balances safety against drive time.
              </p>
              <p className="muted">
                Try Chicago, IL to Denver, CO with a 35,000 lb load to see the load rules in action.
              </p>
            </div>
          )}
        </main>
      </div>

      <footer className="app-footer">
        Routes by OSRM, places by Nominatim, forecast by Open-Meteo. Risk bands and load rules are
        documented in the project README.
      </footer>
    </div>
  );
}
