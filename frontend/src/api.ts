export type EstimateRequest = {
  vehicle_preset: string
  soc_pct: number
  battery_capacity_kwh: number
  planned_distance_km: number
  driving_mode: string
  traffic: string
  ec_base_kwh_per_km: number
  route_preset: string
  t_amb_c: number
  cabin_set_c: number
  n_passengers: number
  climate_enabled: boolean
  use_ecm: boolean
  n_samples: number
  unknown_corridor: boolean
}

export type FactorOut = {
  name: string
  delta_km: number
  detail: string
}

export type EstimateOut = {
  p10_km: number
  p50_km: number
  p90_km: number
  mean_km: number
  can_make_it: boolean
  planned_distance_km: number
  required_soc_p90_pct: number
  march_range_km: number
  division_range_km: number
  energy_kwh: number
  soc_final_pct: number
  limp_events: number
  bucket: {
    range_km: number
    soc_final_pct: number
    ec_mode_kwh_per_km: number
    e_used_kwh: number
    e_remaining_kwh: number
  }
  trajectory_distance_km: number[]
  trajectory_soc: number[]
  route_name: string
  route_distance_km: number
  arrival_soc_pct: number
  arrival_reserve_pct: number
  margin_km: number
  reference_range_km: number
  factors: FactorOut[]
  tips: string[]
  explanation: string
  confidence_width_km: number
}

export type Scenario = {
  id: string
  label: string
  blurb: string
  patch: Partial<EstimateRequest>
}

export type VehicleOpt = { id: string; name: string }

export async function fetchMeta() {
  const r = await fetch('/api/meta')
  if (!r.ok) throw new Error('Failed to load meta')
  return r.json() as Promise<{
    modes: string[]
    traffics: string[]
    routes: string[]
    vehicles: VehicleOpt[]
    scenarios: Scenario[]
  }>
}

export async function postEstimate(body: EstimateRequest): Promise<EstimateOut> {
  const r = await fetch('/api/estimate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const text = await r.text()
    throw new Error(text || 'Estimate failed')
  }
  return r.json()
}
