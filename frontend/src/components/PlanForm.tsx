import { useState } from "react";
import { defaultDeparture } from "../lib/format";
import type { PlanRequest } from "../lib/types";

interface Props {
  loading: boolean;
  onSubmit: (request: PlanRequest) => void;
}

export default function PlanForm({ loading, onSubmit }: Props) {
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Denver, CO");
  const [departure, setDeparture] = useState(defaultDeparture());
  const [loadLb, setLoadLb] = useState(35000);
  const [spacingMi, setSpacingMi] = useState(25);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      departure: new Date(departure).toISOString(),
      load_lb: loadLb,
      spacing_mi: spacingMi,
    });
  };

  return (
    <form className="plan-form" onSubmit={submit}>
      <label>
        Origin
        <input value={origin} onChange={(e) => setOrigin(e.target.value)} required placeholder="Chicago, IL" />
      </label>
      <label>
        Destination
        <input value={destination} onChange={(e) => setDestination(e.target.value)} required placeholder="Denver, CO" />
      </label>
      <label>
        Departure
        <input type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} required />
      </label>
      <label>
        Load weight (lb)
        <input
          type="number"
          min={0}
          max={200000}
          step={500}
          value={loadLb}
          onChange={(e) => setLoadLb(Number(e.target.value))}
          required
        />
      </label>
      <label>
        Weather checkpoints
        <select value={spacingMi} onChange={(e) => setSpacingMi(Number(e.target.value))}>
          <option value={10}>Every 10 miles</option>
          <option value={25}>Every 25 miles</option>
          <option value={50}>Every 50 miles</option>
        </select>
      </label>
      <button type="submit" disabled={loading}>
        {loading ? "Planning routes..." : "Plan route"}
      </button>
      <p className="form-note">
        Load matters: above 30,000 lb, 45+ mph wind is a no-travel condition; above 40,000 lb,
        35+ mph wind counts as severe.
      </p>
    </form>
  );
}
