import type { EstimateOut } from './api'
import { Disclosure, Info } from './ui'

/* ---------- SoC-vs-distance chart (labeled axes, reserve line, trip marker) ---------- */
function RangeChart({ xs, ys, plannedKm }: { xs: number[]; ys: number[]; plannedKm: number }) {
  if (xs.length < 2) return null
  const w = 600
  const h = 220
  const padL = 34
  const padR = 14
  const padT = 14
  const padB = 26
  const xmax = Math.max(...xs)
  const px = (x: number) => padL + (x / (xmax || 1)) * (w - padL - padR)
  const py = (y: number) => padT + (1 - Math.min(100, Math.max(0, y)) / 100) * (h - padT - padB)

  const line = xs.map((x, i) => `${px(x).toFixed(1)},${py(ys[i]).toFixed(1)}`).join(' ')
  const area = `${px(0)},${py(0)} ${line} ${px(xmax)},${py(0)}`
  const reserveY = py(10)
  const showTrip = plannedKm > 0 && plannedKm <= xmax

  return (
    <svg viewBox={`0 0 ${w} ${h}`} width="100%" role="img" aria-label="Battery charge versus distance driven" className="rc">
      <defs>
        <linearGradient id="rcFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.28" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
        </linearGradient>
      </defs>

      {[0, 25, 50, 75, 100].map((g) => (
        <g key={g}>
          <line x1={padL} x2={w - padR} y1={py(g)} y2={py(g)} className="rc-grid" />
          <text x={padL - 7} y={py(g) + 3.5} className="rc-tick" textAnchor="end">
            {g}
          </text>
        </g>
      ))}

      {/* 10% reserve floor */}
      <line x1={padL} x2={w - padR} y1={reserveY} y2={reserveY} className="rc-reserve" />
      <text x={w - padR} y={reserveY - 5} className="rc-reserve-label" textAnchor="end">
        reserve
      </text>

      <polygon points={area} fill="url(#rcFill)" />
      <polyline points={line} className="rc-line" fill="none" />

      {showTrip && (
        <g>
          <line x1={px(plannedKm)} x2={px(plannedKm)} y1={padT} y2={h - padB} className="rc-trip" />
          <text x={px(plannedKm)} y={h - 8} className="rc-trip-label" textAnchor="middle">
            your trip
          </text>
        </g>
      )}

      <text x={padL - 26} y={padT + (h - padT - padB) / 2} className="rc-axis" transform={`rotate(-90 ${padL - 26} ${padT + (h - padT - padB) / 2})`} textAnchor="middle">
        charge %
      </text>
      <text x={(w + padL) / 2} y={h - 1} className="rc-axis" textAnchor="middle">
        distance driven (km)
      </text>
    </svg>
  )
}

/* ---------- Journey bar: trip distance vs the range you can rely on ---------- */
function JourneyBar({ data }: { data: EstimateOut }) {
  const scale = Math.max(data.p90_km, data.planned_distance_km * 1.05, data.p10_km) * 1.06
  const pct = (v: number) => `${(v / scale) * 100}%`
  const madeIt = data.can_make_it
  return (
    <div className="journey">
      <div className="journey-track">
        <div className={`journey-safe ${madeIt ? 'ok' : 'short'}`} style={{ width: pct(data.p10_km) }} />
        <div className="journey-typ" style={{ left: pct(data.p50_km) }} title="Typical range (P50)" />
        <div className="journey-best" style={{ left: pct(data.p90_km) }} title="Best case (P90)" />
        <div className="journey-trip" style={{ left: pct(data.planned_distance_km) }}>
          <span className="journey-flag">{data.planned_distance_km.toFixed(0)} km trip</span>
        </div>
      </div>
      <div className="journey-legend">
        <span><i className="dot safe" /> Rely on {data.p10_km.toFixed(0)} km</span>
        <span><i className="dot typ" /> Typically {data.p50_km.toFixed(0)} km</span>
        <span><i className="dot best" /> Up to {data.p90_km.toFixed(0)} km</span>
      </div>
    </div>
  )
}

/* ---------- Factor breakdown in plain language ---------- */
function Factors({ data }: { data: EstimateOut }) {
  const maxAbs = Math.max(...data.factors.map((f) => Math.abs(f.delta_km)), 1)
  return (
    <div className="factors">
      {data.factors.map((f) => {
        const costs = f.delta_km > 0.5 // relieving it adds km → it's currently draining range
        const helps = f.delta_km < -0.5
        const kind = costs ? 'cost' : helps ? 'help' : 'flat'
        const pctWidth = (Math.abs(f.delta_km) / maxAbs) * 100
        return (
          <div key={f.name} className="factor">
            <div className="factor-top">
              <span className="factor-name">{f.name}</span>
              <span className={`factor-val ${kind}`}>
                {costs ? `−${f.delta_km.toFixed(0)} km` : helps ? `+${Math.abs(f.delta_km).toFixed(0)} km` : 'no effect'}
              </span>
            </div>
            <div className="factor-track">
              <div className={`factor-fill ${kind}`} style={{ width: `${Math.max(pctWidth, 3)}%` }} />
            </div>
            <span className="factor-detail">{f.detail}</span>
          </div>
        )
      })}
      <p className="factors-note">
        Each bar is how many km this condition costs (or gives back) compared with an easy, mild drive.
      </p>
    </div>
  )
}

export function ResultPanel({ data, socPct }: { data: EstimateOut; socPct: number }) {
  const reserve = data.arrival_reserve_pct
  const arrival = data.arrival_soc_pct
  const comfy = data.can_make_it && data.margin_km >= 20 && arrival >= reserve + 5
  const tight = data.can_make_it && !comfy
  const verdict = comfy ? 'ok' : tight ? 'warn' : 'bad'
  const headline = comfy
    ? "You'll make it comfortably"
    : tight
      ? "You'll make it — but it's tight"
      : "You probably won't make it"
  const sub = data.can_make_it
    ? `Even on a rough day you should reach ${data.planned_distance_km.toFixed(0)} km with about ${arrival.toFixed(0)}% left.`
    : `The range you can rely on (${data.p10_km.toFixed(0)} km) is short of your ${data.planned_distance_km.toFixed(0)} km trip. Charge up or shorten the drive.`
  const arrivalOk = arrival >= reserve

  return (
    <div className="result">
      {/* Verdict */}
      <div className={`verdict ${verdict}`}>
        <div className="verdict-icon" aria-hidden>
          {verdict === 'ok' ? '✓' : verdict === 'warn' ? '!' : '×'}
        </div>
        <div>
          <p className="verdict-head">{headline}</p>
          <p className="verdict-sub">{sub}</p>
        </div>
      </div>

      {/* Primary number */}
      <div className="metric">
        <p className="metric-label">
          Range you can rely on
          <Info>
            The conservative “P10” figure: out of every 10 simulated versions of this drive, at least 9
            reach this far. We show this — not the best case — so you're not caught short.
          </Info>
        </p>
        <p className="metric-value tnum">
          {data.p10_km.toFixed(0)} <span>km</span>
        </p>
        <div className="metric-scale">
          <span className="ms-item">
            <span className="ms-num tnum">{data.p50_km.toFixed(0)}</span>
            <span className="ms-cap">typical</span>
          </span>
          <span className="ms-item">
            <span className="ms-num tnum">{data.p90_km.toFixed(0)}</span>
            <span className="ms-cap">best case</span>
          </span>
          <span className="ms-item">
            <span className="ms-num tnum">±{(data.confidence_width_km / 2).toFixed(0)}</span>
            <span className="ms-cap">spread</span>
          </span>
        </div>
      </div>

      <JourneyBar data={data} />

      {/* Arrival charge */}
      <div className="arrival-row">
        <div className="arrival-copy">
          <p className="arrival-label">You'll arrive with roughly</p>
          <p className={`arrival-num tnum ${arrivalOk ? 'ok' : 'low'}`}>
            {arrival.toFixed(0)}
            <span>%</span>
          </p>
          <p className="arrival-hint">
            {arrivalOk
              ? `Above the ${reserve.toFixed(0)}% buffer we recommend keeping.`
              : `Below the ${reserve.toFixed(0)}% buffer — cutting it close. Top up first.`}
          </p>
        </div>
        <div className="gauge" role="img" aria-label={`Arriving with ${arrival.toFixed(0)} percent charge`}>
          <div className="gauge-track">
            <div className={`gauge-fill ${arrivalOk ? 'ok' : 'low'}`} style={{ height: `${Math.min(100, Math.max(0, arrival))}%` }} />
            <div className="gauge-reserve" style={{ bottom: `${reserve}%` }} title={`${reserve}% buffer`} />
          </div>
          <span className="gauge-cap">start {socPct.toFixed(0)}%</span>
        </div>
      </div>

      <p className="explain">{data.explanation}</p>

      {/* Factors */}
      <section className="block">
        <h3>What's shaping your range</h3>
        <Factors data={data} />
      </section>

      {/* Tips */}
      {data.tips.length > 0 && (
        <section className="block">
          <h3>What you can do</h3>
          <ul className="tips">
            {data.tips.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Engineering detail — hidden by default */}
      <Disclosure summary="See the engineering detail" sub="How HERA got to this number">
        <div className="detail-grid">
          <div className="detail-col">
            <h4>
              HERA simulation
              <Info>Drives the route forward step by step until the battery hits its floor — the “march” method — instead of dividing capacity by an average.</Info>
            </h4>
            <dl>
              <div><dt>Typical range</dt><dd className="tnum">{data.march_range_km.toFixed(0)} km</dd></div>
              <div><dt>Simple divide-by-average <Info>Capacity ÷ average consumption. Ignores hills and load, so it usually over-promises.</Info></dt><dd className="tnum">{data.division_range_km.toFixed(0)} km</dd></div>
              <div><dt>Mild-day reference</dt><dd className="tnum">{data.reference_range_km.toFixed(0)} km</dd></div>
              <div><dt>Energy to floor</dt><dd className="tnum">{data.energy_kwh.toFixed(1)} kWh</dd></div>
              <div><dt>Power-limit events <Info>Moments the battery couldn't deliver full power (cold or nearly empty), forcing a slow-down.</Info></dt><dd className="tnum">{data.limp_events}</dd></div>
              <div><dt>Route</dt><dd>{data.route_name} · {data.route_distance_km.toFixed(0)} km loop</dd></div>
            </dl>
          </div>
          <div className="detail-col">
            <h4>
              Quick energy check
              <Info>A simpler “bucket” model for comparison: consumption × distance against the pack.</Info>
            </h4>
            <dl>
              <div><dt>Estimated range</dt><dd className="tnum">{data.bucket.range_km.toFixed(0)} km</dd></div>
              <div><dt>Consumption used</dt><dd className="tnum">{data.bucket.ec_mode_kwh_per_km.toFixed(3)} kWh/km</dd></div>
              <div><dt>Energy for your trip</dt><dd className="tnum">{data.bucket.e_used_kwh.toFixed(1)} kWh</dd></div>
              <div><dt>Charge after trip</dt><dd className="tnum">{data.bucket.soc_final_pct.toFixed(0)}%</dd></div>
              <div><dt>Starting charge</dt><dd className="tnum">{socPct.toFixed(0)}%</dd></div>
            </dl>
          </div>
        </div>
        <div className="chart-block">
          <h4>Battery charge as you drive</h4>
          <p className="chart-cap">The dashed line is your 10% buffer. The vertical line is where your planned trip ends.</p>
          <RangeChart xs={data.trajectory_distance_km} ys={data.trajectory_soc} plannedKm={data.planned_distance_km} />
        </div>
      </Disclosure>
    </div>
  )
}
