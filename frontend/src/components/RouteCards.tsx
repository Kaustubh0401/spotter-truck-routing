import { formatDateTime, formatDuration } from "../lib/format";
import { RISK_COLORS, RISK_NAMES, ROUTE_COLORS, type Plan } from "../lib/types";

interface Props {
  plan: Plan;
  selectedId: number;
  onSelect: (id: number) => void;
}

export default function RouteCards({ plan, selectedId, onSelect }: Props) {
  return (
    <div className="route-cards">
      {plan.routes.map((route) => {
        const s = route.summary;
        const recommended = route.id === plan.recommended_route_id;
        return (
          <button
            key={route.id}
            type="button"
            className={`route-card${route.id === selectedId ? " selected" : ""}`}
            onClick={() => onSelect(route.id)}
          >
            <span className="route-card-head">
              <span className="route-swatch" style={{ background: ROUTE_COLORS[route.id % ROUTE_COLORS.length] }} />
              <strong>{route.label}</strong>
              {recommended && <span className="badge">Recommended</span>}
            </span>
            <span className="route-card-line">
              {route.distance_mi.toLocaleString()} mi · {formatDuration(route.duration_min)} · arrives{" "}
              {formatDateTime(route.eta)}
            </span>
            <span className="route-card-line">
              Worst conditions:{" "}
              <span style={{ color: RISK_COLORS[s.worst_level], fontWeight: 600 }}>
                {RISK_NAMES[s.worst_level]}
              </span>
            </span>
            <span className="route-card-line muted">
              {s.severe_miles.toFixed(0)} severe mi · {s.high_miles.toFixed(0)} high mi
              {s.no_travel_miles > 0 && <> · {s.no_travel_miles.toFixed(0)} no-travel mi</>}
            </span>
          </button>
        );
      })}
      {plan.routes.length < 3 && (
        <p className="muted small">
          The routing service returned {plan.routes.length} route{plan.routes.length === 1 ? "" : "s"} for
          this trip; short or single-highway trips often have fewer alternatives.
        </p>
      )}
    </div>
  );
}
