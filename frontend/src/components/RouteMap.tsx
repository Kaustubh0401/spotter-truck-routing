import L from "leaflet";
import "leaflet.heat";
import { useEffect, useMemo } from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import { formatDateTime } from "../lib/format";
import { RISK_COLORS, RISK_NAMES, ROUTE_COLORS, type Plan } from "../lib/types";

interface Props {
  plan: Plan;
  selectedId: number;
  heatHour: number; // 0..48, hours after departure
  showHeat: boolean;
}

function FitBounds({ plan }: { plan: Plan }) {
  const map = useMap();
  useEffect(() => {
    const points = plan.routes.flatMap((r) => r.geometry);
    if (points.length) {
      map.fitBounds(L.latLngBounds(points), { padding: [30, 30] });
    }
  }, [map, plan]);
  return null;
}

function HeatLayer({ plan, heatHour }: { plan: Plan; heatHour: number }) {
  const map = useMap();
  // Scores for all 49 hours arrive with the plan, so moving the slider is
  // a pure re-render of cached data. No request is made per slide.
  const data = useMemo(
    () =>
      plan.heatmap.points
        .map((p) => [p.lat, p.lon, p.scores[heatHour] ?? 0] as [number, number, number])
        .filter(([, , score]) => score > 0),
    [plan, heatHour],
  );
  useEffect(() => {
    const layer = (L as unknown as { heatLayer: (pts: [number, number, number][], opts: object) => L.Layer })
      .heatLayer(data, {
        radius: 28,
        blur: 18,
        maxZoom: 8,
        gradient: { 0.25: "#c49002", 0.5: "#e65100", 0.75: "#b71c1c", 1.0: "#4a148c" },
      })
      .addTo(map);
    return () => {
      map.removeLayer(layer);
    };
  }, [map, data]);
  return null;
}

export default function RouteMap({ plan, selectedId, heatHour, showHeat }: Props) {
  const selected = plan.routes.find((r) => r.id === selectedId) ?? plan.routes[0];
  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} className="map" scrollWheelZoom>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitBounds plan={plan} />
      {showHeat && <HeatLayer plan={plan} heatHour={heatHour} />}
      {plan.routes.map((route) => (
        <Polyline
          key={route.id}
          positions={route.geometry}
          pathOptions={{
            color: ROUTE_COLORS[route.id % ROUTE_COLORS.length],
            weight: route.id === selectedId ? 5 : 3,
            opacity: route.id === selectedId ? 0.95 : 0.45,
          }}
        />
      ))}
      {selected.checkpoints.map((cp, i) => (
        <CircleMarker
          key={i}
          center={[cp.lat, cp.lon]}
          radius={6}
          pathOptions={{
            color: "#ffffff",
            weight: 1.5,
            fillColor: RISK_COLORS[cp.risk_level],
            fillOpacity: 0.95,
          }}
        >
          <Popup>
            <strong>
              {selected.label} · mile {cp.distance_mi.toFixed(0)}
            </strong>
            <br />
            ETA {formatDateTime(cp.eta)}
            <br />
            Risk: {RISK_NAMES[cp.risk_level]} ({cp.reason})
            <br />
            Wind {cp.wind_mph.toFixed(0)} mph · rain {cp.rain_in_per_hr.toFixed(2)} in/hr · snow{" "}
            {cp.snow_in_per_hr.toFixed(2)} in/hr
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
