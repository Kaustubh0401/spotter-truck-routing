import type { Plan, PlanRequest } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export async function fetchPlan(request: PlanRequest): Promise<Plan> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/plan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    });
  } catch {
    throw new Error("Could not reach the planning service. Check that the backend is running.");
  }
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(payload?.error ?? "Planning failed. Try again in a minute.");
  }
  return payload as Plan;
}
