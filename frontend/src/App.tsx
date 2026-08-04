import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { fetchMeta, postEstimate } from './api'
import type { EstimateOut, EstimateRequest, Scenario, VehicleOpt } from './api'
import { ResultPanel } from './ResultPanel'
import { Disclosure, Field, Info, NumberField, Segmented } from './ui'
import './App.css'

const defaults: EstimateRequest = {
  vehicle_preset: 'nissan_leaf',
  soc_pct: 80,
  battery_capacity_kwh: 40,
  planned_distance_km: 50,
  driving_mode: 'normal',
  traffic: 'medium',
  ec_base_kwh_per_km: 0.15,
  route_preset: 'flat_20km',
  t_amb_c: 25,
  cabin_set_c: 22,
  n_passengers: 1,
  climate_enabled: true,
  use_ecm: true,
  n_samples: 28,
  unknown_corridor: false,
}

const CAPACITY: Record<string, number> = {
  nissan_leaf: 40,
  hyundai_ioniq5: 77.4,
  tata_nexon_ev: 40.5,
}

const MODE_LABEL: Record<string, string> = { eco: 'Eco', normal: 'Normal', sport: 'Sport' }
const TRAFFIC_LABEL: Record<string, string> = {
  very_low: 'Clear',
  low: 'Light',
  medium: 'Medium',
  heavy: 'Heavy',
  very_heavy: 'Jam',
}
const ROUTE_LABEL: Record<string, string> = {
  flat_20km: 'Flat road',
  grade_5p5_20km: 'Steep climb',
}

export default function App() {
  const [form, setForm] = useState<EstimateRequest>(defaults)
  const [modes, setModes] = useState<string[]>(['eco', 'normal', 'sport'])
  const [traffics, setTraffics] = useState<string[]>(['very_low', 'low', 'medium', 'heavy', 'very_heavy'])
  const [routes, setRoutes] = useState<string[]>(['flat_20km', 'grade_5p5_20km'])
  const [vehicles, setVehicles] = useState<VehicleOpt[]>([{ id: 'nissan_leaf', name: 'Nissan Leaf (class)' }])
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [activeScenario, setActiveScenario] = useState<string | null>(null)
  const [result, setResult] = useState<EstimateOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchMeta()
      .then((m) => {
        setModes(m.modes)
        setTraffics(m.traffics)
        setRoutes(m.routes)
        if (m.vehicles?.length) setVehicles(m.vehicles)
        if (m.scenarios?.length) setScenarios(m.scenarios)
      })
      .catch(() => {})
  }, [])

  function set<K extends keyof EstimateRequest>(key: K, value: EstimateRequest[K]) {
    setActiveScenario(null)
    setForm((f) => ({ ...f, [key]: value }))
  }

  function applyScenario(s: Scenario) {
    setActiveScenario(s.id)
    setForm((f) => {
      const next = { ...f, ...s.patch }
      if (s.patch.vehicle_preset && CAPACITY[s.patch.vehicle_preset]) {
        next.battery_capacity_kwh = CAPACITY[s.patch.vehicle_preset]
      }
      return next
    })
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const out = await postEstimate(form)
      setResult(out)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  const modeOpts = useMemo(() => modes.map((m) => ({ value: m, label: MODE_LABEL[m] ?? m })), [modes])
  const trafficOpts = useMemo(
    () => traffics.map((t) => ({ value: t, label: TRAFFIC_LABEL[t] ?? t })),
    [traffics],
  )
  const routeOpts = useMemo(() => routes.map((r) => ({ value: r, label: ROUTE_LABEL[r] ?? r })), [routes])

  return (
    <div className="page">
      <header className="topbar">
        <div className="wordmark">
          <span className="logo" aria-hidden>
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none">
              <path d="M4 15h4l2-9 3 15 2.5-7H20" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <div>
            <p className="wordmark-name">HERA</p>
            <p className="wordmark-tag">EV range you can trust</p>
          </div>
        </div>
        <p className="topbar-note">
          Simulates thousands of versions of your drive, then reports the range you can{' '}
          <em>count on</em> — not a hopeful best case.
        </p>
      </header>

      <main className="layout">
        <form className="inputs" onSubmit={onSubmit}>
          {scenarios.length > 0 && (
            <section className="card">
              <div className="card-head">
                <h2>Start with an example</h2>
                <p>One tap fills in a realistic trip. Then tweak anything below.</p>
              </div>
              <div className="chips">
                {scenarios.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className={`chip ${activeScenario === s.id ? 'on' : ''}`}
                    onClick={() => applyScenario(s)}
                  >
                    <strong>{s.label}</strong>
                    <span>{s.blurb}</span>
                  </button>
                ))}
              </div>
            </section>
          )}

          <section className="card">
            <div className="card-head">
              <h2>Your car</h2>
              <p>Pick a model to auto-fill its battery, or enter your own numbers.</p>
            </div>
            <div className="fields">
              <Field label="Vehicle">
                {(id) => (
                  <select
                    id={id}
                    value={form.vehicle_preset}
                    onChange={(e) => {
                      const v = e.target.value
                      setForm((f) => ({
                        ...f,
                        vehicle_preset: v,
                        battery_capacity_kwh: CAPACITY[v] ?? f.battery_capacity_kwh,
                      }))
                      setActiveScenario(null)
                    }}
                  >
                    {vehicles.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              <Field label="Battery size" hint="Total usable pack energy">
                {(id) => (
                  <NumberField id={id} value={form.battery_capacity_kwh} min={10} max={120} step={0.1} unit="kWh" onChange={(v) => set('battery_capacity_kwh', v)} />
                )}
              </Field>
              <Field label="Current charge" hint="How full the battery is right now">
                {(id) => (
                  <NumberField id={id} value={form.soc_pct} min={5} max={100} step={1} unit="%" onChange={(v) => set('soc_pct', v)} />
                )}
              </Field>
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <h2>Your trip</h2>
              <p>How far you want to go, and what the road is like.</p>
            </div>
            <div className="fields">
              <Field label="Distance to drive" hint="The trip you're planning">
                {(id) => (
                  <NumberField id={id} value={form.planned_distance_km} min={1} max={500} step={1} unit="km" onChange={(v) => set('planned_distance_km', v)} />
                )}
              </Field>
              <Field
                label="Road type"
                info="A steep climb burns far more energy than flat ground. HERA simulates the actual road profile instead of assuming a flat average."
              >
                {() => <Segmented ariaLabel="Road type" value={form.route_preset} options={routeOpts} onChange={(v) => set('route_preset', v)} />}
              </Field>
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <h2>Conditions</h2>
              <p>Weather, traffic and how you drive all change how far you get.</p>
            </div>
            <div className="fields">
              <Field label="Driving style">
                {() => <Segmented ariaLabel="Driving style" value={form.driving_mode} options={modeOpts} onChange={(v) => set('driving_mode', v)} />}
              </Field>
              <Field label="Traffic" wide>
                {() => <Segmented ariaLabel="Traffic" value={form.traffic} options={trafficOpts} onChange={(v) => set('traffic', v)} />}
              </Field>
              <Field label="Outside temp" hint="Cold weather hits EV range hard">
                {(id) => (
                  <NumberField id={id} value={form.t_amb_c} min={-20} max={45} step={1} unit="°C" onChange={(v) => set('t_amb_c', v)} />
                )}
              </Field>
              <Field label="Cabin temp" hint="What you set the climate to">
                {(id) => (
                  <NumberField id={id} value={form.cabin_set_c} min={16} max={28} step={1} unit="°C" onChange={(v) => set('cabin_set_c', v)} />
                )}
              </Field>
              <Field label="Passengers">
                {(id) => (
                  <NumberField id={id} value={form.n_passengers} min={0} max={8} step={1} unit="ppl" onChange={(v) => set('n_passengers', v)} />
                )}
              </Field>
              <Field
                label="Climate control"
                info="Heating and cooling the cabin draws real power from the battery — often the biggest hidden drain in cold or hot weather."
              >
                {() => (
                  <Segmented
                    ariaLabel="Climate control"
                    value={form.climate_enabled ? 'on' : 'off'}
                    options={[
                      { value: 'on', label: 'On' },
                      { value: 'off', label: 'Off' },
                    ]}
                    onChange={(v) => set('climate_enabled', v === 'on')}
                  />
                )}
              </Field>
            </div>
          </section>

          <Disclosure summary="Advanced settings" sub="Fine-tune the physics — safe to ignore">
            <div className="fields">
              <Field
                label="Baseline efficiency"
                hint="Energy used per km before weather & terrain"
                info="Consumption on an easy, flat drive. Everything else (hills, heat, traffic) is added on top of this baseline."
              >
                {(id) => (
                  <NumberField id={id} value={form.ec_base_kwh_per_km} min={0.05} max={0.4} step={0.01} unit="kWh/km" onChange={(v) => set('ec_base_kwh_per_km', v)} />
                )}
              </Field>
              <Field
                label="Simulation runs"
                hint="More runs = steadier estimate, slightly slower"
                info="HERA runs the trip this many times with slightly different conditions, then reports the spread. This is the 'Monte Carlo' method."
              >
                {(id) => (
                  <NumberField id={id} value={form.n_samples} min={5} max={80} step={1} unit="runs" onChange={(v) => set('n_samples', v)} />
                )}
              </Field>
            </div>
            <div className="switches">
              <label className="switch">
                <input type="checkbox" checked={form.use_ecm} onChange={(e) => set('use_ecm', e.target.checked)} />
                <span className="switch-track" aria-hidden />
                <span className="switch-text">
                  Realistic battery model
                  <Info>Models how the pack sags under load and in the cold (an equivalent-circuit / “ECM” model), instead of treating the battery as a perfect tank.</Info>
                </span>
              </label>
              <label className="switch">
                <input type="checkbox" checked={form.unknown_corridor} onChange={(e) => set('unknown_corridor', e.target.checked)} />
                <span className="switch-track" aria-hidden />
                <span className="switch-text">
                  Add uncertainty for unknown roads
                  <Info>Widens the estimate when the route ahead is unmapped, so the “safe” number stays honest on roads HERA can’t see.</Info>
                </span>
              </label>
            </div>
          </Disclosure>

          <div className="submit-bar">
            <button type="submit" className="cta" disabled={busy}>
              {busy ? (
                <>
                  <span className="spinner" aria-hidden /> Simulating your drive…
                </>
              ) : (
                <>Estimate my range</>
              )}
            </button>
            {error && <span className="form-error" role="alert">{error}</span>}
          </div>
        </form>

        <aside className="output" aria-live="polite">
          {result ? (
            <ResultPanel data={result} socPct={form.soc_pct} />
          ) : (
            <div className="empty">
              <div className="empty-badge" aria-hidden>
                <svg viewBox="0 0 24 24" width="26" height="26" fill="none">
                  <path d="M5 13l4 4L19 7" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </div>
              <h3>Your answer appears here</h3>
              <p>
                Fill in your car and trip, then hit <strong>Estimate my range</strong>. You'll get a
                plain yes/no on whether you'll make it, the range you can safely rely on, and exactly
                what's helping or hurting you.
              </p>
            </div>
          )}
        </aside>
      </main>

      <footer className="foot">
        HERA · physics + battery model + {`Monte-Carlo`} simulation. Estimates only — always keep a charging buffer.
      </footer>
    </div>
  )
}
